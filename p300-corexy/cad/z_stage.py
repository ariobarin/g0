"""P300 CoreXY - three-point belt-synchronised Z axis, bed carriage and heated bed.

Static parts (mounts, screws, rods, motor, belt) use machine coordinates from params.py.
Carriage parts are modelled with z = 0 at the underside of the bed H-frame bars and are then
lifted by bed_frame_z(z_print), so build_z_stage(0) and build_z_stage(300) are the travel limits.
The printed bumpers on the lower mounts stop the carriage at Z_STOP_PRINT, 1 mm below the last layer.

Screws are TR8x2 (single start, self-locking). Alignment slack is built in: the nuts float +/-1.10 mm
on their yokes, the upper rod clamps slide +/-1.5 mm across their beams, and the bed plate can grow
around M3 screws in 4.0 mm holes.

Each LM8LUU is held by a separate V-block cap (bed_yoke_cap). Its four M3x20 screws pull along the print Z of yoke and
cap, so no jaw is bent across its layers. Torque 0.2 N.m: the caps clamp, they do not carry the bed.

Run `python z_stage.py` to export STEP, STLs and the inspection renders.
"""

from __future__ import annotations

import math
from functools import lru_cache

import cadquery as cq

import params as P
from frame import (
    EXPORT_DIR, HE, RENDER_DIR, Part, beam_x, beam_y, box, build_frame, cyl, export_step, export_stls,
    m5_cut, m5_screw, prism_xy, prism_xz, prism_yz, render, rod_dir, screw,
)

SCREW = P.Z_LEADSCREW_XY
ROD = P.Z_ROD_XY
FLX, FLY = SCREW["front_left"]
RFX, RFY = ROD["front_left"]
RSX, RSY = SCREW["rear"]
RRX, RRY = ROD["rear"]

MNT_Z0 = P.EXT                                  # mounts sit on the bottom beams, above the belt
BRG_Z0 = P.EXT + 4.0                            # 608 seat; two stacked bearings span Z = 24..38
BRG_N = 2                                       # stacked 608ZZ per screw: 14 mm of guidance against belt side pull
SHIM_T = 0.5                                    # 8 x 12 x 0.5 shim: loads the inner race only, clears the ZZ shield
COLLAR_Z0 = BRG_Z0 + BRG_N * P.BEARING_608_W + SHIM_T   # 38.5
BRG_D = P.BEARING_608_OD + 2 * P.TOL_PRESS_FIT
LM_D = P.LM8LUU_OD + 2 * P.TOL_PRESS_FIT
LM_CZ = -P.SPECS["z_stage"]["linear_bearing_center_below_bar_bottom"]
LM_Z0, LM_Z1 = LM_CZ - P.LM8LUU_LEN / 2, LM_CZ + P.LM8LUU_LEN / 2
PITCH_R = P.PULLEY_20T_PD / 2
NUT = P.SPECS["leadscrew"]["nut"]
ROD_BORE = P.Z_ROD_D + 0.15                     # split clamp closes onto the rod

BED_X, BED_Y = P.BED_CENTER_X, P.BED_CENTER_Y
BED_HOLES = [(BED_X + a, BED_Y + b) for a, b in P.BED_HOLES_REL]
FRONT_BAR_Y = min(y for _x, y in BED_HOLES)     # -147
REAR_BAR_Y = max(y for _x, y in BED_HOLES)      # +93
BAR_H = P.BED_FRAME_BAR_H
PLATE_Z0 = BAR_H + P.BED_SPACER_H               # carriage-relative
PLATE_Z1 = PLATE_Z0 + P.BED_PLATE_THK


Z_STOP_PRINT = 301.0                            # carriage rests on the printed bumpers here
SLOT_UPPER = 1.5                                # +/- slide of the upper clamp M5 holes, across the beam
NUT_FLOAT = 1.10                                # +/- lateral float of the brass nuts (4.7 yoke + 3.5 flange holes on M3)
NUT_HOLE_D = 4.7                                # oversized nut-flange hole in the yokes
BED_HOLE_D = 4.0                                # straight hole in the heated plate


def bed_frame_z(z_print: float) -> float:
    """Z of the underside of the bed H-frame for a given print height."""
    return P.NOZZLE_Z - z_print - P.BED_STACK_TOTAL


BUMP_Z = bed_frame_z(Z_STOP_PRINT) + LM_Z0 - 2.0    # underside of the bearing housings at the stop


def mirror_x(wp: cq.Workplane) -> cq.Workplane:
    return wp.mirror("YZ")


# =============================================================================
# Lower mounts: 608 seat and rod clamp, nothing below Z = 20
# =============================================================================
FL_M5 = [(P.X_LEFT_COL, y) for y in (FLY - 10, FLY + 18, FLY + 46)]
RE_M5 = [(x, P.Y_REAR_COL) for x in (-45.0, -17.5, 10.0)]
LOW_CB = 7.0


def _bearing_seat(b: cq.Workplane, x, y, key_dir) -> cq.Workplane:
    """608 pocket from above on a 4 mm ledge, pulley hub clearance and set-screw key groove below."""
    top = P.Z_SCREW_SUPPORT_TOP_Z
    b = b.union(cyl(x, y, P.Z_LOWER_CLAMP_TOP_Z - 0.5, top, BRG_D + 7).faces(">Z").edges().chamfer(1.0))
    b = b.cut(cyl(x, y, BRG_Z0, top + 1, BRG_D))
    b = b.cut(cq.Workplane("XY", origin=(x, y, top)).circle(BRG_D / 2 + 0.8).workplane(offset=-0.8).circle(BRG_D / 2).loft())
    b = b.cut(cyl(x, y, MNT_Z0 - 1, BRG_Z0 + 1, 18.0))
    groove = box(x, x + 40, y - 2.5, y + 2.5, MNT_Z0 - 1, MNT_Z0 + 2.6)
    return b.cut(groove.rotate((x, y, 0), (x, y, 1), key_dir))


def _bumper(x0, x1, y0, y1, rod) -> cq.Workplane:
    """Mechanical bed stop: a solid pad beside the rod, directly under the bearing housing."""
    b = box(x0, x1, y0, y1, P.Z_LOWER_CLAMP_TOP_Z - 2, BUMP_Z).edges("|Z").chamfer(2.0).faces(">Z").edges().chamfer(0.8)
    return b.cut(cyl(*rod, 0, BUMP_Z + 1, P.Z_ROD_D + 4.0))


@lru_cache(maxsize=None)
def z_lower_mount_fl() -> cq.Workplane:
    z0, z1 = MNT_Z0, P.Z_LOWER_CLAMP_TOP_Z
    x0, xe = P.X_LEFT_COL - HE, RFX + 18.0
    y0, y1 = FLY - 18.0, RFY + 21.0
    b = prism_xy([(x0, y0), (xe - 10, y0), (xe, y0 + 10), (xe, y1 - 3), (xe - 3, y1), (x0, y1)], z0, z1)
    b = b.edges("|Z and <X").chamfer(3).faces(">Z").edges().chamfer(1.2)
    b = b.cut(box(-205, -199, RFY - 34, RFY + 12, z1 - 4, z1 + 1).edges("|Z").fillet(2.5))   # cable groove
    b = _bearing_seat(b, FLX, FLY, 0)
    b = b.union(_bumper(RFX - 15.0, RFX - 3.0, RFY - 11.0, RFY + 11.0, (RFX, RFY)))
    # split rod clamp: slit toward the inside, M3 across it, hex nut trap from above
    b = b.cut(cyl(RFX, RFY, z0 - 1, z1 + 1, ROD_BORE)).cut(box(RFX, xe + 1, RFY - 0.8, RFY + 0.8, z0 - 1, z1 + 1))
    bx, bz = RFX + 10.0, z0 + 6.0
    b = b.cut(rod_dir((bx, y1 + 1, bz), P.M3_CLEAR_D, 35, (0, -1, 0)))
    b = b.cut(rod_dir((bx, y1 + 1, bz), P.M3_COUNTERBORE_D, 9, (0, -1, 0)))
    b = b.cut(box(bx - 2.85, bx + 2.85, RFY - 9.7, RFY - 7.0, bz - 3.2, z1 + 1))
    for x, y in FL_M5:
        b = b.cut(m5_cut((x, y, z1), (0, 0, -1), LOW_CB, reach=13))
    return b.clean()


@lru_cache(maxsize=None)
def z_lower_mount_rear() -> cq.Workplane:
    z0, z1 = MNT_Z0, P.Z_LOWER_CLAMP_TOP_Z
    x0, x1 = RRX - 19.0, RSX + 19.0
    y0, y1 = RSY - 16.0, P.FRAME_Y / 2
    b = prism_xy([(x0 + 4, y0), (x1 - 10, y0), (x1, y0 + 10), (x1, y1), (x0, y1), (x0, y0 + 4)], z0, z1)
    b = b.faces(">Z").edges().chamfer(1.2)
    b = b.cut(box(x0 + 11, x1 - 11, 183, 213, z0 - 1, z1 + 1).edges("|Z").fillet(5))
    for xa in (x0, x1 - 5):         # stiffening ribs, clear of the carriage
        b = b.union(prism_yz([(180, z1 - 2), (217, z1 - 2), (217, z1 + 10), (192, z1 + 10)], xa, xa + 5))
    b = _bearing_seat(b, RSX, RSY, -90)
    b = b.union(_bumper(RRX + 1.0, RRX + 12.5, RRY - 11.0, RRY + 17.0, (RRX, RRY)))
    b = b.cut(cyl(RRX, RRY, z0 - 1, z1 + 1, ROD_BORE)).cut(box(x0 - 1, RRX, RRY - 0.8, RRY + 0.8, z0 - 1, z1 + 1))
    bx, bz = RRX - 10.0, z0 + 6.0
    b = b.cut(rod_dir((bx, y0 - 1, bz), P.M3_CLEAR_D, 30, (0, 1, 0)))
    b = b.cut(rod_dir((bx, y0 - 1, bz), P.M3_COUNTERBORE_D, 5, (0, 1, 0)))
    b = b.cut(box(bx - 2.85, bx + 2.85, RRY + 7.0, RRY + 9.7, bz - 3.2, z1 + 1))
    for x, y in RE_M5:
        b = b.cut(m5_cut((x, y, z1), (0, 0, -1), LOW_CB, reach=13))
    return b.clean()


# =============================================================================
# Upper rod clamps, Z = 408..420, bolted to the underside of the top beams
# =============================================================================
UF_M5 = [(P.X_LEFT_COL, RFY - 15.0), (P.X_LEFT_COL, RFY + 15.0)]
UR_M5 = [(RRX - 15.0, P.Y_REAR_COL), (RRX + 15.0, P.Y_REAR_COL)]


def _m5_slot(x, y, z0, angle) -> cq.Workplane:
    """Clamp hole and counterbore from below, slotted +/-SLOT_UPPER along angle (degrees from X)."""
    def slot(d, a, b):
        return cq.Workplane("XY", origin=(x, y, a)).slot2D(d + 2 * SLOT_UPPER, d, angle).extrude(b - a)

    return slot(P.M5_COUNTERBORE_D, z0 - 1, z0 + LOW_CB).union(slot(P.M5_CLEAR_D, z0 - 1, z0 + 13))


@lru_cache(maxsize=None)
def z_upper_clamp_front() -> cq.Workplane:
    """Front-left clamp. Body is symmetric about Y = rod, so a 180 degree turn makes the right one."""
    z0, z1 = P.Z_UPPER_CLAMP_Z
    x0, xe = P.X_LEFT_COL - HE, RFX + 18.0
    b = prism_xy([
        (x0, RFY - 25), (-207, RFY - 25), (-196, RFY - 14), (xe, RFY - 14),
        (xe, RFY + 14), (-196, RFY + 14), (-207, RFY + 25), (x0, RFY + 25),
    ], z0, z1)
    b = b.edges("|Z").edges("<X or >X").chamfer(3).faces("<Z").edges().chamfer(1.2)
    b = b.cut(cyl(RFX, RFY, z0 - 1, z1 + 1, ROD_BORE)).cut(box(RFX, xe + 1, RFY - 0.8, RFY + 0.8, z0 - 1, z1 + 1))
    bx, bz = RFX + 10.0, z0 + 6.0
    b = b.cut(rod_dir((bx, RFY + 15, bz), P.M3_CLEAR_D, 30, (0, -1, 0)))
    b = b.cut(rod_dir((bx, RFY + 15, bz), P.M3_COUNTERBORE_D, 4, (0, -1, 0)))
    b = b.cut(box(bx - 2.85, bx + 2.85, RFY - 9.2, RFY - 6.5, z0 - 1, bz + 3.2))
    for x, y in UF_M5:              # the beam slot gives Y, the hole slot gives X
        b = b.cut(_m5_slot(x, y, z0, 0))
    return b.clean()


@lru_cache(maxsize=None)
def z_upper_clamp_rear() -> cq.Workplane:
    z0, z1 = P.Z_UPPER_CLAMP_Z
    y0, y1 = RRY - 18.0, P.FRAME_Y / 2
    b = prism_xy([
        (RRX - 15, y0), (RRX + 15, y0), (RRX + 15, 195), (RRX + 26, 214),
        (RRX + 26, y1), (RRX - 26, y1), (RRX - 26, 214), (RRX - 15, 195),
    ], z0, z1)
    b = b.edges("|Z").edges("<Y or >Y").chamfer(3).faces("<Z").edges().chamfer(1.2)
    b = b.cut(prism_xy([
        (RRX - 7, 176), (RRX + 7, 176), (RRX + 7, 196), (RRX + 13, 208),
        (RRX + 13, 215), (RRX - 13, 215), (RRX - 13, 208), (RRX - 7, 196),
    ], z0 - 1, z1 + 1))
    b = b.cut(cyl(RRX, RRY, z0 - 1, z1 + 1, ROD_BORE)).cut(box(RRX - 0.8, RRX + 0.8, y0 - 1, RRY, z0 - 1, z1 + 1))
    by, bz = RRY - 10.0, z0 + 6.0
    b = b.cut(rod_dir((RRX + 16, by, bz), P.M3_CLEAR_D, 32, (-1, 0, 0)))
    b = b.cut(rod_dir((RRX + 16, by, bz), P.M3_COUNTERBORE_D, 5, (-1, 0, 0)))
    b = b.cut(box(RRX - 9.7, RRX - 7.0, by - 2.85, by + 2.85, z0 - 1, bz + 3.2))
    for x, y in UR_M5:              # the beam slot gives X, the hole slot gives Y
        b = b.cut(_m5_slot(x, y, z0, 90))
    return b.clean()


# =============================================================================
# Z motor mount: slotted +/-5 mm in Y
# =============================================================================
MX, MY = P.Z_MOTOR_XY
MOT_TRAVEL = float(P.SPECS["z_belt"]["motor_slot_travel_plus_minus"])
MM_M5 = [(P.X_RIGHT_COL, 149.0), (P.X_RIGHT_COL, 178.0), (143.0, P.Y_REAR_COL)]


@lru_cache(maxsize=None)
def z_motor_mount() -> cq.Workplane:
    z0, z1 = P.Z_MOTOR_PLATE_Z
    hf = P.NEMA17_FACE / 2
    xi, yi = P.INNER_X / 2, P.INNER_Y / 2
    xo, yo = P.FRAME_X / 2, P.FRAME_Y / 2
    xl = MX - hf - 5.5
    b = prism_xy([
        (xl, 156), (xi - 14, 156), (xi - 2, 138), (xo, 138), (xo, 187.5), (xi - 0.6, 187.5), (xi - 0.6, yi - 0.6),
        (177.5, yi - 0.6), (177.5, yo), (130, yo), (130, yi - 6), (xl, 196),
    ], z0, z1)
    b = b.edges("|Z and >X").chamfer(3)
    b = b.union(box(xl, xl + 4, 156, 200, z1 - 1, z1 + 9).faces(">Z").edges(">Y").chamfer(6))
    b = b.union(box(xl, xi - 14, 156, 160, z1 - 1, z1 + 9).faces(">Z").edges(">X").chamfer(6))

    def slot(x, y, d, h0, h1):
        return cq.Workplane("XY", origin=(x, y, h0)).slot2D(d + 2 * MOT_TRAVEL, d, 90).extrude(h1 - h0)

    b = b.cut(slot(MX, MY, P.NEMA17_PILOT_D + 0.8, z0 - 1, z1 + 1))
    hs = P.NEMA17_HOLES / 2
    for sx in (-hs, hs):
        for sy in (-hs, hs):
            b = b.cut(slot(MX + sx, MY + sy, P.M3_CLEAR_D, z0 - 1, z1 + 1))
            b = b.cut(slot(MX + sx, MY + sy, P.M3_COUNTERBORE_D, z0 - 1, z0 + 2))
    for x, y in MM_M5:
        b = b.cut(m5_cut((x, y, z1), (0, 0, -1), 2.0, reach=7))
    for i in range(-5, 6):          # belt tension index marks, 1 mm pitch
        b = b.cut(box(xl - 1, xl + (2.0 if i % 5 else 3.0), 178 + i - 0.2, 178 + i + 0.2, z1 + 8.4, z1 + 10))
    return b.clean()


def z_motor_parts() -> list[Part]:
    z0, z1 = P.Z_MOTOR_Z_RANGE
    f = P.NEMA17_FACE / 2
    hs = P.NEMA17_HOLES / 2
    corners = [(-hs, -hs), (hs, -hs), (hs, hs), (-hs, hs)]

    def slab(a, b):
        return box(MX - f, MX + f, MY - f, MY + f, a, b).edges("|Z").chamfer(4.2)

    cap = slab(z0, z0 + 9).union(cyl(MX, MY, z0 - 2, z0 + 1, P.NEMA17_PILOT_D))
    for sx, sy in corners:
        cap = cap.cut(cyl(MX + sx, MY + sy, z0 - 1, z0 + 4.5, 3.0))
    cap = cap.cut(cyl(MX, MY, z0 - 3, z0 + 20, P.NEMA17_SHAFT_D))
    core = box(MX - f + 0.4, MX + f - 0.4, MY - f + 0.4, MY + f - 0.4, z0 + 9, z1 - 10).edges("|Z").chamfer(5.5)
    core = core.cut(cyl(MX, MY, z0 + 8, z0 + 11, P.NEMA17_SHAFT_D))
    plug = box(MX - f - 5, MX - f + 1, MY - 8, MY + 8, z1 - 9, z1 - 3)
    plug = plug.cut(box(MX - f - 6, MX - f - 1, MY - 7, MY + 7, z1 - 8, z1 - 4))
    rear = slab(z1 - 10, z1).union(plug)
    zs = z0 - P.NEMA17_SHAFT_LEN
    shaft = cyl(MX, MY, zs, z0 + 11, P.NEMA17_SHAFT_D).faces("<Z").chamfer(0.5)
    shaft = shaft.cut(box(MX + 2.0, MX + 4, MY - 4, MY + 4, zs - 1, z0 - 4))
    out = [
        ("z_motor_front_cap", cap.clean(), "motor_silver", False),
        ("z_motor_stator", core.clean(), "motor", False),
        ("z_motor_rear_cap", rear.clean(), "motor_silver", False),
        ("z_motor_shaft", shaft, "steel", False),
    ]
    for i, (sx, sy) in enumerate(corners):
        s = screw((MX + sx, MY + sy, P.Z_MOTOR_PLATE_Z[0] + 2), (0, 0, 1), 3.0, 8, 5.6, 1.7, 2.0)
        out.append((f"M3_z_motor_{i + 1}", s, "steel", False))
    return out


# =============================================================================
# Drive: pulleys, belt, screws, rods, bearings
# =============================================================================
@lru_cache(maxsize=None)
def pulley_20t(bore: float, hub_up: bool) -> cq.Workplane:
    """20T GT2 pulley, belt centre at z = 0, 16 mm tall: 9 mm flanged section + 7 mm hub."""
    r = PITCH_R - 0.254
    b = cq.Workplane("XY", origin=(0, 0, -4)).circle(r).extrude(8)
    b = b.cut(cq.Workplane("XY", origin=(0, 0, -5)).polarArray(r, 0, 360, 20).circle(0.555).extrude(10))
    fl = cq.Workplane("XY").circle(P.PULLEY_20T_FLANGE_D / 2).extrude(1.0)
    b = b.union(fl.translate((0, 0, -4.5)).faces("<Z").edges().chamfer(0.4)).union(fl.translate((0, 0, 3.5)))
    b = b.union(cyl(0, 0, 4.4, 11.5, P.PULLEY_20T_FLANGE_D).faces(">Z").edges().chamfer(0.5))
    b = b.cut(cyl(0, 0, -10, 20, bore))
    for d in ((1, 0, 0), (0, 1, 0)):
        b = b.cut(rod_dir((0, 0, 8.0), 3.0, 12, d))
    b = b.clean()
    return b if hub_up else b.rotate((0, 0, 0), (1, 0, 0), 180)


PULLEY_CENTRES = [SCREW["front_left"], SCREW["front_right"], P.Z_MOTOR_XY, SCREW["rear"]]


def _loop_wire(r: float, z: float) -> cq.Wire:
    """Closed convex belt path of radius r around the four equal pulleys, counter-clockwise."""
    n = len(PULLEY_CENTRES)
    norm = []
    for i in range(n):
        (x1, y1), (x2, y2) = PULLEY_CENTRES[i], PULLEY_CENTRES[(i + 1) % n]
        d = math.hypot(x2 - x1, y2 - y1)
        norm.append(((y2 - y1) / d, -(x2 - x1) / d))

    def pt(c, v):
        return cq.Vector(c[0] + r * v[0], c[1] + r * v[1], z)

    edges = []
    for i in range(n):
        c, nxt, nn, prev = PULLEY_CENTRES[i], PULLEY_CENTRES[(i + 1) % n], norm[i], norm[i - 1]
        mid = (nn[0] + prev[0], nn[1] + prev[1])
        ml = math.hypot(*mid)
        edges.append(cq.Edge.makeThreePointArc(pt(c, prev), pt(c, (mid[0] / ml, mid[1] / ml)), pt(c, nn)))
        edges.append(cq.Edge.makeLine(pt(c, nn), pt(nxt, nn)))
    return cq.Wire.assembleEdges(edges)


def z_belt_pitch_length() -> float:
    return _loop_wire(PITCH_R, P.Z_BELT_Z).Length()


@lru_cache(maxsize=None)
def z_belt() -> cq.Workplane:
    """1310 mm loop as a smooth band (0.63 mm backing at the pitch line, teeth not modelled)."""
    z0 = P.Z_BELT_Z - P.BELT_W / 2
    ri = PITCH_R - 0.254
    outer, inner = _loop_wire(ri + 0.63, z0), _loop_wire(ri, z0)
    return cq.Workplane(obj=cq.Solid.extrudeLinear(outer, [inner], cq.Vector(0, 0, P.BELT_W)))


@lru_cache(maxsize=None)
def leadscrew() -> cq.Workplane:
    """TR8x2 single-start self-locking screw at the origin, lead = pitch = 2 mm.

    The ridges are annular (cosmetic), not helical, on the real Z_LEADSCREW_LEAD spacing.
    """
    z0, z1 = P.Z_LEADSCREW_Z_RANGE
    r, rr = P.Z_LEADSCREW_D / 2, P.Z_LEADSCREW_D / 2 - 0.9
    pts = [(0, z0), (r - 0.6, z0), (r, z0 + 0.6), (r, 40.0)]
    z = 40.0
    lead = P.Z_LEADSCREW_LEAD
    while z + lead < z1 - 1.0:
        pts += [(rr, z + 0.35), (rr, z + 1.0), (r, z + 1.35), (r, z + lead)]
        z += lead
    pts += [(r, z1 - 0.6), (r - 0.6, z1), (0, z1)]
    return cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))


def smooth_rod() -> cq.Workplane:
    z0, z1 = P.Z_ROD_Z_RANGE
    return cyl(0, 0, z0, z1, P.Z_ROD_D).faces("<Z or >Z").edges().chamfer(0.6)


def bearing_608() -> cq.Workplane:
    w = P.BEARING_608_W
    b = cyl(0, 0, 0, w, P.BEARING_608_OD).faces("<Z or >Z").edges().chamfer(0.3).cut(cyl(0, 0, -1, w + 1, P.BEARING_608_ID))
    for z in (-1, w - 0.5):
        b = b.cut(cq.Workplane("XY", origin=(0, 0, z)).circle(9.4).circle(6.0).extrude(1.5))
    return b


COLLAR_H = 7.0


def lock_collar() -> cq.Workplane:
    """T8 lock collar 8x14x7: hands the bed load from the screw to the 608 inner race."""
    b = cyl(0, 0, 0, COLLAR_H, 14).faces("<Z or >Z").edges().chamfer(1.0).cut(cyl(0, 0, -1, 8, P.Z_LEADSCREW_D))
    return b.cut(rod_dir((0, 0, 3.5), 3.0, 10, (1, 0, 0)))


def lm8luu() -> cq.Workplane:
    h = P.LM8LUU_LEN
    b = cyl(0, 0, 0, h, P.LM8LUU_OD).faces("<Z or >Z").edges().chamfer(0.5).cut(cyl(0, 0, -1, h + 1, P.LM8LUU_ID))
    for z in (5.5, h - 6.6):        # circlip grooves
        b = b.cut(cq.Workplane("XY", origin=(0, 0, z)).circle(9).circle(P.LM8LUU_OD / 2 - 0.35).extrude(1.1))
    for z in (-1, h - 0.6):         # recessed seals
        b = b.cut(cq.Workplane("XY", origin=(0, 0, z)).circle(6.3).circle(4.6).extrude(1.6))
    return b


NUT_HUB, NUT_FL = 1.5, NUT["flange_thickness"]
NUT_BODY = NUT["total_length"] - NUT_HUB - NUT_FL


def _nut_hole(i: int) -> tuple[float, float]:
    a = math.radians(45 + 90 * i)
    r = NUT["bolt_circle"] / 2
    return r * math.cos(a), r * math.sin(a)


@lru_cache(maxsize=None)
def brass_nut() -> cq.Workplane:
    """Flange underside at z = 0, long body pointing down."""
    b = cyl(0, 0, 0, NUT_FL, NUT["flange_od"]).faces(">Z").edges().chamfer(0.3)
    b = b.union(cyl(0, 0, -NUT_BODY, NUT_FL + NUT_HUB, NUT["body_od"]).faces("<Z").edges().chamfer(0.5))
    b = b.cut(cyl(0, 0, -20, 20, P.Z_LEADSCREW_D + 0.2))
    for i in range(4):
        x, y = _nut_hole(i)
        b = b.cut(cyl(x, y, -5, 10, NUT["bolt_hole_d"]))
    return b.clean()


def _cut_nut_seat(b: cq.Workplane, x, y, z_seat, z_bot, z_top, up) -> cq.Workplane:
    """Flange pocket, body bore and four oversized holes that let the nut float +/-NUT_FLOAT. up = print-up angle in XY."""
    body = NUT["body_od"] + 2 * NUT_FLOAT + 0.1
    b = b.cut(cyl(x, y, z_seat, z_top, NUT["flange_od"] + 2 * NUT_FLOAT + 0.1)).cut(cyl(x, y, z_bot - 1, z_top, body))
    # flat roof between the two holes that print last: without it the web between them starts in mid-air
    q = _nut_hole(0)[0]
    b = b.cut(box(0, q + NUT_HOLE_D / 2, -q, q, z_bot - 1, z_seat + 1).rotate((0, 0, 0), (0, 0, 1), up).translate((x, y, 0)))
    for i in range(4):
        dx, dy = _nut_hole(i)
        b = b.cut(cyl(x + dx, y + dy, z_bot - 1, z_seat + 1, NUT_HOLE_D))
        # hole and bore are only 0.1 mm apart, so join them instead of leaving an unprintable sliver
        rx = box(0, NUT["bolt_circle"] / 2, -1.5, 1.5, z_bot - 1, z_seat + 1)
        b = b.cut(rx.rotate((0, 0, 0), (0, 0, 1), 45 + 90 * i).translate((x, y, 0)))
    return b


RING_T = 2.0


@lru_cache(maxsize=None)
def nut_float_ring() -> cq.Workplane:
    """Ring under the yoke that floats with the nut: spreads all four M3 screws past the oversized holes. Top at z = 0."""
    b = cyl(0, 0, -RING_T, 0, 23.0).cut(cyl(0, 0, -RING_T - 1, 1, NUT["body_od"] + 0.6))
    for i in range(4):
        b = b.cut(cyl(*_nut_hole(i), -RING_T - 1, 1, P.M3_CLEAR_D))
    return b.clean()


@lru_cache(maxsize=None)
def nut_float_screw(grip: float) -> cq.Workplane:
    """M3x20 button head on the nut flange, washer and nyloc under the yoke. z = 0 is the flange top.

    The nyloc is run up until the washer just turns, so the joint carries weight but slides sideways.
    """
    z = -NUT_FL - grip
    b = cyl(0, 0, -20, 0, 3.0).union(cyl(0, 0, 0, 1.65, 5.7).faces(">Z").edges().fillet(0.7))
    b = b.cut(cq.Workplane("XY", origin=(0, 0, 0.7)).polygon(6, 2.0 / math.cos(math.pi / 6)).extrude(2))
    b = b.union(cyl(0, 0, z - RING_T - 0.5, z - RING_T, 7.0))
    return b.union(cq.Workplane("XY", origin=(0, 0, z - RING_T - 4.5)).polygon(6, 5.5 / math.cos(math.pi / 6)).extrude(4)).clean()


# =============================================================================
# Carriage (z = 0 at bar underside)
# =============================================================================
FY_T = 14.0
FY_NUT_Z = -(NUT_FL + NUT_HUB + 0.6)            # flange seat, just below the front bar
FY_M5 = [(FLX + 21.0, FRONT_BAR_Y), (FLX + 37.0, FRONT_BAR_Y)]
RY_T = 9.0
RY_FL = 8.0
RY_Y0 = REAR_BAR_Y + HE                         # rear face of rear bar
RY_M5 = [(RRX, HE), (9.0, HE)]                 # (x, z) into the rear slot of the rear bar
RY_SPINE_Y = REAR_BAR_Y - HE - 13.0
NUT_BOSS = 0.5                                  # flat pad under each nut seat for the float ring to slide on


# LM8LUU clamp: the yoke holds half of the bearing in a round seat, a V-block cap presses on the other half.
# Cap frame: split plane at c = 0, c = away from the yoke, u = across the bearing, z = carriage z.
CAP_U, CAP_CROWN_U, CAP_CROWN = 15.2, 8.7, 13.3          # half width; crown half width and height (4.2 mm behind the PSU when low)
CAP_FL, CAP_FL_TOP = 10.0, 7.6                           # flange height, reduced beside the front bar (z > CAP_STEP_Z)
CAP_STEP_U, CAP_STEP_Z = 11.2, -1.0
CAP_GAP = 0.4                                            # stays open when tight: the load is on the bearing, not on the split
CAP_BOLTS = [(u, z) for z in (LM_CZ - 15, LM_CZ + 15) for u in (-11.0, 11.0)]
CAP_SEAT = 13.0                                          # M3x20 head seat, this far behind the split plane
CAP_INSERT = 3.0                                         # c where the insert pocket starts: the shoulder the M3x5x4 insert is pulled against
CAP_INSERT_L = 4.0                                       # brass length
CAP_INSERT_TOP = CAP_INSERT + CAP_INSERT_L               # c = 7.0 = tip of the M3x20. An insert pressed flush here has 4.0 mm of thread
CAP_CB_D = 5.6                                           # counterbore above it: passes the 5.0 mm insert, keeps the bond across the layers
YOKE_BACK = 21.0                                         # bearing axis to the flat print face


@lru_cache(maxsize=None)
def bed_yoke_cap() -> cq.Workplane:
    """Bearing cap in its own frame: c = +x, u = y. Prints on the split face; the 45 deg roof of the seat needs no support."""
    z0, z1 = LM_Z0, LM_Z1
    b = prism_xy([(CAP_GAP, -CAP_U), (CAP_FL, -CAP_U), (CAP_FL, -CAP_CROWN_U), (CAP_CROWN - 1, -CAP_CROWN_U), (CAP_CROWN, -CAP_CROWN_U + 1),
                  (CAP_CROWN, CAP_CROWN_U - 1), (CAP_CROWN - 1, CAP_CROWN_U), (CAP_FL, CAP_CROWN_U), (CAP_FL, CAP_U), (CAP_GAP, CAP_U)], z0, z1)
    r = P.LM8LUU_OD / 2                                 # teardrop seat: 90 deg V, tangent to the bearing at +-45 deg
    apex, top, q = r * math.sqrt(2), 9.2, r * math.sqrt(0.5)
    b = b.cut(prism_xy([(q, -q), (top, top - apex), (top, apex - top), (q, q)], z0 - 1, z1 + 1))
    b = b.cut(cyl(0, 0, z0 - 1, z1 + 1, 2 * r + 0.3).intersect(box(-1, q + 0.05, -20, 20, z0 - 2, z1 + 2)))
    for s in (-1, 1):                                   # room for the end of the front bar
        b = b.cut(box(CAP_FL_TOP, 30, *sorted((s * CAP_STEP_U, s * 30)), CAP_STEP_Z, z1 + 1))
    for u, z in CAP_BOLTS:
        b = b.cut(rod_dir((-1, u, z), P.M3_CLEAR_D, 30, (1, 0, 0))).cut(rod_dir((CAP_INSERT, u, z), P.M3_INSERT_D, 30, (1, 0, 0)))
        b = b.cut(rod_dir((CAP_INSERT_TOP, u, z), CAP_CB_D, 30, (1, 0, 0)))
    return b.clean()


def _cap_placed(wp: cq.Workplane, station: str) -> cq.Workplane:
    """Cap frame -> carriage frame."""
    if station == "rear":                               # c = -Y
        return wp.rotate((0, 0, 0), (0, 0, 1), -90).translate((RRX, RRY, 0))
    wp = wp.translate((RFX, RFY, 0))                    # c = +X
    return wp if station == "front_left" else mirror_x(wp)


def _bearing_seat_cut(b: cq.Workplane, station: str) -> cq.Workplane:
    """Half-round LM8LUU seat, lower lip and the four cap screws."""
    cuts = [cyl(0, 0, LM_Z0 - 0.2, LM_Z1 + 1, LM_D), cyl(0, 0, LM_Z0 - 5, LM_Z0 + 1, 11.5)]
    for u, z in CAP_BOLTS:
        cuts += [rod_dir((-30, u, z), P.M3_CLEAR_D, 40, (1, 0, 0)), rod_dir((-30, u, z), P.M3_COUNTERBORE_D, 30 - CAP_SEAT, (1, 0, 0))]
    for c in cuts:
        b = b.cut(_cap_placed(c, station))
    return b


@lru_cache(maxsize=None)
def bed_yoke_front() -> cq.Workplane:
    """Front-left yoke: LM8LUU seat, nut seat, bar shelf. Prints on its flat -X face, the bearing seat opens upward."""
    x0, x1 = RFX - YOKE_BACK, FLX + 46.0
    yb = FRONT_BAR_Y + HE + 0.25                # bar rear face plus fit
    y0, ys = FLY - 15.0, RFY - CAP_U - 0.5
    zb = LM_Z0 - 2.0
    xc = RFX + CAP_CROWN + 0.7                  # first plate edge past the cap; it runs back at 45 deg from there
    rear = yb + 4.5
    b = prism_xy([(x0, y0), (x1 - 14, y0), (x1, y0 + 14), (x1, rear), (xc + rear - ys, rear), (xc, ys), (x0, ys)], -FY_T, 0)
    b = b.union(box(x0, RFX, ys, RFY + CAP_U, zb, LM_Z1).edges("|Z and >Y and <X").chamfer(3))
    xs = xc + rear - ys
    b = b.union(prism_xz([(xs, -2), (x1, -2), (x1, 8), (x1 - 4, 12), (xs + 14, 12)], yb, rear))     # lip behind the bar
    b = _bearing_seat_cut(b, "front_left")
    # floating nut seat
    b = b.union(cyl(FLX, FLY, -FY_T - NUT_BOSS, -FY_T + 1, 28.0))
    b = _cut_nut_seat(b, FLX, FLY, FY_NUT_Z, -FY_T - NUT_BOSS, 1, 0)
    for x, y in FY_M5:
        b = b.cut(m5_cut((x, y, -FY_T), (0, 0, 1), FY_T - 5.0, reach=FY_T + 1))
    return b.clean()


@lru_cache(maxsize=None)
def bed_yoke_rear() -> cq.Workplane:
    """Rear yoke: carries the rear bearing and nut, and bolts to the rear bar and the spine.

    Prints standing on its flat rear (+Y) face; the bearing seat opens upward. The cap drops into the deck window.
    """
    ye = RRY + YOKE_BACK
    cw = CAP_U + 0.7                            # half width of the cap window
    x0, x1 = RRX - cw - 5.0, RSX + 22.0
    yf = REAR_BAR_Y - HE + 1
    zb = LM_Z0 - 2.0
    b = prism_xy([(x0, yf), (-13, yf), (-13, RY_SPINE_Y - 11), (13, RY_SPINE_Y - 11), (13, yf), (x1, yf), (x1, ye), (x0, ye)], -RY_T, 0)
    b = b.union(box(x0, x1, RY_Y0 + 0.25, RY_Y0 + RY_FL, -1, BAR_H - 0.5))
    b = b.union(box(RRX - cw, RRX + cw, RRY, ye, zb, LM_Z1))
    for xa in (x0, RRX + cw, x1 - 5.0):         # webs from the bar flange to the station
        b = b.union(prism_yz([(RY_Y0 + 4, -1), (ye, -1), (ye, 8), (RRY, LM_Z1), (RY_Y0 + 4, LM_Z1 + 4)], xa, xa + 5))
    # 45 deg web behind the whole bar flange, so the flange grows out of the deck when printed on the rear face
    yt = RY_Y0 + RY_FL
    b = b.union(prism_yz([(yt - 1, -1), (yt + BAR_H + 0.8, -1), (yt, BAR_H - 0.5), (yt - 1, BAR_H - 0.5)], x0, x1))
    # deck window for the cap: gable end at 45 deg, with a 3 mm rib between it and the flange web
    yw = RRY - CAP_CROWN - 0.7
    b = b.cut(prism_xy([(RRX - cw, RRY), (RRX - cw, yw), (RRX - 1.5, yw - cw + 1.5), (RRX + 1.5, yw - cw + 1.5), (RRX + cw, yw), (RRX + cw, RRY)],
                       -RY_T - 1, 8.0).cut(box(-99, 99, 0, yt + BAR_H - 0.5 + 9.0 - 6.0, 0, 9)))
    b = _bearing_seat_cut(b, "rear")
    b = b.union(cyl(RSX, RSY, -RY_T - NUT_BOSS, -RY_T + 1, 28.0))
    b = _cut_nut_seat(b, RSX, RSY, 0, -RY_T - NUT_BOSS, 30, -90)
    for x, z in RY_M5:
        b = b.cut(m5_cut((x, RY_Y0 + RY_FL, z), (0, -1, 0), 3.0, reach=RY_FL + 1))
    b = b.cut(m5_cut((0, RY_SPINE_Y, -RY_T), (0, 0, 1), RY_T - 5.0, reach=RY_T + 1))
    return b.clean()


# =============================================================================
# Bed cable strain relief and thermal cut-off clamp
# =============================================================================
CABLE_D = 8.0                                   # bundled bed cable in its sleeve
BC_L, BC_W, BC_T, BC_H = 34.0, 18.0, 5.0, 9.0


@lru_cache(maxsize=None)
def bed_cable_clamp() -> cq.Workplane:
    """Bolt-on saddle, one on the rear-right column and one on the bed spine. Local: base z = 0, cable along x."""
    b = box(-BC_L / 2, BC_L / 2, -BC_W / 2, BC_W / 2, 0, BC_T).edges("|Z").chamfer(3)
    b = b.union(box(-3, BC_L / 2, -BC_W / 2, BC_W / 2, 0, BC_H).edges("|Z and >X").chamfer(3))
    b = b.cut(cq.Workplane(obj=cq.Solid.makeCylinder(CABLE_D / 2, BC_L, cq.Vector(-4, 0, BC_H + 0.5), cq.Vector(1, 0, 0))))
    for x in (1.0, 9.0):                        # two cable-tie tunnels under the cable
        b = b.cut(box(x, x + 4.0, -BC_W, BC_W, 1.6, 3.6))
    return b.cut(cyl(-10.0, 0, -1, BC_T + 1, P.M5_CLEAR_D)).clean()


COL_ANCHOR = (P.X_RIGHT_COL, P.Y_REAR_COL - HE, 210.0)     # front face of the rear-right column
SPINE_CLAMP_Y = 64.0


def _on_column(wp: cq.Workplane) -> cq.Workplane:           # base on the column face, cable vertical, bolt below
    return wp.rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 1, 0), -90).translate(COL_ANCHOR)


def _on_spine(wp: cq.Workplane) -> cq.Workplane:            # base on the +X face of the spine, cable along Y
    return wp.rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 0, 1), 90).translate((BED_X + HE, SPINE_CLAMP_Y, BAR_H / 2))


CUT_XY = (22.0, -60.0)                          # 115 C cut-off, beside the spine under the heater
CUT_H, CUT_D = 9.0, 16.0                        # KSD301 body with its cap


@lru_cache(maxsize=None)
def bed_cutoff_clamp() -> cq.Workplane:
    """Leaf arm on the spine that presses the 115 C cut-off flat against the underside of the heated plate.

    Prints on its side, so the leaf bends along its layers. ABS/ASA or better: it sits 6 mm below a 100 C plate.
    """
    x, y = CUT_XY
    floor = PLATE_Z0 - CUT_H
    x1 = x + CUT_D / 2 + 2.5
    b = prism_xz([(-HE, BAR_H), (HE + 1, BAR_H), (HE + 2.5, BAR_H + 1.5), (x1, BAR_H + 1.5), (x1, floor + 3), (x - CUT_D / 2 - 2.5, floor + 3),
                  (x - CUT_D / 2 - 2.5, BAR_H + 5), (-HE, BAR_H + 5)], y - 10.0, y + 10.0)       # 3.5 mm leaf
    b = b.cut(cyl(x, y, floor, floor + 9, CUT_D + 0.4)).cut(box(x - 4.5, x + 4.5, y - 20, y + 20, floor, floor + 9))
    return b.cut(cyl(BED_X, y, 0, 60, P.M5_CLEAR_D)).cut(cyl(BED_X, y, BAR_H + 5, 60, P.M5_COUNTERBORE_D)).clean()


@lru_cache(maxsize=None)
def bed_cutoff() -> cq.Workplane:
    """KSD301-type 115 C normally closed disc, cap up."""
    x, y = CUT_XY
    b = cyl(x, y, PLATE_Z0 - CUT_H, PLATE_Z0, CUT_D)
    return b.union(box(x - 3.2, x + 3.2, y - 16, y + 16, PLATE_Z0 - 6.0, PLATE_Z0 - 5.2)).clean()


SG_T = 6.0
SG_M5 = [(-21.0, FRONT_BAR_Y), (21.0, FRONT_BAR_Y), (0.0, FRONT_BAR_Y + 40.0)]


@lru_cache(maxsize=None)
def bed_spine_gusset() -> cq.Workplane:
    """T gusset under the front bar / spine joint."""
    y0, y1 = FRONT_BAR_Y - HE + 0.5, FRONT_BAR_Y + HE
    b = prism_xy([(-33, y0), (33, y0), (33, y1), (10, y1 + 23), (10, y1 + 40), (-10, y1 + 40), (-10, y1 + 23), (-33, y1)], -SG_T, 0)
    b = b.edges("|Z").edges("<Y or >Y").chamfer(3).faces("<Z").edges().chamfer(1.0)
    for x, y in SG_M5:
        b = b.cut(m5_cut((x, y, -SG_T), (0, 0, 1), 2.0, reach=SG_T + 1))
    return b.clean()


@lru_cache(maxsize=None)
def bed_corner_tab() -> cq.Workplane:
    """Slide-in slot tab with an M3 insert pressed from below, so the bed screw pulls it tight.

    Local frame: hole axis = z axis, z = 0 at the bar top face, long axis along x.
    """
    prof = [(2.8, 0), (2.8, -2.0), (5.2, -2.0), (5.2, -3.3), (4.0, -4.5), (4.0, -4.7)]    # 8.0 mm wide round the insert
    b = prism_yz(prof + [(-y, z) for y, z in reversed(prof)], -13, 13)
    return b.cut(cyl(0, 0, -10, 1, P.M3_CLEAR_D)).cut(cyl(0, 0, -10, -0.7, P.M3_INSERT_D)).clean()


@lru_cache(maxsize=None)
def bed_bars() -> tuple:
    """2020 H-frame. The 350 mm front bar ends 4 mm short of the front leadscrews, so it is cut square."""
    front = beam_x(P.BED_FRONT_BAR_LEN, FRONT_BAR_Y, HE)
    rear = beam_x(P.BED_REAR_BAR_LEN, REAR_BAR_Y, HE)
    spine = beam_y(P.BED_SPINE_LEN, BED_X, HE, (FRONT_BAR_Y + REAR_BAR_Y) / 2)
    for x, y in BED_HOLES:                      # screw-tip clearance into the core
        h = cyl(x, y, BAR_H - 10.5, BAR_H + 1, P.M3_CLEAR_D)
        if y == FRONT_BAR_Y:
            front = front.cut(h)
        else:
            rear = rear.cut(h)
    return front, rear, spine


def silicone_spacer() -> cq.Workplane:
    h = P.BED_SPACER_H
    pts = [(2, 0), (7, 0), (8, 1), (8, h * .35), (7, h * .42), (7, h * .58), (8, h * .65), (8, h - 1), (7, h), (2, h)]
    return cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))


@lru_cache(maxsize=None)
def heated_bed() -> cq.Workplane:
    hx, hy = P.BED_PLATE_X / 2, P.BED_PLATE_Y / 2
    b = box(BED_X - hx, BED_X + hx, BED_Y - hy, BED_Y + hy, PLATE_Z0, PLATE_Z1).edges("|Z").fillet(6)
    b = b.faces(">Z").edges().chamfer(0.4)
    for x, y in BED_HOLES:                      # straight holes, no spot-face: the heater traces are 1.6 mm below the top
        b = b.cut(cyl(x, y, PLATE_Z0 - 1, PLATE_Z1 + 1, BED_HOLE_D))
    return b.clean()


# The screws sit inside the print area, so their heads must hide inside the 1.0 mm magnet layer
BED_HEAD_D, BED_HEAD_H = 5.5, 0.9           # ultra-low-head M3x25 (catalogue "extra/ultra low head"). ISO 14580 is 1.85 mm tall: too tall
MAGNET_T, MAGNET_HOLE_D = 1.0, 8.0


@lru_cache(maxsize=None)
def pei_sheet() -> cq.Workplane:
    """Magnet base + textured PEI steel sheet as one 1.8 mm slab with a front grab tab."""
    hx, hy = P.BED_PLATE_X / 2, P.BED_PLATE_Y / 2
    z0, z1 = PLATE_Z1, PLATE_Z1 + P.BED_PEI_THK
    b = box(BED_X - hx, BED_X + hx, BED_Y - hy, BED_Y + hy, z0, z1).edges("|Z").fillet(6)
    yf = BED_Y - hy
    b = b.union(prism_xy([(-38, yf + 1), (-30, yf - 11), (30, yf - 11), (38, yf + 1)], z0 + 0.9, z1).edges("|Z and <Y").fillet(5))
    zg = z1 - 0.15                              # engraved 300 x 300 print boundary and centre mark
    ix, iy = P.BUILD_X / 2, P.BUILD_Y / 2
    line = box(BED_X - ix, BED_X + ix, BED_Y - iy, BED_Y + iy, zg, z1 + 1).cut(
        box(BED_X - ix + 0.6, BED_X + ix - 0.6, BED_Y - iy + 0.6, BED_Y + iy - 0.6, zg - 1, z1 + 2))
    cross = box(BED_X - 8, BED_X + 8, BED_Y - 0.3, BED_Y + 0.3, zg, z1 + 1)
    cross = cross.union(box(BED_X - 0.3, BED_X + 0.3, BED_Y - 8, BED_Y + 8, zg, z1 + 1))
    b = b.cut(line).cut(cross)
    for x, y in BED_HOLES:                      # punched holes in the magnet layer, the steel sheet stays whole
        b = b.cut(cyl(x, y, z0 - 1, z0 + MAGNET_T, MAGNET_HOLE_D))
    return b.clean()


@lru_cache(maxsize=None)
def insulation_pad() -> cq.Workplane:
    ix, iy = P.BUILD_X / 2, P.BUILD_Y / 2
    b = box(BED_X - ix, BED_X + ix, BED_Y - iy, BED_Y + iy, PLATE_Z0 - 4.0, PLATE_Z0).edges("|Z").chamfer(8)
    for x, y in BED_HOLES:
        b = b.cut(cyl(x, y, PLATE_Z0 - 5, PLATE_Z0 + 1, 22))
    return b.cut(cyl(*CUT_XY, PLATE_Z0 - 5, PLATE_Z0 + 1, 20)).clean()          # window for the thermal cut-off


def bed_screw() -> cq.Workplane:
    """M3x25 ultra-low head bearing on the plate top (local z = 0), inside the punched magnet layer."""
    r, h = BED_HEAD_D / 2, BED_HEAD_H
    pts = [(0, h), (r - 0.2, h), (r, h - 0.2), (r, 0), (1.5, 0), (1.5, -24.6), (1.1, -25), (0, -25)]
    s = cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))
    return s.cut(cq.Workplane("XY", origin=(0, 0, -0.6)).polygon(6, 2.3).extrude(3))


# =============================================================================
# Assembly
# =============================================================================
STATIONS = ("front_left", "front_right", "rear")


@lru_cache(maxsize=None)
def _static_parts() -> tuple:
    out: list[Part] = [
        ("z_lower_mount_front_left", z_lower_mount_fl(), "printed_dark", True),
        ("z_lower_mount_front_right", mirror_x(z_lower_mount_fl()), "printed_dark", True),
        ("z_lower_mount_rear", z_lower_mount_rear(), "printed_dark", True),
        ("z_upper_clamp_front_left", z_upper_clamp_front(), "printed_dark", True),
        ("z_upper_clamp_front_right", z_upper_clamp_front().rotate((0, RFY, 0), (0, RFY, 1), 180), "printed_dark", True),
        ("z_upper_clamp_rear", z_upper_clamp_rear(), "printed_dark", True),
        ("z_motor_mount", z_motor_mount(), "printed_accent", True),
        ("bed_cable_anchor_column", _on_column(bed_cable_clamp()), "printed_accent", True),
    ]
    ls, rod, brg, col = leadscrew(), smooth_rod(), bearing_608(), lock_collar()
    pul = pulley_20t(P.Z_LEADSCREW_D, True)
    for s in STATIONS:
        x, y = SCREW[s]
        out.append((f"leadscrew_tr8x2_{s}", ls.translate((x, y, 0)), "steel", False))
        out.append((f"pulley_20t_8mm_{s}", pul.translate((x, y, P.Z_BELT_Z)), "motor_silver", False))
        for k in range(BRG_N):
            out.append((f"bearing_608zz_{s}_{k + 1}", brg.translate((x, y, BRG_Z0 + k * P.BEARING_608_W)), "steel", False))
        for k, zs in enumerate((BRG_Z0 - SHIM_T, COLLAR_Z0 - SHIM_T)):
            out.append((f"shim_8x12x05_{s}_{k + 1}", cyl(x, y, zs, zs + SHIM_T, 12.0).cut(cyl(x, y, zs - 1, zs + 2, 8.0)), "steel", False))
        out.append((f"lock_collar_t8_8x14x7_{s}", col.translate((x, y, COLLAR_Z0)), "motor", False))
        out.append((f"smooth_rod_8mm_{s}", rod.translate((*ROD[s], 0)), "steel", False))
    out.append(("pulley_20t_5mm_z_motor", pulley_20t(P.NEMA17_SHAFT_D, False).translate((MX, MY, P.Z_BELT_Z)), "motor_silver", False))
    out.append(("z_belt_gt2_1310", z_belt(), "belt", False))
    out += z_motor_parts()

    def m5(tag, wp):
        out.append((f"M5_{tag}", wp, "steel", False))

    zl, zu = P.Z_LOWER_CLAMP_TOP_Z, P.Z_UPPER_CLAMP_Z[0]
    for i, (x, y) in enumerate(FL_M5):
        for n, sx in (("FL", 1), ("FR", -1)):
            m5(f"z_lower_{n}_{i + 1}", m5_screw((sx * x, y, zl), (0, 0, -1), LOW_CB, 10))
    for i, (x, y) in enumerate(RE_M5):
        m5(f"z_lower_rear_{i + 1}", m5_screw((x, y, zl), (0, 0, -1), LOW_CB, 10))
    for i, (x, y) in enumerate(UF_M5):
        for n, sx in (("FL", 1), ("FR", -1)):
            m5(f"z_upper_{n}_{i + 1}", m5_screw((sx * x, y, zu), (0, 0, 1), LOW_CB, 10))
    for i, (x, y) in enumerate(UR_M5):
        m5(f"z_upper_rear_{i + 1}", m5_screw((x, y, zu), (0, 0, 1), LOW_CB, 10))
    m5("bed_cable_anchor", _on_column(m5_screw((-10.0, 0, BC_T), (0, 0, -1), 0.0, 10)))
    for i, (x, y) in enumerate(MM_M5):
        m5(f"z_motor_mount_{i + 1}", m5_screw((x, y, P.Z_MOTOR_PLATE_Z[1]), (0, 0, -1), 2.0, 8))
    return tuple(out)


@lru_cache(maxsize=None)
def _carriage_parts() -> tuple:
    front, rear, spine = bed_bars()
    out: list[Part] = [
        ("bed_frame_front_bar", front, "extrusion", False),
        ("bed_frame_rear_bar", rear, "extrusion", False),
        ("bed_frame_spine", spine, "extrusion", False),
        ("bed_yoke_front_left", bed_yoke_front(), "printed_dark", True),
        ("bed_yoke_front_right", mirror_x(bed_yoke_front()), "printed_dark", True),
        ("bed_yoke_rear", bed_yoke_rear(), "printed_dark", True),
        ("bed_spine_gusset", bed_spine_gusset(), "printed_dark", True),
        ("bed_cable_clamp_spine", _on_spine(bed_cable_clamp()), "printed_accent", True),
        ("bed_cutoff_clamp", bed_cutoff_clamp(), "printed_accent", True),
        ("bed_cutoff_ksd301_115c", bed_cutoff(), "steel", False),
        ("heated_bed_plate", heated_bed(), "bed_plate", False),
        ("pei_spring_steel_sheet", pei_sheet(), "pei_sheet", False),
        ("bed_insulation_foil", insulation_pad(), "motor_silver", False),
    ]
    lm, nut = lm8luu(), brass_nut()
    for s in STATIONS:
        out.append((f"lm8luu_{s}", lm.translate((*ROD[s], LM_Z0)), "steel", False))
        out.append((f"bed_yoke_cap_{s}", _cap_placed(bed_yoke_cap(), s), "printed_accent", True))
        for i, (u, z) in enumerate(CAP_BOLTS):
            c = _cap_placed(screw((-CAP_SEAT, u, z), (1, 0, 0), 3.0, 20, 5.7, 1.65, 2.0), s)
            out.append((f"M3_yoke_cap_{s}_{i + 1}", c, "steel", False))
        zs, bot = (0.0, -RY_T) if s == "rear" else (FY_NUT_Z, -FY_T)
        out.append((f"brass_nut_{s}", nut.translate((*SCREW[s], zs)), "brass", False))
        fast = nut_float_screw(zs - bot + NUT_BOSS)
        out.append((f"nut_float_ring_{s}", nut_float_ring().translate((*SCREW[s], bot - NUT_BOSS)), "printed_accent", True))
        for i in range(4):
            dx, dy = _nut_hole(i)
            out.append((f"M3_nut_float_{s}_{i + 1}", fast.translate((SCREW[s][0] + dx, SCREW[s][1] + dy, zs + NUT_FL)), "steel", False))
    sp, tab, bs = silicone_spacer(), bed_corner_tab(), bed_screw()
    for i, (x, y) in enumerate(BED_HOLES):
        out.append((f"bed_spacer_silicone_{i + 1}", sp.translate((x, y, BAR_H)), "red_accent", False))
        out.append((f"bed_corner_tab_{i + 1}", tab.translate((x, y, BAR_H)), "printed_accent", True))
        out.append((f"M3_bed_screw_{i + 1}", bs.translate((x, y, PLATE_Z1)), "steel", False))

    def m5(tag, wp):
        out.append((f"M5_{tag}", wp, "steel", False))

    for i, (x, y) in enumerate(FY_M5):
        for n, sx in (("FL", 1), ("FR", -1)):
            m5(f"yoke_{n}_{i + 1}", m5_screw((sx * x, y, -FY_T), (0, 0, 1), FY_T - 5.0, 10))
    for i, (x, z) in enumerate(RY_M5):
        m5(f"yoke_rear_{i + 1}", m5_screw((x, RY_Y0 + RY_FL, z), (0, -1, 0), 3.0, 10))
    m5("yoke_rear_spine", m5_screw((0, RY_SPINE_Y, -RY_T), (0, 0, 1), RY_T - 5.0, 10))
    m5("bed_cable_clamp_spine", _on_spine(m5_screw((-10.0, 0, BC_T), (0, 0, -1), 0.0, 10)))
    m5("bed_cutoff_clamp", m5_screw((BED_X, CUT_XY[1], BAR_H + 5.0), (0, 0, -1), 0.0, 10))
    for i, (x, y) in enumerate(SG_M5):
        m5(f"spine_gusset_{i + 1}", m5_screw((x, y, -SG_T), (0, 0, 1), 2.0, 8))
    return tuple(out)


def carriage_names() -> set[str]:
    return {p[0] for p in _carriage_parts()}


def build_z_stage(z_print: float = P.NOMINAL_Z_PRINT) -> list[Part]:
    """Return (name, solid, palette_key, is_printable) with the bed at the given print height."""
    if not 0.0 <= z_print <= Z_STOP_PRINT:      # the last millimetre is overtravel onto the bumpers
        raise ValueError(f"z_print must be within 0..{Z_STOP_PRINT}, got {z_print}")
    dz = bed_frame_z(z_print)
    return list(_static_parts()) + [(n, wp.translate((0, 0, dz)), k, pr) for n, wp, k, pr in _carriage_parts()]


# =============================================================================
# Export
# =============================================================================
def z_stage_printables() -> dict:
    """stl name -> (part, (rx, ry, rz) degrees to print orientation, quantity)."""
    return {
        "z_lower_mount_fl": (z_lower_mount_fl(), (0, 0, 0), 1),
        "z_lower_mount_fr": (mirror_x(z_lower_mount_fl()), (0, 0, 0), 1),
        "z_lower_mount_rear": (z_lower_mount_rear(), (0, 0, 0), 1),
        "z_upper_clamp_front": (z_upper_clamp_front(), (180, 0, 0), 2),
        "z_upper_clamp_rear": (z_upper_clamp_rear(), (180, 0, 0), 1),
        "z_motor_mount": (z_motor_mount(), (0, 0, 0), 1),
        "bed_yoke_front": (bed_yoke_front(), (0, -90, 0), 1),
        "bed_yoke_front_mirrored": (mirror_x(bed_yoke_front()), (0, 90, 0), 1),
        "bed_yoke_rear": (bed_yoke_rear(), (-90, 0, 0), 1),
        "bed_yoke_cap": (bed_yoke_cap(), (0, -90, 0), 3),
        "bed_spine_gusset": (bed_spine_gusset(), (180, 0, 0), 1),
        "bed_cable_clamp": (bed_cable_clamp(), (0, 0, 0), 2),
        "bed_cutoff_clamp": (bed_cutoff_clamp(), (90, 0, 0), 1),
        "bed_corner_tab": (bed_corner_tab(), (0, 0, 0), 4),
        "nut_float_ring": (nut_float_ring(), (0, 0, 0), 3),
    }


def render_belt_view(path):
    """Belt plane seen from below and slightly in front, so the 6 mm belt width is visible.

    The scene is turned over (180 degrees about Y) because the studio lights sit above it, and
    everything is trimmed at Z = 75. +X is therefore on the left, as when looking up at the machine.
    """
    skip = ("smooth_rod_8mm", "M5_bracket_upper", "M5_z_upper", "corner_bracket_upper", "corner_fascia", "fascia", "front_", "foot", "M5_foot", "z_upper", "extrusion_x_top", "extrusion_y_top")
    slab = box(-400, 400, -400, 400, -20, 75)
    parts = []
    for n, wp, key, pr in build_frame() + list(_static_parts()):
        if n.startswith(skip) or wp.val().BoundingBox().zmin > 74:
            continue
        if wp.val().BoundingBox().zmax > 75:
            wp = wp.intersect(slab)
        # the belt's own palette colour vanishes against the dark mounts, so highlight it here
        key = "red_accent" if n.startswith("z_belt") else "extrusion_silver" if key == "extrusion" else key
        parts.append((n, wp.rotate((0, 0, 0), (0, 1, 0), 180), key, pr))
    return render(parts, path, title="Z belt plane from below (belt shown red, beams shown silver)", camera_dir=(0, -0.62, 1), up_vec=(0, 1, 0), margin=-0.08, show_axes=False)


if __name__ == "__main__":
    zs = build_z_stage()
    print(f"z-stage parts: {len(zs)}  (printable: {sum(p[3] for p in zs)})")
    print(f"belt pitch length: {z_belt_pitch_length():.2f} mm")
    print(export_step(zs, EXPORT_DIR / "P300_CoreXY_Z_Stage.step", "P300_CoreXY_Z_Stage"))
    for f in export_stls(z_stage_printables()):
        print(f)
    print(render(zs, RENDER_DIR / "z_stage_iso.png", title="P300 CoreXY Z stage"))
    print(render(build_frame() + zs, RENDER_DIR / "frame_and_z_iso.png", title="P300 CoreXY frame + Z stage"))
    print(render_belt_view(RENDER_DIR / "z_belt_bottom_view.png"))
