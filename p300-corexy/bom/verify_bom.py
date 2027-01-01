"""Verify the P300-Pro BOM, its geometry and its agreement with firmware and wiring.

Exit code 0 only if every check passes. The Pro machine is NOT meant to meet the $300 cap; that
is reported as information. The Eco target is checked separately in verify_budget_300.py.

Run:  .venv/Scripts/python.exe p300-corexy/bom/verify_bom.py
"""
import configparser
import csv
import json
import math
import re
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUDGET = Decimal("300.00")
results = []


def check(name, ok, detail):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


rows = list(csv.DictReader(open(HERE / "BOM.csv", encoding="utf-8")))
s = json.load(open(HERE / "component_specs.json", encoding="utf-8"))

# --- Pricing -----------------------------------------------------------------
price = {r["Item_ID"]: Decimal(r["Extended_Price_USD"]) for r in rows}
bad = [r["Item_ID"] for r in rows
       if Decimal(r["Qty"]) * Decimal(r["Unit_Price_USD"]) != Decimal(r["Extended_Price_USD"])]
check("Extended = Qty x Unit", not bad, f"{len(rows)} lines, mismatches: {bad or 'none'}")
check("Item IDs unique", len(price) == len(rows), f"{len(price)} IDs")
total = sum(price.values())
grades = {r["Item_ID"]: re.match(r"\[Price evidence ([ABE])\]", r["Notes"]) for r in rows}
check("Every line has a price grade and source", all(grades.values()) and all(r["URL_or_Reference"].startswith("https://") for r in rows)
      and {k: v[1] for k, v in grades.items()} == {k: v["grade"] for k, v in s["pricing"]["items"].items()},
      ", ".join(f"{g}: {sum(v[1] == g for v in grades.values())}" for g in "ABE") + " (A live page, B search index, E estimate)")
eco_total = sum(Decimal(r["Extended_Price_USD"]) for r in
                csv.DictReader(open(HERE / "BOM_BUDGET_300.csv", encoding="utf-8", newline="")))
print(f"[INFO] Eco concept subtotal ${eco_total}, {eco_total - BUDGET:+} vs cap. See verify_budget_300.py.")
ID = {r["Item_ID"]: r for r in rows}
idl = s["idler_20t"]
check("Smooth idlers where the belt back runs, toothed elsewhere", (int(ID["XY-04"]["Qty"]), int(ID["XY-07"]["Qty"])) == (idl["qty_toothed"], idl["qty_smooth"]) == (6, 2)
      and idl["qty_used"] == 8 and "toothless" in ID["XY-07"]["Part_Name"].lower() and "toothless" not in ID["XY-04"]["Part_Name"].lower(),
      f"{idl['qty_toothed']} toothed, {idl['qty_smooth']} smooth (inner idler of each XY joint)")
magnet, hot = s["bed_magnet"]["rated_c"], 110
check("Magnetic base survives the bed", magnet >= hot and f"{magnet} C" in ID["BED-06"]["Part_Name"], f"rated {magnet} C, firmware shutdown {hot} C")
check("Probe switch is a low-current type", s["microswitch"]["model"] in ID["TH-05"]["Part_Name"] and s["microswitch"]["contact_a"] <= 0.1, ID["TH-05"]["Part_Name"])
print(f"[INFO] P300-Pro is ${total}, {total - BUDGET:+} against the ${BUDGET} cap")

# --- Extrusion nesting (first-fit decreasing on real sticks) -------------------
st = s["frame"]["stock"]
check("X beam is a square cut, no notches", all(c["length"] == 359 and "finish_length" not in c for c in s["frame"]["cuts"] if c["name"] == "x_beam"),
      "359 mm, saw cut only")
cuts = sorted((c["length"] for c in s["frame"]["cuts"] for _ in range(c["qty"])), reverse=True)
usable = st["length"] - st["end_trim"]
sticks = []
for c in cuts:
    for stick in sticks:
        if sum(stick) + c + st["kerf"] * (len(stick) + 1) <= usable:
            stick.append(c)
            break
    else:
        sticks.append([c])
check("Cut length <= stock", sum(cuts) <= st["length"] * st["qty"],
      f"{sum(cuts)} mm of {st['length'] * st['qty']} mm")
check("Cuts nest in sticks", len(sticks) <= st["qty"] and max(cuts) + st["kerf"] <= usable,
      f"{len(sticks)} of {st['qty']} sticks: {sticks}")

# --- Z belt ------------------------------------------------------------------
zb = s["z_belt"]
pts = {**zb["leadscrew_xy"], "motor": zb["motor_xy"]}
loop = [pts[k] for k in zb["loop_order"]]
n = len(loop)
r = s["pulley_20t"]["teeth"] * zb["pitch"] / (2 * math.pi)
cross, wraps = [], []
for i in range(n):
    a, b, c = loop[i - 1], loop[i], loop[(i + 1) % n]
    v1, v2 = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
    x = v1[0] * v2[1] - v1[1] * v2[0]
    cross.append(x)
    wraps.append(math.degrees(math.atan2(x, v1[0] * v2[0] + v1[1] * v2[1])))
check("Z belt loop is convex", all(x > 0 for x in cross) and abs(sum(wraps) - 360) < 1e-6,
      "wraps " + ", ".join(f"{k} {w:.0f} deg" for k, w in zip(zb["loop_order"], wraps)))
length = sum(math.dist(loop[i], loop[(i + 1) % n]) for i in range(n)) + 2 * math.pi * r
check("Z belt path = purchased loop", abs(length - zb["loop_length"]) <= 0.5,
      f"path {length:.2f} mm vs {zb['loop_length']} mm")
check("Z belt is a published length", zb["loop_length"] in zb["published_loop_lengths"]
      and zb["loop_length"] == zb["teeth"] * zb["pitch"], f"{zb['loop_length']} mm / {zb['teeth']}T")
teeth = wraps[zb["loop_order"].index("motor")] / 360 * s["pulley_20t"]["teeth"]
check("Motor pulley tooth engagement", teeth >= 5, f"{teeth:.1f} teeth in mesh (minimum 5)")
zl = s["z_load"]
t_screw = zl["moving_mass_g"] / 1000 * 9.81 / 3 * s["leadscrew"]["lead"] / 1000 / (2 * math.pi * zl["screw_efficiency"])
per = {k: t_screw * (3 if k == "motor" else 1) / (r / 1000) / (w / 360 * s["pulley_20t"]["teeth"])
       for k, w in zip(zb["loop_order"], wraps)}
check("Z belt tooth load", max(per.values()) <= zl["max_n_per_belt_tooth"],
      ", ".join(f"{k} {v:.1f} N/tooth" for k, v in per.items()) + f"; motor torque {3 * t_screw:.2f} N.m")
reach = [zb["motor_xy"][i] + zb["motor_slot_direction"][i] * zb["motor_slot_travel_plus_minus"]
         + s["nema17"]["face"] / 2 for i in (0, 1)]
room = (s["frame"]["inner"]["x"] / 2 - reach[0], s["frame"]["inner"]["y"] / 2 - reach[1])
check("Z motor fits inside frame", min(room) >= 0.5, f"{room[0]:.1f} mm X, {room[1]:.1f} mm Y at full tension")

# --- XY travel and clearance ---------------------------------------------------
vol, th, k, rail = s["build_volume"], s["toolhead"], s["xy_kinematics"], s["linear_rail"]
bed, inner = s["heated_bed"], s["frame"]["inner"]
travel = rail["x_length"] - rail["carriage"]["length"]
check("X rail travel", travel >= vol["x"], f"{travel:.1f} mm for {vol['x']} mm")
beam = [bed["center_xy"][1] + sgn * vol["y"] / 2 - th["nozzle_offset_y_from_beam_center"] for sgn in (-1, 1)]
half = (rail["length"] - rail["carriage"]["length"]) / 2
check("Y rail travel incl. homing", beam[0] >= -half and beam[1] + k["y_home_overtravel"] <= half,
      f"beam {beam[0]:.0f}..{beam[1]:.0f} (+{k['y_home_overtravel']}) within +/-{half:.1f}")
pulley_front = k["ab_motor_xy"][0][1] - k["pulley_radius"]
gap = pulley_front - (beam[1] + k["y_home_overtravel"] + s["frame"]["profile"]["size"] / 2)
check("X beam clears A/B pulleys at home", gap >= 5, f"{gap:.0f} mm")
gap = bed["center_xy"][1] - vol["y"] / 2 - th["front_extent_from_nozzle"] + inner["y"] / 2
check("Toolhead clears front extrusion", gap >= 5, f"{gap:.0f} mm")
gap = inner["x"] / 2 - vol["x"] / 2 - th["half_width_x"]
check("Toolhead clears side extrusions", gap >= 5, f"{gap:.0f} mm")
screw_gap = zb["leadscrew_xy"]["front_right"][0] - 11 - bed["size"][0] / 2
check("Bed clears Z stations", screw_gap >= 5, f"{screw_gap:.0f} mm in X")

# --- Z travel ------------------------------------------------------------------
bs, z = s["bed_stack"], s["z_stage"]
drop = bs["sheet_and_magnet"] + bs["plate"] + bs["spacer_compressed"] + bs["support_bar"]
bar_top = th["nozzle_z"] - drop
bar_low = bar_top - vol["z"]
bc, hb = z["linear_bearing_center_below_bar_bottom"], s["linear_bearing"]["length"] / 2
m = {
    "nozzle over rod clamps": th["nozzle_z"] - z["upper_clamp_top_z"],
    "bearing to upper clamp": z["upper_clamp_bottom_z"] - (bar_top - bc + hb),
    "bearing to lower clamp": (bar_low - bc - hb) - z["lower_clamp_top_z"],
    "nut to screw top": s["leadscrew"]["z_range"][1] - bar_top,
    "nut to screw support": bar_low - s["leadscrew"]["nut"]["total_length"] - z["screw_support_top_z"],
    "bed frame over Z motor": bar_low - z["z_motor_body_z"][1],
    "bed frame over PSU": bar_low - z["psu_z"][1],
}
check("Z travel 300 mm with clearance", min(m.values()) >= 5,
      "; ".join(f"{a} {b:.1f}" for a, b in m.items()))

# --- Quantities and power --------------------------------------------------------
need = defaultdict(int)
for f in s["fasteners"]["schedule"]:
    need[f["fastener"]] += f["qty"]
have = s["fasteners"]["purchased"]
check("Fastener quantities", all(have[f] >= q for f, q in need.items()),
      ", ".join(f"{f} {q}/{have[f]}" for f, q in need.items()))
xb = s["xy_belt"]
used = 2 * (xb["path_length_each"] + xb["clamp_allowance_each"])
check("CoreXY belt length", used <= xb["purchased_length"], f"{used} of {xb['purchased_length']} mm")
load, psu = sum(s["electrical_load_w"].values()), s["psu"]["output_v"] * s["psu"]["output_a"]
check("PSU capacity", load <= psu, f"{load} W of {psu:.0f} W")
amps = bed["power_w"] / bed["voltage"]
fet, relay = s["bed_mosfet"]["rated_a"], s["bed_cutoff_relay"]
check("Bed MOSFET module load", amps <= 0.5 * fet and "ELE-07" in price, f"{amps:.2f} A of {fet} A ({100 * amps / fet:.0f} %), off the SKR Pico")
check("Bed fuse and cut-off relay", amps < s["fuses"]["bed_a"] <= relay["contact_a"] and relay["contact_v_dc"] >= 24 and relay["coil_v_dc"] == 24
      and relay["contact"] == "normally open", f"{amps:.1f} A load, {s['fuses']['bed_a']} A fuse, {relay['contact_a']} A relay contact (seller's rating); the fuse cannot see a stuck-on MOSFET")

# --- Rev 2: screws, collars, fastener heads --------------------------------------------
ls = s["leadscrew"]
dm = ls["diameter"] - ls["pitch"] / 2
mu = ls["lead"] / (math.pi * dm) * math.cos(math.radians(15))
check("Lead screw self-locks when greased", ls["lead"] == ls["pitch"] * ls["starts"] and mu < 0.10 and abs(mu - ls["mu_crit"]) < 5e-4,
      f"{ls['model']}: needs friction above {mu:.3f}, greased 0.10-0.20")
by_id = {r["Item_ID"]: r for r in rows}
check("Lead screws, nuts, collars", ls["model"] in by_id["Z-01"]["Part_Name"]
      and all(int(by_id[i]["Qty"]) == 3 for i in ("Z-01", "Z-07", "Z-08")), "3 each of TR8x2 screw, TR8x2 nut, T8 collar")
m5 = s["fasteners"]["m5_screw"]
check("M5 heads fit the counterbores", m5["head_d"] <= m5["max_head_d"], f"{m5['head_d']} mm plain SHCS, limit {m5['max_head_d']} mm")
screws = 20 * int(by_id["FAS-06"]["Qty"])
nuts = 10 * int(by_id["FAS-01"]["Qty"])
earth = need["M5x6 + T-nut"]
check("M5 packs in BOM.csv", min(screws - need["M5x10 without T-nut"], nuts - earth) == have["M5 pair"] and screws == sum(m5["lengths"].values()),
      f"{screws} screws and {nuts} T-nuts for {need['M5 pair']} joints + {earth} earth bonds")

# --- Rev 3: every small part has its own BOM line in the right size and number ------------------
PACK = {                                             # schedule name: BOM line, pieces per unit, size that must be in the name
    "M5x6 + T-nut": ("FAS-11", 20, "M5x6"), "M5 serrated washer": ("FAS-12", 100, "M5 serrated"), "M5x40": ("FAS-05", 10, "M5x40"),
    "M5x10 without T-nut": ("FAS-06", 20, "M5 socket-head"), "M5x18": ("FAS-07", 20, "M5x18"), "M5 nyloc nut": ("FAS-08", 20, "M5 nyloc"), "Spacer 5x8x10": ("XY-05", 1, "5x8x10"),
    "Spacer 5x8x1.5": ("XY-06", 6, "5x8x1.5"), "Shim 8x12x0.5": ("Z-10", 20, "8x12x0.5"), "M3x8 SHCS": ("FAS-13", 20, "M3x8 socket"),
    "M3 T-nut": ("FAS-02", 25, "M3 T-nut"), "M3x8 button": ("FAS-14", 20, "M3x8 button"), "M3x20 button": ("FAS-09", 20, "M3x20 button"),
    "M3 nyloc nut": ("FAS-10", 20, "M3 nyloc"), "M3x25 low head": ("BED-05", 50, "M3x25"), "M3x45": ("FAS-16", 10, "M3x45"),
    "M3x12": ("FAS-15", 20, "M3x12"), "M3 hex nut": ("FAS-22", 20, "M3 hex nut"), "M3x6": ("FAS-17", 20, "M3x6"), "M3x10": ("FAS-18", 20, "M3x10"),
    "M3x16": ("FAS-19", 20, "M3x16"), "M3x20 SHCS": ("FAS-20", 20, "M3x20 socket"), "M3x25 SHCS": ("FAS-21", 20, "M3x25 socket"),
    "M3 washer": ("FAS-23", 20, "M3 flat washer"), "M4x8": ("FAS-24", 20, "M4x8"), "M4 washer 0.8 mm": ("FAS-25", 50, "M4 flat washer 0.8"),
    "M2.5x5": ("FAS-26", 50, "M2.5x5"), "M2.5x16 self-tapping": ("FAS-27", 100, "M2.5x16 self-tapping"), "M2x10": ("FAS-28", 20, "M2x10"),
    "M2.5x6 button": ("FAS-30", 20, "M2.5x6 button"), "M2.5 washer 0.5 mm": ("FAS-31", 100, "M2.5 flat washer 5x0.5"),
    "Dowel 4x10": ("FAS-29", 10, "4x10"), "M3 insert": ("FAS-04", 100, "M3x5x4")}
bad = [f for f, (i, n, name) in PACK.items() if i not in by_id or name not in by_id[i]["Part_Name"] or n * int(by_id[i]["Qty"]) < need[f] or f not in need]
bad += [f for f in need if f not in PACK and f != "M5 pair"]
check("Every fastener has its own BOM line", not bad, f"{len(PACK)} sizes, missing or short: {bad or 'none'}")
h, t = s["hotend"], s["extruder_gears"]["tension"]
hs = h["mount_screw"]
bite = hs["length"] - hs["washer"] - hs["deck"]
check("Hotend screws fit the hotend thread", hs["size"].startswith(h["mount_thread"] + "x") and abs(bite - hs["thread_used"]) < 0.01 and 2.0 <= bite <= h["mount_thread_depth"] - 0.2,
      f"{hs['size']}, {bite:.1f} mm into a {h['mount_thread_depth']} mm deep {h['mount_thread']} thread")
spring = f"{t['spring_wire_d']:g}x{t['spring_od']:g}x{t['spring_free_length']:g} mm"
check("Extruder tension parts and PTFE fitting are bought", spring in by_id["TH-09"]["Part_Name"] and "4 mm" in by_id["TH-08"]["Part_Name"]
      and t["spring_working_length"] < t["spring_free_length"], f"spring {spring}, {t['screw']}, {by_id['TH-08']['Part_Name']}")
b608, shim, sp_ = s["bearing_608zz"]["qty_used"], s["shim_8x12x0p5"]["qty_used"], s["idler_spacer"]["lengths"]
check("Two shimmed 608ZZ per lead screw", b608 == shim == need["Shim 8x12x0.5"] == 6 and 10 * int(by_id["Z-06"]["Qty"]) >= b608
      and sum(sp_.values()) == need["Spacer 5x8x10"] + need["Spacer 5x8x1.5"] == 6, f"{b608} bearings, {shim} shims, {sum(sp_.values())} idler spacers")
rails = {(p["axis"], p["length"]): p["qty"] for p in rail["pieces"]}
check("Rails are bought at their final length", rails == {("Y", 400): 2, ("X", 350): 1} and all(t in by_id["XY-01"]["Part_Name"] for t in ("2 x 400 mm", "1 x 350 mm")),
      "2 x 400 mm and 1 x 350 mm MGN12H, nothing to grind")
head, washer = 5.0, 0.8                              # tray floor under the PSU screw head, M4 washer
pen = 8.0 - head - washer
check("PSU screw stays short of live parts", pen <= s["psu"]["mount_bottom"]["max_depth"], f"M4x8 with 0.8 mm washer enters {pen:.1f} mm, limit {s['psu']['mount_bottom']['max_depth']} mm")
trip = s["bed_thermal_cutoff"]["trip_c"]
check("Nominal disc in BOM, opening unproven", 105 <= trip < 120 and f"{trip} C" in by_id["ELE-08"]["Part_Name"] and "ELE-17" in by_id,
      f"{trip} C, target 100 C, firmware shutdown 110 C, copper PTC equilibrium below nominal trip")

# --- Agreement with cad/params.py, printer.cfg and WIRE_SCHEDULE.csv -----------------------
cad = (ROOT / "cad" / "params.py").read_text(encoding="utf-8")


def cad_value(name):
    return float(re.search(rf"^{name} = (-?[\d.]+)", cad, re.M)[1])


cut = {c["name"]: c["length"] for c in s["frame"]["cuts"]}
pairs = {"Z_LEADSCREW_LEAD": ls["lead"], "BED_FRONT_BAR_LEN": cut["bed_front_bar"], "BED_REAR_BAR_LEN": cut["bed_rear_bar"],
         "BED_SPINE_LEN": cut["bed_spine"], "X_BEAM_LEN": cut["x_beam"], "SPOOL_OD": s["spool_holder"]["od"],
         "SPOOL_WIDTH": s["spool_holder"]["width"], "SPOOL_MOUNT_Y": s["spool_holder"]["mount_y"],
         "SPOOL_MOUNT_Z": s["spool_holder"]["mount_z"], "X_RAIL_LEN": rail["x_length"], "SPOOL_BORE_ID": s["spool_holder"]["bore_id"],
         "SPOOL_MASS_LOADED_G": s["spool_holder"]["loaded_mass_g"]}
bad = {k: (cad_value(k), v) for k, v in pairs.items() if cad_value(k) != v}
xy = tuple(map(float, re.search(r"^PSU_CENTER_XY = \((.+?), (.+?)\)", cad, re.M).groups()))
check("Agrees with cad/params.py", not bad and list(xy) == s["psu"]["center_xy"], f"{len(pairs) + 1} values, mismatches: {bad or 'none'}")

cfg = configparser.RawConfigParser(strict=False, inline_comment_prefixes=("#", ";"))
cfg.read(ROOT / "software" / "firmware" / "printer.cfg", encoding="utf-8")
z = cfg["stepper_z"]
check("Agrees with printer.cfg", float(z["rotation_distance"]) == ls["lead"]
      and float(cfg["printer"]["max_z_velocity"]) == zl["max_z_velocity_mm_s"],
      f"rotation_distance {z['rotation_distance']} = lead, {200 * int(z['microsteps']) / ls['lead']:.0f} steps/mm, Z max {cfg['printer']['max_z_velocity']} mm/s")
wires = {r["Wire_ID"]: r for r in csv.DictReader(open(ROOT / "electronics" / "WIRE_SCHEDULE.csv", encoding="utf-8", newline=""))}
cur = {w: (float(wires[w]["Current_A"]), float(cfg[f"tmc2209 {m}"]["run_current"])) for w, m in
       (("W12", "stepper_x"), ("W11", "stepper_y"), ("W13", "stepper_z"), ("W14", "extruder"))}
check("Motor currents: wiring = firmware", all(a == b for a, b in cur.values()), ", ".join(f"{k} {a:g} A" for k, (a, _) in cur.items()))


def ends(word, gauge=None):
    """Terminals of one kind called for by the wire schedule."""
    return sum(int(r["Conductors"]) * (12 if r["Wire_ID"] == "W05" else 1) for r in wires.values()
               for e in ("End_A", "End_B") if word in r[e] and gauge in (None, r["Gauge"]))


mm = {g: sum(int(r["Cut_Length_mm"]) * int(r["Conductors"]) * (12 if r["Wire_ID"] == "W05" else 1)
             for r in wires.values() if r["Gauge"] == g) for g in ("14 AWG", "18 AWG", "22 AWG")}
per_colour = max(sum(int(r["Cut_Length_mm"]) for r in wires.values() if r["Gauge"] == "14 AWG" and c in r["Color"]) for c in ("red", "black"))
green = sum(int(wires[w]["Cut_Length_mm"]) * (12 if w == "W05" else 1) for w in ("W03", "W04", "W05"))
# One physical ferrule per termination. W23 shares W07 V- and W22 IN+.
# W15 has two conductors per pole. W07 red is a socket splice.
ferrules = {"W06": 2, "W07": 1, "W08": 1, "W09": 2, "W15": 2, "W22": 2, "W23": 0, "W24": 1}
check("Ferrule termination map", set(ferrules) == {k for k, w in wires.items()
      if "ferrule" in w["End_A"] + w["End_B"]}, "shared crimps require separate supplier approval")
stock = {"M5 rings": (ends("M5 ring"), 50, "ELE-10"), "spades": (ends("insulated spade"), 10, "ELE-11"),
         "18 AWG forks": (ends("fork", "18 AWG"), 10, "ELE-12"), "14 AWG forks": (ends("fork", "14 AWG"), 25, "ELE-13"),
         "ferrules": (sum(ferrules.values()), 1250, "ELE-14"), "fuse holders": (sum("fuse)" in r["From"] for r in wires.values()), 2, "ELE-15"),
         "14 AWG mm/colour incl. 5 %": (math.ceil(1.05 * per_colour), 3048, "ELE-04"), "18 AWG green mm": (green, 3000, "ELE-09"),
         "18 AWG black/white mm": (mm["18 AWG"] - green, 6000, "ELE-09"),
         "mains fuse": (1, 5, "ELE-19"), "22 AWG mm": (mm["22 AWG"], 6 * 8016, "ELE-05")}
bad = [k for k, (n, h, i) in stock.items() if not 0 < n <= h or i not in price]
check("BOM covers WIRE_SCHEDULE.csv", not bad, "; ".join(f"{k} {n}/{h}" for k, (n, h, _) in stock.items()))

fuse, live = by_id["ELE-19"], (wires["W01a"], wires["W01b"])
check("Mains fuse is a T10A slow-blow 5x20", "5x20 mm" in fuse["Spec_Dimensions"] and f"T{s['fuses']['mains_a']}A 250 V" in fuse["Part_Name"] and "slow-blow" in fuse["Part_Name"],
      f"{fuse['Part_Name']}, PSU draws 6.8 A at 115 V")
check("Rocker switch is wired into Live, 24 V in red and black", (live[0]["From"], live[1]["To"]) == ("IEC inlet, fused L tab", "PSU 1 (L)")
      and {live[0]["To"], live[1]["From"]} == {"IEC inlet, switch tab 1", "IEC inlet, switch tab 2"} and not any(r["From"] == "IEC inlet, fused L tab" for r in wires.values() if r is not live[0])
      and all("red" in wires[w]["Color"] and "black" in wires[w]["Color"] for w in ("W06", "W07")), "fused L, W01a, switch, W01b, PSU 1")

loop, heater = wires["W22"], [r for r in wires.values() if float(r["Current_A"]) > 5 and "bed" in r["Circuit"].lower()]
check("Cut-off sits in the control wire and releases the bed relay", "cut-off disc" in loop["To"] and "MOSFET IN+" in loop["From"] and float(loop["Current_A"]) <= 0.5
      and "relay 30" in wires["W07"]["To"] and (wires["W24"]["From"], wires["W24"]["To"]) == ("relay 87", "MOSFET V+") and "relay 86" in wires["W23"]["To"]
      and not any("cut-off" in r["From"] + r["To"] for r in heater) and "ELE-18" in price,
      f"disc breaks {loop['Current_A']} A, relay contact carries {wires['W24']['Current_A']} A")

# --- Summary ---------------------------------------------------------------------
print("\nCategory subtotals")
cat = defaultdict(Decimal)
for row in rows:
    cat[row["Category"]] += price[row["Item_ID"]]
for c, v in cat.items():
    print(f"  {c:<12} ${v}")
ven = defaultdict(Decimal)
for row in rows:
    ven[row["Vendor"]] += price[row["Item_ID"]]
print("Vendor subtotals")
for c, v in sorted(ven.items(), key=lambda t: -t[1]):
    print(f"  {c:<24} ${v}")
floor = sum(Decimal(str(i["lowest_price_seen_usd"])) for i in s["pricing"]["items"].values())
print(f"P300-Pro ${total} | same parts at the lowest price seen anywhere ${floor}")
print(f"P300-Eco ${eco_total} (BOM_BUDGET_300.csv, separate design, see verify_budget_300.py)")
d = s["scenarios"]["donor_used_ender3_max"]
donor = total - sum(price[i] for i in d["lines_dropped"]) + Decimal(str(d["donor_price_seen_usd"]))
print(f"Donor-printer scenario ${donor}")
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
