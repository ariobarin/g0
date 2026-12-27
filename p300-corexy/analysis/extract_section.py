r"""Cut the real G0-300 toolhead solids with the vertical plane through the nozzle axis along the right-hand jet.

Run with the CAD environment (needs cadquery), from p300-corexy/analysis:  python extract_section.py ../cad
A second argument names the output file (default duct_section.json, which duct_cfd_lbm.py reads). Coordinates: s = distance from the nozzle axis toward the
duct mouth, z = height above the nozzle tip (machine Z - 427), both in mm.
"""
import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
cad = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(cad))
import cadquery as cq  # noqa: E402
import toolhead as T  # noqa: E402

if hasattr(T, "JET_PLAN"):
    (u0, w0), (u1, w1) = T.JET_PLAN[1], T.JET_PLAN[2]
    aim = math.atan2(w0 - w1, u1 - u0)
else:
    aim = math.radians(T.JET_A)                      # plan direction of the jet, from +u toward -w
OFFSET = 2.0                                             # duct cut is shifted sideways to miss the 0.9 mm web on the jet centre line
Z1 = T.NZ + 24.0


def section(solid, off=0.0):
    """Polygons (exterior, holes) of the cut, in (s, z)."""
    m = solid.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), math.degrees(aim)).translate(cq.Vector(0, 0, -T.NZ))
    face = cq.Face.makePlane(120, 120, cq.Vector(0, off, 0), cq.Vector(0, 1, 0))
    cut = m.intersect(face)
    out = []
    for f in cut.Faces():
        rings = []
        for w in [f.outerWire(), *f.innerWires()]:
            pts = []
            for e in _ordered(w):
                pts += e
            rings.append(pts)
        out.append(rings)
    return out


def _ordered(w):
    n = 400
    ps = w.positions([i / n for i in range(n)])
    # keep the true corners as well as evenly spaced samples
    vs = [(v.X, v.Z) for v in w.Vertices()]
    pts = [(p.x, p.z) for p in ps]
    for v in vs:
        i = min(range(len(pts)), key=lambda k: (pts[k][0] - v[0]) ** 2 + (pts[k][1] - v[1]) ** 2)
        pts[i] = v
    return [[(round(a, 4), round(b, 4)) for a, b in pts]]


parts = {"duct": (T.part_duct().val(), OFFSET), "backplate": (T.backplate().val(), 0), "klicky_mount": (T.klicky_mount().val(), 0)}
for n, w, *_ in T.hotend():
    parts[n.replace("hotend_", "")] = (w.val(), 0)
res = {"source": "p300-corexy/cad/toolhead.py", "nozzle_z": T.NZ, "duct_bottom_z": T.DUCT_BOT, "jet_plan_aim_deg": math.degrees(aim),
       "duct_cut_offset_mm": OFFSET, "jet_z": T.JET_Z, "parts": {}}
for n, (s, off) in parts.items():
    res["parts"][n] = section(s, off)
    for r in res["parts"][n]:
        xs, zs = zip(*r[0])
        if min(zs) < 24:
            print(f"{n:16s} s {min(xs):7.2f}..{max(xs):7.2f}  z {min(zs):6.2f}..{max(zs):6.2f}  holes {len(r) - 1}")
Path(__file__).with_name(sys.argv[2] if len(sys.argv) > 2 else "duct_section.json").write_text(json.dumps(res))
print("aim", math.degrees(aim))
