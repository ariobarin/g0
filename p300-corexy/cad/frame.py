"""P300 CoreXY - frame, corner brackets, fascia, feet, electronics bay and spool holder.

All machine coordinates come from params.py. Literals in this file are local part
features (wall thickness, hole positions inside a bracket), not machine positions.

Corner parts are modelled once in a local frame for the front-left corner: the column
centreline is the origin, +x and +y point into the machine, z is machine Z. The other
three corners are pure 90 degree rotations, so one STL serves all four corners.

Run `python frame.py` to export STEP, STLs and the inspection render.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import cadquery as cq

import params as P

Part = tuple[str, cq.Workplane, str, bool]

EXPORT_DIR = Path(__file__).resolve().parent / "exports"
STL_DIR = EXPORT_DIR / "stl"
RENDER_DIR = EXPORT_DIR / "renders"

HE = P.EXT / 2                      # half extrusion

# --- corner bracket / fascia local design values -----------------------------
SHELL_T = 7.0                       # outer plate thickness (frame faces outward)
SHELL_CH = 7.0                      # 45 deg chamfer on the outer vertical corner
LEG_BEAM = 60.0                     # bracket reach along each beam, from column face
LEG_COL = 95.0                      # bracket reach along the column
GUSSET_LOWER = 30.0                 # in-plane window gusset, lower corners
GUSSET_UPPER = 38.0                 # in-plane window gusset, upper corners (belt loads)
GUSSET_INSET = 1.0                  # keeps gussets off the inner frame plane (A/B motors)
BRKT_CB = 3.0                       # M5 counterbore depth in the 7 mm shell

CORNERS = {                         # name: (column x, column y, rotation about Z)
    "FL": (P.X_LEFT_COL, P.Y_FRONT_COL, 0),
    "FR": (P.X_RIGHT_COL, P.Y_FRONT_COL, 90),
    "RR": (P.X_RIGHT_COL, P.Y_REAR_COL, 180),
    "RL": (P.X_LEFT_COL, P.Y_REAR_COL, 270),
}

# --- electronics placement ---------------------------------------------------
PSU_XY = P.PSU_CENTER_XY
IEC_X = -115.0                      # inlet centre on the rear beam, beside the PSU terminals
IEC_Z = 68.0
IEC_HALF_W = 37.0


# =============================================================================
# Helpers (also used by z_stage.py)
# =============================================================================
def box(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(x, y, z0, z1, d) -> cq.Workplane:
    return cq.Workplane("XY", origin=(x, y, z0)).circle(d / 2).extrude(z1 - z0)


def rod_dir(p, d, length, direction) -> cq.Workplane:
    """Cylinder of diameter d starting at p and running along direction."""
    return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, length, cq.Vector(*p), cq.Vector(*direction)))


def prism_xy(pts, z0, z1) -> cq.Workplane:
    return cq.Workplane("XY", origin=(0, 0, z0)).polyline(pts).close().extrude(z1 - z0)


def prism_xz(pts, y0, y1) -> cq.Workplane:
    """Extrude an (x, z) polygon from y0 to y1 (y1 > y0)."""
    return cq.Workplane("XZ", origin=(0, y1, 0)).polyline(pts).close().extrude(y1 - y0)


def prism_yz(pts, x0, x1) -> cq.Workplane:
    """Extrude a (y, z) polygon from x0 to x1 (x1 > x0)."""
    return cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(pts).close().extrude(x1 - x0)


def union_all(first: cq.Workplane, *rest: cq.Workplane) -> cq.Workplane:
    for r in rest:
        first = first.union(r)
    return first.clean()


def m5_cut(p, direction, depth_cb, reach=40.0) -> cq.Workplane:
    """Clearance hole + counterbore. p lies on the outer face, direction points inward."""
    d = cq.Vector(*direction).normalized()
    start = cq.Vector(*p) - d * 25.0
    cb = rod_dir(start.toTuple(), P.M5_COUNTERBORE_D, 25.0 + depth_cb, d.toTuple())
    return cb.union(rod_dir(p, P.M5_CLEAR_D, reach, d.toTuple()))


def screw(p, direction, d, length, head_d, head_h, hex_af) -> cq.Workplane:
    """Cap screw with a hex socket. p is the head seat; the shank runs along direction."""
    v = cq.Vector(*direction).normalized()
    pl = cq.Plane(origin=p, xDir=(0, 0, 1) if abs(v.z) < 0.9 else (1, 0, 0), normal=v.toTuple())
    s = cq.Workplane(pl).circle(d / 2).extrude(length).faces(">" + _axis(v)).chamfer(0.5)
    h = cq.Workplane(pl).circle(head_d / 2).extrude(-head_h)
    h = h.faces("<" + _axis(v)).chamfer(head_h * 0.3)
    sock = cq.Workplane(pl).workplane(offset=-head_h).polygon(6, hex_af / math.cos(math.pi / 6)).extrude(head_h * 0.55)
    return s.union(h).cut(sock)


def _axis(v: cq.Vector) -> str:
    """CadQuery direction string for an axis-aligned unit vector."""
    for name, c in (("X", v.x), ("Y", v.y), ("Z", v.z)):
        if abs(c) > 0.99:
            return name if c > 0 else f"({-1 if name == 'X' else 0},{-1 if name == 'Y' else 0},{-1 if name == 'Z' else 0})"
    raise ValueError("screw direction must be axis aligned")


def m5_screw(p, direction, depth_cb, length) -> cq.Workplane:
    """M5 screw seated in the counterbore cut by m5_cut with the same p and direction."""
    v = cq.Vector(*direction).normalized()
    return screw((cq.Vector(*p) + v * depth_cb).toTuple(), direction, 5.0, length, 8.5, 5.0, 4.0)


def at_corner(wp: cq.Workplane, corner: str) -> cq.Workplane:
    x, y, a = CORNERS[corner]
    return wp.rotate((0, 0, 0), (0, 0, 1), a).translate((x, y, 0))


def swap_xy(wp: cq.Workplane) -> cq.Workplane:
    """Mirror through the vertical x = y plane."""
    return wp.mirror(cq.Vector(1, -1, 0), (0, 0, 0))


# =============================================================================
# 2020 extrusion
# =============================================================================
SLOT_LIP = 1.8
SLOT_CAV = 5.5                      # cavity half width
SLOT_DEPTH = 6.0


@lru_cache(maxsize=None)
def _extrusion_sketch_points() -> tuple:
    h, s, c = HE, P.EXT_SLOT / 2, 0.8
    web = 1.1                       # diagonal web half offset -> 1.56 mm web
    y_lip, y_core = h - SLOT_LIP, h - SLOT_DEPTH
    side = [
        (-h + c, h), (-s - 0.3, h), (-s, h - 0.3), (-s, y_lip), (-SLOT_CAV, y_lip),
        (-SLOT_CAV, SLOT_CAV + web), (-(y_core - web), y_core), (y_core - web, y_core),
        (SLOT_CAV, SLOT_CAV + web), (SLOT_CAV, y_lip), (s, y_lip), (s, h - 0.3), (s + 0.3, h), (h - c, h),
    ]
    pts = []
    for k in range(4):              # clockwise: rotate by -90 deg each side
        a = -math.pi / 2 * k
        ca, sa = round(math.cos(a)), round(math.sin(a))
        pts += [(x * ca - y * sa, x * sa + y * ca) for x, y in side]
    return tuple(pts)


def make_2020_extrusion(length: float) -> cq.Workplane:
    """2020 profile, 6 mm T-slots, 5 mm centre bore, along +Z from z = 0."""
    return (
        cq.Workplane("XY").polyline(list(_extrusion_sketch_points())).close().extrude(length)
        .cut(cq.Workplane("XY").circle(2.5).extrude(length))
    )


def beam_x(length, y, z, x_center=0.0) -> cq.Workplane:
    return make_2020_extrusion(length).rotate((0, 0, 0), (0, 1, 0), 90).translate((x_center - length / 2, y, z))


def beam_y(length, x, z, y_center=0.0) -> cq.Workplane:
    return make_2020_extrusion(length).rotate((0, 0, 0), (1, 0, 0), -90).translate((x, y_center - length / 2, z))


def slot_clip(length: float) -> cq.Workplane:
    """Two-prong snap clip for a 6 mm slot. x = across slot, +y = into slot, extruded +z."""
    prong = [(0.9, -0.6), (2.7, -0.6), (2.7, 1.95), (3.5, 2.5), (3.5, 2.9), (2.4, 4.6), (0.9, 4.6)]
    a = prism_xy(prong, 0, length)
    b = prism_xy([(-x, y) for x, y in prong], 0, length)
    # 45 deg lead on both ends so the clip prints standing up without support
    wedge = prism_yz([(-0.6, 0), (4.7, 5.3), (4.7, length - 5.3), (-0.6, length)], -5, 5)
    return cq.Workplane(obj=cq.Compound.makeCompound([a.intersect(wedge).val(), b.intersect(wedge).val()]))


# =============================================================================
# Corner brackets, fascia, feet, front bezel
# =============================================================================
def _bracket_holes():
    """(x, z) M5 positions on one shell plate: two into the beam, one into the column."""
    return [(HE + 20.0, HE), (HE + 50.0, HE), (0.0, 62.0)]


@lru_cache(maxsize=None)
def corner_bracket_lower_local(gusset: float = GUSSET_LOWER) -> cq.Workplane:
    o = -HE - SHELL_T               # outer shell face
    xe = HE + LEG_BEAM
    plate = prism_xz([(o, 0), (xe, 0), (xe, 22), (HE, 22 + LEG_BEAM), (HE, LEG_COL), (o, LEG_COL)], o, -HE)
    plate = plate.faces("<Y").edges().chamfer(1.2)
    # recessed triangular panel between the edge ribs
    plate = plate.cut(prism_xz([(HE + 6, 25), (HE + 43, 25), (HE + 6, 62)], o - 1, o + 1.8))
    # window gusset: sits on the beam and against the column, inside the frame plane
    web = prism_xz([(HE, P.EXT), (HE + gusset, P.EXT), (HE, P.EXT + gusset)], -HE - 0.5, HE - GUSSET_INSET)
    # 45 deg underside: the web grows out of the shell plate, so the bracket prints beam end down without support
    web = web.cut(prism_yz([(-HE, P.EXT - 1), (HE + 1, P.EXT - 1), (HE + 1, P.EXT + 2 * HE + 1), (-HE, P.EXT)], HE - 1, HE + gusset + 1))
    half = plate.union(web)
    body = half.union(swap_xy(half))
    body = body.cut(prism_xy([(o - 1, o - 1), (o + SHELL_CH, o - 1), (o + SHELL_CH, o), (o, o + SHELL_CH), (o - 1, o + SHELL_CH)], -1, LEG_COL + 1))
    for x, z in _bracket_holes():
        r, k = P.M5_CLEAR_D / 2, math.sqrt(0.5)     # the clearance hole gets a 45 deg peak toward print-up
        peak = prism_xz([(x - r * k, z + r * k), (x, z + 2 * r * k), (x + r * k, z + r * k)], o, -HE + 1)
        h = m5_cut((x, o, z), (0, 1, 0), BRKT_CB, reach=SHELL_T + 1).union(peak)
        body = body.cut(h).cut(swap_xy(h))
    return body.clean()


@lru_cache(maxsize=None)
def corner_bracket_upper_local() -> cq.Workplane:
    return corner_bracket_lower_local(GUSSET_UPPER).mirror("XY").translate((0, 0, P.FRAME_Z))


def _bracket_screws_local(upper: bool):
    o = -HE - SHELL_T
    out = []
    for x, z in _bracket_holes():
        zz = P.FRAME_Z - z if upper else z
        out.append(((x, o, zz), (0, 1, 0)))
        out.append(((o, x, zz), (1, 0, 0)))
    return out


FASCIA_Z = (LEG_COL + 0.3, P.FRAME_Z - LEG_COL - 0.3)
_CH_R = (HE + SHELL_T - SHELL_CH / 2) * math.sqrt(2)     # radius from column axis to chamfer face


@lru_cache(maxsize=None)
def corner_fascia_local() -> cq.Workplane:
    z0, z1 = FASCIA_Z
    o = -HE - SHELL_T
    c = o + SHELL_CH
    prof = [(c, o), (HE - 1.2, o), (HE, o + 1.2), (HE, -HE), (-HE, -HE), (-HE, HE), (o + 1.2, HE), (o, HE - 1.2), (o, c)]
    body = prism_xy(prof, z0, z1)
    # wiring channel behind the leg that is not clipped
    body = body.cut(box(-HE - 3.2, -HE + 1, -5.5, 5.5, z0 - 1, z1 + 1))
    # accent strip groove on the chamfer
    groove = box(-_CH_R - 2, -_CH_R + 1.4, -2.5, 2.5, z0 + 12, z1 - 12).rotate((0, 0, 0), (0, 0, 1), 45)
    body = body.cut(groove)
    for zc in (z0 + 25, (z0 + z1) / 2, z1 - 25):
        for prong in slot_clip(25).translate((0, -HE, zc - 12.5)).solids().vals():
            body = body.union(cq.Workplane(obj=prong))
    return body.clean()


@lru_cache(maxsize=None)
def fascia_accent_local() -> cq.Workplane:
    z0, z1 = FASCIA_Z
    s = box(-_CH_R - 0.3, -_CH_R + 1.4, -2.35, 2.35, z0 + 12.2, z1 - 12.2).edges("<X").chamfer(0.4)
    return s.rotate((0, 0, 0), (0, 0, 1), 45)


FOOT_CB = 7.0                                   # counterbore depth below the cone
FOOT_SEAT = FOOT_CB + (P.M5_COUNTERBORE_D - 8.5) / 2    # the 8.5 mm head meets the cone here


@lru_cache(maxsize=None)
def foot_local() -> cq.Workplane:
    """TPU foot under one corner. One M5 into the Y-beam slot, one key in the X-beam slot."""
    a, b = -HE - SHELL_T + 1, 34.0
    c = (a + b) / 2
    w = b - a
    body = (
        cq.Workplane("XY", origin=(c, c, 0)).rect(w, w).workplane(offset=-P.FOOT_H).rect(w - 9, w - 9).loft(combine=True)
        .edges("not(#Z)").edges("not(|X or |Y)").fillet(6.0)
    )
    body = body.faces("<Z").edges().chamfer(1.5)
    # anti-slip groove
    for r in (17.0,):
        body = body.cut(cq.Workplane("XY", origin=(c, c, -P.FOOT_H)).circle(r).circle(r - 1.2).extrude(1.2))
    # 45 deg cone above the counterbore: prints without a ledge, and the M5x10 head beds into the TPU cone
    r0, r1, zc = P.M5_COUNTERBORE_D / 2, P.M5_CLEAR_D / 2, -P.FOOT_H + FOOT_CB
    cone = cq.Workplane("XY", origin=(0, 24, zc)).circle(r0).workplane(offset=r0 - r1).circle(r1).loft(combine=True)
    body = body.cut(cyl(0, 24, -P.FOOT_H - 5, zc, 2 * r0)).cut(cone).cut(cyl(0, 24, zc, 1, 2 * r1))
    return body.union(box(14, 30, -2.6, 2.6, -1, 3.0).edges(">Z").chamfer(0.6)).clean()


def _bezel_outline(inset=0.0):
    xe = P.FRAME_X / 2 - P.EXT - LEG_BEAM - 0.5 - inset
    zt, zs, zb = P.FRAME_Z - inset, P.FRAME_Z - 22 + inset, P.FRAME_Z - 56 + inset
    return [(-xe, zt), (xe, zt), (xe, zs), (76, zs), (76 - (zs - zb), zb), (-76 + (zs - zb), zb), (-76, zs), (-xe, zs)]


BEZEL_Y = (-P.FRAME_Y / 2 - SHELL_T, -P.FRAME_Y / 2)
BEZEL_STRIP_Z = P.FRAME_Z - 17.0


@lru_cache(maxsize=None)
def front_bezel() -> cq.Workplane:
    y0, y1 = BEZEL_Y
    b = prism_xz(_bezel_outline(), y0, y1).faces("<Y").edges().chamfer(1.2)
    # hollow the back of the pod below the beam, leaving a rim
    b = b.cut(prism_xz([(-60, P.FRAME_Z - 24), (60, P.FRAME_Z - 24), (36, P.FRAME_Z - 50), (-36, P.FRAME_Z - 50)], y0 + 3.4, y1 + 1))
    # hook lip under the beam
    zl = P.FRAME_Z - P.EXT - 0.2
    b = b.union(box(-58, 58, y1 - 3.0, y1 + 9, zl - 3.6, zl).edges(">Y and <Z").chamfer(1.5))
    # engraved logo frame (thin, so it prints face down) and accent strip groove
    frame_out = box(-38, 38, y0 - 1, y0 + 0.8, P.FRAME_Z - 51, P.FRAME_Z - 23).edges("|Y").chamfer(4)
    frame_in = box(-36.8, 36.8, y0 - 2, y0 + 2, P.FRAME_Z - 49.8, P.FRAME_Z - 24.2).edges("|Y").chamfer(3.5)
    b = b.cut(frame_out.cut(frame_in))
    b = b.cut(box(-142, 142, y0 - 1, y0 + 1.4, BEZEL_STRIP_Z - 1.6, BEZEL_STRIP_Z + 1.6))
    for xc in (-125, -45, 45, 125):
        clip = slot_clip(18).rotate((0, 0, 0), (0, 1, 0), 90).translate((xc - 9, y1, P.Z_TOP_BEAM))
        for prong in clip.solids().vals():
            b = b.union(cq.Workplane(obj=prong))
    return b.clean()


@lru_cache(maxsize=None)
def bezel_accent() -> cq.Workplane:
    y0 = BEZEL_Y[0]
    return box(-141.8, 141.8, y0 - 0.3, y0 + 1.4, BEZEL_STRIP_Z - 1.45, BEZEL_STRIP_Z + 1.45).edges("<Y").chamfer(0.3)


@lru_cache(maxsize=None)
def bezel_logo() -> cq.Workplane:
    """G0-300 lettering, tied into one printable solid by an underline bar. Glues onto the bezel face."""
    y0 = BEZEL_Y[0]
    zc = P.FRAME_Z - 36.0
    txt = cq.Workplane("XZ", origin=(0, y0, zc)).text("G0-300", 17, 1.6, font="Arial", kind="bold")
    glyphs = sorted((s.BoundingBox() for s in txt.solids().vals()), key=lambda b: b.xmin)
    zb = min(b.zmin for b in glyphs)
    bar = box(-30, 30, y0 - 1.6, y0, zb - 2.0, zb + 0.6)
    # the hyphen does not reach the bar: a 1 x 0.8 mm strap on the glue side ties it to the zero before it
    zero, hyphen = glyphs[1], glyphs[2]
    zm = (hyphen.zmin + hyphen.zmax) / 2
    strap = box(zero.xmax - 1.2, hyphen.xmin + 0.6, y0 - 0.8, y0, zm - 0.5, zm + 0.5)
    return bar.union(txt).union(strap).clean()


# =============================================================================
# Base crossmember cleats
# =============================================================================
CLEAT_Y1 = P.BASE_CROSS_Y + HE + 32.0


@lru_cache(maxsize=None)
def crossmember_cleat() -> cq.Workplane:
    """Right-hand cleat: ties the crossmember rear slot to the bottom Y beam."""
    xc, y0, z0 = P.X_RIGHT_COL, P.BASE_CROSS_Y + HE, P.EXT
    x0, x1 = xc - 14, xc + HE - 0.5
    b = union_all(
        box(x0, x1, y0, CLEAT_Y1, z0, z0 + 6),
        box(x0, x1, y0, y0 + 7, z0, z0 + 19.5),
        prism_yz([(y0 + 6, z0 + 5), (y0 + 25, z0 + 5), (y0 + 6, z0 + 19.5)], x0, x0 + 4),
    )
    b = b.edges("|X").edges(">Y").edges(">Z").chamfer(2)
    b = b.cut(m5_cut((xc, CLEAT_Y1 - 9, z0 + 6), (0, 0, -1), 2.0, reach=8))
    return b.cut(m5_cut((xc, y0 + 7, P.BASE_CROSS_Z), (0, -1, 0), 3.0, reach=8)).clean()


# =============================================================================
# Electronics bay
# =============================================================================
TRAY_TOP = P.PSU_Z_RANGE[0]
TRAY_T = 5.0
TRAY_Y0 = P.BASE_CROSS_Y + HE                   # rear face of crossmember
TRAY_PILLAR_X = (IEC_X - 25.0, IEC_X + 25.0)
TRAY_FLANGE_X = (PSU_XY[0] - 60.0, PSU_XY[0] + 62.0)
PSU_M4_X = (PSU_XY[0] - 75.0, PSU_XY[0] + 75.0)  # LRS-350 bottom pattern 150 x 50
PSU_M4_Y = PSU_XY[1] + 25.0
PSU_M4_WASHER = 0.8                              # M4x8 - 0.8 washer - 5.0 deck = 2.2 mm into the case (Mean Well limit 3.0)
TRAY_VENT_X = (-134.0, -122.0, -110.0, -98.0, -65.0, -53.0)      # clear of both arm ribs and both flange webs
PSU_COVER_M3_X, PSU_COVER_M3_Y = -200.0, (102.0, 120.0)          # M3x10 from below into inserts in the terminal cover


@lru_cache(maxsize=None)
def electronics_tray() -> cq.Workplane:
    z1, z0 = TRAY_TOP, TRAY_TOP - TRAY_T
    xl, xr = PSU_M4_X[0] - 18, PSU_M4_X[1] + 16
    y_strip = TRAY_Y0 + 32
    y_rear = P.FRAME_Y / 2
    ax0, ax1 = TRAY_PILLAR_X[0] - 11, TRAY_PILLAR_X[1] + 11
    deck = prism_xy([
        (xl, TRAY_Y0), (xr, TRAY_Y0), (xr, y_strip - 8), (xr - 8, y_strip), (ax1 + 14, y_strip), (ax1, y_strip + 14),
        (ax1, y_rear), (ax0, y_rear), (ax0, y_strip + 14), (ax0 - 14, y_strip), (xl + 8, y_strip), (xl, y_strip - 8),
    ], z0, z1)
    # cooling window between the two arms
    deck = deck.cut(box(TRAY_PILLAR_X[0] + 11, TRAY_PILLAR_X[1] - 11, y_strip + 8, y_rear + 1, z0 - 1, z1 + 1))
    for y in PSU_COVER_M3_Y:        # tongue that carries the terminal cover
        deck = deck.union(box(PSU_COVER_M3_X - 5.5, xl + 1, y - 6, y + 6, z0, z1))
    for x in TRAY_VENT_X:           # vent slots under the PSU, between the ribs
        deck = deck.cut(cq.Workplane("XY", origin=(x, TRAY_Y0 + 19, z0 - 1)).slot2D(18, 5, 90).extrude(TRAY_T + 2))
    parts = [box(xl, xr, TRAY_Y0, TRAY_Y0 + 6, P.EXT + 0.5, z1)]
    for px in TRAY_PILLAR_X:
        parts.append(box(px - 11, px + 11, 206, y_rear, P.EXT, z1))
        # stiffening ribs running along each arm
        s = -1 if px == TRAY_PILLAR_X[0] else 1
        parts.append(box(px + s * 11, px + s * 7, TRAY_Y0 + 5, 207, z0 - 8, z0 + 1))
    for gx in (xl, TRAY_FLANGE_X[0] + 14, TRAY_FLANGE_X[1] - 18, xr - 4):
        parts.append(prism_yz([(TRAY_Y0 + 5, z0 + 1), (TRAY_Y0 + 21, z0 + 1), (TRAY_Y0 + 5, P.EXT + 1)], gx, gx + 4))
    b = union_all(deck, *parts)
    for x in TRAY_FLANGE_X:
        b = b.cut(m5_cut((x, TRAY_Y0 + 6, P.BASE_CROSS_Z), (0, -1, 0), 2.0, reach=8))
    for px in TRAY_PILLAR_X:
        b = b.cut(m5_cut((px, P.Y_REAR_COL, z1), (0, 0, -1), z1 - P.EXT - 5.0, reach=21))
        for dx in (-6, 6):
            r = P.M3_INSERT_D / 2       # 45 deg cone at the blind end: no flat roof in print
            b = b.cut(cyl(px + dx, 213, z1 - 7, z1 + 1, 2 * r))
            b = b.cut(cq.Workplane("XY", origin=(px + dx, 213, z1 - 7)).circle(r).workplane(offset=-(r - 0.3)).circle(0.3).loft(combine=True))
    for y in PSU_COVER_M3_Y:
        b = b.cut(cyl(PSU_COVER_M3_X, y, z0 - 1, z1 + 1, P.M3_CLEAR_D))
    for x in PSU_M4_X:              # M4 from below, slotted for tolerance
        b = b.cut(cq.Workplane("XY", origin=(x, PSU_M4_Y, z0 - 1)).slot2D(6.5, 4.5).extrude(TRAY_T + 2))
    return b.clean()


@lru_cache(maxsize=None)
def iec_mount() -> cq.Workplane:
    y1 = P.FRAME_Y / 2
    y0 = y1 - 4.0
    x0, x1 = IEC_X - IEC_HALF_W, IEC_X + IEC_HALF_W
    z0, z1 = TRAY_TOP, IEC_Z + 29.0
    b = union_all(
        box(x0, x1, y0, y1, z0, z1),
        box(x0, x1, 204, y1 - 1, z0, z0 + 4),
        box(x0, x1, 204, y1 - 1, z1 - 3.4, z1),
        prism_yz([(204, z0), (y1 - 1, z0), (y1 - 1, z1), (204, z1)], x0, x0 + 3.4),
        prism_yz([(204, z0), (y1 - 1, z0), (y1 - 1, z1), (204, z1)], x1 - 3.4, x1),
    )
    b = b.edges("|Y").edges("<X or >X").chamfer(3.0)
    b = b.faces(">Y").edges().chamfer(0.8)
    for x in IEC_COVER_X:           # pillars with inserts for iec_inlet_cover
        b = b.union(box(x - 3.8, x + 3.8, 204, y0 + 1, IEC_Z - 4, IEC_Z + 4))
        b = b.cut(rod_dir((x, 203, IEC_Z), P.M3_INSERT_D, 8, (0, 1, 0)))
    # vents in the terminal cover
    for i in range(5):
        b = b.cut(box(IEC_X - 22 + i * 10, IEC_X - 18 + i * 10, 209, 230, z1 - 5, z1 + 1))
    b = b.cut(box(IEC_X - P.IEC_CUTOUT[0] / 2, IEC_X + P.IEC_CUTOUT[0] / 2, y0 - 1, y1 + 1, IEC_Z - P.IEC_CUTOUT[1] / 2, IEC_Z + P.IEC_CUTOUT[1] / 2))
    for s in (-20, 20):
        b = b.cut(rod_dir((IEC_X, y1 + 1, IEC_Z + s), P.M3_CLEAR_D, 8, (0, -1, 0)))
    for px in TRAY_PILLAR_X:
        for dx in (-6, 6):
            b = b.cut(cyl(px + dx, 213, z0 - 1, z0 + 6, P.M3_CLEAR_D))
        b = b.cut(cyl(px, P.Y_REAR_COL, z0 - 1, z0 + 5, 6.0))   # access to the tray M5
    return b.clean()


IEC_COVER_X = (IEC_X - IEC_HALF_W + 6.0, IEC_X + IEC_HALF_W - 6.0)
IEC_COVER_Y = (181.0, 204.0)                     # 23 mm deep: straight insulated spades and the fuse-to-switch link fit behind the tabs
IEC_COVER_SEAT = 198.0                           # M3x10 head seat: 6 mm of lid, 4 mm of thread


@lru_cache(maxsize=None)
def iec_cover() -> cq.Workplane:
    """Lid behind the inlet: no finger reaches the live tabs. Two split glands on the -X side, L+N above and PE below.

    Prints on its rear (-Y) face. UL 94 V-0 material.
    """
    x0, x1 = IEC_X - IEC_HALF_W, IEC_X + IEC_HALF_W
    y0, y1 = IEC_COVER_Y
    z0, z1, t = TRAY_TOP + 0.3, IEC_Z + 29.0, 2.6
    b = box(x0, x1, y0, y1, z0, z1).edges("|Y").chamfer(3.0).faces("<Y").edges().chamfer(0.8)
    b = b.cut(box(x0 + t, x1 - t, y0 + t, y1 + 1, z0 + t, z1 - t).edges("|Y").chamfer(2.0))
    for x in IEC_COVER_X:           # screw columns, head recessed so M3x10 reaches the insert
        b = b.union(box(x0 + 1 if x < IEC_X else x - 4.5, x + 4.5 if x < IEC_X else x1 - 1, y0 + 1, y1, IEC_Z - 4.5, IEC_Z + 4.5))
        b = b.cut(rod_dir((x, y0 - 1, IEC_Z), P.M3_CLEAR_D, 30, (0, 1, 0))).cut(rod_dir((x, y0 - 1, IEC_Z), P.M3_COUNTERBORE_D, IEC_COVER_SEAT - y0 + 1, (0, 1, 0)))
    for z, d in IEC_GLANDS:         # open to the rim: lay the wire in, the inlet mount closes the gland
        b = b.cut(cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, 8, cq.Vector(x0 - 1, y1 - d / 2, z), cq.Vector(1, 0, 0))))
        b = b.cut(box(x0 - 1, x0 + 7, y1 - d / 2, y1 + 1, z - d / 2, z + d / 2))
    return b.clean()


IEC_GLANDS = ((82.0, 8.0), (50.0, 3.2))          # (z, diameter): L + N in their 7 mm outer sleeve, PE


# --- PSU terminal cover -----------------------------------------------------
PC_X = (-226.0, -174.8)
PC_Y = (26.0, 144.0)
PC_Z = (TRAY_TOP, P.PSU_Z_RANGE[1] + 3.0)
PC_WALL_Y = P.psu_terminal_y(3.5)                # 61.85: on the divider between terminal 3 (FG) and 4 (-V)
PC_GLAND = (8.4, 11.5)                           # rear cable slot, width (Z) and length (X)


@lru_cache(maxsize=None)
def psu_terminal_cover() -> cq.Workplane:
    """Shroud over the open PSU terminals, with a two-level cable duct on its outer side.

    Mains: rear gland -> upper duct -> chamber over terminals 1-3 (front). 24 V: chamber over terminals 4-9 -> lower
    duct -> front end. A 3 mm wall and the duct floor keep the two apart. Prints on its outer (-X) face, no support.
    UL 94 V-0 material. Held by 2x M3x10 from below through the tray.
    """
    (x0, x1), (y0, y1), (z0, z1), t = PC_X, PC_Y, PC_Z, 2.4
    psu = PSU_XY[0] - P.PSU_SIZE[0] / 2          # left face of the PSU case
    xd0, xd1 = x0 + t, x0 + t + 12.6             # cable duct
    zd = 57.8                                    # duct floor between 24 V (below) and mains (above)
    roof = P.PSU_Z_RANGE[1] + 0.3
    b = box(x0, x1, y0, y1, z0, z1).edges("|Y and <X").chamfer(3).edges("|Z and <X").chamfer(1.0)
    b = b.cut(box(psu - 0.4, x1 + 1, y0 - 1, y1 + 1, z0 - 1, roof))              # the PSU itself
    wall = 1.5
    b = b.cut(box(xd1 + t, psu + 1, y0 + t, PC_WALL_Y - wall, z0 + t, roof))      # mains chamber
    b = b.cut(box(xd1 + t, psu + 1, PC_WALL_Y + wall, y1 - t, z0 + t, roof))      # 24 V chamber

    def duct(za, zb):                            # house-shaped section: the roof toward +X is 45 deg
        h = (zb - za) / 2
        return [(xd0, za), (xd1 - h, za), (xd1, za + h), (xd1 - h, zb), (xd0, zb)]

    b = b.cut(prism_xz(duct(z0 + t, zd), y0 - 1, y1 - t))                         # lower duct, open to the front
    b = b.cut(prism_xz(duct(zd + t, roof), y0 + t, y1 - t))                       # upper duct
    b = b.cut(box(xd0 + 3, xd1 + t + 1, 36.0, PC_WALL_Y - 3.35, zd + t, roof))    # mains turns in to terminals 1-3
    b = b.cut(box(xd0 + 3, xd1 + t + 1, PC_WALL_Y + 3.35, 92.0, z0 + t, zd))      # 24 V turns out, from terminal 4 on
    b = b.cut(box(xd0 + 3, xd1 + t + 1, 126.0, 138.0, z0 + t, zd))
    b = b.union(box(psu - 1, x1, PC_WALL_Y - wall, PC_WALL_Y + wall, 60.4, z1))    # barrier over the terminal block
    # rear gland: slot with a 45 deg roof toward +X. The 7 mm outer sleeve of L + N lies at the outer (-X) end, the earth wire W04 beside it.
    # It is longer, not wider: 8.4 mm still stops a 12 mm test finger and holds the cable tie round the sleeve.
    (gw, gh), xg, zg = PC_GLAND, xd0 + 0.2, (zd + t + roof) / 2
    r = gw / 2
    b = b.cut(rod_dir((xg + r, y1 - 4, zg), gw, 8, (0, 1, 0)))
    b = b.cut(prism_xz([(xg + r, zg - r), (xg + gh - r, zg - r), (xg + gh, zg), (xg + gh - r, zg + r), (xg + r, zg + r)], y1 - 4, y1 + 4))
    b = b.edges(cq.selectors.BoxSelector((xg - .1, y1 - .1, zg - r - .1), (xg + gh + .1, y1 + .1, zg + r + .1), boundingbox=True)).chamfer(0.8)
    for y in PSU_COVER_M3_Y:
        b = b.union(box(xd1 + 1, psu - 0.4, y - 4.5, y + 4.5, z0, z0 + 7.0))
        b = b.cut(cyl(PSU_COVER_M3_X, y, z0 - 1, z0 + 5.6, P.M3_INSERT_D))
    return b.clean()


# Five tabs (dx, dz from the inlet centre): fused L, N, PE behind the socket, then switch in and switch out behind the rocker.
# An insulated link runs from the fused L tab to the switch input, inside the cover.
IEC_TABS = ((-13.0, 0.0), (1.0, 0.0), (-6.0, 9.0), (15.0, -7.0), (15.0, 7.0))


def iec_parts() -> list[Part]:
    y1 = P.FRAME_Y / 2
    fw, fh = P.IEC_FLANGE
    cw, ch = P.IEC_CUTOUT[0] - 0.6, P.IEC_CUTOUT[1] - 0.6
    x, z = IEC_X, IEC_Z
    b = box(x - fw / 2, x + fw / 2, y1, y1 + 2.8, z - fh / 2, z + fh / 2).edges("|Y").chamfer(6).faces(">Y").edges().chamfer(0.8)
    b = b.union(box(x - cw / 2, x + cw / 2, y1 - 26, y1 + 0.5, z - ch / 2, z + ch / 2))
    cx = x - 9.5                    # C14 socket on the left, rocker on the right
    socket = prism_xz([(cx - 12, z - 8), (cx + 12, z - 8), (cx + 12, z + 4), (cx + 8, z + 8), (cx - 8, z + 8), (cx - 12, z + 4)], y1 - 13, y1 + 4)
    b = b.cut(socket)
    for dx, dz in ((-7, -2), (7, -2), (0, 3)):
        b = b.union(box(cx + dx - 1, cx + dx + 1, y1 - 14, y1 - 1, z + dz - 2, z + dz + 2))
    for s in (-20, 20):
        b = b.cut(rod_dir((x, y1 + 4, z + s), 3.4, 5, (0, -1, 0)))
    for tx, tz in IEC_TABS:         # quick-connect tabs
        b = b.union(box(x + tx - 3, x + tx + 3, y1 - 33, y1 - 25, z + tz - 0.4, z + tz + 0.4))
    rx = x + 14.5
    b = b.cut(box(rx - 6, rx + 6, y1 - 6, y1 + 4, z - 10.5, z + 10.5))
    rocker = prism_yz([(y1 - 5.9, z - 10.3), (y1 + 2.0, z - 10.3), (y1 + 3.0, z), (y1 + 5.4, z + 10.3), (y1 - 5.9, z + 10.3)], rx - 5.8, rx + 5.8)
    return [("iec_c14_inlet", b.clean(), "motor", False), ("iec_rocker_switch", rocker, "red_accent", False)]


def psu_parts() -> list[Part]:
    lx, ly, lz = P.PSU_SIZE
    x0, x1 = PSU_XY[0] - lx / 2, PSU_XY[0] + lx / 2
    y0, y1 = PSU_XY[1] - ly / 2, PSU_XY[1] + ly / 2
    z0, z1 = P.PSU_Z_RANGE
    b = box(x0, x1, y0, y1, z0, z1).edges("|X").chamfer(0.8)
    b = b.cut(box(x0 - 1, x0 + 18, y0 + 1.5, y1 - 1.5, z0 + 1.5, z1 + 1))          # open terminal bay
    slots = cq.Workplane("XY", origin=(0, 0, z1 - 1.2)).pushPoints(
        [(x0 + 42 + i * 7, y0 + 22 + j * 24) for i in range(12) for j in range(4)]).slot2D(17, 3, 90).extrude(3)
    b = b.cut(slots)
    fan_c = (x1 - 40, PSU_XY[1])                                                    # top fan grille
    rings = cq.Workplane("XY", origin=(*fan_c, z1 - 1.2))
    for r in (25, 20, 15, 10):
        b = b.cut(rings.circle(r).circle(r - 2.6).extrude(3))
    side = cq.Workplane("XZ", origin=(0, y0 + 1.2, 0)).pushPoints(
        [(x0 + 60 + i * 6, z0 + 16) for i in range(20)]).slot2D(14, 2.6, 90).extrude(3)
    b = b.cut(side)
    for mx in PSU_M4_X:
        for my in (PSU_XY[1] - 25, PSU_XY[1] + 25):
            b = b.cut(cyl(mx, my, z0 - 1, z0 + 3.2, 4.0))
    n = P.PSU_TERM_N
    tb = box(x0 + 1.5, x0 + 16, P.psu_terminal_y(0.5) - 0.6, P.psu_terminal_y(n + 0.5) + 0.6, z0 + 1.5, z0 + 15)
    for i in range(n + 1):
        y = P.psu_terminal_y(i + 0.5)
        tb = tb.union(box(x0 + 1.5, x0 + 16, y - 0.6, y + 0.6, z0 + 14, z0 + 20))
    for i in range(1, n + 1):
        yc = P.psu_terminal_y(i)
        tb = tb.union(cyl(x0 + 8, yc, z0 + 14.5, z0 + 17.5, 6.4).cut(box(x0 + 4, x0 + 12, yc - 0.5, yc + 0.5, z0 + 16.6, z0 + 18)))
    return [("psu_lrs350_24", b.clean(), "psu", False), ("psu_terminal_block", tb.clean(), "motor", False)]


# --- SKR Pico ---------------------------------------------------------------
MCU_X0 = P.MCU_CENTER_XY[0] - P.MCU_SIZE[0] / 2
MCU_Y0 = P.MCU_CENTER_XY[1] - P.MCU_SIZE[1] / 2
MCU_HOLES = [(MCU_X0 + a, MCU_Y0 + b) for a, b in P.SPECS["mainboard"]["holes_from_corner"]]
MCU_DECK = P.MCU_Z_RANGE[0] + 1.6
PCB_Z0 = MCU_DECK + 1.8
PCB_Z1 = PCB_Z0 + 1.6
FAN_Z0 = P.MCU_Z_RANGE[1] - P.FAN_3010_SIZE[2]
FAN_XYS = ((MCU_X0 + 17.5, MCU_Y0 + 34.0), (MCU_X0 + 47.5, MCU_Y0 + 34.0))     # two fans cover the row of four drivers
MCU_BOLT_X = (MCU_X0 - 8.0, MCU_X0 + P.MCU_SIZE[0] + 8.0)
MCU_TRAY_Y1 = MCU_Y0 + P.MCU_SIZE[1] + 12.0
FANBR_BOLTS = [(MCU_BOLT_X[0], 107.0), (MCU_BOLT_X[0], 127.0), (MCU_BOLT_X[1], 121.5), (MCU_BOLT_X[1], 129.5)]
MCU_Z_FOOT = P.MCU_Z_RANGE[0] + 5.0               # top of the tray side rails
FANBR_Y = (FAN_XYS[0][1] - 17.0, FAN_XYS[0][1] + 17.4)      # ends 0.8 mm in front of the real motor sockets


@lru_cache(maxsize=None)
def electronics_tray_mcu() -> cq.Workplane:
    z0 = P.MCU_Z_RANGE[0]
    x0, x1 = MCU_BOLT_X[0] - 7, MCU_BOLT_X[1] + 7
    y0, y1 = P.BASE_CROSS_Y - HE, MCU_TRAY_Y1
    b = box(x0, x1, y0, y1, z0, MCU_DECK).edges("|Z").chamfer(4)
    for x in MCU_BOLT_X:            # bolt pads and side rails
        b = b.union(box(x - 7, x + 7, y0, y0 + 20, z0, z0 + 5).edges("|Z").chamfer(4))
        s = 1 if x > P.MCU_CENTER_XY[0] else -1
        b = b.union(box(x + s * 7, x + s * 4, y0 + 10, y1 - 4, z0, z0 + 5))
    for hx, hy in MCU_HOLES:
        b = b.union(cyl(hx, hy, z0, PCB_Z0, 6.0)).cut(cyl(hx, hy, z0 - 1, PCB_Z0 + 1, 2.1))
    for i in range(5):              # vents behind the crossmember
        b = b.cut(cq.Workplane("XY", origin=(MCU_X0 + 14 + i * 12, y0 + 38, z0 - 1)).slot2D(22, 5, 90).extrude(4))
    for bx, by in FANBR_BOLTS:
        b = b.union(cyl(bx, by, z0, z0 + 5, 8.4))
    b = b.intersect(box(x0, x1, y0, y1, z0 - 1, z0 + 20))
    for bx, by in FANBR_BOLTS:
        b = b.cut(cyl(bx, by, z0 - 1, z0 + 6, P.M3_INSERT_D))
    for x in MCU_BOLT_X:
        b = b.cut(m5_cut((x, P.BASE_CROSS_Y, z0 + 5), (0, 0, -1), 1.0, reach=7))
    return b.clean()


@lru_cache(maxsize=None)
def mcu_fan_bracket() -> cq.Workplane:
    """Bridge over the board from side rail to side rail; carries two 3010 fans that blow down on the drivers.

    One profile along Y, so it prints on its rear (+Y) face without support. Nothing stands in the motor-socket zone.
    """
    y0, y1 = FANBR_Y
    zf, zp, zt = MCU_Z_FOOT, FAN_Z0 - 3.0, FAN_Z0 + 5.5
    xl, xr = MCU_X0 - 1.6, MCU_X0 + P.MCU_SIZE[0] + 1.6
    xs = FAN_XYS[1][0] + P.FAN_3010_SIZE[0] / 2 + 0.4              # step up over the power terminal
    b = prism_xz([(xl - 13, zf), (xl, zf), (xl, zp), (xs + 2.8, zp), (xs + 2.8, zt - 2.8), (xr, zt - 2.8), (xr, zf), (xr + 13, zf), (xr + 13, zf + 3),
                  (xr + 2.8, zf + 3), (xr + 2.8, zt), (xs, zt), (xs, FAN_Z0), (xl - 2.8, FAN_Z0), (xl - 2.8, zf + 3), (xl - 13, zf + 3)], y0, y1)
    b = b.cut(prism_xy([(xs + 2.8, y0 - 1), (xr + 20, y0 - 1), (xr + 20, 117.0), (xs + 2.8, 117.0)], zf - 1, zt + 1))      # USB plug
    for x, y in FAN_XYS:            # 28 mm throat with a 45 deg roof toward -Y
        r = 14.0
        k = r * math.sqrt(0.5)
        hole = cyl(x, y, zp - 1, FAN_Z0 + 1, 2 * r).union(prism_xy([(x - k, y - k), (x + k, y - k), (x + 4.0, y - r * math.sqrt(2) + 4.0), (x - 4.0, y - r * math.sqrt(2) + 4.0)], zp - 1, FAN_Z0 + 1))
        b = b.cut(hole)
        for dx, dy in ((-12, 12), (12, -12)):
            b = b.cut(cyl(x + dx, y + dy, zp - 1, FAN_Z0 + 1, 2.1))        # M2.5 self-tapping
    for bx, by in FANBR_BOLTS:
        b = b.cut(cyl(bx, by, zf - 1, zf + 4, P.M3_CLEAR_D))
    return b.clean()


def fan_3010(x, y, z0) -> cq.Workplane:
    s, _, t = P.FAN_3010_SIZE
    f = box(x - s / 2, x + s / 2, y - s / 2, y + s / 2, z0, z0 + t).edges("|Z").fillet(2.5)
    f = f.cut(cyl(x, y, z0 - 1, z0 + t + 1, 28))
    for dx in (-12, 12):
        for dy in (-12, 12):
            f = f.cut(cyl(x + dx, y + dy, z0 - 1, z0 + t + 1, 3.2))
    f = f.union(cyl(x, y, z0, z0 + t - 1, 15))
    for a in range(3):              # stator struts
        f = f.union(box(x, x + 14.5, y - 0.9, y + 0.9, z0, z0 + 1.4).rotate((x, y, 0), (x, y, 1), 30 + 120 * a))
    for a in range(7):
        blade = box(x + 6.5, x + 13.3, y - 0.5, y + 0.5, z0 + 2.2, z0 + t - 1.5).rotate((x, y, z0 + t / 2), (x + 1, y, z0 + t / 2), 38)
        f = f.union(blade.rotate((x, y, 0), (x, y, 1), a * 360 / 7))
    return f.clean()


def mcu_parts() -> list[Part]:
    lx, ly = P.MCU_SIZE[:2]
    x0, y0 = MCU_X0, MCU_Y0
    pcb = box(x0, x0 + lx, y0, y0 + ly, PCB_Z0, PCB_Z1).edges("|Z").fillet(2.5)
    for hx, hy in MCU_HOLES:
        pcb = pcb.cut(cyl(hx, hy, PCB_Z0 - 1, PCB_Z1 + 1, 2.7))
    out: list[Part] = [("skr_pico_pcb", pcb, "pcb", False)]

    def comp(name, a0, a1, b0, b1, h, col, z=PCB_Z1):
        w = box(x0 + a0, x0 + a1, y0 + b0, y0 + b1, z, z + h)
        out.append((name, w, col, False))
        return w

    comp("skr_pico_rp2040", 48, 55, 24, 31, 0.9, "motor")
    comp("skr_pico_usb_c", 77.7, 86.0, 23.5, 32.5, 3.2, "steel")
    for i in range(4):              # TMC2209 heatsinks: 3.6 mm tall, 1.4 mm under the fan bridge
        cx, cy = (12.8, 25.9, 39.0, 52.1)[i], 39.8      # driver centres from BTT's STEP model
        hs = box(x0 + cx - 4.5, x0 + cx + 4.5, y0 + cy - 4.5, y0 + cy + 4.5, PCB_Z1, PCB_Z1 + 3.6)
        for k in range(4):
            c = x0 + cx - 3.3 + k * 2.2
            hs = hs.cut(box(c - 0.55, c + 0.55, y0 + cy - 5, y0 + cy + 5, PCB_Z1 + 1.4, PCB_Z1 + 5))
        out.append((f"skr_pico_heatsink_{i + 1}", hs, "motor_silver", False))
    for i in range(4):              # motor sockets E, X, Y, Z1 on the rear edge, as on the real board; plugs go in from +Y
        xa, ya = x0 + 6.8 + i * 13.0, y0 + 52.2
        w = box(xa, xa + 12.4, ya, ya + 7.7, PCB_Z1, PCB_Z1 + 6.0)
        w = w.cut(box(xa + 0.8, xa + 11.6, ya + 2.0, ya + 9, PCB_Z1 + 0.8, PCB_Z1 + 5.2))
        out.append((f"skr_pico_jst_{i + 1}", w, "printed_light", False))
    # Two POWER pads on the right edge. Motor headers face +Y. Positive is
    # the corner pad (smaller Y), GND is adjacent to the bed output.
    term = box(x0 + 75, x0 + 85, y0, y0 + 10, PCB_Z1, PCB_Z1 + 10)
    for k in range(2):
        term = term.cut(cyl(x0 + 80, y0 + 2.5 + k * 5, PCB_Z1 + 8, PCB_Z1 + 11, 4))
    out.append(("skr_pico_power_terminal", term, "motor", False))
    for i, xy in enumerate(FAN_XYS):
        out.append((f"skr_pico_fan_3010_{i + 1}", fan_3010(*xy, FAN_Z0), "fan", False))
        for k, (dx, dy) in enumerate(((-12, 12), (12, -12))):
            out.append((f"M2p5_mcu_fan_{i + 1}_{k + 1}", screw((xy[0] + dx, xy[1] + dy, FAN_Z0 + P.FAN_3010_SIZE[2]), (0, 0, -1), 2.5, 16, 4.7, 1.5, 1.5), "steel", False))
    for i, (x, y) in enumerate(FANBR_BOLTS):
        out.append((f"M3_mcu_fan_bracket_{i + 1}", screw((x, y, MCU_Z_FOOT + 3.0), (0, 0, -1), 3.0, 8, 5.7, 1.65, 2.0), "steel", False))
    return out


# =============================================================================
# Bed MOSFET module on the front face of the crossmember, right of the PSU, terminals facing the front
# =============================================================================
MOS_XZ = (95.0, 52.0)                           # board centre
MOS_M5_X = (49.0, 141.0)                        # outside the board, so the plate bolts on with the board fitted
MOS_Y1 = P.BASE_CROSS_Y - HE - 0.2              # back of the plate
MOS_Y0 = MOS_Y1 - 5.0                           # front of the plate
MOS_STAND = 6.0
MOS_HOLE_A, MOS_HOLE_B = (27.0, 21.5), (31.4, 18.9)   # half spacings of the 54 x 43 and 62.8 x 37.8 mm hole patterns


@lru_cache(maxsize=None)
def mosfet_mount() -> cq.Workplane:
    """Plate with four slotted standoffs that take both common 25 A module patterns. Prints flat on its back."""
    xc, zc = MOS_XZ
    b = box(MOS_M5_X[0] - 8, MOS_M5_X[1] + 8, MOS_Y0, MOS_Y1, P.EXT + 0.5, 77.0).edges("|Y").chamfer(3)
    (ax, az), (bx, bz) = MOS_HOLE_A, MOS_HOLE_B
    ln, ang = math.hypot(bx - ax, bz - az), math.degrees(math.atan2(bz - az, bx - ax))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z, a = xc + sx * (ax + bx) / 2, zc + sz * (az + bz) / 2, ang * sx * sz

            def slot(d, y0, y1):
                return cq.Workplane("XY").slot2D(ln + d, d).extrude(y1 - y0).rotate((0, 0, 0), (0, 0, 1), a)\
                    .rotate((0, 0, 0), (1, 0, 0), 90).translate((x, y1, z))

            b = b.union(slot(8.0, MOS_Y0 - MOS_STAND, MOS_Y0 + 0.5))
            b = b.cut(slot(P.M3_CLEAR_D, MOS_Y0 - 20, MOS_Y1 + 1)).cut(slot(5.8, MOS_Y1 - 3.4, MOS_Y1 + 1))
    for x in MOS_M5_X:
        b = b.cut(m5_cut((x, MOS_Y0, P.BASE_CROSS_Z), (0, 1, 0), 1.0, reach=6))
        for dx in (-4.0, 4.0):      # cable-tie slots beside the terminals: the 14 AWG wires must not hang on the screws
            for z in (50.0, 64.0):
                b = b.cut(box(x + dx - 1.0, x + dx + 1.0, MOS_Y0 - 1, MOS_Y1 + 1, z - 2.5, z + 2.5))
    return b.clean()


def mosfet_module() -> cq.Workplane:
    """Envelope covering both common boards (60 x 50 and 70 x 45 mm), 33 mm deep over the heatsink."""
    x, z = MOS_XZ
    y = MOS_Y0 - MOS_STAND
    return box(x - 35, x + 35, y - 33, y, z - 25, z + 25)


# =============================================================================
# Bed safety relay (ELE-18): 40 A, 24 V automotive cube relay in its socket, right of the MOSFET module
# =============================================================================
# The relay lies on its side: socket and 14 AWG wires leave toward the MOSFET module (-X), away from the Z belt that runs
# underneath at X = 189, Z = 12. The tab is on the right. One M5 through the tab holds it, the two rails stop it turning.
RLY_M5_X = (159.0, 201.0)                       # into the front T-slot of the crossmember
RLY_X = (151.5, 209.5)                          # plate; the spool holder leg starts at X = 211
RLY_ZC = 57.0                                   # relay axis
RLY_BODY = (171.5, 196.5)                       # 25 mm deep body, 28 x 28 mm section
RLY_SEC = 28.0
RLY_SOCKET_X0 = 152.5                           # 19 mm of socket and terminals
RLY_TAB_X, RLY_TAB_T = 203.0, 1.5               # M5 hole centre and thickness of the mounting tab
RLY_FIT = 0.4                                   # gap between body and each rail
RLY_RAIL = 5.0                                  # rail thickness: they print standing up, so a side push bends them across the layers


@lru_cache(maxsize=None)
def bed_relay_mount() -> cq.Workplane:
    """Flat plate with two rails that cradle the relay. Prints on its back, nothing overhangs except the nut pocket roof."""
    h = RLY_SEC / 2 + RLY_FIT
    b = box(*RLY_X, MOS_Y0, MOS_Y1, P.EXT + 0.5, RLY_ZC + h + RLY_RAIL).edges("|Y").chamfer(3)
    for z0, z1 in ((RLY_ZC - h - RLY_RAIL, RLY_ZC - h), (RLY_ZC + h, RLY_ZC + h + RLY_RAIL)):
        b = b.union(box(RLY_BODY[0] + 1, RLY_BODY[1] - 1, MOS_Y0 - 14.0, MOS_Y0 + 0.5, z0, z1).edges("|Z and <Y").chamfer(2))
    for x in RLY_M5_X:
        b = b.cut(m5_cut((x, MOS_Y0, P.BASE_CROSS_Z), (0, 1, 0), 1.0, reach=6))
    b = b.cut(rod_dir((RLY_TAB_X, MOS_Y0 - 1, RLY_ZC), P.M5_CLEAR_D, 10, (0, 1, 0)))
    nut = cq.Workplane("XZ", origin=(RLY_TAB_X, MOS_Y1 + 1, RLY_ZC)).polygon(6, 8.3 / math.cos(math.pi / 6)).extrude(3.4)
    b = b.cut(nut)                              # 2.4 mm deep hex: holds the M5 nyloc while the tab screw is driven from the front
    for x in (155.5, 163.5):                    # cable-tie slots: the crimped splices must not hang on the socket
        for z in (RLY_ZC - 8.0, RLY_ZC + 8.0):
            b = b.cut(box(x - 1.0, x + 1.0, MOS_Y0 - 1, MOS_Y1 + 1, z - 2.5, z + 2.5))
    return b.clean()


def bed_relay_parts() -> list[Part]:
    y1, h = MOS_Y0, RLY_SEC / 2                 # the relay lies flat on the plate
    body = box(*RLY_BODY, y1 - RLY_SEC, y1, RLY_ZC - h, RLY_ZC + h).edges("|X").chamfer(1.5)
    tab = box(RLY_BODY[1] - 0.5, RLY_TAB_X + 6.0, y1 - RLY_TAB_T, y1, RLY_ZC - 8.0, RLY_ZC + 8.0).edges("|Y and >X").chamfer(3)
    body = body.union(tab).cut(rod_dir((RLY_TAB_X, y1 - 5, RLY_ZC), 5.5, 10, (0, 1, 0)))
    sock = box(RLY_SOCKET_X0, RLY_BODY[0], y1 - RLY_SEC + 1.5, y1 - 1.5, RLY_ZC - 12.5, RLY_ZC + 12.5).edges("|X").chamfer(1.0)
    for dy, dz in ((-9.5, 0.0), (-18.5, 0.0), (-14.0, 8.5), (-14.0, -8.5)):       # 87, 30, 85, 86: wire entries
        sock = sock.cut(rod_dir((RLY_SOCKET_X0 - 1, y1 + dy, RLY_ZC + dz), 4.2, 7, (1, 0, 0)))
    nut = cq.Workplane("XZ", origin=(RLY_TAB_X, MOS_Y1 - 2.4 + 5.0, RLY_ZC)).polygon(6, 8.0 / math.cos(math.pi / 6)).extrude(5.0)
    nut = nut.cut(rod_dir((RLY_TAB_X, MOS_Y1 - 5, RLY_ZC), 5.0, 12, (0, 1, 0)))
    return [("bed_relay_40a", body.clean(), "motor", False), ("bed_relay_socket", sock.clean(), "printed_light", False),
            ("bed_relay_nut_m5", nut, "steel", False)]


# =============================================================================
# Spool holder, spool mock-up and reverse-Bowden guide (right-rear column / right top beam)
# =============================================================================
SP_Y, SP_Z = P.SPOOL_MOUNT_Y, P.SPOOL_MOUNT_Z                  # spool centre once it hangs on the mandrel
SP_AXIS_Z = SP_Z + (P.SPOOL_BORE_ID - P.SPOOL_MANDREL_OD) / 2   # the 55 mm bore rests on top of the mandrel
SP_AX0, SP_AX1 = P.X_RIGHT_COL - HE + 1.0, P.X_RIGHT_COL + HE - 1.0   # arm lies inside the side-frame plane
SP_X0 = P.FRAME_X / 2 + SHELL_T + 12.5          # shoulder: keeps the spool 12.5 mm off the fascia at worst
SP_X1 = SP_X0 + P.SPOOL_MANDREL_LEN
SP_XC = (SP_X0 + SP_X1) / 2
SP_YF = P.Y_REAR_COL - HE                       # column face the holder bolts to (faces the front)
SP_FL = 8.0                                     # bolting flange thickness
SP_M5_Z = (SP_AXIS_Z - 58.5, SP_AXIS_Z + 49.5)
SP_HUB_R = 29.0
SP_FOOT_Y = (4.0, 60.0)                         # two M5 down into the right bottom Y beam: stops the column twisting
SP_FOOT_T = 10.0                                # 5 mm counterbore + 5 mm grip
TOL_KEY = 0.15                                  # T-slot key clearance per side
SP_LIP_R = 25.0                                 # 50 mm lip passes the 55 mm bore, then stands 6 mm proud of the mandrel


def _tangent(p, c, r, side):
    """Tangent point on circle (c, r) seen from p; side = +1 / -1 picks left / right of p -> c."""
    dx, dy = c[0] - p[0], c[1] - p[1]
    d = math.hypot(dx, dy)
    a = math.atan2(dy, dx) + side * math.asin(r / d)
    m = math.sqrt(d * d - r * r)
    return p[0] + m * math.cos(a), p[1] + m * math.sin(a)


@lru_cache(maxsize=None)
def spool_holder() -> cq.Workplane:
    """One-piece bracket: windowed gusset arm in the side-frame plane, standoff, mandrel and end lip.

    Prints lying on its -X face with the mandrel pointing up; every flare is 45 degrees or steeper.
    """
    c = (SP_Y, SP_AXIS_Z)
    lo, hi = (SP_YF - 6, SP_AXIS_Z - 48.5), (SP_YF - 6, SP_AXIS_Z + 43.5)
    t_lo, t_hi = _tangent(lo, c, SP_HUB_R, 1), _tangent(hi, c, SP_HUB_R, -1)
    outline = [lo, hi, t_hi, t_lo]
    arm = prism_yz(outline, SP_AX0, SP_AX1)
    window = cq.Workplane("YZ", origin=(SP_AX0 - 1, 0, 0)).polyline(outline).close().offset2D(-11.0).extrude(30)
    window = window.cut(rod_dir((SP_AX0 - 2, *c), 2 * (SP_HUB_R + 5), 40, (1, 0, 0))).edges("|X").fillet(4.0)
    # hub -> waisted standoff -> shoulder -> mandrel -> lip, revolved about the mandrel axis
    r, xe = P.SPOOL_MANDREL_OD / 2, SP_X1 + SP_LIP_R - P.SPOOL_MANDREL_OD / 2
    prof = [(SP_AX0, 0), (SP_AX0, SP_HUB_R), (SP_AX1, SP_HUB_R), (SP_AX1 + 6, 23.0), (SP_X0 - 9, 23.0), (SP_X0 - 3, SP_HUB_R),
            (SP_X0, SP_HUB_R), (SP_X0, r), (SP_X1, r), (xe, SP_LIP_R), (xe + 1.5, SP_LIP_R), (xe + 2.5, SP_LIP_R - 1), (xe + 2.5, 0)]
    core = cq.Workplane("XY").polyline(prof).close().revolve(360, (0, 0, 0), (1, 0, 0)).translate((0, *c))
    flange = box(SP_AX0, SP_AX1, SP_YF - SP_FL, SP_YF, SP_M5_Z[0] - 8, SP_M5_Z[1] + 8).edges("|Y").chamfer(2.0)
    x, k = P.X_RIGHT_COL, P.EXT_SLOT / 2 - TOL_KEY
    key = prism_xy([(x - k, SP_YF - 1), (x + k, SP_YF - 1), (x + k, SP_YF), (x + k - 1.5, SP_YF + 1.5), (x - k + 1.5, SP_YF + 1.5), (x - k, SP_YF)],
                   SP_AXIS_Z - 45, SP_AXIS_Z + 36)     # sits in the T-slot and stops the bracket rotating
    # leg to the bottom beam; right edge stays 1 mm in front of the crossmember, then rises over the cleat
    zf, corner = P.EXT, (P.BASE_CROSS_Y - HE - 1.0, 52.0)
    leg = prism_yz([(SP_FOOT_Y[0] + 9, zf), (corner[0], zf), corner, _tangent(corner, c, SP_HUB_R, -1),
                    _tangent((SP_FOOT_Y[0] + 9, zf + SP_FOOT_T), c, SP_HUB_R, 1), (SP_FOOT_Y[0] + 9, zf + SP_FOOT_T)], SP_AX0, SP_AX1)
    foot = box(SP_AX0, SP_AX1, SP_FOOT_Y[0] - 9, corner[0], zf, zf + SP_FOOT_T)
    b = union_all(arm.cut(window), flange, key, core, leg, foot)
    b = b.cut(rod_dir((SP_AX0 - 1, *c), 26.0, 200, (1, 0, 0)))
    for z in SP_M5_Z:
        b = b.cut(m5_cut((x, SP_YF - SP_FL, z), (0, 1, 0), 2.5, reach=SP_FL + 1))
    for y in SP_FOOT_Y:                               # the rear screw drops and is driven through a bore in the leg
        b = b.cut(cyl(x, y, zf - 1, zf + 30, P.M5_CLEAR_D)).cut(cyl(x, y, zf + SP_FOOT_T - 5.0, 160, P.M5_COUNTERBORE_D))
    return b.clean()


SPOOL_HUB_R = 40.0
SPOOL_FL_T = 2.6
SPOOL_WIND_R = 91.0


def _spool_half() -> cq.Workplane:
    """One half of the two-piece reusable spool: axis along +X, outer flange face at x = 0."""
    ro, ri, w = P.SPOOL_OD / 2, P.SPOOL_BORE_ID / 2, P.SPOOL_WIDTH / 2
    ax = lambda r, x0, x1: rod_dir((x0, 0, 0), 2 * r, x1 - x0, (1, 0, 0))  # noqa: E731
    fl = ax(ro, 0, SPOOL_FL_T).edges().chamfer(0.7)
    # eight rounded windows that show the filament
    sector = ax(83, -1, 5).cut(ax(52, -2, 6)).intersect(prism_yz([(0, 0), (100, 100 * math.tan(math.radians(17))), (100, -100 * math.tan(math.radians(17)))], -1, 5))
    sector = sector.edges("|X").fillet(5)
    for i in range(8):
        fl = fl.cut(sector.rotate((0, 0, 0), (1, 0, 0), 45 * i + 22.5))
    hub = ax(SPOOL_HUB_R, SPOOL_FL_T - 0.5, w).cut(ax(SPOOL_HUB_R - 2.4, SPOOL_FL_T, w + 1))
    sleeve = ax(ri + 2.4, 0, w)
    b = union_all(fl, hub, sleeve)
    for r in (94.0, 47.0):                      # moulded rings on the outer face
        b = b.cut(ax(r + 0.6, -1, 0.5).cut(ax(r - 0.6, -2, 1)))
    return b.cut(ax(ri, -1, w + 1)).clean()


@lru_cache(maxsize=None)
def spool_parts() -> tuple:
    """Reference mock-up (not printed): 200 x 68 mm reusable spool with a teal wind, resting on the mandrel."""
    at = (SP_XC - P.SPOOL_WIDTH / 2, SP_Y, SP_Z + 0.05)          # 0.05 mm keeps bore and mandrel from sharing a line contact
    half = _spool_half()
    w = P.SPOOL_WIDTH
    x0, x1, r = SPOOL_FL_T + 0.2, w - SPOOL_FL_T - 0.2, SPOOL_WIND_R
    n = 18
    p = (x1 - x0) / n
    prof = cq.Workplane("XY").moveTo(x0, SPOOL_HUB_R + 0.1).lineTo(x0, r - 0.6)
    for i in range(n):                          # wound turns read as shallow scallops
        prof = prof.threePointArc((x0 + (i + 0.5) * p, r), (x0 + (i + 1) * p, r - 0.6))
    wind = prof.lineTo(x1, SPOOL_HUB_R + 0.1).close().revolve(360, (0, 0, 0), (1, 0, 0))
    return (
        ("bambu_spool_half_inner", half.translate(at), "printed_light", False),
        ("bambu_spool_half_outer", half.mirror("YZ").translate((w, 0, 0)).translate(at), "printed_light", False),
        ("bambu_spool_filament_teal", wind.translate(at), "printed_accent", False),
    )


# Reverse-Bowden guide on the outer face of the right top beam, between the Y rail and the spool
PG_XY = (SP_XC, 186.0)                          # guide axis: over the middle of the wind, behind the spool centre
PG_Z = (P.Z_TOP_BEAM - HE + 1.0, P.Z_TOP_BEAM + HE - 3.0)   # top 3 mm below the beam: the Y carriage passes above
PG_TOP = P.Z_TOP_BEAM + HE + 7.0
PG_SEAT = PG_Z[0] + 8.0                         # PTFE tube end stop
PG_M5_Y = (113.0, 131.0)
PG_PLATE = 6.0


@lru_cache(maxsize=None)
def ptfe_guide_bracket() -> cq.Workplane:
    """Bell-mouth filament inlet from below, 4 mm PTFE socket from above. Prints flat on its underside."""
    xf, (gx, gy), (z0, z1) = P.FRAME_X / 2, PG_XY, PG_Z
    rb = 8.0
    p0, p1 = (xf + PG_PLATE - 0.5, 139.0), (xf + PG_PLATE - 0.5, 157.0)
    t0, t1 = _tangent(p0, PG_XY, rb, -1), _tangent(p1, PG_XY, rb, 1)
    arm = prism_xy([p0, t0, t1, p1], z0, z1)
    slope = prism_xz([(xf + 20, z1 + 1), (gx - rb, z0 + 9), (gx + 20, z0 + 9), (gx + 20, z1 + 1)], 100, 240)
    pocket = cq.Workplane("XY", origin=(0, 0, z0 + 3.6)).polyline([p0, t0, t1, p1]).close().offset2D(-4.0).extrude(30)
    pocket = pocket.cut(cyl(gx, gy, z0, z1 + 9, 2 * rb + 7)).cut(box(xf - 5, xf + PG_PLATE + 4, 100, 200, z0, z1 + 9))
    b = union_all(
        box(xf, xf + PG_PLATE, 104, 158, z0, z1).edges("|X").chamfer(2.0),
        arm.cut(slope).cut(pocket),
        cyl(gx, gy, z0, PG_TOP, 2 * rb).faces(">Z").edges().chamfer(1.0),
    )
    bell = cq.Workplane("XY", origin=(gx, gy, z0)).circle(6.0).workplane(offset=4.5).circle(1.5).loft()
    b = b.cut(bell).cut(cyl(gx, gy, z0, PG_TOP + 1, 3.0)).cut(cyl(gx, gy, PG_SEAT, PG_TOP + 1, 4.3))
    for y in PG_M5_Y:
        b = b.cut(m5_cut((xf + PG_PLATE, y, P.Z_TOP_BEAM), (-1, 0, 0), 2.0, reach=PG_PLATE + 1))
    return b.clean()


STRAND_R = 0.50                                 # strand axis above the wind crests: it beds between two turns, 0.05 mm clear


@lru_cache(maxsize=None)
def filament_strand() -> cq.Workplane:
    """1.75 mm filament from the rear tangent of the wind into the bell-mouth."""
    gx, gy = PG_XY
    top = (gy, PG_Z[0] + 5.0)
    y, z = _tangent(top, (SP_Y, SP_Z + 0.05), SPOOL_WIND_R + STRAND_R, 1)
    v = cq.Vector(0, top[0] - y, top[1] - z)
    return rod_dir((gx, y, z), 1.75, v.Length, v.toTuple())


SPOOL_GROUP = ("spool_holder_bambu", "ptfe_guide_bracket", "bambu_spool", "filament_strand", "M5_spool_holder", "M5_ptfe_guide")


# =============================================================================
# Umbilical mast on the rear top beam, and the protective-earth bond points
# =============================================================================
MAST_X = (-15.0, 35.0)
MAST_M5_X = (8.0, 26.0)
MAST_TOP = 545.0


@lru_cache(maxsize=None)
def umbilical_mast_clamp() -> cq.Workplane:
    """Mast that holds the machine end of the toolhead umbilical above the gantry.

    One profile along X: prints on its -X side, so the pull of the cable bends it along the layers.
    """
    z0, x0 = P.FRAME_Z, MAST_X[0]
    base = box(*MAST_X, 218.0, 240.0, z0, z0 + 5.0)
    mast = prism_yz([(218, z0), (240, z0), (240, z0 + 12), (234, z0 + 30), (234, MAST_TOP), (225, MAST_TOP), (225, z0 + 30), (218, z0 + 12)], x0, x0 + 14)
    b = base.union(mast)
    xc = x0 + 7.0
    b = b.cut(cyl(xc, 223.0, z0 + 36, MAST_TOP + 1, 8.0))               # cable lies in this groove
    for z in (z0 + 44, z0 + 72, MAST_TOP - 8):                          # cable-tie tunnels behind the groove
        b = b.cut(box(x0 - 1, x0 + 15, 229.2, 231.2, z - 2.5, z + 2.5))
    for x in MAST_M5_X:
        b = b.cut(cyl(x, P.Y_REAR_COL, z0 - 1, z0 + 6, P.M5_CLEAR_D))
    return b.clean()


EARTH_RING, EARTH_WASHER = 0.8, 0.6             # ring terminal and serrated washer under each M5x6
# (bar, point on the bar face, outward direction of that face). Points 40-75 mm from the corners, on bare aluminium.
EARTH_POINTS: list = [
    ("PE star, rear bottom beam", (-165.0, 230.0, 20.0), (0, 0, 1)),
    ("rear bottom beam, jumper 1", (-165.0, 220.0, 10.0), (0, -1, 0)),
    ("rear bottom beam, jumper 2", (165.0, 220.0, 10.0), (0, -1, 0)),
    ("rear-left column, jumpers 1 + 3", (-210.0, 230.0, 65.0), (1, 0, 0)),
    ("rear-right column, jumpers 2 + 4", (210.0, 230.0, 65.0), (-1, 0, 0)),
    ("left bottom beam, jumper 3", (-210.0, 175.0, 10.0), (1, 0, 0)),
    ("right bottom beam, jumper 4", (210.0, 200.0, 10.0), (-1, 0, 0)),
    ("left bottom beam, jumper 5", (-210.0, -175.0, 10.0), (1, 0, 0)),
    ("right bottom beam, jumper 6", (210.0, -175.0, 10.0), (-1, 0, 0)),
    ("front-left column, jumpers 5 + 7", (-210.0, -230.0, 65.0), (1, 0, 0)),
    ("front-right column, jumper 6", (210.0, -230.0, 65.0), (-1, 0, 0)),
    ("front bottom beam, jumper 7", (-165.0, -220.0, 10.0), (0, 1, 0)),
    ("front-left column, jumper 8", (-210.0, -230.0, 375.0), (1, 0, 0)),
    ("front top beam, jumper 8", (-165.0, -230.0, 420.0), (0, 0, -1)),
    ("front-right column, jumper 9", (210.0, -230.0, 375.0), (-1, 0, 0)),
    ("right top beam, jumper 9", (220.0, -175.0, 420.0), (0, 0, -1)),
    ("rear-left column, jumper 10", (-210.0, 230.0, 375.0), (1, 0, 0)),
    ("left top beam, jumper 10", (-220.0, 175.0, 420.0), (0, 0, -1)),
    ("rear-right column, jumper 11", (210.0, 230.0, 375.0), (-1, 0, 0)),
    ("rear top beam, jumper 11", (165.0, 230.0, 420.0), (0, 0, -1)),
    ("left bottom beam, jumper 12", (-210.0, 40.0, 10.0), (1, 0, 0)),
    ("base crossmember, jumper 12", (-165.0, 75.0, 30.0), (0, -1, 0)),
]


def earth_parts() -> list[Part]:
    """22 bond points: M5x6, ring terminal, serrated washer. 6.0 - 1.4 = 4.6 mm into the 6 mm slot.

    Not named M5_: lint/rules_fast.py already adds its own 22 earth screws to the BOM demand.
    """
    out: list[Part] = []
    t = EARTH_RING + EARTH_WASHER
    for i, (_bar, p, n) in enumerate(EARTH_POINTS):
        q, v = cq.Vector(*p), cq.Vector(*n)
        seat = (q + v * t).toTuple()
        inward = (-v).toTuple()
        ring = rod_dir(p, 10.0, t, n).cut(rod_dir((q - v).toTuple(), 5.3, 5, n))
        out.append((f"earth_screw_m5x6_{i + 1:02d}", screw(seat, inward, 5.0, 6, 8.5, 5.0, 4.0), "steel", False))
        out.append((f"earth_ring_washer_{i + 1:02d}", ring, "brass", False))
    return out


# =============================================================================
# Assembly
# =============================================================================
def skeleton() -> list[Part]:
    out: list[Part] = []
    col = make_2020_extrusion(P.FRAME_Z)
    for c, (x, y, _a) in CORNERS.items():
        out.append((f"extrusion_column_{c}", col.translate((x, y, 0)), "extrusion", False))
    for zn, z in (("bottom", P.Z_BOT_BEAM), ("top", P.Z_TOP_BEAM)):
        for yn, y in (("front", P.Y_FRONT_COL), ("rear", P.Y_REAR_COL)):
            out.append((f"extrusion_x_{zn}_{yn}", beam_x(P.INNER_X, y, z), "extrusion", False))
        for xn, x in (("left", P.X_LEFT_COL), ("right", P.X_RIGHT_COL)):
            out.append((f"extrusion_y_{zn}_{xn}", beam_y(P.INNER_Y, x, z), "extrusion", False))
    out.append(("extrusion_base_crossmember", beam_x(P.FRAME_X, P.BASE_CROSS_Y, P.BASE_CROSS_Z), "extrusion", False))
    return out


def _frame_screws() -> list[Part]:
    out: list[Part] = []

    def add(tag, wp):
        out.append((f"M5_{tag}", wp, "steel", False))

    for lvl, upper in (("lower", False), ("upper", True)):
        local = [m5_screw(p, d, BRKT_CB, 8) for p, d in _bracket_screws_local(upper)]
        for c in CORNERS:
            for i, s in enumerate(local):
                add(f"bracket_{lvl}_{c}_{i + 1}", at_corner(s, c))
    foot = m5_screw((0, 24, -P.FOOT_H), (0, 0, 1), FOOT_SEAT, 10)
    for c in CORNERS:
        add(f"foot_{c}", at_corner(foot, c))
    y0 = P.BASE_CROSS_Y + HE
    for sx, n in ((-1, "L"), (1, "R")):
        x = sx * P.X_RIGHT_COL
        add(f"cleat_{n}_1", m5_screw((x, CLEAT_Y1 - 9, P.EXT + 6), (0, 0, -1), 2.0, 8))
        add(f"cleat_{n}_2", m5_screw((x, y0 + 7, P.BASE_CROSS_Z), (0, -1, 0), 3.0, 8))
    for i, x in enumerate(TRAY_FLANGE_X):
        add(f"tray_front_{i + 1}", m5_screw((x, TRAY_Y0 + 6, P.BASE_CROSS_Z), (0, -1, 0), 2.0, 8))
    for i, x in enumerate(TRAY_PILLAR_X):
        add(f"tray_rear_{i + 1}", m5_screw((x, P.Y_REAR_COL, TRAY_TOP), (0, 0, -1), TRAY_TOP - P.EXT - 5.0, 10))
    for i, x in enumerate(MCU_BOLT_X):
        add(f"mcu_tray_{i + 1}", m5_screw((x, P.BASE_CROSS_Y, P.MCU_Z_RANGE[0] + 5), (0, 0, -1), 1.0, 8))
    for i, y in enumerate(SP_FOOT_Y):
        add(f"spool_holder_foot_{i + 1}", m5_screw((P.X_RIGHT_COL, y, P.EXT + SP_FOOT_T), (0, 0, -1), 5.0, 10))
    for i, x in enumerate(MOS_M5_X):
        add(f"mosfet_mount_{i + 1}", m5_screw((x, MOS_Y0, P.BASE_CROSS_Z), (0, 1, 0), 1.0, 8))
    for i, x in enumerate(RLY_M5_X):
        add(f"bed_relay_mount_{i + 1}", m5_screw((x, MOS_Y0, P.BASE_CROSS_Z), (0, 1, 0), 1.0, 8))
    add("bed_relay_tab", m5_screw((RLY_TAB_X, MOS_Y0 - RLY_TAB_T, RLY_ZC), (0, 1, 0), 0.0, 10))
    for i, x in enumerate(MAST_M5_X):
        add(f"umbilical_mast_{i + 1}", m5_screw((x, P.Y_REAR_COL, P.FRAME_Z + 5.0), (0, 0, -1), 0.0, 10))
    for i, x in enumerate(PSU_M4_X):                 # not named M4_: the linter already counts these two in the BOM demand
        z = TRAY_TOP - TRAY_T - PSU_M4_WASHER
        out.append((f"psu_screw_m4x8_{i + 1}", screw((x, PSU_M4_Y, z), (0, 0, 1), 4.0, 8, 7.0, 4.0, 3.0), "steel", False))
        out.append((f"psu_washer_m4_{i + 1}", cyl(x, PSU_M4_Y, z, z + PSU_M4_WASHER, 9.0).cut(cyl(x, PSU_M4_Y, z - 1, z + 2, 4.3)), "steel", False))
    for i, y in enumerate(PSU_COVER_M3_Y):
        out.append((f"M3_psu_cover_{i + 1}", screw((PSU_COVER_M3_X, y, TRAY_TOP - TRAY_T), (0, 0, 1), 3.0, 10, 5.7, 1.65, 2.0), "steel", False))
    for i, x in enumerate(IEC_COVER_X):
        out.append((f"M3_iec_cover_{i + 1}", screw((x, IEC_COVER_SEAT, IEC_Z), (0, 1, 0), 3.0, 10, 5.7, 1.65, 2.0), "steel", False))
    for i, z in enumerate(SP_M5_Z):
        add(f"spool_holder_{i + 1}", m5_screw((P.X_RIGHT_COL, SP_YF - SP_FL, z), (0, 1, 0), 2.5, 10))
    for i, y in enumerate(PG_M5_Y):
        add(f"ptfe_guide_{i + 1}", m5_screw((P.FRAME_X / 2 + PG_PLATE, y, P.Z_TOP_BEAM), (-1, 0, 0), 2.0, 8))
    return out


@lru_cache(maxsize=None)
def _frame_cached() -> tuple:
    out = skeleton()
    for c in CORNERS:
        out.append((f"corner_bracket_lower_{c}", at_corner(corner_bracket_lower_local(), c), "printed_dark", True))
        out.append((f"corner_bracket_upper_{c}", at_corner(corner_bracket_upper_local(), c), "printed_dark", True))
        out.append((f"corner_fascia_{c}", at_corner(corner_fascia_local(), c), "printed_dark", True))
        out.append((f"fascia_accent_{c}", at_corner(fascia_accent_local(), c), "printed_accent", True))
        out.append((f"foot_tpu_{c}", at_corner(foot_local(), c), "printed_dark", True))
    out += [
        ("front_top_bezel", front_bezel(), "printed_dark", True),
        ("front_bezel_accent", bezel_accent(), "printed_accent", True),
        ("front_logo_badge", bezel_logo(), "printed_accent", True),
        ("crossmember_cleat_R", crossmember_cleat(), "printed_dark", True),
        ("crossmember_cleat_L", crossmember_cleat().mirror("YZ"), "printed_dark", True),
        ("electronics_tray", electronics_tray(), "printed_dark", True),
        ("electronics_tray_mcu", electronics_tray_mcu(), "printed_dark", True),
        ("mcu_fan_bracket", mcu_fan_bracket(), "printed_accent", True),
        ("iec_inlet_mount", iec_mount(), "printed_dark", True),
        ("iec_inlet_cover", iec_cover(), "printed_accent", True),
        ("psu_terminal_cover", psu_terminal_cover(), "printed_accent", True),
        ("umbilical_mast_clamp", umbilical_mast_clamp(), "printed_accent", True),
        ("mosfet_mount", mosfet_mount(), "printed_dark", True),
        ("bed_mosfet_module", mosfet_module(), "motor", False),
        ("bed_relay_mount", bed_relay_mount(), "printed_dark", True),
        ("spool_holder_bambu", spool_holder(), "printed_dark", True),
        ("ptfe_guide_bracket", ptfe_guide_bracket(), "printed_accent", True),
        ("filament_strand_1_75", filament_strand(), "printed_accent", False),
    ]
    out += spool_parts()
    out += psu_parts() + bed_relay_parts() + mcu_parts() + iec_parts() + _frame_screws() + earth_parts()
    return tuple(out)


def build_frame() -> list[Part]:
    """Return (name, solid, palette_key, is_printable) for every frame part."""
    return list(_frame_cached())


# =============================================================================
# Export
# =============================================================================
def frame_printables() -> dict[str, tuple[cq.Workplane, tuple[float, float, float], int]]:
    """stl name -> (part, (rx, ry, rz) degrees to print orientation, quantity)."""
    return {
        "corner_bracket_lower": (corner_bracket_lower_local(), (0, 0, 0), 4),
        "corner_bracket_upper": (corner_bracket_upper_local(), (180, 0, 0), 4),
        "corner_fascia": (corner_fascia_local(), (0, 0, 0), 4),
        "corner_fascia_accent": (fascia_accent_local().rotate((0, 0, 0), (0, 0, 1), -45), (0, 90, 0), 4),
        "foot_tpu": (foot_local(), (0, 0, 0), 4),
        "front_top_bezel": (front_bezel(), (90, 0, 0), 1),
        "front_bezel_accent": (bezel_accent(), (-90, 0, 0), 1),
        "front_logo_badge": (bezel_logo(), (-90, 0, 0), 1),
        "crossmember_cleat_right": (crossmember_cleat(), (0, 0, 0), 1),
        "crossmember_cleat_left": (crossmember_cleat().mirror("YZ"), (0, 0, 0), 1),
        "electronics_tray": (electronics_tray(), (180, 0, 0), 1),
        "electronics_tray_mcu": (electronics_tray_mcu(), (0, 0, 0), 1),
        "mcu_fan_bracket": (mcu_fan_bracket(), (-90, 0, 0), 1),
        "iec_inlet_mount": (iec_mount(), (-90, 0, 0), 1),
        "iec_inlet_cover": (iec_cover(), (90, 0, 0), 1),
        "psu_terminal_cover": (psu_terminal_cover(), (0, -90, 0), 1),
        "umbilical_mast_clamp": (umbilical_mast_clamp(), (0, -90, 0), 1),
        "mosfet_mount": (mosfet_mount(), (-90, 0, 0), 1),
        "bed_relay_mount": (bed_relay_mount(), (-90, 0, 0), 1),
        "spool_holder_bambu": (spool_holder(), (0, -90, 0), 1),
        "ptfe_guide_bracket": (ptfe_guide_bracket(), (0, 0, 0), 1),
    }


def print_oriented(wp: cq.Workplane, rot) -> cq.Workplane:
    for axis, a in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), rot):
        if a:
            wp = wp.rotate((0, 0, 0), axis, a)
    bb = wp.val().BoundingBox()
    return wp.translate((-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


def export_stls(printables) -> list[Path]:
    STL_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for name, (wp, rot, _qty) in printables.items():
        path = STL_DIR / f"{name}.stl"
        cq.exporters.export(print_oriented(wp, rot), str(path), tolerance=0.03, angularTolerance=0.15)
        out.append(path)
    return out


def export_step(parts: list[Part], path: Path, name: str) -> Path:
    from render_utils import PALETTE

    asm = cq.Assembly(name=name)
    for n, wp, key, _p in parts:
        asm.add(wp, name=n, color=cq.Color(*PALETTE[key]))
    path.parent.mkdir(parents=True, exist_ok=True)
    asm.export(str(path))
    return path


def render(parts: list[Part], path: Path, title: str | None = None, margin: float = 0.10, **kw) -> Path:
    """render_parts with extra framing so tall parts are not cropped, plus a true-size caption."""
    from PIL import Image, ImageDraw, ImageFont
    from render_utils import PALETTE, render_parts

    kw.setdefault("resolution", (1920, 1440))
    kw.setdefault("tess_tol", 0.08)
    bb = parts[0][1].val().BoundingBox()
    for _n, wp, _k, _p in parts[1:]:
        bb = bb.add(wp.val().BoundingBox())
    mx, my, mz = margin * bb.xlen, margin * bb.ylen, margin * bb.zlen
    pad = box(bb.xmin - mx, bb.xmax + mx, bb.ymin - my, bb.ymax + my, bb.zmin - mz, bb.zmax + mz)
    items = [(wp, PALETTE[key], 1.0) for _n, wp, key, _p in parts] + [(pad, (1, 1, 1), 0.0)]
    render_parts(items, path, **kw)
    if title:
        img = Image.open(path)
        text = f"{title}  |  {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm"
        font = ImageFont.load_default(size=24)
        d = ImageDraw.Draw(img)
        d.rectangle([(16, 16), (44 + d.textlength(text, font=font), 60)], fill=(24, 28, 34))
        d.text((30, 24), text, fill=(240, 244, 248), font=font)
        img.save(path)
    return path


if __name__ == "__main__":
    fr = build_frame()
    print(f"frame parts: {len(fr)}  (printable: {sum(p[3] for p in fr)})")
    print(export_step(fr, EXPORT_DIR / "P300_CoreXY_Frame.step", "P300_CoreXY_Frame"))
    for f in export_stls(frame_printables()):
        print(f)
    print(render(fr, RENDER_DIR / "frame_iso.png", title="P300 CoreXY Frame"))
