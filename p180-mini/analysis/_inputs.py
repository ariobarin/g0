"""Shared inputs of the P180 Mini analysis.

Geometry and masses: cad/params.py and bom/component_specs.json. Limits and currents: software/firmware/printer.cfg.
Everything that is in none of those files is an ASSUMPTION and is listed here once.
"""
from __future__ import annotations

import configparser
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = HERE / "results"
RESULTS.mkdir(exist_ok=True)
sys.dont_write_bytecode = True          # leave no __pycache__ in cad/, which belongs to another owner
sys.path.insert(0, str(ROOT / "cad"))
import params as P  # noqa: E402

S = P.S
G = 9.81
FW = configparser.RawConfigParser(strict=False, inline_comment_prefixes=("#", ";"))
FW.read(ROOT / "software" / "firmware" / "printer.cfg", encoding="utf-8")
P300 = json.loads((ROOT.parent / "p300-corexy" / "analysis" / "results" / "metrics.json").read_text(encoding="utf-8"))

# --- Materials
E_AL, G_AL, RHO_AL, YIELD_AL = 69.0e3, 26.0e3, 2700.0, 145.0      # 6063-T5
E_ST, G_ST, RHO_ST = 205.0e3, 79.0e3, 7850.0
# Printed ASA and PETG: the same assumed set as P300, so that the two machines are judged alike
E_XY, E_Z, NU, RHO_PR = 2000.0, 1600.0, 0.38, 1200.0
STRENGTH_XY, STRENGTH_Z = 40.0, 20.0                              # MPa, short term
CREEP_XY, CREEP_Z = 10.0, 5.0                                     # MPa, constant load, up to 50 C
KT = 2.5                                                          # notch factor on beam-formula stresses
LIM_CREEP, LIM_PEAK = 1.38, 3.0                                   # the P300 acceptance limits

# --- Structure (all assumed unless a source is given)
MU_RAIL = 0.65                       # kg/m, MGN12
J_2040 = 5600.0                      # mm4 torsion. item Profile 5 40x20 lists 0.62 cm4 at 0.89 kg/m; scaled to 0.80 kg/m
K_MGN = 0.5 * 63.0e3                 # N/mm. Hiwin gives 63 N/um for MGN12H at Z0; halved for clone blocks
K_BOLT = 15.0e3                      # N/mm per M5 with T-nut, as in the P300 model
K_CONTACT = 3.0e4                    # N/mm, tower foot against the spine, two contact lines
K_PRINT_TIE = 5.0e3                  # N/mm, printed z_motor_mount between tower and spine
K_SLIP = 20.0e3                      # N/mm per rail screw, for the composite rail
RAIL_PITCH = 50.0                    # mm, screws in every second hole
E_TPU = 30.0                         # MPa, 12 mm high TPU 95A foot
FOOT_D, FOOT_CB, FOOT_HOLE, FOOT_CH = 24.0, 9.6, 5.4, 1.6       # mm, cad/frame_base.py: body, counterbore, screw hole, bottom chamfer
ZETA = 0.05                          # modal damping
PLATE_EFF = 10.0                     # mm, effective thickness of toolhead_plate with hotend_clamp bolted on

# --- Drives
BELT_EA = 2013.8 * 6.0               # N, GT2 glass cord 6 mm (Wang et al., Robotics 2018, 7(4), 75), as in P300
BELT_T_LOW, BELT_T_HIGH = 35.0, 45.0 # N per span
R_PULLEY = S["pulley_20t"]["pitch_d"] / 2
J_ROTOR = 38e-7                      # kg.m2, typical 34 mm NEMA17
MOTOR_R, MOTOR_L = 2.0, 3.0e-3       # ohm and H per phase, typical 1.5 A winding
I_RMS = {a: FW.getfloat(f"tmc2209 stepper_{a}", "run_current") for a in "xyz"}
MAX_ACCEL = FW.getfloat("printer", "max_accel")
MAX_V = FW.getfloat("printer", "max_velocity")
MAX_VZ = FW.getfloat("printer", "max_z_velocity")
MAX_AZ = FW.getfloat("printer", "max_z_accel")
DESIGN_ACCEL = 5000.0                # mm/s2, target of the brief

# --- Plot style
BLUE, ORANGE, GREEN, GREY, RED = "#2a6fdb", "#e8743b", "#12a37f", "#8a8f98", "#c62828"
INK, INK2 = "#1a1a1a", "#5f6368"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans"], "font.size": 10,
    "axes.edgecolor": "#c2c2c2", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.grid": True, "grid.color": "#e9e9e9", "axes.axisbelow": True, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titlesize": 11.5, "axes.titleweight": "semibold", "axes.titlelocation": "left",
    "legend.frameon": False, "lines.linewidth": 2, "figure.facecolor": "white", "savefig.dpi": 160})
