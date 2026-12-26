"""Worst-case and RSS (3 sigma) tolerance stackups for the P300 (Rev 3.0), plus printed-fit guidelines.

Every stack is a list of (contributor, +/- tolerance in mm along the stack axis). Tolerances are
treated as 3-sigma limits, so RSS = sqrt(sum t^2). Sources: Hiwin MGN catalogue 2023 where noted,
otherwise workshop allowances for saw-cut extrusion and a tuned FDM printer.
"""

from __future__ import annotations

import contextlib
import io
import json
import math

import numpy as np

from _common import *  # noqa: F403
from _common import P, S

PRINT = 0.20            # printed feature position or height, one part
CUT = 0.50              # length of a saw-cut extrusion
EXT_SIZE = 0.20         # 20 mm profile width
HIWIN_H = 0.04          # MGN12 assembly height, normal class allowance
PAR_MGN12 = 0.009       # Hiwin table 3.88: MG_12 rail parallelism, ZF/Z0 preload
HEIGHT_K = 0.4e-4       # Hiwin table 3.89: height difference per mm of rail spacing, Z0


def stack(nominal, items, floor=None):
    wc = sum(t for _, t in items)
    rss = math.sqrt(sum(t * t for _, t in items))
    out = {"nominal_mm": nominal, "contributors": {n: t for n, t in items}, "worst_case_pm_mm": wc,
           "rss_pm_mm": rss, "min_worst_case_mm": nominal - wc, "min_rss_mm": nominal - rss,
           "max_worst_case_mm": nominal + wc}
    if floor is not None:
        out |= {"required_min_mm": floor, "worst_case_pass": bool(nominal - wc > floor),
                "rss_pass": bool(nominal - rss > floor)}
    return out


def fea(key, default):
    try:
        d = json.loads((RESULTS / "metrics.json").read_text(encoding="utf-8"))["fea_structural"]
        for k in key:
            d = d[k]
        return abs(d)
    except (OSError, KeyError):
        return default


def nozzle_to_clamp():
    nominal = P.NOZZLE_Z - P.Z_UPPER_CLAMP_Z[1]
    return stack(nominal, [
        ("Top 2020 beam height (reference to rail seat)", EXT_SIZE),
        ("Y rail + carriage assembly height", HIWIN_H),
        ("XY joint, printed height", PRINT),
        ("X beam 2020 height", EXT_SIZE),
        ("Toolhead plate hole position (printed)", PRINT),
        ("Carriage bolt clearance, M3 in 3.4 mm", P.TOL_SLIDING_FIT),
        ("Hotend length 62.3 mm (clone spread)", 0.50),
        ("Hotend seat in printed clamp", PRINT),
        ("Nozzle swap / seating", 0.30),
        ("Upper clamp height setting on the beam", 0.30),
        ("Upper clamp printed thickness", PRINT),
        ("Gantry sag at the nozzle (FEA LC2)", fea(("lc2", "nozzle_gravity"), 0.035)),
    ], 3.0)


def beam_to_pulley():
    home_nozzle = P.BED_CENTER_Y + P.BUILD_Y / 2 + S["xy_kinematics"]["y_home_overtravel"]
    beam_rear = home_nozzle - P.NOZZLE_OFFSET_Y_FROM_BEAM + P.EXT / 2
    front_of_pulley = P.AB_MOTOR_B_XY[1] - P.PULLEY_20T_FLANGE_D / 2
    nominal = front_of_pulley - beam_rear
    items = [
        ("Motor mount hole position (printed)", PRINT),
        ("Motor mount bolt clearance on the frame, M5 in 5.4 mm", P.TOL_SLIDING_FIT),
        ("Motor M3 bolt clearance", P.TOL_SLIDING_FIT),
        ("Mount deflection under 90 N belt load (FEA LC1)", fea(("lc1", "preload", "max_frame_disp_mm"), 0.09)),
        ("Pulley flange diameter and runout", 0.15),
        ("Y beam cut length (half reaches this end)", CUT / 2),
        ("X beam 2020 half width", EXT_SIZE / 2),
        ("XY joint printed offset", PRINT),
        ("Toolhead nozzle offset (printed)", PRINT),
        ("Sensorless homing repeatability", 0.50),
        ("Gantry racking at one end", 0.50),
        ("Belt and frame lag under acceleration (allowance)", 0.20),
    ]
    out = stack(nominal, items, 3.5)
    # cad/xy_gantry.py starts the printed motor mount 11.2 mm behind the beam centre at Y max, so the
    # mount, not the pulley, is what the beam reaches first
    out["printed_mount_gap_mm"] = {"at_10mm_overtravel": 1.2, "at_print_limit": 1.2 +
                                   S["xy_kinematics"]["y_home_overtravel"],
                                   "worst_case_at_print_limit": 11.2 - out["worst_case_pm_mm"]}
    return out


def joint_end_room() -> float:
    """Free length between the beam end and the end wall of its pocket, both joints together, measured in the CAD solid."""
    import cadquery as cq
    with contextlib.redirect_stdout(io.StringIO()):
        import xy_gantry as G
    solid, x = G.xy_joint("left").val(), X_BEAM_LEN / 2
    while x < 200 and not any(solid.isInside(cq.Vector(-x, y, P.X_BEAM_CENTER_Z + z), 1e-6) for y in (-6, 0, 6) for z in (-7, 0, 7)):
        x += 0.02
    return 2 * (x - 0.02 - X_BEAM_LEN / 2)


def gantry_fit():
    span = (P.X_RIGHT_COL - P.X_LEFT_COL) - P.CARR_W
    span_items = [
        ("X cross-extrusion cut length", CUT), ("Left Y beam slot centre", EXT_SIZE / 2),
        ("Right Y beam slot centre", EXT_SIZE / 2), ("Left rail seating in slot", 0.20),
        ("Right rail seating in slot", 0.20), ("Carriage widths (2 x 0.05)", 0.10)]
    # The square-cut beam sits in blind pockets of the XY joints. If the rails end up closer together than nominal,
    # the joints must be able to move inwards along the beam, so the pockets need room behind the beam ends.
    room, need = joint_end_room(), stack(0, span_items)
    par = stack(0.0, [("Front/rear cross-extrusion length mismatch", CUT),
                      ("Rail seating, left (end to end)", 0.20), ("Rail seating, right (end to end)", 0.20),
                      ("Extrusion straightness over 440 mm", 0.15)])
    # side force per 0.1 mm of rail error if both XY joints are rigid: two Y beams in lateral bending
    EI = E_AL * I_EXT + E_ST * 82.8 * 12 ** 2 / 12
    k_beam = 192 * EI / P.INNER_Y ** 3
    return {
        "carriage_inner_span": stack(span, span_items),
        "rail_parallelism_as_assembled": par,
        "hiwin_parallelism_limit_mm": PAR_MGN12,
        "hiwin_height_mismatch_limit_mm": HEIGHT_K * (P.X_RIGHT_COL - P.X_LEFT_COL),
        "side_force_per_0p1mm_rail_error_n": 0.1 * k_beam / 2,
        "slot_travel_needed_pm_mm": math.ceil((need["worst_case_pm_mm"] + CUT) * 10) / 10,
        "beam_cut_length_mm": X_BEAM_LEN, "beam_cut_tolerance_mm": [-0.5, 0.0],
        "beam_end_room_cad_mm": room, "beam_end_room_needed_worst_mm": need["worst_case_pm_mm"], "beam_end_room_needed_rss_mm": need["rss_pm_mm"],
    }


def z_coaxiality():
    span = P.Z_UPPER_CLAMP_Z[0] - P.Z_LOWER_CLAMP_TOP_Z
    rod = stack(0.0, [("Lower mount rod bore position (printed)", PRINT), ("Lower mount placement on frame", 0.30),
                      ("Upper clamp bore position (printed)", PRINT), ("Upper clamp placement on frame", 0.30),
                      ("Frame squareness, bottom to top", 0.30), ("Rod straightness", 0.05)])
    screw = stack(0.0, [("Screw bore to rod bore, lower mount", PRINT), ("608ZZ pocket fit and tilt", 0.15),
                        ("Nut to bearing, bed bracket", PRINT), ("Leadscrew straightness over 400 mm", 0.30),
                        ("Rod tilt share at the nut", rod["rss_pm_mm"])])
    # Since Rev 2 the slotted upper clamps are tightened with the bed run to each end, so the rod tilt
    # above is removed and only a setting error (assumed 0.2 mm) is left at the nut.
    aligned = stack(0.0, [(n, t) for n, t in list(screw["contributors"].items())[:-1]] + [("Rod setting error after alignment", 0.20)])
    slot = S["z_stage"]["upper_clamp_slot_plus_minus"]
    nut_float = S["z_stage"]["nut_float_radial"]
    I8, Is, E = math.pi * 8 ** 4 / 64, math.pi * 5.5 ** 4 / 64, E_ST
    top = P.NOZZLE_Z - P.BED_STACK_TOTAL - 10            # bearing centre with the bed at Z = 0
    bot = top - P.BUILD_Z
    lat = lambda a, b: 3 * E * I8 * (a + b) / (a * a * b * b)     # simply supported rod
    k_top = lat(top - P.Z_LOWER_CLAMP_TOP_Z, P.Z_UPPER_CLAMP_Z[0] - top)
    k_bot = lat(bot - P.Z_LOWER_CLAMP_TOP_Z, P.Z_UPPER_CLAMP_Z[0] - bot)
    a_nut = bot - 20.0                                    # screw cantilever from the 608 at its foot
    k_scr = 3 * E * Is / a_nut ** 3
    e_nut = screw["rss_pm_mm"]
    float_needed = math.ceil(screw["worst_case_pm_mm"] * 10) / 10
    return {
        "rod_top_vs_bottom": rod, "rod_tilt_worst_mm_per_m": 1e3 * rod["worst_case_pm_mm"] / span,
        "lm8luu_tilt_over_45mm_worst_um": 1e3 * rod["worst_case_pm_mm"] / span * P.LM8LUU_LEN,
        "screw_vs_nut": screw, "bearing_z_range": [bot, top],
        "rod_side_stiffness_n_per_mm": {"bed top": k_top, "mid travel": lat(span / 2, span / 2), "bed bottom": k_bot},
        "rod_side_force_rss_n": {"bed top": k_top * rod["rss_pm_mm"], "bed bottom": k_bot * rod["rss_pm_mm"]},
        "rigid_nut_side_force_rss_n": k_scr * e_nut, "rigid_nut_side_force_worst_n": k_scr * screw["worst_case_pm_mm"],
        "nut_float_radial_needed_mm": float_needed,
        "nut_float_rss_mm": e_nut, "rev1_nut_float_mm": 0.2,      # 3.4 mm holes, +0.3 mm pocket
        "screw_vs_nut_after_alignment": aligned, "nut_float_mm": nut_float, "upper_clamp_slot_pm_mm": slot,
        "rev1_upper_clamp_play_mm": 0.2,
        "recommended_mount_slot_pm_mm": math.ceil(rod["worst_case_pm_mm"] * 2) / 2,
    }


NUT, FLOAT = S["leadscrew"]["nut"], S["z_stage"]["nut_float_radial"]
BORE = NUT["body_od"] + 2 * FLOAT + 0.1             # as in cad/z_stage.py

GUIDE = [
    # feature, CAD size, accept range as printed, note
    ("M3x5x4 heat-set insert boss", f"Ø{P.M3_INSERT_D:.1f}", "4.3-4.5", "Boss OD >= 8.0 mm, hole 5.5 mm deep, 4+ walls"),
    ("M3 through hole", f"Ø{P.M3_CLEAR_D:.1f}", "3.2-3.5", "Horizontal holes: teardrop or 3.6"),
    ("M5 through hole", f"Ø{P.M5_CLEAR_D:.1f}", "5.2-5.5", "Use washers: seat pressure limits preload"),
    ("608ZZ pocket (22 mm OD)", f"Ø{P.BEARING_608_OD + 2 * P.TOL_PRESS_FIT:.2f}", "21.95-22.10", "14.2 mm deep for two stacked bearings, on a printed ledge; a shim under and over the pair"),
    ("LM8LUU pocket (15 mm OD)", f"Ø{P.LM8LUU_OD + 2 * P.TOL_PRESS_FIT:.2f}", "15.00-15.15", "Split clamp with M3; over-clamping pinches the balls"),
    ("8 mm rod clamp bore", "Ø8.10", "8.00-8.20", "Split clamp, 1 mm slit"),
    ("TR8 nut body bore (10.2 mm)", f"Ø{BORE:.1f}", f"{BORE - 0.1:.1f}-{BORE + 0.2:.1f}", f"Lets the nut float {FLOAT:.2f} mm; yoke screw holes Ø{3.0 + 2 * FLOAT - 0.5:.1f}"),
    ("20 mm extrusion slot/pocket", "20.30", "20.1-20.4", "Profile width varies +/-0.2"),
    ("NEMA17 pilot (22 mm)", "Ø22.6", "22.3-22.8", "Slot the four M3 holes for belt tension"),
]


def shrinkage():
    rows = {}
    for name, d in (("NEMA17 hole spacing 31 mm", 31.0), ("Rod-to-screw spacing 35 mm", 35.0),
                    ("Gusset leg 60 mm", 60.0), ("Bed yoke 100 mm", 100.0)):
        rows[name] = {"error_at_0.3pct_mm": 0.003 * d, "error_at_0.6pct_mm": 0.006 * d}
    return {"asa_shrink_pct": [0.3, 0.6], "asa_slicer_scale_pct": [100 / (1 - s) for s in (0.003, 0.006)],
            "petg_shrink_pct": [0.1, 0.3], "uncompensated_error": rows,
            "rule": "Print a 100 mm bar per spool, set XY scale = 100 / measured, then tune hole offset"}


def main():
    r = {"nozzle_to_upper_clamp": nozzle_to_clamp(), "x_beam_to_pulley_at_y_home": beam_to_pulley(),
         "gantry_fit": gantry_fit(), "z_coaxiality": z_coaxiality(),
         "printed_fit_guidelines": [dict(zip(("feature", "cad_mm", "accept_mm", "note"), g)) for g in GUIDE],
         "shrinkage": shrinkage()}

    def line(name, s):
        ok = "" if "worst_case_pass" not in s else (
            f"  need > {s['required_min_mm']}: WC {'PASS' if s['worst_case_pass'] else 'FAIL'}, "
            f"RSS {'PASS' if s['rss_pass'] else 'FAIL'}")
        print(f"{name:38s} {s['nominal_mm']:7.2f}  WC +/-{s['worst_case_pm_mm']:.2f} -> {s['min_worst_case_mm']:.2f}"
              f"  RSS +/-{s['rss_pm_mm']:.2f} -> {s['min_rss_mm']:.2f}{ok}")
    heading("Stackups (mm)")
    line("Nozzle to upper clamp", r["nozzle_to_upper_clamp"])
    line("X beam to A/B pulley", r["x_beam_to_pulley_at_y_home"])
    print("  printed mount gap:", r["x_beam_to_pulley_at_y_home"]["printed_mount_gap_mm"])
    line("Carriage inner span", r["gantry_fit"]["carriage_inner_span"])
    line("Rail parallelism as assembled", r["gantry_fit"]["rail_parallelism_as_assembled"])
    line("Rod top vs bottom", r["z_coaxiality"]["rod_top_vs_bottom"])
    line("Screw vs nut, as assembled", r["z_coaxiality"]["screw_vs_nut"])
    line("Screw vs nut, after alignment", r["z_coaxiality"]["screw_vs_nut_after_alignment"])
    heading("Derived")
    for sec in ("gantry_fit", "z_coaxiality"):
        for k, v in r[sec].items():
            if not (isinstance(v, dict) and "contributors" in v):
                print(f"  {k}: {v}")
    heading("Printed fits")
    for g in GUIDE:
        print("  " + " | ".join(g))
    print("  ", r["shrinkage"])
    o1, z, g = REV1["tolerance_stackup"], r["z_coaxiality"], r["gantry_fit"]
    check("Nozzle to rod clamp, worst case", o1["nozzle_to_upper_clamp"]["min_worst_case_mm"],
          r["nozzle_to_upper_clamp"]["min_worst_case_mm"], ">=", 3.0, "mm")
    check("X beam to A/B pulley, worst case", o1["x_beam_to_pulley_at_y_home"]["min_worst_case_mm"],
          r["x_beam_to_pulley_at_y_home"]["min_worst_case_mm"], ">=", 3.5, "mm")
    need = z["screw_vs_nut"]["rss_pm_mm"]
    check("Nut float / 3-sigma misalignment, as assembled", 0.2 / need, z["nut_float_mm"] / need, ">=", 1)
    worst = z["screw_vs_nut_after_alignment"]["worst_case_pm_mm"]
    check("Nut float / worst case, after alignment", 0.2 / z["screw_vs_nut"]["worst_case_pm_mm"], z["nut_float_mm"] / worst, ">=", 1)
    rod = z["rod_top_vs_bottom"]["worst_case_pm_mm"]
    check("Upper clamp slot / worst-case rod error", 0.2 / rod, z["upper_clamp_slot_pm_mm"] / rod, ">=", 1)
    check("X beam room in the joints, provided - needed", o1["gantry_fit"]["cad_joint_inward_slide_mm"] - o1["gantry_fit"]["beam_trim_needed_mm"]
          if "cad_joint_inward_slide_mm" in o1["gantry_fit"] else -g["beam_end_room_needed_worst_mm"],
          g["beam_end_room_cad_mm"] - g["beam_end_room_needed_worst_mm"], ">=", 0, "mm", was="X beam shortening provided - needed")
    r["checks"] = show_checks()
    save_metrics("tolerance_stackup", r)
    print(f"\nSaved {RESULTS / 'metrics.json'}")


if __name__ == "__main__":
    main()
