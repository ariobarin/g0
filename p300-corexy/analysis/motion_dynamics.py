"""CoreXY acceleration envelope, belt stretch, Z leadscrew and extruder checks for the P300 (Rev 3.0)."""

from __future__ import annotations

import math

import numpy as np

from _common import *  # noqa: F403
from _common import P, S, G

# 17HS4401 electrical data. Listings disagree (1.5-1.8 ohm, 2.8-3.8 mH); the 1.5 A-rated
# listing gives 1.8 ohm and 3.8 mH, which is also the pessimistic choice at speed.
R_PH = 1.8 + 0.4            # ohm, winding + driver FETs
L_PH = 3.8e-3               # H
V_BUS = 24.0
T_DRAG = 0.015              # N.m, detent/bearing drag lost from pull-out (assumed)
K_IRON = 1.0e-4             # N.m per rad/s, iron and eddy loss (assumed)
F_FRICTION = 4.0            # N, rails + belts + idlers (assumed)
SF = 1.5
DETENT = 0.022              # N.m, typical 17HS4401 detent torque (nominal, not on the listing)


# ---------------------------------------------------------------------------
# Motor torque and CoreXY acceleration
# ---------------------------------------------------------------------------
def pullout_torque(w: float, i_peak: float = I_PEAK) -> float:
    """Pull-out torque (N.m) at shaft speed w (rad/s), phasor model of a 50 pole-pair stepper.

    Maximise Kt*Iq subject to the driver current limit and the bus voltage limit.
    """
    we = 50 * w
    X, E = we * L_PH, KT_M * w
    th = np.linspace(0, math.pi / 2, 721)                # current angle ahead of the q axis
    # largest |I| on each angle that satisfies |V| <= Vbus  (quadratic in I)
    iq, idd = np.cos(th), -np.sin(th)
    a = R_PH ** 2 + X ** 2
    b = 2 * E * (R_PH * iq + X * idd)
    c = E ** 2 - V_BUS ** 2
    disc = b * b - 4 * a * c
    ok = disc >= 0
    imax = np.where(ok, (-b + np.sqrt(np.maximum(disc, 0))) / (2 * a), 0)
    i = np.clip(imax, 0, i_peak)
    # below the smaller root the voltage limit is violated too
    lo = np.where(ok, (-b - np.sqrt(np.maximum(disc, 0))) / (2 * a), np.inf)
    i = np.where(i >= np.maximum(lo, 0), i, 0)
    return max(0.0, KT_M * float((i * iq).max()) - T_DRAG - K_IRON * w)


def max_accel(v: float, direction: str, mx=M_TOOL, my=M_Y, sf=SF) -> float:
    """Path acceleration (mm/s^2) both motors can sustain at path speed v (mm/s)."""
    r = PULLEY_R * 1e-3
    cx, cy = {"x": (1, 0), "y": (0, 1), "diag": (2 ** -0.5, 2 ** -0.5)}[direction]
    best = math.inf
    for s in (1, -1):                                   # belts A and B: dA = dx + dy, dB = dx - dy
        ratio = cx + s * cy                             # belt speed / path speed
        w = abs(ratio) * v * 1e-3 / r
        need = abs((mx * cx + s * my * cy) / 2 + M_ROTOR_EQ * ratio)     # belt force per m/s^2
        fric = F_FRICTION * abs(cx + s * cy) / 2
        if need < 1e-9:
            continue
        best = min(best, max(0.0, pullout_torque(w) / r / sf - fric) / need)
    return best * 1e3


def corexy() -> dict:
    out = {"moving_x_kg": M_TOOL, "moving_y_kg": M_Y, "brief_moving_y_kg": 0.85,
           "gantry_parts_g": GANTRY_PARTS, "rotor_equiv_mass_kg_each": M_ROTOR_EQ,
           "run_current_a_peak": I_PEAK, "low_speed_pullout_nm": pullout_torque(1e-6), "table": {}}
    for v in (200, 300, 500):
        rpm = v / P.PULLEY_20T_PD / math.pi * 60
        out["table"][v] = {"motor_rpm_x": rpm, "torque_nm": pullout_torque(v / PULLEY_R),
                           "torque_diag_nm": pullout_torque(v * 2 ** 0.5 / PULLEY_R),
                           **{f"a_{d}": max_accel(v, d) for d in ("x", "y", "diag")},
                           "a_y_at_850g": max_accel(v, "y", my=0.85)}
    # speed at which the configured acceleration is still available on the diagonal with SF 1.5
    vs = np.linspace(50, 1500, 1451)
    ok = [v for v in vs if max_accel(v, "diag") >= ACCEL]
    out["configured_accel"] = ACCEL
    out["max_diag_speed_at_configured_accel"] = max(ok) if ok else 0.0
    return out


# ---------------------------------------------------------------------------
# Belt stretch
# ---------------------------------------------------------------------------
def belt_stretch(accel=ACCEL) -> dict:
    """Quasi-static toolhead lag. Each belt is two spans in parallel around its motor."""
    yb = P.NOMINAL_X_BEAM_Y + BELT_Y                   # belt runs from cad/xy_gantry.py, bed centre
    (mx, my), fy = P.AB_MOTOR_B_XY, P.FRONT_IDLER_R_XY[1]
    L1 = (mx - BELT_CLAMP_U) + (my - yb)               # clamp, joint idler, motor
    L2 = (my - fy) + 2 * mx + (yb - fy) + (mx - BELT_CLAMP_U)      # motor, front run, joint, clamp
    out = {"accel": accel, "segment_mm": [L1, L2]}
    for name, ea in (("nominal", BELT_EA), ("soft", BELT_EA_RANGE[0]), ("stiff", BELT_EA_RANGE[1])):
        kb = ea * (1 / L1 + 1 / L2)                    # N/mm per belt
        k_mag = 50 * T_PEAK * 1e3 / PULLEY_R ** 2      # stepper field stiffness at the belt
        kt = 1 / (1 / kb + 1 / k_mag)
        row = {"k_belt_n_per_mm": kb}
        for ax, mass in (("x", M_TOOL), ("y", M_Y)):
            F = mass * accel / 1e3
            row[ax] = {"force_n": F, "belt_stretch_um": 1e3 * F / (2 * kb),
                       "with_motor_lag_um": 1e3 * F / (2 * kt),
                       "ringing_first_peak_um": 2e3 * F / (2 * kt)}
            row[ax]["short_run_alone_FL_over_EA_um"] = 1e3 * F / 2 * L1 / ea
        out[name] = row
    kb = out["nominal"]["k_belt_n_per_mm"]
    # peak span tension: preload +/- share of the drive force; slack if it falls to zero
    dF = M_Y * accel / 1e3 / 2 * (1 / L1) / (1 / L1 + 1 / L2)      # short run takes most of it
    out["span_tension_min_max_n"] = [BELT_PRETENSION - dF, BELT_PRETENSION + dF]
    out["accel_at_slack_mm_s2"] = accel * BELT_PRETENSION / dF
    return out


# ---------------------------------------------------------------------------
# Z axis
# ---------------------------------------------------------------------------
ALPHA_N = math.radians(15)       # half thread angle of a TR profile


def screw(lead: float, pitch=2.0, d=8.0) -> dict:
    dm = d - pitch / 2                                 # pitch diameter, 7.0 mm
    lam = math.atan(lead / (math.pi * dm))
    return {"lead": lead, "pitch_diameter": dm, "lead_angle_deg": math.degrees(lam),
            "lead_angle_on_major_dia_deg": math.degrees(math.atan(lead / (math.pi * d))),
            "mu_crit_square_thread": math.tan(lam), "mu_crit": math.tan(lam) * math.cos(ALPHA_N),
            "mu_crit_on_major_dia": lead / (math.pi * d)}


def screw_torque(W: float, lead: float, mu: float, lift: bool) -> float:
    """N.mm to lift W, or the torque with which W drives the screw backwards (>0 = drops)."""
    dm = 7.0
    lam = math.atan(lead / (math.pi * dm))
    phi = math.atan(mu / math.cos(ALPHA_N))
    return W * dm / 2 * math.tan(lam + phi if lift else lam - phi)


def z_belt_teeth() -> float:
    """Teeth engaged on the Z motor pulley from the loop geometry."""
    m = np.array(P.Z_MOTOR_XY)
    a = np.array(P.Z_LEADSCREW_XY["front_right"]) - m
    b = np.array(P.Z_LEADSCREW_XY["rear"]) - m
    inner = math.acos(a @ b / np.linalg.norm(a) / np.linalg.norm(b))
    return (math.pi - inner) / (2 * math.pi) * 20


def z_axis() -> dict:
    W = M_BED * G
    out = {"load_n": W, "screws": {l: screw(l) for l in (2.0, 4.0, 8.0)}}

    # Euler buckling, minor diameter of TR8x2 = 5.5 mm, longest compressed length (bed at top)
    I = math.pi * 5.5 ** 4 / 64
    L = P.Z_LEADSCREW_LEN
    out["buckling"] = {}
    for name, K in (("fixed-free (worst)", 2.0), ("fixed-guided nut (real)", 0.7)):
        Pcr = math.pi ** 2 * E_ST * I / (K * L) ** 2
        out["buckling"][name] = {"P_cr_n": Pcr, "fos_shared": Pcr / (W / 3), "fos_one_screw": Pcr / W}

    # Power-off: net torque on the shared Z belt against the motor's detent torque
    out["power_off"] = {}
    for lead in (2.0, 4.0, 8.0):
        rows = {}
        for mu in (0.08, 0.10, 0.15, 0.20):
            for load, m in (("full 3.5 kg", M_BED), ("no print 2.5 kg", M_BED - 1.0)):
                T = screw_torque(m * G, lead, mu, False)
                rows[f"mu={mu:.2f}, {load}"] = {
                    "drive_torque_nmm": T, "detent_nmm": DETENT * 1e3,
                    "verdict": "self-locking" if T <= 0 else
                    ("held by detent only" if T < DETENT * 1e3 else "DROPS")}
        out["power_off"][f"TR8x{lead:g}"] = rows
    # friction below which detent plus friction no longer holds 3.5 kg on TR8x8
    mus = np.linspace(0.0, 0.4, 4001)
    T = np.array([screw_torque(W, 8.0, m, False) for m in mus]) / 1e3
    out["mu_needed_with_detent_3p5kg"] = float(mus[np.argmax(T < DETENT)])

    # Lifting and the Z belt
    lead = P.Z_LEADSCREW_LEAD
    a, v = Z_ACCEL, Z_SPEED                             # printer.cfg max_z_accel, max_z_velocity
    i_z = I_Z_RMS * 2 ** 0.5                            # A peak
    F = M_BED * (G + a / 1e3)
    J = 3 * (0.5 * S["leadscrew"]["mass"] / 1e3 * 0.0036 ** 2 + J_PULLEY) + J_ROTOR + J_PULLEY
    T_in = J * (a / lead * 2 * math.pi) * 1e3
    eff = S["z_load"]["screw_efficiency"]
    teeth = z_belt_teeth()
    lim = S["z_load"]["max_n_per_belt_tooth"]
    T_eta = F * lead / (2 * math.pi * eff) + T_in
    T_mu = screw_torque(F, lead, 0.15, True) + T_in
    avail = pullout_torque(v / lead * 2 * math.pi, i_z) * 1e3
    stall = KT_M * i_z * 1e3                            # most the motor can pull if the bed jams
    out["z_belt"] = {
        "teeth_engaged": teeth, "lift_force_n": F, "torque_eta30_nmm": T_eta,
        "torque_mu015_nmm": T_mu, "motor_available_nmm": avail, "motor_fos_eta30": avail / T_eta,
        "belt_force_eta30_n": T_eta / PULLEY_R, "per_tooth_eta30_n": T_eta / PULLEY_R / teeth,
        "tooth_fos_eta30": lim / (T_eta / PULLEY_R / teeth),
        "tooth_fos_mu015": lim / (T_mu / PULLEY_R / teeth),
        "run_current_a_rms": I_Z_RMS, "motor_rpm": v / lead * 60, "stall_torque_nmm": stall,
        "per_tooth_at_motor_stall_n": stall / PULLEY_R / teeth,
        "stall_tooth_fos": lim / (stall / PULLEY_R / teeth),
        "current_limit_for_tooth_limit_a_peak": i_z * lim * teeth * PULLEY_R / stall,
        "current_limit_for_tooth_limit_a_rms": I_Z_RMS * lim * teeth * PULLEY_R / stall}
    out["fitted_screw"] = {
        "lead_mm": lead, "microsteps_per_mm": 200 * 16 / lead,
        "lift_torque_mu015_nmm": screw_torque(F, lead, 0.15, True),
        "hold_torque_poweroff_mu010_nmm": screw_torque(W, lead, 0.10, False),
        "lock_margin_mu010": 0.10 / screw(lead)["mu_crit"], "lock_margin_mu015": 0.15 / screw(lead)["mu_crit"]}
    return out


# ---------------------------------------------------------------------------
# Extruder
# ---------------------------------------------------------------------------
def extruder(q=20.0) -> dict:
    (a, b), (c, d) = S["extruder_gears"]["gear_ratio"]
    ratio = a / b * c / d
    rot = S["extruder_gears"]["klipper_rotation_distance_start"]
    r_drive = rot / (2 * math.pi)                       # mm, effective hob radius
    v = q / (math.pi * 1.75 ** 2 / 4)
    share = I_E_RMS * 2 ** 0.5 / S["nema14"]["rated_current_a"]
    T = S["nema14"]["holding_torque_nm"] / 2 ** 0.5 * 0.85    # microstepping, 15 % speed/drag loss
    eta = 0.85                                          # two spur stages
    force = T * 1e3 * ratio * eta / r_drive
    fw_ratio = math.prod(float(p.split(":")[0]) / float(p.split(":")[1])
                         for p in FW.get("extruder", "gear_ratio").split(","))
    fw_step = FW.getfloat("extruder", "rotation_distance") / fw_ratio
    return {"gear_ratio": ratio, "rotation_distance_mm": rot, "filament_speed_mm_s": v,
            "motor_rpm": v / rot * ratio * 60, "push_force_n": force,
            "run_current_a_rms": I_E_RMS, "current_share_of_rated_peak": share,
            "push_force_at_run_current_n": min(share, 1.0) * force,
            "fos_vs_40n": force / 40, "fos_vs_40n_at_run_current": min(share, 1.0) * force / 40,
            "filament_stress_at_40n_mpa": 40 / (math.pi * 1.75 ** 2 / 4),
            "firmware_mm_per_motor_rev": fw_step,
            "hgx_mm_per_motor_rev": rot / ratio,
            "firmware_extrusion_error_pct": 100 * ((rot / ratio) / fw_step - 1)}


# ---------------------------------------------------------------------------
def plot(cx, z):
    fig = plt.figure(figsize=(14, 6.4))
    gs = fig.add_gridspec(2, 2, height_ratios=[2.1, 1], hspace=0.16, wspace=0.2,
                          left=0.06, right=0.975, top=0.86, bottom=0.1)
    a1, at, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[:, 1])
    v = np.linspace(20, 700, 171)
    for d, c, lab in (("x", BLUE, "X moves"), ("y", ORANGE, "Y moves"), ("diag", AQUA, "45° diagonal")):
        a1.plot(v, [max_accel(x, d) / 1e3 for x in v], color=c, label=lab)
    a1.axhline(ACCEL / 1e3, color=INK2, lw=1.5, ls=(0, (6, 4)))
    a1.text(15, ACCEL / 1e3 + 2.2, f"Configured limit {ACCEL:,.0f} mm/s²", color=INK2, fontsize=9)
    a1.set(xlim=(0, 700), ylim=(0, 100), ylabel="Max acceleration\n(1,000 mm/s²)")
    a1.set_title("Motor-limited acceleration, safety factor 1.5")
    a1.legend(loc="upper right")
    a1.tick_params(labelbottom=False)
    at.plot(v, [pullout_torque(x / PULLEY_R) for x in v], color=BLUE)
    at.set(xlim=(0, 700), ylim=(0, 0.32), xlabel="Print speed (mm/s). On a diagonal one motor turns 1.41x faster",
           ylabel="Motor torque\n(N·m)")
    at.text(15, 0.04, f"17HS4401 pull-out at 24 V, {I_XY_RMS:g} A RMS", color=INK2, fontsize=9)

    lead = np.linspace(0.5, 10, 200)
    crit = [screw(x)["mu_crit"] for x in lead]
    a2.axhspan(0.10, 0.20, color="#f0f0f0", lw=0, zorder=0)
    a2.text(0.15, 0.187, "Greased brass on steel: 0.10-0.20", color=INK2, fontsize=9)
    a2.plot(lead, crit, color=BLUE)
    a2.fill_between(lead, 0, crit, color=BLUE, alpha=0.10, lw=0)
    for x, dx, dy in ((2.0, 12, -12), (4.0, 12, -10), (8.0, 10, -14)):
        y = screw(x)["mu_crit"]
        new = x == P.Z_LEADSCREW_LEAD
        a2.plot(x, y, "o", ms=11 if new else 9, color=ORANGE if new else BLUE, mec="white", mew=2, zorder=5)
        a2.annotate(f"TR8x{x:g}: {y:.3f}" + (" (fitted)" if new else ""), (x, y), xytext=(dx, dy), textcoords="offset points", weight="semibold")
    a2.text(7.6, 0.06, "Bed drives the\nscrews backwards", ha="center", color=INK)
    a2.text(2.6, 0.34, "Self-locking", ha="center", color=INK)
    a2.set(xlim=(0, 10), ylim=(0, 0.45), xlabel="Screw lead (mm per turn)",
           ylabel="Thread friction coefficient needed to hold the bed")
    a2.set_title("Only the 2 mm lead can self-lock with grease")
    fig.text(0.06, 0.945, f"Motors have headroom at {ACCEL:,.0f} mm/s², and the TR8x2 screws hold the bed without power",
             fontsize=14, weight="semibold")
    fig.savefig(RESULTS / "motion_dynamics_curves.png")
    plt.close(fig)


def show(d, ind=0):
    for k, v in d.items():
        if isinstance(v, dict):
            print(" " * ind + f"{k}:")
            show(v, ind + 2)
        else:
            print(" " * ind + f"{k}: {v:.4g}" if isinstance(v, float) else " " * ind + f"{k}: {v}")


def main():
    out = {"corexy": corexy(), "belt_stretch": belt_stretch(), "z_axis": z_axis(), "extruder": extruder()}
    for k, v in out.items():
        heading(k)
        show(v)
    plot(out["corexy"], out["z_axis"])
    o1, z, zb = REV1["motion_dynamics"], out["z_axis"], out["z_axis"]["z_belt"]
    # friction margin at the bottom of the greased range (0.10): above 1 the bed stays put by itself
    check("Screw friction margin, greased (0.10 / mu_crit)", 0.10 / o1["z_axis"]["screws"]["8.0"]["mu_crit"],
          z["fitted_screw"]["lock_margin_mu010"], ">=", 1)
    # torque the 3.5 kg bed puts on the unpowered motor; zero or less = self-locking
    check("Power-off drive torque at friction 0.10", o1["z_axis"]["power_off"]["TR8x8"]["mu=0.10, full 3.5 kg"]["drive_torque_nmm"],
          z["fitted_screw"]["hold_torque_poweroff_mu010_nmm"], "<=", 0, "N.mm")
    check("Z belt tooth factor, lifting", o1["z_axis"]["z_belt"]["tooth_fos_eta30"], zb["tooth_fos_eta30"], ">=", 1.5)
    check("Z belt tooth factor, bed jammed", o1["z_axis"]["z_belt"]["stall_tooth_fos"], zb["stall_tooth_fos"], ">=", 1)
    check("Z motor torque factor", o1["z_axis"]["z_belt"]["motor_fos_eta30"], zb["motor_fos_eta30"], ">=", 1.5)
    check("Screw buckling factor", o1["z_axis"]["buckling"]["fixed-free (worst)"]["fos_shared"],
          z["buckling"]["fixed-free (worst)"]["fos_shared"], ">=", 3)
    check("Motor acceleration / max_accel, 300 mm/s diagonal", o1["corexy"]["table"]["300"]["a_diag"] / 8000,
          out["corexy"]["table"][300]["a_diag"] / ACCEL, ">=", 1)
    check("Belt tension stays above zero (slack accel / max_accel)", o1["belt_stretch"]["accel_at_slack_mm_s2"] / 8000,
          out["belt_stretch"]["accel_at_slack_mm_s2"] / ACCEL, ">=", 1.5)
    check("Extruder steps error, firmware vs gears", abs(o1["extruder"]["software_overextrusion_pct"]),
          abs(out["extruder"]["firmware_extrusion_error_pct"]), "<=", 1, "%")
    out["checks"] = show_checks()
    save_metrics("motion_dynamics", out)
    print("\nSaved plot and metrics.")


if __name__ == "__main__":
    main()
