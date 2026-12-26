"""P180 Mini: shared primitives, colours, part records and purchased-hardware models.

Every size that locates something comes from params.py / component_specs.json. Numbers written here are catalogue
sizes of standard hardware (ISO 4762 heads, nyloc heights, slot lips) or cosmetics.

Conventions
  * millimetres, machine frame of params.py (X right, Y rear, Z up, nozzle over X0 Y0 at Z = BED_TOP)
  * threads are modelled at nominal diameter in both screw and nut, so a correct joint has zero overlap
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import params as P  # noqa: E402

# --------------------------------------------------------------------------- colours (sRGB 0..1)
PALETTE = {
    "extrusion": (0.17, 0.18, 0.20), "charcoal": (0.13, 0.145, 0.165), "teal": (0.02, 0.60, 0.50), "light": (0.84, 0.86, 0.88),
    "steel": (0.76, 0.78, 0.82), "carriage": (0.30, 0.33, 0.37), "brass": (0.83, 0.66, 0.26), "motor": (0.11, 0.11, 0.13),
    "motor_silver": (0.70, 0.72, 0.75), "belt": (0.07, 0.07, 0.08), "aluminium": (0.80, 0.82, 0.85), "bed": (0.24, 0.24, 0.26),
    "pei": (0.70, 0.55, 0.22), "pcb": (0.05, 0.22, 0.17), "psu": (0.76, 0.78, 0.80), "copper": (0.80, 0.44, 0.24),
    "fan": (0.09, 0.09, 0.10), "screw": (0.20, 0.21, 0.23), "zinc": (0.80, 0.81, 0.83), "earth": (0.36, 0.72, 0.20),
    "red": (0.80, 0.16, 0.14), "tpu": (0.07, 0.07, 0.08), "ptfe": (0.93, 0.94, 0.95), "white": (0.93, 0.93, 0.91),
    "spool": (0.28, 0.30, 0.33), "filament": (0.00, 0.68, 0.58), "blue": (0.12, 0.35, 0.72), "magnet": (0.62, 0.64, 0.68),
}

# motion groups: what a part follows when an axis moves
STATIC, BED, ARM, HEAD = "static", "bed", "arm", "head"


@dataclass
class Part:
    name: str
    shape: cq.Workplane
    mat: str
    group: tuple[str, str]                 # (top level, second level) of the STEP tree
    glb: str
    motion: str = STATIC
    printed: str = ""                      # name of the unique printed part, empty for bought parts
    meta: dict = field(default_factory=dict)
    flexible: bool = False                 # cables and tubes: drawn for one pose, never part of a clash proof


# --------------------------------------------------------------------------- STEP tree
G_EXT = ("01_Base_And_Tower", "01a_2040_Extrusions")
G_GUS = ("01_Base_And_Tower", "01b_Printed_Gussets_And_Feet")
G_SPOOL = ("01_Base_And_Tower", "01c_Bambu_Spool_Holder")
G_YRAIL = ("02_Y_Bed_Assembly", "02a_Y_Rail_And_Drive")
G_BED = ("02_Y_Bed_Assembly", "02b_Bed_Carriage_And_Heated_Bed")
G_Z = ("03_Z_Tower_And_X_Cantilever", "03a_Z_Rail_And_TR8x2_Drive")
G_X = ("03_Z_Tower_And_X_Cantilever", "03b_X_Arm_And_Rail")
G_HOT = ("04_Direct_Drive_Toolhead", "04a_Carriage_And_Hotend")
G_EXTR = ("04_Direct_Drive_Toolhead", "04b_HGX_Lite_Extruder")
G_COOL = ("04_Direct_Drive_Toolhead", "04c_Cooling_And_Probe")
G_PSU = ("05_Electronics_And_Safety", "05a_PSU_And_Mains_Guard")
G_MCU = ("05_Electronics_And_Safety", "05b_SKR_Pico_And_IEC_Box")
TREE_ORDER = [G_EXT, G_GUS, G_SPOOL, G_YRAIL, G_BED, G_Z, G_X, G_HOT, G_EXTR, G_COOL, G_PSU, G_MCU]
FAST = "06_Hardware_Fasteners"


# --------------------------------------------------------------------------- primitives
def B(x0, x1, y0, y1, z0, z1, ch: float = 0.0, sel: str = "|Z") -> cq.Workplane:
    """Axis-aligned box from absolute bounds, optional chamfer on the selected edges."""
    w = cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
    return w.edges(sel).chamfer(ch) if ch else w


def BB(b, ch: float = 0.0, sel: str = "|Z") -> cq.Workplane:
    """Box from a params.py bounding box tuple."""
    return B(*b, ch, sel)


def _cyl(p, d, r, l) -> cq.Workplane:
    return cq.Workplane(obj=cq.Solid.makeCylinder(r, l, cq.Vector(*p), cq.Vector(*d)))


def CX(y, z, r, x0, x1):
    return _cyl((x0, y, z), (1, 0, 0), r, x1 - x0)


def CY(x, z, r, y0, y1):
    return _cyl((x, y0, z), (0, 1, 0), r, y1 - y0)


def CZ(x, y, r, z0, z1):
    return _cyl((x, y, z0), (0, 0, 1), r, z1 - z0)


def CONE(p, d, r0, r1, l) -> cq.Workplane:
    return cq.Workplane(obj=cq.Solid.makeCone(r0, r1, l, cq.Vector(*p), cq.Vector(*d)))


def PZ(pts, z0, z1):
    return cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0).translate((0, 0, z0))


def PX(pts_yz, x0, x1):
    return cq.Workplane("YZ").polyline(pts_yz).close().extrude(x1 - x0).translate((x0, 0, 0))


def PY(pts_xz, y0, y1):
    return cq.Workplane("XZ").polyline(pts_xz).close().extrude(-(y1 - y0)).translate((0, y0, 0))


def _hex(af, l, flat_deg=0.0):
    return cq.Workplane("XY").polygon(6, af / math.cos(math.pi / 6)).extrude(l).rotate((0, 0, 0), (0, 0, 1), flat_deg)


_ROT = {"+Z": None, "-Z": ((1, 0, 0), 180), "+Y": ((1, 0, 0), -90), "-Y": ((1, 0, 0), 90), "+X": ((0, 1, 0), 90), "-X": ((0, 1, 0), -90)}


def point(w: cq.Workplane, axis: str, at) -> cq.Workplane:
    """Turn a part drawn along +Z so that its +Z points along axis, then move its origin to `at`."""
    r = _ROT[axis]
    if r:
        w = w.rotate((0, 0, 0), r[0], r[1])
    return w.translate(tuple(at))


def HEX(axis: str, at, af, l, flat_deg=0.0):
    return point(_hex(af, l, flat_deg), axis, at)


def fuse(first, *rest):
    out = first
    for r in rest:
        out = out.union(r)
    return out.clean()


def carve(body, *tools):
    for t in tools:
        body = body.cut(t)
    return body.clean()


def tube(points, r) -> cq.Workplane:
    """Smooth round cable through the points."""
    path = cq.Workplane("XY").spline([cq.Vector(*p) for p in points])
    t = path.val().tangentAt(0)
    return cq.Workplane(cq.Plane(origin=points[0], normal=t.toTuple())).circle(r).sweep(path)


# --------------------------------------------------------------------------- fasteners, +Z = shank direction, origin = head seat
SCREW_HEAD = {5: (8.5, 5.0, 4.0), 3: (5.5, 3.0, 2.5)}                     # ISO 4762 (BOM: socket head for M5 and M3): head d, h, key
SLOT_LIP, SLOT_IN, SLOT_OPEN, SLOT_D = 1.8, 5.5, 3.1, P.EXT["slot_depth"]
M5_CLR, M3_CLR, M5_CB, M3_CB, INSERT_D, INSERT_L = 5.4, 3.4, 9.6, 6.4, 4.6, 4.0


def screw(axis: str, at, d: int, l: float) -> cq.Workplane:
    """ISO 4762 socket head cap screw. at = centre of the seat, axis = direction of the shank."""
    hd, hh, key = SCREW_HEAD[d]
    s = CZ(0, 0, hd / 2, -hh, 0).edges("<Z").chamfer(0.06 * d).union(CZ(0, 0, d / 2, 0, l).edges(">Z").chamfer(0.12 * d))
    return point(s.cut(_hex(key, 0.55 * hh).translate((0, 0, -hh))), axis, at)


def csk(axis: str, at, l: float) -> cq.Workplane:
    """M3 ISO 10642 countersunk, at = centre of the flush top face, l counts the head."""
    s = CONE((0, 0, 0), (0, 0, 1), 3.0, 1.5, 1.7).union(CZ(0, 0, 1.5, 1.6, l))
    return point(s.cut(_hex(2.0, 1.1)), axis, at)


def nyloc(axis: str, at, d: int, flat_deg=0.0) -> cq.Workplane:
    af, h = {5: (8.0, 5.0), 3: (5.5, 4.0)}[d]
    n = _hex(af, h, flat_deg).cut(CZ(0, 0, d / 2, -1, h + 1))
    return point(n, axis, at)


def hexnut_m3(at) -> cq.Workplane:
    return _hex(5.5, 2.4).cut(CZ(0, 0, 1.5, -1, 4)).translate(tuple(at))


def insert_m3(axis: str, at) -> cq.Workplane:
    """Heat-set insert, axis points into the plastic."""
    return point(CZ(0, 0, INSERT_D / 2, 0, INSERT_L).cut(CZ(0, 0, 1.5, -1, INSERT_L + 1)), axis, at)


def insert_hole(axis: str, at, depth=7.5) -> cq.Workplane:
    return point(CZ(0, 0, INSERT_D / 2, -0.01, depth), axis, at)


def tnut(axis: str, at, d: int, along: str) -> cq.Workplane:
    """Hammer-head T-nut. at = point on the extrusion face, axis = into the slot, along = slot direction (X, Y or Z)."""
    pr = [(-5.0, SLOT_LIP + .1), (5.0, SLOT_LIP + .1), (5.0, 3.3), (3.9, 4.75), (-3.9, 4.75), (-5.0, 3.3)]
    w = cq.Workplane("XZ").polyline(pr).close().extrude(10.0).translate((0, 5.0, 0)).cut(CZ(0, 0, d / 2, -1, 9))   # along local Y
    turn = {("X", "Y"): 0, ("X", "Z"): 90, ("Y", "X"): 90, ("Y", "Z"): 0, ("Z", "X"): 90, ("Z", "Y"): 0}[(axis[1], along)]
    return point(w.rotate((0, 0, 0), (0, 0, 1), turn), axis, at)


# --------------------------------------------------------------------------- 2040 extrusion
def profile_2040(length: float) -> cq.Workplane:
    """EU 2040, 6 mm slot, 20 along local X, 40 along local Y, extruded 0..length along Z."""
    body = cq.Workplane("XY").rect(20, 40).extrude(length).edges("|Z").fillet(1.0)
    o, i, d, l = SLOT_OPEN, SLOT_IN, SLOT_D, SLOT_LIP
    s = [(-o - .35, .01), (-o, -.35), (-o, -l), (-i, -l), (-i, -l - 1.6), (-2.9, -d), (2.9, -d), (i, -l - 1.6), (i, -l), (o, -l), (o, -.35), (o + .35, .01)]
    slot = cq.Workplane("XY").polyline(s).close().extrude(length + 2).translate((0, 0, -1))      # floor toward -Y, face at Y = 0
    for ang, at in ((0, (0, 20)), (180, (0, -20)), (-90, (10, 10)), (-90, (10, -10)), (90, (-10, 10)), (90, (-10, -10))):
        body = body.cut(slot.rotate((0, 0, 0), (0, 0, 1), ang).translate((*at, 0)))
    core = cq.Workplane("XY").pushPoints([(0, 10), (0, -10)]).circle(2.1).extrude(length + 2).translate((0, 0, -1))
    return body.cut(core)


# --------------------------------------------------------------------------- MGN12
def mgn12_rail(length: float) -> cq.Workplane:
    """Along X, centred, base on z = 0."""
    w, h = P.RAIL["rail_w"] / 2, P.RAIL["rail_h"]
    pr = [(-w + .4, 0), (w - .4, 0), (w, .4), (w, 3.2), (w - 1.2, 4), (w - 1.2, 5.4), (w, 6.2), (w, h - .4), (w - .4, h),
          (-w + .4, h), (-w, h - .4), (-w, 6.2), (-w + 1.2, 5.4), (-w + 1.2, 4), (-w, 3.2), (-w, .4)]
    r = cq.Workplane("YZ").polyline(pr).close().extrude(length).translate((-length / 2, 0, 0))
    pts = [(x, 0) for x in rail_holes(length)]
    r = r.cut(cq.Workplane("XY").pushPoints(pts).circle(1.75).extrude(h + 1))
    return r.cut(cq.Workplane("XY").workplane(offset=P.RAIL["rail_web_under_head"]).pushPoints(pts).circle(3.0).extrude(6))


def rail_holes(length: float) -> list[float]:
    n = int(length // P.RAIL["hole_pitch"])
    return [(i - (n - 1) / 2) * P.RAIL["hole_pitch"] for i in range(n)]


def mgn12h() -> cq.Workplane:
    """Along X, centred, z from the rail base; top face at assembly_h."""
    L, W, H = P.RAIL["carriage_l"], P.RAIL["carriage_w"], P.RAIL["assembly_h"]
    b = B(-16.2, 16.2, -W / 2, W / 2, 3, H, .6, "|X")
    for s in (-1, 1):
        x0, x1 = sorted((s * 16.2, s * L / 2))
        b = b.union(B(x0, x1, -W / 2 + .5, W / 2 - .5, 3.4, H - .4, 1.4, "|X"))
    b = b.cut(B(-L, L, -6.3, 6.3, -1, P.RAIL["rail_h"] + .3))
    q = P.RAIL["bolt_pattern"] / 2
    for x in (-q, q):
        for y in (-q, q):
            b = b.cut(CZ(x, y, 1.5, H - P.RAIL["thread_depth"], H + 1))
    return b


# --------------------------------------------------------------------------- motors, pulleys, belt, fans
def nema17(prefix: str) -> list[tuple[str, cq.Workplane, str]]:
    """Mounting face on z = 0, body toward -Z, shaft toward +Z."""
    m, h = P.MOT, P.MOT["body_l"]
    f = m["face"] / 2

    def sq(z0, z1, a, c):
        return cq.Workplane("XY").rect(2 * a, 2 * a).extrude(z1 - z0).edges("|Z").chamfer(c).translate((0, 0, z0))
    lam = sq(-h + 8, -8, f - .2, 4.2)
    front, rear = sq(-8, 0, f, 3.2), sq(-h, -h + 8, f, 3.2)
    front = front.union(CZ(0, 0, m["pilot_d"] / 2, 0, m["pilot_h"]))
    q = m["hole_spacing"] / 2
    for sx in (-q, q):
        for sy in (-q, q):
            front = front.cut(CZ(sx, sy, 1.5, -m["thread_depth"], 1))
    front = front.cut(CZ(0, 0, m["shaft_d"] / 2, -9, 5))
    shaft = CZ(0, 0, m["shaft_d"] / 2, -8, m["shaft_l"]).edges(">Z").chamfer(.4)
    return [(f"{prefix}_stator", lam, "motor"), (f"{prefix}_rear_bell", rear, "motor_silver"),
            (f"{prefix}_front_bell", front, "motor_silver"), (f"{prefix}_shaft", shaft, "steel")]


GT2_TIP = 0.254                            # pitch line to tooth tip land of the pulley = belt web underside
GT2_BACK = 0.376                           # pitch line to belt back
GT2_TOOTH = 0.75


def gt2_wheel(flange_d: float, h: float, belt_centre: float, land: float = 7.0) -> cq.Workplane:
    """20T wheel on z = 0..h with the belt centre plane at belt_centre."""
    ro = P.PUL["pitch_d"] / 2 - GT2_TIP
    a, b = belt_centre - land / 2, belt_centre + land / 2
    w = CZ(0, 0, ro, a, b).cut(cq.Workplane("XY").workplane(offset=a).polarArray(ro - .15, 0, 360, 20).circle(.55).extrude(land))
    w = w.union(CZ(0, 0, flange_d / 2, max(0, a - 1), a).edges().chamfer(.2)).union(CZ(0, 0, flange_d / 2, b, min(h, b + 1)).edges().chamfer(.2))
    if b + 1 < h - .5:
        w = w.union(CZ(0, 0, flange_d / 2, b + .5, h)).cut(CX(0, (b + h) / 2 + .5, 1.5, 0, 20))
    return w.cut(CZ(0, 0, P.PUL["bore"] / 2, -1, h + 1))


def fan_4010() -> cq.Workplane:
    """Centred, z = 0..10, axis Z."""
    w, t = P.FAN["w"], P.FAN["t"]
    f = cq.Workplane("XY").rect(w, w).extrude(t).edges("|Z").fillet(2.5).cut(CZ(0, 0, 19, -1, t + 1))
    f = f.cut(cq.Workplane("XY").rect(32, 32, forConstruction=True).vertices().circle(1.7).extrude(t + 1))
    rotor = CZ(0, 0, 12, 1, t - .6).edges(">Z").chamfer(.6)
    for k in range(7):
        blade = B(11, 18.2, -.6, .6, 1.5, t - 1.4).rotate((0, 0, 5), (1, 0, 5), 32).rotate((0, 0, 0), (0, 0, 1), k * 360 / 7)
        rotor = rotor.union(blade)
    for k in range(4):
        f = f.union(B(11, 19.5, -.9, .9, 0, 1.2).rotate((0, 0, 0), (0, 0, 1), 45 + 90 * k))
    return f.union(rotor).union(CZ(0, 0, 12, 0, 1.2))


def solids(w: cq.Workplane) -> list[cq.Solid]:
    return w.solids().vals()


def one_solid(name: str, w: cq.Workplane) -> cq.Workplane:
    """Raise unless w is exactly one valid closed solid."""
    s = solids(w)
    if len(s) != 1 or not s[0].isValid() or s[0].Volume() <= 0:
        raise ValueError(f"{name}: {len(s)} solids, volumes {[round(x.Volume(), 2) for x in s]}, valid {[x.isValid() for x in s]}")
    return cq.Workplane(obj=s[0])
