"""P300 CoreXY - direct-drive toolhead.

All geometry is written in nozzle-relative coordinates (u, w) = (X - nozzle_x, Y - nozzle_y) with
absolute Z, then translated. Fixed-to-frame items (Klicky dock + parked probe) are listed in
STATIC_PARTS and do not move with the nozzle.

Useful planes: X-carriage face w = +18, beam centre w = +41, belt pitch line w = +2.
The toolhead is waisted to |u| <= 16.5 beside the XY-joint inner idlers and to |u| <= 29.5 beside
the outer ones, which is what lets the nozzle reach the full +/-150 mm in X.
"""

from __future__ import annotations

import math
from functools import lru_cache

import cadquery as cq

from hw_lib import B, CX, CY, CZ, HEXY, P, PX, PY, PZ, TEAR, Part, bhcs, carve, fuse, mirror_x
from xy_gantry import BELT_BACK, BELT_TEETH, BELT_Y_FROM_BEAM, CLAMP_TURN_R, CLAMP_U, S1, X_STOP

NZ = P.NOZZLE_Z
BEAM_W = -P.NOZZLE_OFFSET_Y_FROM_BEAM                 # +41
CARR_W = BEAM_W + P.X_CARR_FRONT_Y_OFFSET             # +18 carriage mounting face
BELT_WLINE = BEAM_W + BELT_Y_FROM_BEAM                # +2
HE_TOP = NZ + P.HOTEND_LEN                            # 489.3
DECK = HE_TOP + 5.0                                   # 494.3 top of backplate deck
FAN_Z = 470.0
FAN_REAR = -12.2                                      # fan seat on the backplate
DUCT_BOT = NZ + 2.0                                   # 429.0
FRONT = -P.TH_FRONT_FROM_NOZZLE                       # -25
HALF = P.TH_HALF_W_X                                  # 32
WAIST = 16.5
MAG_R, MAG_H = 3.1, 3.1                               # pocket for 6 x 3 magnets

# HGX-Lite two-stage reduction 10:44 / 17:37 at module 0.5
_STAGES = P.SPECS["extruder_gears"]["gear_ratio"]
MOD = P.SPECS["nema14"]["pinion_module"]
CD1 = (_STAGES[0][0] + _STAGES[0][1]) * MOD / 2       # 13.5
CD2 = (_STAGES[1][0] + _STAGES[1][1]) * MOD / 2       # 13.5
# HGX-Lite gear set, from the vendor drawing and published CAD of the same kit. MEASURE THE KIT BEFORE PRINTING.
# Both filament gears are one rigid unit: steel hob (8.5 mm effective radius) pegged to a black 37T spur. The two 37T spurs mesh.
# Each unit turns on a needle bearing on a fixed 3 x 16 mm pin. The 44T/17T compound has its own shaft in two MR63ZZ.
DRIVE_PD, HOB_OD, GROOVE_R = 17.0, 18.0, 1.0
GEAR_CD = 18.66                                       # distance between the two filament-gear pins
HOB_W = (-1.4, 2.5)                                   # filament groove at w = 0
SPUR_W = (2.5, 7.6)                                   # the integral 37T
SPUR_OD = (_STAGES[1][0] + 2) * MOD                   # 19.5
SHAFT_D, PIN_L, PIVOT_L = 3.0, 16.0, 24.0             # kit pins: 2 x 16 mm, 1 x 24 mm
NEEDLE = (3.0, 5.0, 8.0)
PEG_D, PEG_R = 2.8, 6.3                               # two pegs couple hob and spur
MR63 = (3.0, 6.0, 2.5)                                # MR63ZZ, one at each end of the compound shaft
GEAR_Z = 513.0
DRV = (GEAR_CD / 2, GEAR_Z)                           # drive-gear pin (u, z)
IDL = (-GEAR_CD / 2, GEAR_Z)                          # idler-gear pin, in the tension lever
PIN_W0 = -5.4                                         # front end of both 16 mm pins
CMP = (6.3, DRV[1] + math.sqrt(CD2 ** 2 - (DRV[0] - 6.3) ** 2))      # compound-gear shaft
CMP_W = (3.3, 13.2, 16.2)                             # 17T front, 44T front, 44T rear; 2.5 mm shaft stubs at both ends
_MA = math.radians(25.0)
MOT = (CMP[0] - CD1 * math.cos(_MA), CMP[1] - CD1 * math.sin(_MA))   # motor shaft
EAR_A = math.radians(76.0)                            # ear line from +u: both ears clear the 44T bay, so both get an insert
_EU, _EZ = (P.NEMA14_HOLE_PITCH / 2 * f(EAR_A) for f in (math.cos, math.sin))
MOTOR_EARS = [(MOT[0] - _EU, MOT[1] - _EZ), (MOT[0] + _EU, MOT[1] + _EZ)]     # (-11.2, 499.2), (-0.6, 541.7)
GEARBOX_SCREWS = [*MOTOR_EARS, (15.0, 498.0)]         # both ear screws also clamp the gearbox
BODY_REAR = 15.4                                      # open rear face: every gear, pin and bearing goes in through it
PLATE_REAR = 19.0
BODY_TOP = 541.0
BODY_R = 19.2                                         # right face of the extruder = print face
EXTR_SEAT = 536.0                                     # M3x45 heads sit 5 mm below the top
TS = (-0.7, 527.5)                                    # tension thumbscrew axis (w, z)
BL = (19.5, 34.5, -20.2, 30.8, 477.0, 528.0)          # 5015 bounds u0,u1,w0,w1,z0,z1. 0.42 mm clear of the 37T gear
BL_HOLES = [(25.3, 482.2), (-14.7, 522.6)]            # (w, z), nominal positions
COLLET_R = 4.15                                       # ECAS04 embedded fitting, pressed into an 8.3 mm hole
EXTR_FRONT = [(12.4, -8.0), (-12.4, -8.0)]            # M3x45 from the top
EXTR_REAR = [(13.0, 7.2), (-13.2, 7.2)]               # M3x8 on the bay floor, driven through the empty bays before the gears go in
EXTR_SCREWS = EXTR_FRONT + EXTR_REAR
BAY_FLOOR = 497.0                                     # floor of the lever bay
REAR_SEAT = 496.3                                     # head seat of the M3x8, 2.0 mm of plastic below
HE_SCREWS = [(-7.5, 0.0), (7.5, 0.0)]                 # M2.5, the TZ-V6 is tapped M2.5 x 3.5 deep
HE_DECK = 2.6                                         # printed deck between heatsink and washer
HE_WASHER = 0.5
HE_THREAD = 3.5
HE_POCKET = 1.3                                       # head room cut into the underside of the extruder body
DUCT_SCREWS = [(-24.0, -6.8), (24.0, -6.8)]
COWL_MAGNETS = [(-6.0, 521.0), (6.0, 521.0), (-24.0, 450.0)]
KLICKY_W = 24.4                                       # probe centre line, under the X carriage
KL_Z = 432.4                                          # mating plane of the magnetic probe
KL_MAG_U = (-9.0, 0.0, 9.0)
PIVOT = (-6.3, 500.9)                                 # tension-lever pivot (u, z): the 24 mm pin, pushed in from the rear
TIE_BAR = (-16.4, -9.4, 34.0)                         # umbilical tie post on the backplate: u0, u1, rear end (w)
TIE_W = (22.5, 30.0)                                  # its two cable-tie notches

# Dock sits behind the bed plate (rear edge Y=128) on an arm from the rear top beam, left of centre
DOCK_X, DOCK_Y = -118.0, 156.0

STATIC_PARTS = ("klicky_dock", "klicky_probe_body", "klicky_probe_magnet_0", "klicky_probe_magnet_1",
                "klicky_probe_magnet_2", "klicky_d2f_switch", "klicky_d2f_lever", "klicky_probe_screw_0", "klicky_probe_screw_1", "m5_dock_0", "m5_dock_1")


# --------------------------------------------------------------------------- backplate
def backplate() -> cq.Workplane:
    """Carriage plate + GT2 belt clamps + hotend tunnel + fan seat, one print."""
    front = FAN_REAR
    core = fuse(
        B(-WAIST, WAIST, front, CARR_W, 436.0, 463.5),
        B(-15.2, 15.2, front, CARR_W, 463.4, 477.0),
        B(-WAIST, 16.4, front, CARR_W, 476.9, DECK),
    )
    core = core.edges("|Z and >Y").chamfer(1.0)
    slot_out = CLAMP_U + BELT_TEETH + 0.12                             # block-side wall of the belt slot
    blocks = []
    for s in (-1, 1):
        k = PZ([(s * 15, -12), (s * 27, -12), (s * 29, -10), (s * 29, BELT_WLINE - 3.6), (s * 15, BELT_WLINE - 3.6)], 436.0, 463.5)
        # 45 deg top: printed upside down, the block grows out of the core
        blocks.append(k.cut(PY([(s * 17.9, 463.6), (s * 30, 451.5), (s * 30, 463.6)], -13, 5)))
    arm = PX([(12, 474), (29.4, 474), (29.4, 484.0), (19.2, 494.2), (12, 494.2)], 10.5, BODY_R)      # lower 5015 lug, 45 deg top
    t0, t1, tw = TIE_BAR
    post = PX([(12, 474), (tw, 474), (tw, 494.2 - tw + 18), (18, 494.2), (12, 494.2)], t0, t1)    # umbilical tie post, 45 deg top
    for w in TIE_W:                                                    # cable-tie notches, 1.2 mm deep
        top = lambda v: 494.2 - v + 18 - 1.2  # noqa: E731               core surface, 1.2 mm under the 45 deg top
        ring = B(t0 - 1, t1 + 1, w - 2.2, w + 2.2, 470, 500).cut(
            PX([(w - 3, 475.2), (w + 3, 475.2), (w + 3, top(w + 3)), (w - 3, top(w - 3))], t0 + 1.2, t1 - 1.2))
        post = post.cut(ring).cut(B(t0 - 1, t1 + 1, w + 2.1, w + 3.6, top(w + 2.2), 500))      # the land behind starts on solid
    shoulder = PY([(-15.1, 466.4), (15.1, 466.4), (16.9, 464.6), (16.9, 463.5), (-16.9, 463.5), (-16.9, 464.6)], -9.0, CARR_W - 1)   # 45 deg step in the waist
    body = fuse(core, *blocks, arm, post, shoulder)
    cuts = [
        CZ(0, 0, 11.7, 400, HE_TOP),                                   # hotend tunnel
        CY(0, FAN_Z, 13.8, front - 1, -4.5),                           # 3010 throat
        # below it the front skin starts as one 45 deg roof that spans both upper carriage-bolt bores
        PY([(-10, 460), (10, 460), (10, 455.62), (0, 445.62), (-10, 455.62)], front - 1, -4.5),
        CZ(0, 0, 2.15, 480, 500),                                      # filament / PTFE
    ]
    for u, w in HE_SCREWS:
        cuts += [CZ(u, w, P.M3_CLEAR_D / 2, 480, 500), CZ(u, w, P.M3_COUNTERBORE_D / 2, HE_TOP + HE_DECK, 500)]
    for z in (466.8, 473.6, 480.4):                                    # exhaust louvres: diamonds, so every roof is 45 deg
        d = 2.9
        cuts += [PY([(u - d, z), (u, z - d), (u + d, z), (u, z + d)], 5, 30) for u in (-6.4, 0, 6.4)]
        cuts += [PX([(w - d, z), (w, z - d), (w + d, z), (w, z + d)], -30, 30) for w in (-0.6, 5.8)]
    for u in (-P.CARR_BOLT_X / 2, P.CARR_BOLT_X / 2):                  # carriage bolts, driven from the front
        for z in (P.X_BEAM_CENTER_Z - P.CARR_BOLT_Y / 2, P.X_BEAM_CENTER_Z + P.CARR_BOLT_Y / 2):
            cuts += [CY(u, z, P.M3_CLEAR_D / 2, 0, 30), TEAR("Y", u, z, P.M3_COUNTERBORE_D / 2, -20, CARR_W - 5, "-Z") if z > P.X_BEAM_CENTER_Z
                     else CY(u, z, P.M3_COUNTERBORE_D / 2, -20, CARR_W - 5)]
    for u in (-12.0, 12.0):                                            # fan screws, self-tapping
        cuts.append(CY(u, FAN_Z + 12, 1.05, front - 1, -5.0))
    for u, w in EXTR_SCREWS:
        cuts.append(CZ(u, w, P.M3_INSERT_D / 2, DECK - (4.6 if (u, w) in EXTR_FRONT else 6.4), DECK + 1))
    for u in (-4.2, 4.2):                                              # Klicky mount inserts
        cuts.append(CZ(u, 14.6, P.M3_INSERT_D / 2, 430, 440.5))
    for u, w in DUCT_SCREWS:
        cuts.append(CZ(u, w, P.M3_INSERT_D / 2, 430, 441.4))
    cuts.append(CX(*BL_HOLES[0], P.M3_INSERT_D / 2, 14.2, 20))
    cuts.append(CY(*COWL_MAGNETS[2], MAG_R, -13, -12.0 + MAG_H))
    # belt slots: straight entry on the pitch line, 90 deg wrap, toothed leg running forward
    t = CLAMP_TURN_R
    for zc in (P.BELT_LOWER_Z, P.BELT_UPPER_Z):
        z0, z1 = zc - P.BELT_W / 2 - 0.25, zc + P.BELT_W / 2 + 0.25
        for s in (-1, 1):
            leg = B(*sorted((s * (CLAMP_U - BELT_BACK - 0.15), s * slot_out)), -13, BELT_WLINE - t, z0, z1)
            cx, cy = s * (CLAMP_U + t), BELT_WLINE - t
            ring = CZ(cx, cy, t + BELT_BACK + 0.15, z0, z1).cut(CZ(cx, cy, t - BELT_TEETH - 0.12, z0 - 1, z1 + 1))
            quad = B(*sorted((cx, cx - s * 6)), cy, cy + 6, z0, z1)
            entry = B(*sorted((cx, s * 40)), BELT_WLINE - BELT_TEETH - .12, BELT_WLINE + BELT_BACK + .15, z0, z1)
            cuts += [leg, ring.intersect(quad), entry]
    # Keep the clamp roots intact. Relieve only the flange envelope at
    # each carriage stop, including 0.6 mm nominal radial clearance.
    for s in (-1, 1):
        cuts.append(CZ(s * (S1[0] - X_STOP), S1[1] - P.NOZZLE_OFFSET_Y_FROM_BEAM,
                       P.IDLER_20T_FLANGE_D / 2 + .6, 435, 464))
    body = carve(body, *cuts)
    # GT2 mating ridges on the block side of each slot (2 mm pitch, sit between the belt teeth)
    for zc in (P.BELT_LOWER_Z, P.BELT_UPPER_Z):
        for s in (-1, 1):
            for k in range(5):
                body = body.union(CZ(s * (slot_out + 0.05), -10.9 + k * P.BELT_PITCH, 0.55, zc - 3.4, zc + 3.4))
    return body.clean()


# --------------------------------------------------------------------------- extruder
def _ears(r, w0, w1):
    return fuse(*[CY(u, z, r, w0, w1) for u, z in MOTOR_EARS])


def extruder_body() -> cq.Workplane:
    """Gearbox round the two filament gears. Every bay opens to the rear (motor-plate) face, the lever bay also to the left.
    Prints flat on its right (+X) face without support."""
    r1 = _STAGES[0][0] * MOD / 2 + MOD + 0.5            # 44T tip radius + clearance
    r3 = _STAGES[1][1] * MOD / 2 + MOD + 0.5            # 17T tip radius + clearance
    ws = SPUR_W[0] - 0.3                                # step between hob bay and 37T bay
    lw0, lw1 = LEVER_W[0] - 0.3, LEVER_W[1] + 0.5
    w0 = HOB_W[0] - 0.3
    cb0 = CMP_W[0] - MR63[2] - 0.1                      # floor of the front bearing pocket
    outline = [(-17, DECK), (BODY_R, DECK), (BODY_R, BODY_TOP), (-15.5, BODY_TOP), (-17, BODY_TOP - 1.5)]
    fu, fz = MOTOR_EARS[1]
    k = 4.2 * math.sqrt(0.5)
    body = PY(outline, -12.0, BODY_REAR).edges("<Y").chamfer(0.8)
    body = fuse(body, CY(fu, fz, 4.2, 9.4, BODY_REAR),
                PY([(fu, BODY_TOP - 1), (fu + k + fz + k - BODY_TOP + 1, BODY_TOP - 1), (fu + k, fz + k), (fu, fz + k)], 9.4, BODY_REAR),   # 45 deg under the ear
                B(12.7, BODY_R, -18.9, -11.0, 517.5, 527.7, 1.0, "|X"))   # blower arm
    near = [CMP[i] + 3.15 * (DRV[i] - CMP[i]) / CD2 for i in (0, 1)]
    ru, rw = EXTR_REAR[0]
    lu, lw = EXTR_REAR[1]
    cuts = [
        CY(*DRV, HOB_OD / 2 + 0.5, w0, ws + .01), CY(*DRV, SPUR_OD / 2 + 0.5, ws, BODY_REAR + 1),   # drive gear: straight in from the rear
        B(16.0, 25, w0, BODY_REAR + 1, GEAR_Z - 5.0, GEAR_Z + 5.0),   # no thin skin beside the gear
        CY(*IDL, HOB_OD / 2 + 0.5, lw0, lw1), CY(*IDL, SPUR_OD / 2 + 0.5, ws, lw1),
        B(-30, -3.8, lw0, lw1, BAY_FLOOR, GEAR_Z + SPUR_OD / 2 + 0.9),   # lever bay, open to the left
        B(-30, -3.3, lw0, lw1, BAY_FLOOR, 505.8),
        B(-30, -9.6, lw0, lw1, BAY_FLOOR, 555),                       # lever slot, open to the top
        B(-3.0, 3.0, w0, lw1, GEAR_Z - 6.8, GEAR_Z + 6.8),            # trims the thin tips of the filament guides
        CZ(0, 0, 1.15, 480, 545), CZ(0, 0, 2.1, 480, GEAR_Z - 8.0),   # filament, PTFE stub to hotend
        CZ(0, 0, 2.1, GEAR_Z + 9.5, 545), CZ(0, 0, COLLET_R, BODY_TOP - 6, 555),  # reverse-Bowden PTFE + collet
        CY(*DRV, SHAFT_D / 2 + .05, PIN_W0 - .2, w0 + 1),             # front end of the drive pin
        CY(*CMP, MR63[1] / 2 + .05, cb0, 3.1), CY(*near, 1.6, ws, 3.0),      # front MR63ZZ of the compound; no sliver toward the 37T bay
        CY(*CMP, r3, 3.0, 13.0), CY(*CMP, r1, CMP_W[1] - 0.3, BODY_REAR + 1),   # compound gear bays
        # between the 17T and 37T bays: the left cusp becomes a 45 deg slope off the front wall, the right one is blunted
        PZ([(3.6, 3.0), (6.3, 3.0), (6.3, 13.0), (-6.4, 13.0)], GEAR_Z + 4, CMP[1] + r3),
        B(8.0, 11.9, 3.0, 13.0, CMP[1] - 5.2, CMP[1]),
        PY([(2.1, GEAR_Z - 7.3), (-14.0, GEAR_Z + 8.8), (-14.0, CMP[1]), (3.0, CMP[1]), (3.0, GEAR_Z - 7.3)], lw1 - .1, BODY_REAR + 1),   # rear wall: 45 deg edge from the gear bay up, behind the lever
        B(-17.5, -9.6, -8.0, lw0 + .1, EXTR_SEAT, 555),         # head pocket of the front left screw opens into the lever slot
        CY(*MOT, 4.0, CMP_W[1] - 0.4, BODY_REAR + 1),                 # motor pinion
        B(-8.6, 4.2, -13, lw0 + .1, 503.5, 516.5, 1.5, "|Y"),         # inspection window
        CX(*TS, P.M3_INSERT_D / 2, -9.7, -4.6), CX(*TS, 1.7, -9.7, -3.7),      # 1.6 mm wall to the filament bore
        CY(*PIVOT, SHAFT_D / 2 + .05, PIVOT_W0 - .1, BODY_REAR + 1),  # lever pivot pin, from the rear; the motor plate closes it
        CX(*BL_HOLES[1], P.M3_INSERT_D / 2, 14.2, 20),
        CZ(ru, rw, 3.1, REAR_SEAT, GEAR_Z - 5.0), CZ(ru, rw, 1.5, REAR_SEAT, 555), B(ru - 2.2, ru, rw - 1.5, rw + 1.5, CMP[1] - 2.2, CMP[1] + 2.2),
        CZ(lu, lw, 3.1, REAR_SEAT, BAY_FLOOR + 1),                    # rear M3x8 seats; the right one is reached down a 3 mm key channel
        *[CZ(u, w, P.M3_CLEAR_D / 2, 480, REAR_SEAT + 1) for u, w in EXTR_REAR],
        *[CZ(u, w, 3.3, DECK - 1, DECK + HE_POCKET) for u, w in HE_SCREWS],   # head room over the hotend screws
    ]
    for u, w in EXTR_FRONT:
        cuts += [TEAR("Z", u, w, P.M3_CLEAR_D / 2, 480, 545, "-X"), CZ(u, w, P.M3_COUNTERBORE_D / 2, EXTR_SEAT, 545)]
    for u, z in GEARBOX_SCREWS:
        cuts.append(CY(u, z, P.M3_INSERT_D / 2, BODY_REAR - (4.8 if (u, z) == MOTOR_EARS[0] else 4.6), BODY_REAR + 1))      # the lower ear hole opens into the lever bay
    for u, z in COWL_MAGNETS[:2]:
        cuts.append(CY(u, z, MAG_R, -13, -12.0 + MAG_H))
    return carve(body, *cuts)


def _ear_web(r, w0, w1) -> cq.Workplane:
    """Bar of half width r between the two motor ears."""
    (a0, a1), (b0, b1) = MOTOR_EARS
    du, dz = r * math.sin(EAR_A), r * math.cos(EAR_A)
    return PY([(a0 + du, a1 - dz), (b0 + du, b1 - dz), (b0 - du, b1 + dz), (a0 - du, a1 + dz)], w0, w1)


POST_W = SPUR_W[1] + 0.3                              # front face of the pin post, 0.3 mm behind the 37T


def motor_plate() -> cq.Workplane:
    """Closes the open rear of the gearbox, carries the NEMA 14, the rear MR63ZZ and the post that holds the drive pin.
    Prints with its motor face down."""
    outline = [(-17, 495.0), (BODY_R - 1, 495.0), (BODY_R, 496), (BODY_R, BODY_TOP - 1.5), (BODY_R - 1.5, BODY_TOP), (-15.5, BODY_TOP), (-17, BODY_TOP - 1.5)]
    # crescent beside the 44T: it slides past the compound gear, so the plate goes on last
    post = CY(*DRV, SPUR_OD / 2 + 0.3, POST_W, BODY_REAR + .1).cut(CY(*CMP, _STAGES[0][0] * MOD / 2 + MOD + 0.6, 0, 30)).cut(B(BODY_R - 0.2, 40, 0, 30, 490, 540))
    body = fuse(PY(outline, BODY_REAR, PLATE_REAR), CY(*MOT, 18.0, BODY_REAR, PLATE_REAR), _ears(4.2, BODY_REAR, PLATE_REAR),
                _ear_web(4.2, BODY_REAR, PLATE_REAR), post)
    cuts = [CY(*MOT, 8.2, BODY_REAR - 1, PLATE_REAR + 1), CY(*CMP, _STAGES[0][0] * MOD / 2 + MOD + 0.5, BODY_REAR - .5, CMP_W[2] + 0.4),
            CY(*CMP, MR63[1] / 2 + .05, BODY_REAR, PLATE_REAR + 1),   # the motor flange stops the bearing
            CY(*DRV, SHAFT_D / 2 + .05, 0, PIN_W0 + PIN_L + 0.2)]
    cuts += [CY(u, z, P.M3_CLEAR_D / 2, BODY_REAR - 1, PLATE_REAR + 1) for u, z in GEARBOX_SCREWS]
    return carve(body, *cuts)


LEVER_W = (-5.2, 10.2)                                 # lever width in w: ears of 3.5 and 2.3 mm beside the gear slot
IDLER_EXIT = math.radians(14.0)                        # direction in which the idler gear leaves the lever
PIVOT_W0 = -10.9                                       # front end of the 24 mm pivot pin


def tension_lever() -> cq.Workplane:
    """Fork round the idler gear unit, prints on its left (-X) face."""
    u, z = IDL
    body = PY([(-16.4, 500.6), (-14.6, 498.8), (-7.5, 497.3), (-5.2, 497.3), (-3.7, 498.8), (-3.7, 504.5), (-4.2, 505.5), (-4.2, 515.0), (-10.2, 521.0), (-10.2, 531.5),
               (-15.8, 531.5), (-16.4, 530.9)], *LEVER_W)
    ws = SPUR_W[0] - 0.3

    def exit_slot(h, w0, w1):                              # the gear unit slides out toward the filament side, IDLER_EXIT above level
        d, n = (math.cos(IDLER_EXIT), math.sin(IDLER_EXIT)), (-math.sin(IDLER_EXIT), math.cos(IDLER_EXIT))
        return PY([(u + t * d[0] + k * h * n[0], z + t * d[1] + k * h * n[1]) for t, k in ((0, -1), (22, -1), (22, 1), (0, 1))], w0, w1)

    return carve(body,
                 exit_slot(HOB_OD / 2 + 0.25, HOB_W[0] - 0.3, ws + .01), exit_slot(SPUR_OD / 2 + 0.25, ws, SPUR_W[1] + 0.3),
                 CY(u, z, HOB_OD / 2 + 0.5, HOB_W[0] - 0.3, ws + .01), CY(u, z, SPUR_OD / 2 + 0.35, ws, SPUR_W[1] + 0.3),   # gear slot, open left and right
                 CY(u, z, SHAFT_D / 2 + .05, -10, 20), CY(*PIVOT, SHAFT_D / 2 + .1, -10, 20),
                 PY([(-20, 490), (0, 490), (0, 498.2), (-7.5, 498.2), (-20, 500.0)], EXTR_REAR[1][1] - 3.3, 20),       # slides and swings over the head of the rear body screw
                 # Swept slot. The lever rotates while the installed M3 axis stays fixed.
                 CX(*TS, 1.8, -20, 0), CX(TS[0], TS[1] + 1.45, 1.8, -20, 0),
                 B(-20, 0, TS[0]-1.8, TS[0]+1.8, TS[1], TS[1]+1.45),
                 CX(*TS, 3.3, -20, -13.6))


# --------------------------------------------------------------------------- cooling
JET_AIM = NZ - 1.9                                     # both jets aim here on the nozzle axis: the last 4 mm of every passage wall points at it
JET_A = 45.0                                           # direction of both jets in plan: from the front left and the front right
JET_S, JET_W = 18.8, 7.7                               # distance from the nozzle axis to the mouth plane, half width of a mouth
JET_Z = (429.95, 433.33)                               # mouth floor and roof. The roof line passes 2 mm under the heater sock


def jet(s0: float, s1: float, side: int = 1) -> cq.Workplane:
    """Pyramid with its tip at JET_AIM through one mouth, cut from s0 to s1 away from the nozzle axis. side = +1 right, -1 left."""
    def rect(s):
        a, (z0, z1) = JET_W * s / JET_S, [JET_AIM + (z - JET_AIM) * s / JET_S for z in JET_Z]
        return cq.Wire.makePolygon([cq.Vector(x, -s, z) for x, z in ((-a, z0), (a, z0), (a, z1), (-a, z1))], close=True)
    w = cq.Workplane(obj=cq.Solid.makeLoft([rect(s0), rect(s1)], True)).rotate((0, 0, 0), (0, 0, 1), JET_A)
    return w if side > 0 else mirror_x(w)


def part_duct() -> cq.Workplane:
    """5015 -> column -> front bar -> two inward-facing outlets. Lowest point = DUCT_BOT."""
    t = 1.2
    col = (15.6, 29.4, -23.2, -12.4)                                   # column section u0,u1,w0,w1
    spig = (BL[0], BL[1], BL[2], BL[2] + 19.4)                         # blower outlet; 44 deg flare at the back

    def loft(d):
        a, b = [(s[0] + d, s[1] - d, s[2] + d, s[3] - d) for s in (col, spig)]
        ca, cb = [((s[0] + s[1]) / 2, (s[2] + s[3]) / 2) for s in (a, b)]
        return (cq.Workplane("XY").workplane(offset=464).center(*ca).rect(a[1] - a[0], a[3] - a[2])
                .workplane(offset=BL[4] - 464).center(cb[0] - ca[0], cb[1] - ca[1])
                .rect(b[1] - b[0], b[3] - b[2]).loft(ruled=True, combine=True))

    # bar profile (w, z) with a swept chin; arms run back underneath the belt blocks
    bar = PX([(-24.4, 433.5), (-20.5, DUCT_BOT), (-12.6, DUCT_BOT), (-12.6, 443.2), (-17.9, 448.5), (-23.2, 443.2), (-24.4, 442)], -29.4, 29.4)
    arm = PZ([(JET_S * math.sqrt(2) - 13, -13), (29.0, -13), (29.0, -3.6), (27.0, -1.9), (21.0, -1.9), (19.6, -3.3), (19.6, 19.6 - JET_S * math.sqrt(2))], DUCT_BOT, 435.9)
    outer = fuse(loft(0), B(col[0], col[1], col[2], col[3], 443, 464.05), bar, arm, mirror_x(arm))
    for s in (-1, 1):                                                  # chamfered bar ends
        outer = outer.cut(PZ([(s * 29.5, -25), (s * 25.0, -25), (s * 29.5, -20.5)], 420, 449))
    corner = lambda k: PZ([(k - 40, -40), (40, -40), (40, 40 - k)], 400, 500)  # noqa: E731   half-plane u - w > k
    low, high = B(-99, 99, -99, 99, 400, 464), B(-99, 99, -99, 99, 464, 500)        # the plan corner opens up above the XY joint
    lim = 49.5 - t * math.sqrt(2)
    trim = lambda d: corner(49.5 - d).intersect(low).union(corner(51.6 - d).intersect(high))  # noqa: E731
    # XY-joint heights (up to Z 474) stay inside +-32; the last 1.7 mm of the flare opens at 45 deg to the blower outlet
    side = lambda d: PY([(P.TH_HALF_W_X - d, 460), (P.TH_HALF_W_X - d, 474.2 - .4 * d), (P.TH_HALF_W_X - d + 2.8, 477.0 - .4 * d), (45, 477), (45, 460)], -99, 99)  # noqa: E731
    outer = outer.cut(trim(0)).cut(side(0))
    # air path
    bar_in = PX([(-23.0, 434.1), (-19.9, DUCT_BOT + t), (-13.8, DUCT_BOT + t), (-13.8, 442.4), (-18.1, 446.7), (-22.4, 442.4), (-23.0, 441.6)],
                -24.4, 24.4)
    # outlets: 2 x 46 mm2 in 45 deg recesses of the bar. Guide walls aim them at JET_AIM, 2 mm clear of the sock.
    turn = lambda w: w.rotate((0, 0, 0), (0, 0, 1), JET_A)  # noqa: E731   jet frame: x across the mouth, -y away from the nozzle
    sv = JET_S + 4.0                                                   # rear end of the guide walls
    wv, roof = JET_W * sv / JET_S, JET_AIM + (JET_Z[1] - JET_AIM) * sv / JET_S

    def recess(d):                                                     # open space in front of a mouth, grown by d. 1 mm lip, then a 45 deg ceiling
        plan = turn(PZ([(-8.2 - 1.4 * d, -JET_S - d), (8.9 + 2 * d, -JET_S - d), (8.9 + 2 * d, 9), (3.0, 9), (-5.8 - d, -12.0)], 420, 460))
        z = JET_Z[1] + 1.0 + (math.sqrt(2) - 1) * d
        return plan.intersect(turn(PX([(-JET_S - d, 420), (-JET_S - d, z), (9, z + JET_S + d + 9), (9, 420)], -60, 60)))

    vane = turn(fuse(PX([(-JET_S, JET_Z[1]), (-sv, roof), (-sv, roof + t), (-JET_S, JET_Z[1] + t)], -wv - t, 20),        # roof, inner side, web
                     PZ([(-JET_W, -JET_S), (-wv, -sv), (-wv - 1.7, -sv), (-JET_W - 1.7, -JET_S)], 425, roof + t),
                     B(-0.45, 0.45, -25, -JET_S + .01, 425, roof + t)))
    room = fuse(PX([(-23.0, 434.1), (-19.7, JET_Z[0]), (-13.7, JET_Z[0]), (-13.7, 434.8), (-23.0, 434.8)], 0, 24.4),
                PZ([(5, -13.8), (24.4, -13.8), (24.4, -8), (17, -4), (5, -4)], JET_Z[0], 434.8).cut(CZ(*DUCT_SCREWS[1], 4.3, 420, 440)))
    way = jet(JET_S - .01, 25.5).intersect(room).cut(turn(B(-0.45, 0.45, -30, 0, 420, 440)))
    outer = outer.cut(recess(0)).cut(mirror_x(recess(0)))
    bar_in = carve(bar_in, recess(t), mirror_x(recess(t)), vane, mirror_x(vane))
    inner = trim(49.5 - lim)
    body = carve(outer, B(col[0] + t, col[1] - t, col[2] + t, col[3] - t, 441.5, 464.05).cut(inner), loft(t).cut(inner).cut(side(t)),
                 bar_in, way, mirror_x(way))
    # splitter: outboard half of the column feeds the right outlet, inboard half crosses to the left
    # rooted in both side walls, its lower edge is a 45 deg arch
    body = body.union(PX([(-23.4, 437.0), (-18.2, 442.2), (-13.0, 437.0), (-13.0, 464), (-23.4, 464)], 22.0, 22.9).intersect(outer))
    cuts = []
    for u, w in DUCT_SCREWS:
        cuts += [CZ(u, w, P.M3_CLEAR_D / 2, 420, 437), CZ(u, w, P.M3_COUNTERBORE_D / 2, 420, 432.6)]
    return carve(body, *cuts)


def blower_5015() -> list[Part]:
    u0, u1, w0, w1, z0, z1 = BL
    cw, cz = (w0 + w1) / 2 + 1.0, (z0 + z1) / 2 + 1.0
    shell = fuse(CX(cw, cz, 24.4, u0, u1), B(u0, u1, w0, w0 + 20, z0, cz), *[CX(w, z, 4.4, u0, u1) for w, z in BL_HOLES],
                 PX([(w0 + 25, z0 + 1.6), (w1 - 2.6, z0 + .9), (w1 - 5, z0 + 12)], u0, u1),
                 PX([(w0, cz - 1), (w0 + 1.4, z1 - 4), (w0 + 14, z1 - .6), (w0 + 14, cz)], u0, u1))
    shell = shell.intersect(B(*BL))
    shell = carve(shell, CX(cw, cz, 21.5, u0 + 1.2, u1 - 1.2), CX(cw, cz, 15.8, u1 - 2, u1 + 1),
                  B(u0 + 1.2, u1 - 1.2, w0 + 1.2, w0 + 18.8, z0 - 1, cz - 4),
                  *[CX(w, z, P.SPECS["fan_5015"]["mount_hole_d"] / 2, u0 - 1, u1 + 1) for w, z in BL_HOLES])
    # impeller: back disc + hub + 28 blades + front ring
    disc = CX(cw, cz, 19.6, u0 + 1.8, u0 + 3.0).union(CX(cw, cz, 9.5, u0 + 2.9, u1 - 2.4))
    blades = cq.Workplane("YZ").polarArray(17.8, 0, 360, 28).rect(3.4, 1.1).extrude(8.6).translate((u0 + 2.9, cw, cz))
    ring = CX(cw, cz, 19.6, u0 + 11.4, u0 + 12.4).cut(CX(cw, cz, 16.0, u0 + 11, u0 + 13))
    wheel = fuse(disc, blades, ring)
    return [("blower_5015_housing", shell, "fan", False), ("blower_5015_impeller", wheel, "motor", False)]


def fan_3010() -> list[Part]:
    d = P.FAN_3010_SIZE[2]
    h = P.FAN_3010_SIZE[0] / 2
    w1, w0 = FAN_REAR, FAN_REAR - d
    fr = B(-h, h, w0, w1, FAN_Z - h, FAN_Z + h, 2.0, "|Y").cut(CY(0, FAN_Z, 14.0, w0 - 1, w1 + 1))
    q = P.SPECS["fan_3010"]["hole_spacing"] / 2
    for su in (-q, q):
        for sz in (-q, q):
            fr = fr.cut(CY(su, FAN_Z + sz, 1.6, w0 - 1, w1 + 1))
    for a in (30, 150, 270):
        fr = fr.union(B(8, 14.3, w1 - 1.4, w1, -1, 1).rotate((0, 0, 0), (0, 1, 0), a).translate((0, 0, FAN_Z)))
    fr = fr.union(CY(0, FAN_Z, 9.0, w1 - 1.4, w1))
    rot = CY(0, FAN_Z, 8.2, w0 + .6, w1 - 1.8)
    blade = cq.Workplane("XY").box(5.6, 1.0, 6.4).rotate((0, 0, 0), (1, 0, 0), 38).translate((10.4, w0 + 4.4, 0))
    for k in range(7):
        rot = rot.union(blade.rotate((0, 0, 0), (0, 1, 0), k * 360 / 7).translate((0, 0, FAN_Z)))
    return [("fan_3010_frame", fr.clean(), "fan", False), ("fan_3010_rotor", rot.clean(), "motor", False)]


# --------------------------------------------------------------------------- hotend (TZ-V6-2.0)
def hotend() -> list[Part]:
    noz = cq.Workplane("XY").circle(0.5).workplane(offset=2.0).circle(2.6).loft(ruled=True)
    noz = noz.union(cq.Workplane("XY").workplane(offset=2.0).polygon(6, 7 / math.cos(math.pi / 6)).extrude(3.0))
    noz = noz.union(CZ(0, 0, 3, 5.0, 12.0)).cut(CZ(0, 0, P.HOTEND_NOZZLE_D / 2, -1, 3)).cut(CZ(0, 0, 0.95, 2.6, 13))
    noz = noz.translate((0, 0, NZ))
    heater = CZ(0, 0, 6.8, 432.2, 442.8).cut(CZ(0, 0, 3.02, 430, 439)).cut(CZ(0, 0, 2.02, 438, 444))
    sock = CZ(0, 0, 8.3, 430.6, 443.4).edges().fillet(1.0)
    sock = carve(sock, CZ(0, 0, 6.82, 432.18, 442.82), CZ(0, 0, 4.15, 429, 433), CZ(0, 0, 3.5, 442, 445))
    brk = carve(CZ(0, 0, 2.0, 439.0, 456).union(CZ(0, 0, 3.0, 443.6, 445.0)), CZ(0, 0, 0.95, 430, 460))
    r = P.HOTEND_HEATSINK_D / 2
    sink = CZ(0, 0, 5.6, 449.0, HE_TOP)
    for k in range(12):                                                # fins
        sink = sink.union(CZ(0, 0, r, 449.0 + 2.6 * k, 450.1 + 2.6 * k))
    sink = sink.union(CZ(0, 0, 8.0, 478.0, 482.0)).union(CZ(0, 0, r, 482.0, HE_TOP).edges().chamfer(0.5))   # ridged mount collar
    sink = carve(sink, CZ(0, 0, 2.02, 440, 456), CZ(0, 0, 0.95, 455, 482), CZ(0, 0, 2.1, 481, 500),
                 *[CZ(u, w, 1.25, HE_TOP - HE_THREAD, HE_TOP + 1) for u, w in HE_SCREWS])
    return [("hotend_nozzle", noz.clean(), "brass", False), ("hotend_ceramic_heater", heater, "printed_light", False),
            ("hotend_silicone_sock", sock, "red_accent", False), ("hotend_heatbreak", brk, "copper", False),
            ("hotend_heatsink", sink, "motor_silver", False)]


# --------------------------------------------------------------------------- drive train
def _gear(u, z, w0, w1, teeth, bore, m=MOD) -> cq.Workplane:
    ro, rr = teeth * m / 2 + m, teeth * m / 2 - 1.2 * m
    pts = []
    for k in range(teeth):
        p = 2 * math.pi / teeth
        for f, rad in ((-0.30, rr), (-0.13, ro), (0.13, ro), (0.30, rr)):
            pts.append((rad * math.cos((k + f) * p), rad * math.sin((k + f) * p)))
    g = cq.Workplane("XZ").polyline(pts).close().extrude(-(w1 - w0)).translate((u, w0, z))
    return g.cut(CY(u, z, bore, w0 - 1, w1 + 1))


def _hob(u, bore) -> cq.Workplane:
    """Steel filament gear with a concave tooth track, tooth form simplified."""
    track = cq.Workplane(obj=cq.Solid.makeTorus(GEAR_CD / 2, GROOVE_R, cq.Vector(u, 0, GEAR_Z), cq.Vector(0, 1, 0)))
    g = CY(u, GEAR_Z, HOB_OD / 2, *HOB_W).cut(track).cut(CY(u, GEAR_Z, bore, -5, 5))
    notch = cq.Workplane("XZ").polarArray(HOB_OD / 2 + .1, 0, 360, 34).circle(0.35).extrude(-6).translate((u, -3, GEAR_Z))
    return carve(g.cut(notch), *[CY(u + s * PEG_R, GEAR_Z, PEG_D / 2 + .05, 0, 5) for s in (-1, 1)])


def _spur37(u, bore) -> cq.Workplane:
    """37T spur with the two pegs that lock it to its hob: the pair turns as one part."""
    g = _gear(u, GEAR_Z, *SPUR_W, _STAGES[1][0], bore)
    return fuse(g, *[CY(u + s * PEG_R, GEAR_Z, PEG_D / 2, 0.2, SPUR_W[0] + 1) for s in (-1, 1)])


def drivetrain() -> list[Part]:
    st1, st2 = _STAGES
    nb = NEEDLE[1] / 2
    c0, c1, c2 = CMP_W
    knob = cq.Workplane("YZ").polygon(12, 10.4).extrude(4.6).edges("|X").chamfer(.4).translate((-26.0, *TS))
    out: list[Part] = [
        ("gear_drive_hob", _hob(DRV[0], nb), "steel", False), ("gear_drive_37t", _spur37(DRV[0], nb), "motor", False),
        ("gear_idler_hob", _hob(IDL[0], nb), "steel", False), ("gear_idler_37t", _spur37(IDL[0], nb), "motor", False),
        ("drive_shaft", CY(*DRV, SHAFT_D / 2, PIN_W0, PIN_W0 + PIN_L), "steel", False),
        ("idler_pin", CY(*IDL, SHAFT_D / 2, PIN_W0, PIN_W0 + PIN_L), "steel", False),
        ("gear_compound", fuse(_gear(*CMP, c1, c2, st1[0], 1.0), _gear(*CMP, c0, c1 + .1, st2[1], 1.0),
                               CY(*CMP, SHAFT_D / 2, c0 - 2.5, c2 + 2.5)), "brass", False),
        ("gear_motor_pinion", _gear(*MOT, c1 - .1, c2 - .1, st1[1], 1.25), "brass", False),
        ("lever_pivot_pin", CY(*PIVOT, SHAFT_D / 2, PIVOT_W0, PIVOT_W0 + PIVOT_L), "steel", False),
        ("tension_spring", CX(*TS, 3.0, -21.4, -13.6).cut(CX(*TS, 2.2, -22, -13)), "steel", False),
        ("tension_thumbscrew", knob.union(CX(*TS, 1.5, -21.9, -5.9)), "printed_accent", False),
    ]
    bi, bo, bw = MR63
    for i, w in enumerate((c0 - .05 - bw, c2 + .05)):
        out.append((f"bearing_mr63_{i}", CY(*CMP, bo / 2, w, w + bw).cut(CY(*CMP, bi / 2, -20, 30)), "steel", False))
    for i, (u, z) in enumerate((DRV, IDL)):
        w = (HOB_W[0] + SPUR_W[1] - NEEDLE[2]) / 2
        out.append((f"bearing_needle_{i}", CY(u, z, nb, w, w + NEEDLE[2]).cut(CY(u, z, NEEDLE[0] / 2, -20, 20)), "steel", False))
    r = P.NEMA14_OD / 2
    y0, y1 = PLATE_REAR, PLATE_REAR + P.NEMA14_LEN
    can = CY(*MOT, r, y0 + 2, y1).edges().chamfer(1.0)
    for k in (6, 10, 14):
        can = can.cut(CY(*MOT, r + 1, y0 + k, y0 + k + .4).cut(CY(*MOT, r - .5, y0, y1)))
    face = fuse(CY(*MOT, r, y0, y0 + 2), _ears(3.6, y0, y0 + 2), CY(*MOT, 8.0, y0 - 2, y0 + 0.1),
                _ear_web(3.6, y0, y0 + 2))
    face = carve(face, *[CY(u, z, 1.6, y0 - 1, y0 + 3) for u, z in MOTOR_EARS], CY(*MOT, 2.6, y0 - 3, y0 + 3))
    collet = fuse(CZ(0, 0, COLLET_R, BODY_TOP - 6, BODY_TOP), CZ(0, 0, 5.4, BODY_TOP, BODY_TOP + 2.4),
                  CZ(0, 0, 3.6, BODY_TOP + 2.3, BODY_TOP + 5), CZ(0, 0, 4.8, BODY_TOP + 4.9, BODY_TOP + 6.2))
    out += [("nema14_can", can, "motor", False), ("nema14_flange", face, "motor_silver", False),
            ("nema14_axle", CY(*MOT, 1.25, CMP_W[1] - .2, y0 + 2), "steel", False),
            ("ptfe_collet", collet.cut(CZ(0, 0, 2.1, 500, 560)), "printed_accent", False)]
    return out


# --------------------------------------------------------------------------- cowl
def cowl() -> tuple[cq.Workplane, cq.Workplane]:
    """Snap-on front cowl and its two-tone inlay."""
    t = 1.6
    z0, z1, back = 443.7, 534.0, -14.7

    def prism(d, wb):                                                  # chamfered hood, offset inward by d
        k = d * (math.sqrt(2) - 1)
        c = 4.5
        f, h = FRONT + d, HALF - d
        zb = z0 - (1 if d else 0)
        plan = PZ([(-h, wb), (-h, f + c - k), (-h + c - k, f), (h - c + k, f), (h, f + c - k), (h, wb)], z0 - 1, z1 + 1)
        side = PX([(wb, zb), (f, zb), (f, z1 - d - 7 + k), (f + 7 - k, z1 - d), (wb, z1 - d)], -40, 40)
        return plan.intersect(side)

    shell = prism(0, back).cut(prism(t, back + 5))
    shell = shell.union(B(-HALF, -HALF + t, back - .1, 8.0, 474.5, 508.0))        # left cheek over the extruder
    shell = shell.cut(B(15.0, 40, BL[2] - .3, 10, 463.0, 540)).cut(B(15.0, 40, -23.6, 10, 463.0, BL[4] + 0.5))    # blower and its duct stay exposed
    shell = fuse(shell, *[CY(u, z, 4.3, FRONT + 1.0, -12.1) for u, z in COWL_MAGNETS],
                 B(-17.0, -15.3, FRONT + 1, -15.0, 458, 482),                     # ribs that key on the fan frame
                 B(-15.2, 15.2, FRONT + 1, -22.9, 486.2, 487.6))
    cuts = [CY(u, z, MAG_R, -12.1 - MAG_H, -11) for u, z in COWL_MAGNETS]
    cuts.append(PX([(-24.0, 443.0), (-17.9, 449.1), (-11.8, 443.0)], -40, 40))                              # clears the peaked duct roof
    af, web = 4.6, 1.3                                                 # hex intake grille over the 3010
    px, pz = af + web, (af + web) * math.sqrt(3) / 2
    for j in range(-3, 4):
        for i in range(-3, 4):
            u, z = i * px + (px / 2 if j % 2 else 0), FAN_Z + j * pz
            if math.hypot(u, z - FAN_Z) < 14.2:
                cuts.append(HEXY(u, z, af, FRONT - 1, FRONT + 5).rotate((u, 0, z), (u, 1, z), 30))
    for u in (-12.0, 12.0):                                            # relief for the fan screw heads
        cuts.append(CY(u, FAN_Z + 12, 2.9, -24.0, -20))
    # extruder window, aligned with the gear inspection window
    cuts.append(PY([(-9, 499.5), (9, 499.5), (11, 501.5), (11, 513.5), (9, 515.5), (-9, 515.5), (-11, 513.5), (-11, 501.5)], -30, -20))
    shell = carve(shell, *cuts)
    # inlay: slim chevron band under the window, bonded flush into a 0.8 mm pocket
    band = [(-26.5, 491.0), (-9.0, 491.0), (-5.0, 494.6), (5.0, 494.6), (9.0, 491.0), (26.5, 491.0),
            (26.5, 493.2), (10.0, 493.2), (6.0, 496.8), (-6.0, 496.8), (-10.0, 493.2), (-26.5, 493.2)]
    pocket = cq.Workplane("XZ").polyline(band).close().offset2D(0.08).extrude(-0.8).translate((0, FRONT, 0))
    return carve(shell, pocket), PY(band, FRONT, FRONT + 0.8)


# --------------------------------------------------------------------------- Klicky
def klicky_mount() -> cq.Workplane:
    """Bolts under the backplate, carries three magnets below the X carriage."""
    body = PZ([(-15.0, 9.6), (15.0, 9.6), (WAIST, 11.1), (WAIST, 28.0), (14.0, 30.2), (-14.0, 30.2), (-WAIST, 28.0), (-WAIST, 11.1)],
              KL_Z, 436.0)
    body = body.union(body.intersect(B(-20, 20, 18.2, 40, 435, 437)).translate((0, 0, 0.25)))      # 0.85 mm roof over the magnets, 0.25 under the carriage
    cuts = [CZ(u, KLICKY_W, MAG_R, KL_Z - 1, KL_Z + 3.0) for u in KL_MAG_U]
    for u in (-4.2, 4.2):
        cuts += [CZ(u, 14.6, P.M3_CLEAR_D / 2, 430, 440), CZ(u, 14.6, 2.9, 430, 434.1)]
    cuts.append(PX([(27.4, KL_Z - .1), (29.2, KL_Z - .1), (28.3, KL_Z + .8)], -16.6, 16.6))      # wire groove to the magnet contacts
    return carve(body, *cuts)


WING_Z = -3.0                                          # probe wings leave the body here and slope down at 45 degrees
PROBE_BOT = -5.8                                       # underside of the probe body and wings = what rests on the dock deck
# Jump-gap dock. The carriage plane KL_Z passes over the dock during the last 3 mm of Y (X 2..62), so nothing parked may sit near it.
# The probe slides in at carriage height, then drops DOCK_DROP onto the deck when the magnets are sheared off.
DOCK_DROP = 2.4                                        # probe rests this far below the carriage plane; the magnets lift it at pick-up
DOCK_TOP = KL_Z - 2.2                                  # highest point of the fork


@lru_cache(maxsize=1)
def klicky_probe() -> list[Part]:
    """Probe in its own frame: origin at the mating plane centre, switch pointing -Z."""
    sx, sy, sz = P.MICROSWITCH_SIZE
    hs = P.SPECS["microswitch"]["hole_spacing"] / 2
    top = -4.7                                                         # switch seat
    # Omron D2F straight PCB type, drawing pp. 3-4. Outer terminal
    # pockets reach the contact tabs. Only the unused centre pin is cut.
    hole_z = top - 1.5
    pins = (-5.08, 0, 5.08)
    c = 0.12
    body = fuse(B(-13.5, 13.5, -5.8, 5.6, PROBE_BOT, 0, 1.0, "|Z"),
                PY([(-13.4, WING_Z), (13.4, WING_Z), (15.6, WING_Z - 2.2), (15.6, PROBE_BOT), (-15.6, PROBE_BOT), (-15.6, WING_Z - 2.2)], -5.2, 5.0),   # 45 deg wings
                B(-8.4, 8.4, -4.9, 4.9, -9.6, -4.3, 0.8, "|Z"))
    body = carve(body, *[CZ(u, 0, MAG_R, -MAG_H, 1) for u in KL_MAG_U],
                 B(-sx / 2 - c, sx / 2 + c, -sy / 2 - c, sy / 2 + c, -20, top),
                 *[B(x-.75, x+.75, -.65, .65, top-.1, top+(3.95 if x else 1.15)) for x in pins],
                 *[B(*sorted((s*5, s*9.5)), -.65, .65, -3.55, -2.9) for s in (-1, 1)],
                 *[CY(u, hole_z, 2.1, -8, -4.9) for u in (-hs, hs)],
                 *[CY(u, hole_z, 1.05, -8, 0) for u in (-hs, hs)],  # front clearance
                 *[CY(u, hole_z, .8, 0, 8) for u in (-hs, hs)])   # rear tap drill M2 x .4
    sw = B(-sx / 2, sx / 2, -sy / 2, sy / 2, top - sz, top, 0.3, "|Y").union(B(-2.0, -0.9, -1.4, 1.4, top - sz - 0.7, top - sz + .2))
    for x in pins:
        sw = sw.union(B(x-.45, x+.45, -.2, .2, top-.1, top+(3.5 if x else .8)))
    sw = carve(sw, *[CY(u, hole_z, 1.0, -8, 8) for u in (-hs, hs)])
    b = top - sz
    lever = PY([(-5.4, b - .35), (-5.4, b - .02), (-5.1, b - .02), (-4.9, b - .75), (6.6, b - 2.0), (6.6, b - 2.3), (-5.1, b - 1.05)], -1.7, 1.7)
    out: list[Part] = [("klicky_probe_body", body, "printed_accent", True), ("klicky_d2f_switch", sw, "motor", False),
                       ("klicky_d2f_lever", lever, "steel", False)]
    # Socket heads face the open front. Represent the tapped overlap at
    # minor diameter and retain the full screw length for dock clearance.
    for i, u in enumerate((-hs, hs)):
        screw = fuse(CY(u, hole_z, 1.9, -6.9, -4.9), CY(u, hole_z, 1, -4.9, sy / 2),
                     CY(u, hole_z, .8, sy / 2, 5.1))
        out.append((f"klicky_probe_screw_{i}", screw, "steel", False))
    out += [(f"klicky_probe_magnet_{i}", CZ(u, 0, 3.0, -3.0, 0), "steel", False) for i, u in enumerate(KL_MAG_U)]
    return out


# switch body bottom is the hard limit when the lever is fully pressed
PROBE_BODY_BELOW_NOZZLE = NZ - (KL_Z - 4.7 - P.MICROSWITCH_SIZE[2])


@lru_cache(maxsize=1)
def klicky_dock() -> cq.Workplane:
    """Fork that traps the probe's side wings; bolted to the rear top beam's inner face."""
    x, y = DOCK_X, DOCK_Y
    ztop = DOCK_TOP
    deck, lip = KL_Z - DOCK_DROP + PROBE_BOT, KL_Z + WING_Z - 0.3        # probe deck; underside of the wing lips at |x| = 14
    yb = P.INNER_Y / 2
    fork = B(x - 20, x + 20, y - 6.5, y + 11, 419.5, ztop, 1.5, "|Z")
    arm = PZ([(x - 12, y + 10), (x + 12, y + 10), (x + 12, yb - 8), (x + 22, yb - 5), (x + 22, yb), (x - 22, yb), (x - 22, yb - 5),
              (x - 12, yb - 8)], 421.5, ztop)
    ribs = [PX([(y + 10, 421.6), (yb - .1, 408), (yb - .1, 421.6)], x + s * 9 - 2, x + s * 9 + 2) for s in (-1, 1)]
    body = fuse(fork, arm, B(x - 22, x + 22, yb - 5, yb, 420.5, 439.5, 1.5, "|Y"), B(x - 12, x + 12, yb - 5, yb, 407.9, 421.6), *ribs)
    body = body.union(PZ([(x - 19.9, y + 10.5), (x + 19.9, y + 10.5), (x + 19.9, y + 11), (x + 12, y + 18.9), (x - 12, y + 18.9), (x - 19.9, y + 11)], 421.5, ztop))   # 45 deg leads, prints without supports
    body = body.union(PX([(y + 10.5, 419.5), (y + 11, 419.5), (y + 13.1, 421.6), (y + 10.5, 421.6)], x - 12, x + 12))
    cuts = [B(x - 14.0, x + 14.0, y - 10, y + 6.1, deck, 450),                     # probe deck
            PY([(x - 14.0, lip), (x + 14.0, lip), (x + 16.5, lip - 2.5), (x + 16.5, deck), (x - 16.5, deck),
                (x - 16.5, lip - 2.5)], y - 10, y + 5.5),                         # grooves for the wings, high enough for the attached probe
            B(x - 9.2, x + 9.2, y - 10, y + 5.6, 410, 440)]                       # switch relief
    for s in (-1, 1):
        cuts += [PZ([(x + s * 13.9, y - 6.6), (x + s * 17, y - 6.6), (x + s * 13.9, y - 3.5)], deck, 450),   # lead-in
                 CY(x + s * 16, P.Z_TOP_BEAM, P.M5_CLEAR_D / 2, yb - 10, yb + 1),
                 B(x + s * 16 - 5, x + s * 16 + 5, yb - 30, yb - 5, 424, 440)]
    return carve(body, *cuts)


# --------------------------------------------------------------------------- assembly
@lru_cache(maxsize=1)
def _head_at_origin() -> tuple[Part, ...]:
    """Rigid toolhead geometry shared by every verification pose."""
    parts: list[Part] = []

    def add(n, w, c, pr=False):
        parts.append((n, w, c, pr))

    add("toolhead_backplate", backplate(), "printed_dark", True)
    add("toolhead_extruder_body", extruder_body(), "printed_dark", True)
    add("toolhead_motor_plate", motor_plate(), "printed_dark", True)
    add("toolhead_tension_lever", tension_lever(), "printed_accent", True)
    add("toolhead_part_duct", part_duct(), "printed_dark", True)
    shell, inlay = cowl()
    add("toolhead_front_cowl", shell, "printed_dark", True)
    add("toolhead_cowl_inlay", inlay, "printed_accent", True)
    add("klicky_toolhead_mount", klicky_mount(), "printed_dark", True)
    parts += hotend() + drivetrain() + blower_5015() + fan_3010()

    for i, (u, z) in enumerate(COWL_MAGNETS):
        add(f"cowl_magnet_{i}", CY(u, z, 3.0, -15.15, -12.15), "steel")
        add(f"body_magnet_{i}", CY(u, z, 3.0, -12.0, -9.0), "steel")
    for i, u in enumerate(KL_MAG_U):
        add(f"klicky_mount_magnet_{i}", CZ(u, KLICKY_W, 3.0, KL_Z, KL_Z + 3.0), "steel")
    for i, (u, z) in enumerate(((-10, 440), (10, 440), (-10, 460), (10, 460))):
        add(f"m3_carriage_{i}", bhcs("+Y", u, CARR_W - 5, z, 3, 8), "steel")
    for i, (u, w) in enumerate(HE_SCREWS):
        z = HE_TOP + HE_DECK
        add(f"washer_m2p5_hotend_{i}", CZ(u, w, 2.5, z, z + HE_WASHER).cut(CZ(u, w, 1.35, z - 1, z + 2)), "steel")
        add(f"m2p5_hotend_{i}", bhcs("-Z", u, w, z + HE_WASHER, 2.5, 6), "steel")      # 2.9 mm of thread
    for i, (u, w) in enumerate(EXTR_SCREWS):
        add(f"m3_extruder_{i}", bhcs("-Z", u, w, EXTR_SEAT, 3, 45) if (u, w) in EXTR_FRONT else bhcs("-Z", u, w, REAR_SEAT, 3, 8), "steel")
    for i, u in enumerate((-12.0, 12.0)):
        add(f"m2p5_fan_{i}", bhcs("+Y", u, FAN_REAR - 10, FAN_Z + 12, 2.5, 16), "steel")
    for i, (u, w) in enumerate(DUCT_SCREWS):
        add(f"m3_duct_{i}", bhcs("+Z", u, w, 432.6, 3, 8), "steel")

    # cable tie on the post, room for an 8 mm wire bundle on its left side
    t0, t1, _tw = TIE_BAR
    w, z = TIE_W[1], 494.2 - (TIE_W[1] - 1.8) + 18 - 1.2
    loop = B(t0 - 8.5, t1, w - 1.8, w + 1.8, 474.0, z + 1.2, 2.0, "|Y").cut(B(t0 - 7.3, t1 - 1.2, w - 3, w + 3, 475.2, z))
    add("toolhead_umbilical_cable_tie", loop, "printed_light")

    return tuple(parts)


def build_toolhead(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NOMINAL_NOZZLE_Y, probe: str = "docked") -> list[Part]:
    """Place the rigid head and the docked or attached probe independently."""
    at = (nozzle_x, nozzle_y, 0)
    parts = [(n, w.translate(at), c, pr) for n, w, c, pr in _head_at_origin()]

    ppos = (DOCK_X, DOCK_Y, KL_Z - DOCK_DROP) if probe == "docked" else (nozzle_x, nozzle_y + KLICKY_W, KL_Z)
    parts += [(n, w.translate(ppos), c, pr) for n, w, c, pr in klicky_probe()]
    parts.append(("klicky_dock", klicky_dock(), "printed_dark", True))
    for i, s in enumerate((-1, 1)):
        parts.append((f"m5_dock_{i}", bhcs("+Y", DOCK_X + s * 16, P.INNER_Y / 2 - 5, P.Z_TOP_BEAM, 5, 10), "steel", False))
    return parts


if __name__ == "__main__":
    from export_xy_toolhead import export_toolhead
    export_toolhead()
