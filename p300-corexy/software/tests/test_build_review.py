"""Cheap cross-artifact checks. The separate hardware lint command gates fabrication."""

import csv
import json
import math
from pathlib import Path

from test_firmware import load

ROOT = Path(__file__).resolve().parents[2]
WIRED = ROOT / "cad" / "exports" / "wired"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def records(path, key):
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == len({r[key] for r in rows})
    return {r[key]: r for r in rows}


def test_front_shaft_seating_and_published_belt_path():
    # Keep the STEP assemblies and offline explorer in the same unloaded pose.
    meshes = read(WIRED / "motion.json")["replacements"]
    for side in ("left", "right"):
        name = f"front_shaft_nut_{side}"
        for folder in (WIRED.parent, WIRED):
            box = read(folder / "mates_and_joints.json")["parts"][name]["bbox_mm"]
            assert [corner[2] for corner in box] == [432.2, 437.2]
        zs = meshes[name]["xyz"][2::3]
        assert math.isclose(min(zs), 432.2, abs_tol=.001)
        assert math.isclose(max(zs), 437.2, abs_tol=.001)
    checks = read(WIRED.parent / "xy_toolhead_verification.json")["checks"]
    path = next(c for c in checks if c["name"] == "belt length constant over travel")
    assert path["pass"]
    manual = (ROOT / "docs/ASSEMBLY_MANUAL.md").read_text(encoding="utf-8")
    assert path["detail"].split(" mm per belt")[0] + " mm per loop" in manual
    stops = {float(c["name"].split()[2]) for c in checks if c["name"].startswith("tensioner slide ") and c["pass"]}
    assert len(stops) == 2
    assert f"Total travel is {max(stops) - min(stops):.1f} mm" in manual


def test_power_and_relay_terminals():
    wires = {w["name"]: w["points"] for w in read(WIRED / "motion.json")["wires"]}
    assert wires["W06_red"][-1] == [127.5, 84.5, 51]
    assert wires["W06_black"][-1] == [127.5, 89.5, 51]
    assert wires["W23_coil_86"][0] == [103, 30.8, 60]
    assert wires["W23_coil_85"][0] == [74.5, 30.8, 45]
    assert wires["W23_coil_86"][-1] != wires["W23_coil_85"][-1]
    assert len([k for k in wires if k.startswith("W05_bond_")]) == 12


def test_mains_tube_overlaps_both_inner_faces():
    spec = read(ROOT / "bom/component_specs.json")["mains_sleeve"]
    sleeve = next(w for w in read(WIRED / "motion.json")["wires"] if w["name"] == "W01b_W02_mains_sleeve")
    p = sleeve["points"]
    inside = p[0][0] - (-152 + 2.6), (144 - 2.4) - p[-1][1]
    assert min(inside) >= spec["min_inside_each_cover_mm"] >= 10
    length = sum(math.dist(a, b) for a, b in zip(p, p[1:]))
    assert length <= spec["length_mm"]
    assert length - sum(inside) <= spec["open_run_mm"]
    assert sleeve["diameter"] <= spec["max_od_mm"]


def test_wired_blank_lengths_and_stock():
    original = records(ROOT / "electronics/WIRE_SCHEDULE.csv", "Wire_ID")
    blanks = records(WIRED / "cut_plan.csv", "ID")
    review = records(WIRED / "route_review.csv", "ID")
    assert set(original) == set(review) == {tag.split("_")[0] for tag in blanks}
    assert len(blanks) == len(original) + 11
    for tag, row in blanks.items():
        key = tag.split("_")[0]
        cut = int(row["Blank_each_mm"])
        assert cut >= int(original[key]["Cut_Length_mm"])
        assert cut >= float(row["Path_mm"]) + 60
        if key != "W05":
            assert abs(float(row["Path_mm"]) - float(review[key]["Model_longest_mm"])) <= .051
    mm = {k: int(r["Blank_each_mm"]) for k, r in blanks.items()}
    assert sum(v for k, v in mm.items() if k.startswith(("W03", "W04", "W05"))) <= 3000
    assert (mm["W06"] + mm["W07"] + mm["W09"]) * 1.05 <= 3048
    assert sum(mm[k] * int(r["Conductors"]) for k, r in blanks.items() if r["Gauge"] == "22 AWG") <= 6 * 8016


def test_bed_wait_precedes_nozzle_demand():
    macro = load("macros.cfg")["gcode_macro PRINT_START"]["gcode"]
    assert macro.index("_KLICKY_CHECK") < macro.index("M104 S0") < macro.index("M140 S")
    assert macro.index("M140 S") < macro.index("M190 S") < macro.index("M104 S150")
    power = read(ROOT / "analysis/results/metrics.json")["thermal_power"]["electrical"]
    assert math.isclose(power["cold_all_on_if_hot_rating_w"],
                        24 * power["cold_current_if_220w_is_hot_rating_a"] + 100, abs_tol=.15)


def test_docked_harness_reports_present():
    nominal = read(WIRED / "wiring_verification.json")
    travel = read(WIRED / "rigid_travel.json")
    flex = read(WIRED / "flex_travel.json")
    assert nominal["pairs_tested"] and not nominal["invalid"] and not nominal["clashes"]
    assert travel["relative_pairs"] and not any(travel[k] for k in ("overlaps", "carrier_envelope", "belt_and_loom_envelopes"))
    assert not flex["hits"] and flex["xy"] == 301 * 312 and flex["z"] == 301
    assert flex["minTubeRadius"] >= 40 and flex["maxTubeStep"] < 3
