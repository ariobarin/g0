"""Shared primitives and purchased-hardware models for xy_gantry.py and toolhead.py.

Everything dimensional comes from params.py / component_specs.json; values that are
only typical catalogue sizes (screw heads, fin counts ...) are local cosmetics.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, str(Path(__file__).resolve().parent))
import params as P  # noqa: E402

Part = tuple[str, cq.Workplane, str, bool]   # (name, solid, PALETTE key, printable)


# --------------------------------------------------------------------------- primitives
def B(x0, x1, y0, y1, z0, z1, ch: float = 0.0, sel: str = "|Z") -> cq.Workplane:
    """Axis-aligned box from absolute bounds, optional chamfer on selected edges."""
    w = cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
    return w.edges(sel).chamfer(ch) if ch else w


def CZ(x, y, r, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").circle(r).extrude(z1 - z0).translate((x, y, z0))


def CY(x, z, r, y0, y1) -> cq.Workplane:
    s = cq.Solid.makeCylinder(r, y1 - y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0))
    return cq.Workplane(obj=s)


def CX(y, z, r, x0, x1) -> cq.Workplane:
    s = cq.Solid.makeCylinder(r, x1 - x0, cq.Vector(x0, y, z), cq.Vector(1, 0, 0))
    return cq.Workplane(obj=s)


def TEAR(axis: str, a, b, r, l0, l1, roof: str) -> cq.Workplane:
    """Hole along `axis` whose roof is a 45 deg peak toward `roof` (+-X/Y/Z) = printable sideways without support.
    a, b are the two coordinates used by CX (y, z), CY (x, z) and CZ (x, y)."""
    bore, prism = {"X": (CX, PX), "Y": (CY, PY), "Z": (CZ, PZ)}[axis]
    s = 1 if roof[0] == "+" else -1
    k, t = r * math.sqrt(0.5), r * math.sqrt(2)
    if roof[1] == {"X": "Y", "Y": "X", "Z": "X"}[axis]:
        pts = [(a + s * k, b - k), (a + s * t, b), (a + s * k, b + k), (a, b)]
    else:
        pts = [(a - k, b + s * k), (a, b + s * t), (a + k, b + s * k), (a, b)]
    return bore(a, b, r, l0, l1).union(prism(pts, l0, l1))


def PZ(pts, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0).translate((0, 0, z0))


def PX(pts_yz, x0, x1) -> cq.Workplane:
    return cq.Workplane("YZ").polyline(pts_yz).close().extrude(x1 - x0).translate((x0, 0, 0))


def PY(pts_xz, y0, y1) -> cq.Workplane:
    # "XZ" normal is -Y, so extrude negatively to go +Y
    return cq.Workplane("XZ").polyline(pts_xz).close().extrude(-(y1 - y0)).translate((0, y0, 0))


def HEXZ(x, y, af, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY").polygon(6, af / math.cos(math.pi / 6)).extrude(z1 - z0).translate((x, y, z0))


def HEXY(x, z, af, y0, y1) -> cq.Workplane:
    w = cq.Workplane("XZ").polygon(6, af / math.cos(math.pi / 6)).extrude(-(y1 - y0))
    return w.translate((x, y0, z))


def fuse(first: cq.Workplane, *rest: cq.Workplane) -> cq.Workplane:
    out = first
    for r in rest:
        out = out.union(r)
    return out.clean()


def carve(body: cq.Workplane, *tools: cq.Workplane) -> cq.Workplane:
    for t in tools:
        body = body.cut(t)
    return body.clean()


def mirror_x(w: cq.Workplane) -> cq.Workplane:
    return w.mirror("YZ")


# --------------------------------------------------------------------------- fasteners
def shcs_z(x, y, d, seat_z, length) -> cq.Workplane:
    """Socket-head cap screw pointing -Z; seat_z = underside of the head."""
    head_d, socket = 1.7 * d, 0.8 * d
    w = CZ(x, y, head_d / 2, seat_z, seat_z + d).edges(">Z").chamfer(0.08 * d)
    w = w.union(CZ(x, y, d / 2, seat_z - length, seat_z))
    return w.cut(HEXZ(x, y, socket, seat_z + 0.45 * d, seat_z + d + 1))


def bhcs(axis: str, x, y, z, d, length) -> cq.Workplane:
    """Button-head screw. (x,y,z) = underside of head; axis = direction the SHANK points."""
    # real heads: M5 = ISO 4762 socket head 8.5 x 5.0, M3 / M2.5 = ISO 7380 button 5.7 x 1.65 / 4.7 x 1.5
    hd, h, af = {5: (8.5, 5.0, 4.0), 3: (5.7, 1.65, 2.0), 2.5: (4.7, 1.5, 1.5)}.get(d, (1.84 * d, 0.55 * d, 0.6 * d))
    s = CZ(0, 0, hd / 2, 0, h).edges(">Z").chamfer(0.08 * d).union(CZ(0, 0, d / 2, -length, 0))
    s = s.cut(HEXZ(0, 0, af, h * 0.45, h + 1))
    rot = {"-Z": None, "+Z": ((1, 0, 0), 180), "+Y": ((1, 0, 0), 90), "-Y": ((1, 0, 0), -90),
           "-X": ((0, 1, 0), 90), "+X": ((0, 1, 0), -90)}[axis]
    if rot:
        s = s.rotate((0, 0, 0), rot[0], rot[1])
    return s.translate((x, y, z))


def m5_nut_z(x, y, z0) -> cq.Workplane:
    return HEXZ(x, y, 8.0, z0, z0 + 5.0).cut(CZ(x, y, 2.5, z0 - 1, z0 + 6))   # DIN 985 nyloc


# --------------------------------------------------------------------------- 2020 extrusion
def _profile_2020(length: float) -> cq.Workplane:
    """6 mm-slot 2020 profile, centred, extruded along +Z from 0."""
    h = P.EXT / 2
    o = P.EXT_SLOT / 2 + 0.1
    body = cq.Workplane("XY").rect(P.EXT, P.EXT).extrude(length).edges("|Z").fillet(0.8)
    slot = PZ([(-o, h + 1), (-o, h - 1.8), (-5.5, h - 1.8), (-5.5, h - 3.4), (-2.9, 3.9),
               (2.9, 3.9), (5.5, h - 3.4), (5.5, h - 1.8), (o, h - 1.8), (o, h + 1)], -1, length + 1)
    for k in range(4):
        body = body.cut(slot.rotate((0, 0, 0), (0, 0, 1), 90 * k))
    return body.cut(CZ(0, 0, 2.1, -1, length + 1))


def extrusion_x(x0, x1, y, z) -> cq.Workplane:
    return _profile_2020(x1 - x0).rotate((0, 0, 0), (0, 1, 0), 90).translate((x0, y, z))


# --------------------------------------------------------------------------- MGN12
def mgn12_rail(length: float) -> cq.Workplane:
    """Along X, centred, base on z=0, height +Z."""
    w, h = P.RAIL_W / 2, P.RAIL_H
    prof = [(-w + .4, 0), (w - .4, 0), (w, .4), (w, 3.2), (w - 1.2, 4.0), (w - 1.2, 5.4), (w, 6.2),
            (w, h - .4), (w - .4, h), (-w + .4, h), (-w, h - .4), (-w, 6.2), (-w + 1.2, 5.4),
            (-w + 1.2, 4.0), (-w, 3.2), (-w, .4)]
    r = cq.Workplane("YZ").polyline(prof).close().extrude(length).translate((-length / 2, 0, 0))
    n = int(length // P.RAIL_HOLE_PITCH)
    xs = [(i - (n - 1) / 2) * P.RAIL_HOLE_PITCH for i in range(n)]
    pts = [(x, 0) for x in xs]
    r = r.cut(cq.Workplane("XY").pushPoints(pts).circle(1.75).extrude(h + 1))
    return r.cut(cq.Workplane("XY").workplane(offset=h - 4.5).pushPoints(pts).circle(3.0).extrude(6))


def mgn12h_carriage() -> cq.Workplane:
    """Along X, centred on the rail, z measured from the rail base (top = CARR_ASSY_H)."""
    L, W, H = P.CARR_LEN, P.CARR_W, P.CARR_ASSY_H
    body = B(-16.2, 16.2, -W / 2, W / 2, 3.0, H, 0.6, "|X")
    for s in (-1, 1):
        x0, x1 = sorted((s * 16.2, s * L / 2))
        body = body.union(B(x0, x1, -W / 2 + .5, W / 2 - .5, 3.4, H - .5, 1.6, "|X"))
    body = body.cut(B(-L, L, -P.RAIL_W / 2 - .3, P.RAIL_W / 2 + .3, -1, P.RAIL_H + .3))
    bx, by = P.CARR_BOLT_X / 2, P.CARR_BOLT_Y / 2
    for x in (-bx, bx):
        for y in (-by, by):
            body = body.cut(CZ(x, y, 1.5, H - 3.5, H + 1))
    return body


# --------------------------------------------------------------------------- pulleys / motors
def gt2_wheel(x, y, zc, flange_d, bore, hub: str | None = None, root_d: float | None = None) -> cq.Workplane:
    """20T GT2 wheel centred on belt plane zc. hub = 'down'/'up' adds a set-screw hub (16 mm total)."""
    h = P.IDLER_20T_H
    od = P.PULLEY_20T_PD - 0.508                         # tooth-tip OD = PD - 2*0.254
    z0, z1 = -h / 2, h / 2
    w = CZ(0, 0, od / 2, z0, z1)
    r = od / 2 - 0.2
    grooves = cq.Workplane("XY").workplane(offset=z0 + 1).polarArray(r, 0, 360, 20).circle(0.6).extrude(h - 2)
    w = w.cut(grooves)
    for a, b in ((z0, z0 + 1), (z1 - 1, z1)):
        w = w.union(CZ(0, 0, flange_d / 2, a, b).edges().chamfer(0.25))
    if hub:
        hl = P.SPECS["pulley_20t"]["height"] - h
        a, b = (z0 - hl, z0) if hub == "down" else (z1, z1 + hl)
        w = w.union(CZ(0, 0, flange_d / 2, a, b)).cut(CX(0, (a + b) / 2, 1.5, 0, 20))
    return w.cut(CZ(0, 0, bore / 2, -30, 30)).translate((x, y, zc))


def nema17(x, y, z0, z1, prefix: str) -> list[Part]:
    """NEMA 17, shaft +Z. Body faces at z0..z1."""
    f = 21.0                                             # 42.0 square; see DESIGN NOTE in xy_gantry
    def sq(a, b, half, c):
        return cq.Workplane("XY").rect(2 * half, 2 * half).extrude(b - a).edges("|Z").chamfer(c).translate((0, 0, a))
    lam = sq(z0 + 9, z1 - 9, f - 0.15, 4.2)
    for k in range(1, 6):                                # lamination grooves
        zz = z0 + 9 + k * (z1 - z0 - 18) / 6
        lam = lam.cut(sq(zz, zz + .3, f + 1, 1).cut(sq(zz - 1, zz + 1, f - .55, 4.2)))
    rear = sq(z0, z0 + 9, f, 3.2).cut(CZ(0, 0, 6, z0 - 1, z0 + 1))
    front = sq(z1 - 9, z1, f, 3.2).union(CZ(0, 0, P.NEMA17_PILOT_D / 2, z1, z1 + 2))
    q = P.NEMA17_HOLES / 2
    for sx in (-q, q):
        for sy in (-q, q):
            front = front.cut(CZ(sx, sy, 1.5, z1 - 4.5, z1 + 1))
    front = front.cut(CZ(0, 0, 2.8, z1 - 5, z1 + 3))
    rs = P.NEMA17_SHAFT_D / 2
    shaft = CZ(0, 0, rs, z1 - 5, z1 + P.NEMA17_SHAFT_LEN).edges(">Z").chamfer(.4)
    shaft = shaft.cut(B(-5, 5, rs - .5, 5, z1 + 5, z1 + 30))
    t = (x, y, 0)
    return [(f"{prefix}_laminations", lam.translate(t), "motor", False),
            (f"{prefix}_rear_bell", rear.translate(t), "motor_silver", False),
            (f"{prefix}_front_bell", front.translate(t), "motor_silver", False),
            (f"{prefix}_shaft", shaft.translate(t), "steel", False)]


def solid_check(name: str, w: cq.Workplane) -> cq.Solid:
    """Raise unless w is exactly one valid closed solid."""
    s = w.val()
    sols = w.solids().vals()
    if len(sols) != 1 or not sols[0].isValid() or sols[0].Volume() <= 0:
        raise ValueError(f"{name}: solids={len(sols)} valid={[x.isValid() for x in sols]} "
                         f"vol={[round(x.Volume(), 2) for x in sols]} type={s.ShapeType()}")
    return sols[0]
