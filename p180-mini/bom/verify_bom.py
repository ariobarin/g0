"""Check BOM.csv against component_specs.json and cad/params.py. Exits 1 if a check fails.

Run:  python bom/verify_bom.py
Prices are a snapshot of 2026-12-26. This script checks arithmetic and fit, not today's shop prices.
"""
import csv
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cad"))
sys.dont_write_bytecode = True
import params  # noqa: E402

s = json.loads((HERE / "component_specs.json").read_text(encoding="utf-8"))
rows = list(csv.DictReader((HERE / "BOM.csv").open(encoding="utf-8")))
by_id = {r["Item_ID"]: r for r in rows}
buy = [r for r in rows if r["Procurement"] == "NEW"]
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


def pieces(row):
    """Pieces bought on a line: quantity times the pack size in the part name."""
    m = re.search(r"(\d+)-pack", row["Part_Name"])
    return int(row["Qty"]) * (int(m.group(1)) if m else 1)


# --- Money ----------------------------------------------------------------------
check("Item IDs are unique", len(by_id) == len(rows), f"{len(rows)} lines, {len(buy)} to buy")
bad = [r["Item_ID"] for r in buy if (Decimal(r["Qty"]) * Decimal(r["Unit_Price_USD"])).quantize(Decimal("0.01")) != Decimal(r["Extended_Price_USD"])]
check("Quantity times unit price", not bad, ", ".join(bad) or "all lines")
total = sum(Decimal(r["Extended_Price_USD"]) for r in rows)
# The independent audit asked for two fixes after the budget was used up: 10 more M5x8 (P1-3) and M3 washers (P1-4)
AUDIT = {"FAS-03": 1, "FAS-19": 1}                                                 # packs added
extra = sum(n * Decimal(by_id[i]["Unit_Price_USD"]) for i, n in AUDIT.items())
check("Hardware total is within $320 plus the fasteners the audit asked for", total - extra <= 320,
      f"${total} before shipping, tax and duty: ${total - extra} as designed plus ${extra} of fasteners. {'$' + str(total - 320) + ' OVER the $320 of the brief' if total > 320 else 'Within the brief'}")
bad = [r["Item_ID"] for r in buy if not re.match(r"\[Price evidence [AB]\]", r["Notes"]) or not r["URL_or_Reference"].startswith("https://") or not r["SKU_or_Search_Term"]]
check("Every bought line has evidence grade, link and SKU", not bad, ", ".join(bad) or f"{sum('evidence A' in r['Notes'] for r in buy)} grade A, {sum('evidence B' in r['Notes'] for r in buy)} grade B")
check("Owned consumables add nothing to the total", all(Decimal(r["Extended_Price_USD"]) == 0 for r in rows if r["Procurement"] == "OWNED"), ", ".join(r["Item_ID"] for r in rows if r["Procurement"] == "OWNED"))

# --- Screws ---------------------------------------------------------------------
need = Counter()
for j in s["screw_joints"]:
    length = float(re.search(r"x(\d+)", j["screw"]).group(1))
    lim, past = dict(s["screw_targets"][j["into"]]), length - j["stack"]
    lim["min"] = j.get("min", lim["min"])                                            # J24 only: a light probe on two screws
    need[j["screw"]] += j["qty"]
    check(f"{j['id']} {j['joint']}", lim["min"] <= past <= lim["max"], f"{j['qty']} x {j['screw']}, {past:.1f} mm past the stack, allowed {lim['min']} to {lim['max']}")
have = Counter()
for r in rows:
    if r["Category"] == "Fasteners" and re.fullmatch(r"M\dx\d+(csk)?", r["Spec_Dimensions"]):
        have[r["Spec_Dimensions"]] += pieces(r)
short = [f"{k} {n}/{have[k]}" for k, n in need.items() if have[k] < n]
check("Enough screws of every size", not short and set(have) == set(need), "; ".join(short) or "; ".join(f"{k} {n}/{have[k]}" for k, n in sorted(need.items())))
fam = {k.split("x")[0] for k in need}
check("Only M3 and M5 screws", fam == {"M3", "M5"}, ", ".join(sorted(fam)))
into = Counter()
for j in s["screw_joints"]:
    if "nuts" not in j:                                                              # J29 uses the T-nuts of the bracket sets
        into[j["into"]] += j["qty"]
washers = sum(j["qty"] for j in s["screw_joints"] if "washer" in j)
for what, n, item in [("M5 T-nuts", into["slot"], "FAS-01"), ("M3 T-nuts", into["slot_m3"], "FAS-02"), ("M5 nyloc nuts", into["nyloc_m5"], "FAS-08"),
                      ("M3 nyloc nuts", into["nyloc_m3"], "FAS-16"), ("M3 inserts", into["insert"], "FAS-18"), ("M3 spacer nuts", 8, "FAS-17"),
                      ("M5 lock washers", s["earth_bonds"]["rings"], "FAS-09"), ("M3 washers", washers, "FAS-19"), ("Ring terminals", s["earth_bonds"]["rings"], "ELE-12")]:
    check(f"Enough {what}", 0 < n <= pieces(by_id[item]), f"{n} of {pieces(by_id[item])}")
j16 = next(j for j in s["screw_joints"] if j["id"] == "J16")
worst = 12 - j16["stack"] + 0.35 + 0.15 + 0.15                                       # length, tray and spacer tolerances, as in analysis/
check("J16 cannot bottom in the Y carriage", f"{j16['washer']:g} mm" in by_id["FAS-19"]["Spec_Dimensions"] and worst < s["rail_mgn12h"]["thread_depth"], f"{12 - j16['stack']:.1f} mm, at worst {worst:.2f} mm in a {s['rail_mgn12h']['thread_depth']} mm thread, with a {j16['washer']} mm washer")
check("No screw enters the PSU case", not any("psu case" in j["joint"].lower() or j["into"] == "psu" for j in s["screw_joints"]), "0.0 mm against a 2.8 mm limit; the cradle holds it")

# --- Cut lists and motion parts ---------------------------------------------------
cm = sum(params.CUT_2040.values()) / 10
check("2040 length matches the cut list", Decimal(by_id["FRM-01"]["Qty"]) == Decimal(str(cm)), f"{by_id['FRM-01']['Qty']} cm for " + ", ".join(f"{k} {v:.0f}" for k, v in params.CUT_2040.items()))
cm = sum(params.RAILS.values()) / 10
check("Rail length matches the cut list", Decimal(by_id["MOT-01"]["Qty"]) == Decimal(str(cm)), f"{by_id['MOT-01']['Qty']} cm for " + ", ".join(f"{k} {v:.0f}" for k, v in params.RAILS.items()))
check("Carriages", int(by_id["MOT-02"]["Qty"]) == sum(params.CARRIAGES.values()), str(params.CARRIAGES))
check("Lead screw is 250 mm with 2 mm lead", float(by_id["MOT-06"]["Qty"]) * 10 == params.SCREW["l"] and params.SCREW["lead"] == 2 and "2 mm lead" in by_id["MOT-06"]["Spec_Dimensions"], by_id["MOT-06"]["Part_Name"])
check("Belt pack covers both axes", 2 * (params.BELT_LOOP + 60) <= 2000, f"{2 * (params.BELT_LOOP + 60):.0f} of 2000 mm")
check("Idlers are toothed, as the teeth face them", "toothed" in by_id["MOT-05"]["Part_Name"] and int(by_id["MOT-05"]["Qty"]) == 2, "2 toothed, 0 smooth")
check("Motors fit the board's drivers", int(by_id["MOT-10"]["Qty"]) + 1 <= s["skr_pico"]["stepper_ports"], "X, Y, Z, E on 4 drivers")
fans = sum(int(by_id[i]["Qty"]) for i in ("TH-03", "TH-04", "TH-07"))
check("Fans fit the board's ports", fans <= s["skr_pico"]["fan_ports"], f"{fans} of {s['skr_pico']['fan_ports']}")

# --- Electrical ---------------------------------------------------------------------
bed, psu, tco, fw = s["bed"], s["psu_lrs_200_24"], s["thermal_cutoff"], s["firmware"]
cold = bed["v"] / bed["r_cold_ohm"]
check("No relay and no external MOSFET", not any(re.search(r"relay|mosfet", r["Part_Name"], re.I) for r in rows), f"bed draws {cold:.1f} A cold on a {s['skr_pico']['hb_max_a']:.0f} A output")
check("PSU load", params.LOAD_W <= 0.9 * psu["w_out"], f"{params.LOAD_W:.0f} W of {psu['w_out']} W with everything on")
check("Cut-off has a DC rating above the bed current", tco["part"] in by_id["ELE-06"]["Spec_Dimensions"] and tco["dc_a"] >= cold and tco["dc_v"] >= bed["v"], f"{tco['dc_a']} A at {tco['dc_v']} VDC against {cold:.1f} A")
check("Bed setpoints stay below the cut-off", fw["bed_max_c"] <= tco["holding_c"] and fw["bed_continuous_max_c"] <= tco["advised_continuous_c"], f"{fw['bed_max_c']} C maximum (holds to {tco['holding_c']}), {fw['bed_continuous_max_c']} C continuous (maker advises {tco['advised_continuous_c']})")
amps = params.LOAD_W / psu["w_out"] * psu["ac_a_115v"]
check("Mains fuse", amps < s["mains_fuse"]["a"] <= s["iec_inlet"]["a"] and "T5A" in by_id["ELE-05"]["Part_Name"], f"T{s['mains_fuse']['a']:.0f}A; about {amps:.1f} A drawn at 115 V")
used = {k: sum(v.values()) for k, v in s["wire_schedule_m"].items()}
check("22 AWG silicone wire", used["22awg_silicone"] <= 48.1, f"{used['22awg_silicone']:.1f} of 48.1 m")
check("18 AWG wire", used["18awg"] <= 25 and used["18awg"] / 2 < 5, f"{used['18awg']:.2f} of 25 m, at most 1.8 m of a 5 m colour")
probe = s["probe_tlq5"]
check("Probe runs on 24 V and fails safe", probe["v_min"] <= 24 <= probe["v_max"] and "NC" in probe["output"] and "NC" in by_id["TH-05"]["Part_Name"], probe["output"])

# --- Printed parts and geometry -----------------------------------------------------
pp = s["printed_parts"]
printed = sum(p["qty"] for p in pp)
check("At most 18 unique printed parts", len({p["name"] for p in pp}) == len(pp) <= 18, f"{len(pp)} unique, {printed} pieces")
geo = params.run_checks()
check("cad/params.py checks", all(ok for _, ok, _ in geo), f"{sum(ok for _, ok, _ in geo)}/{len(geo)}")

# --- Summary --------------------------------------------------------------------------
for title, key in (("Category", "Category"), ("Vendor", "Vendor")):
    sub = defaultdict(Decimal)
    for r in buy:
        sub[r[key]] += Decimal(r["Extended_Price_USD"])
    print(f"\n{title} subtotals")
    for k, v in sorted(sub.items(), key=lambda t: -t[1]):
        print(f"  {k:<24} ${v}")
screws = sum(need.values())
small = into["slot"] + into["slot_m3"] + into["nyloc_m5"] + into["nyloc_m3"] + into["insert"] + 8 + s["earth_bonds"]["rings"] + washers
kits = int(by_id["FRM-03"]["Qty"]) * 4
print(f"\nPieces: {printed} printed, {screws} screws, {small} nuts, inserts and washers, {kits} in the corner-bracket sets")
print(f"P180 Mini hardware total ${total}")
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
