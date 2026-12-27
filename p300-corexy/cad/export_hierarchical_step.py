"""P300 CoreXY - the full machine as a nested STEP AP214 assembly, with a mate catalog and a readable tree.

    python export_hierarchical_step.py            write and verify the three files in exports/
    python export_hierarchical_step.py --check    sort every part and measure the mates, write nothing

7 assemblies, 28 subassemblies, every solid of assembly.py exactly once. A part that no rule names, or that two rules
name, is an error. The file is read back by pseries_kit: names, nesting, colors, solids, volumes and positions must match.

STEP cannot carry mates and CAD programs do not import them. mates_and_joints.json lists them for people and scripts;
those that geometry can prove are measured on the solids.
"""

from __future__ import annotations

import csv
import re
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
for p in (str(HERE), str(PROJECT.parent)):          # pseries_kit lies next to the project folder
    if p not in sys.path:
        sys.path.insert(0, p)

ROOT_NAME = "P300_CoreXY_Full_Assembly"
OUT = HERE / "exports"

# --------------------------------------------------------------------------- the tree
# Every part goes to the one subassembly whose pattern matches its whole name.
TREE: dict[str, dict[str, str]] = {
    "01_Frame_Structure": {
        "01a_2020_Extrusions": r"extrusion_.*",
        "01b_Corner_Brackets_And_Feet": r"corner_bracket_.*|foot_tpu_.*|crossmember_cleat_.*",
        "01c_Fascia_And_Bezel": r"corner_fascia_.*|fascia_accent_.*|front_top_bezel|front_bezel_accent|front_logo_badge",
    },
    "02_Z_Stage_And_Bed": {
        "02a_Lower_Mounts_Dual_608ZZ_And_Belt": r"z_lower_mount_.*|bearing_608zz_.*|shim_8x12x05_.*|z_motor_.*|pulley_20t_.*|z_belt_.*",
        "02b_Leadscrews_And_Rods": r"leadscrew_.*|lock_collar_.*|smooth_rod_.*",
        "02c_Bed_HFrame_Yokes_And_Caps": r"bed_frame_.*|bed_yoke_.*|bed_spine_gusset|lm8luu_.*|brass_nut_.*|nut_float_ring_.*",
        "02d_Heated_Bed_And_PEI": r"heated_bed_plate|pei_.*|bed_insulation_foil|bed_spacer_.*|bed_corner_tab_.*",
        "02e_Upper_Rod_Clamps": r"z_upper_clamp_.*",
    },
    "03_CoreXY_Gantry": {
        "03a_Rear_AB_Motor_Mounts": r"ab_motor_mount_.*|motor_[ab]_.*|drive_pulley_.*",
        "03b_Front_Tensioners_And_Idlers": r"front_(idler|tensioner|spacer|shaft)_.*|tension_screw_.*",
        "03c_Linear_Rails_And_Carriages": r"[xy]_(rail|carriage).*",
        "03d_Split_XY_Joints_And_359mm_XBeam": r"xy_.*|dowel_.*|x_beam_2020",
        "03e_Dual_Plane_Belts": r"belt_[ab]_.*",
    },
    "04_Direct_Drive_Toolhead": {
        "04a_Backplate_And_Belt_Clamps": r"toolhead_backplate|m3_carriage_.*|toolhead_umbilical_cable_tie",
        "04b_TZV6_Hotend": r"hotend_.*|(washer_)?m2p5_hotend_.*",
        "04c_HGX_Lite_OpenBay_Extruder": r"toolhead_(extruder_body|motor_plate|tension_lever)|gear_.*|drive_shaft|idler_pin|lever_pivot_pin|tension_spring|"
                                         r"tension_thumbscrew|bearing_(mr63|needle)_.*|nema14_.*|ptfe_collet|m3_extruder_.*",
        "04d_5015_93mm2_Duct_And_Fans": r"toolhead_part_duct|blower_5015_.*|fan_3010_.*|m2p5_fan_.*|m3_duct_.*",
        "04e_Klicky_Probe_And_Dock": r"klicky_.*|m5_dock_.*",
        "04f_Magnetic_Front_Cowl": r"toolhead_front_cowl|toolhead_cowl_inlay|(cowl|body)_magnet_.*",
    },
    "05_Bambu_Spool_System": {
        "05a_Braced_Spool_Holder": r"spool_holder_bambu|M5_spool_holder_.*",
        "05b_Bambu_200mm_Spool_And_PTFE": r"bambu_spool_.*|filament_strand_.*|ptfe_(guide_bracket|tube_.*)|M5_ptfe_guide_.*",
    },
    "06_Electronics_And_Mains_Safety": {
        "06a_PSU_And_9p5mm_Barrier_Cover": r"electronics_tray|psu_.*|M5_tray_.*|M3_psu_cover_.*",
        "06b_5Tab_IEC_Inlet_Box": r"iec_.*|M3_iec_cover_.*",
        "06c_SKR_Pico_And_Fan": r"electronics_tray_mcu|mcu_fan_bracket|skr_pico_.*|M2p5_mcu_fan_.*|M3_mcu_fan_bracket_.*|M5_mcu_tray_.*",
        "06d_Bed_MOSFET_And_40A_Relay": r"mosfet_mount|bed_mosfet_module|bed_relay_.*|M5_mosfet_mount_.*|M5_bed_relay_.*",
        "06e_Cable_Strain_Reliefs_And_Cutoff": r"umbilical_mast_clamp|M5_umbilical_mast_.*|bed_cable_.*|M5_bed_cable_.*|bed_cutoff_.*|M5_bed_cutoff_clamp",
    },
    "07_Fasteners_And_Earth_Bonds": {
        "07a_Frame_And_Motion_Fasteners": r"M5_(bracket|foot|cleat|z_lower|z_upper|z_motor_mount|yoke|spine_gusset)_.*|M3_(z_motor|yoke_cap|nut_float|bed_screw)_.*|"
                                          r"m5_(motor_mount|front_mount|joint)_.*|m3_(motor|joint_plate|y_carriage)_.*",
        "07b_22x_PE_Earth_Bonds": r"earth_.*",
    },
}

# --------------------------------------------------------------------------- printed parts: name in the assembly -> STL file
_SIDE = {"L": "left", "R": "right"}
STL_OF = (
    (r"(corner_bracket_(?:lower|upper)|corner_fascia|foot_tpu)_[FR][LR]", r"\1"), (r"fascia_accent_[FR][LR]", "corner_fascia_accent"),
    (r"crossmember_cleat_([LR])", lambda m: f"crossmember_cleat_{_SIDE[m[1]]}"),
    (r"z_lower_mount_front_(l)eft|z_lower_mount_front_(r)ight", lambda m: f"z_lower_mount_f{m[1] or m[2]}"),
    (r"z_upper_clamp_front_.*", "z_upper_clamp_front"), (r"bed_cable_(anchor_column|clamp_spine)", "bed_cable_clamp"),
    (r"bed_yoke_front_left", "bed_yoke_front"), (r"bed_yoke_front_right", "bed_yoke_front_mirrored"),
    (r"(bed_yoke_cap|nut_float_ring)_.*", r"\1"), (r"bed_corner_tab_\d", "bed_corner_tab"), (r"front_tensioner_block_left", "front_tensioner_block"),
)
V0 = {"psu_terminal_cover", "iec_inlet_cover", "iec_inlet_mount"}

# bought parts: name in the assembly -> BOM line
BOM_OF = (
    (r"extrusion_.*|bed_frame_.*|x_beam_2020", "FRM-01"), (r"[xy]_(rail|carriage).*", "XY-01"), (r"belt_[ab]_.*", "XY-02"), (r"drive_pulley_.*|pulley_20t_5mm_.*", "XY-03"),
    (r"xy_spacer_.*", "XY-05"), (r"front_spacer_.*", "XY-06"), (r"xy_idler_left_upper|xy_idler_right_lower", "XY-07"), (r"(xy|front)_idler_.*", "XY-04"),
    (r"leadscrew_.*", "Z-01"), (r"smooth_rod_.*", "Z-02"), (r"lm8luu_.*", "Z-03"), (r"pulley_20t_8mm_.*", "Z-04"), (r"z_belt_.*", "Z-05"),
    (r"bearing_608zz_.*", "Z-06"), (r"brass_nut_.*", "Z-07"), (r"lock_collar_.*", "Z-08"), (r"shim_8x12x05_.*", "Z-10"),
    (r"motor_[ab]_.*|z_motor_(front_cap|stator|rear_cap|shaft)", "MOT-01"), (r"nema14_.*|gear_motor_pinion", "MOT-02"), (r"hotend_.*", "TH-01"),
    (r"gear_.*|drive_shaft|idler_pin|lever_pivot_pin|bearing_(mr63|needle)_.*", "TH-02"), (r"blower_5015_.*", "TH-03"), (r"fan_3010_.*|skr_pico_fan_.*", "TH-04"),
    (r"klicky_probe_screw_.*", "FAS-28"), (r"klicky_d2f_.*", "TH-05"), (r".*_magnet_\d", "TH-06"), (r"ptfe_tube_.*", "TH-07"), (r"ptfe_collet", "TH-08"), (r"tension_spring", "TH-09"),
    (r"heated_bed_plate", "BED-01"), (r"pei_.*", "BED-02"), (r"bed_spacer_.*", "BED-03"), (r"bed_insulation_foil", "BED-04"), (r"M3_bed_screw_.*", "BED-05"),
    (r"skr_pico_.*", "ELE-01"), (r"psu_lrs350_24|psu_terminal_block", "ELE-02"), (r"iec_.*", "ELE-03"), (r"bed_mosfet_module", "ELE-07"),
    (r"bed_cutoff_ksd301_115c", "ELE-08"), (r"bed_relay_(40a|socket)", "ELE-18"), (r"earth_screw_.*", "FAS-11"), (r"earth_ring_washer_.*", "FAS-12"),
    (r"(front|xy)_shaft_nut_.*|front_tensioner_nut_.*|bed_relay_nut_m5", "FAS-08"), (r"(front|xy)_shaft_.*", "FAS-05"), (r"tension_screw_.*", "FAS-07"), (r"dowel_.*", "FAS-29"),
    (r"M3_yoke_cap_.*", "FAS-20"), (r"M3_nut_float_.*", "FAS-09"), (r"tension_thumbscrew", "FAS-19"), (r"m3_joint_plate_.*", "FAS-15"), (r"m3_extruder_[01]", "FAS-16"),
    (r"m3_motor_[ab]_.*|M3_mcu_fan_bracket_.*", "FAS-14"), (r"psu_screw_m4x8_.*", "FAS-24"), (r"psu_washer_m4_.*", "FAS-25"),
    (r"M2p5_mcu_fan_.*|m2p5_fan_.*", "FAS-27"), (r"m2p5_hotend_.*", "FAS-30"), (r"washer_m2p5_hotend_.*", "FAS-31"), (r"[Mm]5_.*", "FAS-06"), (r"[Mm]3_.*", "FAS-13"),
)
# in the model, but not a line of the BOM
OTHER = ((r"bambu_spool_.*|filament_strand_.*", {"source": "BUY", "vendor": "your own spool", "note": "not in the BOM"}),
         (r"toolhead_umbilical_cable_tie", {"source": "BUY", "vendor": "any", "note": "cable tie, not in the BOM"}))


def _rule(rules, name: str):
    return next(((v, m) for p, v in rules if (m := re.fullmatch(p, name))), (None, None))


@lru_cache(maxsize=1)
def bom() -> dict[str, dict]:
    with (PROJECT / "bom" / "BOM.csv").open(encoding="utf-8-sig", newline="") as f:
        return {r["Item_ID"]: r for r in csv.DictReader(f)}


def stl_of(name: str) -> str:
    """File name (without .stl) that a printed part is made from."""
    v, m = _rule(STL_OF, name)
    return name if m is None else v(m) if callable(v) else m.expand(v)


def material(stl: str) -> str:
    return "TPU 95A" if stl == "foot_tpu" else "UL 94 V-0 filament" if stl in V0 else "ASA"


def metadata(name: str, printed: bool) -> dict:
    """Where a part comes from. Raises if a printed part has no STL file or a bought part has no BOM line."""
    if printed:
        stl = stl_of(name)
        if not (OUT / "stl" / f"{stl}.stl").exists():
            raise ValueError(f"{name}: no file {stl}.stl")
        return {"source": "MAKE", "process": "FDM P1S", "material": material(stl), "stl": f"{stl}.stl"}
    other, _ = _rule(OTHER, name)
    if other:
        return dict(other)
    item, _ = _rule(BOM_OF, name)
    if item is None:
        raise ValueError(f"{name}: bought part without a BOM line")
    r = bom()[item]
    return {"source": "BUY", "vendor": r["Vendor"], "price": f"${float(r['Unit_Price_USD']):.2f} per order unit", "BOM": item, "item": r["Part_Name"]}


def place(name: str) -> tuple[str, str]:
    """(assembly, subassembly) of a part."""
    hits = [(a, s) for a, subs in TREE.items() for s, p in subs.items() if re.fullmatch(p, name)]
    if len(hits) != 1:
        raise ValueError(f"{name}: {'no subassembly' if not hits else f'named by {hits}'}")
    return hits[0]


def machine_parts() -> list[tuple]:
    """All (name, workplane, color key, printed) of the machine in the nominal pose."""
    import assembly as A
    return [p for ps in A.build_printer().values() for p in ps]


def build_groups(parts: list[tuple] | None = None) -> dict:
    from render_utils import PALETTE
    groups: dict = {a: {s: [] for s in subs} for a, subs in TREE.items()}
    for name, wp, color, printed in parts or machine_parts():
        a, s = place(name)
        groups[a][s].append((name, wp, PALETTE[color], metadata(name, printed)))
    return groups


# --------------------------------------------------------------------------- mates
def build_mates() -> list[dict]:
    """The joints that make the machine work: what turns, slides, meshes, and what is bolted flat to what."""
    X, Y, Z = [1, 0, 0], [0, 1, 0], [0, 0, 1]
    m: list[dict] = []

    def add(kind, a, b, name, **kw):
        m.append({"type": kind, "parts": [a, b], "name": name, **kw})

    # frame: bars butt against the columns, trim and feet sit on them
    for c, x, y in (("FL", "left", "front"), ("FR", "right", "front"), ("RR", "right", "rear"), ("RL", "left", "rear")):
        for lvl in ("bottom", "top"):
            add("coincident", f"extrusion_column_{c}", f"extrusion_x_{lvl}_{y}", f"{lvl} X bar butts on column {c}")
            add("coincident", f"extrusion_column_{c}", f"extrusion_y_{lvl}_{x}", f"{lvl} Y bar butts on column {c}")
        for lvl in ("lower", "upper"):
            add("coincident", f"corner_bracket_{lvl}_{c}", f"extrusion_column_{c}", f"{lvl} bracket {c} on its column")
        add("coincident", f"foot_tpu_{c}", f"extrusion_x_bottom_{y}", f"foot {c} under the frame")
    for x in ("left", "right"):
        add("coincident", "extrusion_base_crossmember", f"extrusion_y_bottom_{x}", f"crossmember on the {x} bottom bar")

    # Z stage: three stations
    for s in ("front_left", "front_right", "rear"):
        screw, rod = f"leadscrew_tr8x2_{s}", f"smooth_rod_8mm_{s}"
        for k in (1, 2):
            add("revolute", screw, f"bearing_608zz_{s}_{k}", f"screw {s} turns in 608ZZ no. {k}", axis=Z)
            add("concentric", f"bearing_608zz_{s}_{k}", f"z_lower_mount_{s}", f"608ZZ no. {k} in its pocket, {s}")
        add("coincident", f"bearing_608zz_{s}_1", f"bearing_608zz_{s}_2", f"608ZZ stacked in a pair, {s}")
        add("coincident", f"lock_collar_t8_8x14x7_{s}", f"shim_8x12x05_{s}_2", f"collar rests on the upper shim, {s}")
        add("concentric", f"pulley_20t_8mm_{s}", screw, f"belt pulley on screw {s}")
        add("concentric", f"brass_nut_{s}", screw, f"nut on screw {s}, 2 mm of travel per turn")
        add("concentric", rod, f"z_lower_mount_{s}", f"rod {s} in the lower mount")
        add("concentric", rod, f"z_upper_clamp_{s}", f"rod {s} in the upper clamp")
        add("concentric", f"lm8luu_{s}", rod, f"bearing {s} on its rod")
        add("slider", f"lm8luu_{s}", rod, f"bed slides on rod {s}", axis=Z, travel_mm=300)
        add("concentric", f"lm8luu_{s}", f"bed_yoke_{s}", f"bearing seat of yoke {s}")
        add("distance", f"bed_yoke_{s}", f"bed_yoke_cap_{s}", f"cap gap, {s}: the load is on the bearing, not on the split", value_mm=0.4)
    add("concentric", "pulley_20t_5mm_z_motor", "z_motor_shaft", "drive pulley on the Z motor")
    add("coincident", "z_motor_front_cap", "z_motor_mount", "Z motor flange on its mount")
    m.append({"type": "belt_tangent", "name": "1310 mm belt round all four Z pulleys",
              "parts": ["z_belt_gt2_1310", *(f"pulley_20t_8mm_{s}" for s in ("front_left", "front_right", "rear")), "pulley_20t_5mm_z_motor"]})
    for a, b in (("bed_frame_spine", "bed_frame_front_bar"), ("bed_frame_spine", "bed_frame_rear_bar"), ("bed_spine_gusset", "bed_frame_spine"),
                 ("heated_bed_plate", "pei_spring_steel_sheet"), ("heated_bed_plate", "bed_spacer_silicone_1")):
        add("coincident", a, b, f"{a} on {b}")

    # gantry
    for s, k in (("left", "a"), ("right", "b")):
        add("coincident", f"y_rail_{s}", f"extrusion_y_top_{s}", f"Y rail on the {s} top bar")
        add("slider", f"y_carriage_{s}", f"y_rail_{s}", f"Y axis, {s}", axis=Y, travel_mm=300)
        add("coincident", f"xy_joint_{s}", f"y_carriage_{s}", f"XY joint on the {s} carriage")
        add("coincident", f"motor_{k}_front_bell", f"ab_motor_mount_{s}", f"motor {k.upper()} flange on its mount")
        add("coincident", f"ab_motor_mount_{s}", f"extrusion_y_top_{s}", f"motor mount {s} on the top bar")
        add("concentric", f"drive_pulley_{k}", f"motor_{k}_shaft", f"drive pulley on motor {k.upper()}")
        add("coincident", f"front_idler_mount_{s}", f"extrusion_y_top_{s}", f"idler mount {s} on the top bar")
        for lvl in ("upper", "lower"):
            add("revolute", f"front_idler_{s}_{lvl}", f"front_shaft_{s}", f"front {lvl} idler, {s}", axis=Z)
        add("concentric", f"front_shaft_{s}", f"front_tensioner_block_{s}", f"idler shaft in tensioner {s}")
        add("slider", f"front_tensioner_block_{s}", f"front_idler_mount_{s}", f"belt tensioner {s}", axis=Y)
        for n in (0, 1):
            add("concentric", f"dowel_4x10_joint_{s}_{n}", f"xy_joint_plate_{s}", f"dowel {n} locates the joint plate, {s}")
    for s, lvl, n in (("left", "upper", 1), ("left", "lower", 2), ("right", "lower", 1), ("right", "upper", 2)):
        add("revolute", f"xy_idler_{s}_{lvl}", f"xy_shaft_{s}_{n}", f"XY joint idler, {s} {lvl}", axis=Z)
    add("coincident", "x_rail", "x_beam_2020", "X rail on the front face of the 359 mm beam")
    add("slider", "x_carriage", "x_rail", "X axis", axis=X, travel_mm=300)
    m.append({"type": "belt_tangent", "name": "belt A, Z = 456", "parts": ["belt_a_upper", "drive_pulley_a", "front_idler_left_upper", "front_idler_right_upper",
                                                                           "xy_idler_left_upper", "xy_idler_right_upper"]})
    m.append({"type": "belt_tangent", "name": "belt B, Z = 446", "parts": ["belt_b_lower", "drive_pulley_b", "front_idler_right_lower", "front_idler_left_lower",
                                                                           "xy_idler_right_lower", "xy_idler_left_lower"]})

    # toolhead
    add("coincident", "toolhead_backplate", "x_carriage", "backplate on the X carriage")
    add("coincident", "toolhead_extruder_body", "toolhead_backplate", "extruder on the top deck")
    add("coincident", "toolhead_motor_plate", "toolhead_extruder_body", "motor plate closes the open gear bay")
    add("concentric", "hotend_nozzle", "hotend_heatsink", "hotend on one axis")
    add("revolute", "gear_drive_hob", "drive_shaft", "drive gear on its pin", axis=Y)
    add("revolute", "gear_idler_hob", "idler_pin", "idler gear on its pin", axis=Y)
    add("revolute", "gear_compound", "bearing_mr63_0", "compound gear, front bearing", axis=Y)
    add("revolute", "gear_compound", "bearing_mr63_1", "compound gear, motor-side bearing", axis=Y)
    add("revolute", "toolhead_tension_lever", "lever_pivot_pin", "tension lever", axis=Y)
    add("concentric", "gear_motor_pinion", "nema14_axle", "10T pinion on the extruder motor")
    add("gear_ratio", "gear_motor_pinion", "gear_compound", "10T to 44T", ratio=4.4)
    add("gear_ratio", "gear_compound", "gear_drive_37t", "17T to 37T, 9.576 : 1 in all", ratio=round(37 / 17, 4))
    add("gear_ratio", "gear_drive_hob", "gear_idler_hob", "both filament gears turn at the same speed", ratio=1.0)
    for i in range(3):
        add("concentric", f"cowl_magnet_{i}", f"body_magnet_{i}", f"cowl magnet pair {i}")
    add("coincident", "klicky_dock", "extrusion_x_top_rear", "probe dock on the rear top bar")

    # spool and electronics
    add("coincident", "spool_holder_bambu", "extrusion_column_RR", "spool holder on the rear right column")
    add("coincident", "ptfe_guide_bracket", "extrusion_y_top_right", "filament guide on the right top bar")
    add("coincident", "electronics_tray", "psu_lrs350_24", "PSU on its tray")
    add("coincident", "skr_pico_pcb", "electronics_tray_mcu", "SKR Pico on its stand-offs")
    add("coincident", "electronics_tray", "extrusion_base_crossmember", "electronics tray on the crossmember")
    for a in ("mosfet_mount", "bed_relay_mount"):
        add("distance", a, "extrusion_base_crossmember", f"{a} on the crossmember, modelled with 0.2 mm of fit", value_mm=0.2)
    for i in range(1, 23):
        add("concentric", f"earth_screw_m5x6_{i:02d}", f"earth_ring_washer_{i:02d}", f"earth bond {i:02d}")
    return m


def export(out_dir: Path = OUT) -> dict:
    from pseries_kit import export_hierarchical_step
    parts = machine_parts()
    r = export_hierarchical_step(ROOT_NAME, build_groups(parts), Path(out_dir) / f"{ROOT_NAME}.step", mates=build_mates())
    v = r["verification"]
    if v["parts"] != len(parts) or v["solids"] != len(parts):
        raise RuntimeError(f"{v['parts']} parts and {v['solids']} solids in the file, {len(parts)} in the model")
    if r["mates_not_found_in_geometry"]:
        raise RuntimeError(f"mates that the solids do not have: {r['mates_not_found_in_geometry']}")
    return r


def main() -> int:
    if "--check" in sys.argv:
        from pseries_kit.step_tree import _check_mates, _collect
        g = build_groups()
        got = _check_mates(build_mates(), _collect(ROOT_NAME, g))
        for a, subs in g.items():
            print(a, sum(map(len, subs.values())), {s: len(v) for s, v in subs.items()})
        bad = [f"{x['id']} {x['type']} {x['parts']} {x['name']}" for x in got if x["geometry"] == "NOT FOUND"]
        print(f"{sum(len(v) for s in g.values() for v in s.values())} parts; {len(got)} mates, "
              f"{sum(x['geometry'] == 'confirmed' for x in got)} confirmed, {len(bad)} not found")
        print("\n".join(bad))
        return 1 if bad else 0
    r = export()
    v = r["verification"]
    print(f"{r['step']}: {r['size_mb']} MB, {v['schema']}, {len(TREE)} assemblies, {v['subassemblies'] - len(TREE)} subassemblies, {v['parts']} parts, "
          f"{v['solids']} solids, {v['volume_mm3'] / 1000:.1f} of {v['expected_volume_mm3'] / 1000:.1f} cm3; problems: {v['problems'] or 'none'}")
    print(f"{r['mates']} mates, not found in the geometry: {r['mates_not_found_in_geometry'] or 'none'}; {r['elapsed_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
