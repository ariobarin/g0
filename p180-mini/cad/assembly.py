"""P180 Mini: full assembly, poses, exports and studio renders.

    python cad/assembly.py --all          STLs, STEP, mates, GLBs, renders
    python cad/assembly.py --stl | --step | --glb | --render

build_pose() and place() are what verify_p180.py uses: all parts once, then one cq.Location per moving part and pose.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
from functools import lru_cache
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
for p in (str(HERE), str(ROOT)):
    if p not in sys.path:
        sys.path.append(p)

import frame_base  # noqa: E402
import toolhead  # noqa: E402
import xz_arm  # noqa: E402
import y_bed  # noqa: E402
from p180_hw import ARM, BED, FAST, HEAD, P, PALETTE, STATIC, TREE_ORDER, Part, one_solid  # noqa: E402

EXPORTS = HERE / "exports"
STEP = EXPORTS / "P180_Mini_Full_Assembly.step"


# =============================================================================
# Model
# =============================================================================
@lru_cache
def all_parts() -> list[Part]:
    out = [*frame_base.parts(), *y_bed.parts(), *xz_arm.parts(), *toolhead.parts(), *toolhead.flexible()]
    names = [p.name for p in out]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ValueError(f"repeated part names: {dup}")
    return out


def rigid() -> list[Part]:
    return [p for p in all_parts() if not p.flexible]


def build_pose() -> list[tuple]:
    """Every rigid part at X0 Y0 Z0, for pseries_kit.parallel_pose_clash_check."""
    return [(p.name, p.shape) for p in rigid()]


def offset(p: Part, x=0.0, y=0.0, z=0.0) -> tuple[float, float, float]:
    """x, z: nozzle position; y: bed position (carriage coordinate, + to the rear)."""
    return {STATIC: (0, 0, 0), BED: (0, y, 0), ARM: (0, 0, z), HEAD: (x, 0, z)}[p.motion]


def place(x=0.0, y=0.0, z=0.0) -> dict[str, cq.Location]:
    return {p.name: cq.Location(cq.Vector(*offset(p, x, y, z))) for p in rigid() if p.motion != STATIC}


XM, YM, ZT = P.X_MECH, P.Y_MECH, P.Z_STOP                    # ZT: upper Z carriage against z_top_cap
POSES = [
    ("home_X0_Y0_Z0", dict(x=0, y=0, z=0)),
    ("centre_Z90", dict(x=0, y=0, z=90)),
    ("X_min_bed_front_Z0", dict(x=-XM, y=-YM, z=0)),
    ("X_max_bed_front_Z0", dict(x=XM, y=-YM, z=0)),
    ("X_min_bed_rear_Z0", dict(x=-XM, y=YM, z=0)),
    ("X_max_bed_rear_Z0", dict(x=XM, y=YM, z=0)),
    ("X_min_bed_front_Ztop", dict(x=-XM, y=-YM, z=ZT)),
    ("X_max_bed_front_Ztop", dict(x=XM, y=-YM, z=ZT)),
    ("X_min_bed_rear_Ztop", dict(x=-XM, y=YM, z=ZT)),
    ("X_max_bed_rear_Ztop", dict(x=XM, y=YM, z=ZT)),
    ("print_corner_Z20", dict(x=90, y=-90, z=20)),
    ("print_corner_Z140", dict(x=-90, y=90, z=140)),
]


# =============================================================================
# STL export, in print orientation
# =============================================================================
UP_Y, DOWN_Y, X_DOWN, LEFT_DOWN, FLIP, ASIS = ((1, 0, 0), 90), ((1, 0, 0), -90), ((0, 1, 0), 90), ((0, 1, 0), -90), ((1, 0, 0), 180), None
PRINTED = {                                      # name: (shape, turn that puts the chosen face on the bed, reason)
    "motor_mount": (y_bed.motor_mount, ASIS, "lower edge down: flange, end wall and web are one U loop, belt pull in every layer"),
    "belt_end_cap": (y_bed.belt_end_cap, ASIS, "belt side down: clevis cheeks loop round the axle, belt pull in every layer"),
    "z_motor_mount": (xz_arm.z_motor_mount, DOWN_Y, "rear wall down: fork and tower flange are walls of one profile"),
    "z_top_cap": (xz_arm.z_top_cap, FLIP, "roof down: lip and legs are walls, a carriage against the lip presses the layers together"),
    "z_bracket": (xz_arm.z_bracket, LEFT_DOWN, "left end down: arm moment and nut load bend plate and lobe in their own layers"),
    "toolhead_plate": (toolhead.toolhead_plate, X_DOWN, "right side down: hotend and extruder weight in the layers"),
    "hotend_clamp": (toolhead.hotend_clamp, UP_Y, "fan face down"),
    "part_duct": (toolhead.part_duct, UP_Y, "front skin down: air passages bridge 6.6 mm at most"),
    "y_belt_spacer": (y_bed.y_belt_spacer, X_DOWN, "right face down: belt slot opens upward, belt pull in the layers"),
    "psu_cradle": (frame_base.psu_cradle, UP_Y, "front face down: one closed ring profile"),
    "mains_cover": (frame_base.mains_cover, UP_Y, "front wall down: every wall is vertical"),
    "mcu_tray": (frame_base.mcu_tray, ASIS, "floor down"),
    "mcu_lid": (frame_base.mcu_lid, FLIP, "roof down"),
    "spool_arm": (frame_base.spool_arm, UP_Y, "front face down: arm, wall and spindle are one profile, spool weight in the layers"),
    "foot": (frame_base.foot, ASIS, "bottom down"),
    "cable_clip": (frame_base.cable_clip, UP_Y, "on its side: the spring legs flex in the layers"),
}


def print_pose(name: str) -> cq.Workplane:
    fn, turn, _ = PRINTED[name]
    w = fn()
    if turn:
        w = w.rotate((0, 0, 0), *turn)
    b = w.val().BoundingBox()
    return one_solid(name, w.translate((-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin)))


def export_stls() -> list[Path]:
    want = {n["name"]: n["qty"] for n in P.S["printed_parts"]}
    have = {n: sum(p.printed == n for p in all_parts()) for n in PRINTED}
    if want != have:
        raise ValueError(f"printed parts differ from component_specs.json: {want} / {have}")
    d = EXPORTS / "stl"
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for n in PRINTED:
        f = d / f"{n}.stl"
        cq.exporters.export(print_pose(n), str(f), tolerance=0.02, angularTolerance=0.12)
        out.append(f)
    print(f"  {len(out)} STLs, {sum(have.values())} printed pieces in the assembly")
    return out


# =============================================================================
# STEP and mates
# =============================================================================
def tree() -> dict:
    g: dict = {}
    for a, b in TREE_ORDER:
        g.setdefault(a, {})[b] = []
    g[FAST] = {k: [] for k in ("06a_M5_Screws", "06b_M3_Screws", "06c_TNuts_Nuts_Inserts")}
    for p in all_parts():
        meta = dict(p.meta)
        if p.printed:
            meta["printed_part"] = p.printed
        g[p.group[0]][p.group[1]].append((p.name, p.shape, PALETTE[p.mat], meta))
    return g


def mates() -> list[dict]:
    m: list[dict] = []
    names = {p.name: p for p in all_parts()}

    def add(kind, a, b, name="", **kw):
        m.append({"type": kind, "parts": [a, b], **({"name": name} if name else {}), **kw})
    X, Y, Z = [1, 0, 0], [0, 1, 0], [0, 0, 1]
    # --- frame
    for a, b in (("extrusion_x_spine", "extrusion_y_beam"), ("extrusion_z_tower", "extrusion_x_spine"), ("joint_plate_2040", "extrusion_z_tower"),
                 ("joint_plate_2040", "extrusion_x_spine"), ("corner_bracket_tower", "extrusion_z_tower"), ("corner_bracket_tower", "extrusion_x_spine")):
        add("coincident", a, b)
    for n in ("front_low", "front_high", "rear_low", "rear_high"):
        add("coincident", f"corner_bracket_{n}", "extrusion_y_beam")
        add("coincident", f"corner_bracket_{n}", "extrusion_x_spine")
    for n, e in (("beam_front", "extrusion_y_beam"), ("beam_rear", "extrusion_y_beam"), ("spine_left", "extrusion_x_spine"), ("cradle_front", "psu_cradle_front"), ("cradle_rear", "psu_cradle_rear")):
        add("coincident", f"foot_{n}", e)
    add("coincident", "spool_arm", "extrusion_x_spine")
    add("tangent", "bambu_spool_1kg", "spool_arm", "spool turns about X while its bore hangs on the top line of the spindle", axis=X, axis_offset_mm=P.SPOOL["bore"] / 2 - frame_base.SP_R)
    add("concentric", "filament_wind", "bambu_spool_1kg")
    # --- linear axes
    add("coincident", "rail_Y_mgn12_250", "extrusion_y_beam")
    add("slider", "carriage_Y", "rail_Y_mgn12_250", "Y axis", axis=Y, limits_mm=[-YM, YM])
    add("coincident", "rail_Z_mgn12_300", "extrusion_z_tower")
    for s in ("low", "high"):
        add("slider", f"carriage_Z_{s}", "rail_Z_mgn12_300", "Z axis", axis=Z, limits_mm=[-P.Z_OVER, ZT])
        add("coincident", f"carriage_Z_{s}", "z_bracket")
    add("coincident", "rail_X_mgn12_250", "extrusion_x_arm")
    add("slider", "carriage_X", "rail_X_mgn12_250", "X axis", axis=X, limits_mm=[-XM, XM])
    add("coincident", "z_bracket", "extrusion_x_arm")
    # --- drives
    for ax, ext, d, cl in (("Y", "extrusion_y_beam", X, "y_belt_spacer"), ("X", "extrusion_x_arm", Y, "toolhead_plate")):
        add("coincident", f"motor_mount_{ax}", ext)
        add("coincident", f"motor_{ax}_front_bell", f"motor_mount_{ax}")
        add("revolute", f"motor_{ax}_shaft", f"motor_{ax}_front_bell", f"{ax} motor", axis=d)
        add("concentric", f"pulley_{ax}", f"motor_{ax}_shaft")
        add("coincident", f"belt_end_cap_{ax}", ext)
        add("revolute", f"idler_{ax}", f"M5x30_idler_{ax}", f"{ax} idler", axis=d)
        add("belt", f"pulley_{ax}", f"idler_{ax}", f"{ax} belt, 20T to 20T", belt=f"belt_{ax}_gt2", ratio=1.0, mm_per_rev=40.0, loop_mm=round(P.BELT_LOOP, 1))
        add("concentric", f"belt_{ax}_gt2", f"pulley_{ax}")
        add("concentric", f"belt_{ax}_gt2", f"idler_{ax}")
        add("belt", f"belt_{ax}_gt2", cl, "both belt ends held in the toothed clamp", grip_teeth_per_end=6)
    # --- Z
    add("coincident", "z_motor_mount", "extrusion_z_tower")
    add("coincident", "z_motor_mount", "extrusion_x_spine")
    add("coincident", "motor_Z_front_bell", "z_motor_mount")
    add("coincident", "z_top_cap", "extrusion_z_tower", "Z end stop")
    add("revolute", "motor_Z_shaft", "motor_Z_front_bell", "Z motor", axis=Z)
    add("concentric", "coupler_5_8", "motor_Z_shaft")
    add("concentric", "leadscrew_TR8x2_250", "coupler_5_8")
    add("screw", "nut_TR8x2_brass", "leadscrew_TR8x2_250", "Z lead screw", axis=Z, lead_mm=P.SCREW["lead"], starts=1, hand="right")
    add("coincident", "nut_TR8x2_brass", "z_bracket")
    # --- bed stack
    for a, b in (("carriage_Y", "y_belt_spacer"), ("y_belt_spacer", "y_tray_aluminium"), ("heated_bed_186", "pei_steel_sheet")):
        add("coincident", a, b)
    add("distance", "y_tray_aluminium", "heated_bed_186", "two M3 nuts per corner", value_mm=P.BED_SPACER)
    # --- toolhead
    for a, b in (("carriage_X", "toolhead_plate"), ("hgx_housing", "toolhead_plate"), ("hotend_fan_4010", "hotend_clamp"), ("blower_5015", "part_duct"),
                 ("probe_TL_Q5MC2", "toolhead_plate"), ("hgx_front_cover", "hgx_housing"), ("hgx_motor_nema14_round", "hgx_housing")):
        add("coincident", a, b)
    add("concentric", "hotend_heatsink", "toolhead_plate")
    add("concentric", "hotend_heatsink", "hotend_clamp")
    add("concentric", "hotend_nozzle", "hotend_heatsink")
    for k in (1, 2):
        add("concentric", f"magnet_cowl_{k}", f"magnet_plate_{k}", "cowl snap")
    add("revolute", "hgx_reduction_gear", "hgx_drive_shaft", "extruder", axis=Y)
    add("revolute", "hgx_drive_gear", "hgx_drive_shaft", "extruder", axis=Y)
    add("revolute", "hgx_idler_gear", "hgx_idler_shaft", "extruder", axis=Y)
    add("gear_ratio", "hgx_reduction_gear", "hgx_motor_pinion", "representative gears; set rotation_distance by calibration", ratio=3.0)
    # --- electronics
    for a, b in (("psu_cradle_front", "extrusion_y_beam"), ("psu_cradle_rear", "extrusion_y_beam"), ("psu_lrs200_case", "psu_cradle_front"), ("psu_lrs200_case", "psu_cradle_rear"),
                 ("mains_cover", "psu_cradle_front"), ("iec_inlet_body", "mains_cover"), ("mcu_tray", "extrusion_y_beam"), ("skr_pico_pcb", "mcu_tray"), ("mcu_lid", "skr_pico_pcb"), ("mcu_fan_4010", "mcu_lid")):
        add("coincident", a, b)
    # --- every screw with its nut or insert
    for n, p in names.items():
        if n.startswith("M5x8_") or n.startswith("M5x12_") or n.startswith("M5x6_"):
            t = "M5_Tnut_" + n.split("_", 1)[1]
            add("concentric", n, t, p.meta.get("joint", ""))
        elif n.startswith("M3x8_rail"):
            add("concentric", n, "M3_Tnut_" + n.split("_", 1)[1], "J13")
        elif n.startswith("M3x8_motor_"):
            add("concentric", n, n.replace("M3x8_", "").rsplit("_", 1)[0] + "_front_bell", "J17")
        elif n.startswith("M3x") and "insert_m3_" + n.split("_", 1)[1] in names:
            add("concentric", n, "insert_m3_" + n.split("_", 1)[1], p.meta.get("joint", ""))
    for i in range(8):
        add("concentric", f"M3x8_z_carriage_{i + 1}", f"carriage_Z_{'low' if i < 4 else 'high'}", "J14")
    for i in range(4):
        add("concentric", f"M3x8_x_carriage_{i + 1}", "carriage_X", "J15")
        add("concentric", f"M3x16_znut_{i + 1}", f"M3_nyloc_znut_{i + 1}", "J18")
    for c in ("LF", "LB", "RF", "RB"):
        add("concentric", f"M3x12_y_carriage_{c}", "carriage_Y", "J16")
        add("concentric", f"M3_washer_y_carriage_{c}", f"M3x12_y_carriage_{c}", "J16")
        add("concentric", f"M3x20csk_bed_{c}", f"M3_nyloc_bed_{c}", "J19")
    for s in ("L", "R"):
        add("concentric", f"M3x20_hotend_clamp_{s}", f"M3_nyloc_hotend_{s}", "J20")
    for s in ("cradle_front", "cradle_rear"):
        add("concentric", f"M5x20_foot_{s}", f"M5_nyloc_foot_{s}", "J10")
    for a in ("X", "Y"):
        add("concentric", f"M5x30_idler_{a}", f"M5_nyloc_idler_{a}", "J11")
    return m


def _surfaces(shape) -> tuple[list, list]:
    """Planes and axes of a solid for the mate check. pseries_kit's own version stops at trimmed cylinder faces; this one reads them through an adaptor."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    planes, axes = [], []
    for f in shape.Faces():
        kind = f.geomType()
        if kind == "PLANE":
            n, b = np.array(f.normalAt().toTuple()), f.BoundingBox()
            planes.append((n, float(n @ np.array(f.Center().toTuple())), np.array([[b.xmin, b.ymin, b.zmin], [b.xmax, b.ymax, b.zmax]])))
        elif kind in ("CYLINDER", "CONE"):
            g = BRepAdaptor_Surface(f.wrapped)
            ax = (g.Cylinder() if kind == "CYLINDER" else g.Cone()).Axis()
            q, d = ax.Location(), ax.Direction()
            axes.append((np.array([q.X(), q.Y(), q.Z()]), np.array([d.X(), d.Y(), d.Z()])))
    return planes, axes


def export_step() -> dict:
    from pseries_kit import step_tree
    step_tree._surfaces = _surfaces
    step_tree.MATE_FIELDS.update({"screw": ("axis", "lead_mm"), "belt": (), "tangent": ("axis",)})
    r = step_tree.export_hierarchical_step("P180_Mini", tree(), STEP, mates())
    v = r["verification"]
    print(f"  STEP {r['size_mb']} MB, {v['schema']}, {v['subassemblies']} subassemblies, {v['parts']} parts, {v['solids']} solids; re-import ok = {v['ok']}")
    print(f"  mates {r['mates']}, not found in geometry: {r['mates_not_found_in_geometry']}")
    return r


# =============================================================================
# GLB for the web studio (metres, Y up, one named node per part, as for P300)
# =============================================================================
GLB = ("base_tower", "y_bed", "xz_arm", "toolhead", "electronics", "spool")
PBR = {"extrusion": (.55, .42), "steel": (.95, .24), "motor_silver": (.8, .36), "aluminium": (.85, .36), "psu": (.7, .42), "brass": (.95, .3), "copper": (.95, .3),
       "carriage": (.6, .38), "motor": (.4, .45), "pei": (.35, .6), "pcb": (.1, .45), "screw": (.8, .35), "zinc": (.9, .3), "magnet": (.9, .3), "bed": (.6, .45)}


def _linear(c):
    return [round(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4, 5) for v in c]


def export_glb() -> dict:
    import trimesh
    d = EXPORTS / "glb"
    d.mkdir(parents=True, exist_ok=True)
    listing, report = [], {}

    def exact(t):
        for m in t.get("materials", []):
            metal, rough = PBR.get(m["name"], (0.0, 0.6))
            m["pbrMetallicRoughness"] = {"baseColorFactor": [*_linear(PALETTE[m["name"]]), 1.0], "metallicFactor": metal, "roughnessFactor": rough}
            m.pop("doubleSided", None)
    for stem in GLB:
        sc, seen, tris = trimesh.Scene(), {}, 0
        mats = {k: trimesh.visual.material.PBRMaterial(name=k) for k in PALETTE}
        mine = [p for p in all_parts() if p.glb == stem]
        for p in mine:
            hard = p.name.startswith(("M3", "M5", "insert", "earth_lock"))
            vs, fs = p.shape.val().tessellate(.15 if not hard else .2, .35 if not hard else .7)
            v, f = np.array([q.toTuple() for q in vs]), np.array(fs, dtype=np.int64)
            lo, hi = v.min(0), v.max(0)
            local = np.round(v - lo, 3)
            key = (p.mat, len(v), hashlib.sha1((local + 0.0).tobytes() + f.tobytes()).hexdigest())
            if key not in seen:
                seen[key] = p.name
                g = trimesh.Trimesh(np.column_stack([local[:, 0], local[:, 2], -local[:, 1]]) * .001, f, process=False)
                g.visual = trimesh.visual.TextureVisuals(material=mats[p.mat])
                _ = g.vertex_normals
                sc.geometry[p.name] = g
            t = np.eye(4)
            t[:3, 3] = np.array([lo[0], lo[2], -lo[1]]) * .001
            sc.graph.update(frame_to=p.name, frame_from=sc.graph.base_frame, matrix=t, geometry=seen[key])
            tris += len(f)
            listing.append({"name": p.name, "sub": stem, "mat": p.mat, "motion": p.motion, "printed": p.printed or None, "tree": "/".join(p.group),
                            "size_mm": [round(float(x), 1) for x in hi - lo], "cm3": round(p.shape.val().Volume() / 1000, 3)})
        path = d / f"{stem}.glb"
        path.write_bytes(trimesh.exchange.gltf.export_glb(sc, include_normals=True, tree_postprocessor=exact))
        back = trimesh.load(path)
        if set(back.graph.nodes_geometry) != {p.name for p in mine}:
            raise RuntimeError(f"{stem}.glb lost parts")
        report[stem] = {"mb": round(path.stat().st_size / 1e6, 2), "parts": len(mine), "triangles": tris}
        print(f"  {path.name:16s} {report[stem]['mb']:5.2f} MB, {len(mine):3d} parts, {tris:,} triangles")
    (d / "parts.json").write_text(json.dumps({
        "units": "glTF metres, Y up; sizes in mm, CAD axes (X right, Y rear, Z up)", "motion": {"static": "fixed", "bed": "+Y bed position", "arm": "+Z nozzle height", "head": "+X nozzle position, +Z nozzle height"},
        "limits_mm": {"x": [-XM, XM], "y": [-YM, YM], "z": [0, ZT]}, "subsystems": report, "parts": listing}, indent=1), encoding="utf-8")
    return report


# =============================================================================
# Renders
# =============================================================================
def _ru():
    s = importlib.util.spec_from_file_location("p300_render_utils", ROOT / "p300-corexy" / "cad" / "render_utils.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


GLB_EXPLODE = {"base_tower": (0, 0, 0), "spool": (-140, 0, 0), "electronics": (0, 0, 0), "y_bed": (0, 0, 0), "xz_arm": (0, -150, 150), "toolhead": (0, -330, 190)}


def explode_vec(p: Part) -> tuple[float, float, float]:
    n = p.name
    if p.glb == "electronics":
        if "mcu" in n or "skr" in n:
            lift = 95 if ("lid" in n or "fan" in n) else 45 if "skr" in n else 0
            return (-150, -110, lift)
        if n.startswith(("iec",)):
            return (330, -170, 0)
        if n.startswith("mains_cover") or "cover_" in n:
            return (240, -170, 0)
        return (240, 0, 0) if n.startswith("psu_lrs") or n.startswith("psu_term") else (170, 0, 0)
    if p.glb == "y_bed":
        if p.motion == BED:
            lift = {"carriage_Y": 60, "y_belt_spacer": 90, "y_tray_aluminium": 130, "heated_bed_186": 175, "pei_steel_sheet": 215, "thermal_cutoff_117C": 155}
            z = lift.get(n, 150 if "bed" in n or "nut" in n else 145)
            return (0, -120, z)
        if n.startswith("rail_Y") or "rail_Y" in n:
            return (0, -120, 30)
        return (60, -60, 0) if "motor" in n or "mount" in n or "pulley" in n else (40, -170, 0)
    if p.glb == "toolhead":
        x, y, z = GLB_EXPLODE["toolhead"]
        if n.startswith("hgx") or "extruder" in n:
            return (x, y, z + 65)
        if n in ("part_duct", "blower_5015") or "blower" in n or "magnet_cowl" in n or "cowl_lock" in n:
            return (x + 25, y - 75, z - 10)
        if n.startswith("hotend_fan") or "hotend_fan" in n:
            return (x, y - 45, z)
        if n == "hotend_clamp" or "hotend_clamp" in n:
            return (x, y - 25, z)
        return (x, y, z)
    return GLB_EXPLODE[p.glb]


def _scene(parts, pose, tess, explode=False):
    ru = _ru()
    out = []
    for p in parts:
        k = explode_vec(p) if explode else (0, 0, 0)
        o = offset(p, **pose)
        s = p.shape.val().moved(cq.Location(cq.Vector(*(a + b for a, b in zip(o, k)))))
        fine = .06 if p.printed or p.glb == "toolhead" else tess
        out.append((ru.shape_to_vtk_polydata(s, fine, .2), PALETTE[p.mat], 1.0))
    return ru, out


VIEWS = {"p180_iso_front_right": ((1.05, -1.5, .72), False), "p180_iso_rear_left": ((-1.25, 1.45, .75), False), "p180_front": ((0.0, -1.0, 0.0), True),
         "p180_side_cantilever": ((1.0, 0.0, 0.0), True)}


def render() -> list[Path]:
    d = EXPORTS / "renders"
    d.mkdir(parents=True, exist_ok=True)
    kw = dict(resolution=(1600, 1200), show_axes=False, fit_margin=.05, edge_width=.8, supersample=2, head_light=.35)
    pose = dict(x=0, y=0, z=0)                    # tubes are drawn for this pose
    ru, scene = _scene(all_parts(), pose, .12)
    files = []
    for n, (cam, par) in VIEWS.items():
        files.append(ru.render_parts(scene, d / f"{n}.png", camera_dir=cam, parallel_projection=par, **kw))
    ru, ex = _scene(rigid(), dict(x=0, y=0, z=60), .12, explode=True)
    files.append(ru.render_parts(ex, d / "p180_exploded.png", camera_dir=(1.0, -1.7, .75), **kw))
    ru, th = _scene([p for p in all_parts() if p.glb == "toolhead" and not p.flexible], pose, .06)
    files.append(ru.render_parts(th, d / "p180_toolhead_detail.png", camera_dir=(-.75, -1.6, .45), **kw))
    ru.make_contact_sheet(files, d / "p180_contact_sheet.png", cols=3)
    from PIL import Image
    im = Image.open(d / "p180_contact_sheet.png")
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(d / "p180_contact_sheet.png")
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for f in ("stl", "step", "glb", "render", "all"):
        ap.add_argument(f"--{f}", action="store_true")
    a = ap.parse_args()
    todo = [f for f in ("stl", "step", "glb", "render") if getattr(a, f) or a.all] or ["stl", "step", "glb", "render"]
    for f in todo:
        t = time.perf_counter()
        print(f"{f}:")
        {"stl": export_stls, "step": export_step, "glb": export_glb, "render": render}[f]()
        print(f"  {time.perf_counter() - t:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
