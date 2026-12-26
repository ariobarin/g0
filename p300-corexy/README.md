# P300 Pro

**A 300 × 300 × 300 mm open-source CoreXY 3D printer — full parametric CadQuery CAD, BOM, FEA, code-generated wiring schematics, Klipper firmware, and slicer.**

![P300 Pro](docs/images/full_iso_front_right.webp)

**Status:** Software-verified virtual prototype (not yet physically built or powered).

**Full 3D CAD assembly:** [P300_CoreXY_Full_Assembly.step](https://github.com/ariobarin/p-series/releases/download/v1.0/P300_CoreXY_Full_Assembly.step) opens directly in FreeCAD, Fusion, or SolidWorks with nested subassemblies, fasteners, and earth points intact.

## Start Here

| Task | Resource |
|---|---|
| Build the machine | [Assembly manual](docs/ASSEMBLY_MANUAL.md) |
| Compare build tiers | [Budget options](bom/BUDGET_OPTIONS.md) |
| Source components | [BOM.csv](bom/BOM.csv) · [BOM report](bom/BOM_REPORT.md) |
| Inspect full 3D assembly | [Full assembly STEP](https://github.com/ariobarin/p-series/releases/download/v1.0/P300_CoreXY_Full_Assembly.step) |
| Print parts | [58 STL files](cad/exports/stl) · [Print settings & quantities](docs/ASSEMBLY_MANUAL.md#section-1-3d-printing-guide) |
| Wire & ground mains | [Wiring guide](electronics/WIRING_AND_ELECTRONICS.md) · [Wiring diagram](electronics/wiring_diagram.png) |
| Configure Klipper | [printer.cfg](software/firmware/printer.cfg) · [macros.cfg](software/firmware/macros.cfg) |
| Slice & simulate | [Software guide](software/README.md) |

## Specifications

| Parameter | Specification |
|---|---|
| Build volume | 300 × 300 × 300 mm |
| Frame | 460 × 480 × 440 mm, 2020 T-slot aluminum — square saw cuts only, zero milling |
| XY kinematics | CoreXY, stacked 6 mm GT2 belts (`Z = 456 / 446 mm`), 3 × MGN12H rails (400 / 400 / 350 mm), 359 mm X beam |
| Z stage | 3 × TR8×2 self-locking leadscrews (free top ends, ±1.10 mm floating nuts), single motor + 1310 mm closed belt |
| Toolhead | Open-bay HGX-Lite direct drive (9.576:1), LDO NEMA 14, TZ-V6 60 W hotend (290 °C max) |
| Heated bed | 310 × 310 × 3 mm, 24 V, 220 W, textured PEI on 120 °C magnetic base |
| Homing & probing | Klicky magnetic probe (NC gold-contact Omron D2F-01L) on Z; sensorless X/Y |
| Firmware limits | 300 mm/s · 4,300 mm/s² (calculated) |
| Electronics | BTT SKR Pico v1.0, Mean Well LRS-350-24, 25 A bed MOSFET, 115 °C thermal disc + 40 A cut-off relay |
| Peak power | 320 W |
| Spool mount | Side-mounted, diagonally braced for Ø200 × 68 mm Bambu Lab reusable spools (Ø55 mm bore) |

## Build Tiers

*Component costs recorded December 25–26, 2026, excluding shipping and tax.*

| Tier | Parts cost | Configuration | CAD included? |
|---|---:|---|---|
| **P300 Pro** | **$787.09** | Full CoreXY with MGN12H rails, triple TR8×2 Z, HGX-Lite direct drive | Yes (complete) |
| **P300-Donor** | **$514.15** | Used Ender 3 Max donor adapted onto the Pro frame, rails, and Z stage | Partial (adapt donor head/bed) |
| **P300-Eco** | **$297.78** | V-slot wheels, TR8×8 screws, Bowden extruder, 240 °C hotend | Parts list only |

## Folder Structure

| Folder | Contents |
|---|---|
| [bom/](bom) | Parts lists, pricing, [component_specs.json](bom/component_specs.json), budget verifiers |
| [cad/](cad) | CadQuery source ([params.py](cad/params.py)), 58 STLs, assembly tree, mates; STEP on [v1.0 Release](https://github.com/ariobarin/p-series/releases/tag/v1.0) |
| [analysis/](analysis) | Orthotropic FEA, motion dynamics, thermal, and tolerance scripts ([ENGINEERING_ANALYSIS.md](analysis/ENGINEERING_ANALYSIS.md)) |
| [electronics/](electronics) | Wiring guide, code-generated diagram, [WIRE_SCHEDULE.csv](electronics/WIRE_SCHEDULE.csv) |
| [software/](software) | `p300_studio` slicer & simulator, Klipper configs, OrcaSlicer profile, test suite |
| [docs/](docs) | [Assembly manual](docs/ASSEMBLY_MANUAL.md), design audits, [ECO log](docs/REV3_ECO.md) |
| [lint/](lint) | Automated hardware linter (DFM, fasteners, electrical safety, CAD integrity) |

## Local Commands

Run from `p300-corexy/` with the repository root Python 3.12 virtual environment:

```powershell
$py = "..\.venv\Scripts\python.exe"
```

### Verify

```powershell
& $py bom\verify_bom.py              # Pro BOM, pricing, fasteners, firmware parity
& $py bom\verify_budget_300.py       # Eco BOM verification
& $py cad\verify_frame_z.py          # Frame & Z stage interference
& $py cad\verify_xy_toolhead.py      # Gantry & toolhead interference
& $py cad\assembly.py --verify       # Complete assembly verification
& $py -m pytest software\tests       # Slicer, simulator, and firmware tests
& $py lint_hardware.py               # Hardware linter (requires STEP in cad/exports/)
& $py docs\dfm_check.py --strict     # Strict FDM DFM across all 58 STLs
```

### Export CAD & Run Analysis

```powershell
& $py cad\assembly.py                # Export full STEP, STLs, renders, and verification
& $py analysis\fea_structural.py     # Structural FEA (~6 min; run before other analyses)
& $py analysis\motion_dynamics.py
& $py analysis\thermal_power.py
& $py analysis\tolerance_stackup.py
```

### Slice & Simulate

```powershell
cd software
$py = "..\..\.venv\Scripts\python.exe"
& $py -m p300_studio.cli slice part.stl --preview
& $py -m p300_studio.cli analyze part.gcode
& $py -m p300_studio.cli simulate part.gcode
& $py -m p300_studio.cli send part.gcode --moonraker http://PRINTER:7125
```

For OrcaSlicer, import [orca_p300_profile.json](software/firmware/orca_p300_profile.json).

## Safety & Build Notes

- **Mains wiring:** Set the Mean Well LRS-350-24 selector to 115 V or 230 V before power-on. Wire the inlet rocker switch in series with Live via the 18 AWG link documented in the [wiring guide](electronics/WIRING_AND_ELECTRONICS.md), install the T10A slow-blow fuse, bond all 12 earth jumpers to scraped bare aluminum (`< 0.1 Ω` to every extrusion), and fit the V-0 terminal cover before energizing.
- **Leadscrews & lubrication:** Use `TR8×2` screws with NLGI #2 lithium grease so the bed self-locks unpowered. Never substitute `TR8×8` or low-friction PTFE spray.
- **Tensioner shaft bolt:** Tighten the front M5×40 idler shaft nut fully and print load-bearing brackets solid as specified — the clamped bolt acts as a structural strut.
- **Hardware thermal cut-off:** The 115 °C bimetallic disc breaks the `0.1 A` coil loop of a 40 A DC-rated relay in series with the bed supply, stopping thermal runaway even if the bed MOSFET shorts closed.
- **Input shaper & material checks:** Measure real resonance with an ADXL345 before running at 4,300 mm/s², complete the [caliper QC gate](docs/ASSEMBLY_MANUAL.md#caliper-qc-gate) before printing, and review the margin summary in [ENGINEERING_ANALYSIS.md](analysis/ENGINEERING_ANALYSIS.md#verdict).
