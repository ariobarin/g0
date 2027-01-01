"""P300 CoreXY - master assembly: every subsystem in one machine, exact clash checks and studio renders.

    python assembly.py              export, verify and render everything
    python assembly.py --wired      build the nominal wired variant (combine with --export, --verify or --render)
    python assembly.py --verify     only the BREP verification
    python assembly.py --render     only the renders
    python assembly.py --export     only STEP + STL files

Exit code 0 only if every check passes. Writes exports/full_assembly_verification.json.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from functools import lru_cache
from pathlib import Path

import cadquery as cq
import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont

import export_xy_toolhead as X
import frame as F
import params as P
import toolhead as T
import xy_gantry as G
import z_stage as Z
from clash import INTENDED, _vol
from hw_lib import B, CZ, Part, solid_check
from render_utils import PALETTE, make_contact_sheet, render_parts, shape_to_vtk_polydata

OUT = Path(__file__).resolve().parent / "exports"
STL, REN = OUT / "stl", OUT / "renders"
FULL_STEP = "P300_CoreXY_Full_Assembly"
SUBSYSTEMS = ("Frame", "Spool", "Z_Stage", "XY_Gantry", "Toolhead")
Y_MAX = 311.0 + P.BED_CENTER_Y - P.BUILD_Y / 2                # firmware Y limit, nozzle at CAD Y134

# --------------------------------------------------------------------------- reverse-Bowden tube
TUBE_FREE_LEN = 670.0                                           # guide top to collet, same tube in every pose
TUBE_OD, TUBE_ID = 4.0, 2.0


def _tube_ends(nx: float, ny: float):
    return cq.Vector(*F.PG_XY, F.PG_TOP + 3.0), cq.Vector(nx, ny, T.BODY_TOP + 9.0)


def _bezier(nx: float, ny: float, rise: float) -> np.ndarray:
    p0, p1 = (np.array(v.toTuple()) for v in _tube_ends(nx, ny))
    z = np.array([0.0, 0.0, rise])
    return np.array([p0, p0 + z, p1 + z, p1])


def _bezier_props(c: np.ndarray) -> tuple[float, float]:
    """Length and tightest bend radius of a cubic Bezier."""
    t = np.linspace(0, 1, 401)[:, None]
    d1 = 3 * ((1 - t) ** 2 * (c[1] - c[0]) + 2 * t * (1 - t) * (c[2] - c[1]) + t ** 2 * (c[3] - c[2]))
    d2 = 6 * ((1 - t) * (c[2] - 2 * c[1] + c[0]) + t * (c[3] - 2 * c[2] + c[1]))
    v = np.linalg.norm(d1, axis=1)
    k = np.linalg.norm(np.cross(d1, d2), axis=1) / v ** 3
    return float(np.sum((v[1:] + v[:-1]) / 2) / 400), float(1 / k.max())


@lru_cache(maxsize=None)
def tube_shape(nx: float, ny: float) -> tuple[str, float, float]:
    """(kind, parameter, tightest radius) giving the tube its fixed free length.

    'arch' is two vertical risers joined by a half circle, 'bezier' a flat curve for far poses. The one
    with the gentler bend is used, since that is the way a springy tube settles.
    """
    p0, p1 = _tube_ends(nx, ny)
    span, dz = math.hypot(p1.x - p0.x, p1.y - p0.y), abs(p1.z - p0.z)
    lo, hi = 0.0, 1500.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _bezier_props(_bezier(nx, ny, mid))[0] < TUBE_FREE_LEN else (lo, mid)
    best = ("bezier", lo, _bezier_props(_bezier(nx, ny, lo))[1])
    riser = (TUBE_FREE_LEN - dz - math.pi * span / 2) / 2
    if riser > 0.5 and span / 2 > best[2]:
        best = ("arch", riser, span / 2)
    return best


def tube_min_radius(nx: float, ny: float) -> float:
    return tube_shape(nx, ny)[2]


def ptfe_tube(nx: float, ny: float) -> cq.Workplane:
    """4 x 2 mm PTFE tube from the guide bracket socket to the extruder collet."""
    p0, p1 = _tube_ends(nx, ny)
    foot, tail = cq.Vector(p0.x, p0.y, F.PG_SEAT + 0.05), cq.Vector(p1.x, p1.y, T.BODY_TOP - 17.0)
    kind, k, r = tube_shape(nx, ny)
    zt = max(p0.z, p1.z) + k if kind == "arch" else 0.0
    rise = (zt - p0.z, zt - p1.z) if kind == "arch" else (0.0, 0.0)
    out = None
    for rad in (TUBE_OD / 2, TUBE_ID / 2):                      # outside, then bore
        start = cq.Workplane("XY", origin=(p0.x, p0.y, p0.z + rise[0])).circle(rad)
        if kind == "arch":
            a, b = np.array([p0.x, p0.y, zt]), np.array([p1.x, p1.y, zt])
            axis = np.cross(b - a, [0, 0, 1.0])
            c = (a + b) / 2 - a                                 # revolve() takes the axis relative to the workplane
            bend = start.revolve(180, tuple(c), tuple(c - axis))
            if bend.val().BoundingBox().zmin < zt - rad:        # turned downward: use the other sense
                bend = start.revolve(180, tuple(c), tuple(c + axis))
        else:
            curve = cq.Edge.makeBezier([cq.Vector(*map(float, v)) for v in _bezier(nx, ny, k)])
            bend = start.sweep(cq.Workplane(obj=cq.Wire.assembleEdges([curve])), isFrenet=True)
        s = bend.union(CZ(p0.x, p0.y, rad, foot.z, p0.z + rise[0])).union(CZ(p1.x, p1.y, rad, tail.z, p1.z + rise[1]))
        out = s if out is None else out.cut(s)
    return out


# --------------------------------------------------------------------------- the machine
def build_printer(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NOMINAL_NOZZLE_Y, z_print: float = P.NOMINAL_Z_PRINT,
                  probe: str = "docked") -> dict[str, list[Part]]:
    """All parts in machine coordinates, grouped by subsystem."""
    frame = F.build_frame()
    spool = [p for p in frame if p[0].startswith(F.SPOOL_GROUP)]
    spool.append(("ptfe_tube_reverse_bowden", ptfe_tube(nozzle_x, nozzle_y), "printed_light", False))
    return {
        "Frame": [p for p in frame if not p[0].startswith(F.SPOOL_GROUP)],
        "Spool": spool,
        "Z_Stage": Z.build_z_stage(z_print),
        "XY_Gantry": G.build_xy_gantry(nozzle_x, nozzle_y),
        "Toolhead": T.build_toolhead(nozzle_x, nozzle_y, probe),
    }


# --------------------------------------------------------------------------- export
def export_all() -> None:
    frame, zs = F.build_frame(), Z.build_z_stage()
    F.export_step(frame, OUT / "P300_CoreXY_Frame.step", "P300_CoreXY_Frame")
    F.export_step(zs, OUT / "P300_CoreXY_Z_Stage.step", "P300_CoreXY_Z_Stage")
    F.export_stls(F.frame_printables())
    F.export_stls(Z.z_stage_printables())
    gantry, head = G.build_xy_gantry(), T.build_toolhead()
    for parts, name in ((gantry, "P300_CoreXY_XY_Gantry"), (head, "P300_CoreXY_Toolhead")):
        X.export_step(parts, name)
        X.export_stls(parts)
    import export_hierarchical_step as H                        # nested tree, mates_and_joints.json, ASSEMBLY_TREE.md
    H.export(OUT)
    for f in sorted(OUT.glob("*.step")):
        print(f"  {f.name}: {f.stat().st_size / 1e6:.1f} MB", flush=True)
    print(f"  {len(list(STL.glob('*.stl')))} STL files in {STL}", flush=True)


# --------------------------------------------------------------------------- verification
VOL_TOL = 0.02                                                  # mm3
XH = P.BUILD_X / 2
YF, YR = P.BED_CENTER_Y - P.BUILD_Y / 2, P.BED_CENTER_Y + P.BUILD_Y / 2
DOCK = (float(T.DOCK_X), T.DOCK_Y - T.KLICKY_W)
POSES = (                                                       # tag, nozzle x, nozzle y, z_print, probe
    ("nominal print centre", 0.0, P.NOMINAL_NOZZLE_Y, 60.0, "docked"),
    ("bed top, front left", -XH, YF, 0.0, "docked"),
    ("bed top, front right", XH, YF, 0.0, "docked"),
    ("bed top, rear left", -XH, YR, 0.0, "docked"),
    ("bed top, rear right", XH, YR, 0.0, "docked"),
    ("bed bottom, centre", 0.0, P.NOMINAL_NOZZLE_Y, 300.0, "docked"),
    ("Y max home, X min", -XH, Y_MAX, 5.0, "docked"),
    ("Y max home, X max", XH, Y_MAX, 5.0, "docked"),
    ("X min on bumper", -G.X_STOP, P.NOMINAL_NOZZLE_Y, 60.0, "docked"),
    ("X max on bumper", G.X_STOP, P.NOMINAL_NOZZLE_Y, 60.0, "docked"),
    ("bed on Z bumpers", 0.0, P.NOMINAL_NOZZLE_Y, Z.Z_STOP_PRINT, "docked"),
    ("probe pick-up at dock", *DOCK, 5.0, "attached"),
)


def _gap(a: cq.BoundBox, b: cq.BoundBox) -> float:
    d = [max(getattr(a, k + "min") - getattr(b, k + "max"), getattr(b, k + "min") - getattr(a, k + "max"), 0.0) for k in "xyz"]
    return math.hypot(*d)


def _boxes_overlap(a, b, tol=1e-4) -> bool:
    return all(min(getattr(a, k + "max"), getattr(b, k + "max")) - max(getattr(a, k + "min"), getattr(b, k + "min")) > tol for k in "xyz")


def _intended(a: str, b: str) -> bool:
    return any((re.search(p, a) and re.search(q, b)) or (re.search(p, b) and re.search(q, a)) for p, q in INTENDED)


# These change shape between poses while their bounding box can stay the same, so they are never reused.
# Every other part is rigid and only translates, so its bounding box identifies its position.
FLEXIBLE = ("belt_", "ptfe_tube")


class Checker:
    def __init__(self):
        self.res: dict = {"checks": [], "poses": {}}
        self.static: dict = {}                                  # results for pairs that did not move between poses

    def check(self, name, ok, detail):
        self.res["checks"].append({"name": name, "pass": bool(ok), "detail": str(detail)})
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}", flush=True)

    def interference(self, tag, parts):
        """Exact common volume of every pair of parts whose bounding boxes overlap."""
        dat = [(n, w.val(), w.val().BoundingBox(1e-3)) for n, w, *_ in parts]
        key = [(n, round(b.xmin, 4), round(b.xmax, 4), round(b.ymin, 4), round(b.ymax, 4), round(b.zmin, 4), round(b.zmax, 4)) for n, _s, b in dat]
        hits, mesh, tested, reused = [], [], 0, 0
        for i, (na, sa, ba) in enumerate(dat):
            for j in range(i + 1, len(dat)):
                nb, sb, bb = dat[j]
                if not _boxes_overlap(ba, bb):
                    continue
                k = (key[i], key[j])
                if na.startswith(FLEXIBLE) or nb.startswith(FLEXIBLE):
                    k = (tag, na, nb)
                if k in self.static:
                    reused += 1
                else:
                    self.static[k] = _vol(sa, sb)
                tested += 1
                v = self.static[k]
                if v > VOL_TOL:
                    (mesh if _intended(na, nb) else hits).append((na, nb, round(v, 2)))
        n = len(dat)
        self.res["poses"][tag] = {"parts": n, "pairs": n * (n - 1) // 2, "candidates": tested, "clashes": hits, "intended_mesh_contacts": mesh}
        self.check(f"interference [{tag}]", not hits,
                   f"{n} parts, {n * (n - 1) // 2} pairs, {tested} with overlapping boxes ({reused} unchanged from an earlier pose), "
                   f"{len(hits)} clashes {hits or ''}; {len(mesh)} intended tooth-mesh contacts")
        return dat


def verify() -> int:
    c = Checker()
    t0 = time.time()

    # --- the boolean must be able to see a clash
    v = _vol(B(0, 10, 0, 10, 0, 10).val(), B(9, 19, 0, 10, 0, 10).val())
    c.check("self-test: 1 mm overlap of two 10 mm cubes", abs(v - 100) < 1e-6, f"{v:.3f} mm3")

    machine = build_printer()
    flat = [p for ps in machine.values() for p in ps]
    names = [p[0] for p in flat]
    for n, w, *_ in flat:
        solid_check(n, w)
    c.check("parts", len(set(names)) == len(names), ", ".join(f"{k} {len(v)}" for k, v in machine.items()) + f"; {len(flat)} valid single solids, names unique")

    spool_names = {p[0] for p in machine["Spool"]} - {"ptfe_tube_reverse_bowden"}
    moving = {p[0] for p in machine["XY_Gantry"] + machine["Toolhead"]} | Z.carriage_names()
    near = (1e9, "", "", "")
    for tag, x, y, z, probe in POSES:
        parts = [p for ps in build_printer(x, y, z, probe).values() for p in ps]
        dat = c.interference(tag, parts)
        sp = [d for d in dat if d[0] in spool_names]
        mv = [d for d in dat if d[0] in moving and d[2].xmax > 150]
        for g, a, b in sorted(((_gap(a[2], b[2]), a, b) for a in sp for b in mv), key=lambda r: r[0]):
            if g >= near[0]:
                break
            d = a[1].distance(b[1])
            if d < near[0]:
                near = (d, a[0], b[0], tag)
    c.check("spool, holder and guide to anything that moves, all poses", near[0] >= 5, f"{near[0]:.2f} mm: {near[1]} x {near[2]} [{near[3]}] (need 5)")

    # --- nothing floats: parts closer than 0.3 mm are joined; the whole machine must be one group.
    # The two fan rotors have no modelled shaft and run clear of everything, so each must lie inside its own housing instead.
    rotors = {"blower_5015_impeller": "blower_5015_housing", "fan_3010_rotor": "fan_3010_frame"}
    dat = [(n, w.val(), w.val().BoundingBox(1e-3)) for n, w, *_ in flat]
    root = list(range(len(dat)))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for i, a in enumerate(dat):
        for j in range(i + 1, len(dat)):
            if find(i) != find(j) and _gap(a[2], dat[j][2]) < 0.3 and a[1].distance(dat[j][1]) < 0.3:
                root[find(i)] = find(j)
    groups: dict = {}
    for i, d in enumerate(dat):
        groups.setdefault(find(i), []).append(d[0])
    boxes = {d[0]: d[2] for d in dat}
    inside = [r for r, h in rotors.items() if boxes[h].isInside(boxes[r])] if hasattr(cq.BoundBox, "isInside") else []
    loose = [g for g in sorted(groups.values(), key=len)[:-1] if not (len(g) == 1 and g[0] in inside)]
    c.check("nothing floats", not loose, f"{len(dat)} parts joined through contacts under 0.3 mm; rotors running clear inside their housings: {inside}; loose groups: {loose}")

    # --- reverse-Bowden tube
    r = min((tube_min_radius(x, y), tag) for tag, x, y, *_ in POSES)
    c.check("PTFE tube bend radius", r[0] >= 40, f"tightest {r[0]:.0f} mm [{r[1]}], one {TUBE_FREE_LEN:.0f} mm free length in all poses (need 40)")
    cut = TUBE_FREE_LEN + (F.PG_TOP + 3 - F.PG_SEAT) + 26
    c.res["ptfe_tube_cut_length_mm"] = round(cut)

    # --- files
    n = len(flat)
    vol = sum(w.val().Volume() for _n, w, *_ in flat)
    s = cq.importers.importStep(str(OUT / f"{FULL_STEP}.step")).solids().vals()
    v2 = sum(x.Volume() for x in s)
    bb, ref = cq.Compound.makeCompound(s).BoundingBox(1e-2), cq.Compound.makeCompound([w.val() for _n, w, *_ in flat]).BoundingBox(1e-2)
    c.check(f"{FULL_STEP}.step re-import", len(s) == n and all(x.isValid() for x in s) and abs(v2 - vol) / vol < 1e-4,
            f"{len(s)} solids (expected {n}), all valid={all(x.isValid() for x in s)}, volume {v2 / 1000:.1f} vs {vol / 1000:.1f} cm3, "
            f"size {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm (model {ref.xlen:.1f} x {ref.ylen:.1f} x {ref.zlen:.1f})")
    c.res["size_mm"] = [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)]
    import trimesh
    bad, count = [], 0
    for f in sorted(STL.glob("*.stl")):
        m = trimesh.load(f)
        count += 1
        if not (m.is_watertight and m.is_winding_consistent and m.volume > 0 and m.body_count == 1 and abs(m.bounds[0][2]) < 1e-3):
            bad.append(f.name)
    c.check("STL files", not bad, f"{count} files watertight, single body, flat on Z=0; failing: {bad}")

    fails = [k for k in c.res["checks"] if not k["pass"]]
    c.res["passed"], c.res["total"] = len(c.res["checks"]) - len(fails), len(c.res["checks"])
    (OUT / "full_assembly_verification.json").write_text(json.dumps(c.res, indent=1), encoding="utf-8")
    print(f"\n{c.res['passed']}/{c.res['total']} checks passed in {time.time() - t0:.0f} s", flush=True)
    return 1 if fails else 0


# --------------------------------------------------------------------------- renders
RES = (1600, 1200)
INK, MUTED, TEAL = (24, 28, 34), (96, 104, 116), (18, 120, 108)
# offsets (mm) of the five subsystems in the exploded view
EXPLODE = {"Frame": (0, 0, 0), "Z_Stage": (-590, -350, 40), "XY_Gantry": (0, 0, 270), "Toolhead": (0, 0, 440), "Spool": (230, 0, 40)}
LABELS = {
    "Frame": "Frame, electronics bay, feet", "Z_Stage": "Z stage: 3x TR8x2, bed, bumper stops", "XY_Gantry": "CoreXY gantry",
    "Toolhead": "Direct-drive toolhead", "Spool": "Spool holder, PTFE guide",
}


def _font(size, bold=False):
    try:
        return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def _caption(path: Path, title: str, sub: str) -> None:
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    d.text((36, 28), title, fill=INK, font=_font(34, True))
    d.text((36, 72), sub, fill=MUTED, font=_font(23))
    im.save(path)


def _polys(machine) -> dict:
    return {sub: [(shape_to_vtk_polydata(w.val(), 0.06, 0.2), PALETTE[c]) for _n, w, c, _p in parts] for sub, parts in machine.items()}


def _moved(poly, off):
    if not any(off):
        return poly
    t = vtk.vtkTransform()
    t.Translate(*off)
    f = vtk.vtkTransformPolyDataFilter()
    f.SetInputData(poly)
    f.SetTransform(t)
    f.Update()
    return f.GetOutput()


def render_all() -> list[Path]:
    REN.mkdir(parents=True, exist_ok=True)
    machine = build_printer()
    polys = _polys(machine)
    items = [(p, col, 1.0) for sub in SUBSYSTEMS for p, col in polys[sub]]
    kw = dict(resolution=RES, show_axes=False, edge_width=0.8, supersample=2, head_light=0.5)
    views = (
        ("full_iso_front_right", "P300 CoreXY", "Front right. Nozzle at bed centre, bed 60 mm down", (1.0, -1.45, 0.72), (0, 0, 1), False),
        ("full_iso_rear_left", "P300 CoreXY, rear left", "A/B motors, rear Z station, IEC inlet, PSU, SKR Pico", (-1.0, 1.4, 0.78), (0, 0, 1), False),
        ("full_front", "Front", "Orthographic", (0, -1, 0), (0, 0, 1), True),
        ("full_side_right", "Right side", "Orthographic. 200 mm spool on the right-rear column", (1, 0, 0), (0, 0, 1), True),
        ("full_top", "Top", "Orthographic. Front at the bottom", (0, 0, 1), (0, 1, 0), True),
    )
    out = []
    for name, title, sub, cam, up, par in views:
        margin = 0.19 if name == "full_top" else 0.11           # the plan view is square, so it needs room for the caption
        path = render_parts(items, REN / f"{name}.png", camera_dir=cam, up_vec=up, parallel_projection=par, fit_margin=margin, **kw)
        _caption(path, title, sub)
        out.append(path)
        print(f"  {path}", flush=True)

    # exploded: the tube is left out because its two ends move apart
    ex, anchor = [], {}
    for sub in SUBSYSTEMS:
        off = EXPLODE[sub]
        keep = [_moved(p, off) for (p, _c), part in zip(polys[sub], machine[sub]) if part[0] != "ptfe_tube_reverse_bowden"]
        cols = [col for (_p, col), part in zip(polys[sub], machine[sub]) if part[0] != "ptfe_tube_reverse_bowden"]
        ex += [(p, col, 1.0) for p, col in zip(keep, cols)]
        for i, q in enumerate(keep):            # projected corners give each label the real outline of its subsystem
            b = q.GetBounds()
            for j in range(8):
                anchor[f"{sub}/{i}/{j}"] = (b[j & 1], b[2 + (j >> 1 & 1)], b[4 + (j >> 2 & 1)])
    path = render_parts(ex, REN / "full_exploded.png", camera_dir=(1.0, -1.45, 0.62), fit_margin=0.10, project=anchor, **kw)
    _explode_labels(path, anchor)
    out.append(path)
    print(f"  {path}", flush=True)
    sheet = make_contact_sheet(out, REN / "full_contact_sheet.png", cols=3)
    print(f"  {sheet}", flush=True)
    return out + [sheet]


def render_rev3() -> Path:
    """Close-ups of the parts redesigned in Rev 3.0 to 3.2, each turned to show the feature that changed."""
    machine = {p[0]: p for ps in build_printer().values() for p in ps}
    tiles = (                                                   # title, note, [(part, offset)], camera
        ("front_tensioner_block", "M5 nut pocket and shaft bore, belt pull along the layers", [("front_tensioner_block_left", (0, 0, 0))], (-1.0, 1.3, 0.8)),
        ("xy_joint, split at Z 441", "Joint above, bolted plate below, shown 25 mm apart", [("xy_joint_left", (0, 0, 25)), ("xy_joint_plate_left", (0, 0, 0))], (1.0, -1.3, 0.55)),
        ("bed_yoke_front + bed_yoke_cap", "Cap bolted with four M3x20, no jaw to bend", [("bed_yoke_front_left", (0, 0, 0)), ("bed_yoke_cap_front_left", (32, 0, 0))], (1.0, 1.2, 0.6)),
        ("ab_motor_mount", "Prints plate down, motor face without support", [("ab_motor_mount_left", (0, 0, 0))], (1.0, -1.3, -0.5)),
        ("spool_holder_bambu", "Braced from below", [("spool_holder_bambu", (0, 0, 0))], (-1.0, -1.3, -0.25)),
        ("psu_terminal_cover + iec_inlet", "Mains terminals enclosed; inlet mount with its cover, 25 mm apart",
         [("psu_terminal_cover", (0, 0, 0)), ("iec_inlet_mount", (0, 0, 0)), ("iec_inlet_cover", (0, -25, 0))], (0.6, -1.3, 0.9)),
        ("toolhead gearbox", "Rear stays open: every gear, pin and bearing slides in before the motor plate closes it",
         [("toolhead_extruder_body", (0, 0, 0)), *[(n, (-34, 0, 0)) for n in ("toolhead_tension_lever", "gear_idler_hob", "gear_idler_37t", "bearing_needle_1", "idler_pin")],
          *[(n, (0, 30, 0)) for n in ("gear_drive_hob", "gear_drive_37t", "bearing_needle_0", "drive_shaft")], ("lever_pivot_pin", (0, 34, 0)),
          *[(n, (0, 48, 0)) for n in ("gear_compound", "bearing_mr63_0", "bearing_mr63_1")], ("toolhead_motor_plate", (0, 82, 0))], (-1.15, 1.0, 0.55)),
        ("bed_relay_mount", "40 A relay in its socket, two M5 into the base crossmember, one through the tab",
         [(n, (0, 0, 0)) for n in ("bed_relay_mount", "bed_relay_40a", "bed_relay_socket", "M5_bed_relay_mount_1", "M5_bed_relay_mount_2", "M5_bed_relay_tab")], (-0.6, -1.3, 0.6)),
        ("klicky_dock", "Parked probe rests 2.4 mm below the carriage plane, 2.2 mm clear of the passing toolhead",
         [*[(n, (0, 0, 0)) for n in machine if n.startswith("klicky_") and n in T.STATIC_PARTS]], (0.5, -1.4, 0.75)),
    )
    tmp = []
    for i, (title, sub, parts, cam) in enumerate(tiles):
        items = [(_moved(shape_to_vtk_polydata(machine[n][1].val(), 0.06, 0.2), off), PALETTE[machine[n][2]], 1.0) for n, off in parts]
        path = render_parts(items, REN / f"_rev3_{i}.png", camera_dir=cam, fit_margin=0.22, resolution=(1200, 900), show_axes=False,
                            edge_width=1.0, supersample=2, head_light=0.5)
        _caption(path, title, sub)
        tmp.append(path)
    sheet = make_contact_sheet(tmp, REN / "rev3_redesigned_parts.png", cols=3)
    for p in tmp:
        p.unlink()
    print(f"  {sheet}", flush=True)
    return sheet


def _explode_labels(path: Path, a: dict) -> None:
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    f = _font(24, True)
    for sub, text in LABELS.items():
        px = [v for k, v in a.items() if k.startswith(sub + "/")]
        x0, x1, y0, y1 = min(p[0] for p in px), max(p[0] for p in px), min(p[1] for p in px), max(p[1] for p in px)
        w = d.textlength(text, font=f)
        if sub in ("Toolhead", "XY_Gantry"):    # stacked subsystems are labelled on their right, the others underneath
            x, y = x1 + 24, (y0 + y1) / 2 - 14
        else:
            x, y = (x0 + x1 - w) / 2, y1 + 12
        d.text((min(max(x, 30), RES[0] - w - 24), min(y, RES[1] - 40)), text, fill=TEAL, font=f)
    im.save(path)
    _caption(path, "Exploded view", "Five subsystems, separated along the assembly directions")


def render_wired(machine, wiring):
    """Full machine, routing overview, power bay and left side of the toolhead."""

    import wiring as W

    def below(poly, height):
        plane = vtk.vtkPlane()
        plane.SetOrigin(0, 0, height)
        plane.SetNormal(0, 0, -1)
        clip = vtk.vtkClipPolyData()
        clip.SetInputData(poly)
        clip.SetClipFunction(plane)
        clip.Update()
        return clip.GetOutput()

    parts = [
        (n, shape_to_vtk_polydata(w.val(), 0.06, 0.2), PALETTE[c], sub)
        for sub, ps in machine.items()
        for n, w, c, _ in ps
    ]
    cables = [
        (n, shape_to_vtk_polydata(w.val(), 0.04, 0.18), rgb, sub) for sub, ps in wiring.items() for n, w, rgb, _ in ps
    ]
    views = [
        ("wired_assembly", "G0-300", "Toolhead and bed harnesses at print centre", (1.0, -1.6, 0.87), (0, 0, 1)),
        (
            "wired_routes",
            "Cable routing",
            "Orange   Toolhead      Blue   Bed      Violet   Motors      Green   Earth",
            (-1, 1.45, 0.76),
            (0, 0, 1),
        ),
        ("wired_bay", "Electronics bay", "Power supply, controller, bed module and relay", (0, -0.45, 1), (0, 1, 0)),
        (
            "wired_head",
            "Direct-drive toolhead",
            "Heater, thermistor, fans, probe and motor leads",
            (-1, 0.57, 0.23),
            (0, 0, 1),
        ),
    ]
    for name, title, sub, camera, up in views:
        items = []
        for n, poly, color, group in parts + cables:
            wire = group.startswith("08")
            if name == "wired_routes":
                if n.startswith("cover_"):
                    continue
                if n.startswith("W14_W15"):
                    color = W.RGB["loom"]
                elif n.startswith("W09_W10"):
                    color = W.RGB["bed"]
                elif n.startswith(("W11_", "W12_", "W13_")):
                    color = W.RGB["motor"]
            elif n.startswith("W"):
                color = (0.10, 0.11, 0.13)
            if name == "wired_routes" and not wire and (group == "Spool" or n.startswith(("heated_", "pei_"))):
                continue
            if name == "wired_bay":
                if wire:
                    if n.startswith("W05") or poly.GetBounds()[4] > 100:
                        continue
                    poly = below(poly, 100)
                elif not n.startswith(
                    (
                        "iec_",
                        "psu_",
                        "electronics_",
                        "mosfet_",
                        "mcu_",
                        "skr_",
                        "bed_mosfet_",
                        "bed_relay_",
                        "z_motor_",
                        "extrusion_base_",
                        "extrusion_x_bottom_rear",
                    )
                ):
                    continue
            if name == "wired_head":
                if n.endswith("_free_umbilical"):
                    poly = below(poly, 551)
                elif not (
                    group == "Toolhead"
                    and n not in T.STATIC_PARTS
                    or n == "boot_head"
                    or group.startswith("08e")
                    and poly.GetBounds()[3] < 20
                ):
                    continue
            alpha = 0.16 if name == "wired_routes" and not wire else 1.0
            items.append((poly, color, alpha))
        path = render_parts(
            items,
            REN / f"{name}.png",
            camera_dir=camera,
            up_vec=up,
            resolution=RES,
            show_axes=False,
            fit_margin=0.15,
            edge_width=0.55,
            supersample=2,
            head_light=0.5,
            parallel_projection=True,
        )
        _caption(path, title, sub)
        print(f"  {path}", flush=True)


def wired_assembly(export: bool, render: bool, verify_routes: bool) -> int:
    """Separate nominal-pose variant. Keep the release tree and mechanical pose tests unchanged."""
    import clash
    import export_hierarchical_step as H
    import wiring as W
    from pseries_kit import export_hierarchical_step

    machine = build_printer()
    i = next(j for j, p in enumerate(machine["Toolhead"]) if p[0] == "toolhead_backplate")
    name, stock, colour, printed = machine["Toolhead"][i]
    plate = W.wired_plate(stock)
    if not plate.val().isValid() or len(plate.val().Solids()) != 1:
        raise ValueError("Wired backplate is invalid")
    machine["Toolhead"][i] = (name, plate, colour, printed)
    parts = [p for ps in machine.values() for p in ps]
    preview = []
    wiring = W.build_wiring(preview if export else None)
    leads = [(n, w) for ps in wiring.values() for n, w, _, _ in ps]
    out = OUT / "wired"
    out.mkdir(parents=True, exist_ok=True)
    if verify_routes:
        names = {n for n, _ in leads}
        invalid = [n for n, w in leads if len(w.val().Solids()) != 1 or not w.val().isValid()]
        hits, tested = clash.clashes(
            [(n, w) for n, w, _, _ in parts] + leads, VOL_TOL, skip_same=lambda a, b: a not in names and b not in names
        )
        report = dict(
            pose="nominal",
            wiring_solids=len(leads),
            invalid=invalid,
            pairs_tested=tested,
            tolerance_mm3=VOL_TOL,
            clashes=hits,
        )
        (out / "wiring_verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(report, flush=True)
        if hits or invalid:
            return 1
        import verify_wiring

        verify_wiring.verify(machine, wiring, [p[0] for p in Z._carriage_parts()], T.STATIC_PARTS, out)
    if export:
        root = "P300_CoreXY_Wired_Assembly"
        groups = H.build_groups(parts)
        groups["08_Wiring"] = wiring
        for n, _, _, meta in groups["04_Direct_Drive_Toolhead"]["04a_Backplate_And_Belt_Clamps"]:
            if n == "toolhead_backplate":
                meta.clear()
                meta.update(source="CONCEPT", process="Wired backplate with lead passages")
        r = export_hierarchical_step(root, groups, out / f"{root}.step", mates=H.build_mates())
        if r["mates_not_found_in_geometry"] or r["verification"]["solids"] != len(parts) + len(leads):
            raise RuntimeError("Wired assembly mate or solid count mismatch")
        motion = dict(
            bed=[p[0] for p in Z._carriage_parts()], dock=T.STATIC_PARTS, wires=preview,
            replacements={n: W.mesh_data(w) for n, w, _, _ in parts if n.startswith((
                "bed_yoke_front_", "bed_yoke_rear", "toolhead_tension_lever", "skr_pico_power_terminal",
                "tension_thumbscrew", "klicky_probe_body", "klicky_d2f_switch", "front_tensioner_block_", "front_idler_", "front_spacer_", "front_shaft_",
                "ab_motor_mount_", "motor_a_", "motor_b_", "m3_motor_", "drive_pulley_", "tension_screw_",
                "xy_joint_", "xy_idler_", "xy_shaft_", "xy_spacer_", "belt_a_", "belt_b_",
            ))},
            **W.extras(wiring, plate)
        )
        motion["mounts"].extend(dict(name=n, **W.mesh_data(w)) for n, w, _, _ in parts
                                if n.startswith(("front_tensioner_nut_", "klicky_probe_screw_")))
        W.route_review(wiring, out / "route_review.csv")
        (out / "motion.json").write_text(json.dumps(motion, separators=(",", ":")), encoding="utf-8")
        print(r, flush=True)
    if render:
        render_wired(machine, wiring)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    for flag in ("export", "verify", "render", "wired"):
        ap.add_argument(f"--{flag}", action="store_true")
    a = ap.parse_args()
    every = not (a.export or a.verify or a.render)
    if a.wired:
        return wired_assembly(a.export or every, a.render or every, a.verify or every)
    if a.export or every:
        export_all()
    if a.render or every:
        render_all()
        render_rev3()
    return verify() if a.verify or every else 0


if __name__ == "__main__":
    sys.exit(main())
