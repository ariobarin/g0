"""P180 Mini: 2040 frame, joints, earth bonds, feet, spool holder, PSU cradles, mains cover, control board.

Printed parts here: foot, spool_arm, psu_cradle, mains_cover, mcu_tray, mcu_lid, cable_clip.
All positions come from params.py. Local names in CAPITALS are derived from them once and reused by the other modules.
"""
from __future__ import annotations

from functools import lru_cache

import cadquery as cq

from p180_hw import (ARM, B, CONE, CX, CY, CZ, FAST, G_EXT, G_GUS, G_MCU, G_PSU, G_SPOOL, INSERT_L, M3_CB, M3_CLR, M5_CB, M5_CLR, P,
                     PX, PY, PZ, STATIC, Part, carve, fan_4010, fuse, insert_hole, insert_m3, nyloc, one_solid, point, profile_2040, screw, tnut, tube)

SL_LO, SL_HI = P.E_H / 2 - P.SLOT_OFF, P.E_H / 2 + P.SLOT_OFF      # slot heights on the 40 mm side of base members: 10, 30
BX = P.E_W / 2                                                     # Y beam side faces at X = +-BX
KEY_W, KEY_D = 5.7, 1.2                                            # T-slot alignment key: 0.25 mm play per side in a 6.2 mm slot
PT = P.PLATE_T

# --- positions that several parts share -----------------------------------------------------------
PSU_X0, PSU_Y0, PSU_Z0 = P.PSU_POS
PSU_X1, PSU_Y1, PSU_Z1 = PSU_X0 + P.PSU["w"], PSU_Y0 + P.PSU["l"], PSU_Z0 + P.PSU["h"]
CRADLE_Y = {"front": P.FEET["cradle front"][1], "rear": P.FEET["cradle rear"][1]}
CRADLE_W = 20.0
OUTRIGGER_X, FEET, FOOT_WEB = P.OUTRIGGER_X, P.FEET, P.FOOT_WEB


# =============================================================================
# 2040 members and bought joints
# =============================================================================
def extrusions() -> list[Part]:
    p = profile_2040
    beam = p(P.Y_BEAM_L).rotate((0, 0, 0), (1, 0, 0), 90).translate((0, -P.MOTOR_END, P.E_H / 2))
    spine = p(P.SPINE_L).rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 0, 1), 90).translate((P.SPINE_X0, P.TOWER_YC, P.E_H / 2))
    tower = p(P.TOWER_L).rotate((0, 0, 0), (0, 0, 1), 90).translate(((P.TOWER_X0 + P.TOWER_X1) / 2, P.TOWER_YC, P.TOWER_Z0))
    m = lambda l: {"source": "BUY", "bom": "FRM-01", "cut_mm": l}
    return [Part("extrusion_y_beam", beam, "extrusion", G_EXT, "base_tower", meta=m(P.Y_BEAM_L)),
            Part("extrusion_x_spine", spine, "extrusion", G_EXT, "base_tower", meta=m(P.SPINE_L)),
            Part("extrusion_z_tower", tower, "extrusion", G_EXT, "base_tower", meta=m(P.TOWER_L))]


def m5_slot(name, axis, at, along, l=8.0, stack=PT, glb="base_tower", motion=STATIC, joint="") -> list[Part]:
    """M5 screw plus hammer nut. at = point on the extrusion face under the screw, axis = into the slot."""
    s = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis[1]]
    k = -stack if axis[0] == "+" else stack
    seat = tuple(a + k * b for a, b in zip(at, s))
    meta = {"source": "BUY", "joint": joint, "size": f"M5x{l:g}", "past_mm": round(l - stack, 2), "into": "slot"}
    return [Part(f"M5x{l:g}_{name}", screw(axis, seat, 5, l), "screw", (FAST, "06a_M5_Screws"), glb, motion, meta=meta),
            Part(f"M5_Tnut_{name}", tnut(axis, at, 5, along), "zinc", (FAST, "06c_TNuts_Nuts_Inserts"), glb, motion, meta={"source": "BUY", "bom": "FAS-01"})]


def m3(name, axis, seat, l, joint, into, past, glb, motion=STATIC, mat="screw") -> Part:
    return Part(f"M3x{l:g}_{name}", screw(axis, seat, 3, l), mat, (FAST, "06b_M3_Screws"), glb, motion,
                meta={"source": "BUY", "joint": joint, "size": f"M3x{l:g}", "past_mm": past, "into": into})


def small(name, shape, glb, motion=STATIC, mat="zinc", **meta) -> Part:
    return Part(name, shape, mat, (FAST, "06c_TNuts_Nuts_Inserts"), glb, motion, meta={"source": "BUY", **meta})


CB_H = 13.3                                                        # hole from the corner: both M5 heads fit side by side


@lru_cache
def corner_bracket() -> cq.Workplane:
    """2020 cast bracket, legs on the X = 0 and Y = 0 planes, corner at the origin, width along Z centred."""
    leg, w = P.S["corner_bracket"]["leg"], P.S["corner_bracket"]["w"]
    b = fuse(B(0, 4, 0, leg, -w / 2, w / 2), B(0, leg, 0, 4, -w / 2, w / 2))
    for s in (-1, 1):
        z0, z1 = sorted((s * w / 2, s * (w / 2 - 2.6)))
        b = b.union(PZ([(0, 0), (leg, 0), (leg, 4), (4, leg), (0, leg)], z0, z1))
    return carve(b, CX(CB_H, 0, 2.7, -1, 5), CY(CB_H, 0, 2.7, -1, 5))


def joints() -> list[Part]:
    out: list[Part] = []
    # four brackets spine to Y beam, two in front of the spine and two behind it
    for side, y, sy in (("front", P.TOWER_Y0, -1), ("rear", P.TOWER_Y1, 1)):
        for z in (SL_LO, SL_HI):
            n = f"{side}_{'low' if z < 20 else 'high'}"
            b = corner_bracket().mirror("YZ")                                      # leg along -X
            b = b if sy > 0 else b.mirror("XZ")
            out.append(Part(f"corner_bracket_{n}", b.translate((-BX, y, z)), "motor_silver", G_EXT, "base_tower", meta={"source": "BUY", "bom": "FRM-03"}))
            out += m5_slot(f"bracket_{n}_beam", "+X", (-BX, y + sy * CB_H, z), "Y", joint="J29")
            out += m5_slot(f"bracket_{n}_spine", "-Y" if sy > 0 else "+Y", (-BX - CB_H, y, z), "X", joint="J29")
    t = corner_bracket().rotate((0, 0, 0), (1, 0, 0), 90).translate((P.TOWER_X1, P.TOWER_YC, P.E_H))   # legs +X and +Z
    out.append(Part("corner_bracket_tower", t, "motor_silver", G_EXT, "base_tower", meta={"source": "BUY", "bom": "FRM-03"}))
    out += m5_slot("bracket_tower_up", "-X", (P.TOWER_X1, P.TOWER_YC, P.E_H + CB_H), "Z", joint="J29")
    out += m5_slot("bracket_tower_foot", "-Z", (P.TOWER_X1 + CB_H, P.TOWER_YC, P.E_H), "X", joint="J29")
    # rear joint plate, 8 holes
    x0, x1, y0, y1, z0, z1 = P.STATIC["Back plate"]
    pl = B(x0, x1, y0, y1, z0, z1, 3.0, "|Y")
    xc, zc = (x0 + x1) / 2, P.E_H
    for sx in (-1, 1):
        for k, z in enumerate((zc - 30, zc - 10, zc + 10, zc + 30)):
            x = xc + sx * P.SLOT_OFF
            pl = pl.cut(CY(x, z, 2.7, y0 - 1, y1 + 1))
            out += m5_slot(f"backplate_{'LR'[sx > 0]}{k + 1}", "-Y", (x, P.TOWER_Y1, z), "X" if k < 2 else "Z", joint="J01")
    out.append(Part("joint_plate_2040", pl, "motor_silver", G_EXT, "base_tower", meta={"source": "BUY", "bom": "FRM-02"}))
    return out


def earth_bonds() -> list[Part]:
    """Five M5x6 with ring terminal and split washer straight on bare metal, and the green jumpers between them."""
    ring_t, lock_t = 0.8, 1.3
    lead = point(CZ(0, 0, 5.0, 0, ring_t).union(B(-3.2, 3.2, 3, 12, 0, ring_t)).union(CZ(0, 0, 2.2, 0, 9).rotate((0, 0, 0), (1, 0, 0), -90).translate((0, 11, 2.3)))
                 .cut(CZ(0, 0, 2.65, -1, 2)), "+Z", (0, 0, 0))
    wash = CZ(0, 0, 4.4, 0, lock_t).cut(CZ(0, 0, 2.6, -1, 3)).cut(B(-.4, .4, 2, 6, -1, 3))
    ty = P.TOWER_Y0
    # name, outward axis, point on the face, slot direction, turn of the ring tail about the screw
    spots = [("psu_fg", "-X", (-BX, -88.0, SL_HI), "Y", 90), ("beam", "-X", (-BX, 46.0, SL_HI), "Y", 90),
             ("spine_a", "-Y", (-47.0, ty, SL_HI), "X", 90), ("spine_b", "-Y", (-88.0, ty, SL_HI), "X", -90), ("tower", "+X", (P.TOWER_X1, P.TOWER_YC, 74.0), "Z", 0)]
    out = []
    for n, ax, at, along, turn in spots:
        inward = ("-" if ax[0] == "+" else "+") + ax[1]
        out.append(Part(f"earth_ring_{n}", point(lead.rotate((0, 0, 0), (0, 0, 1), turn), ax, at), "brass", G_PSU, "base_tower", meta={"source": "BUY", "bom": "ELE-12"}))
        d = {"X": (1, 0, 0), "Y": (0, 1, 0)}[ax[1]]
        s = 1 if ax[0] == "+" else -1
        out.append(Part(f"earth_lockwasher_{n}", point(wash, ax, tuple(a + s * ring_t * b for a, b in zip(at, d))), "zinc", (FAST, "06c_TNuts_Nuts_Inserts"), "base_tower", meta={"source": "BUY", "bom": "FAS-09"}))
        out += m5_slot(f"earth_{n}", inward, at, along, l=6.0, stack=ring_t + lock_t, joint="J12")
    return out


# =============================================================================
# Printed: foot
# =============================================================================
@lru_cache
def foot() -> cq.Workplane:
    """TPU foot, top at Z = 0, with a key into the 2040 slot (along Y) and the screw head well inside."""
    h = P.FOOT_H
    b = CZ(0, 0, 12.0, -h, 0).faces("<Z").chamfer(1.6)
    b = b.union(PY([(-KEY_W / 2, -.5), (KEY_W / 2, -.5), (KEY_W / 2, KEY_D - .4), (KEY_W / 2 - .4, KEY_D), (-KEY_W / 2 + .4, KEY_D), (-KEY_W / 2, KEY_D - .4)], -8.5, 8.5))
    return one_solid("foot", carve(b, CZ(0, 0, M5_CLR / 2, -h - 1, 3), CZ(0, 0, M5_CB / 2, -h - 1, -FOOT_WEB)))


def feet() -> list[Part]:
    out = []
    for name, (x, y) in FEET.items():
        n = name.replace(" ", "_")
        f = foot().rotate((0, 0, 0), (0, 0, 1), 90) if name.startswith("spine") else foot()
        out.append(Part(f"foot_{n}", f.translate((x, y, 0)), "tpu", G_GUS, "base_tower", printed="foot", meta={"source": "PRINT", "material": "TPU 95A"}))
        if name.startswith("cradle"):
            t = 5.0                                                               # ear thickness, see psu_cradle
            out.append(Part(f"M5x20_foot_{n}", screw("+Z", (x, y, -FOOT_WEB), 5, 20), "screw", (FAST, "06a_M5_Screws"), "electronics",
                            meta={"source": "BUY", "joint": "J10", "size": "M5x20", "past_mm": 20 - FOOT_WEB - t, "into": "nyloc_m5"}))
            out.append(small(f"M5_nyloc_foot_{n}", nyloc("+Z", (x, y, t), 5), "electronics", bom="FAS-08"))
        else:
            out += m5_slot(f"foot_{n}", "+Z", (x, y, 0), "X" if name.startswith("spine") else "Y", l=8.0, stack=FOOT_WEB, joint="J09")
    return out


# =============================================================================
# Printed: spool_arm. One X-Z profile extruded along Y, so arm, wall and spindle bend inside their layers
# =============================================================================
SP_R = 25.0                                                                       # spindle radius in the 55 mm bore
SP_ZC = P.SPOOL_C[2] + P.SPOOL["bore"] / 2 - SP_R                                 # spool hangs on the top of the spindle
SP_YA, SP_YB = P.TOWER_Y0 - PT, 2 * P.TOWER_YC - (P.TOWER_Y0 - PT)                # 75.5 .. 103.5, symmetric about the spool plane
SP_TIP = P.SPOOL_C[0] - P.SPOOL["w"] / 2 - 2.0
EAR_X1 = P.SPINE_X0 + 45.0
SPOOL_M5 = [(P.SPINE_X0 + 8.0, SL_LO), (P.SPINE_X0 + 8.0, SL_HI), (P.SPINE_X0 + 36.0, SL_LO), (P.SPINE_X0 + 36.0, SL_HI)]


@lru_cache
def spool_arm() -> cq.Workplane:
    xe, ty = P.SPINE_X0, P.TOWER_Y0
    # spindle: round top and bottom, cut flat where the print bed is; hollow for weight
    lip = CX(P.TOWER_YC, SP_ZC, SP_R + 4.0, SP_TIP - 5, SP_TIP - 1).faces("<X").chamfer(1.5).intersect(B(-400, 0, 0, 300, SP_ZC, 300))   # top half only: lift the spool 4.6 mm and slide it off
    sp = CX(P.TOWER_YC, SP_ZC, SP_R, SP_TIP - 5, xe - 2).union(lip)
    sp = sp.intersect(B(-400, 0, SP_YA, SP_YB, 0, 300))
    wall = PY([(xe - 6, 1), (xe, 1), (xe, P.E_H + .2), (xe + 4, P.E_H + .2), (xe + 4, 96), (xe - 1, 120), (xe - 1, SP_ZC + SP_R + 6), (xe - 6, SP_ZC + SP_R + 6)], SP_YA, SP_YB)
    brace = PY([(xe - 6.5, SP_ZC - SP_R - 9), (xe - 1, SP_ZC - SP_R - 9), (xe - 1, SP_ZC), (xe - 9, SP_ZC), (xe - 9, SP_ZC - SP_R - 6.5)], SP_YA, SP_YB)
    ear = B(xe - 6, EAR_X1, ty - PT, ty, 1, P.E_H - 1).edges("|Y and >X").fillet(6)
    foot_block = B(xe - 6, xe, ty - PT, SP_YB, 1, P.E_H + 1)
    b = fuse(wall, brace, sp, ear, foot_block)
    for z in (SL_LO, SL_HI):                                                      # keys into the front slots of the spine
        b = b.union(B(xe + .01, EAR_X1 - 7, ty - .3, ty + KEY_D, z - KEY_W / 2, z + KEY_W / 2, .4, ">Y and |X"))
    ya, yb = SP_YA + 5, SP_YB - 5                                                 # hollow core with a 45 deg roof (print direction is +Y)
    core = PX([(ya, SP_ZC - 15), (ya, SP_ZC + 15), (yb - 11, SP_ZC + 15), (yb, SP_ZC + 4), (yb, SP_ZC - 4), (yb - 11, SP_ZC - 15)], SP_TIP - 9, xe - 14)
    b = b.cut(core)
    b = b.cut(B(xe - 8, xe + 5, SP_YB - 4.6, SP_YB - 2.6, 46, 52)).cut(B(xe - 8, xe + 5, SP_YB - 9, SP_YB - 7, 46, 52))    # tie slots, PTFE and power lead
    for x, z in SPOOL_M5:
        b = b.cut(CY(x, z, M5_CLR / 2, ty - 9, ty + 4))
    return one_solid("spool_arm", b)


def spool_parts() -> list[Part]:
    x, y, z = P.SPOOL_C
    ro, w, bore = P.SPOOL["od"] / 2, P.SPOOL["w"], P.SPOOL["bore"] / 2
    out = [Part("spool_arm", spool_arm(), "charcoal", G_SPOOL, "spool", printed="spool_arm", meta={"source": "PRINT", "material": "PETG"})]
    for i, (sx, sz) in enumerate(SPOOL_M5):
        out += m5_slot(f"spool_arm_{i + 1}", "+Y", (sx, P.TOWER_Y0, sz), "X", joint="J07", glb="spool")
    # Bambu style reusable spool: two rims with windows on a hub
    hub = CX(y, z, bore + 12, x - w / 2 + 3, x + w / 2 - 3)
    for s in (-1, 1):
        a, b = sorted((x + s * w / 2, x + s * (w / 2 - 3)))
        rim = CX(y, z, ro, a, b).edges().chamfer(.6)
        for k in range(6):
            win = CX(y, z, ro - 12, a - 1, b + 1).cut(CX(y, z, bore + 24, a - 2, b + 2)).intersect(
                PX([(y, z), (y + 200, z - 62), (y + 200, z + 62)], a - 1, b + 1).rotate((0, y, z), (1, y, z), 60 * k + 30))
            rim = rim.cut(win)
        hub = hub.union(rim)
    hub = hub.cut(CX(y, z, bore, x - w, x + w)).clean()
    wind = CX(y, z, ro - 9, x - w / 2 + 3, x + w / 2 - 3).cut(CX(y, z, bore + 12, x - w, x + w))
    for k in range(1, 12):                                                        # shallow grooves so the wind reads as filament
        xx = x - w / 2 + 3 + k * (w - 6) / 12
        wind = wind.cut(CX(y, z, ro, xx - .35, xx + .35).cut(CX(y, z, ro - 9.6, xx - 1, xx + 1)))
    out.append(Part("bambu_spool_1kg", hub, "spool", G_SPOOL, "spool", meta={"source": "USER", "size": "200 x 68 mm"}))
    out.append(Part("filament_wind", wind, "filament", G_SPOOL, "spool", meta={"source": "USER"}))
    return out


# =============================================================================
# Printed: psu_cradle (x2). A closed ring, one X-Z profile extruded along Y
# =============================================================================
CR_X0, CR_X1, CR_T = PSU_X0 - 4.0, PSU_X1 + 4.0, 4.0
CR_TOP = P.STATIC["psu_cradle front"][5]
LOBE_X = {"L": CR_X0 - 4.0, "R": P.COVER_LUG_X}                                   # screw lobes for mains_cover; the right one clears the inlet flange
LOBE_Z = CR_TOP - 6.0
CR_M5 = (-6.0, 6.0)


@lru_cache
def psu_cradle() -> cq.Workplane:
    """Local Y = 0 at the front face, +Y to the rear, 20 mm deep."""
    w = CRADLE_W
    ring = B(CR_X0, CR_X1, 0, w, 0, CR_TOP, 2.0, "|Y")
    ring = ring.cut(B(PSU_X0 - .3, PSU_X1 + .3, -1, w + 1, PSU_Z0, PSU_Z1 + .3))
    ear = B(CR_X1 - 3, OUTRIGGER_X + 11, 0, w, 0, 5.0).edges("|Y and >X").chamfer(1.5)
    rib = PY([(CR_X1 - 1, 5), (CR_X1 + 4.5, 5), (CR_X1 - 1, 10.5)], 0, w)
    arm = B(BX, CR_X0 + 2, 0, w, 0, 20).cut(B(BX + PT, CR_X0, -1, w + 1, 3.2, 16.8, 2.4, "|Y"))
    b = fuse(ring, ear, rib, arm)
    for s, k in (("L", -1), ("R", 1)):
        x = LOBE_X[s]
        x0, x1 = sorted((x + k * 4.4, x + 5.0 if k < 0 else CR_X1 - 1.0))
        b = b.union(B(x0, x1, 0, w, LOBE_Z - 4.4, LOBE_Z + 4.4).edges("|Y").edges("<X" if k < 0 else ">X").chamfer(2.0))
    b = b.union(PY([(CR_X1 - 1, LOBE_Z - 11.4), (CR_X1 + 7, LOBE_Z - 3.4), (CR_X1 - 1, LOBE_Z - 3.4)], 0, w))          # brace under the long lobe, clear of the foot nut
    b = b.union(PX([(0, SL_LO - KEY_W / 2), (w, SL_LO - KEY_W / 2), (w, SL_LO + KEY_W / 2), (0, SL_LO + KEY_W / 2)], BX - KEY_D, BX + .5))
    cut = [B(OUTRIGGER_X - 3.1, OUTRIGGER_X + 3.1, -1, w + 1, -1, KEY_D + .3), CZ(OUTRIGGER_X, w / 2, M5_CLR / 2, -1, 8)]     # foot key groove and bolt
    for dy in CR_M5:
        cut += [CX(w / 2 + dy, SL_LO, M5_CLR / 2, 0, BX + 6), CX(w / 2 + dy, SL_LO, M5_CB / 2, CR_X0 - 3, CR_X0 + 5), CX(w / 2 + dy, SL_LO, M5_CB / 2, CR_X1 - 5, CR_X1 + 3)]
    for s in LOBE_X:
        cut.append(insert_hole("+Y", (LOBE_X[s], 0, LOBE_Z)))
    for x in (PSU_X0 + 25, (PSU_X0 + PSU_X1) / 2, PSU_X1 - 25):                   # weight and air windows in the roof
        cut.append(B(x - 9, x + 9, 5, w - 5, CR_TOP - 6, CR_TOP + 1, 4.9, "|Z"))
    return one_solid("psu_cradle", carve(b, *cut))


@lru_cache
def psu_body() -> dict[str, cq.Workplane]:
    """Mean Well LRS-200, case 207: 215 x 115 x 30, nine terminals at 9.5 mm, pin 1 (L) on the right."""
    x0, x1, y0, y1, z0, z1 = PSU_X0, PSU_X1, PSU_Y0, PSU_Y1, PSU_Z0, PSU_Z1
    case = B(x0, x1, y0, y1, z0, z1).edges("|Y and >Z").chamfer(1.0)
    pa, pb = P.PIN_X[9] - 6.2, P.PIN_X[1] + 6.2
    case = case.cut(B(pa - .1, pb + .1, y0 - 1, y0 + 16.8, z0 + 12, z1 + 1))
    for sx in range(9):                                                          # side and top vents
        case = case.cut(B(x0 + 24 + sx * 8, x0 + 28 + sx * 8, y1 - 120, y1 - 25, z1 - .6, z1 + 1))
    for mx, my in ((32.5, 32.5), (82.5, 32.5), (32.5, 182.5), (82.5, 182.5)):    # bottom M4, 3 mm deep: left empty on purpose
        case = case.cut(CZ(x1 - mx, y0 + my, 2.0, z0 - 1, z0 + P.PSU["case_thread_depth"]))
    ty = y0 + 9.3
    block = B(pa, pb, y0 + .6, y0 + 16.7, z0 + 12, z0 + 20)
    block = block.union(B(pa, pb, y0 + 14.8, y0 + 16.7, z0 + 12, z1 - 3))
    for n in range(0, 10):                                                       # moulded ribs between the terminals
        xr = P.PIN_X[1] + (0.5 - n) * P.PSU["terminal_pitch"]
        block = block.union(B(xr - .75, xr + .75, y0 + .6, y0 + 16.7, z0 + 12, z0 + 23.5))
    screws = None
    for n, xp in P.PIN_X.items():
        s = B(xp - 3.6, xp + 3.6, ty - 4.5, ty + 4.5, z0 + 20, z0 + 21).union(CZ(xp, ty, 3.0, z0 + 21, z0 + 23)).cut(B(xp - 3.2, xp + 3.2, ty - .4, ty + .4, z0 + 22.2, z0 + 24))
        screws = s if screws is None else screws.union(s)
    return {"case": case, "block": block.clean(), "screws": screws}


# =============================================================================
# Printed: mains_cover
# =============================================================================
CV_X0, CV_X1, CV_Y0, _, CV_Z0, CV_Z1 = P.COVER
CV_W = P.WALL
CV_Y1 = P.COVER[3]                                                                # the cradle face: no open strip over the terminals
IEC_YC = (CV_Y0 + CV_W + PSU_Y0) / 2 - 1.0
IEC_ZC = (CV_Z0 + CV_Z1) / 2
HOOD_Y = CV_Y1 + 9.0


@lru_cache
def mains_cover() -> cq.Workplane:
    """Box over the terminals and the back of the inlet. Prints on its front wall; every wall is a prism along Y."""
    x0, x1, y0, y1, z0, z1, w = CV_X0, CV_X1, CV_Y0, CV_Y1, CV_Z0, CV_Z1, CV_W
    b = B(x0, x1, y0, y1, z0, z1).edges("|Y").chamfer(2.0).faces("<Y").chamfer(1.2)
    b = b.cut(B(x0 + w, x1 - w, y0 + w, y1 + 1, z0 + w, z1 - w, 2.0, "|Y"))
    b = b.cut(B(PSU_X0 - .3, PSU_X1 + .3, PSU_Y0 - .3, y1 + 1, PSU_Z0 - .2, PSU_Z1 + .2))
    d = x1 - w - (CR_X1 - 1.0)                                                    # the inlet bay is wider than the cradle: close it behind the inlet with a 45 deg wall
    b = b.union(PZ([(x1 - 1, y1 - 3 - d), (x1 - w, y1 - 3 - d), (CR_X1 - 1.0, y1 - 3), (CR_X1 - 1.0, y1), (x1 - 1, y1)], z0 + 1, z1 - 1))
    b = b.union(B(x0 + 8, x1 - 8, y1 - 8, HOOD_Y, CR_TOP + .4, z1).edges("|Z and >Y").chamfer(4).cut(B(x0, x1, y1 - 9, y1, z0, z1 - w + .01)))  # hood over the cradle roof
    # wall between mains (pins 1 to 3) and 24 V (pins 4 to 9)
    mx = P.MAINS_WALL_X
    b = b.union(B(mx - 1.5, mx + 1.5, y0 + 1, PSU_Y0 - .4, z0 + .5, z1 - .5))
    top_rib = PSU_Z0 + 24.0
    b = b.union(PX([(PSU_Y0 - 1, top_rib), (y1 - .2, top_rib), (y1 - .2, z1 - 1), (PSU_Y0 - 1, z1 - 1)], mx - 1.5, mx + 1.5))
    # one finger between every pair of terminals, at the pitch of the terminal block, growing from the roof at 45 deg
    for n in range(1, 9):
        if n == 3:
            continue
        xf = (P.PIN_X[n] + P.PIN_X[n + 1]) / 2
        h = z1 - 1 - top_rib
        b = b.union(PX([(PSU_Y0 - 1 - h, z1 - 1), (PSU_Y0 - 1, top_rib), (y1 - .2, top_rib), (y1 - .2, z1 - 1)], xf - .8, xf + .8))
    # screw ears against the cradle, 45 deg underneath
    for s, k in (("L", -1), ("R", 1)):
        xe, xw = LOBE_X[s] + k * 4.6, (x0 + 1 if k < 0 else x1 - 1)
        d = abs(xe - xw)
        b = b.union(PZ([(xw, y1), (xe, y1), (xe, y1 - 3), (xw, y1 - 3 - d)], LOBE_Z - 4.6, LOBE_Z + 4.6))
        b = b.cut(CY(LOBE_X[s], LOBE_Z, M3_CLR / 2, y1 - 9, y1 + 1)).cut(CY(LOBE_X[s], LOBE_Z, M3_CB / 2, y1 - 40, y1 - 3))
    # inlet opening in the right wall; the roof of the opening is gabled so it prints without support
    L, W = P.IEC["cutout_l"], P.IEC["cutout_w"]
    ya, yb, za, zb = IEC_YC - L / 2, IEC_YC + L / 2, IEC_ZC - W / 2, IEC_ZC + W / 2
    b = b.cut(PX([(ya, za), (yb, za), (yb + 3.0, za + 3.0), (yb + 3.0, zb - 3.0), (yb, zb), (ya, zb)], x1 - w - 1, x1 + 1))
    b = b.cut(B(x1 - P.IEC["depth"], x1 - w, ya, yb + .5, za, zb))                 # finger 1-2 stops short of the inlet body
    # 24 V lead: round exit in the low-voltage side with a tie bridge; earth lead: small exit on the mains side
    ex, ez = x0 + 16.0, z0 + 12.0
    b = b.cut(CY(ex, ez, 4.5, y0 - 1, y0 + w + 1))
    b = b.union(B(ex - 9, ex + 9, y0 + w - .5, y0 + 15, z0 + w - .5, z0 + w + 4.0))
    for dx in (-7.2, 5.2):
        b = b.cut(B(ex + dx, ex + dx + 2.0, y0 + 9, y0 + 13, z0 - 1, z0 + w + 5))
    b = b.cut(CY(ex, ez, 4.5, y0 + w - 1, y0 + 20))
    b = b.cut(CY(mx + 6.5, z0 + 8, 2.2, y0 - 1, y0 + w + 1))
    return one_solid("mains_cover", b.clean())


def iec_inlet() -> dict[str, cq.Workplane]:
    """C14 inlet, fuse drawer and switch in one snap-in module; five blades point into the closed mains compartment."""
    L, W, D = P.IEC["cutout_l"] - .5, P.IEC["cutout_w"] - .5, P.IEC["depth"]
    x1, y, z = CV_X1, IEC_YC, IEC_ZC
    body = B(x1 - D + 7, x1, y - L / 2, y + L / 2, z - W / 2, z + W / 2)
    body = body.union(B(x1, x1 + 2.6, y - L / 2 - 4, y + L / 2 + 5, z - W / 2 - 3, z + W / 2 + 3).edges("|X").chamfer(2.5).faces(">X").chamfer(.8))
    sock = B(x1 - 14, x1 + 4, y - 20, y + 3.5, z - 8.5, z + 8.5).edges("|X and <Y").chamfer(4)
    body = body.cut(sock)
    pins = None
    for dz, dy in ((-5, -10.5), (5, -10.5), (0, -6.0)):
        p = B(x1 - 15, x1 - 1, y + dy - 2, y + dy + 2, z + dz - .9, z + dz + .9)
        pins = p if pins is None else pins.union(p)
    body = body.cut(B(x1 - 4, x1 + 4, y + 8.5, y + 21.5, z - 10.5, z + 10.5))
    body = body.cut(pins)
    rocker = B(x1 - 4, x1 + 2.2, y + 9, y + 21, z - 10, z + 10).edges("|Y and >X").chamfer(1.6)
    blades = None
    for dy, dz in ((-14, -7), (-14, 7), (-4, 0), (10, -6), (10, 6)):
        q = B(x1 - D, x1 - D + 7, y + dy - 3.15, y + dy + 3.15, z + dz - .4, z + dz + .4)
        blades = q if blades is None else blades.union(q)
    return {"body": body.clean(), "pins": pins, "rocker": rocker, "blades": blades}


def psu_parts() -> list[Part]:
    out = []
    yc = CRADLE_Y
    for k, y in yc.items():
        y0 = y - CRADLE_W / 2
        out.append(Part(f"psu_cradle_{k}", psu_cradle().translate((0, y0, 0)), "charcoal", G_GUS, "electronics", printed="psu_cradle", meta={"source": "PRINT", "material": "PETG"}))
        for i, dy in enumerate(CR_M5):
            out += m5_slot(f"cradle_{k}_{i + 1}", "-X", (BX, y + dy, SL_LO), "Y", joint="J05", glb="electronics")
    y0 = CV_Y1
    for s, x in LOBE_X.items():
        out.append(small(f"insert_m3_cover_{s}", insert_m3("+Y", (x, y0, LOBE_Z)), "electronics", mat="brass", bom="FAS-18"))
        out.append(m3(f"cover_{s}", "+Y", (x, y0 - 3, LOBE_Z), 8, "J26", "insert", 5.0, "electronics"))
    b = psu_body()
    buy = {"source": "BUY", "bom": "ELE-02"}
    out += [Part("psu_lrs200_case", b["case"], "psu", G_PSU, "electronics", meta=buy), Part("psu_terminal_block", b["block"], "motor", G_PSU, "electronics", meta=buy),
            Part("psu_terminal_screws", b["screws"], "zinc", G_PSU, "electronics", meta=buy),
            Part("mains_cover", mains_cover(), "teal", G_PSU, "electronics", printed="mains_cover", meta={"source": "PRINT", "material": "PETG V-0"})]
    q = iec_inlet()
    buy = {"source": "BUY", "bom": "ELE-03"}
    for n, m in (("body", "motor"), ("pins", "zinc"), ("rocker", "red"), ("blades", "zinc")):
        out.append(Part(f"iec_inlet_{n}", q[n], m, G_MCU, "electronics", meta=buy))
    return out


# =============================================================================
# Printed: mcu_tray and mcu_lid
# =============================================================================
MX0, MY0, MZ0 = P.MCU_POS
MX1, MY1 = MX0 + P.MCU["w"], MY0 + P.MCU["l"]
PCB_T = 1.6
MCU_BOX = P.STATIC["mcu_lid and fan"]                                             # x0, x1, y0, y1, z0, z1 with the fan
LID_TOP = MCU_BOX[5] - P.FAN["t"]
POST_X = (MX0 + MX1) / 2
POST_Y = (MY0 - 6.0, MY1 + 6.0)
POST_TOP = 24.0
TRAY_M5_Y = (MY0 - 13.5, MY1 + 13.5)
MFAN = (POST_X, (MY0 + MY1) / 2)


@lru_cache
def mcu_tray() -> cq.Workplane:
    x1 = -BX
    b = B(MX0 - 2, x1 - PT + 1, MY0 - 2, MY1 + 2, 4, 7, 3, "|Z")
    b = b.union(B(x1 - PT, x1, TRAY_M5_Y[0] - 7, TRAY_M5_Y[1] + 7, 4, 18).edges("|X and >Z").chamfer(4))
    b = b.union(PY([(x1 - PT - 5, 7), (x1 - PT, 7), (x1 - PT, 12)], MY0 - 2, MY1 + 2).cut(B(MX0 - 5, MX1 + .5, MY0 - 3, MY1 + 3, 9, 20)))
    b = b.union(PX([(TRAY_M5_Y[0] - 7, SL_LO - KEY_W / 2), (TRAY_M5_Y[1] + 7, SL_LO - KEY_W / 2), (TRAY_M5_Y[1] + 7, SL_LO + KEY_W / 2), (TRAY_M5_Y[0] - 7, SL_LO + KEY_W / 2)],
                   x1 - .5, x1 + KEY_D).edges("|Y and >X").chamfer(1.0))
    for x in (MX0 + 4, MX1 - 4):                                                  # four corner seats with a locating lip
        for y in (MY0 + 4, MY1 - 4):
            b = b.union(B(x - 4, x + 4, y - 4, y + 4, 6.5, MZ0))
            sx, sy = (-1 if x < POST_X else 1), (-1 if y < MFAN[1] else 1)
            b = b.union(B(*sorted((x + sx * 4.2, x + sx * 6)), y - 4, y + 4, 4, MZ0 + 3) if sx < 0 else B(x + 4.2, x + 5.6, y - 4, y + 4, 4, MZ0 + 3))
            b = b.union(B(x - 4, x + 4, *sorted((y + sy * 4.2, y + sy * 6)), 4, MZ0 + 3))
    for y in POST_Y:
        s = -1 if y < 0 else 1
        b = b.union(CZ(POST_X, y, 4.4, 4, POST_TOP)).union(B(POST_X - 4.4, POST_X + 4.4, *sorted((y, y - s * 6)), 4, 7))
        b = b.cut(insert_hole("-Z", (POST_X, y, POST_TOP)))
    for y in (MY0 + 22, MY0 + 42, MY0 + 62):                                      # floor windows: air reaches the back of the board
        b = b.cut(B(MX0 + 10, MX1 - 10, y - 6.5, y + 6.5, 0, 10, 4, "|Z"))
    for y in TRAY_M5_Y:
        b = b.cut(CX(y, SL_LO, M5_CLR / 2, x1 - 9, x1 + 3))
    return one_solid("mcu_tray", b.clean())


@lru_cache
def mcu_lid() -> cq.Workplane:
    x0, x1, y0, y1 = MX0 - 1.8, MX1 + 1.8, MCU_BOX[2], MCU_BOX[3]
    zt, w = LID_TOP, 1.8
    b = B(x0, x1, y0, y1, 25, zt, 4, "|Z").faces(">Z").chamfer(1.0).cut(B(x0 + w, x1 - w, y0 + w, y1 - w, 0, zt - 2.4, 2.4, "|Z"))
    for x in (MX0 + 1.0, MX1 - 1.0):                                              # corner legs hold the board down
        for y in (MY0 + 1.0, MY1 - 1.0):
            sx, sy = (1 if x < POST_X else -1), (1 if y < MFAN[1] else -1)
            leg = B(*sorted((x - sx * 1.4, x + sx * 5)), *sorted((y - sy * 1.4, y + sy * 5)), MZ0 + PCB_T, zt - 1)
            b = b.union(leg)
    lip = MZ0 + 3.5                                                               # legs stay 0.3 mm inside the lips of the tray
    for q in (B(x0 - 5, MX0 + .1, y0, y1, 0, lip), B(MX1 - .1, x1 + 5, y0, y1, 0, lip), B(x0, x1, y0, MY0 + .1, 0, lip), B(x0, x1, MY1 - .1, y1, 0, lip)):
        b = b.cut(q)
    for y in POST_Y:
        s = -1 if y < 0 else 1
        b = b.union(CZ(POST_X, y, 4.4, POST_TOP, zt).union(B(POST_X - 4.4, POST_X + 4.4, *sorted((y, y - s * 6)), POST_TOP + 1, zt)))
        b = b.cut(CZ(POST_X, y, M3_CLR / 2, 0, 60)).cut(CZ(POST_X, y, M3_CB / 2, POST_TOP + 3, 60))
    fx, fy = MFAN
    b = b.cut(CZ(fx, fy, 18.6, zt - 5, zt + 1))
    guard = None
    for a in (0, 90):                                                             # finger guard under the fan
        g = B(-19, 19, -1.1, 1.1, zt - 2.4, zt).rotate((0, 0, 0), (0, 0, 1), a + 45).translate((fx, fy, 0))
        guard = g if guard is None else guard.union(g)
    ring = CZ(fx, fy, 10.5, zt - 2.4, zt).cut(CZ(fx, fy, 8.3, 0, 60))
    b = b.union(guard.cut(CZ(fx, fy, 8.4, 0, 60))).union(ring)
    for sx, sy in ((-1, 1), (1, -1)):
        px, py = fx + sx * 16, fy + sy * 16
        b = b.union(CZ(px, py, 4.0, zt - 5.8, zt)).cut(insert_hole("-Z", (px, py, zt), 5.79)).cut(CZ(px, py, 1.6, 0, zt))
    return one_solid("mcu_lid", b.clean())


def mcu_parts() -> list[Part]:
    out = [Part("mcu_tray", mcu_tray(), "charcoal", G_MCU, "electronics", printed="mcu_tray", meta={"source": "PRINT", "material": "PETG"}),
           Part("mcu_lid", mcu_lid(), "teal", G_MCU, "electronics", printed="mcu_lid", meta={"source": "PRINT", "material": "PETG"})]
    pcb = B(MX0, MX1, MY0, MY1, MZ0, MZ0 + PCB_T, 2, "|Z")
    z = MZ0 + PCB_T
    chips = None
    for k in range(4):                                                            # four TMC2209 heat sinks
        c = B(MX0 + 14, MX0 + 24, MY0 + 12 + 16 * k, MY0 + 22 + 16 * k, z, z + 8)
        for f in range(3):
            c = c.cut(B(MX0 + 15.6 + 2.8 * f, MX0 + 16.9 + 2.8 * f, MY0, MY1, z + 2.5, z + 9))
        chips = c if chips is None else chips.union(c)
    conn = None
    for k in range(5):
        c = B(MX1 - 14, MX1 - 6, MY0 + 9 + 13.5 * k, MY0 + 20 + 13.5 * k, z, z + 7)
        conn = c if conn is None else conn.union(c)
    conn = conn.union(B(MX0 + 7.2, MX0 + 12, MY0 + 10, MY0 + 60, z, z + 6))
    usb = B(MX0 + 28, MX0 + 37, MY1 - 7, MY1 + .8, z, z + 3.2)
    buy = {"source": "BUY", "bom": "ELE-01"}
    out += [Part("skr_pico_pcb", pcb, "pcb", G_MCU, "electronics", meta=buy), Part("skr_pico_heatsinks", chips, "blue", G_MCU, "electronics", meta=buy),
            Part("skr_pico_connectors", conn, "white", G_MCU, "electronics", meta=buy), Part("skr_pico_usb", usb, "zinc", G_MCU, "electronics", meta=buy)]
    out.append(Part("mcu_fan_4010", fan_4010().translate((*MFAN, LID_TOP)), "fan", G_MCU, "electronics", meta={"source": "BUY", "bom": "TH-07"}))
    for i, y in enumerate(TRAY_M5_Y):
        out += m5_slot(f"mcu_tray_{i + 1}", "+X", (-BX, y, SL_LO), "Y", joint="J06", glb="electronics")
    for i, y in enumerate(POST_Y):
        out.append(small(f"insert_m3_mcu_{i + 1}", insert_m3("-Z", (POST_X, y, POST_TOP)), "electronics", mat="brass", bom="FAS-18"))
        out.append(m3(f"mcu_lid_{i + 1}", "-Z", (POST_X, y, POST_TOP + 3), 8, "J25", "insert", 5.0, "electronics"))
    for i, (sx, sy) in enumerate(((-1, 1), (1, -1))):
        px, py = MFAN[0] + sx * 16, MFAN[1] + sy * 16
        out.append(small(f"insert_m3_mcu_fan_{i + 1}", insert_m3("-Z", (px, py, LID_TOP)), "electronics", mat="brass", bom="FAS-18"))
        out.append(m3(f"mcu_fan_{i + 1}", "-Z", (px, py, LID_TOP + 10), 16, "J22", "insert", 6.0, "electronics"))
    return out


# =============================================================================
# Printed: cable_clip (x8)
# =============================================================================
@lru_cache
def cable_clip() -> cq.Workplane:
    """Drawn on a slot facing +Z that runs along Y; 8 mm long, prints on its side as one profile."""
    leg = [(-2.9, 0), (-2.9, -2.0), (-4.0, -2.3), (-3.1, -4.6), (-1.7, -4.6), (-1.7, 0)]
    b = PY(leg, -4, 4).union(PY([(-x, z) for x, z in leg], -4, 4)).union(B(-6.5, 6.5, -4, 4, 0, 1.8))
    c = CY(0, 6.3, 5.6, -4, 4).cut(CY(0, 6.3, 4.0, -5, 5)).cut(PY([(0, 6.3), (4.2, 14), (-4.2, 14)], -5, 5))
    return one_solid("cable_clip", b.union(c).cut(CY(0, 6.3, 4.0, -5, 5)).clean())


def cable_clips() -> list[Part]:
    """Eight clips along the wiring: two on the arm, three on the tower, one on the spine, two on the Y beam."""
    c = cable_clip()
    along_x = c.rotate((0, 0, 0), (0, 0, 1), 90)
    top = P.BED_TOP + P.ARM_BOTTOM + P.E_H
    ya = (P.ARM_FRONT_Y + P.ARM_BACK_Y) / 2
    spots = [("arm_1", along_x.translate((-90, ya, top)), ARM), ("arm_2", along_x.translate((10, ya, top)), ARM)]
    up = point(c.rotate((0, 0, 0), (0, 0, 1), 90), "+X", (0, 0, 0))                # slot along Z, facing +X
    for i, z in enumerate((130, 215, 300)):
        spots.append((f"tower_{i + 1}", up.translate((P.TOWER_X1, P.TOWER_YC, z)), STATIC))
    spots.append(("spine_1", along_x.translate((-62, P.TOWER_YC, P.E_H)), STATIC))
    side = point(c, "-X", (0, 0, 0))
    spots += [("beam_1", side.translate((-BX, 128.0, SL_HI)), STATIC), ("beam_2", side.translate((-BX, 152.0, SL_HI)), STATIC)]
    return [Part(f"cable_clip_{n}", s, "teal", G_GUS, "xz_arm" if m == ARM else "base_tower", m, printed="cable_clip", meta={"source": "PRINT", "material": "PETG"}) for n, s, m in spots]


def parts() -> list[Part]:
    return [*extrusions(), *joints(), *earth_bonds(), *feet(), *spool_parts(), *psu_parts(), *mcu_parts(), *cable_clips()]
