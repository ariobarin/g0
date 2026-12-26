"""P180 Mini engineering analysis: runs everything, writes results/ and ENGINEERING_ANALYSIS.md.

Run:  .venv/Scripts/python.exe p180-mini/analysis/fea_p180.py      exits 1 if a check fails.

The checks judge the released CAD ("cad"). A second machine, "foot", adds the optional printed tower_foot
(structure.TOWER_FOOT) for comparison only.
"""
from __future__ import annotations

import json
import math
import sys

import numpy as np

import drives_thermal_tolerance as dt
import structure as st
from _inputs import *  # noqa: F403
from _inputs import FW, P, P300, S, plt

checks: list[dict] = []
HEIGHTS = (0.0, 90.0, 180.0)


def check(group, name, value, sense, limit, unit=""):
    ok = value >= limit if sense == ">=" else value <= limit
    checks.append({"group": group, "check": name, "value": value, "limit": f"{sense} {limit:g}", "unit": unit, "pass": bool(ok)})


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(x) for x in v]
    if hasattr(v, "item"):
        v = v.item()
    return float(f"{v:.5g}") if isinstance(v, float) else v


def structure():
    out = {}
    build = st.build
    for name, extra in (("cad", False), ("foot", True)):
        st.build = lambda **k: build(**{"tower_foot": extra, **k})
        sag = st.sag_study()
        pl = st.print_load(DESIGN_ACCEL)
        out[name] = {
            "sag": sag,
            "modes": {z: st.modes(z=z, spool=True) for z in HEIGHTS},
            "modes_no_spool": st.modes(z=90.0, spool=False),
            "peak": {a: {z: st.shaper(a, z=z)[2] for z in HEIGHTS} for a in "xy"},
            "peak_range": {a: sorted(st.shaper(a, z=z, x=x, y=y, joints=j, printed=q)[2] for z, x, y, j, q in (
                (90, 0, 0, 0.5, 1), (90, 0, 0, 2, 1), (90, 0, 0, 1, 0.7), (0, -90, -90, 1, 1), (0, 90, 90, 1, 1), (180, -90, -90, 1, 1), (180, 90, 90, 1, 1)))
                for a in "xy"},
            "frf": {a: st.shaper(a, z=90.0)[:2] for a in "xy"},
            "print_von_mises": pl["von_mises"], "nozzle_dyn": pl["nozzle_dyn"]}
        out[name]["plot"] = (pl["f"], pl["n"], pl["base"])
    st.build = build
    f, n = st.build(x=90, z=180)
    u = f.solve(f.force(n["bed"], (93, 93, P.BED_TOP), (0, 0, -2)))
    out["corner_push_mm"] = -f.disp(u, n["bed"], (93, 93, P.BED_TOP))[2]
    w = 9.81 * P.HEAD_KG
    s = st.ext("X", 250, "z", "y", lateral=10.0)
    L = P.HX - P.Z_RAIL_X
    q = (P.EXT["kg_per_m"] + MU_RAIL) * 9.81 / 1000
    out["arm_bending_mm"] = w * L ** 3 / (3 * s.EIy) + q * L ** 4 / (8 * s.EIy)
    out["solver_error"] = st.verify_solver()
    return out


# ------------------------------------------------------------------ plots
def plot_structure(r):
    fig = plt.figure(figsize=(14, 9.4))
    fig.suptitle("P180 Mini structure: sag, modes and resonance (calculated, not measured)", x=0.02, ha="left", fontsize=14, fontweight="bold")
    gs = fig.add_gridspec(2, 2, left=0.055, right=0.985, top=0.90, bottom=0.07, hspace=0.32, wspace=0.18)
    ax = fig.add_subplot(gs[0, 0], projection="3d")
    f, n, u = r["cad"]["plot"]
    X = np.array(f.xyz)
    U = np.array([u[6 * i:6 * i + 3] for i in range(len(X))]) * 200
    for i, j, s, _ in f.beams:
        a, b = X[[i, j]].T, (X + U)[[i, j]].T
        ax.plot(*a, color="#c9ccd1", lw=1.4)
        ax.plot(*b, color=BLUE if s.kind == "extrusion" else ORANGE, lw=3)
    ax.set_box_aspect(np.ptp(X, axis=0))
    ax.view_init(22, -58)
    ax.set(xticks=(-200, -100, 0, 100), yticks=(-100, 0, 100), zticks=(0, 100, 200, 300))
    ax.set_xlabel("X, mm", labelpad=12)
    ax.set_ylabel("Y, mm", labelpad=8)
    ax.set_zlabel("Z, mm")
    ax.set_title("Shape under gravity and 45 N belts, x200 (Z 180, X +90)\nblue: 2040 with rails, orange: printed and plates, grey: unloaded")
    ax = fig.add_subplot(gs[0, 1])
    for name, c, ls, dy in (("cad", BLUE, "-", -22), ("foot", ORANGE, "--", 14)):
        sg = r[name]["sag"][180.0]
        ax.plot(sg["x"] + 90, sg["nozzle"], color=c, ls=ls)
        ax.annotate(f"{'released CAD' if name == 'cad' else 'with optional tower_foot'}: {sg['over_travel']:.3f} mm across X", (90, np.interp(0, sg["x"], sg["nozzle"])),
                    xytext=(0, dy), textcoords="offset points", color=c, ha="center", fontweight="bold")
    ax.set_ylim(min(r["cad"]["sag"][180.0]["nozzle"]) - 0.04, 0.02)
    ax.set(xlabel="Nozzle X, mm (Klipper)", ylabel="Nozzle height change, mm")
    ax.set_title("Nozzle sag along the arm at Z 180\nZ homing removes the constant part; only the slope is left for the mesh")
    ax = fig.add_subplot(gs[1, 0])
    k = np.arange(6)
    for off, name, c in ((-0.2, "cad", BLUE), (0.2, "foot", ORANGE)):
        hz = [m["hz"] for m in r[name]["modes"][90.0]]
        ax.bar(k + off, hz, 0.36, color=c, label="released CAD" if name == "cad" else "with optional tower_foot")
        for x, h in zip(k + off, hz):
            ax.text(x, h + 1, f"{h:.0f}", ha="center", fontsize=9)
    ax.set_xticks(k, [f"{i + 1}\n{m['shape']}" for i, m in enumerate(r["cad"]["modes"][90.0])], fontsize=8.5)
    ax.set(ylabel="Frequency, Hz")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left")
    ax.set_title("First six modes, nozzle at mid-height, full spool (shape names: released CAD)")
    ax = fig.add_subplot(gs[1, 1])
    for a, c in (("x", BLUE), ("y", GREEN)):
        hz, H = r["cad"]["frf"][a]
        pk = hz[H.argmax()]
        ax.plot(hz, H, color=c)
        ax.annotate(f"{a.upper()} peak {pk:.0f} Hz", (pk, H.max()), xytext=(8, -4), textcoords="offset points", color=c, fontweight="bold")
    ax.set(xlim=(10, 130), ylim=(0, None), xlabel="Frequency, Hz", ylabel="Nozzle to bed movement / commanded movement")
    ax.set_title("What the input shaper must cancel, released CAD, Z 90")
    fig.savefig(RESULTS / "p180_fea_deflection_modal.png")
    plt.close(fig)


def plot_thermal(th, curves):
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 5.8))
    fig.suptitle("P180 Mini bed: 86 W, 24 V (calculated, 22 °C room)", x=0.02, ha="left", fontsize=14, fontweight="bold")
    fig.subplots_adjust(left=0.055, right=0.985, top=0.84, bottom=0.11, wspace=0.16)
    for label, c, name, dy in (("constant_86W", BLUE, "constant 86 W", 10), ("copper_heater", ORANGE, "copper track, loses power as it warms", -32)):
        t, y = curves[label]
        a.plot(t / 60, y[0], color=c)
        i = 60 * 33
        a.annotate(name, (33, y[0][i]), xytext=(0, dy), textcoords="offset points", color=c, ha="center", fontweight="bold")
        for mat, T in dt.TARGETS.items():
            m = th["warm_up"][label][mat]["minutes"]
            if m and m < 45:
                a.plot(m, T, "o", color=c, ms=7)
                left = c == BLUE
                a.annotate(f"{m:.0f} min", (m, T), xytext=(-7, 5) if left else (7, -13), textcoords="offset points", fontsize=9, color=c, ha="right" if left else "left")
    for mat, T in dt.TARGETS.items():
        a.axhline(T, color=GREY, lw=0.9, ls=":")
        a.text(0.4, T + 1, f"{mat} {T:.0f} °C", fontsize=9, color=INK2) if T > 60 else a.text(44.6, T + 1, f"{mat} {T:.0f} °C", fontsize=9, color=INK2, ha="right")
    a.set(xlim=(0, 45), ylim=(20, 125), xlabel="Minutes from cold", ylabel="Plate temperature, °C")
    a.set_title("Warm-up of the bare, open bed")
    for label, c, name, ty in (("covered_bed_86W", RED, "covered bed, 86 W", None), ("constant_86W", BLUE, "open bed, 86 W", None), ("copper_heater", ORANGE, "open bed, copper track", None)):
        t, y = curves[label]
        k = t <= 9000
        b.plot(t[k] / 60, y[0][k], color=c)
        at, dy = {RED: (40, -4), BLUE: (62, 7), ORANGE: (62, -16)}[c]
        b.annotate(name, (at, y[0][60 * at]), xytext=(8, dy) if c == RED else (0, dy), textcoords="offset points", color=c, fontweight="bold")
    lo, hi = dt.FUSE["open_c"] - dt.FUSE["tol_minus"], dt.FUSE["open_c"]
    b.axhspan(lo, hi, color="#f6c9c9", alpha=0.8, lw=0)
    b.text(148, (lo + hi) / 2, "cut-off opens at 112 to 117 °C", va="center", ha="right", fontsize=9.5)
    b.axhline(dt.FUSE["holding_c"], color=GREY, ls=":", lw=1)
    b.text(148, dt.FUSE["holding_c"] + 1.5, "cut-off may be held at 102 °C", fontsize=9, color=INK2, ha="right")
    b.set(xlim=(0, 150), ylim=(20, 190), xlabel="Minutes with the heater stuck on", ylabel="Plate temperature if nothing opened, °C")
    b.set_title("Heater stuck on")
    fig.savefig(RESULTS / "p180_thermal_dynamics.png")
    plt.close(fig)


# ------------------------------------------------------------------ main
def main():
    r = structure()
    parts, part_notes = dt.printed_parts(MAX_ACCEL)
    dr, (th, curves), tol = dt.drives(), dt.thermal(), dt.tolerance()
    cad = r["cad"]
    aged = max(np.ptp([st.nozzle(f, n, f.solve(f.gravity() + st.belt_load(f, n, BELT_T_HIGH)))[2] for f, n in
                       (st.build(x=x, z=180.0, tension=1, printed=0.4) for x in (-90, 90))]), 0)
    slope = {k: max(v["over_travel"] for v in r[k]["sag"].values()) for k in ("cad", "foot")}
    total = {k: max(v["total"] for v in r[k]["sag"].values()) for k in ("cad", "foot")}
    fx, fy = (float(FW.get("input_shaper", f"shaper_freq_{a}")) for a in "xy")
    pk = {a: list(cad["peak"][a].values()) for a in "xy"}
    lim = {a: st.shaper_accel(min(pk[a])) for a in "xy"}

    c = lambda *a: check("Structure", *a)
    c("Solver against closed-form beams, worst error", 100 * r["solver_error"], "<=", 1, "%")
    c("X arm: elastic bending at the tip, arm alone", r["arm_bending_mm"], "<=", 0.05, "mm")
    c("Nozzle height change across 180 mm of X, new parts", slope["cad"], "<=", 0.05, "mm")
    c("2040 yield safety, gravity + 45 N belts + 5,000 mm/s2", YIELD_AL / cad["print_von_mises"], ">=", 5)
    c("Tower foot stays pressed on the spine, front edge total", -sum(cad["sag"][180.0]["contact"]), ">=", 0, "N")
    c("X shaper value in printer.cfg against FEA, error", 100 * abs(fx / float(np.mean(pk["x"])) - 1), "<=", 10, "%")
    c("Y shaper value in printer.cfg against FEA, error", 100 * abs(fy / float(np.mean(pk["y"])) - 1), "<=", 10, "%")
    c("max_accel over the X shaper limit", MAX_ACCEL / lim["x"], "<=", 1)
    c("max_accel over the Y shaper limit", MAX_ACCEL / lim["y"], "<=", 1)
    for q in parts:
        if q["fos_creep"] < 1e6:                                   # parts with a lasting load
            check("Printed parts", q["part"] + ": creep", q["fos_creep"], ">=", LIM_CREEP)
        check("Printed parts", q["part"] + ": peak", q["fos_peak"], ">=", LIM_PEAK)
    c = lambda *a: check("Drives", *a)
    c("Lead screw: greased friction over the locking value", dr["z"]["friction_margin"], ">=", 1)
    c("Lead screw: torque that turns it with power off, friction 0.10", dr["z"]["back_drive_torque_nmm"]["0.1"], "<=", 0, "N.mm")
    c("Z motor torque over lifting torque", dr["z"]["torque_margin"], ">=", 2)
    c("Z end stop: friction of its three M5 screws over the thrust of a stalled motor", part_notes["z_stop_screw_margin"], ">=", 2)
    c("Lead screw buckling", dr["z"]["buckling_fos"], ">=", 3)
    for a in "xy":
        c(f"{a.upper()} motor force at 300 mm/s over need, printer.cfg accel", dr[a]["margin_at_firmware_accel"], ">=", 1.5)
        c(f"{a.upper()} motor force at 300 mm/s over need, 5,000 mm/s2", dr[a]["margin_at_5000"], ">=", 1.5)
        c(f"{a.upper()} belt stays taut at 35 N", dr[a]["belt_slack_margin"], ">=", 1.5)
    c = lambda *a: check("Bed", *a)
    wu = th["warm_up"]["copper_heater"]
    c("60 °C from cold, slower model", wu["PLA"]["minutes"], "<=", 10, "min")
    c("80 °C from cold, slower model", wu["PETG"]["minutes"], "<=", 20, "min")
    c("100 °C can be reached, slower model: plate maximum", th["stuck_on"]["copper_heater"]["steady_plate_c"], ">=", 100, "°C")
    gain, window = FW.getfloat("verify_heater heater_bed", "heating_gain"), FW.getfloat("verify_heater heater_bed", "check_gain_time")
    c("verify_heater: rise in its window over the rise it asks for, at 95 °C", wu["ABS"]["rate_5c_below_c_per_min"] * window / 60 / gain, ">=", 2)
    c("Cut-off stays below its holding limit with the bed at 100 °C", max(th["hold"]["ABS"]["fuse_c"]), "<=", dt.FUSE["holding_c"], "°C")
    c("Heater stuck on, open bed: hottest plate", th["stuck_on"]["constant_86W"]["steady_plate_c"], "<=", 130, "°C")
    cov = th["stuck_on"]["covered_bed_86W"]["fuse"]
    c("Heater stuck on, covered bed: cut-off opens in every case (1 = yes)", int(all(v["opens"] for v in cov.values())), ">=", 1)
    c("Heater stuck on, covered bed: plate when it opens", max(v["plate_c"] for v in cov.values()), "<=", 130, "°C")
    el = th["electrical"]
    c("SKR Pico bed output load", el["hb_load_pct"], "<=", 50, "%")
    c("Cut-off current load, cold bed, 24 V DC rating", el["fuse_load_pct"], "<=", 80, "%")
    c("24 V supply load, everything on", el["psu_load_pct"], "<=", 85, "%")
    c("Bed corner growth against 0.20 mm hole clearance", th["corner_growth_mm"], "<=", 0.20, "mm")
    c = lambda *a: check("Tolerances", *a)
    c("Arm level across X, 3 sigma, before the mesh", tol["arm_level_mm"]["three_sigma"], "<=", 0.5, "mm")
    c("Arm level across X, worst case, before the mesh", tol["arm_level_mm"]["worst"], "<=", 1.0, "mm")
    c("Skew X to Y over 180 mm, 3 sigma, before correction", tol["xy_skew_mm"]["three_sigma"], "<=", 0.3, "mm")
    c("Z nut: hole diameter needed for the worst case", tol["nut_float_mm"]["hole_needed_mm"], "<=", 4.5, "mm")
    blind = [s for s in tol["screws"] if s["blind"]]
    c("Blind screws: smallest room before bottoming, 3 sigma", min(s["bottom_mm"] - s["three_sigma_mm"] for s in blind), ">=", 0, "mm")
    c("Blind screws: smallest room, worst case", min(s["bottom_mm"] - s["worst_mm"] for s in blind), ">=", 0, "mm")

    j16 = next(s for s in tol["screws"] if s["id"] == "J16")
    open_items = [
        f"The first mode at Z 90 is {cad['modes'][90.0][0]['hz']:.1f} Hz. The optional tower_foot raises it to {r['foot']['modes'][90.0][0]['hz']:.1f} Hz. It is not in the CAD, BOM or part count.",
        f"The total nozzle drop is {total['cad']:.2f} mm. It does not meet the brief's 0.05 mm. Z homing removes it, apart from the {slope['cad']:.3f} mm across X.",
        f"Once the plastic has crept to 40 % of its stiffness, the change across X grows to {aged:.3f} mm, over the 0.05 mm limit. The bed mesh corrects it.",
        f"5,000 mm/s2 is not supported in Y: the bed resonates at {min(pk['y']):.0f} Hz, which allows {lim['y']:.0f} mm/s2 with an MZV shaper. printer.cfg uses {MAX_ACCEL:.0f}.",
        f"100 C takes {th['warm_up']['constant_86W']['ABS']['minutes']:.0f} to {wu['ABS']['minutes']:.0f} minutes and leaves only {dt.power(100, True) - th['hold']['ABS']['power_w']:.0f} W spare in the slower model. A draught can stop it.",
        f"With the heater stuck on in open air the plate settles at {th['stuck_on']['copper_heater']['steady_plate_c']:.0f} to {th['stuck_on']['constant_86W']['steady_plate_c']:.0f} C, so the 117 C cut-off may never open. The bed limits itself there.",
        f"J16 (M3x12 through a 0.5 mm washer, tray and spacer into the Y carriage) reaches {j16['past_mm']:.2f} mm, {j16['worst_mm']:.2f} mm in the worst case, in a 3.5 mm thread. Without the washer it can bottom. Measure it.",
        "Print motor_mount with its lower edge on the bed, as the STL is exported. With the motor plate down it has a creep factor of "
        f"{part_notes['motor_mount_flat_creep_fos']:.2f} (limit {LIM_CREEP}).",
        f"The Z motor carries {dr['z']['load_n']:.0f} N along its shaft; 10 N is typical for its size.",
    ]
    skip = ("plot", "frf")
    metrics = {
        "status": "calculated, nothing built or measured",
        "checks_passed": sum(q["pass"] for q in checks), "checks_total": len(checks), "failing": [q["check"] for q in checks if not q["pass"]],
        "checks_apply_to": "the released CAD: cad/params.py with the z_bracket, feet and PSU cradles of the CAD files, without tower_foot", "open_items": open_items, "checks": checks, "tower_foot_mm": st.TOWER_FOOT,
        "structure": {k: ({a: b for a, b in v.items() if a not in skip} if isinstance(v, dict) else v) for k, v in r.items()},
        "nozzle_height_change_across_x_mm": slope, "nozzle_drop_total_mm": total, "nozzle_height_change_aged_plastic_mm": aged,
        "shaper": {"configured_hz": {"x": fx, "y": fy}, "fea_hz": pk, "accel_limit_mm_s2": lim, "max_accel_mm_s2": MAX_ACCEL},
        "printed_parts": parts, "printed_part_notes": part_notes, "drives": dr, "thermal": th, "tolerances": tol}
    (RESULTS / "metrics.json").write_text(json.dumps(clean(metrics), indent=1) + "\n", encoding="utf-8")
    plot_structure(r)
    plot_thermal(th, curves)
    from report import write_report
    write_report(clean(metrics))
    for q in checks:
        print(f"[{'PASS' if q['pass'] else 'FAIL'}] {q['group']}: {q['check']}: {q['value']:.3g} {q['unit']} ({q['limit']})")
    print("\nOpen items")
    for q in open_items:
        print(" -", q)
    print(f"\n{metrics['checks_passed']}/{metrics['checks_total']} checks passed")
    return 1 if metrics["failing"] else 0


if __name__ == "__main__":
    sys.exit(main())
