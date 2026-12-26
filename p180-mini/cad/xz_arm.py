"""P180 Mini: Z tower drive and the X cantilever.

Printed parts here: z_motor_mount, z_bracket, z_top_cap (motor_mount and belt_end_cap come from y_bed, turned over).
Arm parts are drawn at nozzle height Z = 0, that is, shifted up by BED_TOP.
"""
from __future__ import annotations

import math
from functools import lru_cache

import cadquery as cq

from p180_hw import (ARM, B, CX, CY, CZ, G_GUS, G_X, G_Z, M3_CB, M3_CLR, M5_CB, M5_CLR, P, PX, PY, PZ, STATIC, Part, carve, fuse, mgn12_rail, mgn12h,
                     nema17, nyloc, one_solid, point, profile_2040, rail_holes, tnut)
from frame_base import KEY_D, KEY_W, SL_HI, m3, m5_slot, small
from y_bed import belt_loop, drive_parts, to_x

T = P.BED_TOP
Q = P.MOT["hole_spacing"] / 2
YC, ZMX = P.TOWER_YC, P.ZM_X
NUT_R = P.NUT["bolt_circle"] / 2
NUT_PTS = [(ZMX - NUT_R, YC), (ZMX + NUT_R, YC), (ZMX, YC - NUT_R), (ZMX, YC + NUT_R)]


# =============================================================================
# Printed: z_motor_mount
# =============================================================================
ZW0, ZW1 = P.TOWER_YC + P.M_HALF + .35, P.TOWER_YC + P.M_HALF + 4.35             # rear wall behind the motor
ZM_X0 = ZMX - P.M_HALF
ZM_FL_TOP = 107.0
ZM_M5_TOWER = (86.5, 100.0)
ZM_M5_SPINE = (-193.0, -171.0)


@lru_cache
def z_motor_mount() -> cq.Workplane:
    """Fork plate over the motor, flange on the tower, wall down to the spine. One X-Z profile per depth, prints on the rear wall."""
    z0, z1 = P.ZM_FACE_Z, P.ZM_FACE_Z + P.PLATE_T
    tx, y0 = P.TOWER_X0, P.TOWER_YC - P.M_HALF
    plate = B(ZM_X0, tx, y0, ZW1, z0, z1)
    flange = B(tx - P.PLATE_T, tx, P.TOWER_Y0 + .5, ZW1, z0, ZM_FL_TOP).edges("|X and >Z and <Y").chamfer(5)
    fil = PY([(tx - P.PLATE_T, z1), (tx - P.PLATE_T - 3, z1), (tx - P.PLATE_T, z1 + 3)], P.TOWER_Y0 + .5, ZW1)
    wall = B(ZM_X0, tx - 3.0, ZW0, ZW1, 12, z1).union(PZ([(tx - 3.1, ZW1), (tx, ZW1), (tx, ZW0 + 3.4), (tx - 3.1, ZW0)], z0, z1))
    wall = wall.cut(PY([(ZMX - 13, 48), (ZMX + 13, 48), (ZMX + 13, 60), (ZMX + 4, 69), (ZMX - 4, 69), (ZMX - 13, 60)], ZW0 - 1, ZW1 + 1))    # motor air
    wall = wall.union(PX([(ZW0 + .5, z0 + .5), (ZW0 - 3.0, z0 + .5), (ZW0 - 3.0, z0), (ZW0 + .5, z0)], ZM_X0, tx - 3))
    gus = PX([(ZW1, z1 - .5), (ZW1, z1 + 14), (ZW1 - 4, z1 + 14), (ZW1 - 18, z1 - .5)], ZM_X0, ZM_X0 + 4)                             # stiffens the fork at its free side
    pad = B(ZM_X0, tx - 3.0, P.TOWER_Y1, ZW1, 12, P.E_H - 1).edges("|Y").chamfer(3)
    b = fuse(plate, flange, fil, wall, gus, pad)
    b = b.union(B(ZM_X0 + 4, tx - 7, P.TOWER_Y1 - KEY_D, P.TOWER_Y1 + .5, SL_HI - KEY_W / 2, SL_HI + KEY_W / 2, .5, "<Y and |X"))
    b = b.union(PZ([(tx - .5, YC - KEY_W / 2), (tx + KEY_D, YC - KEY_W / 2), (tx + KEY_D, YC + KEY_W / 2 - 1.2), (tx - .5, YC + KEY_W / 2 + .5)], z0 + 1, ZM_FL_TOP - 2))
    r = P.MOT["pilot_d"] / 2 + .25                                                # open fork: the motor slides in from the front, spine in place
    cut = [CZ(ZMX, YC, r, z0 - 1, z1 + 1), B(ZMX - r, ZMX + r, y0 - 1, YC, z0 - 1, z1 + 1)]
    for sx in (-Q, Q):
        for sy in (-Q, Q):
            cut += [CZ(ZMX + sx, YC + sy, M3_CLR / 2, z0 - 1, z1 + 1), CZ(ZMX + sx, YC + sy, M3_CB / 2, z1, ZM_FL_TOP)]      # head and hex key from above
    for z in ZM_M5_TOWER:
        cut.append(CX(YC, z, M5_CLR / 2, tx - 9, tx + 2))
    for x in ZM_M5_SPINE:
        cut += [CY(x, SL_HI, M5_CLR / 2, P.TOWER_Y1 - 3, ZW1 + 1), CY(x, SL_HI, M5_CB / 2, P.TOWER_Y1 + P.PLATE_T, ZW1 + 1)]
    return one_solid("z_motor_mount", carve(b, *cut))


# =============================================================================
# Printed: z_bracket
# =============================================================================
ZB_X1 = P.ARMG["z_bracket arm flange"][1]
LOBE = P.ARMG["z_bracket nut lobe"]
STEM_W, STEM_T, LOBE_RIB = P.ZB_PLATE_W, P.ZB_PLATE_T, P.ZB_RIB
ZP_X0, ZP_X1 = P.Z_RAIL_X - STEM_W / 2, P.Z_RAIL_X + STEM_W / 2
ZP_Y0 = P.Z_CARR_TOP_Y - STEM_T                                                   # the extra 5.5 mm grows forward, above and below the arm
ARM_GAP = 0.6                                                                     # between arm and channel: room to tram the arm
ARM_M5 = P.ARM_SCREWS


def _corner(k, dx: float, dy: float, dz: float) -> cq.Workplane:
    """Tetrahedron with its right-angled corner at k and three edges along the axes."""
    a, x, y, z = (cq.Vector(*k), cq.Vector(k[0] + dx, k[1], k[2]), cq.Vector(k[0], k[1] + dy, k[2]), cq.Vector(k[0], k[1], k[2] + dz))
    f = [cq.Face.makeFromWires(cq.Wire.makePolygon([*t, t[0]])) for t in ((a, x, y), (a, y, z), (a, z, x), (x, y, z))]
    return cq.Workplane(obj=cq.Solid.makeSolid(cq.Shell.makeShell(f)))


@lru_cache
def z_bracket() -> cq.Workplane:
    """Plate on both Z carriages with a channel for the arm and the nut lobe behind it.

    Prints on its left end (X = -197). The arm bends the plate and the nut bends the lobe in the plane of the layers, and the
    channel is a plain wall profile without a roof. There is no slot key on purpose: the arm is trammed level with the bed in the
    screw clearance and in the 0.6 mm gap of the channel.
    """
    y0, y1, x0 = P.ARM_BACK_Y, P.Z_CARR_TOP_Y, LOBE[0]
    z0, z1 = T + P.ARM_C - P.PAIR_L / 2, T + P.ARM_C + P.PAIR_L / 2
    za, zb = T + P.ARM_BOTTOM, T + P.ARM_BOTTOM + P.E_H
    b = B(x0, ZB_X1, y0, y1, za - 2, zb + 2)
    for z, e, s in ((zb, z1, 1), (za, z0, -1)):                                   # 45 deg up from the print bed to the full 60 mm
        xr = ZP_X1 if s > 0 else min(ZP_X1, -P.SHEET["x"] / 2 - P.ZB_BED_GAP)                # the lower half passes beside the bed with 3 mm to spare
        b = b.union(PY([(x0, z - s), (x0, z + s * 2), (ZP_X0, e), (xr - 4, e), (xr, e - s * 4), (xr, z - s)], ZP_Y0, y1))
    c = 1.0                                                                       # channel with broken corners
    b = b.cut(PX([(ZP_Y0 - 1, za - ARM_GAP), (y0 - c, za - ARM_GAP), (y0, za - ARM_GAP + c), (y0, zb + ARM_GAP - c), (y0 - c, zb + ARM_GAP), (ZP_Y0 - 1, zb + ARM_GAP)], x0 - 1, ZP_X1 + 1))
    lz0, lz1 = T + LOBE[4] - P.BED_TOP, T + LOBE[5] - P.BED_TOP
    lobe = B(x0, LOBE[1], y1 - .5, LOBE[3], lz0, lz1).edges("|Z and >Y").chamfer(8.0)
    r = LOBE_RIB
    rib = PX([(y1 - .5, lz0 + .5), (y1 + r, lz0 + .5), (y1 + r, lz0), (y1, lz0 - r), (y1 - .5, lz0 - r)], x0, x0 + 6.0)      # 6 x 25 rib on the print bed
    gus = _corner((P.TOWER_X0 - P.PLATE_T - .5, y1 - .5, lz0 + .5), -(r + 1), r + 1, -(r + 1))                              # its partner grows at 45 deg in X, Y and Z
    b = fuse(b, lobe, rib, gus)
    rb, rh = P.NUT["body_d"] / 2 + .8, 2.2                                        # brass nut floats +-0.8 mm, its screws +-0.7 mm
    cut = [CZ(ZMX, YC, rb, lz0 - 1, lz1 + 1), B(ZMX - NUT_R, ZMX + NUT_R, YC - 1.2, YC + 1.2, lz0 - 1, lz1 + 1)]
    q = rb * math.sqrt(.5)
    for s in (-1, 1):                                                             # holes beside the bore run into it under a slope, so nothing starts in mid-air
        cut.append(PZ([(ZMX, YC), (ZMX, YC + s * (NUT_R + .9)), (ZMX + 2.0, YC + s * (NUT_R + .9)), (ZMX + q, YC + s * q), (ZMX + q, YC)], lz0 - 1, lz1 + 1))
    for x, y in NUT_PTS:
        cut += [CZ(x, y, rh, lz0 - 1, lz1 + 1), CZ(x, y, 3.6, lz0 - 9, lz0)]       # room for the lock nut and its driver under the lobe
    for x, z in ARM_M5:
        cut.append(CY(x, T + z, M5_CLR / 2, y0 - 1, y1 + 1))
    for x, z in z_carriage_pts():
        cut += [CY(x, z, M3_CLR / 2, ZP_Y0 - 1, y1 + 1), CY(x, z, M3_CB / 2, ZP_Y0 - 1, y1 - 5.0)]
    for x in (ZP_X1 - 14, ZP_X1 - 7):                                             # tie slots for the arm harness on the plate head
        cut.append(B(x, x + 2.2, ZP_Y0 - 1, y1 + 1, z1 - 9, z1 - 4.5))
    return one_solid("z_bracket", carve(b, *cut))


def z_carriage_pts() -> list[tuple[float, float]]:
    q = P.RAIL["bolt_pattern"] / 2
    return [(P.Z_RAIL_X + sx * q, T + P.ARM_C + c * P.Z_CARR_SPACING / 2 + sz * q) for c in (-1, 1) for sz in (-1, 1) for sx in (-1, 1)]


# =============================================================================
# Printed: z_top_cap. The end stop of the Z axis
# =============================================================================
ZC_X0, ZC_X1, ZC_Y0, _, ZC_Z0, ZC_Z1 = P.STATIC["z_top_cap lip"]
ZC_LEG = P.STATIC["z_top_cap saddle"][4]
ZC_FREE_X = (P.TOWER_X0 + P.TOWER_X1) / 2 - P.SLOT_OFF                            # the front slot of the tower that carries no rail
ZC_M5 = [("+Y", (ZC_FREE_X, P.TOWER_Y0, ZC_LEG + 8.0)), ("+X", (P.TOWER_X0, YC, ZC_LEG + 8.0)), ("-X", (P.TOWER_X1, YC, ZC_LEG + 8.0))]


@lru_cache
def z_top_cap() -> cq.Workplane:
    """Cap over the end of the tower. Its front lip ends 1 mm below the end of the Z rail, so the upper carriage meets plastic before it can leave the rail.

    Prints upside down: lip and three legs stand on the 8 mm roof. A carriage that pushes up presses the layers of the lip together.
    """
    tx0, tx1, ty0, ty1, tz = P.TOWER_X0, P.TOWER_X1, P.TOWER_Y0, P.TOWER_Y1, P.TOWER_Z1
    b = fuse(B(ZC_X0, ZC_X1, ZC_Y0, ty1, tz, ZC_Z1).edges("|Z").chamfer(2.0).faces(">Z").chamfer(.8),
             B(ZC_X0, ZC_X1, ZC_Y0, ty0, ZC_Z0, tz + 1).edges("|Z and <Y").chamfer(2.0),
             B(ZC_X0, tx0, ty0 - 1, ty1, ZC_LEG, tz + 1).edges("|Z and >Y and <X").chamfer(2.0), B(tx1, ZC_X1, ty0 - 1, ty1, ZC_LEG, tz + 1).edges("|Z and >Y and >X").chamfer(2.0),
             B(ZC_X0, P.Z_RAIL_X - P.RAIL["carriage_w"] / 2 - 1.5, ty0 - P.CAP_T, ty0, ZC_LEG, tz + 1))
    cut = [B(P.Z_RAIL_X - 6.4, P.Z_RAIL_X + 6.4, ty0 - P.RAIL["rail_h"] - .5, ty0 + 1, ZC_Z0 - 1, P.Z_RAIL_Z1 + .4)]                     # room for the last millimetre of the rail
    for ax, (x, y, z) in ZC_M5:
        web = P.PLATE_T
        cut += ([CY(x, z, M5_CLR / 2, y - 9, y + 1), CY(x, z, M5_CB / 2, y - 9, y - web)] if ax[1] == "Y" else
                [CX(y, z, M5_CLR / 2, x - 9, x + 1), CX(y, z, M5_CB / 2, x - 9, x - web)] if ax == "+X" else
                [CX(y, z, M5_CLR / 2, x - 1, x + 9), CX(y, z, M5_CB / 2, x + web, x + 9)])
    return one_solid("z_top_cap", carve(b, *cut))


# =============================================================================
# Assembly
# =============================================================================
def z_parts() -> list[Part]:
    out: list[Part] = []
    zc = (P.Z_RAIL_Z0 + P.Z_RAIL_Z1) / 2
    to_z = lambda w: point(w.rotate((0, 0, 0), (0, 0, 1), 90), "-Y", (P.Z_RAIL_X, P.TOWER_Y0, 0))     # rail along Z, facing the front
    out.append(Part("rail_Z_mgn12_300", to_z(mgn12_rail(P.RAIL_Z_L)).translate((0, 0, zc)), "steel", G_Z, "base_tower", meta={"source": "BUY", "bom": "MOT-01"}))
    seat = P.TOWER_Y0 - P.RAIL["rail_web_under_head"]
    for i, z in enumerate(rail_holes(P.RAIL_Z_L)[::2]):
        out.append(m3(f"rail_Z_{i + 1}", "+Y", (P.Z_RAIL_X, seat, zc + z), 8, "J13", "slot_m3", 4.5, "base_tower"))
        out.append(small(f"M3_Tnut_rail_Z_{i + 1}", tnut("+Y", (P.Z_RAIL_X, P.TOWER_Y0, zc + z), 3, "Z"), "base_tower", bom="FAS-02"))
    for n, s, m in nema17("motor_Z"):
        out.append(Part(n, s.translate((ZMX, YC, P.ZM_FACE_Z)), m, G_Z, "base_tower", meta={"source": "BUY", "bom": "MOT-10"}))
    out.append(Part("z_motor_mount", z_motor_mount(), "charcoal", G_Z, "base_tower", printed="z_motor_mount", meta={"source": "PRINT", "material": "PETG"}))
    for i, (sx, sy) in enumerate(((-Q, -Q), (Q, -Q), (-Q, Q), (Q, Q))):
        out.append(m3(f"motor_Z_{i + 1}", "-Z", (ZMX + sx, YC + sy, P.ZM_FACE_Z + P.PLATE_T), 8, "J17", "nema17", 4.0, "base_tower"))
    for i, z in enumerate(ZM_M5_TOWER):
        out += m5_slot(f"zmount_tower_{i + 1}", "+X", (P.TOWER_X0, YC, z), "Z", joint="J04")
    for i, x in enumerate(ZM_M5_SPINE):
        out += m5_slot(f"zmount_spine_{i + 1}", "-Y", (x, P.TOWER_Y1, SL_HI), "X", joint="J04")
    out.append(Part("z_top_cap", z_top_cap(), "teal", G_Z, "base_tower", printed="z_top_cap", meta={"source": "PRINT", "material": "PETG"}))
    for i, (ax, at) in enumerate(ZC_M5):
        out += m5_slot(f"z_top_cap_{i + 1}", ax, at, "Z", joint="J28")
    # rigid coupler 5 to 8 mm, D14 L25, two set-screw holes per side
    cz0, cz1, cr = P.COUP_Z0, P.COUP_Z1, P.COUP["d"] / 2
    c = CZ(ZMX, YC, cr, cz0, cz1).edges().chamfer(.5).cut(CZ(ZMX, YC, 2.5, cz0 - 1, P.SCREW_Z0)).cut(CZ(ZMX, YC, 4.0, P.SCREW_Z0, cz1 + 1))
    for z in (cz0 + 5, cz1 - 5):
        c = c.cut(CY(ZMX, z, 1.5, YC - 10, YC - 2))
    out.append(Part("coupler_5_8", c, "aluminium", G_Z, "base_tower", meta={"source": "BUY", "bom": "MOT-09"}))
    # lead screw: core with ring grooves at coarse pitch, thread represented, not cut (2 mm lead)
    ls = CZ(ZMX, YC, 4.0, P.SCREW_Z0, P.SCREW_Z1).edges(">Z").chamfer(1.0)
    out.append(Part("leadscrew_TR8x2_250", ls, "steel", G_Z, "base_tower", meta={"source": "BUY", "bom": "MOT-06", "thread": "TR8x2, modelled at nominal diameter"}))
    return out


def arm_parts() -> list[Part]:
    out: list[Part] = []
    ya = (P.ARM_FRONT_Y + P.ARM_BACK_Y) / 2
    arm = profile_2040(P.ARM_L).rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 0, 1), 90).translate((P.MOTOR_END, ya, T + P.ARM_C))
    out.append(Part("extrusion_x_arm", arm, "extrusion", G_X, "xz_arm", ARM, meta={"source": "BUY", "bom": "FRM-01", "cut_mm": P.ARM_L}))
    zx = T + P.X_RAIL_C
    out.append(Part("rail_X_mgn12_250", point(mgn12_rail(P.RAIL_X_L), "-Y", (0, P.ARM_FRONT_Y, zx)), "steel", G_X, "xz_arm", ARM, meta={"source": "BUY", "bom": "MOT-01"}))
    for i, x in enumerate(rail_holes(P.RAIL_X_L)[::2]):
        out.append(m3(f"rail_X_{i + 1}", "+Y", (x, P.ARM_FRONT_Y - P.RAIL["rail_web_under_head"], zx), 8, "J13", "slot_m3", 4.5, "xz_arm", ARM))
        out.append(small(f"M3_Tnut_rail_X_{i + 1}", tnut("+Y", (x, P.ARM_FRONT_Y, zx), 3, "X"), "xz_arm", ARM, bom="FAS-02"))
    out += drive_parts("X")
    # lower strand (v = +) of the turned drive carries the toolhead
    out.append(Part("belt_X_gt2", to_x(belt_loop(+1, X_CLAMP_A)), "belt", G_X, "xz_arm", ARM, meta={"source": "BUY", "bom": "MOT-03"}))
    out.append(Part("z_bracket", z_bracket(), "teal", G_X, "xz_arm", ARM, printed="z_bracket", meta={"source": "PRINT", "material": "ASA"}))
    for i, (x, z) in enumerate(ARM_M5):
        out += m5_slot(f"arm_{i + 1}", "-Y", (x, P.ARM_BACK_Y, T + z), "X", l=12.0, stack=P.Z_BRACKET_T, glb="xz_arm", motion=ARM, joint="J08")
    for c, s in ((-1, "low"), (1, "high")):
        w = point(mgn12h().rotate((0, 0, 0), (0, 0, 1), 90), "-Y", (P.Z_RAIL_X, P.TOWER_Y0, T + P.ARM_C + c * P.Z_CARR_SPACING / 2))
        out.append(Part(f"carriage_Z_{s}", w, "carriage", G_Z, "xz_arm", ARM, meta={"source": "BUY", "bom": "MOT-02"}))
    for i, (x, z) in enumerate(z_carriage_pts()):
        out.append(m3(f"z_carriage_{i + 1}", "+Y", (x, P.Z_CARR_TOP_Y - 5.0, z), 8, "J14", "carriage", 3.0, "xz_arm", ARM))
    # brass flange nut on top of the lobe, screws from above, nyloc below
    n0 = T + P.NUT_OFF
    nut = CZ(ZMX, YC, P.NUT["flange_d"] / 2, n0, n0 + P.NUT["flange_t"]).union(CZ(ZMX, YC, P.NUT["body_d"] / 2, n0 - P.NUT_BELOW, n0 + .1)).cut(CZ(ZMX, YC, 4.0, n0 - 20, n0 + 20))
    lobe_t = LOBE[5] - LOBE[4]
    for i, (x, y) in enumerate(NUT_PTS):
        nut = nut.cut(CZ(x, y, 1.75, n0 - 1, n0 + 9))
        out.append(m3(f"znut_{i + 1}", "-Z", (x, y, n0 + P.NUT["flange_t"]), 16, "J18", "nyloc_m3", 6.5, "xz_arm", ARM))
        out.append(small(f"M3_nyloc_znut_{i + 1}", nyloc("-Z", (x, y, n0 - lobe_t), 3, 30.0 if y == YC else 0.0), "xz_arm", ARM, bom="FAS-16"))
    out.append(Part("nut_TR8x2_brass", nut, "brass", G_Z, "xz_arm", ARM, meta={"source": "BUY", "bom": "MOT-08"}))
    return out


X_CLAMP_A = -3.5                                                                  # belt ends meet at X = +3.5, middle of the clamp on the toolhead plate


def parts() -> list[Part]:
    return [*z_parts(), *arm_parts()]
