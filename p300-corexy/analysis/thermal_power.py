"""Heated-bed transient, thermal expansion and electrical budget for the P300 (Rev 3.0)."""

from __future__ import annotations

import csv
import math

import numpy as np
from scipy.integrate import solve_ivp

from _common import *  # noqa: F403
from _common import P, S, G

with open(HERE.parent / "electronics" / "WIRE_SCHEDULE.csv", encoding="utf-8-sig", newline="") as fh:
    WIRES = list(csv.DictReader(fh))

SIG = 5.670e-8
T0 = 22.0
A = P.BED_PLATE_X * P.BED_PLATE_Y * 1e-6                  # m^2
EDGE = 2 * (P.BED_PLATE_X + P.BED_PLATE_Y) * (P.BED_PLATE_THK + P.BED_PEI_THK) * 1e-6
LC = A / (2 * (P.BED_PLATE_X + P.BED_PLATE_Y) * 1e-3)     # area / perimeter
POWER = S["heated_bed"]["power_w"]
V = 24.0
C_PLATE = S["heated_bed"]["mass"] / 1e3 * 897.0           # J/K
C_TOP = S["bed_stack"]["sheet_mass"] / 1e3 * 490.0 + S["bed_stack"]["magnet_mass"] / 1e3 * 900.0
G_MAG = 0.3 / 1.0e-3 * A                                  # W/K through the 1 mm magnet (k = 0.3)
FOAM_T, FOAM_K, FOAM_RHO, FOAM_CP = 4e-3, 0.06, 250.0, 1300.0      # 4 mm pad as in cad/z_stage.py; foam properties assumed
EPS_TOP, EPS_BOT = 0.90, 0.85                             # PEI, solder mask / foam (typical)
TARGETS = {"PLA 60 °C": 60.0, "PETG 80 °C": 80.0, "ABS 100 °C": 100.0}
ALPHA_AL = 23.1e-6
TCR_CU = 0.0039


def h_conv(Ts: float, Ta: float, up: bool) -> float:
    """Free convection from a horizontal plate (McAdams), W/m^2K."""
    dT = max(Ts - Ta, 0.01)
    Tf = (Ts + Ta) / 2 + 273.15
    k = 0.0262 * (Tf / 300) ** 0.85
    nu = 15.9e-6 * (Tf / 300) ** 1.75
    Ra = G / Tf * dT * LC ** 3 / nu ** 2 * 0.707
    if up:
        Nu = 0.54 * Ra ** 0.25 if Ra < 1e7 else 0.15 * Ra ** (1 / 3)
    else:
        Nu = 0.27 * Ra ** 0.25
    return Nu * k / LC


def q_loss(Ts, up, eps, area=A, Ta=T0):
    return area * (h_conv(Ts, Ta, up) * (Ts - Ta)
                   + eps * SIG * ((Ts + 273.15) ** 4 - (Ta + 273.15) ** 4))


def rhs(_, y, foam, power):
    Tp, Tt, Ti = y
    up = q_loss(Tt, True, EPS_TOP) + q_loss(Tt, True, EPS_TOP, EDGE)
    top = G_MAG * (Tp - Tt)
    P_in = power(Tp)
    if foam:
        gf = FOAM_K / FOAM_T * A
        dn = gf * (Tp - Ti)
        dTi = (dn - q_loss(Ti, False, EPS_BOT)) / (FOAM_RHO * FOAM_T * A * FOAM_CP / 2)
    else:
        dn, dTi = q_loss(Tp, False, EPS_BOT), 0.0
    return [(P_in - top - dn) / C_PLATE, (top - up) / C_TOP, dTi]


def heat_up(foam, power, t_end=7200):
    sol = solve_ivp(rhs, (0, t_end), [T0] * 3, args=(foam, power), max_step=20, rtol=1e-6,
                    dense_output=True)
    assert sol.success
    return sol


def analyse(foam, power):
    sol = heat_up(foam, power)
    t = np.arange(0, 7200, 0.5)
    Tp, Tt, _ = sol.sol(t)
    out = {"max_plate_c": float(heat_up(foam, power, 40000).y[0, -1])}
    for name, T in TARGETS.items():
        out[name] = {"plate_time_min": float(t[np.argmax(Tp >= T)] / 60) if Tp.max() >= T else None,
                     "surface_within_3c_min": float(t[np.argmax(Tt >= T - 3)] / 60) if Tt.max() >= T - 3 else None,
                     "hold_power_w": hold_power(T, foam)}
    return out, (t, Tp, Tt)


def hold_power(T, foam):
    """Power needed to keep the plate at T."""
    lo, hi = T0, T
    for _ in range(60):
        Tt = (lo + hi) / 2
        up = q_loss(Tt, True, EPS_TOP) + q_loss(Tt, True, EPS_TOP, EDGE)
        lo, hi = (Tt, hi) if G_MAG * (T - Tt) > up else (lo, Tt)
    dn = q_loss(T, False, EPS_BOT)
    if foam:
        a, b = T0, T
        for _ in range(60):
            Ti = (a + b) / 2
            dn = FOAM_K / FOAM_T * A * (T - Ti)
            a, b = (Ti, b) if dn > q_loss(Ti, False, EPS_BOT) else (a, Ti)
    return up + dn


def expansion() -> dict:
    dT = 100.0 - T0
    e = ALPHA_AL * dT
    pitch = P.BED_HOLES_REL[1][0] - P.BED_HOLES_REL[0][0]
    radial = e * pitch / math.sqrt(2)
    Ep, nu, t = 68.9e3, 0.33, P.BED_PLATE_THK
    # plate with its four corner screws rigidly locked, treated as a simply supported 240 mm square
    s_locked = Ep * e / (1 - nu)
    s_crit = 2 * math.pi ** 2 * Ep / (12 * (1 - nu ** 2)) * (t / pitch) ** 2
    dT_crit = s_crit * (1 - nu) / (Ep * ALPHA_AL)
    # post-buckling shortening of a half-sine: e = (pi w / 2L)^2
    w = 2 * pitch / math.pi * math.sqrt(max(e - ALPHA_AL * dT_crit, 0))
    A_sp = math.pi / 4 * (16 ** 2 - 4 ** 2)
    k_sh = 4.0 / 3 * A_sp / P.BED_SPACER_H
    hb = S["heated_bed"]
    hole = hb["mount_clearance_hole_d"]                 # 4.0 mm holes, flat-under heads, no spot-face
    clear_old, clear = (P.M3_CLEAR_D - 3.0) / 2, (hole - 3.0) / 2
    head_d = hb["mount_screw_head"]["d"]                # ultra-thin flat head on top of the plate
    head_room = (hb["magnet_punch_d"] - head_d) / 2     # it sits in a punched hole of the magnetic sheet
    head_cover = (head_d - hole) / 2                    # ring of plate under the head when centred
    q = POWER / A
    dT_thk = q * t * 1e-3 / 138.0
    bow = ALPHA_AL * dT_thk * (P.BED_PLATE_X * math.sqrt(2)) ** 2 / (8 * t)
    # Rev 1 used countersunk M3x25 screws, which centre in the plate: the screw had to bend instead
    I3, free_len = math.pi * 2.5 ** 4 / 64, P.BED_SPACER_H
    csk_force = 3 * E_ST * I3 / free_len ** 3 * radial
    csk_stress = csk_force * free_len / (I3 / 1.25)
    return {"rev1_countersunk_screw_side_force_n": csk_force, "rev1_countersunk_screw_bending_mpa": csk_stress,
            "dT_k": dT, "growth_310mm": e * P.BED_PLATE_X, "growth_240mm": e * pitch,
            "radial_per_hole_mm": radial, "opposite_hole_if_one_fixed_mm": 2 * radial,
            "locked_stress_mpa": s_locked, "buckling_dT_k": dT_crit, "buckled_bow_mm": w,
            "spacer_shear_stiffness_n_per_mm": k_sh, "spacer_shear_force_n": k_sh * radial,
            "spacer_shear_strain": radial / P.BED_SPACER_H,
            "plate_stress_from_spacers_mpa": k_sh * radial * math.sqrt(2) / (pitch * t),
            "margin_3p4_hole_mm": clear_old - radial, "hole_d_mm": hole, "clearance_per_side_mm": clear,
            "margin_mm": clear - radial, "magnet_hole_margin_mm": head_room - radial, "head_overlap_mm": head_cover - radial,
            "min_hole_d_mm": 3.0 + 2 * (radial + 0.15),
            "through_thickness_dT_k": dT_thk, "through_thickness_bow_mm": bow}


AWG = {14: (8.286e-3, 3.3e-3), 18: (20.95e-3, 2.4e-3), 22: (52.96e-3, 1.7e-3)}    # ohm/m at 20 C, insulated OD m


def wire(name, awg, par, length, amps):
    r = AWG[awg][0] / par * (1 + TCR_CU * 25)             # copper at 45 C
    loop = 2 * length * r
    per_m = (amps / par) ** 2 * AWG[awg][0] * (1 + TCR_CU * 25)
    return {"name": name, "awg": awg, "parallel": par, "one_way_m": length, "amps": amps,
            "v_drop": amps * loop, "v_drop_pct": 100 * amps * loop / V, "heat_w": amps ** 2 * loop,
            "temp_rise_k": per_m / (15 * math.pi * AWG[awg][1])}


def electrical(hold) -> dict:
    L = S["electrical_load_w"]
    psu = S["psu"]["output_v"] * S["psu"]["output_a"]
    pico, lim = S["mainboard"]["bed_output_max_a"], S["bed_mosfet"]["rated_a"]
    fuse = S["fuses"]["bed_a"]
    run = {r["Wire_ID"]: float(r["Cut_Length_mm"]) / 1e3 for r in WIRES}
    peak = sum(L.values())
    i_bed = L["bed"] / V
    cold_bed = L["bed"] * (1 + TCR_CU * 78)
    cold_all = peak - L["bed"] + cold_bed
    stages = {
        "Everything at once": dict(L),
        "Stage 1: bed heating": {"bed": L["bed"], "hotend": 0, "motors": 0, "fans_logic": L["fans_logic"]},
        "Stage 2: hotend heating": {"bed": hold[60], "hotend": L["hotend"], "motors": 0, "fans_logic": L["fans_logic"]},
        "Printing PLA, average": {"bed": hold[60], "hotend": 30, "motors": L["motors"], "fans_logic": L["fans_logic"]},
        "Printing ABS, average": {"bed": hold[100], "hotend": 40, "motors": L["motors"], "fans_logic": L["fans_logic"]},
    }
    # LRS-350 derating curve: 100 % to 50 C, straight line to 60 % at 70 C
    amb = 50 + (1 - peak / psu) / 0.4 * 20
    return {"cold_all_on_if_hot_rating_w": cold_all,
            "cold_without_motors_if_hot_rating_w": cold_all - L["motors"],
            "cold_bed_only_with_logic_if_hot_rating_w": cold_bed + L["fans_logic"],
            "psu_w": psu, "peak_w": peak, "peak_a": peak / V, "peak_pct": 100 * peak / psu,
            "margin_w": psu - peak, "max_psu_ambient_at_peak_c": amb,
            "low_line_90vac_capacity_w": 0.8 * psu,
            "stages_w": stages, "stage_pct": {k: 100 * sum(v.values()) / psu for k, v in stages.items()},
            "bed_a": i_bed, "bed_mosfet_rated_a": lim, "pico_output_pct_if_used": 100 * i_bed / pico,
            "bed_fuse_a": fuse, "bed_fuse_pct_hot": 100 * i_bed / fuse,
            "bed_fuse_pct_cold_worst": 100 * i_bed * (1 + TCR_CU * 78) / fuse, "mosfet_pct": 100 * i_bed / lim, "mosfet_margin_a": lim - i_bed,
            "bed_r_ohm": V / i_bed,
            "cold_current_if_220w_is_hot_rating_a": i_bed * (1 + TCR_CU * 78),
            "power_at_100c_if_220w_is_cold_rating_w": L["bed"] / (1 + TCR_CU * 78),
            "wires": [wire("W06 supply to board", 14, 1, run["W06"], (peak - L["bed"]) / V),
                      wire("W07 supply to MOSFET", 14, 1, run["W07"], i_bed),
                      wire("W09 MOSFET to bed", 14, 1, run["W09"], i_bed),
                      wire("W15 hotend, doubled 22 AWG", 22, 2, run["W15"], L["hotend"] / V)]}


def plot(curves, res, el):
    fig = plt.figure(figsize=(14.5, 6.8))
    gs = fig.add_gridspec(2, 2, width_ratios=[1, 1.02], height_ratios=[2, 1.1], left=0.055, right=0.975,
                          top=0.85, bottom=0.1, hspace=0.55, wspace=0.38)
    a1, a2, a3 = fig.add_subplot(gs[:, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 1])
    for key, c, lab in (("foam", BLUE, "With 4 mm foam"), ("bare", ORANGE, "No insulation")):
        t, Tp, _ = curves[key]
        a1.plot(t / 60, Tp, color=c, label=lab)
        for n, T in TARGETS.items():
            tm = res[key][n]["plate_time_min"]
            if tm:
                a1.plot(tm, T, "o", ms=8, color=c, mec="white", mew=2, zorder=5)
                left = key == "foam"
                a1.annotate(f"{tm:.1f}", (tm, T), xytext=(-8 if left else 8, 5 if left else -13),
                            textcoords="offset points", ha="right" if left else "left")
    for n, T in TARGETS.items():
        a1.axhline(T, color=INK2, lw=1.2, ls=(0, (6, 4)), zorder=1)
        a1.text(29.7, T + 1, n, ha="right", color=INK2, fontsize=9)
    a1.set(xlim=(0, 30), ylim=(20, 145), xlabel="Time (minutes)", ylabel="Bed plate temperature (°C)")
    a1.set_title("Bed heat-up at a constant 220 W (labels in minutes)")
    a1.legend(loc="upper left")

    cols = {"bed": (BLUE, "Bed"), "hotend": (ORANGE, "Hotend"), "motors": (AQUA, "Motors"),
            "fans_logic": ("#f2a600", "Fans + board")}
    names = list(el["stages_w"])
    for i, n in enumerate(names):
        x = 0
        for k, (c, _) in cols.items():
            w = el["stages_w"][n][k]
            if w:
                a2.barh(i, w, left=x, color=c, height=0.55, edgecolor="white", linewidth=1.5, zorder=3)
            x += w
        a2.text(x + 3, i, f"{x:.0f} W", va="center", fontsize=9)
    a2.axvline(350.4, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
    a2.text(354, len(names) - 0.55, "PSU 350 W", color=INK2, fontsize=9, va="center")
    a2.set_yticks(range(len(names)), names)
    a2.set(xlim=(0, 420), ylim=(len(names) - 0.3, -0.6), xlabel="24 V load (W)")
    a2.set_title("PSU load by stage", pad=24)
    a2.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c, label=l) for c, l in cols.values()],
              ncol=4, loc="lower left", bbox_to_anchor=(-0.01, 0.98), handlelength=1, columnspacing=1.4)
    rows = [("PSU, everything on", el["peak_pct"]), ("PSU, staged start", max(v for k, v in el["stage_pct"].items() if "Stage" in k)),
            ("Rev 1: bed on SKR Pico", el["pico_output_pct_if_used"]), ("Now: 25 A bed MOSFET", el["mosfet_pct"])]
    a3.barh(range(4), [r[1] for r in rows], color=[BLUE, BLUE, "#c2c2c2", BLUE], height=0.5, zorder=3)
    for i, r in enumerate(rows):
        a3.text(r[1] + 1.5, i, f"{r[1]:.0f} %", va="center")
    a3.axvline(80, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=2)
    a3.text(81, 3.62, "80 % continuous guideline", color=INK2, fontsize=9, va="center")
    a3.set_yticks(range(4), [r[0] for r in rows])
    a3.set(xlim=(0, 120), ylim=(3.95, -0.5), xlabel="Share of rating used (%)")
    a3.set_title("How close each part runs to its rating")
    for a in (a2, a3):
        a.grid(axis="y", visible=False)
        a.tick_params(axis="y", length=0, labelcolor=INK)
    fig.text(0.055, 0.945, "Foam cuts the ABS wait, staged heating keeps the PSU under 80 % "
             f"and the 25 A MOSFET runs at {el['mosfet_pct']:.0f} %", fontsize=14, weight="semibold")
    fig.savefig(RESULTS / "thermal_and_power.png")
    plt.close(fig)


def main():
    const = lambda T: POWER
    cold = lambda T: POWER / (1 + TCR_CU * (T - 22))      # copper trace, 220 W stated cold
    res, curves = {}, {}
    for key, foam, pw in (("bare", False, const), ("foam", True, const),
                          ("bare_copper_ptc", False, cold), ("foam_copper_ptc", True, cold)):
        res[key], curves[key] = analyse(foam, pw)
        heading(key)
        for k, v in res[key].items():
            print(" ", k, v if isinstance(v, float) else {a: b and round(b, 2) for a, b in v.items()})
    ex = expansion()
    hold = {T: hold_power(float(T), True) for T in (60, 80, 100)}
    el = electrical(hold)
    heading("Thermal expansion")
    for k, v in ex.items():
        print(f"  {k}: {v:.4g}")
    heading("Electrical")
    for k, v in el.items():
        if k == "wires":
            for w in v:
                print("  ", {a: round(b, 3) if isinstance(b, float) else b for a, b in w.items()})
        else:
            print(f"  {k}: {v}")
    plot(curves, res, el)
    o1 = REV1["thermal_power"]
    check("Bed screw clearance left at 100 C", o1["expansion"]["margin_3p4_hole_mm"], ex["margin_mm"], ">=", 0.1, "mm")
    check("Screw head clearance in the magnetic sheet, 100 C", None, ex["magnet_hole_margin_mm"], ">=", 0.1, "mm", was="Screw head clearance in counterbore, 100 C")
    check("Screw head still covers the hole edge, 100 C", None, ex["head_overlap_mm"], ">=", 0.3, "mm")
    trip, stuck = S["bed_thermal_cutoff"]["trip_c"], res["foam"]["max_plate_c"]
    ptc = res["foam_copper_ptc"]["max_plate_c"]
    print(f"BUILD HOLD: insulated stuck-on plate {stuck:.2f} C constant, {ptc:.2f} C copper PTC. Disc opening unverified.")
    check("Constant 220 W only, insulated plate minus nominal disc setting", None, stuck - trip, ">=", 5, "C", rev2=REV2["thermal_power"]["bed_heating"]["foam"]["max_plate_c"] - 130)
    check("Nominal disc setting minus firmware limit, tolerance excluded", None, trip - 110, ">=", 5, "C", rev2=130 - 110)
    check("Bed switch load", o1["electrical"]["mosfet_pct"], el["mosfet_pct"], "<=", 80, "%")
    check("Bed fuse load, coldest bed", None, el["bed_fuse_pct_cold_worst"], "<=", 100, "%")
    check("24 V supply, nominal all-on only", o1["electrical"]["peak_pct"], el["peak_pct"], "<=", 100, "%")
    check("24 V supply, nominal staged averages", max(v for k, v in o1["electrical"]["stage_pct"].items() if "Stage" in k),
          max(v for k, v in el["stage_pct"].items() if "Stage" in k), "<=", 80, "%")
    check("Bed maximum with foam, constant 220 W", o1["bed_heating"]["foam"]["max_plate_c"], res["foam"]["max_plate_c"], ">=", 100, "C")
    check("Longest wire voltage drop", max(w["v_drop_pct"] for w in o1["electrical"]["wires"][:3]),
          max(w["v_drop_pct"] for w in el["wires"]), "<=", 3, "%")
    checks = show_checks()
    save_metrics("thermal_power", {"checks": checks, "bed_heating": res, "expansion": ex, "electrical": el,
                                   "area_m2": A, "heat_capacity_j_per_k": C_PLATE + C_TOP})
    print("\nSaved plot and metrics.")


if __name__ == "__main__":
    main()
