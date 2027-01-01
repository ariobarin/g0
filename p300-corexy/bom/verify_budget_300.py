"""Verify BOM_BUDGET_300.csv (P300-Eco). Exit code 0 only if every check passes.

Run:  .venv/Scripts/python.exe p300-corexy/bom/verify_budget_300.py

This proves the arithmetic and that the parts list is self-consistent. It cannot prove that a
vendor still charges the listed price: grade B lines come from a search index, not a cart.
"""
import csv
import math
import re
import sys
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAP, TARGET = D("300.00"), D("298.00")
results = []


def check(name, ok, detail):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


with open(HERE / "BOM_BUDGET_300.csv", encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
by_id = {r["Item_ID"]: r for r in rows}
qty = {k: int(r["Qty"]) for k, r in by_id.items()}
new = [r for r in rows if r["Procurement"] == "NEW"]
own = [r for r in rows if r["Procurement"] == "OWNED"]
extra = [r for r in rows if r["Procurement"] == "EXTRA"]


def ext(r):
    return D(r["Extended_Price_USD"])


# --- Pricing ------------------------------------------------------------------------------
check("Item IDs unique", len(by_id) == len(rows), f"{len(rows)} lines")
bad = [r["Item_ID"] for r in rows if D(r["Unit_Price_USD"]) * int(r["Qty"]) != ext(r)]
check("Extended = Qty x Unit", not bad, f"mismatches: {bad or 'none'}")
bad = [r["Item_ID"] for r in rows if not re.fullmatch(r"\d+\.\d\d", r["Unit_Price_USD"])]
check("Prices are whole cents", not bad, f"bad: {bad or 'none'}")
total = sum(map(ext, rows))
check("Total <= $300.00 cap", total <= CAP, f"${total} ({total - CAP:+} vs cap)")
check("Total <= $298.00 target", total <= TARGET, f"${total} ({total - TARGET:+} vs target)")

# --- Transparency -------------------------------------------------------------------------
check("Every line is NEW, OWNED or EXTRA", len(new) + len(own) + len(extra) == len(rows),
      f"{len(new)} new, {len(own)} assumed owned, {len(extra)} safety extras")
bad = [r["Item_ID"] for r in new if ext(r) <= 0]
check("No purchased line is free", not bad, f"zero-priced NEW lines: {bad or 'none'}")
bad = [r["Item_ID"] for r in own + extra if ext(r) != 0 or not r["Replacement_Price_USD"]]
check("Owned and extra lines are $0 and show a replacement price", not bad, f"bad: {bad or 'none'}")
bad = [r["Item_ID"] for r in rows if r["Price_Evidence"] not in ("A", "B")
       or not r["URL_or_Reference"].startswith("https://") or not r["Vendor"]]
check("Every price has a source and grade, none estimated", not bad, f"bad: {bad or 'none'}")

# --- Frame cut list -----------------------------------------------------------------------
CUTS = {"vertical": (440, 4), "X beam of frame": (420, 4), "Y beam of frame": (440, 4),
        "base crossmember": (460, 1), "moving X beam": (400, 1), "Z wheel upright": (400, 2),
        "bed crossbar": (360, 1), "bed arm": (130, 4)}
STICK, KERF, TRIM = 1000, 3, 5
cuts = sorted((c for c, n in CUTS.values() for _ in range(n)), reverse=True)
sticks = []
for c in cuts:
    for s in sticks:
        if sum(s) + c + KERF * (len(s) + 1) <= STICK - TRIM:
            s.append(c)
            break
    else:
        sticks.append([c])
check("Extrusion cuts nest", len(sticks) <= 10 * qty["FRM-01"],
      f"{sum(cuts)} mm in {len(sticks)} of {10 * qty['FRM-01']} sticks: {sticks}")

# --- Dual-Z belt: three 20T pulleys, two screws and the motor ------------------------------
R = 20 * 2 / (2 * math.pi)
LOOP = {"left screw": (-183.0, -27.0), "right screw": (183.0, -27.0), "motor": (180.0, 48.0)}
names, pts = list(LOOP), list(LOOP.values())
path = sum(math.dist(pts[i], pts[(i + 1) % 3]) for i in range(3)) + 2 * math.pi * R
check("Z belt path = 852 mm loop", abs(path - 852) <= 1, f"path {path:.1f} mm, 426 teeth, motor slot takes up the rest")
teeth = {}
for i, n in enumerate(names):
    a, b, c = pts[i - 1], pts[i], pts[(i + 1) % 3]
    h = (math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0])) % (2 * math.pi)
    teeth[n] = 20 * h / (2 * math.pi)
check("Z pulleys engage >= 5 teeth", min(teeth.values()) >= 5, ", ".join(f"{k} {v:.1f}" for k, v in teeth.items()))
gap = 210 - (LOOP["motor"][0] + 42.3 / 2)
check("Z motor fits the 420 mm inner width", gap >= 5, f"{gap:.1f} mm to the frame")
stack = 1.6 + 3.0 + 20.0 + 20.0          # G10, bed plate, compressed spring, 2020 bar
low = 427 - stack - 300
check("300 mm Z travel clears motor and PSU", low - 70 >= 5, f"bed bar {low:.1f} mm vs 70 mm, {low - 70:.1f} mm clear")

# --- Quantities ----------------------------------------------------------------------------
wheels = {"X carriage": 4, "Y left": 3, "Y right": 3, "Z left": 3, "Z right": 3}
check("Wheels", 2 * qty["XY-01"] == sum(wheels.values()), f"{2 * qty['XY-01']} bought for {wheels}")
check("Eccentric spacers", 2 * qty["XY-02"] >= 2 + 1 + 1 + 1 + 1, f"{2 * qty['XY-02']} for 6")
check("Motors", qty["MOT-01"] == 4, "A, B, Z, extruder = the 4 drivers on the SKR Pico")
check("Motor and screw pulleys", qty["XY-04"] == 3 and qty["Z-03"] == qty["Z-01"] == qty["Z-02"] == 2, "3x 5 mm, 2x 8 mm")
check("CoreXY idlers", qty["XY-05"] == 6 and qty["XY-06"] == 2, "4 per belt, 2 belts: 6 toothed, 2 smooth for the belt back")
m5 = {"corners": 48, "base crossmember": 4, "Z uprights": 8, "lower screw mounts": 4, "A/B motor mounts": 6,
      "front idler mounts": 6, "X beam ends": 4, "bed frame": 16, "bed to Z plates": 6, "electronics": 6}
need = sum(m5.values())
check("M5 nuts and M5x10 screws", need <= 10 * qty["HW-01"] and need <= 20 * qty["HW-02"],
      f"{need} joints, {10 * qty['HW-01']} nuts, {20 * qty['HW-02']} screws")
check("M5 axles and lock nuts", 10 * qty["HW-03"] >= 16 and 10 * qty["HW-04"] >= 6 and 20 * qty["HW-05"] >= 20,
      "16 wheel axles, 6 idler axles, 20 lock nuts")

with (HERE.parent / "electronics" / "WIRE_SCHEDULE.csv").open(encoding="utf-8-sig") as f:
    cuts = {r["Wire_ID"]: int(r["Cut_Length_mm"]) for r in csv.DictReader(f)}
c14 = cuts["W07"] + cuts["W09"]
stock = 3048 * qty["ELE-06"]
check("14 AWG per colour, reference only", "10 ft of each" in by_id["ELE-06"]["Spec_Dimensions"] and c14 <= stock,
      f"{c14} of {stock} mm. Eco has no routed CAD.")
green = cuts["W03"] + cuts["W04"] + 12 * cuts["W05"]
check("Green PE conductor", green <= 3000 * qty["ELE-05"], f"{green} of 3000 mm")

# --- Engineering claims made in BUDGET_OPTIONS.md --------------------------------------------
LOAD = {"bed": 220, "hotend": 40, "motors": 30, "fans, board": 8}
check("PSU capacity", sum(LOAD.values()) <= 0.9 * 24 * 14.6, f"{sum(LOAD.values())} W of {24 * 14.6:.0f} W")
rod = 2 * 200e3 * math.pi * 8 ** 4 / 64
beam = 70e3 * 7000                       # 2020 profile, typical catalogue I = 0.70 cm^4
sag = {k: 0.5 * 9.81 * 400 ** 3 / (48 * ei) for k, ei in (("2 x 8 mm rod", rod), ("2020 beam", beam))}
check("V-slot beam stiffer than twin 8 mm rods", beam / rod > 5,
      f"{beam / rod:.1f}x; 0.5 kg mid-span sag " + ", ".join(f"{k} {v * 1000:.0f} um" for k, v in sag.items()))
check("Bed current is off the SKR Pico", "ELE-04" in by_id, f"{220 / 24:.2f} A through the external MOSFET")

# --- Summary -------------------------------------------------------------------------------
for label, key in (("Category", "Category"), ("Vendor", "Vendor")):
    acc = defaultdict(D)
    for r in new:
        acc[r[key]] += ext(r)
    print(f"\n{label} subtotals (purchased)")
    for k, v in sorted(acc.items(), key=lambda t: -t[1]):
        print(f"  {k:<16} ${v}")
grade = {g: sum(ext(r) for r in new if r["Price_Evidence"] == g) for g in "AB"}
spare = sum(D(r["Replacement_Price_USD"]) for r in own)
saf = sum(D(r["Replacement_Price_USD"]) for r in extra)
kg = sum(float(r["Ship_Weight_kg_each"] or 0) * int(r["Qty"]) for r in new)
print(f"\nP300-Eco total           ${total}   (excludes shipping and tax)")
print(f"  grade A, read live     ${grade['A']}\n  grade B, search index  ${grade['B']}")
print(f"Owned items if bought    ${spare}\nSafety extras            ${saf}\nEverything bought new    ${total + spare + saf}")
print(f"DIYCNCMart parcel        ~{kg:.1f} kg, ~${20 * kg:.0f} at the shop's published ~$20/kg express rate")
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
