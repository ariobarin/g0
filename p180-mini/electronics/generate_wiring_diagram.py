"""Draw the P180 Mini wiring diagram: wiring_diagram.svg and wiring_diagram.png (3600x2400).

Run:  .venv/Scripts/python.exe p180-mini/electronics/generate_wiring_diagram.py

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
MOTOR = {"X": "#e07a00", "Y": "#1668c4", "Z": "#7b2fb5", "E": "#0b8f7a"}
SIG, FANC, USB = "#5b6b7a", "#b5338a", "#3a3a9c"

plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "path"})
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
text(4, 234.5, "P180 Mini  |  Wiring diagram", 27, weight="bold", ha="left")
text(4, 228, "BTT SKR Pico V1.0  +  Mean Well LRS-200-24.  The board is drawn as BTT draws it: motor sockets at the top, POWER at the lower right.",
     14, "#555555", ha="left")
SIGC = "#d08a00"

# --------------------------------------------------------------------------- mains and supply (right)
zone(271, 58, 86, 164, "MAINS AC  -  LETHAL. Unplug first.", "#fff4f2", "#b3261e")
INLET = box(275, 168, 78, 45, ec="#b3261e")
text(314, 210.6, "IEC C14 inlet with fuse and rocker", 16, "#b3261e", "bold", own=INLET)
text(314, 194.5, "Fit fuse T5A 250 V, 5x20 mm, slow-blow.\nFACTORY LEADS: red = live,\nBLACK = NEUTRAL, yellow = earth.\nMark both ends: L black, N white, PE green.\nProve each lead and the rocker with a meter.", 13.5, own=INLET)
TAB = {"L": (283, "L\nfused", BROWN), "S1": (298.5, "SW\n1", BROWN), "S2": (314, "SW\n2", BROWN), "N": (329.5, "N", NEUT), "PE": (345, "PE", GREEN)}
for tabx, lab, col in TAB.values():
    ax.add_patch(Rectangle((tabx - 5, 169), 10, 10, fc="white", ec=col, lw=2, zorder=4))
    text(tabx, 174, lab, 13, col, "bold", own=(tabx - 5, 169, tabx + 5, 179))

PSU = box(300, 62, 53, 87, fc="#f4f5f7", ec="#444444")
text(328, 143, "Mean Well\nLRS-200-24", 17, weight="bold", own=PSU)
text(328, 133, "24 V DC, 8.8 A, 211 W", 14.5, own=PSU)
box(306, 109, 44, 18, "Input selector:\n115 V (US) or 230 V,\nset BEFORE power-on", fc="#fff3cd", ec="#a86b00", tsize=14)
text(328, 99, "mains_cover closes\nover pins 1 to 9.\nWall between 3 and 4.", 14, "#555555", own=PSU)
text(328, 79, "Terminal order 1 to 9\nfrom Mean Well's drawing.\nLeave 4 and 9 empty.", 14, "#555555", own=PSU)
TERM = {1: ("L", BROWN), 2: ("N", NEUT), 3: ("FG", GREEN), 4: ("-V", BLACK), 5: ("-V", BLACK), 6: ("-V", BLACK), 7: ("+V", RED), 8: ("+V", RED), 9: ("+V", RED)}
ty = {}
for i, (lab, col) in TERM.items():
    y = 142.5 - 9 * (i - 1)
    ty[i] = y
    ax.add_patch(Rectangle((288, y - 3.9), 13, 7.8, fc="white", ec=col, lw=2, zorder=4))
    text(294.5, y, f"{i}  {lab}", 14, col, "bold", own=(288, y - 3.9, 301, y + 3.9))
# Live: fused tab, link, both switch tabs, then PSU 1. Nothing runs straight from the L tab to the PSU.
wire([(283, 169), (283, 164.5), (298.5, 164.5), (298.5, 169)], BROWN, 4)
wire([(314, 169), (314, 160.5), (285, 160.5), (285, ty[1]), (288, ty[1])], BROWN, 4)
wire([(329.5, 169), (329.5, 157), (281, 157), (281, ty[2]), (288, ty[2])], NEUT, 4)
wire([(345, 169), (345, 153.5), (277, 153.5), (277, ty[3] + 1.5), (288, ty[3] + 1.5)], GREEN, 4)
wire([(288, ty[3] - 1.5), (277, ty[3] - 1.5), (277, 41)], GREEN, 4)

# --------------------------------------------------------------------------- frame earth
zone(271, 4, 86, 50, "", "#f3fbf4", GREEN)
text(281, 48, "PROTECTIVE EARTH, 5 bonds", 17, GREEN, "bold", ha="left")
for x, n in ((273, "Y beam"), (302, "Spine"), (331, "Tower")):
    box(x, 28, 24, 13, n, ec=GREEN, fc="#effaf0", tsize=13.5)
wire([(297, 34.5), (302, 34.5)], GREEN, 4)
wire([(326, 34.5), (331, 34.5)], GREEN, 4)
text(314, 16, "M5x6 + split washer + ring on BARE metal.\nPlug earth pin to each member: below 0.1 ohm.\nBed, arm and toolhead: 24 V only, not earthed.", 13.5, "#33663f")

# --------------------------------------------------------------------------- SKR Pico
PX, PY, PW, PH = 88, 84, 134, 88
ax.add_patch(FancyBboxPatch((PX, PY), PW, PH, boxstyle="round,pad=0,rounding_size=2", fc="#dfe8ef", ec="#24313d", lw=3, zorder=1.5))
text(147, 149, "BIGTREETECH SKR Pico V1.0", 19, weight="bold")
text(147, 143, "RP2040  |  4x TMC2209 on UART (GPIO9 RX, GPIO8 TX)", 14)
text(144, 119, "Jumpers\n"
     f"X-DIAG and Y-DIAG: FITTED ({g('DIAGX')}, {g('DIAGY')})\n"
     "X-STOP and Y-STOP: leave EMPTY\n"
     "Proximity type JP2: FITTED (NPN)\n"
     "P21 selector: P_S - P_2\n"
     "USB power: REMOVED with 24 V connected\n"
     "Laser shares GPIO20 with FAN3: leave EMPTY", 14)

# right edge, top to bottom as on the board
header(204, 158, 18, 10, "TYPE-C", "USB data", USB, size=12)
header(204, 146, 18, 8.5, "Laser", None, "#8a949e", size=12)
header(204, 131.5, 18, 12, "HE", g("HE"), RED)
header(204, 117.5, 18, 12, "HB", g("HB"), RED)
header(204, 89, 18, 20, "POWER", None, RED, size=13)
box(234, 170, 34, 17, "Klipper host", "PC or Pi, USB data\nmax 1.8 m", ec=USB, tsize=15, bsize=12.5)
wire([(222, 163), (228, 163), (228, 178.5), (234, 178.5)], USB, 4)
box(234, 131, 34, 18, "Hotend heater", "60 W, 2.5 A\non the toolhead", ec=RED, tsize=15, bsize=13)
wire([(222, 140), (234, 140)], BLUE, 3.6)
wire([(222, 135), (234, 135)], RED, 3.6)
text(245, 211, "HE, HB: upper pin switched,\nlower pin +24 V always live.\nPOWER: upper pin GND,\nlower pin +24 V (square pad).", 13, "#b3261e", "bold")
text(245, 196, "Reversed POWER destroys\nthe board. Meter it first.", 13, "#b3261e", "bold")
# POWER: two wires per pole
wire([(288, ty[5]), (250, ty[5]), (250, 103), (222, 103)], BLACK, 4.2)
wire([(288, ty[6]), (250, ty[6]), (250, 103)], BLACK, 4.2)
wire([(288, ty[7]), (244, ty[7]), (244, 95), (222, 95)], RED, 4.2)
wire([(288, ty[8]), (244, ty[8]), (244, ty[7])], RED, 4.2)
text(236, 106, "GND", 13, BLACK, "bold")
text(236, 91.6, "+24V", 13, RED, "bold")
text(253, 84, "W07", 13, "#1c1c1c", "bold")
text(246, 74, "2 red + 2 black\n18 AWG, 7 A", 12.5, "#1c1c1c", "bold")
pin(222, 103, BLACK, 1.1), pin(222, 95, RED, 1.1)
for y, c in ((140, BLUE), (135, RED), (126, BLUE), (121, RED)):
    pin(222, y, c)

# --------------------------------------------------------------------------- bed
zone(174, 4, 94, 50, "", "#fff9f1", "#a35a00")
box(180, 8, 84, 32, "Heated bed 186x186", "24 V, 86 W, 3.6 A straight from HB (36 % of 10 A)\nNo relay, no external MOSFET\nNTC 100K, no polarity", ec="#a35a00", tsize=18, bsize=14)
text(200, 48, "Cut-off in the RED\nbed lead. Crimp only.", 13, "#a35a00", "bold")
box(211, 57, 33, 14, "117 C cut-off", "one-shot, 5 A 24 V DC", ec=RED, tsize=14, bsize=12)
wire([(222, 121), (226, 121), (226, 71)], RED, 3.6)
wire([(226, 57), (226, 40)], RED, 3.6)
wire([(222, 126), (260, 126), (260, 40)], BLUE, 3.6)

# --------------------------------------------------------------------------- motors (top edge)
zone(90, 190, 129, 32, "STEPPER MOTORS  -  JST-XH 4-pin, pins 2B 1B 1A 2A", "#f7f9fc", "#3d4f63")
MOT = [("E", "E", "Extruder", f"NEMA14, {amps['E']:.2f} A", 93), ("X", "X", "Motor X, arm", f"NEMA17, {amps['X']:.2f} A", 118),
       ("Y", "Y", "Motor Y, bed", f"NEMA17, {amps['Y']:.2f} A", 143), ("Z1", "Z", "Motor Z, tower", f"NEMA17, {amps['Z1']:.2f} A", 168)]
for sock, mot, name, spec, x in MOT:
    c = MOTOR[mot]
    st, di, en, ad = (v.replace("gpio", "") for v in PIN[sock])
    header(x, 157, 22, 14, sock, f"S{st} D{di} E{en}\nUART addr {ad}", c)
    box(x - 1, 194, 24, 17, name.replace(", ", "\n"), spec, ec=c, tsize=14.5, bsize=12.5)
    for k in range(4):
        wire([(x + 5 + 4 * k, 171), (x + 5 + 4 * k, 194)], c, 2.4)
        pin(x + 5 + 4 * k, 171, c, 0.7)
header(192.5, 157, 9, 14, "Z2", None, "#8a949e", size=13)
text(205.5, 203, "Z2 shares the\nZ1 driver.\nLeave it empty.", 12, "#555555")
text(204, 180, "S, D, E = step,\ndir, enable GPIO", 12, "#555555")

# --------------------------------------------------------------------------- fans (left edge)
header(88, 140, 12, 14, "RPi", None, "#8a949e", size=12)
for name, hy, by, title, body in (("FAN1", 126, 133, "5015 part fan", "24 V, 0.15 A, on the toolhead"), ("FAN2", 113, 109.5, "4010 hotend fan", "24 V, on above 50 C"),
                                  ("FAN3", 100, 86, "4010 driver fan", "24 V, on mcu_lid")):
    header(88, hy, 18, 11, name, g(name), FANC, size=12.5)
    box(6, by, 56, 18, title, body, ec=FANC, tsize=17, bsize=15)
    up, lo = hy + 8, hy + 3
    u2, l2 = by + 11.5, by + 6.5
    a, b = (76, 72) if by > hy else (72, 76)
    wire([(88, up), (a, up), (a, u2), (62, u2)], RED, 2.6)
    wire([(88, lo), (b, lo), (b, l2), (62, l2)], BLUE, 2.6)
    pin(88, up, RED), pin(88, lo, BLUE)

# --------------------------------------------------------------------------- bottom edge
header(94, 84, 17, 10, "THB", g("THB"), SIG, size=12.5)
header(114, 84, 17, 10, "TH0", g("TH0"), SIG, size=12.5)
for x, n in ((134, "X-STOP"), (148.5, "Y-STOP"), (163, "Z-STOP")):
    header(x, 84, 13, 7, n, None, "#8a949e", size=9.5)
box(108, 50, 34, 18, "Hotend NTC", "100K, no polarity\non the toolhead", ec=SIG, tsize=15, bsize=12.5)
wire([(119, 84), (119, 68)], BLACK, 2.6), wire([(126, 84), (126, 68)], SIGC, 2.6)
wire([(99, 84), (99, 18), (180, 18)], BLACK, 2.6), wire([(105, 84), (105, 24), (180, 24)], SIGC, 2.6)
for x, c in ((119, BLACK), (126, SIGC), (99, BLACK), (105, SIGC)):
    pin(x, 84, c)
text(140, 28, "Bed thermistor, W09", 14, "#555555")

# proximity port, an inner socket
ax.add_patch(Rectangle((187, 98), 14, 22, fc="#eef3f8", ec=SIG, lw=1.8, zorder=4))
text(194, 109, "WD-DET\n(probe)\n" + g("PROBE"), 11.5, SIG, "bold", own=(187, 98, 201, 120))
box(150, 57, 52, 18, "Probe TL-Q5MC2-Z", "NPN, normally closed\nbrown 24 V, blue 0 V, black signal", ec=SIG, tsize=15.5, bsize=13)
for y, lane, c in ((116, 178.5, RED), (109, 181, BLACK), (102, 183.5, SIGC)):
    wire([(187, y), (lane, y), (lane, 75)], c, 2.6)
    pin(187, y, c)

# --------------------------------------------------------------------------- notes and legend (left)
zone(4, 160, 80, 62, "BEFORE FIRST POWER", "#fffdf2", "#8a6d00")
text(7, 187, "1  Selector on 115 V (US)\n2  Fuse T5A in the inlet\n3  Rocker off: no continuity L to PSU 1\n"
     "4  Earth pin to beam, spine, tower\n    below 0.1 ohm\n5  24 V polarity at the wire ends\n    before they enter POWER\n6  Lids closed, then plug in", 16, ha="left")
zone(4, 4, 88, 72, "LEGEND", "#fafafa", "#666666")
for i, (c, s) in enumerate([(RED, "+24 V, always live (red wire)"), (BLUE, "Switched low side (black wire)"), (BLACK, "0 V / GND (black wire)"),
                            (BROWN, "Mains L (marked black)"), (NEUT, "Mains N (marked white)"), (GREEN, "Protective earth (green)"), (SIGC, "Sensor signal")]):
    y = 65 - 5.6 * i
    ax.plot([8, 16], [y, y], color=c, lw=5, zorder=3)
    text(19, y, s, 15, ha="left")
text(8, 14, "Crossing lines do not connect.\n0 V is not linked to earth.\nLengths: WIRE_SCHEDULE.csv", 14, "#444444", ha="left")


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
fig.savefig(HERE / "wiring_diagram.svg", facecolor="white")
fig.savefig(HERE / "wiring_diagram.png", facecolor="white", dpi=DPI)
size = plt.imread(HERE / "wiring_diagram.png").shape
print(f"[{'FAIL' if bad else 'PASS'}] GPIO map: {len(BOARD)} functions in printer.cfg match the board {bad or ''}")
print(f"[{'PASS' if size[1] >= 2400 and size[0] >= 1600 else 'FAIL'}] PNG size {size[1]} x {size[0]} px")
print(f"[{'FAIL' if problems else 'PASS'}] Layout: {len(texts)} text blocks, {len(wires)} wire segments, {len(problems)} problems")
for p in problems:
    print("   ", p)
sys.exit(1 if bad or problems else 0)
