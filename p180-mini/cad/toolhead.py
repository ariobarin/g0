"""P180 Mini: toolhead. Printed parts here: toolhead_plate, hotend_clamp, part_duct (snap-on cowl, blower bracket and nozzle duct in one).

Everything is drawn with the nozzle tip at the origin (z = 0) and lifted by BED_TOP when it is placed.
"""
from __future__ import annotations

import math
from functools import lru_cache

import cadquery as cq

from p180_hw import (ARM, B, BED, CONE, CX, CY, CZ, FAST, G_COOL, G_EXTR, G_GUS, G_HOT, HEAD, HEX, M3_CB, M3_CLR, P, PX, PY, PZ, Part, carve,
                     fan_4010, fuse, insert_hole, insert_m3, mgn12h, nyloc, one_solid, point, tube)
from frame_base import SP_YA, m3, small
from xz_arm import X_CLAMP_A
from y_bed import BELT_N, clamp_slot, to_x

T = P.BED_TOP
HL = P.HOT["l"]
PH = P.TH_PLATE_HALF
YF, YB = P.PLATE_FRONT_Y, P.X_CARR_TOP_Y
RHS = P.HOT["heatsink_d"] / 2                                                     # heat sink radius
# V6 mount, measured down from the top: 3.7 mm collar D16, 6 mm groove D12, 3 mm collar D16
Z_GR1, Z_GR0, Z_COL = HL - 3.7, HL - 9.7, HL - 12.7
CLAMP_XZ = (15.0, 46.5)
EXTR_XY = (17.0, 8.5)                                                             # ASSUMED: the seller does not publish the hole pattern
EXTR_FOOT = 6.5
FAN_C = (0.0, 40.0)
FAN_SCREWS = ((-16.0, 56.0), (16.0, 24.0))
PRB = P.HEADG["Probe"]
PRB_Z0 = PRB[4] - T
PRB_L = 28.0                                                                      # Omron drawing: 28 mm body, 32 mm with the cable boss
PRB_XC = (PRB[0] + PRB[1]) / 2
PRB_SCREWS = ((PRB_XC - 5.25, PRB_Z0 + 24.5), (PRB_XC + 5.25, PRB_Z0 + 24.5))     # two D3.3 through holes, 10.5 mm apart, 3.5 mm below the top
LUG_X1, LUG_Y1, LUG_Z1 = PH, P.ARM_FRONT_Y - 2.0, 18.5
SNAP = (13.0, 15.0)                                                               # J27: one screw locks the cowl
MAG_YZ = ((15.6, 57.0), (15.6, 46.0))                                             # two pairs of D6x3 magnets
MAG_D, MAG_T = 6.0, 3.0


def carriage_pts():
    q = P.RAIL["bolt_pattern"] / 2
    return [(sx * q, P.X_RAIL_C + sz * q) for sx in (-1, 1) for sz in (-1, 1)]


def _hotend_void() -> cq.Workplane:
    """Space of the heat sink and its groove mount, with fitting clearance; shared by both halves of the clamp."""
    v = CZ(0, 0, RHS + .6, 10, 48.35)
    v = v.union(CONE((0, 0, 48.35), (0, 0, 1), RHS + .6, 8.2, 1.25)).union(CZ(0, 0, 8.2, 49.5, Z_GR0 + .05))
    return v.union(CZ(0, 0, 6.08, 50, HL)).union(CZ(0, 0, 8.2, Z_GR1 - .05, HL + 5))


# =============================================================================
# Printed: toolhead_plate
# =============================================================================
@lru_cache
def toolhead_plate() -> cq.Workplane:
    """Prints on its right side (X = +22): hotend and extruder weight, and the groove, stay inside the layers."""
    plate = B(-PH, PH, YF, YB, 8, HL).edges("|Y and <X").chamfer(2)
    deck = B(-PH, PH, 0, YF + .5, 41.5, HL).edges("|Z and <Y").chamfer(1.2)
    lug = B(-P.LUG_HALF, LUG_X1, YB - .5, LUG_Y1, 8, LUG_Z1)
    boss = B(SNAP[0] - 5, LUG_X1, YB - .5, YF + 8.4, 8, SNAP[1] + 4.4)
    probe = PZ([(PRB[0], PRB[3]), (PRB[1], PRB[3]), (PRB[1] + 12.2, YF + .5), (-21.0, YF + .5), (-25.2, 15.5), (PRB[0], 15.5)], 8, PRB_Z0 + PRB_L + .5)
    ribs = None
    for x0, x1 in ((-PH, -13.5), (13.5, PH)):
        r = PX([(YF + .1, 34.8), (YF + .1, 41.6), (YF - 6.8, 41.6)], x0, x1)
        ribs = r if ribs is None else ribs.union(r)
    b = fuse(plate, deck, lug, boss, probe, ribs)
    cut = [_hotend_void()]
    for x, z in carriage_pts():
        cut += [CY(x, z, M3_CLR / 2, YF - 1, YB + 1), CY(x, z, M3_CB / 2, -1, YF)]
    cx, cz = CLAMP_XZ
    for s in (-1, 1):
        cut.append(CY(s * cx, cz, M3_CLR / 2, -1, 13.5))
        cut.append(B(*sorted((s * (cx - 3.35), s * (PH + 1))), 6.0, 10.3, cz - 2.88, cz + 2.88))      # nyloc slides in from the side
        cut.append(insert_hole("-Z", (s * EXTR_XY[0], EXTR_XY[1], HL)))
    for x, z in PRB_SCREWS:
        cut.append(insert_hole("+Y", (x, PRB[3], z), 5.2))
    cut.append(insert_hole("+Y", (SNAP[0], YF, SNAP[1])))
    for y, z in MAG_YZ:
        cut.append(CX(y, z, MAG_D / 2 + .05, PH - MAG_T - .05, PH + 1))
    # belt clamp: toothed slot for the lower strand, open toward the arm
    cut.append(to_x(clamp_slot(+1, -LUG_X1, P.LUG_HALF, X_CLAMP_A, 1.5, BELT_N + 3.1)).translate((0, 0, -T)))
    # umbilical tie: ring tunnel round the free rear corner of the deck
    ring = CZ(-PH, YB, 5.4, HL - 5.8, HL - 2.3).cut(CZ(-PH, YB, 3.2, 0, 90))
    cut.append(ring)
    return one_solid("toolhead_plate", carve(b, *cut))


# =============================================================================
# Printed: hotend_clamp
# =============================================================================
CL_Y0, CL_Y1 = -17.0, -0.3


@lru_cache
def hotend_clamp() -> cq.Workplane:
    """Front half of the V6 groove mount and the seat of the heat sink fan. Prints on the fan face."""
    b = B(-21, 21, CL_Y0, CL_Y1, 20, 62).edges("|Y").chamfer(2.0)
    cut = [CONE((0, CL_Y0 - .01, FAN_C[1]), (0, 1, 0), 18.9, 4.9, 14.0), _hotend_void()]
    cut.append(B(-30, -13.2, -12.4, 5, 0, 40.5))                                  # room for the probe and its screw heads
    cut.append(B(13.2, 30, -9.0, 5, 0, 40.5))
    cx, cz = CLAMP_XZ
    for s in (-1, 1):
        cut += [CY(s * cx, cz, M3_CLR / 2, -20, 1), CY(s * cx, cz, M3_CB / 2, -20, -8.0)]
    for x, z in FAN_SCREWS:
        cut.append(insert_hole("+Y", (x, CL_Y0, z)))
    return one_solid("hotend_clamp", carve(b, *cut))


# =============================================================================
# Printed: part_duct
# =============================================================================
BLO = tuple(v - (T if i > 3 else 0) for i, v in enumerate(P.HEADG["Part blower"]))   # x0, x1, y0, y1, z0, z1
FY0, FY1 = BLO[2] - 2.5, BLO[2] - .3                                              # front skin of the cowl
DZ0, DZ1 = 2.4, BLO[4]
PZ0, PZ1 = 3.9, 10.5                                                              # air passage
OUT_W, OUT_H = 9.0, 5.0                                                           # each of the two outlets: 45 mm2
OUT_F, OUT_R = -14.5, 14.5                                                        # outlet planes in front and to the right of the nozzle
BRK_X0 = PH + .2
BLOW_SCREWS = ((-31.2, 57.0), (11.5, 18.0))


def duct_passages() -> dict[str, cq.Workplane]:
    w = OUT_W / 2
    plenum = B(BLO[0] + 1.3, BLO[1] - 1.3, FY1, -16, PZ0, DZ1 + 1)
    front = PZ([(30, FY1), (-w, FY1), (-w, -19), (w, -19), (12, -26.5), (30, -26.5)], PZ0, PZ1)
    right = PZ([(28, -30), (39.7, -30), (39.7, 0), (35.2, w), (20, w), (20, -w), (28, -w)], PZ0, PZ1)
    of = B(-w, w, -19.5, OUT_F + 1, PZ0, PZ0 + OUT_H)
    og = B(OUT_R - 1, 20.5, -w, w, PZ0, PZ0 + OUT_H)
    return {"plenum": plenum, "front": front, "right": right, "outlet_front": of, "outlet_right": og}


@lru_cache
def part_duct() -> cq.Workplane:
    """Snap-on cowl: front skin, blower bracket and dual nozzle duct. Slides off forward with the blower. Prints on the front skin."""
    x0, x1 = -21.0, 43.0
    skin = B(x0, x1, FY0, FY1, DZ0, HL - .6).edges("|Y and >Z").chamfer(9).edges("|Y and <Z and <X").chamfer(5)
    skin = skin.faces("<Y").chamfer(1.0)
    slab = PZ([(x0 + 5, FY0 + 1.2), (x1, FY0 + 1.2), (x1, 1), (35, 9), (OUT_R, 9), (OUT_R, -7), (7, OUT_F), (-7, OUT_F), (x0 + 5, -23.5)], DZ0, DZ1)
    brk = B(BRK_X0, BLO[0], FY1 - .5, 19.0, DZ1 - .1, HL - .6).edges("|X and >Y and >Z").chamfer(3)
    left = PX([(FY1 - .5, 24), (-29, 24), (-29, 52), (-31, 54.5), (FY1 - .5, 54.5)], x0, x0 + 1.8)
    tab = PZ([(BRK_X0 + .1, 3.4), (BRK_X0 + .1, 19.6), (SNAP[0] - 3.6, 19.6), (SNAP[0] - 3.6, 16.6)], DZ1 - 1.0, SNAP[1] + 4.6)
    b = fuse(skin, slab, brk, left, tab)
    for y, z in BLOW_SCREWS:
        b = b.union(CX(y, z, 4.1, BLO[0] - 7.6, BLO[0]))
        if y > 0:
            b = b.union(PX([(y - 4.1, z), (y + 4.1, z), (y + 4.1, DZ1 - 1), (y - 4.1, DZ1 - 1)], BLO[0] - 7.6, BLO[0]))
        else:
            b = b.union(B(BLO[0] - 7.6, BLO[0], FY1 - .5, y, z - 4.1, z + 4.1))
    cut = list(duct_passages().values())
    cut += [CY(SNAP[0], SNAP[1], M3_CLR / 2, 0, 25), CY(SNAP[0], SNAP[1], 3.3, FY0 - 1, YF - 3.0)]
    cut.append(B(0, BRK_X0 + .1, 19.99, 30, 0, 60))
    cut.append(B(0, BRK_X0, 0, 30, SNAP[1] + 4.6, 60))                            # nothing inboard of the bracket rises above the clamp: the cowl slides out under the fan
    for y, z in BLOW_SCREWS:
        cut.append(insert_hole("-X", (BLO[0], y, z)))
    for y, z in MAG_YZ:
        cut.append(CX(y, z, MAG_D / 2 + .05, BRK_X0 - 1, BRK_X0 + MAG_T + .05))
    cut.append(CX(-9.5, 38, 13, BRK_X0 - 1, BLO[0] + 1))                          # window: lighter, lets heat sink air out
    fx, fz = FAN_C
    for k in range(-2, 3):                                                        # fan grille, open slots with 45 deg ends
        h = 2.6
        half = math.sqrt(max(18.4 ** 2 - (abs(k) * 7.4 + h) ** 2, 9))
        zc = fz + k * 7.4
        cut.append(PY([(fx - half, zc), (fx - half + h, zc + h), (fx + half, zc + h), (fx + half + .01, zc), (fx + half - h, zc - h), (fx - half, zc - h)], FY0 - 1, FY1 + 1))
    txt = cq.Workplane(obj=cq.Workplane("XZ").text("G0-180", 7.6, -0.7, kind="bold", combine=False).val()).translate((28.5, FY0 - .01, 8.8))   # 1.2 mm clear of the lock screw hole and of the edge
    cut.append(txt)
    b = carve(b, *cut)
    return one_solid("part_duct", b)


# =============================================================================
# Bought parts
# =============================================================================
@lru_cache
def hotend() -> dict[str, cq.Workplane]:
    nozzle = CONE((0, 0, 0), (0, 0, 1), .5, 2.4, 2.0).union(HEX("+Z", (0, 0, 2.0), 7.0, 3.2)).cut(CZ(0, 0, .2, -1, 9))
    heater = B(-8, 8, -8, 8, 5.2, 15.5, 2.2, "|Z").edges("#Z").chamfer(.5)
    brk = CZ(0, 0, 3.0, 15.5, 20.0)
    hs = CZ(0, 0, 4.5, 20.0, Z_COL + .1)
    for k in range(11):
        z = 20.0 + k * 2.72
        hs = hs.union(CZ(0, 0, RHS, z, z + 1.0))
    hs = hs.union(CZ(0, 0, 8.0, Z_COL, Z_GR0)).union(CZ(0, 0, 6.0, Z_GR0 - .1, Z_GR1 + .1)).union(CZ(0, 0, 8.0, Z_GR1, HL)).cut(CZ(0, 0, 2.05, 30, HL + 1))
    return {"nozzle": nozzle, "heater": heater, "heatbreak": brk, "heatsink": hs}


@lru_cache
def blower() -> cq.Workplane:
    x0, x1, y0, y1, z0, z1 = BLO
    r = (z1 - z0) / 2
    yc, zc = y1 - r, (z0 + z1) / 2
    b = CX(yc, zc, r, x0, x1).union(B(x0, x1, y0, y0 + 20, z0, zc))
    for y, z in BLOW_SCREWS:
        ear = CX(y, z, 3.75, x0, x1).union(PX([(y - 3.5, z), (y + 3.5, z), (yc + (8 if y > 0 else -4), zc), (yc + (4 if y > 0 else -8), zc)], x0, x1))
        b = b.union(ear)
    b = b.cut(CX(yc, zc, 16, x1 - 1.4, x1 + 1)).cut(CX(yc, zc, r - 3, x0 + 1.4, x1 - 1.3))
    b = b.cut(B(x0 + 1.4, x1 - 1.4, y0 + 1.5, y0 + 18.5, z0 - 1, zc))
    b = b.union(CX(yc, zc, 10, x0 + 1, x1 - 2.4))
    for k in range(20):
        b = b.union(B(x0 + 3, x1 - 3, yc - .4, yc + .4, zc + 14, zc + 17).rotate((0, yc, zc), (1, yc, zc), 18 * k))
    b = b.union(CX(yc, zc, 17, x0 + 1, x0 + 3.2))
    for y, z in BLOW_SCREWS:
        b = b.cut(CX(y, z, 1.7, x0 - 1, x1 + 1))
    return b.clean()


def probe() -> cq.Workplane:
    x0, x1, y0, y1 = PRB[:4]
    b = B(x0, x1, y0, y1, PRB_Z0, PRB_Z0 + PRB_L).edges("|Z").chamfer(.8).union(CZ(PRB_XC, 0, 3.5, PRB_Z0 + PRB_L, PRB_Z0 + P.PROBE["l_max"]))
    for x, z in PRB_SCREWS:
        b = b.cut(CY(x, z, 1.65, y0 - 1, y1 + 1))
    return b


@lru_cache
def extruder() -> dict[str, cq.Workplane]:
    """HGX-Lite envelope 50.8 x 49 x 27.5 mm with an open gear bay. Gear sizes and foot holes are representative, not measured."""
    w, h, t = P.EXTR["w"] / 2, P.EXTR["h"], P.EXTR["t"] / 2
    zm, zd, xd = HL + h / 2, HL + 14.2, 6.6
    ex, ey = EXTR_XY
    house = B(-w, w, -t + 2.6, t, HL, HL + h).edges("|Y").chamfer(3)
    rb = math.hypot(xd, zm - zd) - 2.7
    bay = CY(xd, zd, rb + .8, -t, -3.4).union(CY(0, zm, 3.6, -t, -3.4)).union(CY(xd, zd, 7.2, -t, 4)).union(CY(-xd, zd, 7.2, -t, 4))
    house = house.cut(bay).cut(CZ(0, 0, 1.05, HL - 1, HL + h + 1)).cut(CY(0, zm, 2.5, -t, t + 1))
    for x in (-xd, xd):
        house = house.cut(CY(x, zd, 1.5, 3, 9))
    for s in (-1, 1):
        house = house.cut(CZ(s * ex, ey, 3.3, HL + EXTR_FOOT, HL + h + 1)).cut(CZ(s * ex, ey, M3_CLR / 2, HL - 1, HL + h))
    house = house.union(CZ(0, 0, 4.2, HL + h - .1, HL + h + 3).cut(CZ(0, 0, 2.05, HL, HL + h + 9)))

    def gear(x, z, r, n, y0, y1, bore):
        g = CY(x, z, r, y0, y1)
        for k in range(n):
            a = 2 * math.pi * k / n
            g = g.cut(CY(x + (r + .05) * math.cos(a), z + (r + .05) * math.sin(a), math.pi * r / n * .48, y0 - 1, y1 + 1))
        return g.cut(CY(x, z, bore, y0 - 1, y1 + 1)) if bore else g
    big = gear(xd, zd, rb - .1, 30, -8.6, -3.9, 1.5)
    pin = gear(0, zm, 2.6, 10, -8.6, -3.9, 0).union(CY(0, zm, 2.4, -4.2, t))
    dr = gear(xd, zd, 6.3, 22, -2.9, 2.9, 1.5)
    da = gear(-xd, zd, 6.3, 22, -2.9, 2.9, 1.5)
    ax = CY(xd, zd, 1.5, -8.6, 8.8)
    ay = CY(-xd, zd, 1.5, -2.9, 8.8)
    cover = B(-w, w, -t, -t + 2.6, HL, HL + h).edges("|Y").chamfer(3).cut(B(-17, 19, -t - 1, 0, HL + 4, HL + 31, 4, "|Y"))
    cover = cover.cut(CZ(0, 0, 1.05, HL - 1, HL + h + 1))
    motor = CY(0, zm, P.EXTR["motor_d"] / 2, t, t + P.EXTR["motor_l"]).edges().chamfer(.8)
    knob = CX(-3, HL + 38, 4.0, -w - 5, -w).edges("<X").chamfer(1)
    return {"housing": house.clean(), "reduction_gear": big, "motor_pinion": pin, "drive_gear": dr, "idler_gear": da, "drive_shaft": ax, "idler_shaft": ay,
            "front_cover": cover.clean(), "motor_nema14_round": motor, "tension_knob": knob}


def parts() -> list[Part]:
    out: list[Part] = []

    def add(name, w, mat, g, printed="", **meta):
        meta = {"source": "PRINT" if printed else "BUY", **meta}
        out.append(Part(name, w.translate((0, 0, T)), mat, g, "toolhead", HEAD, printed=printed, meta=meta))

    def s3(name, axis, seat, l, joint, into, past):
        out.append(m3(name, axis, (seat[0], seat[1], seat[2] + T), l, joint, into, past, "toolhead", HEAD))

    def ins(name, axis, at):
        out.append(small(f"insert_m3_{name}", insert_m3(axis, (at[0], at[1], at[2] + T)), "toolhead", HEAD, "brass", bom="FAS-18"))

    add("carriage_X", point(mgn12h(), "-Y", (0, P.ARM_FRONT_Y, P.X_RAIL_C)), "carriage", G_HOT, bom="MOT-02")
    add("toolhead_plate", toolhead_plate(), "charcoal", G_HOT, "toolhead_plate", material="ASA")
    add("hotend_clamp", hotend_clamp(), "light", G_HOT, "hotend_clamp", material="ASA")
    for n, m in (("nozzle", "brass"), ("heater", "copper"), ("heatbreak", "steel"), ("heatsink", "aluminium")):
        add(f"hotend_{n}", hotend()[n], m, G_HOT, bom="TH-01")
    for i, (x, z) in enumerate(carriage_pts()):
        s3(f"x_carriage_{i + 1}", "+Y", (x, YF, z), 8, "J15", "carriage", 3.0)
    cx, cz = CLAMP_XZ
    for s, n in ((-1, "L"), (1, "R")):
        s3(f"hotend_clamp_{n}", "+Y", (s * cx, -8.0, cz), 20, "J20", "nyloc_m3", 6.0)
        out.append(small(f"M3_nyloc_hotend_{n}", nyloc("+Y", (s * cx, 6.0, cz + T), 3), "toolhead", HEAD, bom="FAS-16"))
        s3(f"extruder_{n}", "-Z", (s * EXTR_XY[0], EXTR_XY[1], HL + EXTR_FOOT), 12, "J21", "insert", 5.5)
        ins(f"extruder_{n}", "-Z", (s * EXTR_XY[0], EXTR_XY[1], HL))
    mats = {"housing": "motor", "reduction_gear": "white", "motor_pinion": "steel", "drive_gear": "steel", "idler_gear": "steel", "drive_shaft": "zinc",
            "idler_shaft": "zinc", "front_cover": "aluminium", "motor_nema14_round": "motor", "tension_knob": "red"}
    for n, w in extruder().items():
        add(f"hgx_{n}", w, mats[n], G_EXTR, bom="TH-02")
    add("hotend_fan_4010", point(fan_4010(), "+Y", (FAN_C[0], CL_Y0 - P.FAN["t"], FAN_C[1])), "fan", G_COOL, bom="TH-03")
    for i, (x, z) in enumerate(FAN_SCREWS):
        s3(f"hotend_fan_{i + 1}", "+Y", (x, CL_Y0 - P.FAN["t"], z), 16, "J22", "insert", 6.0)
        ins(f"hotend_fan_{i + 1}", "+Y", (x, CL_Y0, z))
    add("part_duct", part_duct(), "teal", G_COOL, "part_duct", material="ASA")
    add("blower_5015", blower(), "fan", G_COOL, bom="TH-04")
    for i, (y, z) in enumerate(BLOW_SCREWS):
        s3(f"blower_{i + 1}", "-X", (BLO[1], y, z), 20, "J23", "insert", 5.0)
        ins(f"blower_{i + 1}", "-X", (BLO[0], y, z))
    s3("cowl_lock", "+Y", (SNAP[0], YF - 3.0, SNAP[1]), 8, "J27", "insert", 5.0)
    ins("cowl_lock", "+Y", (SNAP[0], YF, SNAP[1]))
    for i, (y, z) in enumerate(MAG_YZ):
        add(f"magnet_plate_{i + 1}", CX(y, z, MAG_D / 2, PH - MAG_T, PH), "magnet", G_COOL, bom="NOT IN BOM (ECO-7)")
        add(f"magnet_cowl_{i + 1}", CX(y, z, MAG_D / 2, BRK_X0, BRK_X0 + MAG_T), "magnet", G_COOL, bom="NOT IN BOM (ECO-7)")
    add("probe_TL_Q5MC2", probe(), "blue", G_COOL, bom="TH-05")
    for i, (x, z) in enumerate(PRB_SCREWS):
        s3(f"probe_{i + 1}", "+Y", (x, PRB[2], z), 20, "J24", "insert", 3.0)
        ins(f"probe_{i + 1}", "+Y", (x, PRB[3], z))
    return out


def flexible() -> list[Part]:
    """Filament tube and toolhead harness, drawn for X0 Z0 only. They bend in use, so they are not in the clash proof."""
    top = T + HL + P.EXTR["h"]
    sx, sy, sz = P.SPOOL_C
    ptfe = tube([(0, 0, top + 1), (-8, 4, top + 60), (-90, 40, top + 145), (-215, 95, top + 95), (sx + 10, 165, sz + 95)], 2.0)
    zt = T + HL - 4
    arm_top = T + P.ARM_BOTTOM + P.E_H
    ya = (P.ARM_FRONT_Y + P.ARM_BACK_Y) / 2
    harness = tube([(-27.5, 30.5, zt - 1), (-34, 33, zt + 45), (-62, 44, zt + 62), (-84, ya, arm_top + 22), (-90, ya, arm_top + 6.3), (-110, ya, arm_top + 5.0)], 3.0)
    return [Part("ptfe_tube", ptfe, "ptfe", G_EXTR, "toolhead", HEAD, meta={"source": "BUY", "bom": "TH-06", "flexible": True}, flexible=True),
            Part("toolhead_harness", harness, "belt", G_COOL, "toolhead", HEAD, meta={"source": "BUY", "bom": "ELE-08", "flexible": True}, flexible=True)]
