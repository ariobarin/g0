"""LINT-FEA: re-reads the analysis results instead of trusting their pass flags."""

from __future__ import annotations

import re

from .core import rule
from .rules_dfm import FOS_CREEP, FOS_PEAK, KT, allowables

F = "analysis/results/metrics.json"


def slug(s: str) -> str:
    return re.sub(r"\W+", "_", s).strip("_").lower()


@rule("LINT-FEA")
def open_checks(L, p):
    """Every check in every section, at its newest revision, recomputed from value and limit."""
    for sec, d in p.metrics.items():
        for c in d.get("checks", []) if isinstance(d, dict) else []:
            rev = max((k for k in c if re.fullmatch(r"rev\d+", k)), key=lambda k: int(k[3:]))
            op, lim = re.fullmatch(r"\s*(>=|<=|>|<)\s*(-?[\d.]+(?:e-?\d+)?)\s*", c["limit"]).groups()
            v, lim = c[rev], float(lim)
            ok = v is not None and {">=": v >= lim, "<=": v <= lim, ">": v > lim, "<": v < lim}[op] and bool(c[f"{rev}_pass"])
            L.add(f"LINT-FEA-OPEN:{slug(sec)}.{slug(c['check'])}", "P0", ok, c["check"], f"{F} ({sec}, {rev})",
                  f"{v:.4g}" if v is not None else "not calculated", f"{c['limit']} {c['unit']}".strip(),
                  "Fix the design, or correct the load case in analysis/ and rerun it. Do not edit the JSON.", "ME F-1" if "15 N" in c["check"] else "ME P0-10" if "Nut float" in c["check"] else "")


@rule("LINT-FEA")
def lead_screw(L, p):
    z = p.metrics["motion_dynamics"]["z_axis"]["fitted_screw"]
    lead, want = z["lead_mm"], p.specs["leadscrew"]["lead"]
    L.add("LINT-FEA-LOCK:margin", "P0", lead == want and z["lock_margin_mu010"] >= 1.0, "lead screw self-locking margin, greased", F,
          f"{z['lock_margin_mu010']:.3f} at lead {lead:g} (specs {want:g})", ">= 1.0", "Use a 2 mm lead screw. A longer lead drops the bed at power-off.", "ME section 6")
    L.add("LINT-FEA-LOCK:backdrive", "P0", z["hold_torque_poweroff_mu010_nmm"] <= 0, "back-drive torque with power off", F,
          f"{z['hold_torque_poweroff_mu010_nmm']:.2f} N.mm", "<= 0", "Use a 2 mm lead screw.", "ME section 6")


@rule("LINT-FEA")
def orthotropic(L, p):
    """Creep and peak factors of every load-bearing printed part, using the allowable that fits its real print direction."""
    s, fea = allowables(p), p.metrics["fea_structural"]
    sf, lc, sp = fea["safety"], fea["lc1"], fea["spool_holder"]

    mesh = fea["printed_solids"]["mesh_check"]
    creep = mesh["same_0p5mm_mesh_1p5mm_average"]
    peak = mesh["same_1p5mm_average_fos_peak"]
    L.add("LINT-FEA-TENSIONER:local", "P0", creep >= 1.38 and peak >= 3.0,
          "tensioner margins hold at the smaller stress averaging length", F,
          f"0.5 mm elements, 1.5 mm average, creep {creep:.3f}, peak {peak:.3f}",
          "creep >= 1.38 and peak >= 3.0",
          "Resolve local stress and demonstrate creep life in the printed orientation.", "Belt clevis sensitivity")

    def lc1(part):
        k = f"{part}_vm_mpa"
        return lc["preload"][k], max(lc[c][k] for c in ("preload", "combined"))

    def safety(part):
        return sf[part]["sustained_vm_mpa"], sf[part]["peak_vm_mpa"]

    def spool(k):
        return sp[k] * sp["static_load_n"] / sp["design_load_n"], sp[k]

    tension = [k for k, v in sf.items() if "tension" in k and isinstance(v, dict)]
    parts = {  # label: (STL stem, axes along which the calculated stress may pull, (sustained, peak) or None)
        "ab_mount": ("ab_motor_mount_left", "Y", safety("ab_mount")),
        "idler_mount_plate": ("front_idler_mount_left", "X", safety("idler_mount")),
        "xy_joint": ("xy_joint_left", "XY", safety("xy_joint")),
        "z_clamp": ("z_upper_clamp_front", "XYZ", lc1("z_clamp")),
        "bed_yoke": ("bed_yoke_rear", "XYZ", lc1("bed_bracket")),
        "spool_mandrel": ("spool_holder_bambu", "XYZ", spool("bending_stress_mpa")),
        "spool_gusset": ("spool_holder_bambu", "XYZ", spool("gusset_rib_stress_mpa")),
        "tensioner_block": ("front_tensioner_block", "Y", safety(tension[0]) if tension else None),
    }
    limit = f"creep >= {FOS_CREEP}, peak >= {FOS_PEAK}"
    for name, (stem, axes, st) in parts.items():
        cid = f"LINT-FEA-ORTHO:{name}"
        if st is None:
            L.add(cid, "P0", False, f"{name}: no stress was ever calculated", F, "missing", limit,
                  "Add the part to fea_structural.safety with sustained_vm_mpa and peak_vm_mpa. It carries the belt load.", "ME P0-2; DFM 4.4")
            continue
        at = next((p.placed[k] for k in sorted(p.placed) if k.startswith(stem)), None)
        if at is None:
            L.add(cid, "P0", False, f"{name}: print direction unknown", f"cad/exports/stl/{stem}.stl", "no matching STEP solid", "a match",
                  "Re-export STL and STEP together.")
            continue
        d = "z" if any(abs(at.build["XYZ".index(a)]) > 0.5 for a in axes) else "xy"
        creep, peak = s[f"creep_{d}"] / (KT * st[0]), s[f"peak_{d}"] / (KT * st[1])
        L.add(cid, "P0", creep >= FOS_CREEP and peak >= FOS_PEAK, f"{name}: stress {'ACROSS' if d == 'z' else 'along'} layers", F,
              f"creep {creep:.2f}, peak {peak:.2f}", limit,
              f"Print it so the load follows the layers, or lower the stress. Allowables: creep {s[f'creep_{d}']:g}, peak {s[f'peak_{d}']:g} MPa, Kt {KT}.",
              "ME F-5; DFM section 5")


@rule("LINT-FEA")
def thermal_and_dynamics(L, p):
    t, f = p.metrics["thermal_power"], p.metrics["fea_structural"]
    m = t["expansion"]["margin_mm"]
    L.add("LINT-FEA-BED:clearance", "P0", m >= 0.10, "bed screw clearance at 100 C", F, f"{m:.3f} mm", ">= 0.10 mm", "Open the plate holes to 4.0 mm.", "ME P0-9")
    b, r = p.specs["heated_bed"], p.specs["bed_mosfet"]["rated_a"]
    load = max(100 * b["power_w"] / b["voltage"] / r, t["electrical"]["mosfet_pct"])
    L.add("LINT-FEA-MOSFET:load", "P0", load <= 80, "external MOSFET load", F, f"{load:.0f}% of {r} A", "<= 80%", "Use a larger module.", "ELEC verified")
    q = f["modal"]["spool_full"]["freq_hz"][0]
    L.add("LINT-FEA-SPOOL:mode", "P0", q >= 20, "first sway mode with a full spool", F, f"{q:.1f} Hz", ">= 20 Hz",
          "Brace the holder to both the column and the bottom beam. Lowering it alone is not enough.", "ME P0-8")
    a, cfg = f["configured_accel_mm_s2"], float(p.cfg["printer"]["max_accel"])
    L.add("LINT-FEA-STALE:accel", "P1", a == cfg, "analysis was run for the configured acceleration", F, f"analysis {a:.0f}, printer.cfg {cfg:.0f}", "equal",
          "Rerun the analysis scripts.")
