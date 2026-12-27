"""Draw the P300 CoreXY wiring diagram: wiring_diagram.svg and wiring_diagram.png (3600x2400).

Run:  .venv/Scripts/python.exe p300-corexy/electronics/generate_wiring_diagram.py

GPIO numbers and motor currents are read from software/firmware/printer.cfg, so the drawing cannot drift from the
firmware. After drawing, the script measures every text box and exits 1 if any text overlaps
another text, leaves its box or is crossed by a wire.
"""
import configparser
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent
CFG = HERE.parent / "software" / "firmware" / "printer.cfg"
W, H, DPI = 360, 240, 100                # 1 unit = 10 px -> 3600 x 2400 px

RED, BLACK, GREEN, BROWN, BLUE, NEUT = (
    "#d32020", "#1c1c1c", "#1f9d3a", "#8a4b16", "#2467c9", "#8f9aa5")
MOTOR = {"A": "#e07a00", "B": "#1668c4", "Z": "#7b2fb5", "E": "#0b8f7a"}
SIG, FANC, USB = "#5b6b7a", "#b5338a", "#3a3a9c"

plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "path", "svg.hashsalt": "g0-300"})
fig = plt.figure(figsize=(W / 10, H / 10), dpi=DPI)
ax = fig.add_axes([0, 0, 1, 1])
ax.set(xlim=(0, W), ylim=(0, H))
ax.axis("off")
texts, wires = [], []                    # (artist, owner box or None), ((x0,y0),(x1,y1))


# --------------------------------------------------------------------------- firmware pins
def load_pins():
    c = configparser.RawConfigParser(strict=False, inline_comment_prefixes=("#",))
    c.read(CFG, encoding="utf-8")

    def g(s, k):
        return c.get(s, k).lstrip("^!~")

    p = {n: tuple(g(s, k) for k in ("step_pin", "dir_pin", "enable_pin")) + (c.get(t, "uart_address"),)
         for n, s, t in (("X", "stepper_x", "tmc2209 stepper_x"), ("Y", "stepper_y", "tmc2209 stepper_y"),
                         ("Z1", "stepper_z", "tmc2209 stepper_z"), ("E", "extruder", "tmc2209 extruder"))}
    amps.update({n: float(c.get(t, "run_current")) for n, t in (
        ("X", "tmc2209 stepper_x"), ("Y", "tmc2209 stepper_y"), ("Z1", "tmc2209 stepper_z"), ("E", "tmc2209 extruder"))})
    p |= {"HE": g("extruder", "heater_pin"), "TH0": g("extruder", "sensor_pin"),
          "HB": g("heater_bed", "heater_pin"), "THB": g("heater_bed", "sensor_pin"),
          "FAN1": g("fan", "pin"), "FAN2": g("heater_fan hotend_fan", "pin"),
          "FAN3": g("controller_fan electronics_fan", "pin"), "PROBE": g("probe", "pin"),
          "DIAGX": g("tmc2209 stepper_x", "diag_pin"), "DIAGY": g("tmc2209 stepper_y", "diag_pin")}
    return p


# Socket -> GPIO on the board itself: BTT "SKR Pico V1.0-PIN" and Klipper's generic config.
BOARD = {"X": ("gpio11", "gpio10", "gpio12", "0"), "Y": ("gpio6", "gpio5", "gpio7", "2"),
         "Z1": ("gpio19", "gpio28", "gpio2", "1"), "E": ("gpio14", "gpio13", "gpio15", "3"),
         "HE": "gpio23", "HB": "gpio21", "TH0": "gpio27", "THB": "gpio26", "FAN1": "gpio17",
         "FAN2": "gpio18", "FAN3": "gpio20", "PROBE": "gpio22", "DIAGX": "gpio4", "DIAGY": "gpio3"}
amps = {}
PIN = load_pins()
bad = {k: (PIN[k], v) for k, v in BOARD.items() if PIN[k] != v}


# --------------------------------------------------------------------------- drawing helpers
def text(x, y, s, size=13, color="#1c1c1c", weight="normal", ha="center", va="center", own=None, rot=0):
    t = ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, rotation=rot,
                zorder=6, linespacing=1.35)
    texts.append((t, own))
    return t


def box(x, y, w, h, title=None, body=None, fc="#ffffff", ec="#444444", lw=2.0, tsize=15, bsize=12, tcolor=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.4", fc=fc, ec=ec, lw=lw, zorder=3))
    own = (x, y, x + w, y + h)
    if title and body:
        text(x + w / 2, y + h - 1.6, title, tsize, tcolor or ec, "bold", va="top", own=own)
        text(x + w / 2, y + 1.6, body, bsize, va="bottom", own=own)
    elif title:
        text(x + w / 2, y + h / 2, title, tsize, tcolor or ec, "bold", own=own)
    return own


def zone(x, y, w, h, title, fc, ec):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=1.6, ls=(0, (6, 4)), zorder=1))
    if title:
        text(x + 2, y + h - 2, title, 16, ec, "bold", ha="left", va="top")


def wire(pts, color, lw=3.0, ls="-"):
    ax.plot(*zip(*pts), color=color, lw=lw, ls=ls, solid_capstyle="round", solid_joinstyle="round", zorder=2)
    wires.extend(zip(pts, pts[1:]))


def pin(x, y, color, r=0.75):
    ax.add_patch(Circle((x, y), r, fc=color, ec="white", lw=1.0, zorder=5))


def header(x, y, w, h, name, sub, ec="#2b3440", fc="#eef3f8", size=14):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=1.8, zorder=4))
    own = (x, y, x + w, y + h)
    if sub:
        text(x + w / 2, y + h - 1.0, name, size, ec, "bold", va="top", own=own)
        text(x + w / 2, y + 1.0, sub, 10.5, va="bottom", own=own)
    else:
        text(x + w / 2, y + h / 2, name, size, ec, "bold", own=own)


def g(name):
    return PIN[name].replace("gpio", "GPIO")


# --------------------------------------------------------------------------- title
text(4, 234.5, "P300 CoreXY  |  Wiring diagram", 27, weight="bold", ha="left")
text(4, 228, "BTT SKR Pico V1.0  +  Mean Well LRS-350-24.  Sockets carry the names printed on the board, "
             "grouped by function. POWER is drawn at its true place: lower right, with the motor sockets at the top.", 14, "#555555", ha="left")

# --------------------------------------------------------------------------- mains
zone(3, 119.6, 108, 102.4, "MAINS AC  -  LETHAL. Unplug before opening.", "#fff4f2", "#b3261e")
INLET = box(7, 172, 46, 40, ec="#b3261e")
text(30, 208.5, "IEC C14 inlet, 5 tabs", 17, "#b3261e", "bold", own=INLET)
text(30, 194.5, "C13 cord to wall outlet\nFuse T10A 250 V, 5x20 mm, in L\nRocker switch, one pole, 10 A,\nno link to L inside the inlet", 12.5, own=INLET)
TAB = {"L": (12, "L\nfused", BROWN), "S1": (21, "SW\n1", BROWN), "S2": (30, "SW\n2", BROWN), "N": (39, "N", NEUT), "PE": (48, "PE", GREEN)}
for tabx, lab, col in TAB.values():
    ax.add_patch(Rectangle((tabx - 3.9, 173), 7.8, 8.5, fc="white", ec=col, lw=2, zorder=4))
    text(tabx, 177.25, lab, 11.5, col, "bold", own=(tabx - 3.9, 173, tabx + 3.9, 181.5))
box(69, 172, 38, 24, "PE star point", "M5 + serrated washer\non bare aluminium,\nrear bottom beam", fc="#effaf0", ec=GREEN, tsize=16, bsize=13.5)

# PSU
box(7, 62, 100, 46, fc="#f4f5f7", ec="#444444")
text(57, 96, "Mean Well LRS-350-24", 19, weight="bold", own=(7, 62, 107, 108))
text(57, 90.2, "24 V DC, 14.6 A, 350 W", 14, own=(7, 62, 107, 108))
box(20, 73.5, 74, 11.5, "Isolate. Match selector to actual\nsupply before power-on", fc="#fff3cd", ec="#a86b00", tsize=13)
text(57, 68, "4-6 are common (-V): leave 4 empty, next to the mains barrier. 7-9 are common (+V)", 12, "#555555", own=(7, 62, 107, 108))
TERM = {1: ("L", BROWN), 2: ("N", NEUT), 3: ("FG", GREEN), 4: ("-V", BLACK), 5: ("-V", BLACK), 6: ("-V", BLACK),
        7: ("+V", RED), 8: ("+V", RED), 9: ("+V", RED)}
tx = {}
for i, (lab, col) in TERM.items():
    x = 11.5 + (i - 1) * 10.2
    tx[i] = x + 4.4
    ax.add_patch(Rectangle((x, 101), 8.8, 9, fc="white", ec=col, lw=2, zorder=4))
    text(x + 4.4, 105.5, f"{i}\n{lab}", 12, col, "bold", own=(x, 101, x + 8.8, 110))

# Live path: fused L tab, link W01a, both switch tabs, PSU screw 1. Nothing may run straight from the L tab to the PSU.
wire([(TAB["L"][0], 173), (TAB["L"][0], 167), (TAB["S1"][0], 167), (TAB["S1"][0], 173)], BROWN)
wire([(TAB["S2"][0], 173), (TAB["S2"][0], 157), (tx[1], 157), (tx[1], 110)], BROWN)
wire([(TAB["N"][0], 173), (TAB["N"][0], 152), (tx[2], 152), (tx[2], 110)], NEUT)
wire([(TAB["PE"][0], 173), (TAB["PE"][0], 168), (62, 168), (62, 184), (69, 184)], GREEN)
wire([(88, 172), (88, 147), (tx[3], 147), (tx[3], 110)], GREEN)
text(16.5, 162.4, "W01a link:\nyou fit it", 11.5, BROWN, "bold")
ax.add_patch(FancyBboxPatch((12.6, 121), 16.8, 24, boxstyle="round,pad=0,rounding_size=1.2", fc="#e9e4f5", ec="#6b4fa0", lw=2, ls=(0, (4, 2)), zorder=1.8))
text(39, 140, "W01b  L  black, 18 AWG\nW02   N  white, 18 AWG\nPE  green, 18 AWG", 13.5, ha="left")
text(39, 126.5, "Dashed: L and N in one outer PVC or\nsilicone sleeve, 150 mm, into both covers.\nInsulated spade at inlet, fork at PSU", 12, "#6b4fa0", ha="left")
text(92, 164.5, "PE to PSU FG", 12, GREEN, "bold", ha="left", va="center")
wire([(100, 196), (100, 203)], GREEN)
box(62, 203, 45, 11, "12 jumpers, 22 bare-metal points\nM5x6 + serrated washer, < 0.1 ohm", fc="#effaf0", ec=GREEN, tsize=11.5)

# --------------------------------------------------------------------------- SKR Pico
PX, PY, PW, PH = 138, 84, 118, 86
ax.add_patch(FancyBboxPatch((PX, PY), PW, PH, boxstyle="round,pad=0,rounding_size=2", fc="#dfe8ef", ec="#24313d", lw=3, zorder=1.5))
text(PX + 60, 143, "BIGTREETECH SKR Pico V1.0", 22, weight="bold")
text(PX + 60, 136.5, "RP2040  |  4x TMC2209 on UART (GPIO9 RX, GPIO8 TX)", 14)
text(PX + 60, 119, "Jumpers\n"
     f"X-DIAG and Y-DIAG: FITTED (sensorless homing, {g('DIAGX')} / {g('DIAGY')})\n"
     "X-STOP and Y-STOP: leave EMPTY (same pins)\n"
     "PROBE selector (P21): position P_2 - PROBE\n"
     "USB Power: REMOVED once the 24 V supply is connected\n"
     "Z-STOP, E0-STOP, SERVOS, Laser, RGB: unused", 12.5)

# POWER, drawn where it is on the board. BTT "SKR Pico V1.0-PIN" and the underside print, motor sockets at the top:
# lower right corner, GND = upper round pad next to HB, +24 V = lower square pad at the board corner. Turning the board
# half round swaps upper and lower, so the labels name the pad and its neighbour as well.
header(238, 85.5, 18, 15, "POWER", None, RED, size=14)
wire([(tx[5], 110), (tx[5], 118), (117, 118), (117, 76), (266, 76), (266, 97), (256, 97)], BLACK, 4.5)
wire([(tx[7], 110), (tx[7], 113.4), (121, 113.4), (121, 80), (261.5, 80), (261.5, 89), (256, 89)], RED, 4.5)
pin(256, 97, BLACK, 1.1)
ax.add_patch(Rectangle((254.9, 87.9), 2.2, 2.2, fc=RED, ec="white", lw=1.0, zorder=5))
text(268.5, 97, "GND: round pad,\nnext to HB", 11.5, BLACK, "bold", ha="left")
text(268.5, 88, "+24V: square pad,\nat board corner", 11.5, RED, "bold", ha="left")
text(129.5, 100, "24 V to\nboard, W06\n14 AWG\nred + black\n7.5 A fuse\n4.1 A", 12.5, weight="bold")

# --------------------------------------------------------------------------- motors (top edge)
zone(134, 186, 133, 36, "STEPPER MOTORS  -  JST-XH 4-pin, 22 AWG, pins 2B 1B 1A 2A", "#f7f9fc", "#3d4f63")
# stepper_x turns for X+Y: that is belt B, rear right. stepper_y turns for X-Y: belt A, rear left.
MOT = [("E", "E", "Extruder", f"NEMA14, {amps['E']:.2f} A", 140), ("X", "B", "Motor B, rear right", f"NEMA17, {amps['X']:.2f} A", 165),
       ("Y", "A", "Motor A, rear left", f"NEMA17, {amps['Y']:.2f} A", 190), ("Z1", "Z", "Motor Z", f"NEMA17, {amps['Z1']:.2f} A", 215)]
for sock, mot, name, spec, x in MOT:
    c = MOTOR[mot]
    st, di, en, ad = (v.replace("gpio", "") for v in PIN[sock])
    header(x, 156, 22, 14, sock, f"S{st} D{di} E{en}\nUART addr {ad}", c)
    box(x - 0.5, 191, 23, 21, name.replace(", ", "\n"), spec, ec=c, tsize=14.5, bsize=12.5)
    for k in range(4):
        wire([(x + 5 + 4 * k, 170), (x + 5 + 4 * k, 191)], c, 2.4)
        pin(x + 5 + 4 * k, 170, c, 0.7)
header(240, 156, 9, 14, "Z2", None, "#8a949e", size=13)
text(241.5, 201, "Z2 shares one\ndriver with Z1.\nLeave it empty.", 11.5, "#555555", ha="left")
text(241.5, 179, "S, D, E = step,\ndir, enable GPIO", 11.5, "#555555", ha="left")

# --------------------------------------------------------------------------- toolhead (right edge)
zone(290, 66, 67, 156, "TOOLHEAD UMBILICAL", "#fbf7fd", "#7a3d94")
RIGHT = [("FAN1", 160, 214, 178, "5015 part fan", "24 V, 2-wire, 22 AWG", FANC, 2),
         ("FAN2", 149, 0, 157, "3010 hotend fan", "24 V, on above 50 C", FANC, 2),
         ("HE", 127, 0, 131, "TZ-V6 heater 60 W", "24 V 2.5 A, 2x22 AWG/pole", RED, 2),
         ("TH0", 116, 0, 108, "Hotend NTC 100K", "no polarity, 22 AWG", SIG, 2),
         ("PROBE", 105, 0, 85, "Klicky probe D2F-01L", "COM + NC through magnets", SIG, 2)]
PIN2 = {"FAN1": ("24V", "SW"), "FAN2": ("24V", "SW"), "HE": ("SW", "24V"), "TH0": ("GND", "SIG"), "PROBE": ("SIG", "GND")}
HY = {"FAN1": 149.2, "FAN2": 138.6, "HE": 128, "TH0": 117.4, "PROBE": 106.8}
DY = {"FAN1": 193, "FAN2": 167, "HE": 141, "TH0": 105, "PROBE": 78}
LANE = {"FAN1": 270, "FAN2": 276, "HE": 282, "TH0": 276, "PROBE": 287.5}
for name, _, _, _, title, body, col, _ in RIGHT:
    hy, dy = HY[name], DY[name]
    header(238, hy - 5, 18, 10, name, g(name), col, size=13)
    box(296, dy, 57, 17, title, body, ec=col, tsize=16, bsize=14)
    a, b = PIN2[name]
    lw = 4.2 if name == "HE" else 2.6
    up = dy + 8.5 > hy
    for off, lab in ((2.2, a), (-2.2, b)):
        c = {"24V": RED, "GND": BLACK, "SW": BLUE, "SIG": "#d08a00"}[lab]
        lane = LANE[name] + (-off if up else off) * 0.45
        wire([(256, hy + off), (lane, hy + off), (lane, dy + 8.5 + off), (296, dy + 8.5 + off)], c, lw)
        pin(256, hy + off, c)
        pin(296, dy + 8.5 + off, c)
text(324.5, 72, "Undocked or pressed = open = triggered", 11.5, "#555555")
text(324.5, 135.5, "Never share the probe or NTC pair\nwith the heater bundle's twist", 11.5, "#555555")

# --------------------------------------------------------------------------- bottom edge
header(144, 84, 17, 10, "FAN3", g("FAN3"), FANC, size=13)
header(170, 84, 17, 10, "HB", g("HB"), RED, size=13)
header(194, 84, 17, 10, "THB", g("THB"), SIG, size=13)
header(217, 84, 19, 10, "TYPE-C", "USB data", USB, size=12.5)

box(119, 60, 37, 13, "2 x 3010 board fans", "24 V, in parallel, on the drivers", ec=FANC, tsize=13.5, bsize=11.5)
wire([(150, 84), (150, 73)], RED, 2.6)
wire([(154, 84), (154, 73)], BLUE, 2.6)
pin(150, 84, RED), pin(154, 84, BLUE)

zone(3, 4, 209, 48, "", "#fff9f1", "#a35a00")
text(12, 48, "HEATED BED", 16, "#a35a00", "bold", ha="left")
text(128, 44, "Without the module: bed pair straight into HB, 14 AWG.\nRead section 6 of the guide first.", 12.5, "#555555")
box(82, 10, 46, 25, "Bed MOSFET module, 25 A", "IN+: from the disc.  IN-: from HB\nV+: from relay 87.  V-: from PSU\nOUT: to the bed", ec="#a35a00", tsize=15, bsize=12)
box(42, 23, 30, 15, "24 V relay, 40 A", "30 in, 87 out (NO)\n86 from disc, 85 to -V", ec="#a35a00", tsize=13, bsize=11.5)
box(152, 9, 56, 27, "Heated bed 310x310", "24 V 220 W, 9.2 A\nNTC 100K in the centre\n115 C cut-off disc, 0.1 A loop", ec="#a35a00", tsize=16, bsize=13)
box(12, 28, 22, 10, "15 A blade fuse", ec=RED, tsize=12.5)
# PSU -> fuse -> relay contact -> MOSFET
wire([(tx[9], 110), (tx[9], 111.6), (112.5, 111.6), (112.5, 57.6), (8, 57.6), (8, 33), (12, 33)], RED, 4.5)
wire([(34, 33), (42, 33)], RED, 4.5)
wire([(72, 31), (82, 31)], RED, 4.5)
wire([(tx[6], 110), (tx[6], 115.2), (109.3, 115.2), (109.3, 59.9), (5, 59.9), (5, 17), (82, 17)], BLACK, 4.5)
text(28, 21.6, "14 AWG silicone, 9.2 A", 12.5, weight="bold")
# HB +24 V -> cut-off disc -> MOSFET IN+ and relay coil. The disc never carries the heater current.
wire([(176, 84), (176, 36)], RED, 2.6)
wire([(168, 36), (168, 50), (57, 50), (57, 38)], RED, 2.6)
wire([(100, 50), (100, 35)], RED, 2.6)
wire([(57, 23), (57, 17)], BLACK, 2.6)
pin(176, 36, RED), pin(168, 36, RED), pin(100, 50, RED), pin(57, 17, BLACK)
text(80, 7, "Disc opens: coil off, relay cuts the 9.2 A supply, even with a shorted MOSFET.", 12, "#a35a00", "bold")
wire([(181, 84), (181, 53.6), (92, 53.6), (92, 35)], BLUE, 2.6)
pin(176, 84, RED), pin(181, 84, BLUE)
# MOSFET -> bed, THB -> bed
wire([(128, 27), (152, 27)], RED, 4.5)
wire([(128, 17), (152, 17)], BLUE, 4.5)
text(140, 30, "14 AWG", 12, weight="bold")
wire([(200, 84), (200, 36)], BLACK, 2.6)
wire([(205, 84), (205, 36)], "#d08a00", 2.6)
pin(200, 84, BLACK), pin(205, 84, "#d08a00")

# host
box(222, 38, 62, 22, "Klipper host", "PC over USB (default), or\nPi Zero 2 W: USB data cable plus\n5 V from the Raspberry Pi header", ec=USB, tsize=16, bsize=13.5)
wire([(226.5, 84), (226.5, 60)], USB, 4)
text(229, 70, "USB-C data cable\nmax 1.8 m", 12, USB, "bold", ha="left")

# --------------------------------------------------------------------------- legend
zone(216, 4, 141, 30, "LEGEND", "#fafafa", "#666666")
LEG = [(RED, "+24 V (always live)"), (BLUE, "Switched low side"), (BLACK, "0 V / GND"),
       (BROWN, "Mains L"), (NEUT, "Mains N"), (GREEN, "Protective earth PE"), ("#d08a00", "Sensor signal")]
for i, (c, s) in enumerate(LEG):
    x, y = 221 + 47 * (i // 4), 23 - 5 * (i % 4)
    ax.plot([x, x + 7], [y, y], color=c, lw=5, zorder=3)
    text(x + 9, y, s, 12, ha="left")
text(311, 16, "Mains wire: black L, white N, green PE.\n24 V feeds: red +24 V, black 0 V, silicone.\n0 V is not linked to PE on purpose.\nCrossing lines do not connect.", 11, "#444444", ha="left")


# --------------------------------------------------------------------------- self-check
def run_checks():
    fig.canvas.draw()
    inv, out = ax.transData.inverted(), []
    bb = []
    for t, own in texts:
        b = t.get_window_extent().transformed(inv)
        bb.append((b.x0, b.y0, b.x1, b.y1))
        s = t.get_text().split("\n")[0][:40]
        if b.x0 < 0 or b.y0 < 0 or b.x1 > W or b.y1 > H:
            out.append(f"off the page: {s}")
        if own and not (b.x0 >= own[0] + .2 and b.y0 >= own[1] + .2 and b.x1 <= own[2] - .2 and b.y1 <= own[3] - .2):
            out.append(f"leaves its box: {s}")
    name = [t.get_text().split("\n")[0][:40] for t, _ in texts]
    for i in range(len(bb)):
        a = bb[i]
        for j in range(i + 1, len(bb)):
            b = bb[j]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                out.append(f"text on text: {name[i]} / {name[j]}")
        for own in {o for _, o in texts if o}:
            if texts[i][1] is None and a[0] < own[2] and own[0] < a[2] and a[1] < own[3] and own[1] < a[3]:
                out.append(f"loose text touches a box: {name[i]}")
        for (x0, y0), (x1, y1) in wires:          # all wires are horizontal or vertical
            if min(x0, x1) - .3 < a[2] and a[0] < max(x0, x1) + .3 and min(y0, y1) - .3 < a[3] and a[1] < max(y0, y1) + .3:
                out.append(f"wire crosses text: {name[i]}")
    return sorted(set(out))


problems = run_checks()
svg = HERE / "wiring_diagram.svg"
fig.savefig(svg, facecolor="white", metadata={"Date": None})
svg.write_text("\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8")
fig.savefig(HERE / "wiring_diagram.png", facecolor="white", dpi=DPI)
size = plt.imread(HERE / "wiring_diagram.png").shape
print(f"[{'FAIL' if bad else 'PASS'}] GPIO map: {len(BOARD)} functions in printer.cfg match the board {bad or ''}")
print(f"[{'PASS' if size[1] >= 2400 and size[0] >= 1600 else 'FAIL'}] PNG size {size[1]} x {size[0]} px")
print(f"[{'FAIL' if problems else 'PASS'}] Layout: {len(texts)} text blocks, {len(wires)} wire segments, {len(problems)} problems")
for p in problems:
    print("   ", p)
sys.exit(1 if bad or problems else 0)
