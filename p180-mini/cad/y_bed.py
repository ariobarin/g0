"""P180 Mini: Y axis. Rail, belt drive, carriage, tray and heated bed. Also the drive parts shared with the X arm.

Printed parts here: motor_mount (x2), belt_end_cap (x2), y_belt_spacer.

Drive frame used for both axes ("one part, turned over"):
    n  out of the 2040 face that carries the belt          n = 0 on the face
    a  along the 2040, motor end positive                  a = 0 at the volume centre
    v  across the 40 mm side, drive side positive          v = 0 on the centre line
"""
from __future__ import annotations

from functools import lru_cache

import cadquery as cq

from p180_hw import (ARM, B, BED, CX, CY, CZ, FAST, G_BED, G_GUS, G_X, G_YRAIL, GT2_BACK, GT2_TIP, GT2_TOOTH, HEX, M3_CB, M3_CLR, M5_CLR, P,
                     PX, PY, PZ, STATIC, Part, carve, csk, fuse, gt2_wheel, hexnut_m3, mgn12_rail, mgn12h, nema17, nyloc, one_solid, point,
                     rail_holes, screw, tnut)
from frame_base import BX, KEY_D, KEY_W, m3, m5_slot, small

AM, AI, VD = P.DRIVE_MOTOR_AT, -P.DRIVE_IDLER_AT, P.DRIVE_OFFSET
WEB_N0, WEB_N1 = P.MOTOR_FACE - P.PLATE_T, P.MOTOR_FACE
BELT_N = P.BELT_FROM_FACE
R_PITCH = P.PUL["pitch_d"] / 2
Q = P.MOT["hole_spacing"] / 2


def to_y(w: cq.Workplane) -> cq.Workplane:
    """Drive frame -> Y axis: n = +X on the right face of the Y beam, a = +Y, v = +Z."""
    return w.translate((BX, 0, P.E_H / 2))


def to_x(w: cq.Workplane) -> cq.Workplane:
    """Drive frame -> X axis: n = -Y on the front face of the arm, a = -X, v = -Z (a half turn about the diagonal)."""
    return w.rotate((0, 0, 0), (1, -1, 0), 180).translate((0, P.ARM_FRONT_Y, P.BED_TOP + P.ARM_C))


# =============================================================================
# Printed: motor_mount
# =============================================================================
MM_A0, MM_A1 = 128.0, -P.MOTOR_END
MM_M5_A = (136.5, 147.2, 157.9, 168.6)                                            # 10.7 mm apart: the T-nuts are 10 mm long
MM_V0 = -19.0
SLOT_FREE, SLOT_BELT = -P.SLOT_OFF, P.SLOT_OFF


@lru_cache
def motor_mount() -> cq.Workplane:
    """U channel: flange on the 2040, end wall, motor web. Prints with v up, so the belt pull stays inside every layer."""
    top = VD + P.M_HALF
    lip = VD - R_PITCH - 1.0 - 1.6                                               # flange stays under the lower belt strand
    web = B(WEB_N0, WEB_N1, MM_A0, MM_A1, MM_V0, top).cut(PX([(MM_A0 - 1, lip + 4), (MM_A0 - 1, top + 1), (MM_A0 + 7, top + 1), (MM_A0 + 7, lip + 12)], WEB_N0 - 1, WEB_N1 + 1))
    end = B(0, WEB_N1, 174.7, MM_A1, MM_V0, top)
    flange = B(0, P.PLATE_T, MM_A0, MM_A1, MM_V0, lip)
    rib = B(0, WEB_N1, MM_A0, MM_A0 + 3.5, MM_V0, lip)
    b = fuse(web, end, flange, rib)
    # R3 inner corners of the channel, all parallel to v
    r = 3.0
    for n, a, sn, sa, v1 in ((P.PLATE_T, 174.7, 1, -1, lip), (WEB_N0, 174.7, -1, -1, top), (P.PLATE_T, MM_A0 + 3.5, 1, 1, lip), (WEB_N0, MM_A0 + 3.5, -1, 1, lip)):
        f = B(*sorted((n, n + sn * r)), *sorted((a, a + sa * r)), MM_V0, v1).cut(CZ(n + sn * r, a + sa * r, r, MM_V0 - 1, v1 + 1))
        b = b.union(f)
    b = b.edges("|Z and >Y").chamfer(1.5)
    k = SLOT_FREE
    b = b.union(PY([(.3, k - KEY_W / 2), (-KEY_D, k - KEY_W / 2 + 1.2), (-KEY_D, k + KEY_W / 2 - .4), (-KEY_D + .4, k + KEY_W / 2), (.3, k + KEY_W / 2)], MM_A0 + 1, MM_A1 - 2))
    cut = [CX(AM, VD, P.PUL["flange_d"] / 2 + 3.25, WEB_N0 - 1, WEB_N1 + 1)]
    # flat-topped roof on the big bore so it prints without support
    cut.append(PX([(AM - 7.96, VD + 7.96), (AM - 4.6, VD + 11.32), (AM + 4.6, VD + 11.32), (AM + 7.96, VD + 7.96)], WEB_N0 - 1, WEB_N1 + 1))
    for sa in (-Q, Q):
        for sv in (-Q, Q):
            cut += [CX(AM + sa, VD + sv, M3_CLR / 2, WEB_N0 - 1, WEB_N1 + 1), CX(AM + sa, VD + sv, M3_CB / 2, WEB_N0 - 8, WEB_N0)]
    for a in MM_M5_A:
        cut += [CX(a, k, M5_CLR / 2, -3, P.PLATE_T + 1), CX(a, k - 1.0, 4.6, WEB_N0 - 1, WEB_N1 + 1)]     # driver and head pass through the web
        cut.append(CX(a, k, 4.9, P.PLATE_T, WEB_N0))                                                     # head room in corners
    # tie bridge for the motor lead on the end wall
    cut += [B(8, 11.5, 173, 182, top - 9, top - 7), B(8, 11.5, 173, 182, top - 15, top - 13)]
    return one_solid("motor_mount", carve(b, *cut))


# =============================================================================
# Printed: belt_end_cap
# =============================================================================
CAP_A0, CAP_A1 = -150.0, -P.CAP_START
CAP_V0, CAP_V1 = 0.0, 27.0
CAP_N1 = BELT_N + P.IDL["h"] / 2 + 5.0                                           # outer cheek: 5 mm
IDL_N0, IDL_N1 = BELT_N - P.IDL["h"] / 2, BELT_N + P.IDL["h"] / 2
NUT_N = CAP_N1 - 18.5                                                            # J11 stack
CAP_FL0, CAP_FL1 = -P.E_W - P.PLATE_T, -P.E_W
CAP_M5_A = (-104.0, -117.0)
CAP_STROKE = 4.0


@lru_cache
def belt_end_cap() -> cq.Workplane:
    """Closed clevis for the idler that slides on the 2040 end. Prints with v up."""
    b = B(CAP_FL0, CAP_N1, CAP_A0, CAP_A1, CAP_V0, CAP_V1)
    b = b.edges("|Z and <Y").chamfer(4.0).faces(">Z").edges("<Y").chamfer(2.0)
    ch = P.IDL["flange_d"] / 2 + 0.6
    b = b.cut(B(IDL_N0 - .5, IDL_N1 + .5, AI - ch, CAP_A1 + 1, VD - ch, VD + ch))
    for n0, n1 in ((IDL_N0 - .6, IDL_N0), (IDL_N1, IDL_N1 + .6)):                 # bosses touch the bearing ring only, no washers
        b = b.union(CX(AI, VD, 4.0, n0, n1))
    fl = B(CAP_FL0, CAP_FL1, CAP_A1 - 1, -95.0, CAP_V0, 19.0).edges("|X and >Y").chamfer(3.0)
    k = SLOT_BELT
    fl = fl.union(PY([(CAP_FL1 - .3, k - KEY_W / 2), (CAP_FL1 + KEY_D, k - KEY_W / 2 + 1.2), (CAP_FL1 + KEY_D, k + KEY_W / 2 - .4), (CAP_FL1 + KEY_D - .4, k + KEY_W / 2),
                      (CAP_FL1 - .3, k + KEY_W / 2)], -124.5, -96.0))
    cheek = B(.25, 2.6, CAP_A1 - 1, -107.0, CAP_V0, k + KEY_W / 2)                # behind the belt: second key, stops the cap from turning
    cheek = cheek.union(PY([(.5, k - KEY_W / 2), (-KEY_D, k - KEY_W / 2 + 1.7), (-KEY_D, k + KEY_W / 2), (.5, k + KEY_W / 2)], CAP_A1 - 1, -107.0))
    b = fuse(b, fl, cheek)
    # R3 where flange and cheek leave the body
    cut = [CX(AI, VD, 2.6, CAP_FL0 - 1, CAP_N1 + 1), HEX("+X", (CAP_FL0 - 1, AI, VD), 8.25, NUT_N - CAP_FL0 + 1, 30.0)]
    for a in CAP_M5_A:                                                            # slotted: slide outward to tension
        cut += [CX(a, k, M5_CLR / 2, CAP_FL0 - 1, 0 - 15), CX(a + CAP_STROKE, k, M5_CLR / 2, CAP_FL0 - 1, -15),
                B(CAP_FL0 - 1, -15, a, a + CAP_STROKE, k - M5_CLR / 2, k + M5_CLR / 2)]
    b = carve(b, *cut)
    # badge on the v = 0 face: the top of the cap on the X arm, out of sight underneath on the Y beam, so it never reads upside down
    t = cq.Workplane("XY").text("G0-180", 6.5, -0.8, kind="bold", combine=False).val()                                # 21 mm on the 24 mm face
    t = cq.Workplane(obj=t).rotate((0, 0, 0), (1, -1, 0), 180).translate(((CAP_FL0 + CAP_N1) / 2, (CAP_A0 + CAP_A1) / 2, CAP_V0))
    return one_solid("belt_end_cap", b.cut(t).clean())


def drive_parts(axis: str) -> list[Part]:
    """Motor, pulley, idler, belt, mount and cap for one axis, already in the machine frame."""
    to, g, glb, mot = {"Y": (to_y, G_YRAIL, "y_bed", STATIC), "X": (to_x, G_X, "xz_arm", ARM)}[axis]
    along = axis
    out: list[Part] = []
    out.append(Part(f"motor_mount_{axis}", to(motor_mount()), "charcoal", g, glb, mot, printed="motor_mount", meta={"source": "PRINT", "material": "PETG"}))
    out.append(Part(f"belt_end_cap_{axis}", to(belt_end_cap()), "teal", g, glb, mot, printed="belt_end_cap", meta={"source": "PRINT", "material": "PETG"}))
    for n, s, m in nema17(f"motor_{axis}"):
        out.append(Part(n, to(point(s, "-X", (WEB_N1, AM, VD))), m, g, glb, mot, meta={"source": "BUY", "bom": "MOT-10"}))
    pul = gt2_wheel(P.PUL["flange_d"], P.PUL["h"], P.PUL["belt_centre_from_end"])
    out.append(Part(f"pulley_{axis}", to(point(pul, "+X", (P.PULLEY_GAP, AM, VD))), "aluminium", g, glb, mot, meta={"source": "BUY", "bom": "MOT-04"}))
    idl = gt2_wheel(P.IDL["flange_d"], P.IDL["h"], P.IDL["h"] / 2, 6.5)
    out.append(Part(f"idler_{axis}", to(point(idl, "+X", (IDL_N0, AI, VD))), "aluminium", g, glb, mot, meta={"source": "BUY", "bom": "MOT-05"}))

    def hw(name, shape, mat, sub, **meta):
        out.append(Part(name, to(shape), mat, (FAST, sub), glb, mot, meta={"source": "BUY", **meta}))
    for i, (sa, sv) in enumerate(((-Q, -Q), (Q, -Q), (-Q, Q), (Q, Q))):
        hw(f"M3x8_motor_{axis}_{i + 1}", screw("+X", (WEB_N0, AM + sa, VD + sv), 3, 8), "screw", "06b_M3_Screws", joint="J17", size="M3x8", past_mm=4.0, into="nema17")
    for i, a in enumerate(MM_M5_A):
        hw(f"M5x8_mount_{axis}_{i + 1}", screw("-X", (P.PLATE_T, a, SLOT_FREE), 5, 8), "screw", "06a_M5_Screws", joint="J02", size="M5x8", past_mm=4.0, into="slot")
        hw(f"M5_Tnut_mount_{axis}_{i + 1}", tnut("-X", (0, a, SLOT_FREE), 5, "Y"), "zinc", "06c_TNuts_Nuts_Inserts", bom="FAS-01")
    for i, a in enumerate(CAP_M5_A):
        hw(f"M5x8_cap_{axis}_{i + 1}", screw("+X", (CAP_FL0, a, SLOT_BELT), 5, 8), "screw", "06a_M5_Screws", joint="J03", size="M5x8", past_mm=4.0, into="slot")
        hw(f"M5_Tnut_cap_{axis}_{i + 1}", tnut("+X", (CAP_FL1, a, SLOT_BELT), 5, "Y"), "zinc", "06c_TNuts_Nuts_Inserts", bom="FAS-01")
    hw(f"M5x30_idler_{axis}", screw("-X", (CAP_N1, AI, VD), 5, 30), "screw", "06a_M5_Screws", joint="J11", size="M5x30", past_mm=11.5, into="nyloc_m5")
    hw(f"M5_nyloc_idler_{axis}", nyloc("-X", (NUT_N, AI, VD), 5, 30.0), "zinc", "06c_TNuts_Nuts_Inserts", bom="FAS-08")
    return out


def belt_loop(clamp_v: int, a_clamp: float, gap: float = 1.0) -> cq.Workplane:
    """Open belt in the drive frame. clamp_v = +1 / -1: strand that ends in the clamp (upper / lower in v); ends meet at a_clamp.

    The web is a smooth band. Teeth are drawn where they matter for the fit: inside the clamp.
    """
    ri, ro, w = R_PITCH - GT2_TIP, R_PITCH + GT2_BACK, P.S["belt_gt2"]["w"] / 2

    def race(r):
        s = cq.Workplane("YZ").moveTo(AI, VD - r).lineTo(AM, VD - r).threePointArc((AM + r, VD), (AM, VD + r)).lineTo(AI, VD + r).threePointArc((AI - r, VD), (AI, VD - r)).close()
        return s.extrude(2 * w).translate((BELT_N - w, 0, 0))
    b = race(ro).cut(race(ri))
    v0, v1 = sorted((VD + clamp_v * (ri - GT2_TOOTH - 1), VD + clamp_v * (ro + 1)))
    b = b.cut(B(BELT_N - w - 1, BELT_N + w + 1, a_clamp - gap / 2, a_clamp + gap / 2, v0, v1))
    for s in (-1, 1):
        for k in range(6):
            b = b.union(tooth(a_clamp + s * (1.7 + 2 * k), clamp_v, BELT_N - w, BELT_N + w, 0.0))
    return b.clean()


def tooth(a: float, side: int, n0: float, n1: float, grow: float) -> cq.Workplane:
    """One GT2 tooth (or its groove, grow > 0) pointing to the inside of the loop."""
    ri = R_PITCH - GT2_TIP
    f = lambda d: VD + side * (ri - d)
    return PX([(a - .65 - grow, f(-.05)), (a - .45 - grow, f(GT2_TOOTH + grow)), (a + .45 + grow, f(GT2_TOOTH + grow)), (a + .65 + grow, f(-.05))], n0, n1)


def clamp_slot(side: int, a0: float, a1: float, a_clamp: float, n0: float, n1: float) -> cq.Workplane:
    """Toothed slot for the belt ends, in the drive frame; 0.1 mm clearance round the belt."""
    c = 0.1
    v0, v1 = sorted((VD + side * (R_PITCH - GT2_TIP - c * .5), VD + side * (R_PITCH + GT2_BACK + c)))
    s = B(n0, n1, a0 - 1, a1 + 1, v0, v1)
    k = 0
    while a_clamp + 1.7 + 2 * k < max(a1, -a0) + 1:
        for sg in (-1, 1):
            a = a_clamp + sg * (1.7 + 2 * k)
            if a0 - 1 < a < a1 + 1:
                s = s.union(tooth(a, side, n0, n1, c))
        k += 1
    return s


# =============================================================================
# Printed: y_belt_spacer
# =============================================================================
SP_X0, SP_X1 = P.BEDG["y_belt_spacer"][0], P.BEDG["y_belt_spacer"][1]
LUG_X0 = P.BEDG["Y belt lug"][0]
LUG_Z0 = 34.0
CARR_TOP = P.E_H + P.RAIL["assembly_h"]


@lru_cache
def y_belt_spacer() -> cq.Workplane:
    """Drawn in the machine frame at Y = 0. Prints on its right face: belt slot opens upward, belt pull lies in the layers."""
    L = P.RAIL["carriage_l"] / 2
    b = B(SP_X0, SP_X1, -L, L, CARR_TOP, P.TRAY_Z)
    b = b.edges("|Z and <X").chamfer(3.0)
    lug = B(LUG_X0, SP_X1, -P.LUG_HALF, P.LUG_HALF, LUG_Z0, CARR_TOP + 1)
    gus = PX([(-L + 2, CARR_TOP + .1), (-P.LUG_HALF - .1, CARR_TOP - 5), (-P.LUG_HALF + 1, CARR_TOP - 5), (P.LUG_HALF - 1, CARR_TOP - 5), (P.LUG_HALF + .1, CARR_TOP - 5), (L - 2, CARR_TOP + .1)], LUG_X0, SP_X1)
    b = fuse(b, lug, gus)
    slot = to_y(clamp_slot(+1, -P.LUG_HALF, P.LUG_HALF, 0.0, 2.0, BELT_N + 3.1))
    b = b.cut(slot)
    q = P.RAIL["bolt_pattern"] / 2
    for x in (-q, q):
        for y in (-q, q):
            b = b.cut(CZ(x, y, M3_CLR / 2, CARR_TOP - 1, P.TRAY_Z + 1))
    # strain relief for the moving bed lead: two tie slots through the plate between the screws
    for y in (-3.6, 1.6):
        b = b.cut(B(-9.5, -4.5, y, y + 2.0, CARR_TOP - 1, P.TRAY_Z + 1))
    b = b.cut(B(-9.5, -4.5, -3.7, 3.7, CARR_TOP - .01, CARR_TOP + 1.4))
    return one_solid("y_belt_spacer", b.clean())


# =============================================================================
# Bed stack
# =============================================================================
def bed_stack() -> list[Part]:
    out: list[Part] = []
    carr = mgn12h().rotate((0, 0, 0), (0, 0, 1), 90).translate((0, 0, P.E_H))
    out.append(Part("carriage_Y", carr, "carriage", G_BED, "y_bed", BED, meta={"source": "BUY", "bom": "MOT-02"}))
    out.append(Part("y_belt_spacer", y_belt_spacer(), "teal", G_BED, "y_bed", BED, printed="y_belt_spacer", meta={"source": "PRINT", "material": "ASA"}))
    tx, ty, hh = P.TRAY["x"], P.TRAY["y"], P.TRAY["hole_half"]
    tray = B(-tx / 2, tx / 2, -ty / 2, ty / 2, P.TRAY_Z, P.TRAY_Z + P.TRAY["t"], 6, "|Z")
    for k in range(4):                                                            # lightening windows of the bought tray
        w = PZ([(-46, -80), (46, -80), (14, -34), (-14, -34)], P.TRAY_Z - 1, P.TRAY_Z + 9).edges("|Z").fillet(4)
        tray = tray.cut(w.rotate((0, 0, 0), (0, 0, 1), 90 * k))
    q = P.RAIL["bolt_pattern"] / 2
    for x in (-q, q):
        for y in (-q, q):
            tray = tray.cut(CZ(x, y, M3_CLR / 2, 0, 100))
            n = f"{'LR'[x > 0]}{'FB'[y > 0]}"
            top, tw = P.TRAY_Z + P.TRAY["t"], P.J16_WASHER                        # the washer keeps the screw off the end of the 3.5 mm thread
            out.append(small(f"M3_washer_y_carriage_{n}", CZ(x, y, 3.5, top, top + tw).cut(CZ(x, y, 1.6, top - 1, top + 2)), "y_bed", BED, bom="FAS-19"))
            out.append(m3(f"y_carriage_{n}", "-Z", (x, y, top + tw), 12, "J16", "carriage", 3.0 - tw, "y_bed", BED))
    bx, by = P.BED["x"], P.BED["y"]
    bed = B(-bx / 2, bx / 2, -by / 2, by / 2, P.BED_Z, P.BED_Z + P.BED["t"], 4, "|Z")
    sheet = B(-P.SHEET["x"] / 2, P.SHEET["x"] / 2, -P.SHEET["y"] / 2, P.SHEET["y"] / 2, P.BED_Z + P.BED["t"], P.BED_TOP, 6, "|Z")
    top = P.BED_Z + P.BED["t"]
    for x in (-hh, hh):
        for y in (-hh, hh):
            tray = tray.cut(CZ(x, y, M3_CLR / 2, 0, 100))
            bed = bed.cut(CZ(x, y, 1.6, 0, 100)).cut(point(cq.Workplane(obj=cq.Solid.makeCone(3.1, 1.6, 1.75)), "-Z", (x, y, top)))
            n = f"{'LR'[x > 0]}{'FB'[y > 0]}"
            out.append(Part(f"M3x20csk_bed_{n}", csk("-Z", (x, y, top), 20), "screw", (FAST, "06b_M3_Screws"), "y_bed", BED,
                            meta={"source": "BUY", "joint": "J19", "size": "M3x20 countersunk", "past_mm": 6.2, "into": "nyloc_m3"}))
            for k in range(2):
                out.append(small(f"M3_nut_spacer_{n}_{k + 1}", hexnut_m3((x, y, P.TRAY_Z + P.TRAY["t"] + 2.4 * k)), "y_bed", BED, bom="FAS-17"))
            out.append(small(f"M3_nyloc_bed_{n}", nyloc("-Z", (x, y, P.TRAY_Z), 3), "y_bed", BED, bom="FAS-16"))
    out.append(Part("y_tray_aluminium", tray, "aluminium", G_BED, "y_bed", BED, meta={"source": "BUY", "bom": "BED-02"}))
    out.append(Part("heated_bed_186", bed, "bed", G_BED, "y_bed", BED, meta={"source": "BUY", "bom": "BED-01"}))
    out.append(Part("pei_steel_sheet", sheet, "pei", G_BED, "y_bed", BED, meta={"source": "BUY", "bom": "BED-03"}))
    out.append(Part("thermal_cutoff_117C", CX(30, P.BED_Z - 2.0, 2.0, -40, -28).union(CX(30, P.BED_Z - 2.0, .5, -52, -16)), "zinc", G_BED, "y_bed", BED, meta={"source": "BUY", "bom": "ELE-06"}))
    return out


def y_static() -> list[Part]:
    out = [Part("rail_Y_mgn12_250", mgn12_rail(P.RAIL_Y_L).rotate((0, 0, 0), (0, 0, 1), 90).translate((0, 0, P.E_H)), "steel", G_YRAIL, "y_bed", meta={"source": "BUY", "bom": "MOT-01"})]
    seat = P.E_H + P.RAIL["rail_web_under_head"]
    for i, y in enumerate(rail_holes(P.RAIL_Y_L)[::2]):
        out.append(m3(f"rail_Y_{i + 1}", "-Z", (0, y, seat), 8, "J13", "slot_m3", 4.5, "y_bed"))
        out.append(small(f"M3_Tnut_rail_Y_{i + 1}", tnut("-Z", (0, y, P.E_H), 3, "Y"), "y_bed", bom="FAS-02"))
    out += drive_parts("Y")
    # the belt is drawn with the bed at Y = 0; its clamped ends travel with the bed, the band itself stays where it is
    out.append(Part("belt_Y_gt2", to_y(belt_loop(+1, 0.0)), "belt", G_YRAIL, "y_bed", meta={"source": "BUY", "bom": "MOT-03"}))
    return out


def parts() -> list[Part]:
    return [*y_static(), *bed_stack()]
