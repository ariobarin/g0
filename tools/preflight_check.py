"""Shift-left preflight gate for the G0 repository.

Catches firmware safety regressions, wiring/BOM contradictions, stale retired brand
URLs, and broken OrcaSlicer metadata before code is committed or pushed.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ERRORS: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        ERRORS.append(msg)


def main() -> int:
    # 1. Klipper firmware safety & state invariants (caught on Raspberry Pi 5 audit)
    p300_macros = (ROOT / "p300-corexy/software/firmware/macros.cfg").read_text(encoding="utf-8")
    p180_macros = (ROOT / "p180-mini/software/firmware/macros.cfg").read_text(encoding="utf-8")
    p300_cfg = (ROOT / "p300-corexy/software/firmware/printer.cfg").read_text(encoding="utf-8")
    p180_cfg = (ROOT / "p180-mini/software/firmware/printer.cfg").read_text(encoding="utf-8")

    check("SET_SKEW CLEAR=1" in p180_macros, "G0-180 macros.cfg must clear skew before homing/probing and at print end")
    check("BED_MESH_PROFILE LOAD=default" in p180_macros, "G0-180 PRINT_START MESH=0 must load saved default mesh")
    check("BED_MESH_PROFILE LOAD=default" in p300_macros, "G0-300 PRINT_START MESH=0 must load saved default mesh")
    check(
        re.search(r"KLICKY_DOCK[\s\S]{0,120}G1 Z10 F600[\s\S]{0,40}\{%\s*endif\s*%\}", p300_macros) is not None,
        "G0-300 _HOME_Z must only lower to Z10 inside the non-hold (probe docked) branch",
    )
    check("mainsail.cfg" in p300_cfg and "mainsail.cfg" in p180_cfg, "Both printer.cfg files must warn against duplicate mainsail.cfg includes")
    check(
        re.search(r"on_error_gcode:[\s\S]{0,60}M107", p300_cfg) is not None
        and re.search(r"on_error_gcode:[\s\S]{0,60}M107", p180_cfg) is not None,
        "Both printer.cfg [virtual_sdcard] on_error_gcode blocks must turn off part fan (M107)",
    )

    # 2. OrcaSlicer profile checks
    for rel, max_bed in [
        ("p300-corexy/software/firmware/orca_p300_profile.json", "105 C"),
        ("p180-mini/software/firmware/orca_p180_profile.json", None),
    ]:
        data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        check("TOTAL_LAYER=[total_layer_count]" in data.get("machine_start_gcode", ""), f"{rel}: missing TOTAL_LAYER in machine_start_gcode")
        if max_bed:
            check(max_bed not in data.get("printer_notes", ""), f"{rel}: printer_notes must not claim {max_bed}")

    # 3. Cross-printer electrical consistency (W14 doubled 22 AWG hotend leads)
    with (ROOT / "p180-mini/electronics/WIRE_SCHEDULE.csv").open(encoding="utf-8") as f:
        rows = {r["Wire_ID"]: r for r in csv.DictReader(f)}
    check(int(rows["W14"]["Conductors"]) >= 4, "G0-180 W14 60 W hotend must use 4 conductors (two 22 AWG per pole)")

    # 4. BOM_REPORT.md fastener parity with BOM.csv
    bom_rep = (ROOT / "p300-corexy/bom/BOM_REPORT.md").read_text(encoding="utf-8")
    check("rear extruder screws 2 | M3x8 button head | 14" in bom_rep, "G0-300 BOM_REPORT.md must list rear extruder screws under M3x8 button head (14)")
    check("about $18 of filament" not in bom_rep, "G0-300 BOM_REPORT.md still has stale $18 filament estimate")

    # 5. Stale retired URLs across top-level and manual docs
    for rel in [
        "README.md",
        "p300-corexy/README.md",
        "p180-mini/README.md",
        "p300-corexy/docs/ASSEMBLY_MANUAL.md",
        "p180-mini/docs/ASSEMBLY_MANUAL.md",
    ]:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        check("pseries.ariobarin.com" not in txt, f"{rel}: stale pseries.ariobarin.com URL")
        check("github.com/ariobarin/p-series" not in txt, f"{rel}: stale github.com/ariobarin/p-series URL")

    if ERRORS:
        print(f"PREFLIGHT FAILED ({len(ERRORS)} issue(s)):")
        for e in ERRORS:
            print(f"  - {e}")
        return 1
    print("PREFLIGHT PASS: all firmware, wiring, BOM, slicer, and link gates green.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
