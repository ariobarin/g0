"""P180 Mini: single source of truth for the geometry.

Cantilevered bed-slinger. Units mm. X=0, Y=0 is the centre of the print volume.
Z=0 is the underside of the base extrusions (the feet go down from there).
+X right, +Y rear, +Z up. Bought-part sizes come from ../bom/component_specs.json.

Run:  python cad/params.py     prints every check, exits 1 if one fails.
The checks use bounding boxes and simple beam formulas. They do not replace CAD or a prototype.
"""
import itertools
import json
import math
import pathlib
import sys

S = json.loads((pathlib.Path(__file__).resolve().parent.parent / "bom" / "component_specs.json").read_text(encoding="utf-8"))
RAIL, EXT, MOT, PUL, IDL = S["rail_mgn12h"], S["extrusion_2040"], S["nema17_34"], S["pulley_20t"], S["idler_20t_toothed"]
BED, SHEET, TRAY, PSU, MCU = S["bed"], S["steel_sheet"], S["y_tray"], S["psu_lrs_200_24"], S["skr_pico"]
SCREW, NUT, COUP, HOT, EXTR = S["leadscrew_tr8x2"], S["nut_t8"], S["coupler"], S["hotend_tz_v6"], S["extruder_hgx_lite"]
FAN, BLOW, PROBE, SPOOL, IEC = S["fan_4010"], S["blower_5015"], S["probe_tlq5"], S["spool"], S["iec_inlet"]

# --- Print volume ---------------------------------------------------------------
BUILD = (180.0, 180.0, 180.0)
HX, HY, HZ = BUILD[0] / 2, BUILD[1] / 2, BUILD[2]
E_W, E_H, M_HALF = EXT["w"], EXT["h"], MOT["face"] / 2

# --- Cut list (2040, ordered cut to length; no sawing) ----------------------------
Y_BEAM_L, ARM_L, SPINE_L, TOWER_L = 305.0, 305.0, 200.0, 310.0
CUT_2040 = {"Y beam": Y_BEAM_L, "X arm": ARM_L, "X spine": SPINE_L, "Z tower": TOWER_L}
RAIL_X_L, RAIL_Y_L, RAIL_Z_L = 250.0, 250.0, 300.0
RAILS = {"X": RAIL_X_L, "Y": RAIL_Y_L, "Z": RAIL_Z_L}
CARRIAGES = {"X": 1, "Y": 1, "Z": 2}
Z_CARR_SPACING = 70.0

# --- Belt drives: X and Y are the same assembly, turned over -----------------------
PLATE_T = 4.0                 # printed web under M5 heads and under motor screws
BELT_END = 125.0              # 2040 ends flush with the 250 mm rail at the idler end
MOTOR_END = -180.0            # other end of the 2040 (mirrored for Y: motor at the rear)
DRIVE_MOTOR_AT = 156.0        # motor axis from the volume centre
DRIVE_IDLER_AT = 138.0        # idler axis, past the end of the 2040
DRIVE_OFFSET = 13.0           # pulley axis from the 2040 centre line, across its 40 mm side
BELT_FROM_FACE = 6.5          # belt centre plane from the 2040 face
PULLEY_GAP = BELT_FROM_FACE - PUL["belt_centre_from_end"]
MOTOR_FACE = 1.0 + MOT["shaft_l"]          # motor face from the 2040 face; the shaft tip stops 1 mm short
CAP_START = 126.0
SLOT_OFF = EXT["slot_spacing"] / 2

# --- Bed stack ---------------------------------------------------------------------
Y_SPACER_T, BED_SPACER = 5.0, 4.8          # printed spacer; two M3 nuts
Z_RAIL_Y_TOP = E_H + RAIL["rail_h"]
TRAY_Z = E_H + RAIL["assembly_h"] + Y_SPACER_T
BED_Z = TRAY_Z + TRAY["t"] + BED_SPACER
BED_TOP = BED_Z + BED["t"] + SHEET["t"]    # nozzle height at Z = 0

# --- Toolhead and arm, relative to the nozzle tip ------------------------------------
TH_PLATE_T = 5.0
PLATE_FRONT_Y = 20.0
X_CARR_TOP_Y = PLATE_FRONT_Y + TH_PLATE_T
ARM_FRONT_Y = X_CARR_TOP_Y + RAIL["assembly_h"]
ARM_BACK_Y = ARM_FRONT_Y + E_W
ARM_BOTTOM = 12.0
ARM_C = ARM_BOTTOM + E_H / 2
X_RAIL_C = ARM_C + SLOT_OFF
X_DRIVE_Z = ARM_C - DRIVE_OFFSET
TH_HALF_W = 30.4              # widest point on the motor side (probe)
TH_PLATE_HALF = 22.0
LUG_HALF = 15.0

# --- Tower, Z axis --------------------------------------------------------------------
Z_BRACKET_T = 8.5
Z_CARR_TOP_Y = ARM_BACK_Y + Z_BRACKET_T
TOWER_Y0 = Z_CARR_TOP_Y + RAIL["assembly_h"]
TOWER_Y1 = TOWER_Y0 + E_W
TOWER_YC = (TOWER_Y0 + TOWER_Y1) / 2
TOWER_X1 = -118.0
TOWER_X0 = TOWER_X1 - E_H
Z_RAIL_X = TOWER_X1 - SLOT_OFF
TOWER_Z0, TOWER_Z1 = E_H, E_H + TOWER_L
SPINE_X1, SPINE_X0 = -E_W / 2, -E_W / 2 - SPINE_L
PAIR_L = Z_CARR_SPACING + RAIL["carriage_l"]
Z_TRAVEL = RAIL_Z_L - PAIR_L
Z_OVER = (Z_TRAVEL - HZ) / 2
Z_STOP = HZ + Z_OVER - 1.0       # nozzle height at which the upper Z carriage meets z_top_cap, 1 mm before the rail ends
Z_RAIL_Z0 = BED_TOP + ARM_C - PAIR_L / 2 - Z_OVER
Z_RAIL_Z1 = Z_RAIL_Z0 + RAIL_Z_L
Z_STOP_FACE = Z_RAIL_Z1 - 1.0     # underside of the stop lip of z_top_cap
CAP_T = 8.0                       # legs of z_top_cap, counterbored to PLATE_T under the screw heads
ZM_X = TOWER_X0 - 2.85 - M_HALF
ZM_FACE_Z = E_H + MOT["body_l"]
SCREW_Z0 = ZM_FACE_Z + MOT["shaft_l"]
SCREW_Z1 = SCREW_Z0 + SCREW["l"]
COUP_Z0, COUP_Z1 = SCREW_Z0 - COUP["l"] / 2, SCREW_Z0 + COUP["l"] / 2
NUT_OFF = 50.6                # underside of the nut flange above the nozzle
NUT_BELOW = NUT["l"] - NUT["flange_t"]

# z_bracket (ECO-5, ECO-8): plate from the arm to each Z carriage, ribs under the nut lobe, screws into the arm
ZB_PLATE_W, ZB_PLATE_T, ZB_RIB = 60.0, 14.0, 25.0
ZB_BED_GAP = 3.0                  # the lower half of the plate passes this far beside the steel sheet
ARM_SCREWS = [(-174.0, ARM_C - SLOT_OFF), (-151.5, ARM_C - SLOT_OFF), (-106.5, ARM_C - SLOT_OFF), (-106.5, ARM_C + SLOT_OFF)]
J16_WASHER = next(j for j in S["screw_joints"] if j["id"] == "J16")["washer"]

# --- Electronics, spool, feet ------------------------------------------------------------
FOOT_H = 12.0
PSU_POS = (36.0, -85.0, 4.0)                     # low corner; terminals face front, pins 1 to 3 on the right
MCU_POS = (-73.0, -65.0, 10.0)
SPOOL_C = (-256.0, TOWER_YC, 110.0)
OUTRIGGER_X = PSU_POS[0] + PSU["w"] + 14.0        # ECO-1: foot bolt beside the PSU, not under it
FOOT_WEB = 4.0                                   # ECO-2: plastic under the foot screw head
FEET = {"beam front": (0.0, -115.0), "beam rear": (0.0, 165.0), "spine left": (-200.0, TOWER_YC),
        "cradle front": (OUTRIGGER_X, -60.0), "cradle rear": (OUTRIGGER_X, 100.0)}
PIN_X = {n: PSU_POS[0] + PSU["w"] - PSU["pin1_from_edge"] - (n - 1) * PSU["terminal_pitch"] for n in range(1, 10)}
MAINS_WALL_X = (PIN_X[3] + PIN_X[4]) / 2
COVER = (33.0, 172.0, -143.0, -70.0, 2.0, 42.0)  # ECO-4: reaches the cradle. ECO-9: 15 mm more behind the inlet blades
WALL = 3.0
COVER_LUG_X = COVER[1] + 7.0                     # right cover screw, beside the inlet flange
BLADE_ROOM = COVER[1] - IEC["depth"] - (MAINS_WALL_X + WALL / 2)      # blade tips to the mains wall


# --- Bounding boxes (x0, x1, y0, y1, z0, z1) with X=0, Y=0 and the nozzle at Z = BED_TOP ----
def cx(c, w):
    return c - w / 2, c + w / 2


def rel(*b):
    """Box given relative to the nozzle tip."""
    return b[:4] + (b[4] + BED_TOP, b[5] + BED_TOP)


_m = MOT["face"]
_yz = E_H / 2 + DRIVE_OFFSET
STATIC = {
    "Y beam": (-10, 10, -BELT_END, -MOTOR_END, 0, E_H),
    "Y rail": (*cx(0, 12), *cx(0, RAIL_Y_L), E_H, Z_RAIL_Y_TOP),
    "Y motor": (10 + MOTOR_FACE, 10 + MOTOR_FACE + MOT["body_l"], *cx(DRIVE_MOTOR_AT, _m), *cx(_yz, _m)),
    "Y motor_mount": (10, 10 + MOTOR_FACE, DRIVE_MOTOR_AT - M_HALF - 2, -MOTOR_END, 0, _yz + M_HALF),
    "Y belt_end_cap": (-6, 26, -150, -CAP_START, 20, 47),
    "X spine": (SPINE_X0, SPINE_X1, TOWER_Y0, TOWER_Y1, 0, E_H),
    "Z tower": (TOWER_X0, TOWER_X1, TOWER_Y0, TOWER_Y1, TOWER_Z0, TOWER_Z1),
    "Z rail": (*cx(Z_RAIL_X, 12), TOWER_Y0 - RAIL["rail_h"], TOWER_Y0, Z_RAIL_Z0, Z_RAIL_Z1),
    "z_top_cap lip": (TOWER_X0 - CAP_T, TOWER_X1 + CAP_T, Z_CARR_TOP_Y + 1.0, TOWER_Y0, Z_STOP_FACE, TOWER_Z1 + 8),
    "z_top_cap saddle": (TOWER_X0 - CAP_T, TOWER_X1 + CAP_T, TOWER_Y0, TOWER_Y1, TOWER_Z1 - 20, TOWER_Z1 + 8),
    "Back plate": (*cx((TOWER_X0 + TOWER_X1) / 2, 38), TOWER_Y1, TOWER_Y1 + 4, 2, 78),
    "Tower corner bracket": (TOWER_X1, TOWER_X1 + 20, *cx(TOWER_YC, 18), E_H, E_H + 20),
    "Spine brackets front": (-30, -10, TOWER_Y0 - 20, TOWER_Y0, 0, E_H),
    "Spine brackets rear": (-30, -10, TOWER_Y1, TOWER_Y1 + 20, 0, E_H),
    "Z motor": (*cx(ZM_X, _m), *cx(TOWER_YC, _m), E_H, ZM_FACE_Z),
    "z_motor_mount": (ZM_X - M_HALF, TOWER_X0, *cx(TOWER_YC, _m), ZM_FACE_Z, ZM_FACE_Z + PLATE_T),
    "Coupler": (*cx(ZM_X, COUP["d"]), *cx(TOWER_YC, COUP["d"]), COUP_Z0, COUP_Z1),
    "PSU": (PSU_POS[0], PSU_POS[0] + PSU["w"], PSU_POS[1], PSU_POS[1] + PSU["l"], PSU_POS[2], PSU_POS[2] + PSU["h"]),
    "psu_cradle front": (32, COVER_LUG_X + 4.4, -70, -50, 0, 38),
    "psu_cradle rear": (32, COVER_LUG_X + 4.4, 90, 110, 0, 38),
    "Cradle arm front": (10, 32, -70, -50, 0, 20),
    "Cradle arm rear": (10, 32, 90, 110, 0, 20),
    "Y belt": (10 + BELT_FROM_FACE - 3, 10 + BELT_FROM_FACE + 3, -DRIVE_IDLER_AT, DRIVE_MOTOR_AT, _yz - 7.4, _yz + 7.4),
    "mains_cover": COVER,
    "SKR Pico": (MCU_POS[0], MCU_POS[0] + MCU["w"], MCU_POS[1], MCU_POS[1] + MCU["l"], MCU_POS[2], MCU_POS[2] + MCU["h"]),
    "mcu_lid and fan": (-75, -15, -67, 22, 6, 46),
    "Spool": (*cx(SPOOL_C[0], SPOOL["w"]), *cx(SPOOL_C[1], SPOOL["od"]), *cx(SPOOL_C[2], SPOOL["od"])),
    "spool_arm": (SPINE_X0 - 6, SPINE_X0, *cx(TOWER_YC, 60), 0, 130),
}
BEDG = {
    "Y carriage": (*cx(0, 27), *cx(0, RAIL["carriage_l"]), E_H + 3, E_H + 13),
    "y_belt_spacer": (-13.5, 22, *cx(0, RAIL["carriage_l"]), E_H + 13, TRAY_Z),
    "Y belt lug": (14, 21, -LUG_HALF, LUG_HALF, 36, E_H + 13),
    "Y tray": (*cx(0, TRAY["x"]), *cx(0, TRAY["y"]), TRAY_Z, TRAY_Z + TRAY["t"]),
    "Bed": (*cx(0, BED["x"]), *cx(0, BED["y"]), BED_Z, BED_Z + BED["t"]),
    "PEI sheet": (*cx(0, SHEET["x"]), *cx(0, SHEET["y"]), BED_Z + BED["t"], BED_TOP),
}
ARMG = {
    "X arm": rel(MOTOR_END, BELT_END, ARM_FRONT_Y, ARM_BACK_Y, ARM_BOTTOM, ARM_BOTTOM + E_H),
    "X rail": rel(*cx(0, RAIL_X_L), ARM_FRONT_Y - 8, ARM_FRONT_Y, *cx(X_RAIL_C, 12)),
    "X motor": rel(*cx(-DRIVE_MOTOR_AT, _m), ARM_FRONT_Y - MOTOR_FACE - MOT["body_l"], ARM_FRONT_Y - MOTOR_FACE, *cx(X_DRIVE_Z, _m)),
    "X motor_mount": rel(MOTOR_END, -DRIVE_MOTOR_AT + M_HALF, ARM_FRONT_Y - MOTOR_FACE, ARM_FRONT_Y, *cx(X_DRIVE_Z, _m)),
    "X belt_end_cap": rel(CAP_START, 150, 22, 54, 5, 32),
    "z_bracket plate, upper": rel(*cx(Z_RAIL_X, ZB_PLATE_W), Z_CARR_TOP_Y - ZB_PLATE_T, Z_CARR_TOP_Y, ARM_BOTTOM + E_H, ARM_C + PAIR_L / 2),
    "z_bracket plate, lower": rel(Z_RAIL_X - ZB_PLATE_W / 2, -SHEET["x"] / 2 - ZB_BED_GAP, Z_CARR_TOP_Y - ZB_PLATE_T, Z_CARR_TOP_Y, ARM_C - PAIR_L / 2, ARM_BOTTOM),
    "z_bracket arm flange": rel(-195, -100, ARM_BACK_Y, Z_CARR_TOP_Y, ARM_BOTTOM, ARM_BOTTOM + E_H),
    "z_bracket nut lobe": rel(-197, TOWER_X0 - 2, Z_CARR_TOP_Y, TOWER_YC + 13, NUT_OFF - 6, NUT_OFF),
    "Z nut": rel(*cx(ZM_X, NUT["flange_d"]), *cx(TOWER_YC, NUT["flange_d"]), NUT_OFF - NUT_BELOW, NUT_OFF + NUT["flange_t"]),
    "Z carriages": rel(*cx(Z_RAIL_X, 27), Z_CARR_TOP_Y, Z_CARR_TOP_Y + 10, *cx(ARM_C, PAIR_L)),
}
HEADG = {
    "Hotend": rel(-12, 12, -12, 12, 0.0, HOT["l"]),
    "toolhead_plate": rel(-TH_PLATE_HALF, TH_PLATE_HALF, PLATE_FRONT_Y, X_CARR_TOP_Y, 8, HOT["l"]),
    "X carriage": rel(*cx(0, RAIL["carriage_l"]), X_CARR_TOP_Y, X_CARR_TOP_Y + 10, *cx(X_RAIL_C, 27)),
    "X belt lug": rel(-LUG_HALF, LUG_HALF, X_CARR_TOP_Y, ARM_FRONT_Y - 2, ARM_BOTTOM, 28),
    "Extruder": rel(*cx(0, EXTR["w"]), *cx(0, EXTR["t"]), HOT["l"], HOT["l"] + EXTR["h"]),
    "Extruder motor": rel(*cx(0, EXTR["motor_d"]), EXTR["t"] / 2, EXTR["t"] / 2 + EXTR["motor_l"], *cx(HOT["l"] + EXTR["h"] / 2, EXTR["motor_d"])),
    "Hotend fan": rel(*cx(0, 40), -27, -17, 20, 60),
    "Part blower": rel(26, 41, -35, 16, 12, 63),
    "Probe": rel(-TH_HALF_W, -13.4, -8.5, 8.5, 2.0, 2.0 + PROBE["l_max"]),
}


def moved(b, dx=0.0, dy=0.0, dz=0.0):
    return b[0] + dx, b[1] + dx, b[2] + dy, b[3] + dy, b[4] + dz, b[5] + dz


def gap(a, b):
    """Largest separation along one axis. Negative means the boxes overlap."""
    return max(max(a[i] - b[i + 1], b[i] - a[i + 1]) for i in (0, 2, 4))


# Pairs that touch or slide on each other by design.
TOUCH = {frozenset(p) for p in [
    ("Y carriage", "Y rail"), ("Z carriages", "Z rail"), ("Z carriages", "z_top_cap lip"), ("X carriage", "X rail"), ("Hotend", "PEI sheet"), ("Y belt lug", "Y belt")]}
FIXED_TOUCH = {frozenset(p) for p in [
    ("PSU", "mains_cover"), ("PSU", "psu_cradle front"), ("PSU", "psu_cradle rear"), ("SKR Pico", "mcu_lid and fan"),
    ("Y belt", "Y motor_mount"), ("Y belt", "Y belt_end_cap"),
    ("Z tower", "z_top_cap saddle"), ("Z rail", "z_top_cap lip")]}

X_MECH = (RAIL_X_L - RAIL["carriage_l"]) / 2
Y_MECH = (RAIL_Y_L - RAIL["carriage_l"]) / 2


def worst_gap(ga, gb, moves):
    out = (1e9, "")
    for (na, a), (nb, b) in itertools.product(ga.items(), gb.items()):
        if frozenset((na, nb)) in TOUCH:
            continue
        for ma, mb in moves:
            g = gap(moved(a, *ma), moved(b, *mb))
            if g < out[0]:
                out = (g, f"{na} / {nb}")
    return out


def span(lo, hi, n=13):
    return [lo + (hi - lo) * i / (n - 1) for i in range(n)]


# --- Mechanics ------------------------------------------------------------------------------
E_AL, G0 = 69000.0, 9.81
M_ARM = {"arm 2040": ARM_L / 1000 * EXT["kg_per_m"], "X rail": 0.25 * 0.65, "three carriages": 3 * 0.054, "X motor": MOT["mass_g"] / 1000,
         "z_bracket, mount, cap": 0.16}
M_HEAD = {"hotend": HOT["mass_g"] / 1000, "extruder": EXTR["mass_with_motor_g"] / 1000, "fans": 0.05, "probe": PROBE["mass_g"] / 1000,
          "plastic, screws, wire": 0.10}
M_BED = {"bed": BED["mass_g"] / 1000, "sheet": SHEET["mass_g"] / 1000, "tray": TRAY["mass_g"] / 1000, "carriage, spacer, screws": 0.10, "print": 0.30}
ARM_KG, HEAD_KG, BED_KG = (sum(d.values()) for d in (M_ARM, M_HEAD, M_BED))
TOP_KG = ARM_KG + HEAD_KG


def tower_mode(z_nozzle, k_joint_nm):
    """First sway mode in X, Hz: tower beam and base joint in series, arm and toolhead lumped at arm height."""
    h = BED_TOP + z_nozzle + ARM_C - TOWER_Z0
    m = TOP_KG + 0.24 * TOWER_L / 1000 * (EXT["kg_per_m"] + 0.65)
    k_beam = 3 * E_AL * EXT["ix_strong_mm4"] / h ** 3
    comp = 1 / k_beam + (0 if math.isinf(k_joint_nm) else h ** 2 / (k_joint_nm * 1000))
    return math.sqrt(1000 / comp / m) / (2 * math.pi)


ACCEL, SPEED = 5.0, 300.0         # design targets, m/s2 and mm/s
RUN_A = 0.8                       # motor run current, A
RUN_NM = MOT["holding_nm"] * RUN_A / MOT["rated_a"]
BELT_N = RUN_NM / (PUL["pitch_d"] / 2000)
BED_W = BED["v"] * BED["running_a"]
LOAD_W = BED_W + HOT["power_w"] + 4 * RUN_A ** 2 * 2 * 2.5 + 24 * (2 * FAN["a"] + BLOW["a"])
LOCK_MU = SCREW["lead"] / (math.pi * SCREW["pitch_d"]) * math.cos(math.radians(15))


def cog_parts(x_head, y_bed):
    """(x, y, kg) of the main parts, and of a full spool."""
    parts = [(x_head, 5, HEAD_KG), (0, y_bed, BED_KG), (-DRIVE_MOTOR_AT, 0, 0.21), ((MOTOR_END + BELT_END) / 2, 48, ARM_KG - 0.21),
             ((TOWER_X0 + TOWER_X1) / 2, TOWER_YC, 0.45), (ZM_X, TOWER_YC, 0.27), (-110, TOWER_YC, 0.16), (0, 27, 0.40),
             (48, DRIVE_MOTOR_AT, 0.25), (PSU_POS[0] + PSU["w"] / 2, PSU_POS[1] + PSU["l"] / 2, PSU["mass_g"] / 1000 + 0.25), (-45, -22, 0.15)]
    return parts, (SPOOL_C[0], SPOOL_C[1], SPOOL["mass_g"] / 1000)


def hull(points):
    """Convex hull, counter-clockwise."""
    def half(seq):
        h = []
        for q in seq:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]
    p = sorted(set(points))
    return half(p) + half(p[::-1])


def inside(pt, poly):
    """Distance from pt to the nearest polygon edge, negative outside."""
    return min(((b[0] - a[0]) * (pt[1] - a[1]) - (b[1] - a[1]) * (pt[0] - a[0])) / math.dist(a, b) for a, b in zip(poly, poly[1:] + poly[:1]))


def tip_margin():
    poly, worst = hull(list(FEET.values())), 1e9
    for xh, yb, with_spool in itertools.product((-HX, HX), (-HY, HY), (False, True)):
        parts, spool = cog_parts(xh, yb)
        parts = parts + [spool] * with_spool
        m = sum(p[2] for p in parts)
        worst = min(worst, inside((sum(p[0] * p[2] for p in parts) / m, sum(p[1] * p[2] for p in parts) / m), poly))
    return worst


def warmup_min(t_end, t_amb=22.0, h=12.0):
    """Minutes to heat bed and sheet; h is an assumed combined loss, W/m2K, on both faces."""
    c = BED["mass_g"] * 0.9 + SHEET["mass_g"] * 0.49
    a = 2 * BED["x"] * BED["y"] / 1e6 * h
    rise = BED_W / a
    return math.inf if t_end - t_amb >= rise else -c / a * math.log(1 - (t_end - t_amb) / rise) / 60


ALL = [*STATIC.values(), *(moved(b, 0, s * HY, 0) for b in BEDG.values() for s in (-1, 1)), *(moved(b, 0, 0, HZ) for b in ARMG.values()),
       *(moved(b, s * HX, 0, HZ) for b in HEADG.values() for s in (-1, 1))]
ENVELOPE = tuple((min(b[i] for b in ALL), max(b[i + 1] for b in ALL)) for i in (0, 2, 4))
SIZE = (ENVELOPE[0][1] - ENVELOPE[0][0], ENVELOPE[1][1] - ENVELOPE[1][0], ENVELOPE[2][1] + FOOT_H)
BELT_LOOP = 2 * (DRIVE_MOTOR_AT + DRIVE_IDLER_AT) + math.pi * PUL["pitch_d"]


def run_checks():
    out = []

    def ck(name, ok, detail):
        out.append((name, bool(ok), detail))

    ck("X travel covers 180 mm", 2 * X_MECH >= BUILD[0] + 4, f"{2 * X_MECH:.1f} mm on a {RAIL_X_L:.0f} mm rail")
    ck("Y travel covers 180 mm", 2 * Y_MECH >= BUILD[1] + 4, f"{2 * Y_MECH:.1f} mm on a {RAIL_Y_L:.0f} mm rail")
    ck("Z travel covers 180 mm", Z_TRAVEL >= BUILD[2] + 4, f"{Z_TRAVEL:.1f} mm on a {RAIL_Z_L:.0f} mm rail, two carriages {Z_CARR_SPACING:.0f} mm apart")
    top = BED_TOP + ARM_C + PAIR_L / 2
    ck("Z stop holds the upper carriage on its rail", HZ + 1.0 <= Z_STOP and top + Z_STOP <= Z_RAIL_Z1 - 0.9, f"carriage ends at {top + HZ:.1f} mm at Z {HZ:.0f}, meets z_top_cap at {top + Z_STOP:.1f} (Z {Z_STOP:.1f}), rail ends at {Z_RAIL_Z1:.1f}")
    ck("Z rail lies on the tower", TOWER_Z0 <= Z_RAIL_Z0 and Z_RAIL_Z1 <= TOWER_Z1, f"rail {Z_RAIL_Z0:.1f} to {Z_RAIL_Z1:.1f}, tower {TOWER_Z0:.0f} to {TOWER_Z1:.0f}")
    ck("X and Y rails lie on their 2040", max(RAIL_X_L, RAIL_Y_L) / 2 <= BELT_END, f"rail end {RAIL_X_L / 2:.0f}, extrusion end {BELT_END:.0f}")
    ck("Arm and Y beam are the same cut", ARM_L == Y_BEAM_L == BELT_END - MOTOR_END, f"{ARM_L:.0f} mm")
    ck("Heated plate covers the print area", BED["x"] >= BUILD[0] and BED["y"] >= BUILD[1], f"{BED['x']:.0f} x {BED['y']:.0f} mm, {(BED['x'] - BUILD[0]) / 2:.0f} mm border")
    ck("Tray holes match the bed holes", TRAY["hole_half"] == BED["hole_half"], f"{2 * BED['hole_half']:.0f} mm square (tray pattern: listing)")

    nut_lo = BED_TOP - Z_OVER + NUT_OFF - NUT_BELOW
    nut_hi = BED_TOP + HZ + Z_OVER + NUT_OFF + NUT["flange_t"]
    ck("Z nut clears the coupler", nut_lo - COUP_Z1 >= 0.5, f"{nut_lo - COUP_Z1:.1f} mm at the lowest mechanical point")
    ck("Z nut stays on the screw", SCREW_Z1 - nut_hi >= 5, f"{SCREW_Z1 - nut_hi:.1f} mm of screw left at the top")
    ck("Motor shaft fills its half of the coupler", COUP["l"] / 2 <= MOT["shaft_l"] - PLATE_T, f"needs {COUP['l'] / 2:.1f} mm, {MOT['shaft_l'] - PLATE_T:.0f} mm stands above the plate")
    ck("Lead screw holds the arm with power off", LOCK_MU < 0.10, f"locks when friction exceeds {LOCK_MU:.3f}; greased steel on brass is about 0.10 to 0.20")

    ck("Motor shaft clears the 2040", MOTOR_FACE - MOT["shaft_l"] >= 1.0, f"{MOTOR_FACE - MOT['shaft_l']:.1f} mm")
    ck("Pulley clears the 2040", PULLEY_GAP >= 1.5, f"{PULLEY_GAP:.1f} mm")
    ck("Pulley sits fully on the shaft", PULLEY_GAP >= 1.0 and PULLEY_GAP + PUL["h"] <= MOTOR_FACE, f"{PUL['h']:.0f} mm engaged, {MOTOR_FACE - PULLEY_GAP - PUL['h']:.1f} mm to the motor face")
    belt_top = X_DRIVE_Z + PUL["pitch_d"] / 2 + S["belt_gt2"]["back_over_pitch"]
    ck("X belt passes under the X carriage", X_RAIL_C - RAIL["carriage_w"] / 2 - belt_top >= 1.0, f"{X_RAIL_C - RAIL['carriage_w'] / 2 - belt_top:.1f} mm")
    ends = min(DRIVE_IDLER_AT - IDL["flange_d"] / 2, DRIVE_MOTOR_AT - PUL["flange_d"] / 2) - X_MECH - LUG_HALF
    ck("Belt lugs stop before pulley and idler", ends >= 2, f"{ends:.1f} mm")
    ck("Belt pack is long enough", 2 * (BELT_LOOP + 60) <= 2000, f"2 x {BELT_LOOP + 60:.0f} mm from 2000 mm")

    xs, ys, zs = span(-X_MECH, X_MECH), span(-Y_MECH, Y_MECH), span(-Z_OVER, Z_STOP)
    zp = span(0, HZ)
    for name, ga, gb, mv, lim in [
        ("Bed against frame", BEDG, STATIC, [((0, y, 0), (0, 0, 0)) for y in ys], 0.9),
        ("Arm against frame", ARMG, STATIC, [((0, 0, z), (0, 0, 0)) for z in zs], 0.7),
        ("Toolhead against arm", HEADG, ARMG, [((x, 0, 0), (0, 0, 0)) for x in xs], 1.0),
        ("Toolhead against frame", HEADG, STATIC, [((x, 0, z), (0, 0, 0)) for x in xs for z in zs], 1.0),
        ("Arm against bed", ARMG, BEDG, [((0, 0, z), (0, y, 0)) for z in zp for y in ys], ZB_BED_GAP),
        ("Toolhead against bed", HEADG, BEDG, [((x, 0, z), (0, y, 0)) for x in xs for y in ys for z in zp], 0.5),
    ]:
        g, who = worst_gap(ga, gb, mv)
        ck(f"{name}: clear over full travel", g >= lim, f"smallest gap {g:.1f} mm ({who})")
    bad = [f"{na} / {nb} {gap(a, b):.1f}" for (na, a), (nb, b) in itertools.combinations(STATIC.items(), 2)
           if frozenset((na, nb)) not in FIXED_TOUCH and gap(a, b) < -0.01]
    ck("Fixed parts do not overlap", not bad, "; ".join(bad) or f"{len(STATIC)} boxes")

    ck("Probe sits above the nozzle, within range", 1.0 <= HEADG["Probe"][4] - BED_TOP <= 0.8 * PROBE["range"], f"{HEADG['Probe'][4] - BED_TOP:.1f} mm above the tip, {PROBE['range']:.0f} mm rated range")
    ck("Mains wall lies between pins 3 and 4", PIN_X[4] < MAINS_WALL_X < PIN_X[3], f"x = {MAINS_WALL_X:.1f} (pin 3 {PIN_X[3]:.1f}, pin 4 {PIN_X[4]:.1f})")
    room = (COVER[1] - WALL) - (MAINS_WALL_X + WALL / 2)
    ck("IEC inlet fits on the mains side", room >= IEC["depth"] + 3, f"{room:.1f} mm for a {IEC['depth']:.0f} mm deep inlet")
    ck("Room for spade receptacles and wire bends behind the inlet", BLADE_ROOM >= 24.0, f"{BLADE_ROOM:.1f} mm from the blade tips to the mains wall")
    wl, wh = PSU_POS[1] - COVER[2] - WALL, COVER[5] - COVER[4] - WALL
    ck("IEC cut-out fits the cover wall", wl >= IEC["cutout_l"] + 4 and wh >= IEC["cutout_w"] + 4, f"{wl:.0f} x {wh:.0f} mm wall for {IEC['cutout_l']} x {IEC['cutout_w']} mm")
    ck("Bambu spool fits", SPOOL_C[2] - SPOOL["od"] / 2 >= 5 and gap(STATIC["Spool"], STATIC["spool_arm"]) >= 3, f"{SPOOL['od']:.0f} x {SPOOL['w']:.0f} mm, {SPOOL_C[2] - SPOOL['od'] / 2 + FOOT_H:.0f} mm above the table")
    ck("Machine does not tip at rest", tip_margin() >= 25, f"centre of mass stays {tip_margin():.0f} mm inside the feet, with and without a spool")

    ck("Belt force covers the bed acceleration", BELT_N >= 2.5 * BED_KG * ACCEL, f"{BELT_N:.0f} N available, {BED_KG * ACCEL:.1f} N needed ({BED_KG:.2f} kg at {ACCEL * 1000:.0f} mm/s2)")
    ck("PSU carries the full load", LOAD_W <= 0.9 * PSU["w_out"], f"{LOAD_W:.0f} W of {PSU['w_out']} W")
    cold = BED["v"] / BED["r_cold_ohm"]
    ck("Bed runs straight from the SKR Pico", cold <= 0.5 * MCU["hb_max_a"], f"{cold:.1f} A cold on a {MCU['hb_max_a']:.0f} A output")
    ck("Cut-off is rated for the bed current", cold <= S["thermal_cutoff"]["dc_a"], f"{cold:.1f} A against {S['thermal_cutoff']['dc_a']:.0f} A at 24 VDC")
    past = {j["id"]: float(j["screw"].split("x")[1].replace("csk", "")) - j["stack"] for j in S["screw_joints"]}
    ck("Foot and corner-bracket screws stop short of the slot floor", past["J09"] <= EXT["max_screw_depth"] and past["J29"] <= EXT["max_screw_depth"], f"{past['J09']:.1f} and {past['J29']:.1f} mm into a {EXT['slot_depth']:.0f} mm slot")
    longest = max(SPOOL_C[2] + 20, COVER[1] - COVER[0], PAIR_L, 145)
    ck("Printed parts fit a 256 mm bed", longest <= 250, f"longest side {longest:.0f} mm")
    return out


if __name__ == "__main__":
    checks = run_checks()
    for n, ok, d in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {n}: {d}")
    print("\nKey numbers")
    print(f"  Envelope with spool {SIZE[0]:.0f} x {SIZE[1]:.0f} x {SIZE[2]:.0f} mm (bed sweep included)")
    print(f"  Nozzle at Z=0: {BED_TOP:.1f} mm above the base; Z rail to nozzle at X=+90: {HX - Z_RAIL_X:.0f} mm")
    print(f"  Mass on the tower {TOP_KG:.2f} kg (toolhead {HEAD_KG:.2f}); moving bed {BED_KG:.2f} kg; Z load {TOP_KG * G0:.1f} N")
    print("  First sway mode in X, Hz, by base-joint stiffness (assumed values):")
    for k in (1e4, 2e4, 5e4, math.inf):
        print(f"    {'rigid' if math.isinf(k) else f'{k:,.0f} N.m/rad':>16}: " + ", ".join(f"Z={z:.0f} {tower_mode(z, k):.0f}" for z in (0, 90, 180)))
    print(f"  Load {LOAD_W:.0f} W; bed {BED_W:.0f} W; modelled warm-up 60 degC {warmup_min(60):.1f} min, 90 degC {warmup_min(90):.1f} min")
    print("  Cut list 2040: " + ", ".join(f"{k} {v:.0f}" for k, v in CUT_2040.items()) + f" = {sum(CUT_2040.values()):.0f} mm")
    good = sum(ok for _, ok, _ in checks)
    print(f"\n{good}/{len(checks)} checks passed")
    sys.exit(0 if good == len(checks) else 1)
