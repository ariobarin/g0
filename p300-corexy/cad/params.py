"""Single Source of Truth (SSOT) parametric dimensions for the P300 CoreXY 3D printer.

All coordinates use right-handed Cartesian axes (mm):
  - Origin (0, 0, 0): X=0, Y=0 at outer frame center; Z=0 at underside of bottom 2020 extrusions.
  - +X: Right   |   +Y: Rear   |   +Z: Up

Loaded from bom/component_specs.json and extended with exact derived mounting coordinates
so frame.py, xy_gantry.py, toolhead.py, z_stage.py, assembly.py, and FEA stay 100% locked.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SPECS_PATH = ROOT_DIR / "bom" / "component_specs.json"

with SPECS_PATH.open("r", encoding="utf-8") as _f:
    SPECS = json.load(_f)

# ---------------------------------------------------------------------------
# 1. Print Volume & Frame Envelope
# ---------------------------------------------------------------------------
BUILD_X = 300.0
BUILD_Y = 300.0
BUILD_Z = 300.0

EXT = 20.0               # 2020 extrusion cross-section (mm)
EXT_SLOT = 6.0           # European 6 mm T-slot opening

FRAME_X = 460.0          # Outer X width (-230 to +230)
FRAME_Y = 480.0          # Outer Y depth (-240 to +240)
FRAME_Z = 440.0          # Outer Z height (0 to 440)

INNER_X = FRAME_X - 2 * EXT   # 420.0 (-210 to +210)
INNER_Y = FRAME_Y - 2 * EXT   # 440.0 (-220 to +220)
INNER_Z = FRAME_Z - 2 * EXT   # 400.0 (20 to 420)

# Extrusion centerlines
X_LEFT_COL = -FRAME_X / 2 + EXT / 2    # -220.0
X_RIGHT_COL = FRAME_X / 2 - EXT / 2    # +220.0
Y_FRONT_COL = -FRAME_Y / 2 + EXT / 2   # -230.0
Y_REAR_COL = FRAME_Y / 2 - EXT / 2     # +230.0
Z_BOT_BEAM = EXT / 2                   # 10.0  (beam spans Z = 0..20)
Z_TOP_BEAM = FRAME_Z - EXT / 2         # 430.0 (beam spans Z = 420..440)

# Base crossmember sitting ON TOP of bottom Y rails to clear Z-belt plane (Z=12)
BASE_CROSS_Y = 85.0
BASE_CROSS_Z = 30.0                    # spans Z = 20..40, length = 460 mm

# Feet height (rubber/printed feet below Z=0)
FOOT_H = 12.0

# ---------------------------------------------------------------------------
# 2. CoreXY Gantry & Linear Rails (MGN12H, 400 mm)
# ---------------------------------------------------------------------------
RAIL_LEN = 400.0
RAIL_W = 12.0
RAIL_H = 8.0
RAIL_HOLE_PITCH = 25.0

CARR_LEN = 45.4
CARR_W = 27.0
CARR_ASSY_H = 13.0       # Base of rail to top mounting face of carriage
CARR_BOLT_X = 20.0
CARR_BOLT_Y = 20.0

# Y rails sit on top face of top left/right 2020 beams (Z = 440)
Y_RAIL_X = (X_LEFT_COL, X_RIGHT_COL)   # (-220.0, +220.0)
Y_RAIL_Y_CENTER = 0.0                  # spans Y = -200..+200
Y_RAIL_BASE_Z = FRAME_Z                # 440.0
Y_CARR_TOP_Z = Y_RAIL_BASE_Z + CARR_ASSY_H  # 453.0

# X beam: 359 mm square-cut 2020 (no notches). Its ends stop 2.7 mm short of the inner belt runs at |X| = 182.6
X_BEAM_LEN = 359.0
X_RAIL_LEN = 350.0                     # stock MGN12H length, no grinding
X_BEAM_CENTER_Z = 450.0                # spans Z = 440..460 (clears Y rails at X=+-220)
X_RAIL_BASE_Y_OFFSET = -EXT / 2        # -10.0 from X_BEAM_Y (mounted on front -Y face of X beam)
X_CARR_FRONT_Y_OFFSET = X_RAIL_BASE_Y_OFFSET - CARR_ASSY_H  # -23.0 from X_BEAM_Y

# Stacked CoreXY dual belt planes (6 mm belts, 10 mm vertical separation)
BELT_W = 6.0
BELT_PITCH = 2.0
BELT_LOWER_Z = 446.0                   # Lower belt centerline Z
BELT_UPPER_Z = 456.0                   # Upper belt centerline Z
PULLEY_20T_PD = 12.732
PULLEY_20T_FLANGE_D = 16.0
IDLER_20T_FLANGE_D = 18.0
IDLER_20T_H = 8.5

# A/B NEMA 17 Stepper Motors (rear corners, shafts pointing +Z)
NEMA17_FACE = 42.3
NEMA17_LEN = 40.0
NEMA17_HOLES = 31.0
NEMA17_PILOT_D = 22.0
NEMA17_SHAFT_D = 5.0
NEMA17_SHAFT_LEN = 24.0

AB_MOTOR_A_XY = (-189.0, 199.0)        # Rear-left
AB_MOTOR_B_XY = (189.0, 199.0)         # Rear-right
AB_MOTOR_Z_RANGE = (398.0, 438.0)      # Body below top mount plate; shaft extends 438..462

# Front tensioned idler pulley centers
FRONT_IDLER_L_XY = (-189.0, -214.0)
FRONT_IDLER_R_XY = (189.0, -214.0)

# Nominal display position for assembly renders (bed center)
BED_CENTER_X = 0.0
BED_CENTER_Y = -27.0
NOZZLE_OFFSET_Y_FROM_BEAM = -41.0      # Nozzle sits 41 mm in front (-Y) of X-beam center
NOZZLE_Z = 427.0                       # Fixed nozzle tip Z plane

# At nominal center print position (nozzle at X=0, Y=-27):
NOMINAL_NOZZLE_X = BED_CENTER_X        # 0.0
NOMINAL_NOZZLE_Y = BED_CENTER_Y        # -27.0
NOMINAL_X_BEAM_Y = NOMINAL_NOZZLE_Y - NOZZLE_OFFSET_Y_FROM_BEAM  # +14.0

# ---------------------------------------------------------------------------
# 3. Toolhead Envelope (TZ-V6-2.0 + HGX-Lite + NEMA14 + 5015 + 3010 + Klicky)
# ---------------------------------------------------------------------------
TH_HALF_W_X = 32.0                     # Total toolhead width <= 64 mm at the height of the belts and XY joints
TH_HALF_W_X_HIGH = 34.6                # above TH_HIGH_Z only the 5015 is wider: the 19.5 mm integral 37T gear needs the room beside it
TH_HIGH_Z = 474.0                      # tallest XY-joint screw head ends at Z = 473
TH_FRONT_FROM_NOZZLE = 25.0            # Front edge Y >= nozzle_Y - 25
TH_REAR_FROM_BEAM = 10.0               # Rear edge Y <= beam_Y + 10

HOTEND_LEN = 62.3                      # Nozzle tip (Z=427) to top of heatsink (Z=489.3)
HOTEND_HEATSINK_D = 22.0
HOTEND_NOZZLE_D = 0.4

NEMA14_OD = 36.0
NEMA14_LEN = 20.0
NEMA14_HOLE_PITCH = 43.8

FAN_5015_SIZE = (51.0, 51.0, 15.0)
FAN_3010_SIZE = (30.0, 30.0, 10.0)
MICROSWITCH_SIZE = (12.8, 5.8, 6.5)    # Omron D2F-01L Klicky probe

# ---------------------------------------------------------------------------
# 4. Z-Axis (3-Point Bambu-Style Synced Belted Z) & Bed Stack
# ---------------------------------------------------------------------------
Z_LEADSCREW_D = 8.0
Z_LEADSCREW_LEN = 400.0
Z_LEADSCREW_Z_RANGE = (4.0, 404.0)
Z_LEADSCREW_LEAD = 2.0                 # TR8x2 single-start self-locking (mu_crit = 0.088)

Z_LEADSCREW_XY = {
    "front_left": (-183.0, -160.0),
    "front_right": (183.0, -160.0),
    "rear": (0.0, 160.0),
}

Z_ROD_D = 8.0
Z_ROD_LEN = 400.0
Z_ROD_Z_RANGE = (20.0, 420.0)

Z_ROD_XY = {
    "front_left": (-183.0, -125.0),
    "front_right": (183.0, -125.0),
    "rear": (-35.0, 160.0),
}

LM8LUU_ID = 8.0
LM8LUU_OD = 15.0
LM8LUU_LEN = 45.0

BEARING_608_ID = 8.0
BEARING_608_OD = 22.0
BEARING_608_W = 7.0

Z_BELT_Z = 12.0                        # Closed-loop 1310 mm GT2 belt centerline Z
Z_BELT_LEN = 1310.0
Z_MOTOR_XY = (184.0, 189.08)           # Slotted +/-5 mm in Y for belt tensioning
Z_MOTOR_Z_RANGE = (26.0, 66.0)
Z_MOTOR_PLATE_Z = (20.0, 26.0)

Z_LOWER_CLAMP_TOP_Z = 32.0
Z_UPPER_CLAMP_Z = (408.0, 420.0)
Z_SCREW_SUPPORT_TOP_Z = 40.0

# Bed stack dimensions
BED_PLATE_X = 310.0
BED_PLATE_Y = 310.0
BED_PLATE_THK = 3.0
BED_PEI_THK = 1.8                      # Magnetic sheet + textured PEI steel
BED_SPACER_H = 16.0                    # Compressed silicone spacer height
BED_FRAME_BAR_H = 20.0                 # 2020 aluminum H-frame bars
BED_STACK_TOTAL = BED_PEI_THK + BED_PLATE_THK + BED_SPACER_H + BED_FRAME_BAR_H  # 40.8 mm

# Bed mounting holes relative to BED_CENTER (0, -27)
BED_HOLES_REL = [(-120.0, -120.0), (120.0, -120.0), (120.0, 120.0), (-120.0, 120.0)]

# Bed H-frame extrusion lengths
BED_FRONT_BAR_LEN = 350.0              # X = -175..+175, 4 mm clear of front leadscrews at X=+-183
BED_REAR_BAR_LEN = 260.0               # X = -130..+130, centered at Y = +93 (supports rear holes)
BED_SPINE_LEN = 220.0                  # Along Y connecting front bar (-147) to rear Z station (+160) via printed yoke

# Nominal Z height for assembly renders (e.g. Z_print = 60 mm down from nozzle so bed & toolhead are clearly visible)
NOMINAL_Z_PRINT = 60.0
NOMINAL_BED_TOP_Z = NOZZLE_Z - NOMINAL_Z_PRINT          # 367.0
NOMINAL_BED_PLATE_BOT_Z = NOMINAL_BED_TOP_Z - BED_PEI_THK - BED_PLATE_THK  # 362.2
NOMINAL_BED_FRAME_TOP_Z = NOMINAL_BED_PLATE_BOT_Z - BED_SPACER_H           # 346.2
NOMINAL_BED_FRAME_BOT_Z = NOMINAL_BED_FRAME_TOP_Z - BED_FRAME_BAR_H        # 326.2

# ---------------------------------------------------------------------------
# 5. Electronics Bay (PSU, SKR Pico, IEC C14 Inlet) & Bambu Spool Holder
# ---------------------------------------------------------------------------
PSU_SIZE = (215.0, 115.0, 30.0)        # Mean Well LRS-350-24
PSU_CENTER_XY = (-85.0, 85.0)          # Centered over base crossmember, clears rear Z rod/screw
PSU_Z_RANGE = (40.0, 70.0)
# Terminal block, Mean Well LRS-350 datasheet, case 207A: pitch 9.5 mm is printed, the first screw is scaled from the same drawing.
# Screw 1 (AC/L) is at the front (-Y) end: 1 L, 2 N, 3 FG, 4-6 -V, 7-9 +V. The rest of the case edge holds the LED and +V ADJ.
_PSU_TERM = SPECS["psu"].get("terminals", {})
PSU_TERM_PITCH = float(_PSU_TERM.get("pitch", 9.5))
PSU_TERM_FIRST = float(_PSU_TERM.get("first_from_edge", 10.6))
PSU_TERM_N = int(_PSU_TERM.get("count", 9))


def psu_terminal_y(n: float) -> float:
    """Machine Y of PSU screw n (1-based). n + 0.5 is the divider between screws n and n + 1."""
    return PSU_CENTER_XY[1] - PSU_SIZE[1] / 2 + PSU_TERM_FIRST + (n - 1) * PSU_TERM_PITCH



MCU_SIZE = (85.0, 56.0, 20.0)          # BTT SKR Pico v1.0
MCU_CENTER_XY = (85.0, 110.0)          # Right of PSU on electronics tray, Z = 40..60
MCU_Z_RANGE = (40.0, 63.0)

IEC_FLANGE = (58.0, 48.0)
IEC_CUTOUT = (47.0, 27.5)

# Bambu Lab Reusable Filament Spool Compatibility (braced between right rear column and right bottom beam)
SPOOL_OD = 200.0                       # Bambu Lab standard spool OD
SPOOL_WIDTH = 68.0                     # Bambu Lab reusable spool width (67.6 mm nominal)
SPOOL_BORE_ID = 55.0                   # Bambu Lab center bore (55 mm)
SPOOL_MANDREL_OD = 38.0                # Printed roller mandrel OD (fits 55 mm bore with easy drop-on)
SPOOL_MANDREL_LEN = 76.0               # Usable length between frame standoff and end retention lip
SPOOL_MOUNT_Y = 100.0                  # spool spans Y = 0..+200, rear tangent under the filament guide
SPOOL_MOUNT_Z = 115.0                  # spool spans Z = 15..215
SPOOL_MASS_LOADED_G = 1250.0           # 1 kg filament + 250 g Bambu reusable spool

# ---------------------------------------------------------------------------
# 6. 3D Printed Part Engineering Tolerances (PETG / ASA on 0.4 mm nozzle)
# ---------------------------------------------------------------------------
TOL_SLIDING_FIT = 0.20                 # Clearance per side for sliding/bolt holes
TOL_PRESS_FIT = 0.08                   # Tight press fit for bearings (608ZZ, LM8LUU)
M3_CLEAR_D = 3.4                       # M3 through-hole diameter
M3_INSERT_D = 4.4                      # M3x5x4 brass heat-set insert boss hole
M5_CLEAR_D = 5.4                       # M5 through-hole diameter
M5_COUNTERBORE_D = 9.2                 # M5 SHCS / BHCS head clearance
M3_COUNTERBORE_D = 6.2                 # M3 SHCS head clearance
WALL_MIN = 3.2                         # Minimum structural wall thickness (8 perimeters @ 0.4mm)


def z_belt_closed_loop_length() -> float:
    """Compute exact pitch length of the 4-pulley closed-loop Z belt."""
    pts = [
        Z_LEADSCREW_XY["front_left"],
        Z_LEADSCREW_XY["front_right"],
        Z_MOTOR_XY,
        Z_LEADSCREW_XY["rear"],
    ]
    perim = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        perim += math.hypot(x2 - x1, y2 - y1)
    # Convex polygon around equal-diameter 20T pulleys adds pi * D_pitch
    return perim + math.pi * PULLEY_20T_PD


if __name__ == "__main__":
    print(f"P300 CoreXY SSOT Params loaded from {SPECS_PATH.name}")
    print(f"  Outer frame: {FRAME_X} x {FRAME_Y} x {FRAME_Z} mm (Inner: {INNER_X} x {INNER_Y} x {INNER_Z} mm)")
    print(f"  Bed center: ({BED_CENTER_X}, {BED_CENTER_Y}), Nozzle Z: {NOZZLE_Z} mm")
    print(f"  Z-belt calculated loop: {z_belt_closed_loop_length():.2f} mm (spec: {Z_BELT_LEN} mm)")
