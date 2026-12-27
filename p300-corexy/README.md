# G0-300

**A 300 × 300 × 300 mm open-source CoreXY 3D printer with full parametric CadQuery CAD, BOM, FEA, code-generated wiring schematics, Klipper firmware, and slicer.**

![G0-300](docs/images/full_iso_front_right.webp)

**Status:** Software-verified virtual prototype (not yet physically built or powered).

**Full 3D CAD assembly:** [P300_CoreXY_Full_Assembly.step](https://github.com/ariobarin/g0/releases/download/v1.0/P300_CoreXY_Full_Assembly.step) opens directly in FreeCAD, Fusion, or SolidWorks with nested subassemblies, fasteners, and earth points intact.

## Start Here

| Task | Resource |
|---|---|
| Build the machine | [Assembly manual](docs/ASSEMBLY_MANUAL.md) |
| Compare build tiers | [Budget options](bom/BUDGET_OPTIONS.md) |
| Source components | [BOM.csv](bom/BOM.csv) · [BOM report](bom/BOM_REPORT.md) |
| Inspect full 3D assembly | [Full assembly STEP](https://github.com/ariobarin/g0/releases/download/v1.0/P300_CoreXY_Full_Assembly.step) |
| Print parts | [58 STL files](cad/exports/stl) · [Print settings & quantities](docs/ASSEMBLY_MANUAL.md#section-1-3d-printing-guide) |
| Wire & ground mains | [Wiring guide](electronics/WIRING_AND_ELECTRONICS.md) · [Wiring diagram](electronics/wiring_diagram.png) |
| Configure Klipper | [printer.cfg](software/firmware/printer.cfg) · [macros.cfg](software/firmware/macros.cfg) |
| Slice & simulate | [Software guide](software/README.md) |

## Wired assembly and motion preview

![Local Studio explorer with the wired G0-300](docs/images/wired_explorer.webp)

From `p300-corexy/`, activate the repository Python environment. Build the explorer from the checked-in geometry with the first command below. It caches the public [Studio](https://g0.ariobarin.com/studio/#p300/explorer) viewer, five mechanical GLBs and fonts on first use. The second command runs the flex checks with Node.js 20 or newer.

```bash
python software/explorer/build_explorer.py
node software/explorer/travel.mjs cad/exports/wired/flex_travel.json
```

Open `cad/exports/wired/P300_Explorer.html` in a WebGL 2 browser. It runs offline. Part cards and release downloads link back to Studio.

- Drag the head in XY, the beam in Y or the bed in Z. Drag the frame to orbit. Click a part to inspect it. The sliders use 0–300 mm print coordinates, so increasing Z lowers the bed. **Reset position** returns to X 150, Y 150, Z 60.
- **Run travel** visits the four corners and cycles the lift using speed and acceleration limits from [printer.cfg](software/firmware/printer.cfg). Manual dragging follows the pointer directly. The beam, clamps, carriages, idlers, belts, motor shafts, three TR8x2 screws, bed hardware and wiring move together. The probe stays docked.
- The normal view shows black braided sleeves, ribbed boots and a vented, two-piece electronics cover. **Lift covers** exposes the bay at the current pose. **Trace wiring** removes the covers, fades the hardware and colour-codes the circuits. Click **Toolhead sleeve**, **Bed carrier** or **Electronics bay** for close-ups. Exploding the machine disables motion. Hiding a subsystem hides the harness.

### CAD and clearance checks

Run `python cad/assembly.py --wired` to regenerate the STEP file, reports, explorer geometry and four renders. Use `--wired --verify`, `--wired --export` or `--wired --render` for one stage. Rebuild the HTML after exporting. The standard assembly, release STLs, BOM and [wire schedule](electronics/WIRE_SCHEDULE.csv) stay unchanged.

Expand **08_Wiring** in `cad/exports/wired/P300_CoreXY_Wired_Assembly.step`. The [assembly tree](cad/exports/wired/ASSEMBLY_TREE.md) includes 61 lead or sleeve solids, 24 carrier links, 11 supports, three boots, two covers and a trim strip. The wired variant has three lead passages through the toolhead backplate to clear the left joint. The explorer uses that backplate and the local wiring geometry over the release GLBs. Other local mechanical changes require updated GLBs.

![Nominal wiring routes](docs/images/wired_routes.webp)

| Check | What the model tests |
|---|---|
| [Nominal CAD](cad/exports/wired/wiring_verification.json) | Solid validity and intersections involving wiring at X 150, Y 150, Z 60. The overlap threshold is 0.02 mm³. |
| [Travel envelopes](cad/exports/wired/rigid_travel.json) | Relative translations on the 1 mm command grid, using shape distance to skip separated ranges. The rolling carrier, moving belt runs and loom use additional bounds. |
| [Flexible paths](cad/exports/wired/flex_travel.json) | The explorer's [path functions](software/explorer/flex.mjs) at 90,601 integer XY positions and 301 lift heights. Tests cover anchors, length, head sleeve to PTFE clearance, crown height, carrier limits and adjacent link separation. |

The 570 mm head sleeve leaves the tie with a 32 mm bend and passes over a 48 mm crown. The 670 mm reverse Bowden uses a continuous cubic approximation in the explorer. The bed sleeve rolls around a 35 mm radius with about 295 mm of moving length. The tests separate XY and Z using their motion envelopes. They do not test every solid pair at every fractional pose or simulate cable stiffness, gravity, vibration, fatigue or heat.

**Before building**, review [route lengths](cad/exports/wired/route_review.csv). W05 (longest jumper), W09, W10 and W22 exceed the scheduled lengths before slack. The extra 60 mm column is a planning allowance rounded up to 10 mm. Measure actual routing and terminations before cutting. Colours in the routing view identify bundles. Braid is a surface finish within the modelled cable diameters. Simplified endpoints show exits and the USB stops at the frame. The backplate, supports, boots, covers and carrier are concepts. The cover vents and rear openings have not been tested for cooling or electrical protection. Retention, material strength, actual cable fill, bend limits, strain relief and electrical safety still need physical verification.

## Specifications

| Parameter | Specification |
|---|---|
| Build volume | 300 × 300 × 300 mm |
| Frame | 460 × 480 × 440 mm, 2020 T-slot aluminum (square saw cuts only, zero milling) |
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
| **G0-300** | **$787.09** | Full CoreXY with MGN12H rails, triple TR8×2 Z, HGX-Lite direct drive | Yes (complete) |
| **G0-300 Donor** | **$514.15** | Used Ender 3 Max donor adapted onto the G0-300 frame, rails, and Z stage | Partial (adapt donor head/bed) |
| **G0-300 Eco** | **$297.78** | V-slot wheels, TR8×8 screws, Bowden extruder, 240 °C hotend | Parts list only |

## Folder Structure

| Folder | Contents |
|---|---|
| [bom/](bom) | Parts lists, pricing, [component_specs.json](bom/component_specs.json), budget verifiers |
| [cad/](cad) | CadQuery source ([params.py](cad/params.py)), 58 STLs, assembly tree, mates; STEP on [v1.0 Release](https://github.com/ariobarin/g0/releases/tag/v1.0) |
| [analysis/](analysis) | Orthotropic FEA, motion dynamics, thermal, and tolerance scripts ([ENGINEERING_ANALYSIS.md](analysis/ENGINEERING_ANALYSIS.md)) |
| [electronics/](electronics) | Wiring guide, code-generated diagram, [WIRE_SCHEDULE.csv](electronics/WIRE_SCHEDULE.csv) |
| [software/](software) | `p300_studio` slicer & simulator, Klipper configs, OrcaSlicer profile, test suite |
| [docs/](docs) | [Assembly manual](docs/ASSEMBLY_MANUAL.md), design audits, [ECO log](docs/REV3_ECO.md) |
| [lint/](lint) | Automated hardware linter (DFM, fasteners, electrical safety, CAD integrity) |

## Local Commands

Run from `p300-corexy/` with the repository root Python 3.12 virtual environment activated:

### Verify

```bash
python bom/verify_bom.py              # G0-300 BOM, pricing, fasteners, firmware parity
python bom/verify_budget_300.py       # Eco BOM verification
python cad/verify_frame_z.py          # Frame & Z stage interference
python cad/verify_xy_toolhead.py      # Gantry & toolhead interference
python cad/assembly.py --verify       # Complete assembly verification
python -m pytest software/tests       # Slicer, simulator, and firmware tests
python lint_hardware.py               # Hardware linter (requires STEP in cad/exports/)
python docs/dfm_check.py --strict     # Strict FDM DFM across all 58 STLs
```

### Export CAD & Run Analysis

```bash
python cad/assembly.py                # Export full STEP, STLs, renders, and verification
python analysis/fea_structural.py     # Structural FEA (~6 min; run before other analyses)
python analysis/motion_dynamics.py
python analysis/thermal_power.py
python analysis/tolerance_stackup.py
```

### Slice & Simulate

```bash
cd software
python -m p300_studio.cli slice part.stl --preview
python -m p300_studio.cli analyze part.gcode
python -m p300_studio.cli simulate part.gcode
python -m p300_studio.cli send part.gcode --moonraker http://PRINTER:7125
```

For OrcaSlicer, import [orca_p300_profile.json](software/firmware/orca_p300_profile.json).

## Safety & Build Notes

- **Mains wiring:** Set the Mean Well LRS-350-24 selector to 115 V or 230 V before power-on. Wire the inlet rocker switch in series with Live via the 18 AWG link documented in the [wiring guide](electronics/WIRING_AND_ELECTRONICS.md), install the T10A slow-blow fuse, bond all 12 earth jumpers to scraped bare aluminum (`< 0.1 Ω` to every extrusion), and fit the V-0 terminal cover before energizing.
- **Leadscrews & lubrication:** Use `TR8×2` screws with NLGI #2 lithium grease so the bed self-locks unpowered. Never substitute `TR8×8` or low-friction PTFE spray.
- **Tensioner shaft bolt:** Tighten the front M5×40 idler shaft nut fully and print load-bearing brackets solid as specified, since the clamped bolt acts as a structural strut.
- **Hardware thermal cut-off:** The 115 °C bimetallic disc breaks the `0.1 A` coil loop of a 40 A DC-rated relay in series with the bed supply, stopping thermal runaway even if the bed MOSFET shorts closed.
- **Input shaper & material checks:** Measure real resonance with an ADXL345 before running at 4,300 mm/s², complete the [caliper QC gate](docs/ASSEMBLY_MANUAL.md#caliper-qc-gate) before printing, and review the margin summary in [ENGINEERING_ANALYSIS.md](analysis/ENGINEERING_ANALYSIS.md#verdict).
