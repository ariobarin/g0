"""Printable workshop aids. They are not part of the machine and are not in the assembly.

    python cad/jigs.py          export both STLs to cad/exports/stl and check them

cal_gauge_fits           print 1x before the full set, in the filament of the real parts. Bores come from params.py.
mgn12_2020_centering_jig print 2x. Press it over a 2020 bar with the rail loose on top, one near each end of the rail,
                         tighten the M3 rail screws through the windows, then move on.

How the jig centres: the channels are 20.2 and 12.2 mm, and clearance alone would let the rail sit up to 0.2 mm off centre.
Four 0.1 mm ribs in each channel therefore close them to the nominal 20.0 and 12.0 mm. The CAD offset is zero; the real
one is the print error of the ribs. Check it: turn the jig end for end. If the rail moves, the error is half that movement.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import params as P  # noqa: E402
from hw_lib import B, CZ, PZ, TEAR, carve, fuse  # noqa: E402

STL_DIR = P.ROOT_DIR / "cad" / "exports" / "stl"

# ------------------------------------------------------------------ fit coupon
H = 9.0                                         # 7 mm bearing pocket on a 2 mm ledge
D = 32.0
D608, D608_ALT = P.BEARING_608_OD + 2 * P.TOL_PRESS_FIT, P.BEARING_608_OD
DLM = P.LM8LUU_OD + 2 * P.TOL_PRESS_FIT
KEY_W, KEY_L = 5.8, 5.5                         # 2020 slot: 6 mm wide, 6 mm deep
BOSS_D, DECK = 8.4, 3.0


def _text(s: str, x, y, size, z=H, depth=0.6) -> cq.Workplane:
    """Engraving in a top face, centred on (x, y)."""
    return cq.Workplane("XY", origin=(x, y, z - depth)).text(s, size, depth + 1, kind="bold", font="Arial")


def _front_text(s: str, x, size=5.0, depth=0.6) -> cq.Workplane:
    """Engraving in the front wall."""
    return cq.Workplane("XZ", origin=(x, depth, H / 2)).text(s, size, depth + 1, kind="bold", font="Arial")


def cal_gauge_fits() -> cq.Workplane:
    ax, bx, cx = 13.6, 37.7, 58.4               # two 608 pockets, LM8LUU bore
    ay, cy = 13.6, 10.1
    boss = (74.1, 9.2)
    b = fuse(B(0, 68.4, 0, D, 0, H, 1.0), B(60, 73, 16, D, 0, H), B(60, 79, 0, D, 0, DECK).cut(B(73, 80, 16, 33, -1, 4)),
             CZ(*boss, BOSS_D / 2, 0, H), B(72, 73 + KEY_L, 24 - KEY_W / 2, 24 + KEY_W / 2, 0, H))
    return carve(
        b,
        CZ(ax, ay, D608 / 2, H - P.BEARING_608_W, H + 1), CZ(ax, ay, 9, -1, H),
        CZ(bx, ay, D608_ALT / 2, H - P.BEARING_608_W, H + 1), CZ(bx, ay, 9, -1, H),
        CZ(cx, cy, DLM / 2, -1, H + 1),
        CZ(*boss, P.M3_INSERT_D / 2, H - 6, H + 1),
        CZ(55.4, 25, P.M5_CLEAR_D / 2, -1, H + 1), CZ(55.4, 25, P.M5_COUNTERBORE_D / 2, H - 5.2, H + 1),
        CZ(64.3, 21.6, P.M3_CLEAR_D / 2, -1, H + 1),
        _text("608ZZ", ax, 28.3, 4.6), _text("608 ALT", bx, 28.3, 4.6), _text("M5", 63.8, 28.4, 4.0), _text("M3", 69.6, 21.6, 3.6),
        _text(f"{KEY_W}", 70.1, 28.4, 3.2), _text(f"{P.M3_INSERT_D}", boss[0], 2.4, 3.6, DECK),
        _front_text(f"{D608:.2f}", ax), _front_text(f"{D608_ALT:.2f}", bx), _front_text(f"{DLM:.2f}", cx - 0.6, 4.6),
    )


# ------------------------------------------------------------------ rail jig, drawn as its cross-section and extruded along the bar
JIG_L = 50.0                                    # two rail screws, 25 mm apart, per position
CH_BAR, CH_RAIL = P.EXT + 0.2, P.RAIL_W + 0.2
SKIRT, SKIRT_T, ROOF = 14.0, 2.4, 4.0
RAIL_GAP = 0.4                                  # roof stays off the rail, so the shoulders seat on the bar
SNAP = 0.45                                     # detent depth into the side slot of the bar


def mgn12_2020_centering_jig() -> cq.Workplane:
    """Section in XY: y = 0 is the bar face the rail sits on, +y away from the bar. Printed standing on its section."""
    w, r, top = CH_BAR / 2, CH_RAIL / 2, P.RAIL_H + RAIL_GAP
    ow = w + SKIRT_T
    c = 1.0
    b = PZ([(-ow, -SKIRT), (-ow, top + ROOF - c), (-ow + c, top + ROOF), (ow - c, top + ROOF), (ow, top + ROOF - c), (ow, -SKIRT)], 0, JIG_L)
    lead = 0.8                                  # funnel at the mouth
    cuts = [PZ([(-w - lead, -SKIRT - 1), (-w - lead, -SKIRT), (-w, -SKIRT + 1.6), (-w, 0), (w, 0), (w, -SKIRT + 1.6), (w + lead, -SKIRT), (w + lead, -SKIRT - 1)], -1, JIG_L + 1),
            B(-r, r, -1, top, -1, JIG_L + 1)]
    for s in (1, -1):                           # relief in the inner corners, so a burr or corner blob cannot tilt the jig
        cuts.append(CZ(s * w, 0, 0.6, -1, JIG_L + 1))
        cuts.append(CZ(s * r, top, 0.5, -1, JIG_L + 1))
    b = carve(b, *cuts)
    for s in (1, -1):
        rib = [(s * (w + 0.5), -5.0), (s * w, -5.0), (s * P.EXT / 2, -4.6), (s * P.EXT / 2, -2.6), (s * w, -2.2), (s * (w + 0.5), -2.2)]
        rail = [(s * (r + 0.5), 0.8), (s * r, 0.8), (s * P.RAIL_W / 2, 1.2), (s * P.RAIL_W / 2, 2.4), (s * r, 2.8), (s * (r + 0.5), 2.8)]
        det = P.EXT / 2 - SNAP
        snap = [(s * (w + 0.5), -12.0), (s * w, -12.0), (s * det, -10.8), (s * det, -9.6), (s * w, -8.4), (s * (w + 0.5), -8.4)]
        for z0, z1 in ((4, 14), (36, 46)):      # short ribs, far apart: the jig cannot yaw on the bar
            b = b.union(_ramped(rib, z0, z1)).union(_ramped(rail, z0, z1))
        b = b.union(_ramped(snap, 20, 30))
    windows = [TEAR("Y", 0, z, 3.5, top - 1, top + ROOF + 1, "+Z") for z in (12.5, 12.5 + P.RAIL_HOLE_PITCH)]
    return carve(b, *windows)


def _ramped(pts, z0, z1) -> cq.Workplane:
    """Prism whose lower end grows out of the wall at 45 deg, so it needs no support."""
    p = PZ(pts, z0, z1)
    s = 1 if pts[0][0] > 0 else -1
    wall = max(abs(x) for x, _ in pts)
    ramp = cq.Workplane("XZ", origin=(0, 40, 0)).polyline([(s * wall, z0), (s * (wall - 4), z0 + 4), (s * (wall - 4), z1), (s * wall, z1)]).close().extrude(80)
    return p.intersect(ramp)


# name: (builder, quantity, face on bed, filament). web/build_web_assets.py reads this table.
JIGS = {
    "cal_gauge_fits": (cal_gauge_fits, 1, "Underside, labels up", "Same as the real parts"),
    "mgn12_2020_centering_jig": (mgn12_2020_centering_jig, 2, "Open end, channel upright", "ASA, ABS or PETG"),
}


def export(folder: Path = STL_DIR) -> None:
    import trimesh
    for name, (build, *_rest) in JIGS.items():
        wp = build()
        assert wp.solids().size() == 1 and wp.val().isValid(), name
        bb = wp.val().BoundingBox()
        wp = wp.translate((-bb.center.x, -bb.center.y, -bb.zmin))
        path = folder / f"{name}.stl"
        cq.exporters.export(wp, str(path), tolerance=0.01, angularTolerance=0.2)
        m = trimesh.load(path)
        assert m.is_watertight and m.body_count == 1 and abs(m.bounds[0][2]) < 1e-4, name
        print(f"{path.name}: {path.stat().st_size:,} bytes, {' x '.join(f'{v:.2f}' for v in m.extents)} mm, {m.volume / 1000:.2f} cm3, watertight, 1 body, Z min {m.bounds[0][2]:.3f}")


if __name__ == "__main__":
    export()
