"""End-to-end self-test of pseries_kit on a small geared actuator.

    python pseries_kit/test_kit.py            # everything, writes pseries_kit/test_output/
    python pseries_kit/test_kit.py dfm path   # only some sections: step, dfm, path, pose, video

Every check is also shown something wrong and must say so. Exit code 0 only if all assertions hold.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

import cadquery as cq  # noqa: E402

OUT = HERE / "test_output"
ALU, DARK, STEEL, BRASS, GREEN, TEAL = (0.72, 0.75, 0.79), (0.16, 0.18, 0.21), (0.78, 0.80, 0.84), (0.82, 0.66, 0.25), (0.09, 0.34, 0.18), (0.12, 0.62, 0.56)
AX_Z, PINION_X = 40.0, -26.0            # shaft height; 15T + 37T at module 1 = 26 mm center distance


# =============================================================================
# The mechanism
# =============================================================================
def cyl_y(x, z, r, y0, y1):
    return cq.Workplane("XZ", origin=(x, y0, z)).circle(r).extrude(-(y1 - y0))


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def spur_gear(teeth: int, width: float, bore: float, turn_deg: float = 0.0, module: float = 1.0):
    """Trapezoid teeth with backlash, axis along Y through the origin. A tooth points to +X at turn 0."""
    pitch = module * teeth / 2
    pts = []
    for i in range(teeth):
        a = 2 * math.pi * i / teeth
        for r, half in ((pitch - 1.25 * module, 0.95), (pitch, 0.70), (pitch + module, 0.33)):
            pts.append((r, a - half * module / r))
        for r, half in ((pitch + module, 0.33), (pitch, 0.70), (pitch - 1.25 * module, 0.95)):
            pts.append((r, a + half * module / r))
    xy = [(r * math.cos(a + math.radians(turn_deg)), r * math.sin(a + math.radians(turn_deg))) for r, a in pts]
    return cq.Workplane("XZ", origin=(0, -width / 2, 0)).polyline(xy).close().circle(bore / 2).extrude(-width)


def side_plate(y0):
    p = box(-60, 34, y0, y0 + 7, 6, 66).edges("|Y and >Z").fillet(8)
    return p.cut(cyl_y(0, AX_Z, 11, y0, y0 + 7)).cut(cyl_y(PINION_X, AX_Z, 11, y0, y0 + 7))


def bearing(y0):
    ring = cyl_y(0, AX_Z, 11, y0, y0 + 7).cut(cyl_y(0, AX_Z, 4, y0, y0 + 7))
    return ring.cut(cyl_y(0, AX_Z, 9, y0, y0 + 0.6).cut(cyl_y(0, AX_Z, 6, y0, y0 + 0.6)))


def screw(x, y):
    return cq.Workplane("XY", origin=(x, y, 0)).circle(2).extrude(6).union(cq.Workplane("XY", origin=(x, y, -4)).circle(3.5).extrude(4))


def mechanism(crank_deg: float = 0.0, slide_mm: float = 0.0) -> dict:
    """Nested groups in the format of export_hierarchical_step. slide_mm lowers the cover, to provoke a clash."""
    base = box(-66, 40, -34, 34, 0, 6).edges("|Z").fillet(6)
    spots = [(x, y) for x in (-48, 24) for y in (-23.5, 23.5)]
    for x, y in spots:
        base = base.cut(cq.Workplane("XY", origin=(x, y, 0)).circle(2.2).extrude(6))
    wheel = spur_gear(37, 10, 8, crank_deg).translate((0, 0, AX_Z))
    pinion = spur_gear(15, 12, 5, -crank_deg * 37 / 15).translate((PINION_X, 0, AX_Z))
    # one catalog part made of two solids: the tree must keep it as one item
    motor = cq.Workplane(obj=cq.Compound.makeCompound([
        box(PINION_X - 17.5, PINION_X + 17.5, -67, -27, AX_Z - 17.5, AX_Z + 17.5).edges("|Y").chamfer(3).val(), cyl_y(PINION_X, AX_Z, 2.5, -27, 7).val()]))
    cover = box(-62, 36, -36, 36, 66, 70).union(box(-62, 36, 31, 36, 52, 66)).edges("|Z").fillet(2).translate((0, 0, -slide_mm))
    pcb = box(-20, 28, -14, 14, 6, 7.6).cut(cq.Workplane("XY", origin=(-16, 0, 6)).circle(1.6).extrude(2))
    buy = {"source": "BUY", "process": "COTS"}
    return {
        "01_Frame": {
            "01a_Plates": [("base_plate", base, ALU, {"source": "MAKE", "process": "CNC", "material": "6061-T6"}),
                           ("side_plate_front", side_plate(-27), DARK, {"source": "MAKE", "process": "FDM", "material": "ASA"}),
                           ("side_plate_rear", side_plate(20), DARK, {"source": "MAKE", "process": "FDM", "material": "ASA"})],
            "01b_Fasteners": [(f"screw_m4_{i + 1}", screw(x, y), STEEL, {**buy, "vendor": "Example Fasteners", "price": 0.12}) for i, (x, y) in enumerate(spots)]},
        "02_Drive": {
            "02a_Motor": [("motor", motor, DARK, {**buy, "vendor": "Example Motors", "sku": "EM-35", "price": 14.90}),
                          ("pinion_15t", pinion, BRASS, {"source": "MAKE", "process": "CNC", "material": "CuZn39Pb3"})],
            "02b_Output": [("bearing_front", bearing(-27), STEEL, {**buy, "price": 1.10}), ("bearing_rear", bearing(20), STEEL, {**buy, "price": 1.10}),
                           ("output_shaft", cyl_y(0, AX_Z, 4, -30, 46), STEEL, {**buy, "price": 2.40}),
                           ("wheel_37t", wheel, TEAL, {"source": "MAKE", "process": "FDM", "material": "PA-CF"})]},
        "03_Electronics": [("control_pcb", pcb, GREEN, {"source": "MAKE", "process": "PCB"}),
                           ("cover", cover, TEAL, {"source": "MAKE", "process": "SHEET", "material": "1.0 mm steel"})],
    }


def build_pose(crank_deg: float = 0.0, slide_mm: float = 0.0):
    """Entry point for parallel_pose_clash_check."""
    return mechanism(crank_deg, slide_mm)


def place_pose(crank_deg: float = 0.0, slide_mm: float = 0.0) -> dict:
    """The same motion as rigid moves of build_pose(), for the faster placer mode. The cover comes back as a new shape."""
    def turn(x, a):                                                 # positive = from +X towards +Z, about an axis along Y
        c = cq.Vector(x, 0, AX_Z)
        return cq.Location(c) * cq.Location(cq.Vector(), cq.Vector(0, 1, 0), -a) * cq.Location(-c)
    return {"wheel_37t": turn(0, crank_deg), "pinion_15t": turn(PINION_X, -crank_deg * 37 / 15),
            "cover": mechanism(0, slide_mm)["03_Electronics"][1][1]}


MATES = [
    {"type": "coincident", "parts": ["base_plate", "side_plate_front"], "note": "foot of the plate on the base"},
    {"type": "distance", "parts": ["side_plate_front", "side_plate_rear"], "value_mm": 40.0},
    {"type": "concentric", "parts": ["bearing_front", "side_plate_front"]},
    {"type": "concentric", "parts": ["output_shaft", "wheel_37t"]},
    {"type": "revolute", "parts": ["output_shaft", "bearing_rear"], "axis": [0, 1, 0]},
    {"type": "gear_ratio", "parts": ["pinion_15t", "wheel_37t"], "ratio": "37:15"},
    {"type": "slider", "parts": ["motor", "side_plate_front"], "axis": [0, 1, 0], "limits_mm": [0, 60]},
]


# =============================================================================
# Bookkeeping
# =============================================================================
RESULTS: list[dict] = []
BENCH: dict[str, object] = {}


def expect(ok, what: str, detail="") -> None:
    RESULTS.append({"check": what, "pass": bool(ok), "detail": str(detail)})
    print(f"  {'PASS' if ok else 'FAIL'}  {what}" + (f": {detail}" if detail != "" else ""), flush=True)


def raises(kind, fn, text: str = "") -> bool:
    try:
        fn()
    except kind as e:
        return text in str(e)
    return False


# =============================================================================
# 1. STEP tree
# =============================================================================
def test_step():
    from OCP.STEPCAFControl import STEPCAFControl_Reader  # noqa: F401  (the reader used by read_step_tree)
    from pseries_kit import export_hierarchical_step, read_step_tree, verify_step_tree
    g = mechanism()
    f = OUT / "step" / "geared_actuator.step"
    r = export_hierarchical_step("Geared_Actuator", g, f, mates=MATES)
    v = r["verification"]
    BENCH["step_export_and_verify_s"] = r["elapsed_s"]
    expect(v["ok"] and v["schema"] == "AP214", "STEP AP214 written and read back", f"{r['size_mb']} MB, {r['elapsed_s']} s")
    expect((v["subassemblies"], v["parts"], v["solids"]) == (7, 15, 16), "7 subassemblies, 15 parts, 16 solids", v)
    tree = read_step_tree(f)
    names = {c["name"]: [x["name"] for x in c["children"]] for c in tree["children"]}
    expect(tree["name"] == "Geared_Actuator" and names["01_Frame"] == ["01a_Plates", "01b_Fasteners"] and names["02_Drive"] == ["02a_Motor", "02b_Output"]
           and names["03_Electronics"] == ["control_pcb", "cover"], "labels nest as given", names)
    n = len(cq.importers.importStep(str(f)).solids().vals())
    expect(n == 16, "plain importStep sees the same solids", n)
    wrong = mechanism()
    wrong["02_Drive"]["02b_Output"][2] = ("output_shaft", cyl_y(0, AX_Z, 4, -30, 46).translate((0, 0.5, 0)), DARK, {})
    p = verify_step_tree(f, "Geared_Actuator", wrong)["problems"]
    expect(len(p) == 2 and "center" in p[0] and "color" in p[1], "a part moved 0.5 mm and recolored is reported", p)
    moved = mechanism()
    moved["01_Frame"]["01a_Plates"].append(moved["03_Electronics"].pop())
    expect(not verify_step_tree(f, "Geared_Actuator", moved)["ok"], "a part in the wrong subassembly is reported")
    m = json.loads(Path(r["mates_json"]).read_text(encoding="utf-8"))
    state = [x["geometry"] for x in m["mates"]]
    expect(state == ["confirmed"] * 5 + ["not measurable"] * 2, "mates measured on the solids", state)
    bad = export_hierarchical_step("Geared_Actuator", g, OUT / "step" / "wrong_mate" / "a.step", mates=[
        {"type": "concentric", "parts": ["motor", "output_shaft"]}, {"type": "distance", "parts": ["side_plate_front", "side_plate_rear"], "value_mm": 39}])
    expect(bad["mates_not_found_in_geometry"] == ["M001", "M002"], "mates that the geometry contradicts are flagged", bad["mates_not_found_in_geometry"])
    expect(raises(ValueError, lambda: export_hierarchical_step("A", g, f, mates=[{"type": "concentric", "parts": ["motor", "nope"]}]), "no such part"), "a mate to an unknown part is refused")
    twice = {"X": g["01_Frame"]["01a_Plates"], "Y": g["01_Frame"]["01a_Plates"][:1]}
    expect(raises(ValueError, lambda: export_hierarchical_step("A", twice, f), "unique"), "duplicate part names are refused")
    md = Path(r["tree_md"]).read_text(encoding="utf-8")
    expect("02b_Output/  (4 parts)" in md and "wheel_37t" in md, "ASSEMBLY_TREE.md written")


# =============================================================================
# 2. Makeability
# =============================================================================
def test_dfm():
    import trimesh

    from pseries_kit import FdmProfile, parallel_dfm_check
    from pseries_kit._fdm import interlayer, slice_metrics
    prof = FdmProfile()

    def bx(x0, x1, y0, y1, z0, z1):
        return trimesh.creation.box((x1 - x0, y1 - y0, z1 - z0)).apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))

    def met(*b):
        return slice_metrics(trimesh.util.concatenate(b), prof)[0]

    def near(got, want, tol, what):
        expect(abs(got - want) <= tol, what, f"{got:g}, known answer {want:g} ± {tol:g}")

    # shapes with known answers
    near(met(bx(0, 5, 0, 10, 0, 10), bx(25, 30, 0, 10, 0, 10), bx(0, 30, 0, 10, 10, 13))["bridges"]["max_span_mm"], 20, 0.8, "bridge span, mm")
    c = met(bx(0, 10, 0, 10, 0, 10), bx(0, 18, 0, 10, 10, 13))["cantilevers"]["worst"][0]
    near(c["reach_mm"], 8, 0.4, "cantilever reach, mm")
    near(met(bx(0, 10, 0, 10, 0, 10), bx(20, 24, 0, 5, 4, 10))["islands"]["worst"][0]["area_mm2"], 20, 1, "mid-air start, mm2")
    near(met(bx(0, 20, 0, 1.0, 0, 6), bx(0, 20, 1.0, 1.001, 0, 0.01))["thin_walls"]["min_persistent_mm"], 1.0, 0.15, "thin wall, mm")
    s = slice_metrics(bx(-5, 5, -5, 5, 0, 60), prof)[1]
    near(interlayer(s, {"name": "t", "F": [10, 0, 0], "P": [0, 0, 55], "z": [5, 50], "free": "above", "sustained": True}, prof)["sigma_z_nominal_mpa"], 3.0, 0.1, "bending stress, MPa")

    # six files: four good, two bad for a known reason
    d = OUT / "stl"
    d.mkdir(parents=True, exist_ok=True)
    flat = side_plate(0).rotate((0, 0, 0), (1, 0, 0), 90)
    shapes = {
        "enclosure_tall": cq.Workplane("XY").box(140, 110, 90, centered=(True, True, False)).edges("|Z").fillet(8).faces(">Z").shell(-3),
        "gear_blank_large": spur_gear(60, 40, 12, module=2.0).rotate((0, 0, 0), (1, 0, 0), 90),
        "side_plate": flat,
        "cone_post": cq.Workplane("XY").circle(45).workplane(offset=80).circle(14).loft(),
        "bad_mushroom": cq.Workplane("XY").circle(15).extrude(40).faces(">Z").workplane().circle(45).extrude(8),
        "bad_oversize_rail": cq.Workplane("XY").box(420, 30, 20),
    }
    for f in d.glob("*.stl"):
        f.unlink()
    for n, w in shapes.items():
        cq.exporters.export(w, str(d / f"{n}.stl"), tolerance=0.02, angularTolerance=0.1)
    (d / "bad_not_a_mesh.stl").write_text("nothing here")
    cores = os.cpu_count() or 2
    one = parallel_dfm_check(d, max_workers=1)
    many = parallel_dfm_check(d, max_workers=cores)
    auto = parallel_dfm_check(d)
    batch = [f for f in sorted(d.glob("*.stl")) if f.stem != "bad_not_a_mesh"] * 16
    long1, long8 = parallel_dfm_check(batch, max_workers=1), parallel_dfm_check(batch, max_workers=cores)
    BENCH["dfm_6_stl"] = {"one_process_s": one["elapsed_s"], "parallel_s": many["elapsed_s"], "automatic_s": auto["elapsed_s"], "automatic_workers": auto["workers"],
                          "note": "so small a batch that starting workers costs more than it saves; the automatic mode stays in one process"}
    BENCH["dfm_96_stl"] = {"one_process_s": long1["elapsed_s"], "parallel_s": long8["elapsed_s"], "workers": long8["workers"], "speedup": round(long1["elapsed_s"] / long8["elapsed_s"], 1)}
    verdict = {r["stl"][:-4]: r["verdict"] for r in many["parts"]}
    why = {r["stl"][:-4]: "; ".join(r["fail"]) for r in many["parts"]}
    expect(all((verdict[n] == "FAIL") == n.startswith("bad_") for n in verdict) and not many["ok"], "good parts pass, bad parts fail", verdict)
    expect("cantilever 29." in why["bad_mushroom"] and "does not fit" in why["bad_oversize_rail"] and "check failed" in why["bad_not_a_mesh"], "each for the right reason", why)
    for r in one["parts"] + many["parts"]:
        r.pop("check_s")
    expect(one["parts"] == many["parts"], "parallel and single-process results are identical", BENCH["dfm_6_stl"])
    expect(auto["workers"] == 1, "the automatic mode keeps so small a batch in one process", f"{auto['elapsed_s']} s")
    expect(long8["elapsed_s"] < long1["elapsed_s"], "a batch of 96 is faster in parallel", BENCH["dfm_96_stl"])


# =============================================================================
# 3. Insertion paths
# =============================================================================
def test_path():
    from pseries_kit import check_build_sequence, check_insertion_path
    gear = spur_gear(37, 8, 8).rotate((0, 0, 0), (1, 0, 0), 90).translate((0, 0, 14))
    open_bay = cq.Workplane("XY").box(60, 60, 40, centered=(True, True, False)).cut(cq.Workplane("XY", origin=(0, 0, 5)).circle(22).extrude(40))
    closed = open_bay.union(cq.Workplane("XY", origin=(0, 0, 36)).rect(60, 60).circle(15).extrude(4))
    check_insertion_path(gear, open_bay, (0, 0, 1), 60)             # first call compiles or loads the kernels
    a = check_insertion_path(gear, open_bay, (0, 0, 1), 60)
    b = check_insertion_path(gear, closed, (0, 0, 1), 60)
    fast = [min(r["elapsed_s"], *(check_insertion_path(gear, h, (0, 0, 1), 60)["elapsed_s"] for _ in range(2))) for r, h in ((a, open_bay), (b, closed))]
    BENCH["insertion_path_s"] = {"open": fast[0], "trapped": fast[1]}
    expect(a["status"] == "clear" and a["max_overlap_mm3"] == 0, "open bay: 37T gear comes out", f"{a['elapsed_s']} s")
    expect(b["status"] == "trapped" and abs(b["first_contact_mm"] - 18) < 0.3, "30 mm mouth: 37T gear is trapped", f"contact after {b['first_contact_mm']} mm (drawn 18), {b['max_overlap_mm3']} mm3, {b['elapsed_s']} s")
    expect(max(fast) < 1, "each under 1 second", BENCH["insertion_path_s"])
    whole = check_insertion_path(gear, closed, (0, 0, 1), 60, full_profile=True)
    expect(whole["status"] == b["status"] and whole["first_contact_mm"] == b["first_contact_mm"] and all(p["overlap_mm3"] is not None for p in whole["positions"]),
           "stopping at the first contact gives the verdict of the full profile", f"{whole['elapsed_s']} s in full")
    expect(check_insertion_path(gear, closed, (0, 0, 1), 15)["ok"], "the same gear is free for the first 15 mm")
    # a lip thinner than one step: positions every 10 mm all miss it
    disc = cq.Workplane("XY").circle(10).extrude(2)
    lip = cq.Workplane("XY", origin=(0, 0, 14.5)).rect(40, 40).circle(9).extrude(0.6)
    r = check_insertion_path(disc, lip, (0, 0, 1), 120, full_profile=True)
    even = [p["overlap_mm3"] for p in r["positions"] if p["mm"] % 10 == 0]
    expect(r["status"] == "trapped" and not any(even), "a 0.6 mm lip between two steps is found", f"13 even positions all read 0, contact found at {r['first_contact_mm']} mm (drawn 12.5)")
    pin = cq.Workplane("XY").circle(4).extrude(20)
    block = cq.Workplane("XY").box(20, 20, 20, centered=(True, True, False)).cut(pin)
    expect(check_insertion_path(pin, block, (0, 0, 1), 40)["status"] == "clear", "a pin in a bore of the same size is not a false alarm")
    r = check_insertion_path(cq.Workplane("XY").circle(4.1).extrude(20), block, (0, 0, 1), 40)
    expect(r["status"] == "interferes" and abs(r["installed_overlap_mm3"] - math.pi * (4.1 ** 2 - 16) * 20) < 0.05, "a press fit is reported as such", f"{r['installed_overlap_mm3']} mm3")
    seq = check_build_sequence(build_steps())
    BENCH["build_sequence_s"] = {"steps": len(seq["steps"]), "elapsed_s": seq["elapsed_s"], "workers": seq["workers"]}
    expect(seq["ok"] and seq["summary"]["clear"] == len(seq["steps"]), "every step of the actuator build is clear", seq["summary"])
    late = build_steps()
    late.append(late.pop(3))                                        # shaft and wheel last, with both plates already standing
    seq = check_build_sequence(late)
    expect([s["part_label"] for s in seq["steps"] if not s["ok"]] == [late[-1]["part_label"]], "wheel fitted after the rear plate is caught",
           {s["part_label"]: s["status"] for s in seq["steps"] if not s["ok"]})
    # a plate and then its two screws, each along its own axis: one step with three moves
    plate = cq.Workplane("XY").box(40, 40, 5, centered=(True, True, False)).faces(">Z").workplane().hole(4).cut(cq.Workplane("YZ").center(12, 2.5).circle(1).extrude(30))
    base = cq.Workplane("XY", origin=(0, 0, -20)).box(40, 40, 20, centered=(True, True, False)).cut(cq.Workplane("XY", origin=(0, 0, -20)).circle(2).extrude(20))
    down = cq.Workplane("XY", origin=(0, 0, -8)).circle(2).extrude(13).union(cq.Workplane("XY", origin=(0, 0, 5)).circle(4).extrude(3))
    side = cq.Workplane("YZ", origin=(12, 0, 0)).center(12, 2.5).circle(1).extrude(8).union(cq.Workplane("YZ", origin=(20, 0, 0)).center(12, 2.5).circle(2).extrude(2))
    c = (0.5, 0.5, 0.5)

    def with_moves(side_vec):
        return check_build_sequence([{"part_label": "Base", "insertion_vector": (0, 0, 50), "parts": [(base, c)]},
                                     {"part_label": "Plate and screws", "insertion_vector": (0, 0, 50), "moves": [
                                         {"insertion_vector": (0, 0, 50), "parts": [(plate, c)]}, {"insertion_vector": (0, 0, 30), "parts": [(down, c)]},
                                         {"insertion_vector": side_vec, "parts": [(side, c)]}]}])["steps"][1]
    good, bad = with_moves((30, 0, 0)), with_moves((0, 0, 30))
    expect(good["status"] == "clear" and [m["status"] for m in good["moves"]] == ["clear"] * 3, "a step with three moves: each goes in along its own axis", good["status"])
    expect(bad["status"] == "trapped" and [m["status"] for m in bad["moves"]] == ["clear", "clear", "trapped"], "a cross screw pulled the wrong way fails its step", [m["status"] for m in bad["moves"]])
    # a ring on a pin with a lip: blocked straight off, free when it is first lifted to the pin axis
    pin = cq.Workplane("YZ").circle(5).extrude(20).union(cq.Workplane("YZ", origin=(20, 0, 0)).circle(8).extrude(2))
    ring = cq.Workplane("YZ", origin=(4, 0, -4.9)).circle(14).circle(10).extrude(8)
    ways = [check_build_sequence([{"part_label": "Pin", "insertion_vector": (0, 0, 50), "parts": [(pin, (0, 0, 0))]},
                                  {"part_label": "Ring", "insertion_vector": out, "parts": [(ring, (0, 0, 0))], **via}])["steps"][1]
            for out, via in (((40, 0, 0), {}), ((40, 0, 4.9), {"via": [(0, 0, 4.9)]}), ((40, 0, 9), {"via": [(0, 0, 9)]}))]
    expect([w["status"] for w in ways] == ["trapped", "clear", "trapped"], "a way with a waypoint: every leg is checked", [w["status"] for w in ways])


# =============================================================================
# 4. Poses
# =============================================================================
def test_pose():
    from pseries_kit import parallel_pose_clash_check
    mesh = [(r"^pinion_", r"^wheel_", 1.0)]
    poses = [(f"crank {a}", {"crank_deg": a}) for a in (0, 2, 4, 6)]
    t = time.perf_counter()
    one = parallel_pose_clash_check(__file__, poses, mesh, max_workers=1)
    t1 = time.perf_counter() - t
    many = parallel_pose_clash_check(__file__, poses, mesh)
    BENCH["pose_check_4_poses"] = {"one_worker_s": round(t1, 2), "parallel_s": many["elapsed_s"], "pairs_checked": many["pairs_checked"], "pairs_computed": many["pairs_computed"]}
    expect(many["ok"], "4 poses are free of clashes", {k: v["clashes"] or v["errors"] for k, v in many["poses"].items()})
    expect(many["pairs_computed"] < many["pairs_checked"], "pairs that do not move are measured once", BENCH["pose_check_4_poses"])
    strip = lambda r: {k: {x: y for x, y in v.items() if x != "build_s"} for k, v in r["poses"].items()}  # noqa: E731
    expect(strip(one) == strip(many), "one worker and many give the same answer")
    placed = parallel_pose_clash_check(__file__, poses, mesh, placer="place_pose")
    BENCH["pose_check_4_poses"]["placer_s"] = placed["elapsed_s"]
    expect(strip(placed) == strip(many), "building once and moving the parts gives the same answer", f"{placed['elapsed_s']} s")
    bad = parallel_pose_clash_check(__file__, [("cover too low", {"slide_mm": 2}), ("no such argument", {"nope": 1})], mesh)
    hit = {c[:2] for c in bad["poses"]["cover too low"]["clashes"]}
    expect(not bad["ok"] and hit == {("cover", "side_plate_front"), ("cover", "side_plate_rear")}, "a cover 2 mm into the plates is caught", bad["poses"]["cover too low"]["clashes"])
    expect(not bad["poses"]["no such argument"]["ok"] and bad["poses"]["no such argument"]["errors"], "a pose that cannot be built is an error, not a pass")


# =============================================================================
# 5. Video
# =============================================================================
def build_steps(dfm: dict | None = None) -> list[dict]:
    """dfm: {part name: result of parallel_dfm_check}. Without it the cards say that nothing was checked."""
    dfm = dfm or {}
    p = {leaf[0]: leaf for g in mechanism().values() for v in (g.values() if isinstance(g, dict) else [g]) for leaf in v}

    def step(names, vec, az, el, group, label, **kw):
        return {"group_name": group, "part_label": label, "insertion_vector": vec, "camera_azimuth": az, "camera_elevation": el,
                "parts": [(p[n][1], p[n][2]) for n in names], **kw}

    fdm = {"source_type": "MAKE", "process": "FDM"}
    steps = [
        step(["base_plate"], (0, 0, 80), -60, 30, "01 Frame", "Base plate", source_type="MAKE", process="CNC", tags=["6061-T6"], callout="Flat on the bench"),
        step(["side_plate_front", "bearing_front"], (0, 0, 90), -60, 25, "01 Frame", "Front plate with bearing", **fdm, dfm=dfm.get("side_plate"), tags=["ASA"], callout="608 bearing already pressed in; foot on the base"),
        step(["screw_m4_1", "screw_m4_3"], (0, 0, -50), -60, -25, "01 Frame", "M4×10 screw", qty=2, source_type="BUY", vendor="Example Fasteners", price=0.24, callout="From below into the front plate"),
        step(["output_shaft", "wheel_37t"], (0, 90, 0), 50, 25, "02 Drive", "Output shaft with 37T wheel", **fdm, dfm=dfm.get("wheel_37t"), tags=["PA-CF"], callout="Slides into the front bearing"),
        step(["side_plate_rear", "bearing_rear"], (0, 80, 0), 55, 25, "01 Frame", "Rear plate with bearing", **fdm, dfm=dfm.get("side_plate"), tags=["ASA"], callout="Bearing over the shaft end"),
        step(["screw_m4_2", "screw_m4_4"], (0, 0, -50), 50, -25, "01 Frame", "M4×10 screw", qty=2, source_type="BUY", vendor="Example Fasteners", price=0.24, callout="From below into the rear plate"),
        step(["motor", "pinion_15t"], (0, -90, 0), -65, 20, "02 Drive", "Motor with 15T pinion", source_type="BUY", vendor="Example Motors", sku="EM-35", price=14.90, callout="Pinion passes the 22 mm bore and meshes with the wheel"),
        step(["control_pcb"], (90, 0, 0), 20, 25, "03 Electronics", "Control board", source_type="MAKE", process="PCB", callout="Slides in between the plates"),
        step(["cover"], (0, 0, 90), -50, 30, "03 Electronics", "Cover", source_type="MAKE", process="SHEET", tags=["1.0 mm steel"], callout="Drops over both plates"),
    ]
    return [{"step_num": i + 1, **s} for i, s in enumerate(steps)]


def test_video():
    import subprocess

    from pseries_kit import check_build_sequence, parallel_dfm_check, render_piece_by_piece_video
    d = OUT / "video"
    d.mkdir(parents=True, exist_ok=True)
    for name, w in (("side_plate", side_plate(0)), ("wheel_37t", spur_gear(37, 10, 8))):
        cq.exporters.export(w.rotate((0, 0, 0), (1, 0, 0), 90), str(d / f"{name}.stl"), tolerance=0.02)
    dfm = {r["stl"][:-4]: r for r in parallel_dfm_check(d)["parts"]}
    expect({r["verdict"] for r in dfm.values()} == {"PASS"}, "the DFM badges come from a real check", {k: v["verdict"] for k, v in dfm.items()})
    steps = build_steps(dfm)
    proof = check_build_sequence(steps)
    f = d / "geared_actuator_4s.mp4"
    r = render_piece_by_piece_video(steps, f, "Geared Actuator", "Piece by piece, in build order", step_seconds=3.2 / 9, intro_seconds=0.3, outro_seconds=0.5, path_results=proof)
    p = r["probe"]
    BENCH["video_4s"] = {k: r[k] for k in ("frames", "tessellate_s", "render_s", "render_fps", "elapsed_s", "size_mb")}
    expect((p["video"], p["width"], p["height"], p["pix_fmt"], p["fps"]) == ("h264", 1920, 1080, "yuv420p", "30/1"), "ffprobe: H.264 1920x1080 yuv420p 30 fps", p)
    expect(p["audio"] == "aac" and p["faststart"] and abs(p["seconds"] - 4.0) < 0.1 and p["frames"] == 120, "ffprobe: AAC, faststart, 4.0 s, 120 frames", f"{p['seconds']} s, {p['frames']} frames, {BENCH['video_4s']}")
    vol = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
    peak = float(vol.split("max_volume:")[1].split("dB")[0])
    expect(-25 < peak < -3, "the sound track has sound and does not clip", f"peak {peak} dB")
    from PIL import Image, ImageStat
    im = Image.open(r["contact_sheet"])
    cells = [ImageStat.Stat(im.crop((x * im.width // 3, y * im.height // 3, (x + 1) * im.width // 3, (y + 1) * im.height // 3)).convert("L")).stddev[0] for y in range(3) for x in range(3)]
    expect(min(cells) > 8, "3 x 3 contact sheet, no blank frame", f"{im.size}, contrast {min(cells):.0f} to {max(cells):.0f}")
    expect(raises(ValueError, lambda: render_piece_by_piece_video([{**steps[0], "insertion_vector": (0, 0, 0)}], f, "", ""), "insertion_vector"), "a step without a direction is refused")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    sections = {"step": test_step, "dfm": test_dfm, "path": test_path, "pose": test_pose, "video": test_video}
    want = sys.argv[1:] or list(sections)
    for name in want:
        print(f"\n[{name}]", flush=True)
        t = time.perf_counter()
        try:
            sections[name]()
        except Exception as e:
            import traceback
            traceback.print_exc()
            expect(False, f"{name} section ran to the end", f"{type(e).__name__}: {e}")
        BENCH[f"section_{name}_s"] = round(time.perf_counter() - t, 1)
    good = sum(r["pass"] for r in RESULTS)
    (OUT / "test_report.json").write_text(json.dumps({"passed": good, "total": len(RESULTS), "benchmarks": BENCH, "checks": RESULTS}, indent=1), encoding="utf-8")
    print(f"\n{good}/{len(RESULTS)} checks passed\n{json.dumps(BENCH, indent=1)}")
    return 0 if good == len(RESULTS) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
