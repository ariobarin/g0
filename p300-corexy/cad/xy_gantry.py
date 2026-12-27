"""P300 CoreXY - gantry: A/B motor mounts, front tensioners, rails, XY joints, X beam, belts.

DESIGN NOTES (where the SSOT coordinates collide with each other)
-----------------------------------------------------------------
The side belt runs are at |X| = 188.6 +/- 6.37 (182.2 and 195.0) on planes Z=446/456 and must pass the X
beam's Y position. No metal is machined for that: the X beam is a square-cut X_BEAM_LEN = 359 mm bar that
ends at |X| = 179.5, inside the belts, and the X rail is a stock 350 mm MGN12H. The part of the XY-joint
pocket outside the beam end is solid plastic with two slots, one per belt run, on the plane that side uses
(left = belt A, upper; right = belt B, lower). So the two joints are not exact mirror images.

A/B motor mounts: both motors hang at the same height so a tongue under the X beam reaches the two front
screws. Both mounts share one flat top at MOUNT_TOP and print on it, so the 90 N belt pull runs along the
layers. Belt B leaves its pulley on the LOWER plane, so the right mount has an open channel for it.

X homing: the printed bumper on each XY joint meets the end cap of the X carriage at |X| = X_STOP.
The first moving part to reach an idler flange is still more than 0.4 mm away at that point.

Belt topology (each belt): toolhead clamp -> XY-joint idler (belt back) -> rear motor (180 deg)
-> front idler, same side (90) -> front idler, far side (90) -> XY-joint idler (teeth) -> clamp.
"""

from __future__ import annotations

import math
from functools import lru_cache

import cadquery as cq

from hw_lib import (B, CX, CY, CZ, HEXY, HEXZ, P, PX, PY, PZ, Part, bhcs, carve, extrusion_x, fuse, gt2_wheel,
                    m5_nut_z, mgn12_rail, mgn12h_carriage, mirror_x, nema17, shcs_z)

# --------------------------------------------------------------------------- derived constants
R_PITCH = P.PULLEY_20T_PD / 2                       # belt pitch-line radius, teeth engaged
BELT_BACK = 0.376                                   # pitch line -> belt back
BELT_TEETH = 1.004                                  # pitch line -> tooth tips (GT2 total 1.38)
R_BACK = R_PITCH - 0.254 + BELT_BACK                # pitch radius when the belt BACK rides the idler
MX, MY = P.AB_MOTOR_B_XY                            # 188.6, 198.5
FX, FY = P.FRONT_IDLER_R_XY                         # 188.6, -214
X_BELT_IN, X_BELT_OUT = MX - R_PITCH, MX + R_PITCH  # 182.23 / 194.97

BELT_Y_FROM_BEAM = -39.0                            # belt pitch line along X, relative to beam centre
S1 = (X_BELT_IN - R_BACK, BELT_Y_FROM_BEAM + R_BACK)   # |X|, dY of joint idler on the motor run
S2 = (FX, BELT_Y_FROM_BEAM - R_PITCH)                  # |X|, dY of joint idler on the front run

X_RAIL_LEN = P.X_RAIL_LEN                            # 350 mm, stock
BEAM_END = P.X_BEAM_LEN / 2                          # 179.5
BEAM_ROOM = 0.65                                     # behind each beam end: the joints can close up 1.3 mm if the Y rails sit narrow

BEAM_BOT, BEAM_TOP = P.X_BEAM_CENTER_Z - P.EXT / 2, P.X_BEAM_CENTER_Z + P.EXT / 2
IDL_LO = P.BELT_LOWER_Z - P.IDLER_20T_H / 2         # 441.75
IDL_HI = P.BELT_UPPER_Z + P.IDLER_20T_H / 2         # 460.25
JOINT_TOP = IDL_HI + 0.75 + 7.0                     # 468.0
JOINT_BOT = IDL_LO - 0.75 - 10.0                    # 431.0
SHAFT_LEN = 40.0
X_BEAM_Y_MAX = 174.0                                # brief: verify here
X_STOP = 150.2                                       # |nozzle X| where the X carriage meets the printed bumper
BUMPER_X = X_STOP + P.CARR_LEN / 2                   # 172.9, bumper face
MOUNT_PLATE_T = 8.6                                  # motor plate under the belt B channel; 15.2 everywhere else
MOUNT_TOP = 449.0                                    # flat top of both motor mounts = print face
_B_TOP = P.BELT_LOWER_Z - P.BELT_W / 2 - 0.6         # 442.4, just under belt B
MOTOR_B_DROP = P.AB_MOTOR_Z_RANGE[1] - (_B_TOP - MOUNT_PLATE_T)      # 4.2
MOTOR_B_Z = tuple(z - MOTOR_B_DROP for z in P.AB_MOTOR_Z_RANGE)      # 393.8 .. 433.8
MOTOR_A_Z = MOTOR_B_Z                                # same height, so both plates pass a tongue under the X beam
TONGUE_TOP = P.FRAME_Z - 0.7                         # 439.3, under the X beam (Z 440)
FRONT_SCREW = (MY - P.NEMA17_HOLES / 2, 3.8)                           # Y of the two front motor screws, plastic under their heads
MOTOR_SEAT = 4.0                                     # plastic under the rear motor screw heads: M3x8 goes 4.0 deep of 4.5
TENSION_RANGE = (-1.9, 0.5)                          # idler slide in Y: forward (tightens) limited by the front beam


# --------------------------------------------------------------------------- printed parts (LEFT hand)
@lru_cache(maxsize=None)
def ab_motor_mount(belt_channel: bool = False) -> cq.Workplane:
    """Rear-left motor bracket. One flat top at MOUNT_TOP is the print face, everything below only gets smaller."""
    zb, z0, zt = P.FRAME_Z, MOTOR_A_Z[1], MOUNT_TOP
    xo, yo = -P.INNER_X / 2, P.INNER_Y / 2          # inner faces of the top beams (-210, 220)
    y_front = X_BEAM_Y_MAX + P.EXT / 2 + 1.2        # stay behind the X beam at Y max
    xin, yt = -163.0, FRONT_SCREW[0] - 3.0          # inboard side, front edge of the tongue
    plate = PZ([(xo + 4.7, y_front), (xin, y_front), (xin, yo + 2), (xo + .2, yo + 2), (xo + .2, 198), (xo + 4.7, 198)], z0, zt)
    side = PY([(xo + 4.8, 443.4), (xo + .2, 438.8), (xo + .2, z0), (xo + 4.8, z0)], y_front, 198.1)      # 45 deg flare below the Y carriage
    pad = PZ([(-230, 201.5), (xin, 201.5), (xin, 214), (-140, 214), (-140, 236), (-144, 240), (-226, 240), (-230, 236)], zb, zt)
    # tongue under the X beam: 2.9 mm flat ceiling, then 45 deg, so it needs no support when printed top down
    tongue = PX([(y_front + 1, TONGUE_TOP), (y_front - 2.9, TONGUE_TOP), (yt, TONGUE_TOP - (y_front - 2.9 - yt)), (yt, z0), (y_front + 1, z0)],
                xo + .2, xin)
    # cradle wall beside the motor can
    wall = PX([(yt, z0 + 1.2), (yo - .1, z0 + 1.2), (yo - .1, z0), (yo - 34.1, z0 - 34), (yt, z0 - 34)], -MX + 21.45, xin + .4)
    body = fuse(plate, side, pad, tongue, wall.intersect(B(-300, xin, 0, 300, 300, 500)))
    q = P.NEMA17_HOLES / 2
    cuts = [CZ(-MX, MY, P.NEMA17_PILOT_D / 2 + .1, z0 - 1, 470)]
    for sx in (-q, q):
        for y, seat in ((MY + q, MOTOR_SEAT), FRONT_SCREW):
            cuts += [CZ(-MX + sx, y, P.M3_CLEAR_D / 2, z0 - 1, 470), CZ(-MX + sx, y, P.M3_COUNTERBORE_D / 2, z0 + seat, 470)]
    for x, y in MOTOR_MOUNT_M5:
        cuts += [CZ(x, y, P.M5_CLEAR_D / 2, zb - 1, 470), CZ(x, y, P.M5_COUNTERBORE_D / 2 + .3, zb + 5, 470)]
    for y, z in ((188, z0 - 8), (197, z0 - 8), (206, z0 - 8), (192.5, z0 - 17)):    # motor cooling windows, 45 deg roofs
        cuts.append(PX([(y - 3.5, z), (y, z - 3.5), (y + 3.5, z), (y, z + 3.5)], -170, -160))
    if belt_channel:                                                       # both runs of belt B, open to the front and the top
        x0, x1 = -X_BELT_OUT - 2.2, -X_BELT_IN + 2.2
        cuts += [B(x0, x1, 170, MY + 7.0, z0 + MOUNT_PLATE_T, 470), B(x0, x1, MY - P.NEMA17_PILOT_D / 2 - .1, MY, z0 - 1, 470)]
    body = carve(body, *cuts)
    # keep everything out of the frame beams
    return body.cut(B(-231, xo + .05, 170, 241, 380, zb)).cut(B(-231, -130, yo - .05, 241, 380, zb)).clean()


MOTOR_MOUNT_M5 = [(-196.0, P.Y_REAR_COL), (-172.0, P.Y_REAR_COL), (P.X_LEFT_COL, 210.0), (-150.0, P.Y_REAR_COL)]
FRONT_MOUNT_M5 = [(P.X_LEFT_COL, -211.0), (-160.0, P.Y_FRONT_COL), (-143.0, P.Y_FRONT_COL)]
TB_TOP, TB_BOT = 471.0, 432.0
TB_SEAT = TB_BOT + 5.2     # roof of the shaft locknut pocket
TB_LO_PAD, TB_HI_PAD = IDL_LO - .15, IDL_HI + .15  # unloaded faces
TS_Z = 466.0
TB_FRONT = -229.9                                    # block nose: 4.0 mm of solid plastic in front of the nyloc pocket
NUT_Y = (-225.9, -220.7)                             # 5.2 mm pocket for a DIN 985 M5 nut
EAR_W = 16.0                                         # inboard ear of the idler mount


@lru_cache(maxsize=None)
def front_idler_mount() -> cq.Workplane:
    """Front-left bracket. Prints upside down on its flat top: the tension screw (90 N, Y) and the belt resultant on the
    inboard ear (90 N, X) then both load the filament loops, never the layer bond. All feet flare out at 45 degrees."""
    zb, zt, g = P.FRAME_Z, 474.0, 0.25
    yi, foot, fy = -228.0, 447.0, -222.8                                   # plate inner face, foot height, foot rear edge
    ex0, ex1 = -179.5 + g, -179.5 + g + EAR_W                              # inboard ear
    body = fuse(
        PY([(-216, zt), (-152, zt), (-134, zt - 18), (-134, zb), (-230, zb), (-230, foot + 1), (-216, foot + 15)], -240, yi),
        B(-216, -207 - g, -229, -204.6, 446, zt),                          # outboard cheek
        PY([(-216.1, zb), (-230, zb), (-230, foot + 1), (-216.1, foot + 14.9)], yi - .1, -204.6),        # its foot, 45 deg flare
        B(-216.1, -210, yi - .1, -204.6, zb, 446.1),
        B(-216.1, -207 - g, yi - .1, -221, zb, 446.1),
        PX([(yi - .1, zb), (fy, zb), (fy, foot), (yi, foot - yi + fy), (yi - .1, foot - yi + fy)], -172, -134),   # inboard foot, 45 deg flare
        B(ex0, ex1, -229, -204.6, 460.6, zt),                              # inboard ear
        PZ([(ex1 - .1, yi - .1), (ex1 + 12, yi - .1), (ex1 + 12, yi), (ex1, yi + 12), (ex1 - .1, yi + 12)], 460.6, zt),    # 45 deg root gusset
    )
    body = body.edges(cq.selectors.BoxSelector((-231, -241, 439), (-133, -239, 475))).edges("|Z").chamfer(2.0)
    body = body.union(B(-207.5, -205.25, -228.5, -204.6, 464, 468))        # guide key for the groove in the tensioner block
    # The extended locknut nose needs a deeper recess. Ramp its underside
    # back to the inner face so the inverted print has no 4.3 mm shelf.
    nose = TB_FRONT + TENSION_RANGE[0] - .5
    cuts = [PX([(nose, 460.6), (nose, 461), (yi + .1, 461), (yi + .1, 460.5 - yi + nose)],
               -207 - g, ex0),
            B(-179.5, -177.5 + g, -230, -200, 464 - g, 468 + g),
            B(-207 - g, ex0, nose, -200, 460.6, 480).cut(B(-208, -205.25, -229.5, -200, 464, 468)),   # room for the block nose
            CY(-FX, TS_Z, P.M5_CLEAR_D / 2, -245, -220), CY(-FX, TS_Z, P.M5_COUNTERBORE_D / 2 + .3, -245, -237)]
    for x, y in FRONT_MOUNT_M5:
        cuts += [CZ(x, y, P.M5_CLEAR_D / 2, zb - 1, 480), CZ(x, y, P.M5_COUNTERBORE_D / 2 + .3, 444, 480)]
    return carve(body, *cuts)


@lru_cache(maxsize=None)
def front_tensioner_block() -> cq.Workplane:
    """C-clevis for the two front idlers. Prints flat on its outboard (-X) face without supports, so the wall and both
    arms are laid down as continuous loops in the plane of the belt pull. The outboard guide is a groove (key on the mount)."""
    x0, xw, x1, yr, r = -207.0, -199.5, -179.5, -204.6, 3.0
    zb1, zt0 = IDL_LO - .55, IDL_HI + .75                                  # idler bay, 441.2 / 461.0
    body = fuse(
        B(x0, x1, TB_FRONT, yr, zt0, TB_TOP),
        B(x0, xw, -217.4, yr, TB_BOT, TB_TOP), B(x0, xw, -218.9, yr, zb1, TB_TOP),
        B(x0, x1, -217.4, yr, TB_BOT, zb1),
    )
    body = body.edges("|Z and >X").chamfer(1.6).faces(">Z").edges().chamfer(0.8)
    root = fuse(B(xw - .1, xw + r, -218.9, yr, zt0 - r, zt0 + .1).cut(CY(xw + r, zt0 - r, r, -220, -200)),
                B(xw - .1, xw + r, -217.4, yr, zb1 - .1, zb1 + r).cut(CY(xw + r, zb1 + r, r, -220, -200)))    # R3 arm roots
    body = body.union(root)
    body = fuse(body, B(x1 - .5, -177.5, -222, yr - 2, 464, 468),
                CZ(-FX, FY, 4.2, TB_HI_PAD, IDL_HI + 1), CZ(-FX, FY, 3.4, IDL_LO - .6, TB_LO_PAD))
    return carve(body,
                 B(x0 - 1, x0 + 2.0, TB_FRONT - 1, yr + 1, 463.75, 468.25),
                 CZ(-FX, FY, P.M5_CLEAR_D / 2, 400, 500),
                 HEXZ(-FX, FY, 8.2, TB_BOT - 1, TB_SEAT),
                 CY(-FX, TS_Z, P.M5_CLEAR_D / 2, TB_FRONT - 1, -216.9),  # 0.20 mm tip clearance at full tightening
                 HEXY(-FX, TS_Z, 8.2, *NUT_Y).rotate((-FX, 0, TS_Z), (-FX, 1, TS_Z), 30),
                 B(-FX - 4.1, -FX + 4.1, *NUT_Y, TS_Z, 480))


def x_homing_bumper(z0, z1) -> cq.Workplane:
    """X hard stop, left hand: solid pad in front of the X-carriage end cap, slotted for the rail end."""
    yb = P.X_RAIL_BASE_Y_OFFSET
    pad = B(-178.0, -BUMPER_X, yb - P.CARR_ASSY_H + .5, yb - 2.6, z0, z1)
    h = P.RAIL_W / 2 + .5
    return pad.cut(B(-X_RAIL_LEN / 2 - .4, -170, yb - P.RAIL_H - .5, 0, P.X_BEAM_CENTER_Z - h, P.X_BEAM_CENTER_Z + h))


def xy_joint(side: str = "left") -> cq.Workplane:
    """XY joint in left-hand coordinates; Y is relative to the X-beam centreline. side picks the plane of the belt slots."""
    s1x, s1y, s2x, s2y = -S1[0], S1[1], -S2[0], S2[1]
    zt, zb = JOINT_TOP, JOINT_BOT
    zlo, zhi = IDL_LO - .75, IDL_HI + .75                       # 441 / 461 idler bay
    nose = [(-209, -50), (-205, -54), (-185, -54), (-181, -50), (-181, -42.2), (-172, -42.2), (-168, -38.2), (-168, -24.0),
            (-174, -24.0)]
    lower = PZ(nose + [(-174, -10), (-145, -10), (-145, 8), (-160.2, 8), (-160.2, -1), (-206, -1), (-206, -24), (-209, -24)], zb, zlo)
    upper = PZ(nose + [(-174, -11), (-148, -11), (-145, -8), (-145, 7), (-148, 10), (-206, 10), (-206, -24), (-209, -24)], zhi, zt)
    upper = upper.union(B(-206, -145, -10, 10, BEAM_TOP, zhi))
    pad = B(-235, -199, -22, 22, P.Y_CARR_TOP_Z, zt, 3.0)
    body = fuse(lower, upper, pad,
                B(-206, -BEAM_END - .1, -11, 10, zlo, zt),               # solid block outside the square-cut beam end
                B(-209, -198.9, -50, -24, zb, zt), B(-206, -198.9, -24.1, -9.9, zb, zt),
                B(-193.2, -184.8, -35.6, -10.1, zb + 1, zt - 1),         # core column between the belt runs
                B(-180.6, -175.4, -23.4, -10.1, zb + 1, zt - 1))         # rail-end column
    body = body.faces(">Z").edges().chamfer(1.2)
    body = body.union(x_homing_bumper(P.X_BEAM_CENTER_Z - 14, P.X_BEAM_CENTER_Z + 14))
    body = carve(body, CZ(s1x, s1y, P.IDLER_20T_FLANGE_D / 2 + .6, zlo, zhi),
                 CZ(s2x, s2y, P.IDLER_20T_FLANGE_D / 2 + .6, zlo, zhi),
                 B(-BEAM_END - BEAM_ROOM, -140, -10.05, 10.05, BEAM_BOT - .05, BEAM_TOP + .05))
    zc = P.BELT_UPPER_Z if side == "left" else P.BELT_LOWER_Z             # the only belt that passes the beam on this side
    z1, z2 = zc - P.BELT_W / 2 - .7, zc + P.BELT_W / 2 + .7                # lower end: open at the split (right) or a 45 deg roof (left)
    tip = [(1.9, zlo), (-1.9, zlo)] if side == "right" else [(1.9, z1), (0, z1 - 1.9), (-1.9, z1)]
    belts = [PY([(x - 1.9, z2), (x + 1.9, z2)] + [(x + dx, z) for dx, z in tip], -11, 11) for x in (-X_BELT_IN, -X_BELT_OUT)]
    belts[0] = belts[0].intersect(B(-200, -BEAM_END - BEAM_ROOM - .95, -20, 20, 400, 500))     # 0.95 mm wall to the beam pocket, belt clear by 0.5
    for x, y in ((s1x, s1y), (s2x, s2y)):                                  # bearing-race washers
        body = body.union(CZ(x, y, 4.0, zlo - .1, IDL_LO - .1)).union(CZ(x, y, 4.0, IDL_HI + .1, zhi + .1))
    cuts = belts
    for x, y in ((s1x, s1y), (s2x, s2y)):
        cuts += [CZ(x, y, P.M5_CLEAR_D / 2, 400, 500), HEXZ(x, y, 8.2, zb - 1, zb + 5.2)]
    for sx in (-10, 10):
        for sy in (-10, 10):
            cuts += [CZ(P.X_LEFT_COL + sx, sy, P.M3_CLEAR_D / 2, 440, 500),
                     CZ(P.X_LEFT_COL + sx, sy, P.M3_COUNTERBORE_D / 2, P.Y_CARR_TOP_Z + 5, 500)]
    for x in (-168.0, -153.0):
        cuts += [CZ(x, 0, P.M5_CLEAR_D / 2, 455, 500), CZ(x, 0, P.M5_COUNTERBORE_D / 2 + .3, zt - 3, 500)]
    cuts += [CZ(-152.5, 0, P.M5_CLEAR_D / 2, 400, 445), CZ(-152.5, 0, P.M5_COUNTERBORE_D / 2 + .3, 400, zb + 5.5)]
    cuts.append(CZ(P.X_LEFT_COL, 0, 5.5, 440, 500))                        # weight / rail-screw access
    return carve(body, *cuts)


# --------------------------------------------------------------------------- belts
JOINT_M3 = [(-204.0, -30.0), (-189.0, -18.0)]            # lower plate to upper body, M3x12 from below into inserts
JOINT_DOWEL = [(-204.0, -44.0), (-189.0, -5.5)]          # 4 x 10 mm steel pins across the split
DOWEL_L = 10.0


@lru_cache(maxsize=None)
def xy_joint_parts(side: str = "left") -> tuple[cq.Workplane, cq.Workplane]:
    """(upper body, lower plate) split at the floor of the idler bay, so both print flat without supports."""
    full, z = xy_joint(side), IDL_LO - .75
    for x, y in JOINT_M3:
        full = full.cut(CZ(x, y, P.M3_CLEAR_D / 2, 400, z)).cut(CZ(x, y, P.M3_COUNTERBORE_D / 2, 400, JOINT_BOT + 3.5))\
            .cut(CZ(x, y, P.M3_INSERT_D / 2, z, z + 6.5))
    for x, y in JOINT_DOWEL:                                    # press fit in the plate, slide fit in the body
        full = full.cut(CZ(x, y, 2.0, z - DOWEL_L / 2, z)).cut(CZ(x, y, 2.05, z, z + DOWEL_L / 2 + .3))
    upper, *pads = sorted(full.intersect(B(-300, 0, -100, 100, z, 500)).solids().vals(), key=lambda q: -q.Volume())
    upper = cq.Workplane(obj=upper)
    lower = full.intersect(B(-300, 0, -100, 100, 400, z))
    for q in pads:                                              # the two lower bearing-race pads stay on the plate
        lower = lower.union(cq.Workplane(obj=q))
    return upper.clean(), lower.clean()


def _belt_path(nx: float, xb: float, clamp_u: float, clamp_v: float, turn_r: float):
    """Belt A pitch line, left clamp -> right clamp. Items: ('L',p0,p1) / ('A',c,r,a0,a1)."""
    yb = xb + BELT_Y_FROM_BEAM
    s1 = (-S1[0], xb + S1[1])
    s2 = (S2[0], xb + S2[1])
    r, rb, t = R_PITCH, R_BACK, turn_r
    xl, xr = nx - clamp_u, nx + clamp_u
    yt = xb + P.NOZZLE_OFFSET_Y_FROM_BEAM + clamp_v
    pi = math.pi
    return [("L", (xl, yt), (xl, yb - t)), ("A", (xl - t, yb - t), t, 0, pi / 2),
            ("L", (xl - t, yb), (s1[0], yb)), ("A", s1, rb, -pi / 2, -pi),
            ("L", (-X_BELT_IN, s1[1]), (-X_BELT_IN, MY)), ("A", (-MX, MY), r, 0, pi),
            ("L", (-X_BELT_OUT, MY), (-X_BELT_OUT, FY)), ("A", (-FX, FY), r, pi, 1.5 * pi),
            ("L", (-FX, FY - r), (FX, FY - r)), ("A", (FX, FY), r, -pi / 2, 0),
            ("L", (X_BELT_OUT, FY), (X_BELT_OUT, s2[1])), ("A", s2, r, 0, pi / 2),
            ("L", (s2[0], yb), (xr + t, yb)), ("A", (xr + t, yb - t), t, pi / 2, pi),
            ("L", (xr, yb - t), (xr, yt))]


def _path_len(path) -> float:
    return sum(math.dist(s[1], s[2]) if s[0] == "L" else s[2] * abs(s[4] - s[3]) for s in path)


# Toolhead clamp interface - toolhead.py imports these so slots and belts cannot drift apart
CLAMP_U = 17.0       # |X| of the clamped belt leg from the nozzle
CLAMP_V = -11.8      # dY (from nozzle) of the belt tail
CLAMP_TURN_R = 4.0   # pitch radius of the 90 deg wrap round the clamp nose


def belt_solid(nx: float, xb: float, which: str) -> cq.Workplane:
    path = _belt_path(nx if which == "A" else -nx, xb, CLAMP_U, CLAMP_V, CLAMP_TURN_R)

    def side(off):                                     # off > 0 = left of travel (tooth side)
        edges = []
        for s in path:
            if s[0] == "L":
                (x0, y0), (x1, y1) = s[1], s[2]
                d = math.dist(s[1], s[2])
                n = (-(y1 - y0) / d * off, (x1 - x0) / d * off)
                edges.append(("L", (x0 + n[0], y0 + n[1]), (x1 + n[0], y1 + n[1])))
            else:
                _, c, r, a0, a1 = s
                rr = r - off if a1 > a0 else r + off
                pt = lambda a: (c[0] + rr * math.cos(a), c[1] + rr * math.sin(a))  # noqa: E731
                edges.append(("A", pt(a0), pt((a0 + a1) / 2), pt(a1)))
        return edges

    lft, rgt = side(BELT_TEETH), side(-BELT_BACK)
    w = cq.Workplane("XY").moveTo(*lft[0][1])
    for e in lft:
        w = w.lineTo(*e[2]) if e[0] == "L" else w.threePointArc(e[2], e[3])
    w = w.lineTo(*(rgt[-1][-1]))
    for e in reversed(rgt):
        w = w.lineTo(*e[1]) if e[0] == "L" else w.threePointArc(e[2], e[1])
    b = w.close().extrude(P.BELT_W)
    z = P.BELT_UPPER_Z if which == "A" else P.BELT_LOWER_Z
    if which == "B":
        b = mirror_x(b)
    return b.translate((0, 0, z - P.BELT_W / 2))


def belt_length(nx=P.NOMINAL_NOZZLE_X, xb=P.NOMINAL_X_BEAM_Y) -> float:
    return _path_len(_belt_path(nx, xb, CLAMP_U, CLAMP_V, CLAMP_TURN_R))


def x_beam(xb: float) -> cq.Workplane:
    """Square-cut bar, no machining."""
    return extrusion_x(-BEAM_END, BEAM_END, xb, P.X_BEAM_CENTER_Z)


# --------------------------------------------------------------------------- assembly
def build_xy_gantry(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NOMINAL_NOZZLE_Y) -> list[Part]:
    xb = nozzle_y - P.NOZZLE_OFFSET_Y_FROM_BEAM
    parts: list[Part] = []
    add = lambda n, w, c, pr=False: parts.append((n, w, c, pr))  # noqa: E731
    M5L = SHAFT_LEN

    # --- motors, pulleys, mounts
    add("ab_motor_mount_left", ab_motor_mount(), "printed_dark", True)
    add("ab_motor_mount_right", mirror_x(ab_motor_mount(belt_channel=True)), "printed_dark", True)
    for tag, (x, y), z, hub, mz in (("a", P.AB_MOTOR_A_XY, P.BELT_UPPER_Z, "down", MOTOR_A_Z),
                                    ("b", P.AB_MOTOR_B_XY, P.BELT_LOWER_Z, "up", MOTOR_B_Z)):
        parts += nema17(x, y, *mz, prefix=f"motor_{tag}")
        add(f"drive_pulley_{tag}", gt2_wheel(x, y, z, P.PULLEY_20T_FLANGE_D, P.NEMA17_SHAFT_D, hub), "steel")
        s = math.copysign(1, x)
        seat = mz[1] + MOTOR_SEAT
        q = P.NEMA17_HOLES / 2
        for i, dx in enumerate((-q, q)):                 # 0, 1 rear; 2, 3 front, under the X beam
            add(f"m3_motor_{tag}_{i}", bhcs("-Z", x + dx, y + q, seat, 3, 8), "steel")
            add(f"m3_motor_{tag}_{i + 2}", bhcs("-Z", x + dx, FRONT_SCREW[0], mz[1] + FRONT_SCREW[1], 3, 8), "steel")
        for i, (mx, my) in enumerate(MOTOR_MOUNT_M5):
            add(f"m5_motor_mount_{tag}_{i}", bhcs("-Z", -s * mx, my, P.FRAME_Z + 5, 5, 10), "steel")

    # --- front idler mounts + tensioners
    fm, tb = front_idler_mount(), front_tensioner_block()
    for tag, s in (("left", -1), ("right", 1)):
        add(f"front_idler_mount_{tag}", fm if s < 0 else mirror_x(fm), "printed_dark", True)
        add(f"front_tensioner_block_{tag}", tb if s < 0 else mirror_x(tb), "printed_accent", True)
        for z, pl in ((P.BELT_UPPER_Z, "upper"), (P.BELT_LOWER_Z, "lower")):
            add(f"front_idler_{tag}_{pl}", gt2_wheel(s * FX, FY, z, P.IDLER_20T_FLANGE_D, 5.0), "steel")
        gap0, gap1 = IDL_LO + P.IDLER_20T_H, IDL_HI - P.IDLER_20T_H
        add(f"front_spacer_{tag}", CZ(s * FX, FY, 4, gap0, gap1).cut(CZ(s * FX, FY, 2.55, 440, 470)), "steel")
        add(f"front_shaft_{tag}", shcs_z(s * FX, FY, 5, TB_TOP, M5L), "steel")
        shaft_nut = m5_nut_z(s * FX, FY, TB_BOT)
        add(f"front_shaft_nut_{tag}", shaft_nut.translate((0, 0, TB_SEAT - shaft_nut.val().BoundingBox().zmax)), "steel")
        nut = m5_nut_z(0, 0, 0).rotate((0, 0, 0), (0, 0, 1), 30).rotate((0, 0, 0), (1, 0, 0), -90)
        add(f"front_tensioner_nut_{tag}", nut.translate((s * FX, NUT_Y[0], TS_Z)), "steel")
        add(f"tension_screw_{tag}", bhcs("+Y", s * FX, -237, TS_Z, 5, 18), "red_accent")
        for i, (mx, my) in enumerate(FRONT_MOUNT_M5):
            add(f"m5_front_mount_{tag}_{i}", bhcs("-Z", -s * mx, my, 444, 5, 8), "steel")

    # --- Y rails and carriages
    yr = mgn12_rail(P.RAIL_LEN).rotate((0, 0, 0), (0, 0, 1), 90)
    yc = mgn12h_carriage().rotate((0, 0, 0), (0, 0, 1), 90)
    for tag, x in zip(("left", "right"), P.Y_RAIL_X):
        add(f"y_rail_{tag}", yr.translate((x, P.Y_RAIL_Y_CENTER, P.Y_RAIL_BASE_Z)), "steel")
        add(f"y_carriage_{tag}", yc.translate((x, xb, P.Y_RAIL_BASE_Z)), "rail_block")

    # --- XY joints
    for tag, s in (("left", -1), ("right", 1)):
        jl, jp = xy_joint_parts(tag)
        j = jl if s < 0 else mirror_x(jl)
        add(f"xy_joint_{tag}", j.translate((0, xb, 0)), "printed_dark", True)
        add(f"xy_joint_plate_{tag}", (jp if s < 0 else mirror_x(jp)).translate((0, xb, 0)), "printed_dark", True)
        for i, (mx, my) in enumerate(JOINT_M3):
            add(f"m3_joint_plate_{tag}_{i}", bhcs("+Z", -s * mx, xb + my, JOINT_BOT + 3.5, 3, 12), "steel")
        for i, (mx, my) in enumerate(JOINT_DOWEL):
            zs = IDL_LO - .75
            add(f"dowel_4x10_joint_{tag}_{i}", CZ(-s * mx, xb + my, 2.0, zs - DOWEL_L / 2, zs + DOWEL_L / 2).edges().chamfer(.4), "steel")
        z1, z2 = (P.BELT_UPPER_Z, P.BELT_LOWER_Z) if s < 0 else (P.BELT_LOWER_Z, P.BELT_UPPER_Z)
        for k, (sx, sy), z in ((1, S1, z1), (2, S2, z2)):
            x, y = s * sx, xb + sy
            pl = "upper" if z == P.BELT_UPPER_Z else "lower"
            add(f"xy_idler_{tag}_{pl}", gt2_wheel(x, y, z, P.IDLER_20T_FLANGE_D, 5.0), "steel")
            a, b = (IDL_LO, z - P.IDLER_20T_H / 2) if pl == "upper" else (z + P.IDLER_20T_H / 2, IDL_HI)
            add(f"xy_spacer_{tag}_{pl}", CZ(x, y, 4, a, b).cut(CZ(x, y, 2.55, 400, 500)), "steel")
            add(f"xy_shaft_{tag}_{k}", shcs_z(x, y, 5, JOINT_TOP, M5L), "steel")
            add(f"xy_shaft_nut_{tag}_{k}", m5_nut_z(x, y, JOINT_BOT), "steel")
        for i, mx in enumerate((168.0, 153.0)):
            add(f"m5_joint_top_{tag}_{i}", bhcs("-Z", s * mx, xb, JOINT_TOP - 3, 5, 10), "steel")
        add(f"m5_joint_bottom_{tag}", bhcs("+Z", s * 152.5, xb, JOINT_BOT + 5.5, 5, 8), "steel")
        for i, (dx, dy) in enumerate(((-10, -10), (10, -10), (10, 10), (-10, 10))):
            add(f"m3_y_carriage_{tag}_{i}", bhcs("-Z", s * -P.X_LEFT_COL + dx, xb + dy, P.Y_CARR_TOP_Z + 5, 3, 8), "steel")

    # --- X beam, rail, carriage
    add("x_beam_2020", x_beam(xb), "extrusion")
    front = lambda w: w.rotate((0, 0, 0), (1, 0, 0), 90)  # noqa: E731   local +Z -> -Y
    ybase = xb + P.X_RAIL_BASE_Y_OFFSET
    add("x_rail", front(mgn12_rail(X_RAIL_LEN)).translate((0, ybase, P.X_BEAM_CENTER_Z)), "steel")
    add("x_carriage", front(mgn12h_carriage()).translate((nozzle_x, ybase, P.X_BEAM_CENTER_Z)), "rail_block")

    # --- belts
    add("belt_a_upper", belt_solid(nozzle_x, xb, "A"), "belt")
    add("belt_b_lower", belt_solid(nozzle_x, xb, "B"), "belt")
    return parts


if __name__ == "__main__":
    from export_xy_toolhead import export_gantry
    export_gantry()
