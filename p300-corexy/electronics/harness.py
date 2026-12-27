"""Wire lengths for the P300 harness, computed from cad/params.py.

Run:  .venv/Scripts/python.exe p300-corexy/electronics/harness.py

Writes WIRE_SCHEDULE.csv and refreshes the table in WIRING_AND_ELECTRONICS.md. Motor currents are
read from printer.cfg, so the schedule cannot drift from the firmware.
Cut length = routed polyline + 60 mm service slack (25 mm strip/crimp + 35 mm rework),
rounded up to 10 mm. Coordinates: frame centre is X0 Y0, underside of the frame is Z0.
"""
import configparser
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cad"))
import params as P  # noqa: E402

CFG = configparser.RawConfigParser(strict=False, inline_comment_prefixes=("#", ";"))
CFG.read(HERE.parent / "software" / "firmware" / "printer.cfg", encoding="utf-8")


def run_current(section):                            # motor current, A RMS, straight from the firmware
    return float(CFG[f"tmc2209 {section}"]["run_current"])


SPECS = json.loads((HERE.parent / "bom" / "component_specs.json").read_text(encoding="utf-8"))
SLACK = 60
OHM_M = {12: 0.00521, 14: 0.00829, 18: 0.0210, 22: 0.0530}        # copper, 20 C

# --- Fixed points -----------------------------------------------------------------------------
px = P.PSU_CENTER_XY[0]
py = P.PSU_CENTER_XY[1]
psu_l, psu_f = px - P.PSU_SIZE[0] / 2, py - P.PSU_SIZE[1] / 2
TERM = SPECS["psu"]["terminals"]                     # 9.5 mm pitch, the same numbers the linter uses


def term(n):                                         # PSU screw n, screw 1 at the front
    return (psu_l + 8, psu_f + TERM["first_from_edge"] + (n - 1) * TERM["pitch"], 57)


mx, my = P.MCU_CENTER_XY
R, REAR, TOP, SKR = mx + P.MCU_SIZE[0] / 2, my + P.MCU_SIZE[1] / 2, my - P.MCU_SIZE[1] / 2, 47
IEC = (-115, 209, 68)                                # tabs of the inlet, cad/frame.py
SW = (-100, 209, 50)                                 # tabs of its rocker switch, beside them
STUD = (-165, 230, 20)                               # PE star point, top of the rear bottom beam
MOS = (95, 47, 52)                                   # bed MOSFET module on mosfet_mount, front of the base crossmember
RELAY = (152.5, 56, 57)                              # wire side of the relay socket on bed_relay_mount, right of the module
RISER = (200, 205)                                   # inside the rear-right post
ANCHOR = (0, 215, 440)                               # umbilical anchor, middle of the rear top beam

nz = [(sx * 150, P.BED_CENTER_Y + sy * 150) for sx in (-1, 1) for sy in (-1, 1)]
reach = max(math.dist(ANCHOR, (x, y, 470)) for x, y in nz)
UMB = math.ceil(1.35 * reach / 10) * 10              # free loop, farthest corner x 1.35
IN_HEAD = 120
BED_ANCHOR = (215, 215, 210)                         # bed_cable_clamp on the rear-right column, inner corner
BED_CLAMP = (0, 64)                                  # cable clamp on the bed spine, just in front of the rear bar
BED_REACH = math.hypot(math.dist(BED_ANCHOR[:2], BED_CLAMP), 300 / 2)      # clamp to clamp at either end of Z travel
BED_LOOP = math.ceil(1.2 * BED_REACH / 10) * 10      # free loop, farthest clamp position x 1.2
BED_PAD = 150                                        # spine clamp to the solder pads, with a slack bend before the joints


def run(*pts, extra=0):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) + extra


def cut(n):
    return math.ceil((n + SLACK) / 10) * 10


def umb(x, y):                                       # board socket -> riser -> rear top beam -> toolhead
    return run((x, y, SKR), (x, REAR + 10, SKR), (*RISER, SKR), (*RISER, 440), ANCHOR, extra=UMB + IN_HEAD)


def dc(t, end):                                      # PSU left end -> front of the PSU -> board / module
    x, y, z = term(t)
    return run((x, y, z), (x - 14, y, 45), (x - 14, psu_f - 8, 45), (end[0], psu_f - 8, 45), end)


bed = run(MOS, (200, 47, 45), (200, 205, 45), BED_ANCHOR, extra=BED_LOOP + BED_PAD)
SL = SPECS["mains_sleeve"]
SLEEVE = f"{SL['length_mm']} mm long, both ends inside the covers"
# Insulation colours. The 24 V feeds are red and black silicone, so no black/white pair ever carries 24 V.
COLOR = {"W01a": "black", "W01b": "black", "W02": "white", "W03": "green", "W04": "green", "W05": "green",
         "W06": "red +24 V, black 0 V", "W07": "red +24 V, black 0 V", "W09": "red OUT+, black OUT-", "W24": "red"}
U = "rear-right riser, rear top beam, toolhead umbilical"
S = [
    # id, circuit, from, end A, to, end B, awg, conductors, mm, amps, route
    # The rocker switch is a separate part inside the inlet, with two tabs of its own. Without W01a it does nothing.
    ("W01a", "Mains L link (black)", "IEC inlet, fused L tab", "insulated spade", "IEC inlet, switch tab 1", "insulated spade", 18, 1,
     run(IEC, SW), 6.8, "behind the inlet, inside its closed cover"),
    ("W01b", "Mains L, switched (black)", "IEC inlet, switch tab 2", "insulated spade", "PSU 1 (L)", "fork", 18, 1,
     run(SW, (-198, 207, 60), (-198, term(1)[1], 60), term(1)), 6.8, f"left end of the PSU. With W02 in one insulating sleeve, {SLEEVE}"),
    ("W02", "Mains N (white)", "IEC inlet, N tab", "insulated spade", "PSU 2 (N)", "fork", 18, 1,
     run(IEC, (-198, 207, 60), (-198, term(2)[1], 60), term(2)), 6.8, "with W01b, in the same sleeve"),
    ("W03", "PE (green)", "IEC inlet, PE tab", "insulated spade", "PE star point", "M5 ring", 18, 1,
     run(IEC, (-150, 209, 30), STUD), 0, "direct, longest slack of the three"),
    ("W04", "PE (green)", "PE star point", "M5 ring", "PSU 3 (FG)", "fork", 18, 1,
     run(STUD, (-198, 207, 45), (-198, term(3)[1], 45), term(3), extra=30), 0,      # extra: earth is the last conductor to come tight
     "beside the sleeve of W01b and W02, through the rear slot of psu_terminal_cover"),
    ("W05", "PE jumpers, 12 pcs", "frame bar", "M5 ring", "next bar", "M5 ring", 18, 1, 60, 0,
     "inner bar faces, 40-50 mm from the corner, bare metal, see section 5"),
    ("W06", "24 V to board", "PSU 7 (+V, 7.5 A fuse), 5 (-V)", "fork", "POWER: red to + (square pad at the board corner), black to - (round pad next to HB)", "ferrule 2.5 mm2", 14, 2, dc(7, (R, 100, SKR)), 4.1,
     "base channel in front of the PSU, never beside mains"),
    ("W07", "24 V to bed module", "PSU 9 (+V, 15 A fuse), 6 (-V)", "fork", "relay 30 (+V), MOSFET V- (-V)", "splice (+V), ferrule 2.5 mm2 (-V)", 14, 2,
     dc(9, RELAY), 9.2, "with W06, both cut to the longer run"),
    ("W08", "Bed switch signal", "HB, - pin (switched)", "ferrule 0.5 mm2", "MOSFET IN-", "as module", 22, 1, run((R, 95, SKR), MOS), 0.02,
     "over the crossmember, board to module"),
    ("W09", "Bed power", "MOSFET OUT", "ferrule 2.5 mm2", "bed pads", "solder + strain relief", 14, 2, bed, 9.2,
     "right bottom beam, clamp on the rear-right column at Z 210, free loop, clamp on the bed spine"),
    ("W10", "Bed thermistor", "THB", "JST-XH 2-pin", "bed NTC", "splice + heat-shrink", 22, 2,
     bed + run((mx, TOP, SKR), MOS), 0.001, "with W09, outside the loop"),
    # Klipper's stepper_x turns for X+Y, and only belt B, on the rear-right motor, moves that way. So A plugs into Y and B into X.
    ("W11", "Motor A", "Y", "JST-XH 4-pin", "Motor A, rear left", "JST-XH 6-pin", 22, 4,
     run((82, REAR, SKR), (82, REAR + 10, SKR), (*RISER, SKR), (*RISER, 425), (P.AB_MOTOR_A_XY[0], 205, 425)), run_current("stepper_y"), "rear-right riser, rear top beam"),
    ("W12", "Motor B", "X", "JST-XH 4-pin", "Motor B, rear right", "JST-XH 6-pin", 22, 4,
     run((70, REAR, SKR), (70, REAR + 10, SKR), (*RISER, SKR), (*RISER, 410)), run_current("stepper_x"), "rear-right riser"),
    ("W13", "Motor Z", "Z1", "JST-XH 4-pin", "Motor Z", "JST-XH 6-pin", 22, 4,
     run((94, REAR, SKR), (94, REAR + 10, SKR), (P.Z_MOTOR_XY[0], 165, SKR)), run_current("stepper_z"), "base"),
    ("W14", "Extruder motor", "E", "JST-XH 4-pin", "NEMA14", "as motor", 22, 4, umb(58, REAR), run_current("extruder"), U),
    ("W15", "Hotend heater", "HE", "ferrule 1.0 mm2 (two 22 AWG)", "heater lead", "crimp splice", 22, 4,
     umb(R, 110), 2.5, U + "; two wires per pole"),
    ("W16", "Hotend thermistor", "TH0", "JST-XH 2-pin", "NTC lead", "JST-XH pair", 22, 2, umb(100, TOP), 0.001, U + ", apart from W15"),
    ("W17", "Part fan 5015", "FAN1", "JST-XH 2-pin", "fan lead", "JST-XH pair", 22, 2, umb(mx - 42, 100), 0.15, U),
    ("W18", "Hotend fan 3010", "FAN2", "JST-XH 2-pin", "fan lead", "JST-XH pair", 22, 2, umb(mx - 42, 107), 0.06, U),
    ("W19", "Klicky probe", "PROBE", "JST-XH 2-pin", "toolhead magnets", "solder to screw or lug", 22, 2, umb(85, TOP), 0.001, U + ", apart from W15"),
    ("W20", "Board fans 2 x 3010", "FAN3", "JST-XH 2-pin", "both fans over the drivers, in parallel", "fans' own leads", 22, 2, 90, 0.12, "on the board tray"),
    ("W21", "USB data", "TYPE-C", "USB-C plug", "Klipper host", "USB-A plug", 0, 1, 1440, 0, "bought cable, 1.5 m, max 1.8 m"),
    ("W22", "Bed cut-off loop, +24 V", "HB, + pin (+24 V), and MOSFET IN+", "ferrule 0.5 mm2", "115 C cut-off disc", "insulated spade", 22, 2,
     bed + run((mx, TOP, SKR), MOS), 0.1, "with W10: out to the disc and back, so the disc is in series with the control +24 V"),
    ("W23", "Relay coil", "MOSFET IN+ and MOSFET V-", "ferrule 1.0 mm2 (IN+, with W22) and 2.5 mm2 (V-, with W07)", "relay 86 (+), 85 (-)", "splice", 22, 2,
     run(MOS, RELAY), 0.08, "module to relay, front of the crossmember"),
    ("W24", "Bed +24 V after the relay", "relay 87", "relay socket lead", "MOSFET V+", "ferrule 4 mm2", 12, 1,
     run(RELAY, MOS), 9.2, "lead of the relay socket. Lengthen it with 14 AWG if it is short"),
]

rows, md = [], ["| ID | Circuit | From (end) | To (end) | Wire | Cut length | Current | Drop | Route |",
                "|---|---|---|---|---|---:|---:|---:|---|"]
use = {}
for i, c, a, ea, b, eb, awg, n, mm, amp, route in S:
    L = cut(mm)
    par = 2 if i == "W15" else 1
    drop = 2 * L / 1000 * OHM_M.get(awg, 0) / par * amp if awg and amp else 0
    gauge = f"{awg} AWG" if awg else "USB cable"
    cnt = f"{n} x " if n > 1 else ""
    tint = COLOR.get(i, "any" if awg else "-")
    pcs = 12 if i == "W05" else 1
    use[awg] = use.get(awg, 0) + L * n * pcs
    rows.append([i, c, a, ea, b, eb, gauge, n, L, amp, f"{drop:.2f}", tint, route])
    amps = "signal" if 0 < amp < 0.05 else ("fault only" if gauge != "USB cable" and amp == 0 else ("-" if amp == 0 else f"{amp:g} A"))
    md.append(f"| {i} | {c} | {a} ({ea}) | {b} ({eb}) | {cnt}{gauge}{f", {tint}" if i in COLOR else ""} | {L} mm | {amps} | {f'{drop:.2f} V' if drop > .005 else '-'} | {route} |")

with open(HERE / "WIRE_SCHEDULE.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow("Wire_ID,Circuit,From,End_A,To,End_B,Gauge,Conductors,Cut_Length_mm,Current_A,Voltage_Drop_V,Color,Route".split(","))
    w.writerows(rows)

need14 = sum(r[8] for r in rows if r[6] == "14 AWG")
note = (f"Totals: 14 AWG {need14 / 1000:.2f} m per colour, 18 AWG {use[18] / 1000:.1f} m, "
        f"22 AWG {use[22] / 1000:.1f} m of single conductor. Free umbilical loop {UMB} mm "
        f"(farthest nozzle corner is {reach:.0f} mm from the anchor), free bed loop {BED_LOOP} mm "
        f"({BED_REACH:.0f} mm between its clamps at either end of the Z travel).")
doc = HERE / "WIRING_AND_ELECTRONICS.md"
if doc.exists():
    t = doc.read_text(encoding="utf-8")
    a, b = "<!-- harness:start -->", "<!-- harness:end -->"
    if a in t and b in t:
        t = t[:t.index(a) + len(a)] + "\n" + "\n".join(md) + "\n\n" + note + "\n" + t[t.index(b):]
        doc.write_text(t, encoding="utf-8", newline="\n")
print("\n".join(md))
print(note)
