# P300 CoreXY requirements traceability matrix

**6 of 12 requirements pass, 0 fail, 6 pending.** Checks: 39 pass, 0 fail, 20 pending.

Generated 2026-12-26T13:29:28+00:00 by `verify/traceability_matrix.py`. Do not edit. Run `python verify/verify_all.py` to refresh it.

PENDING means the evidence is missing or older than the files it describes. Its last value is shown but not trusted.

| Requirement | Status | Pass | Fail | Pending |
|---|---|---:|---:|---:|
| **REQ-01** 300 x 300 x 300 mm print volume, no interference in 12 machine poses | **PENDING** | 2 | 0 | 4 |
| **REQ-02** Bambu Lab reusable spool, 200 x 68 mm, first sway mode at 20 Hz or more | **PENDING** | 2 | 0 | 2 |
| **REQ-03** Z axis locks itself when power is lost | **PENDING** | 2 | 0 | 2 |
| **REQ-04** Mains touch safety, bare-metal earth, 115 C bed cut-off, external 25 A MOSFET | **PENDING** | 5 | 0 | 1 |
| **REQ-05** No milling and no abrasive cutting | **PASS** | 3 | 0 | 0 |
| **REQ-06** Every printed part prints without FAIL findings | **PASS** | 5 | 0 | 0 |
| **REQ-07** Printed parts hold their loads along and across layers, also over time | **PENDING** | 1 | 0 | 7 |
| **REQ-08** Screws never bottom out, and the BOM matches the model | **PASS** | 5 | 0 | 0 |
| **REQ-09** CoreXY belts keep their length and the filament tube never kinks | **PASS** | 4 | 0 | 0 |
| **REQ-10** Software works from STL to Klipper | **PASS** | 4 | 0 | 0 |
| **REQ-11** Honest budget: P300-Eco within $300, P300-Pro without estimated prices | **PASS** | 4 | 0 | 0 |
| **REQ-12** STEP files re-import cleanly, and web and video show the current design | **PENDING** | 2 | 0 | 4 |

## Evidence to refresh

`python verify/verify_all.py --full` runs all of these except the export, web and media builds.

| Run | Unblocks |
|---|---|
| `analysis/fea_structural.py` | REQ-02.mode, REQ-07.creep, REQ-07.as_printed, REQ-07.peak, REQ-07.yoke, REQ-07.fea_all, REQ-07.sensitive |
| `analysis/motion_dynamics.py` | REQ-03.backdrive, REQ-03.dry_lube |
| `analysis/thermal_power.py` | REQ-04.thermal |
| `analysis/tolerance_stackup.py` | REQ-07.fits |
| `cad/assembly.py --export` | REQ-12.subsystems |
| `cad/assembly.py --verify` | REQ-01.poses, REQ-01.assembly, REQ-02.clearance, REQ-12.reimport |
| `cad/verify_frame_z.py` | REQ-01.frame_z |
| `cad/verify_xy_toolhead.py` | REQ-01.xy_toolhead |
| `media/compose.py` | REQ-12.video_en, REQ-12.video_fa |

## Checks

### REQ-01: 300 x 300 x 300 mm print volume, no interference in 12 machine poses

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Print volume in the CAD, reachable by the firmware | PASS | CAD 300 x 300 x 300 mm, firmware travel 300 x 311 x 300 mm | 300 x 300 x 300 mm | design files |
| Exact solid overlap of every pair of parts | PENDING | cad/exports/full_assembly_verification.json: older than bom/component_specs.json. Last value: 12 poses, 4 of them bed corners, 0 clashes, 517 parts | 0 clashes in 12 poses, all pairs | `cad/exports/full_assembly_verification.json` |
| All other full-assembly checks | PENDING | cad/exports/full_assembly_verification.json: older than bom/component_specs.json. Last value: 19/19 pass | all | `cad/exports/full_assembly_verification.json` |
| Frame and Z stage over the full Z travel | PENDING | cad/exports/frame_z_verification.txt: older than bom/component_specs.json. Last value: RESULT: ALL CHECKS PASSED | no FAIL line | `cad/exports/frame_z_verification.txt` |
| Gantry and toolhead clearances | PENDING | cad/exports/xy_toolhead_verification.json: older than bom/component_specs.json. Last value: 112/112 pass | all | `cad/exports/xy_toolhead_verification.json` |
| Simulated tool path through all 8 corners | PASS | 2/2 gates pass | reached without G-code errors | `verify/results/kinematic_sim.json` |

### REQ-02: Bambu Lab reusable spool, 200 x 68 mm, first sway mode at 20 Hz or more

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Spool size and mandrel fit | PASS | spool 200 x 68 mm, bore 55 on a 38 x 76 mm mandrel | 200 x 68 mm, mandrel smaller than bore | design files |
| First frame mode with a full 1.25 kg spool | PENDING | analysis/results/metrics.json#fea_structural: older than bom/component_specs.json. Last value: 24.4 Hz | >= 20 Hz | `analysis/results/metrics.json#fea_structural` |
| Linter agrees on the sway mode | PASS | 1/1 pass | pass | `verify/results/live/lint_report.json` |
| Spool and holder to everything that moves | PENDING | cad/exports/full_assembly_verification.json: older than bom/component_specs.json. Last value: 5.25 mm: ptfe_guide_bracket x y_rail_right [nominal print centre] (need 5) | >= 5 mm | `cad/exports/full_assembly_verification.json` |

### REQ-03: Z axis locks itself when power is lost

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Critical friction of TR8x2, computed here from the thread | PASS | lead 2 mm in CAD, BOM data and firmware, critical friction 0.0878 | lead 2 mm everywhere, below 0.10 (greased brass on steel) | design files |
| Torque of the 3.5 kg bed on the dead motor at friction 0.10 | PENDING | analysis/results/metrics.json#motion_dynamics: older than bom/component_specs.json. Last value: -1.50 N.mm, margin 1.14 | <= 0 N.mm | `analysis/results/metrics.json#motion_dynamics` |
| Linter agrees on both | PASS | 2/2 pass | pass | `verify/results/live/lint_report.json` |
| Slippery grease (friction 0.08) lets the screw move | PENDING | analysis/results/metrics.json#motion_dynamics: older than bom/component_specs.json. Last value: 0.97 N.mm drives the motor, held by detent only (22 N.mm). Keep PTFE dry-lube off the screws | <= 0 N.mm | `analysis/results/metrics.json#motion_dynamics` |

### REQ-04: Mains touch safety, bare-metal earth, 115 C bed cut-off, external 25 A MOSFET

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Mains terminals and inlet tabs covered, barrier to 24 V | PASS | 6/6 pass | all P0 pass | `verify/results/live/lint_report.json` |
| Protective earth on bare metal with its own screws | PASS | 1/1 pass | all P0 pass | `verify/results/live/lint_report.json` |
| 115 C cut-off and 25 A MOSFET specified and bought | PASS | 115 C (ELE-08), 25 A module (ELE-07) for 9.2 A | 115 C, >= 25 A, both in the BOM | design files |
| Cut-off opens below the stuck-on bed temperature | PASS | 3/3 pass | all P0 pass | `verify/results/live/lint_report.json` |
| Bed, fuse, supply and wire loads | PENDING | analysis/results/metrics.json#thermal_power: older than bom/component_specs.json. Last value: 11/11 pass | all | `analysis/results/metrics.json#thermal_power` |
| Strain relief, board keep-outs and bed wire | PASS | 7/7 pass | all P0 pass | `verify/results/live/lint_report.json` |

### REQ-05: No milling and no abrasive cutting

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| X beam and X rail lengths | PASS | X beam 359 mm, X rail 350 mm, bought at length | 359 mm square cut, 350 mm stock rail | design files |
| X beam in the STEP file has plain ends, and rail as sold | PASS | 3/3 pass | pass | `verify/results/live/lint_report.json` |
| Screw holes in the heated bed | PASS | 4 holes of 4 mm, straight through | straight, no spot-face | design files |

### REQ-06: Every printed part prints without FAIL findings

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Slice-level check of every part (dfm_check.py --strict) | PASS | 58 parts: 24 PASS, 34 WARN, 0 FAIL | 0 FAIL | `docs/dfm_metrics.json` |
| Every exported STL was measured | PASS | 58 parts measured, 58 STL files | same files | `docs/dfm_metrics.json` |
| Watertight single bodies that fit the 256 mm plate | PASS | 58/58 watertight, fits: diagonal, square | all | `docs/dfm_metrics.json` |
| Manual load reviews match the current geometry | PASS | 0 out of date | 0 out of date | `docs/dfm_metrics.json` |
| Second method: linter printability rules | PASS | 252/252 pass | all P0 pass | `verify/results/live/lint_report.json` |

### REQ-07: Printed parts hold their loads along and across layers, also over time

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Sustained belt load, creep factor | PENDING | analysis/results/metrics.json#fea_structural: older than bom/component_specs.json. Last value: lowest 1.41 (idler_mount) of 7 parts | >= 1.35 | `analysis/results/metrics.json#fea_structural` |
| Creep factor at the infill the assembly manual specifies | PENDING | analysis/results/metrics.json#fea_structural: older than bom/component_specs.json. Last value: tensioner_block 1.51 (solid), idler_ear 1.79 (solid) | >= 1.35 | `analysis/results/metrics.json#fea_structural` |
| Peak load, 3D solid models | PENDING | analysis/results/metrics.json#fea_structural: older than bom/component_specs.json. Last value: lowest 3.40 (tensioner_block) of 6 parts, along and across layers | >= 3 | `analysis/results/metrics.json#fea_structural` |
| Bolted bearing cap of the bed yoke, 3D solid model | PENDING | analysis/results/metrics.json#fea_structural: older than bom/component_specs.json. Last value: bolt 6.8, insert 4.7, clamp, half relaxed 8.9, cap across layers 3.7 | >= 3 | `analysis/results/metrics.json#fea_structural` |
| All structural checks, recomputed from value and limit | PENDING | analysis/results/metrics.json#fea_structural: older than bom/component_specs.json. Last value: 27/27 pass | all | `analysis/results/metrics.json#fea_structural` |
| Tolerance stack-ups | PENDING | analysis/results/metrics.json#tolerance_stackup: older than bom/component_specs.json. Last value: 6/6 pass | all | `analysis/results/metrics.json#tolerance_stackup` |
| Linter: load direction against the real print direction | PASS | 28/28 pass | all P0 pass | `verify/results/live/lint_report.json` |
| Cases below the creep limit that the gates do not use | PENDING | analysis/results/metrics.json#fea_structural: older than bom/component_specs.json. Last value: tensioner with a loose shaft nut 0.77; yoke cap at full bolt preload, which relaxes 0.94 | >= 1.35 | `analysis/results/metrics.json#fea_structural` |

### REQ-08: Screws never bottom out, and the BOM matches the model

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Screw depth in PSU, carriages and motors | PASS | 8/8 pass | PSU 3.0, MGN12H 3.5, NEMA 17 4.5 mm | `verify/results/live/lint_report.json` |
| T-slot screws do not reach the slot floor | PASS | 53/53 pass | <= 5.8 mm in, >= 3.5 mm held | `verify/results/live/lint_report.json` |
| Real head, nut and pocket sizes in the model | PASS | 8/8 pass | all P0 pass | `verify/results/live/lint_report.json` |
| Every modelled screw length and count is on the BOM | PASS | 25/25 pass | all P0 pass | `verify/results/live/lint_report.json` |
| BOM self-check (verify_bom.py) | PASS | 46/46 checks passed | exit 0 | `verify/results/live/suite_bom.json` |

### REQ-09: CoreXY belts keep their length and the filament tube never kinks

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Length change of belts A and B over the bed | PASS | 4.5e-13 mm | < 1e-4 mm | `verify/results/kinematic_sim.json` |
| Klipper steppers, wiring and belts agree | PASS | matched | X+Y and X-Y on the right motors | `verify/results/kinematic_sim.json` |
| Tightest bend of the PTFE tube, CAD curve and elastic rod | PASS | 50.5 mm at X, Y [-150.0, -177.0] | >= 40 mm | `verify/results/kinematic_sim.json` |
| Whole kinematic report | PASS | 24/24 gates pass | all | `verify/results/kinematic_sim.json` |

### REQ-10: Software works from STL to Klipper

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| Test suite with warnings as errors | PASS | 214/214 tests passed | every collected test passes | `verify/results/live/suite_pytest.json` |
| Sliced cube replayed against motors, hotend and board | PASS | 6/6 gates pass | all gates | `verify/results/kinematic_sim.json` |
| 8-corner stress run | PASS | 8/8 gates pass | all gates | `verify/results/kinematic_sim.json` |
| Firmware, slicer and CAD use the same numbers | PASS | 8/8 pass | all P0 pass | `verify/results/live/lint_report.json` |

### REQ-11: Honest budget: P300-Eco within $300, P300-Pro without estimated prices

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| P300-Eco total, added up here | PASS | $297.78 without shipping and tax | <= $300 | design files |
| P300-Eco self-check (verify_budget_300.py) | PASS | 26/26 checks passed | exit 0 | `verify/results/live/suite_budget.json` |
| P300-Pro price evidence | PASS | 0 of 84 prices are estimates | 0 estimates | design files |
| P300-Pro self-check (verify_bom.py) | PASS | 46/46 checks passed | exit 0 | `verify/results/live/suite_bom.json` |

### REQ-12: STEP files re-import cleanly, and web and video show the current design

| Check | Status | Measured | Limit | Evidence |
|---|---|---|---|---|
| STEP re-import: solids, validity, volume | PENDING | cad/exports/full_assembly_verification.json: older than bom/component_specs.json. Last value: 517 solids (expected 517), all valid=True, volume 7852.3 vs 7852.3 cm3, size 573.0 x 498.0 x 746.9 mm (model 573.0 x 498.0 x 746.9) | all valid, volume within 0.01 % | `cad/exports/full_assembly_verification.json` |
| STEP and STL files describe the same machine | PASS | 5/5 pass | all P0 pass | `verify/results/live/lint_report.json` |
| STEP files are exports of the current CAD source | PENDING | cad/exports/P300_CoreXY_Full_Assembly.step: older than bom/component_specs.json. Last value: 5/5 files | 5 files | `cad/exports/P300_CoreXY_Full_Assembly.step` |
| Web viewer built from the current STEP | PASS | 8/8 files | files present, newer than the STEP | `web/data/site_data.json` |
| Demo video, EN | PENDING | media/P300_CoreXY_Demo_EN.mp4: older than cad/exports/P300_CoreXY_Full_Assembly.step. Last value: 46 MB MP4 | valid file, newer than the STEP | `media/P300_CoreXY_Demo_EN.mp4` |
| Demo video, FA | PENDING | media/P300_CoreXY_Demo_FA.mp4: older than cad/exports/P300_CoreXY_Full_Assembly.step. Last value: 46 MB MP4 | valid file, newer than the STEP | `media/P300_CoreXY_Demo_FA.mp4` |

