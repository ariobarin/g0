"""Printed parts, drives, bed heat and tolerance stack-ups of the P180 Mini."""
from __future__ import annotations

import configparser
import itertools
import math

import numpy as np
from scipy.integrate import solve_ivp

import structure as st
from _inputs import *  # noqa: F403
from _inputs import P, S, G


# ------------------------------------------------------------------ printed parts, layer by layer
def rect_w(b, h):
    return b * h ** 2 / 6


def printed_parts(accel):
    """Bending + axial stress along the layers (xy) and across them (z), times the notch factor KT.

    Sections are the envelopes of cad/params.py plus the webs named in `needs`, not the CAD solids.
    """
    f, n = st.build(x=90, z=180, tension=1)
    still = f.solve(f.gravity() + st.belt_load(f, n, BELT_T_HIGH))
    busy = st.print_load(accel)
    fb, ub = busy["f"], busy["u"]
    rows = []

    def add(part, prints, xy, z, xy_pk, z_pk, needs, material):
        k = KT
        creep = min(CREEP_XY / (k * xy) if xy else 1e9, CREEP_Z / (k * z) if z else 1e9)
        peak = min(STRENGTH_XY / (k * xy_pk) if xy_pk else 1e9, STRENGTH_Z / (k * z_pk) if z_pk else 1e9)
        rows.append({"part": part, "print": prints, "material": material, "needs": needs,
                     "sustained_xy_mpa": k * xy, "sustained_z_mpa": k * z, "peak_xy_mpa": k * xy_pk, "peak_z_mpa": k * z_pk,
                     "fos_creep": creep, "fos_peak": peak})

    # 1. z_motor_mount ties the tower foot to the spine beside the aluminium joint plate
    area, W = 2 * 4 * 34.0, 2 * rect_w(4, 34)
    def tie(fr, u):
        q = fr.link_force(u, n["tie"])[:3]
        return abs(q[2]) / area + (abs(q[0]) * 34 + abs(q[1]) * 17) / W
    thrust = -f.link_force(still, n["nut"])[2]
    bend = thrust * 24 / W                                    # screw thrust on the motor plate, if the motor hangs free of the spine
    add("z_motor_mount (tower-to-base tie)", "rear wall down, as the STL is exported", max(bend, tie(f, still)), 0.10 * max(bend, tie(f, still)), max(bend * 1.5, tie(fb, ub)), 0.10 * max(bend * 1.5, tie(fb, ub)),
        "two side webs, 4 x 34 mm", "PETG")

    # 2. z_bracket: stem between arm and Z carriages, and the lobe that carries the Z nut
    stem = f.von_mises(still, "z_bracket")
    lobe_w = 2 * rect_w(st.RIB_W, P.ZB_RIB)
    arm = P.TOWER_YC - P.Z_CARR_TOP_Y
    lobe = thrust * arm / lobe_w
    add("z_bracket (Z-to-X cantilever)", "left end down, as the STL is exported", max(stem, lobe), max(0.10 * stem, lobe),
        max(fb.von_mises(ub, "z_bracket"), (thrust + 2 * G) * arm / lobe_w), max(0.10 * fb.von_mises(ub, "z_bracket"), (thrust + 2 * G) * arm / lobe_w),
        "plate 60 x 14 mm, 6 x 25 mm rib and corner gusset under the nut lobe", "ASA")

    # 3. motor_mount: belt pull on the motor plate goes to the 2040 through two side webs
    W3, A3 = 2 * rect_w(4, 30), 2 * 4 * 30.0
    pull, drive = 2 * BELT_T_HIGH, torque(0, I_RMS["x"]) / R_PULLEY
    lever = P.MOTOR_FACE - 4.0
    s = lambda F: F * lever / W3 + 1.5 * F / A3
    couple = lambda F: F * (P.MOTOR_FACE - P.BELT_FROM_FACE) / (2 * 4 * 42 ** 2 / 6)     # in the plane of the motor plate
    flat = CREEP_Z / (KT * s(pull))                           # if printed motor plate down: layers peel
    add("motor_mount (X and Y)", "lower edge down, as the STL is exported", max(couple(pull), s(pull)), 0.10 * s(pull),
        max(couple(pull + drive), s(pull + drive)), 0.10 * s(pull + drive),
        "two side webs, 4 x 30 mm, joined to the foot plate", "PETG")

    # 4. spool_arm: 1.25 kg reel on the mandrel, upright bolted to the spine
    w = (S["spool"]["mass_g"] / 1000 + 0.12) * G
    out = P.SPINE_X0 - P.SPOOL_C[0]
    up_w, tube = rect_w(60, 6) + 2 * rect_w(5, 18), math.pi / 32 * (50 ** 4 - 42 ** 4) / 50
    add("spool_arm", "front face down, as the STL is exported", w * out / min(up_w, tube), 0.10 * w * out / up_w, (w + 25) * out / min(up_w, tube), 0.10 * (w + 25) * out / up_w,
        "6 x 60 mm upright with two 5 x 18 mm ribs, 50 mm tube with 4 mm wall", "PETG")

    # 5. z_top_cap: the stalled Z motor drives the upper carriage into the lip. Tension and bending across the layers of the three legs
    t, w = P.CAP_T, P.Z_RAIL_X - P.RAIL["carriage_w"] / 2 - 1.5 - P.TOWER_X0 + P.CAP_T
    side = (P.TOWER_YC, 2 * t * 21.0, 2 * t * 21.0 ** 3 / 12)                 # centre in Y, area, own I
    front = (P.TOWER_Y0 - t / 2, t * w, w * t ** 3 / 12)
    area = side[1] + front[1]
    yc = (side[0] * side[1] + front[0] * front[1]) / area
    inertia = sum(i + a * (y - yc) ** 2 for y, a, i in (side, front))
    F = stall_thrust(I_RMS["z"])
    s = F / area + F * (yc - (P.Z_CARR_TOP_Y + 5)) * (yc - (P.TOWER_Y0 - t)) / inertia
    add("z_top_cap (Z end stop)", "roof down, as the STL is exported", 0, 0, 0.10 * s, s, "three legs, 8 mm thick, one M5 each", "PETG")
    hold = 3 * 0.2 * 2500.0 / (0.2 * S_M5)                                      # three M5 at 2.5 N.m, friction 0.2 between plastic and aluminium
    return rows, {"motor_mount_flat_creep_fos": flat, "screw_thrust_n": thrust, "z_stop_stall_thrust_n": F,
                  "z_stop_hop_thrust_n": stall_thrust(HOP_A), "z_stop_screw_hold_n": hold, "z_stop_screw_margin": hold / F}


# ------------------------------------------------------------------ motors and lead screw
KT_MOTOR = S["nema17_34"]["holding_nm"] / (math.sqrt(2) * S["nema17_34"]["rated_a"])      # N.m per A of peak phase current


def torque(v, i_rms, volts=24.0, per_rev=40.0):
    """Pull-out torque in N.mm at belt speed v (mm/s), limited by the run current and by the supply voltage."""
    w = 2 * math.pi * v / per_rev                             # rad/s of the shaft
    we, ke = 50 * w, KT_MOTOR
    i = i_rms * math.sqrt(2)
    a, b, c = MOTOR_R ** 2 + (we * MOTOR_L) ** 2, 2 * MOTOR_R * ke * w, (ke * w) ** 2 - volts ** 2
    lim = (-b + math.sqrt(max(b * b - 4 * a * c, 0))) / (2 * a) if c < 0 else 0.0
    return KT_MOTOR * min(i, lim) * 1000


S_M5 = 5.0                                                    # mm
_macros = configparser.RawConfigParser(strict=False, inline_comment_prefixes=("#", ";"))
_macros.read(ROOT / "software" / "firmware" / "macros.cfg", encoding="utf-8")
HOP_A = _macros.getfloat("gcode_macro _P180", "variable_hop_current")


def stall_thrust(i_rms, mu=0.10):
    """Highest push of the lead screw, N: full torque at standstill and the lowest friction of a greased screw."""
    d, lead, sec = S["leadscrew_tr8x2"]["pitch_d"], S["leadscrew_tr8x2"]["lead"], 1 / math.cos(math.radians(15))
    return torque(0, i_rms, per_rev=lead) / (d / 2 * (lead + math.pi * mu * d * sec) / (math.pi * d - mu * lead * sec))


def drives():
    usable = 0.7                                              # keep 30 % for microstep lag and part spread
    rotor = J_ROTOR / (R_PULLEY * 1e-3) ** 2 + 0.01
    out = {}
    for ax, m, drag in (("x", P.HEAD_KG + 0.054, 3.0), ("y", P.BED_KG, 3.0)):
        F = usable * torque(MAX_V, I_RMS[ax]) / R_PULLEY
        out[ax] = {"moving_kg": m, "rotor_equiv_kg": rotor, "force_at_max_speed_n": F, "accel_limit_mm_s2": (F - drag) / (m + rotor) * 1000,
                   "margin_at_firmware_accel": (F - drag) / ((m + rotor) * MAX_ACCEL / 1000),
                   "margin_at_5000": (F - drag) / ((m + rotor) * DESIGN_ACCEL / 1000),
                   "belt_slack_margin": BELT_T_LOW * 2 / ((m + 0) * MAX_ACCEL / 1000 + drag)}
    d, lead, sec = S["leadscrew_tr8x2"]["pitch_d"], S["leadscrew_tr8x2"]["lead"], 1 / math.cos(math.radians(15))
    mu_crit = lead / (math.pi * d) / sec
    W = P.TOP_KG * G

    def drop(mu):                                             # torque with which the weight turns the screw; negative = locked
        return W * d / 2 * (lead - math.pi * mu * d * sec) / (math.pi * d + mu * lead * sec)

    def lift(mu, load):
        return load * d / 2 * (lead + math.pi * mu * d * sec) / (math.pi * d - mu * lead * sec)
    need = lift(0.20, P.TOP_KG * (G + MAX_AZ / 1000))
    root = d - 1.5
    pcr = math.pi ** 2 * E_ST * math.pi * root ** 4 / 64 / (2.0 * 250) ** 2           # free top end
    out["z"] = {"mu_crit": mu_crit, "mu_greased": [0.10, 0.20], "friction_margin": 0.10 / mu_crit, "load_n": W,
                "back_drive_torque_nmm": {str(m): drop(m) for m in (0.06, 0.10, 0.15, 0.20)},
                "lift_torque_nmm": need, "torque_margin": usable * torque(MAX_VZ, I_RMS["z"], per_rev=lead) / need, "buckling_fos": pcr / W,
                "tr8x8_mu_crit": 8 / (math.pi * d) / sec}
    return out


# ------------------------------------------------------------------ heated bed
SIG, T0 = 5.67e-8, 22.0
B, SH, TR = S["bed"], S["steel_sheet"], S["y_tray"]
A_BED, A_SHEET, A_TRAY = B["x"] * B["y"] * 1e-6, SH["x"] * SH["y"] * 1e-6, TR["x"] * TR["y"] * 1e-6
C_BED, C_SHEET, C_TRAY = B["mass_g"] * 0.9, SH["mass_g"] * 0.49, (TR["mass_g"] + 60) * 0.9
EPS_PEI, EPS_BED, EPS_TRAY, H_MAG = 0.90, 0.85, 0.30, 300.0             # last: W/m2K sheet to plate, assumed
TARGETS = {"PLA": 60.0, "PETG": 80.0, "ABS": 100.0}
FUSE = S["thermal_cutoff"]
FUSE_LAG = (0.10, 0.30)                                      # share of the plate-to-tray drop lost at the fuse: good and poor contact


def h_free(Ts, Ta, up, L):
    dT = max(abs(Ts - Ta), 0.01)
    Tf = (Ts + Ta) / 2 + 273.15
    k, nu = 0.0262 * (Tf / 300) ** 0.85, 15.9e-6 * (Tf / 300) ** 1.75
    Ra = G / Tf * dT * L ** 3 / nu ** 2 * 0.707
    return (0.54 if up else 0.27) * Ra ** 0.25 * k / L


def rad(T1, T2, eps):
    return eps * SIG * ((T1 + 273.15) ** 4 - (T2 + 273.15) ** 4)


def losses(Tb, Ts, Tt, cover=1.0):
    up = cover * A_SHEET * (h_free(Ts, T0, True, 0.05) * (Ts - T0) + rad(Ts, T0, EPS_PEI))
    edge = 4 * 0.187 * 0.010 * (10 * (Tb - T0))
    e = 1 / (1 / EPS_BED + 1 / EPS_TRAY - 1)
    gap = A_BED * (0.029 / (P.BED_SPACER * 1e-3) * (Tb - Tt) + rad(Tb, Tt, e)) + 4 * 0.10 * (Tb - Tt)      # air, radiation, screws
    tray = A_TRAY * (h_free(Tt, T0, False, 0.05) * (Tt - T0) + rad(Tt, T0, EPS_TRAY))
    return up, edge, gap, tray


def power(T, copper):
    """copper=True: resistance rises 0.39 %/K from its cold value. False: constant 3.6 A."""
    return B["v"] ** 2 / (B["r_cold_ohm"] * (1 + 0.0039 * (T - T0))) if copper else B["v"] * B["running_a"]


def warm(copper, t_end, target=None, cover=1.0):
    """target: hold it with an ideal controller. None: heater stuck on. cover: share of the top loss that remains."""
    def rhs(_, y):
        Tb, Ts, Tt = y
        up, edge, gap, tray = losses(Tb, Ts, Tt, cover)
        q = power(Tb, copper)
        if target is not None:
            q *= min(max((target - Tb) / 1.0, 0.0), 1.0)
        cond = H_MAG * A_BED * (Tb - Ts)
        return [(q - cond - edge - gap) / C_BED, (cond - up) / C_SHEET, (gap - tray) / C_TRAY]
    sol = solve_ivp(rhs, (0, t_end), [T0] * 3, max_step=20, rtol=1e-6, dense_output=True)
    assert sol.success
    t = np.linspace(0, t_end, int(t_end) + 1)
    return t, sol.sol(t)


def thermal():
    out, curves = {"warm_up": {}, "stuck_on": {}}, {}
    for label, cu, cover in (("constant_86W", False, 1.0), ("copper_heater", True, 1.0), ("covered_bed_86W", False, 0.25)):
        t, y = warm(cu, 21600, cover=cover)
        curves[label] = (t, y)
        rate = np.gradient(y[0], t)
        rows = {}
        for mat, T in TARGETS.items():
            ok = y[0].max() >= T
            k = int(np.argmax(y[0] >= T)) if ok else -1
            j = int(np.argmax(y[1] >= T - 5)) if y[1].max() >= T - 5 else -1
            rows[mat] = {"target_c": T, "minutes": float(t[k] / 60) if ok else None, "surface_within_5c_min": float(t[j] / 60) if j >= 0 else None,
                         "rate_5c_below_c_per_min": float(np.interp(T - 5, y[0][: int(y[0].argmax()) + 1], rate[: int(y[0].argmax()) + 1]) * 60) if ok else None}
        out["warm_up"][label] = rows
        fuse = {}
        for name, lag in zip(("good contact", "poor contact"), FUSE_LAG):
            Tf = y[0] - lag * (y[0] - y[2])
            for edge, lim in (("earliest", FUSE["open_c"] - FUSE["tol_minus"]), ("latest", FUSE["open_c"] + FUSE["tol_plus"])):
                hit = np.flatnonzero(Tf >= lim)
                fuse[f"{name}, {edge} {lim} C"] = {"opens": bool(hit.size), "minutes": float(t[hit[0]] / 60) if hit.size else None,
                                                 "plate_c": float(y[0][hit[0]]) if hit.size else float(y[0][-1])}
        out["stuck_on"][label] = {"steady_plate_c": float(y[0][-1]), "steady_tray_c": float(y[2][-1]), "fuse": fuse}
    hold = {}
    for mat, T in TARGETS.items():
        _, y = warm(True, 10800, T)
        Tb, Ts, Tt = y[:, -1]
        up, edge, gap, _ = losses(Tb, Ts, Tt)
        hold[mat] = {"power_w": up + edge + gap, "sheet_c": Ts, "tray_c": Tt, "fuse_c": [Tb - lag * (Tb - Tt) for lag in FUSE_LAG]}
    out["hold"] = hold
    hot = max(s["plate_c"] for lab in out["stuck_on"].values() for s in lab["fuse"].values())
    out["hottest_plate_with_fuse_c"] = hot
    cold_a = B["v"] / B["r_cold_ohm"]
    grow = 23.1e-6 * P.BED["hole_half"] * math.sqrt(2)
    out["electrical"] = {"cold_a": cold_a, "running_a": B["running_a"], "hb_load_pct": 100 * B["running_a"] / S["skr_pico"]["hb_max_a"],
                         "fuse_load_pct": 100 * cold_a / FUSE["dc_a"], "psu_load_pct": 100 * P.LOAD_W / S["psu_lrs_200_24"]["w_out"], "load_w": P.LOAD_W}
    out["corner_growth_mm"] = grow * (100 - T0) - grow * (hold["ABS"]["tray_c"] - T0)
    return out, curves


# ------------------------------------------------------------------ tolerances
def stack(items):
    """items: +- values. Worst case, and 3 sigma taking each value as a 3 sigma limit."""
    return sum(items), math.sqrt(sum(v * v for v in items))


def tolerance():
    out = {}
    # Arm level: height error of the nozzle between X -90 and +90, before the mesh
    span = P.BUILD[0]
    lv = {"tower squared to 0.10 mm per 100 mm": 0.10 / 100 * span, "tower end cut, 0.05 mm over 40 mm": 0.05 / 40 * span,
          "carriage pair, 0.02 mm over 70 mm": 0.02 / P.Z_CARR_SPACING * span, "z_bracket faces, 0.05 mm over 95 mm": 0.05 / 95 * span,
          "bed and tray flatness": 0.20}
    out["arm_level_mm"] = dict(zip(("worst", "three_sigma"), stack(lv.values())), items=lv)
    sk = {"spine square to Y beam, 0.10 per 100 mm": 0.10 / 100 * span, "rail straight in its slot": 0.05,
          "arm parallel to spine, 0.05 mm over 95 mm": 0.05 / 95 * span}
    out["xy_skew_mm"] = dict(zip(("worst", "three_sigma"), stack(sk.values())), items=sk)
    # Lead screw axis against the Z rail: the four floating nut holes must take it up
    nut = {"motor mount": 0.20, "motor pilot": 0.05, "coupler runout": 0.10, "z_bracket holes": 0.20, "rail to tower": 0.15}
    w, r = stack(nut.values())
    out["nut_float_mm"] = {"worst": w, "three_sigma": r, "items": nut, "hole_needed_mm": 3.0 + 2 * w}
    # Blind threads
    len_tol = {8: 0.29, 12: 0.35, 16: 0.35, 20: 0.42, 30: 0.42, 6: 0.24}
    rows = []
    for j in S["screw_joints"]:
        L = float(j["screw"].split("x")[1].replace("csk", ""))
        t = [len_tol[int(L)], 0.15] + ([0.15, 0.05] if j["id"] == "J16" else [])          # tray, spacer and washer
        over = L - j["stack"]
        lim = {"carriage": S["rail_mgn12h"]["thread_depth"], "nema17": S["nema17_34"]["thread_depth"], "slot": S["extrusion_2040"]["slot_depth"],
               "slot_m3": S["extrusion_2040"]["slot_depth"]}.get(j["into"])
        w, r = stack(t)
        rows.append({"id": j["id"], "joint": j["joint"], "screw": j["screw"], "past_mm": over, "bottom_mm": lim, "worst_mm": over + w,
                     "three_sigma_mm": over + r, "min_mm": over - w, "blind": lim is not None})
    out["screws"] = rows
    return out
