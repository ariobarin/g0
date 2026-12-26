"""Shared inputs for the P300 analysis scripts (Rev 3.0).

Geometry and masses come from cad/params.py and bom/component_specs.json; accelerations, Z limits
and motor currents come from software/firmware/printer.cfg. Anything that is
NOT in those files is declared here once, with its source, so assumptions stay visible.
"""

from __future__ import annotations

import configparser
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
RESULTS.mkdir(exist_ok=True)
sys.path.insert(0, str(HERE.parent / "cad"))
import params as P  # noqa: E402

S = P.SPECS
G = 9.80665  # m/s^2

# --- Firmware settings: the analysis checks what the printer will really be told to do ---------
FW = configparser.ConfigParser(strict=False, inline_comment_prefixes=("#", ";"), interpolation=None)
FW.read(HERE.parent / "software" / "firmware" / "printer.cfg", encoding="utf-8")
ACCEL = FW.getfloat("printer", "max_accel")              # mm/s^2
Z_SPEED = FW.getfloat("printer", "max_z_velocity")       # mm/s
Z_ACCEL = FW.getfloat("printer", "max_z_accel")          # mm/s^2
I_XY_RMS = FW.getfloat("tmc2209 stepper_x", "run_current")
I_Z_RMS = FW.getfloat("tmc2209 stepper_z", "run_current")
I_E_RMS = FW.getfloat("tmc2209 extruder", "run_current")

# Rev 1 and Rev 2 results, frozen before the next round of design changes
REV1 = json.loads((RESULTS / "metrics_rev1.json").read_text(encoding="utf-8"))
REV2 = json.loads((RESULTS / "metrics_rev2.json").read_text(encoding="utf-8"))
REV2_CHECKS = {c["check"]: c["rev2"] for s in REV2.values() for c in s.get("checks", [])}

# --- Materials ---------------------------------------------------------------
E_AL, G_AL, RHO_AL = 68.9e3, 26.0e3, 2700.0     # MPa, MPa, kg/m^3 (6063-T5)
YIELD_AL = 145.0                                # MPa (6063-T5, 0.2 %)
E_ST, G_ST, RHO_ST = 205.0e3, 79.0e3, 7850.0
# Printed ASA/PETG, 100 % dense load-bearing walls (assumed, mid-range of published FDM data)
E_PR, NU_PR, RHO_PR = 2000.0, 0.38, 1150.0
G_PR = E_PR / (2 * (1 + NU_PR))
STRENGTH_XY_PR = 40.0      # MPa in-layer tensile
STRENGTH_Z_PR = 20.0       # MPa across layers (50 % knock-down)
CREEP_PR = 10.0            # MPa sustained-load limit (25 % of in-layer strength, <= 50 C)
# Orthotropic part of the model. One conservative set covers ASA, ABS and PETG at the project recipe: 0.20 mm layers,
# 4-5 perimeters, 40 % gyroid, low cooling. All of these are ASSUMED mid-range values, not coupon tests.
CREEP_Z_PR = 5.0           # MPa sustained across layers (50 % knock-down, as for strength)
COMPRESSION_FACTOR = 1.3   # compression allowable / tension allowable, both directions
SHEAR_FACTOR = 0.75        # interlayer shear allowable / interlayer tension allowable
E_Z_PR = 1600.0            # MPa along the build direction (80 % of in-layer)
INFILL_E_RATIO = 0.30      # 40 % gyroid core stiffness / solid plastic
KT_PR = 2.5                # notch factor for stresses taken from beam sections; 3D solid results already contain it

# --- 2020 extrusion section --------------------------------------------------
# item "Profile 5 20x20" catalogue: Ix = Iy = 0.72 cm^4, It = 0.07 cm^4, W = 0.72 cm^3,
# A = 1.8 cm^2, 0.48 kg/m. The brief's A = 162 mm^2 is lighter-walled, so it is the
# conservative choice for stiffness; the BOM mass (490 g/m) is the conservative one for inertia.
A_EXT, I_EXT, J_EXT = 162.0, 7000.0, 700.0      # mm^2, mm^4, mm^4
MU_EXT = S["frame"]["profile"]["mass_g_per_m"] / 1000.0    # kg/m

# --- Belts and motors --------------------------------------------------------
# Wang et al., Robotics 2018, 7(4), 75: low-strain fit of glass-cord GT-2, slope C = 2013.8.
# The paper gives no unit in the text; read here as MPa on the mean belt section (6 x 1.0 mm).
BELT_EA = 2013.8 * 6.0                          # N  (~12.1 kN)
BELT_EA_RANGE = (7600.0, 16700.0)               # N, back-only vs full-height section
BELT_PRETENSION = 45.0                          # N per span
PULLEY_R = P.PULLEY_20T_PD / 2.0                # mm
BELT_Y = -39.0                                  # belt line from beam centre (cad/xy_gantry.py)
BELT_CLAMP_U = 17.0                             # belt clamp |X| from the nozzle (cad/xy_gantry.py)

T_HOLD = S["nema17"]["holding_torque_nm"]       # N.m, both phases at rated current
I_RATED = S["nema17"]["rated_current_a"]        # A
KT_M = T_HOLD / (2 ** 0.5 * I_RATED)            # N.m per A of peak phase current
I_PEAK = I_XY_RMS * 2 ** 0.5                    # A peak in microstepping, A/B motors
T_PEAK = KT_M * I_PEAK                          # N.m available when microstepping
J_ROTOR = 54e-7                                 # kg.m^2 (17HS4401S listings: 54 g.cm^2)
J_PULLEY = 0.5 * S["pulley_20t"]["mass"] * 1e-3 * (PULLEY_R * 1e-3) ** 2
M_ROTOR_EQ = (J_ROTOR + J_PULLEY) / (PULLEY_R * 1e-3) ** 2   # kg at the belt, per motor

# --- Moving masses (kg) ------------------------------------------------------
TOOLHEAD_PARTS = {
    "NEMA14 motor": S["nema14"]["mass"], "HGX-Lite gears": S["extruder_gears"]["mass"],
    "TZ-V6 hotend": S["hotend"]["mass"], "5015 fan": S["fan_5015"]["mass"],
    "3010 fan": S["fan_3010"]["mass"], "MGN12H carriage": S["linear_rail"]["carriage"]["mass"],
    "Printed parts (design)": 95.0, "Hardware/wiring (design)": 25.0,
}
M_TOOL = sum(TOOLHEAD_PARTS.values()) / 1000.0
M_CARR = S["linear_rail"]["carriage"]["mass"] / 1000.0
MU_RAIL = S["linear_rail"]["rail_mass_g_per_m"] / 1000.0     # kg/m
M_XY_JOINT = 0.095           # kg each: 72 cm^3 printed joint (cad/exports/stl) + shafts and screws
X_RAIL_LEN = float(S["linear_rail"]["x_length"])                                          # 350 mm, a stock length
X_BEAM_LEN = float(next(c["length"] for c in S["frame"]["cuts"] if c["name"] == "x_beam"))   # 359 mm, square cut
CAD_PARITY = {"x_beam_len": [X_BEAM_LEN, getattr(P, "X_BEAM_LEN", None)], "x_rail_len": [X_RAIL_LEN, getattr(P, "X_RAIL_LEN", None)],
              "spool_mount_yz": [[S["spool_holder"]["mount_y"], S["spool_holder"]["mount_z"]], [P.SPOOL_MOUNT_Y, P.SPOOL_MOUNT_Z]]}
GANTRY_PARTS = {
    "2020 X beam": MU_EXT * X_BEAM_LEN,
    "MGN12 X rail (350 mm)": MU_RAIL * X_RAIL_LEN,
    "2x Y carriages": 2 * M_CARR * 1000,
    "2x XY joints": 2 * M_XY_JOINT * 1000,
    "4x idlers": 4 * S["idler_20t"]["mass"],
}
M_GANTRY = sum(GANTRY_PARTS.values()) / 1000.0
M_Y = M_TOOL + M_GANTRY
M_BED = S["z_load"]["moving_mass_g"] / 1000.0

# --- Plot style --------------------------------------------------------------
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans"],
    "font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titlesize": 12, "axes.titleweight": "semibold",
    "axes.titlelocation": "left", "legend.frameon": False, "lines.linewidth": 2,
    "figure.facecolor": "white", "savefig.dpi": 160,
})


_checks: list[dict] = []


def check(name: str, rev1, rev3, sense: str, limit: float, unit: str = "", was: str | None = None, rev2=None) -> None:
    """Record one pass/fail check. The same limit is applied to all three revisions.

    The Rev 2 value comes from the frozen Rev 2 checks (under the name `was` if the check was renamed). `rev2` gives
    it directly for a quantity that Rev 2 did not check.
    """
    if rev2 is None:
        rev2 = REV2_CHECKS.get(was or name)
    ok = {">=": lambda v: v >= limit, "<=": lambda v: v <= limit}[sense]
    _checks.append({"check": name, "unit": unit, "limit": f"{sense} {limit:g}",
                    "rev1": rev1, "rev1_pass": None if rev1 is None else bool(ok(rev1)),
                    "rev2": rev2, "rev2_pass": None if rev2 is None else bool(ok(rev2)),
                    "rev3": rev3, "rev3_pass": bool(ok(rev3))})


def show_checks() -> list[dict]:
    word = {True: "PASS", False: "FAIL", None: "-"}
    heading("Checks, Rev 1 -> Rev 2 -> Rev 3.0")
    for c in _checks:
        col = " -> ".join(f"{'-' if c[r] is None else format(c[r], '.3g'):>7s} {word[c[r + '_pass']]:4s}" for r in ("rev1", "rev2", "rev3"))
        print(f"  {c['check']:56s} {col}  ({c['limit']} {c['unit']})")
    bad = [c["check"] for c in _checks if not c["rev3_pass"]]
    print(f"  {len(_checks) - len(bad)}/{len(_checks)} pass" + (f", FAILING: {bad}" if bad else ""))
    return list(_checks)


def save_metrics(section: str, data: dict) -> None:
    """Merge one section into results/metrics.json (each script owns its own key)."""
    path = RESULTS / "metrics.json"
    merged = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    merged[section] = _clean(data)
    path.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")


def _clean(v):
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if hasattr(v, "item"):
        v = v.item()
    return float(f"{v:.5g}") if isinstance(v, float) else v


def heading(text: str) -> None:
    print(f"\n=== {text} ===")
