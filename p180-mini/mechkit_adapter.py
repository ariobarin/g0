"""mechkit adapter for the G0-180 (P180 Mini). The geometry is cad/assembly.py, imported as it is; this file only translates.

    mechkit gate .                      run the gates on the real 367-part assembly
    python mechkit_adapter.py --write   derive mechkit_bom.csv and mechkit_load_reviews.json again after a change of BOM or CAD

Every number that mechkit.toml and specs.json repeat from the project is compared with cad/params.py, bom/component_specs.json,
bom/BOM.csv and electronics/WIRE_SCHEDULE.csv when this file is imported. A difference raises, and mechkit reports it as a P0.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE / "cad") not in sys.path:
    sys.path.insert(0, str(HERE / "cad"))

import assembly as A  # noqa: E402
import toolhead as TH  # noqa: E402
from p180_hw import M3_CB, M5_CB, P, insert_hole  # noqa: E402

from mechkit.contract import load_contract  # noqa: E402
from mechkit.lint import read_bom  # noqa: E402
from mechkit.verify import check_build_sequence  # noqa: E402

PARTS = {p.name: p for p in A.all_parts()}
build_pose, place = A.build_pose, A.place                           # the 365 rigid parts, and where an axis position puts them


# =============================================================================
# BOM: pieces, as the CAD counts them
# =============================================================================
# Bought as one piece, drawn as several bodies. Counted by hand on cad/*.py, not taken from the part list this is compared with.
BODIES = {"MOT-10": (4, "stator, two bells, shaft"), "ELE-01": (4, "board, heatsinks, connectors, USB"), "ELE-02": (3, "case, terminal block, terminal screws"),
          "ELE-03": (4, "body, pins, rocker, blades"), "TH-01": (4, "nozzle, heater, heatbreak, heatsink"),
          "TH-02": (10, "housing, cover, motor, pinion, three gears, two shafts, knob")}
# In the CAD, not on BOM.csv. docs/ASSEMBLY_MANUAL.md, "Not in the BOM".
OWNER = {"OWNER-SPOOL": (2, "Bambu 1 kg spool: reel and filament wind"), "OWNER-MAGNET-6x3": (4, "optional cowl magnets, ECO-7: not on BOM.csv, J27 holds the cowl without them")}
SCREW_ITEM = {"M5x8": "FAS-03", "M5x12": "FAS-04", "M5x20": "FAS-05", "M5x30": "FAS-06", "M5x6": "FAS-07", "M3x8": "FAS-11", "M3x12": "FAS-12", "M3x16": "FAS-13", "M3x20": "FAS-14",
              "M3x20 countersunk": "FAS-15"}


def bom_rows() -> list[tuple[str, int, str]]:
    """(item, pieces, how) from bom/BOM.csv: packs opened, centimetres turned into the ordered cuts, printed parts added."""
    out = []
    with (HERE / "bom" / "BOM.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            item, qty, how = r["Item_ID"], int(r["Qty"]), "pieces"
            pack = re.search(r"(\d+)-pack", r["Part_Name"])
            cuts = [(int(n), int(mm)) for n, mm in re.findall(r"(\d+) x (\d{3})\b", r["Spec_Dimensions"])]
            if pack:
                qty, how = qty * int(pack[1]), f"{qty} pack(s) of {pack[1]}"
            elif item in ("FRM-01", "MOT-01"):
                if sum(n * mm for n, mm in cuts) != qty * 10:
                    raise ValueError(f"{item}: {qty} cm bought, the cut list {cuts} needs {sum(n * mm for n, mm in cuts) / 10:g} cm")
                qty, how = sum(n for n, _ in cuts), f"{qty} cm, cut as {r['Spec_Dimensions']}"
            elif item == "MOT-06":
                qty, how = int(qty * 10 // P.SCREW["l"]), f"{qty} cm, one screw of {P.SCREW['l']:g} mm"
            elif item == "MOT-03":
                qty, how = int(qty * 2000 // (P.BELT_LOOP + 60)), f"2 m, pieces of {P.BELT_LOOP + 60:.0f} mm with the clamped ends"
            elif item in BODIES:
                n, what = BODIES[item]
                qty, how = qty * n, f"{qty} bought, {n} CAD bodies each: {what}"
            out.append((item, qty, how))
            if item == "FRM-03":
                out.append(("FRM-03-TNUT", 2 * int(r["Qty"]), "2 T-nuts in each bracket set"))
    out += [(f"PRINT-{q['name']}", q["qty"], f"printed, {q['material']}") for q in P.S["printed_parts"]]
    return out + [(k, n, how) for k, (n, how) in OWNER.items()]


def bom_item(p) -> str:
    if p.printed:
        return f"PRINT-{p.printed}"
    if p.name.startswith("M5_Tnut_bracket_"):
        return "FRM-03-TNUT"
    if p.name in ("bambu_spool_1kg", "filament_wind"):
        return "OWNER-SPOOL"
    if p.name.startswith("magnet_"):
        return "OWNER-MAGNET-6x3"
    return p.meta.get("bom") or SCREW_ITEM[p.meta["size"]]


def groups() -> dict:
    """The STEP tree of cad/assembly.py. Printed parts get the metadata the DFM gate looks for, every part its BOM line."""
    def leaf(name, shape, rgb, meta):
        p = PARTS[name]
        meta = {**meta, "bom": bom_item(p)}
        return name, shape, rgb, {**meta, "source": "MAKE", "process": "FDM", "stl": p.printed} if p.printed else meta
    return {a: {b: [leaf(*q) for q in rows] for b, rows in sub.items()} for a, sub in A.tree().items()}


# =============================================================================
# Mates, in the seven types mechkit knows
# =============================================================================
def mates() -> list[dict]:
    """belt becomes belt_tangent; the lead screw joint becomes concentric and is measured, its lead stays as data.

    One mate is left out: the spool hangs on its spindle (tangent, axes offset), which no mechkit type describes. mechkit.toml says so.
    """
    kind = {"belt": "belt_tangent", "screw": "concentric"}
    return [{**m, "type": kind.get(m["type"], m["type"])} for m in A.mates() if m["type"] != "tangent"]


# =============================================================================
# Build order: the 23 steps of docs/ASSEMBLY_MANUAL.md
# =============================================================================
AXES = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
BENCH = (0.0, -210.0, 0.0)                                          # the joined arm comes from here
FLEX = "flexible: bends into place by hand, no straight path exists"


def screws(pattern: str, travel: float = 45.0) -> tuple:
    """Screws that match, one move per side they are driven from."""
    return "screws", travel, pattern


STEPS = [                                                           # title, [(from, travel mm, part name patterns...)]
    ("Beam, spine, tower with their T-nuts", [
        ("+z", 180, "extrusion_y_beam"), ("-x", 220, "extrusion_x_spine"), ("-x", 220, "cable_clip_spine_1"), ("+z", 260, "extrusion_z_tower"),
        ("-y", 250, r"M5_Tnut_(bracket_(front|rear)_(low|high)_beam|earth_psu_fg|earth_beam|foot_beam_(front|rear)|cradle_.*|mcu_tray_.*)", r"M3_Tnut_rail_Y_\d"),
        ("-x", 210, r"M5_Tnut_(bracket_(front|rear)_(low|high)_spine|bracket_tower_foot|backplate_[LR][12]|earth_spine_[ab]|foot_spine_left|spool_arm_\d|zmount_spine_\d)"),
        ("+z", 320, r"M5_Tnut_(bracket_tower_up|backplate_[LR][34]|earth_tower|zmount_tower_\d)", r"M3_Tnut_rail_Z_\d")]),
    ("Joint plate and five corner brackets", [
        ((-1, -1, 0), 110, r"corner_bracket_front_.*"), ((-1, 1, 0), 110, r"corner_bracket_rear_.*"), ("-y", 110, "corner_bracket_tower"),
        screws(r"M5x8_bracket_.*", 40), ("+y", 130, "joint_plate_2040"), screws(r"M5x8_backplate_.*")]),
    ("PSU cradles and five feet", [
        ("+x", 140, r"psu_cradle_(front|rear)", r"insert_m3_cover_[LR]"), screws(r"M5x8_cradle_.*"),
        ("-z", 80, r"foot_.*"), screws(r"M5x8_foot_.*|M5x20_foot_.*"), ("+z", 15, r"M5_nyloc_foot_.*")]),
    ("PSU and earth bonds", [
        ("-y", 260, r"psu_.*"), ("-x", 70, r"earth_(ring|lockwasher)_(psu_fg|beam)"), ("-y", 70, r"earth_(ring|lockwasher)_spine_[ab]"),
        ("+x", 70, r"earth_(ring|lockwasher)_tower"), screws(r"M5x6_earth_.*")]),
    ("SKR Pico, lid, driver fan", [
        ("-x", 130, "mcu_tray", r"insert_m3_mcu_[12]"), screws(r"M5x8_mcu_tray_.*", 20), ("+z", 130, r"skr_pico_.*"),
        ("+z", 130, "mcu_lid", r"insert_m3_mcu_fan_.*"), screws(r"M3x8_mcu_lid_.*"), ("+z", 110, "mcu_fan_4010"), screws(r"M3x16_mcu_fan_.*")]),
    ("Y rail and carriage", [("+z", 130, "rail_Y_mgn12_250"), screws(r"M3x8_rail_Y_\d"), ("-y", 190, "carriage_Y")]),
    ("Y motor mount and belt end cap", [
        ("+y", 150, "motor_mount_Y", r"motor_Y_.*", "pulley_Y", r"M3x8_motor_Y_\d", r"M5x8_mount_Y_\d", r"M5_Tnut_mount_Y_\d"),
        ("-y", 130, "belt_end_cap_Y", "idler_Y", "M5x30_idler_Y", "M5_nyloc_idler_Y", r"M5x8_cap_Y_\d", r"M5_Tnut_cap_Y_\d")]),
    ("Mains cover and IEC inlet", [([(0, -45, 0), (110, -45, 0)], None, "mains_cover"), screws(r"M3x8_cover_.*"), ("+x", 110, r"iec_inlet_.*")]),
    ("Y tray", [("+z", 110, "y_belt_spacer"), ("+z", 150, "y_tray_aluminium"), ("+z", 60, r"M3_washer_y_carriage_.*"), screws(r"M3x12_y_carriage_.*")]),
    ("Heated bed, cut-off, PEI sheet", [
        ("+z", 80, r"M3_nut_spacer_.*"), ("+z", 150, "heated_bed_186", "thermal_cutoff_117C"), screws(r"M3x20csk_bed_.*"),
        ("-z", 12, r"M3_nyloc_bed_.*"), ("+z", 170, "pei_steel_sheet")]),
    ("Z rail, carriages, Z motor", [
        ("-y", 130, "rail_Z_mgn12_300"), screws(r"M3x8_rail_Z_\d"), ("+z", 320, r"carriage_Z_(low|high)"),
        ("-x", 150, "z_motor_mount"), screws(r"M5x8_zmount_.*"), ("-y", 130, r"motor_Z_.*", "coupler_5_8"), screws(r"M3x8_motor_Z_\d")]),
    ("Arm, joined to z_bracket on the bench", [("bench",), screws(r"M3x8_z_carriage_\d")]),
    ("Z end stop cap", [("+z", 240, r"cable_clip_tower_\d"), ("+z", 90, r"M5_Tnut_z_top_cap_\d"), ("+z", 110, "z_top_cap"), screws(r"M5x8_z_top_cap_\d")]),
    ("Lead screw", [("+z", 270, "leadscrew_TR8x2_250")]),
    ("X rail and carriage", [("-y", 130, "rail_X_mgn12_250"), screws(r"M3x8_rail_X_\d"), ("+x", 180, "carriage_X")]),
    ("X motor mount and belt end cap", [
        ("-x", 85, "motor_mount_X", r"motor_X_.*", "pulley_X", r"M3x8_motor_X_\d", r"M5x8_mount_X_\d", r"M5_Tnut_mount_X_\d"),
        ("+x", 130, "belt_end_cap_X", "idler_X", "M5x30_idler_X", "M5_nyloc_idler_X", r"M5x8_cap_X_\d", r"M5_Tnut_cap_X_\d")]),
    ("Toolhead plate and probe", [
        ("-y", 120, "toolhead_plate", r"M3_nyloc_hotend_[LR]", r"insert_m3_extruder_[LR]", r"insert_m3_probe_\d", "insert_m3_cowl_lock", r"magnet_plate_\d"),
        screws(r"M3x8_x_carriage_\d"), ("-y", 90, "probe_TL_Q5MC2"), screws(r"M3x20_probe_\d")]),
    ("GT2 belts", [("+x", 90, "belt_Y_gt2"), ("-z", 70, "belt_X_gt2")]),
    ("Hotend, clamp, fan", [
        ("-y", 100, r"hotend_(nozzle|heater|heatbreak|heatsink)"), ("-y", 90, "hotend_clamp", r"insert_m3_hotend_fan_\d"), screws(r"M3x20_hotend_clamp_[LR]"),
        ("-y", 90, "hotend_fan_4010"), screws(r"M3x16_hotend_fan_\d")]),
    ("HGX-Lite extruder", [
        ("+z", 110, "hgx_housing", "hgx_drive_shaft", "hgx_idler_shaft", "hgx_motor_pinion", "hgx_motor_nema14_round", "hgx_tension_knob"), screws(r"M3x12_extruder_[LR]", 80),
        ("-y", 80, "hgx_drive_gear", "hgx_idler_gear"), ("-y", 80, "hgx_front_cover"), ("-y", 80, "hgx_reduction_gear")]),
    ("Part duct and blower", [
        ("-y", 110, "part_duct", r"magnet_cowl_\d", r"insert_m3_blower_\d"), ("+x", 90, "blower_5015"), screws(r"M3x20_blower_\d"), screws("M3x8_cowl_lock")]),
    ("Clips, harness, PTFE tube", [("+x", 240, r"cable_clip_arm_\d"), ("+y", 90, r"cable_clip_beam_\d"), ("+z", 120, "toolhead_harness"), ("+z", 120, "ptfe_tube")]),
    ("Spool arm and spool", [("-x", 150, "spool_arm"), screws(r"M5x8_spool_arm_\d"), ([(0, 0, 4.6), (-150, 0, 4.6)], None, "bambu_spool_1kg", "filament_wind")]),
]
BENCH_MOVES = [("-x", 160, "z_bracket"), ("-y", 130, "extrusion_x_arm", r"M5_Tnut_arm_\d", r"M3_Tnut_rail_X_\d"), screws(r"M5x12_arm_\d", 60),
               ("+z", 70, "nut_TR8x2_brass"), screws(r"M3x16_znut_\d", 50), ("-z", 40, r"M3_nyloc_znut_\d")]


def _head_side(shape) -> str:
    """The side a screw comes from: its head pulls the centre of mass away from the middle of its length."""
    s = shape.val()
    b, c = s.BoundingBox(1e-3), s.Center().toTuple()
    off = (np.array(c) - [b.center.x, b.center.y, b.center.z]) / [b.xlen, b.ylen, b.zlen]
    k = int(np.abs(off).argmax())
    if abs(off[k]) < 0.02:
        raise ValueError("a screw without a head")
    return ("+" if off[k] > 0 else "-") + "xyz"[k]


def steps() -> list[dict]:
    """STEPS with part names filled in. Raises if a pattern finds nothing; mechkit's SEQ-COVERAGE proves that no part is left over."""
    left = dict.fromkeys(PARTS)

    def take(patterns) -> list[str]:
        out = []
        for q in patterns:
            hit = [n for n in left if re.fullmatch(q, n)]
            if not hit:
                raise ValueError(f"build order: no part left for {q!r}")
            out += hit
            for n in hit:
                del left[n]
        return out

    def expand(spec) -> list[dict]:
        side, travel, *patterns = spec
        names = take(patterns)
        if side == "screws":
            by = defaultdict(list)
            for n in names:
                by[_head_side(PARTS[n].shape)].append(n)
            return [{"parts": v, "insertion_vector": [travel * x for x in AXES[k]]} for k, v in sorted(by.items())]
        if isinstance(side, list):                                  # a bent way: points passed on the way out, the last one is the start
            return [{"parts": names, "via": [list(q) for q in side[:-1]], "insertion_vector": list(side[-1])}]
        v = np.array(AXES.get(side, side), float)
        move = {"parts": names, "insertion_vector": (v / np.linalg.norm(v) * travel).tolist()}
        return [{**move, "path_check": False, "skip_reason": FLEX}] if any(PARTS[n].flexible or n.startswith("belt_") and n.endswith("_gt2") for n in names) else [move]

    out = []
    for title, spec in STEPS:
        moves, note = [], ""
        for one in spec:
            if one[0] != "bench":
                moves += expand(one)
                continue
            bench = [m for q in BENCH_MOVES for m in expand(q)]     # joined beside the machine, so checked against each other only
            r = check_build_sequence([{"part_label": title, "moves": [{**m, "parts": [PARTS[n].shape for n in m["parts"]]} for m in bench]}])["steps"][0]
            if r["status"] != "clear":
                raise ValueError(f"{title}: {[m for m in r['moves'] if not m['ok']]}")
            note = f"{len(bench)} bench moves checked against each other: clear"
            moves.append({"parts": [n for m in bench for n in m["parts"]], "insertion_vector": list(BENCH)})
        out.append({"part_label": title, "moves": moves, **({"callout": note} if note else {})})
    return out


# =============================================================================
# The contract must repeat the project, not contradict it
# =============================================================================
def _load_reviews() -> dict:
    import verify_p180
    return verify_p180.load_reviews()


def check_sync() -> None:
    c, bad, S = load_contract(HERE), [], P.S

    def same(what: str, ours, theirs) -> None:
        if (abs(ours - theirs) > 5e-4) if isinstance(theirs, (int, float)) else (ours != theirs):
            bad.append(f"{what}: contract {ours!r}, project {theirs!r}")

    # [params] that repeat cad/params.py, cad/p180_hw.py and the joint list
    for key, theirs in {
            "x_travel_half_mm": P.X_MECH, "y_travel_half_mm": P.Y_MECH, "z_stop_mm": P.Z_STOP, "belt_lug_half_mm": P.LUG_HALF, "idler_axis_mm": P.DRIVE_IDLER_AT,
            "rail_to_drive_mm": P.X_RAIL_C - P.X_DRIVE_Z, "z_rail_below_tower_top_mm": P.TOWER_Z1 - P.Z_RAIL_Z1, "z_stop_lip_below_tower_top_mm": P.TOWER_Z1 - P.Z_STOP_FACE,
            "blade_room_mm": P.BLADE_ROOM, "m5_bore_mm": M5_CB, "m3_bore_mm": M3_CB, "insert_hole_mm": insert_hole.__defaults__[0], "full_load_a": P.LOAD_W / P.PSU["v"], "motor_drive_a": 4 * P.RUN_A ** 2 * 2 * 2.5 / P.PSU["v"],
            "hotend_a": P.HOT["power_w"] / P.PSU["v"], "bed_cold_a": P.BED["v"] / P.BED["r_cold_ohm"], "fans_a": 2 * P.FAN["a"] + P.BLOW["a"]}.items():
        same(f"params.{key}", c.value(f"params.{key}"), theirs)
    same("params.idler_axis_mm tolerance", c.lookup("params.idler_axis_mm").tol_mm, P.CAP_START - P.BELT_END)
    rows, used = {r["id"]: r for r in c.rows("fastener")}, set()
    for j in S["screw_joints"]:
        lim, mine = S["screw_targets"][j["into"]], [r for i, r in rows.items() if i.split("_")[0] == j["id"]]
        if not mine:
            bad.append(f"{j['id']} has no [[fastener]]")
        for r in mine:
            used.add(r["id"])
            same(f"{r['id']} screw", r["screw_mm"], f"screw_{j['screw'].lower()}.length_mm")
            same(f"{r['id']} stack", c.num(r["clamped_mm"]) + c.num(r.get("washer_mm", 0)), j["stack"])
            same(f"{r['id']} bite", c.num(r["min_engage_mm"]), j.get("min", lim["min"]))
    if set(rows) - used:
        bad.append(f"[[fastener]] of no joint: {sorted(set(rows) - used)}")

    # specs.json against component_specs.json; keys of screws, wires and mains parts that the project file does not hold are listed in specs.json with their own source
    for ref, theirs in {
            "extrusion_2040.slot_depth_mm": S["extrusion_2040"]["slot_depth"], "rail_mgn12h.thread_depth_mm": P.RAIL["thread_depth"], "rail_mgn12h.carriage_half_width_mm": P.RAIL["carriage_w"] / 2,
            "nema17_34.thread_depth_mm": P.MOT["thread_depth"], "leadscrew_tr8x2.lead_mm": P.SCREW["lead"],
            "extruder_hgx_lite.mount_hole_x_mm": TH.EXTR_XY[0], "extruder_hgx_lite.mount_hole_y_mm": TH.EXTR_XY[1], "extruder_hgx_lite.motor_length_mm": P.EXTR["motor_l"],
            "idler_20t.flange_radius_mm": P.IDL["flange_d"] / 2, "pulley_20t.pitch_radius_mm": P.PUL["pitch_d"] / 2, "belt_gt2.back_over_pitch_mm": S["belt_gt2"]["back_over_pitch"],
            "probe_tlq5.length_mm": P.PROBE["l_max"], "y_tray.hole_half_mm": P.TRAY["hole_half"], "bed.running_a": P.BED["running_a"], "bed.thickness_mm": P.BED["t"],
            "psu_lrs_200_24.rated_a": P.PSU["a"], "psu_lrs_200_24.overload_max_a": P.PSU["a"] * P.PSU["overload_max"], "skr_pico.bed_output_max_a": P.MCU["hb_max_a"],
            "skr_pico.heater_output_max_a": P.MCU["he_max_w"] / P.PSU["v"], "thermal_cutoff.dc_rating_a": S["thermal_cutoff"]["dc_a"], "mains_fuse.rated_a": S["mains_fuse"]["a"],
            "iec_inlet.rated_a": P.IEC["a"], "iec_inlet.blade_length_mm": P.IEC["blade_l"], "mains_receptacle.length_mm": S["mains_terminals"]["receptacle"][0],
            "mains_receptacle.wire_od_mm": S["mains_terminals"]["wire_od"]}.items():
        same(ref, c.value(ref), theirs)

    # wires against WIRE_SCHEDULE.csv
    with (HERE / "electronics" / "WIRE_SCHEDULE.csv").open(encoding="utf-8-sig", newline="") as f:
        sched = {r["Wire_ID"]: r for r in csv.DictReader(f)}
    for w in c.rows("wire"):
        ids = re.findall(r"W\d\d", w["id"])
        same(f"{w['id']} load", c.num(w["load_a"]), max(float(sched[i]["Current_A"]) for i in ids))
        if "length_m" in w:
            same(f"{w['id']} length", c.num(w["length_m"]), float(sched[ids[0]]["Cut_Length_mm"]) / 1000)

    # poses, derived BOM, exported load cases
    same("clash poses", [(q["tag"], q["args"]) for q in c.section("clashes")["pose"] if not q.get("expect_clash")], A.POSES)
    want = Counter()
    for item, qty, _ in bom_rows():
        want[item] += qty
    same("mechkit_bom.csv", read_bom(HERE / "mechkit_bom.csv"), dict(want))
    if bad:
        raise ValueError("contract and project disagree: " + "; ".join(bad))


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit(__doc__)
    with (HERE / "mechkit_bom.csv").open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([("item", "qty", "how"), *bom_rows()])
    (HERE / "mechkit_load_reviews.json").write_text(json.dumps(_load_reviews(), indent=1) + "\n", encoding="utf-8")
    check_sync()
else:
    check_sync()
