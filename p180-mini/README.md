# P180 Mini

**A 180 × 180 × 180 mm open-source Klipper 3D printer built from four square-cut 2040 aluminum extrusions, four linear carriages, and 16 printed parts — $321 in components.**

![P180 Mini](docs/images/p180_iso_front_right.webp)

**Status:** Software-verified virtual prototype (not yet physically built or powered).

## Overview

| Parameter | **P180 Mini** | **P300 Pro** |
|---|---|---|
| Build volume | 180 × 180 × 180 mm | 300 × 300 × 300 mm |
| Frame | Four 2040 aluminum bars (zero milling) | Enclosed-ready 2020 CoreXY cube |
| Printed parts | 16 designs | 58 designs |
| Component BOM | **$320.94** ($338.19 with Pi Zero 2 W) | $787.09 |
| Speed / acceleration | 300 mm/s · 3,300 mm/s² (calculated) | 300 mm/s · 4,300 mm/s² (calculated) |
| Hotend / bed | 285 °C / 100 °C (90 °C sustained) | 290 °C / 100 °C |
| Z axis | Single TR8×2 self-locking leadscrew + soft top stop | 3 × TR8×2 belted leadscrews |
| Electronics | BTT SKR Pico v1.0, wrap-around PSU cradles (0 case screws), DC-rated 5 A bed cut-off | SKR Pico v1.0, LRS-350-24, 25 A MOSFET + 40 A relay |
| Firmware | Open Klipper | Open Klipper |

*Pricing recorded December 25–26, 2026, excluding shipping, tax, and filament.*

## Start Here

| Task | Resource |
|---|---|
| Build the machine | [Assembly manual](docs/ASSEMBLY_MANUAL.md) |
| Source components | [BOM.csv](bom/BOM.csv) · [BOM report](bom/BOM_REPORT.md) |
| Print parts | [16 STL files](cad/exports/stl) · [Print settings](docs/ASSEMBLY_MANUAL.md#step-1-print-the-parts) |
| Wire & ground mains | [Wiring guide](electronics/WIRING_AND_ELECTRONICS.md) · [Wiring diagram](electronics/wiring_diagram.png) · [Wire schedule](electronics/WIRE_SCHEDULE.csv) |
| Configure Klipper | [printer.cfg](software/firmware/printer.cfg) · [macros.cfg](software/firmware/macros.cfg) |
| Slice | [OrcaSlicer profile](software/firmware/orca_p180_profile.json) · [p180_slice.py](software/p180_slice.py) |
| Architecture & analysis | [ARCHITECTURE.md](ARCHITECTURE.md) · [ENGINEERING_ANALYSIS.md](analysis/ENGINEERING_ANALYSIS.md) |

## Key Engineering & Safety Notes

- **Mains wiring:** Verify all five earth bonds (`< 0.1 Ω` to scraped bare aluminum) and trial-fit insulated spade terminals inside `mains_cover` **unplugged** before powering on.
- **Measure HGX-Lite mounting holes first:** Vendors do not publish consistent hole patterns for clone HGX-Lite housings; measure yours before printing `toolhead_plate`.
- **Verify `TR8×2` leadscrew pitch:** Ten full turns must advance the nut exactly `20 mm` so the X arm holds position unpowered.
- **Never omit `z_top_cap`:** Klipper drops Z current to `0.35 A` during unhomed lift so the carriage stalls cleanly against `z_top_cap` with `1.0 mm` of rail margin remaining.
- **Cantilever dynamics:** Calculated nozzle droop across X is `0.046 mm` (compensated by bed mesh); bed resonance sits near `34 Hz` (firmware acceleration capped at `3,300 mm/s²`), and cantilever arm sway near `14 Hz` may show light ringing on tall parts.
- **Thermal cut-off:** The 117 °C one-shot DC-rated Microtemp cut-off protects against runaway under an insulated/covered bed; in open air, a stuck heater may stabilize below trip temperature — never operate unattended.

## Verify Locally

Run from the repository root (`verify_p180.py` requires `P180_Mini_Full_Assembly.step` in `p180-mini/cad/exports/`, exported via `cad/assembly.py --all` or downloaded from the [v1.0 Release](https://github.com/ariobarin/p-series/releases/tag/v1.0)):

```bash
.venv/Scripts/python.exe p180-mini/cad/verify_p180.py
.venv/Scripts/python.exe p180-mini/bom/verify_bom.py
.venv/Scripts/python.exe p180-mini/analysis/fea_p180.py
.venv/Scripts/python.exe p180-mini/electronics/generate_wiring_diagram.py
.venv/Scripts/python.exe -m pytest -W error p180-mini/software/tests
```
