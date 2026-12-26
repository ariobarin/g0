# Audit Wave 3: frame, Z stage, gantry and DFM

Rev 3.2, audited 2026-12-26 from a copy of the project taken at about 03:00.
Scope: `cad/frame.py`, `cad/z_stage.py`, `cad/xy_gantry.py`, `cad/jigs.py`, `rev3_redesigned_parts.png`, `docs/dfm_check.py` and all 58 STLs. The toolhead was covered by the DFM check only.

## Verdict: PASS

- **0 valid P0s.**
- **0 valid P1s.**
- **0 DFM FAILs** across all 58 STLs: 24 PASS, 34 WARN, 0 FAIL, 0 STALE, 0 MISSING.

Six P2 notes are listed below. None blocks printing or assembly.

This is a pass on geometry and calculation. No physical part was measured or tested.

---

## 1. Bed yoke cap

| Claim | Result | How it was checked |
|---|---|---|
| 4.00 mm thread engagement | **Confirmed** | Insert at c = 3.00 to 7.00, M3x20 tip at c = 7.00 |
| 13 mm of plastic under the head | **Confirmed** | Head seat at c = -13.0, solid to the split at c = 0 |
| Peak FoS 3.74 | **Confirmed** | I re-solved the current shape: peak **3.740**, creep **0.935** |
| 0.2 N·m limit | **Confirmed** | Stated in the CAD, the DFM review and the manual |
| Hex-key access | **Confirmed** | A 60 mm straight key reaches all 12 screws with the bed at Z = 150 |

**The creep factor is below the normal 1.38 limit.** I do not count this as a defect. The load is screw preload, which falls as the plastic relaxes. The published grip at half preload is 8.9 times the need, and the manual rechecks the torque after 10 print hours.

**The caps must be printed solid.** At 40 % infill the peak factor drops to **2.97**, just under the limit of 3. The manual already requires solid caps.

The Wave 2 finding on insert depth is closed. The manual now tells the builder to seat these 12 inserts on the shoulder, 6 mm below the outer face.

## 2. Z stage

| Item | Result |
|---|---|
| Dual 608ZZ | Z = 24 to 38 on a 4 mm ledge |
| 8x12x0.5 shims | Lower at Z = 23.5 to 24, upper at Z = 38 to 38.5. Both touch the inner race only |
| Lock collar | Z = 38.5 to 45.5. The load path is nut, screw, collar, shim, inner race |
| TR8x2 self-locking | Critical friction 0.088. The manual adds a 1 kg, 10 minute hold test |
| Lower bumpers | All three touch at Z = 301. The nearest part is then the rear cap, **4.20 mm** above the PSU |
| Front caps | The front bar blocks a straight sideways fit, but they slide in from below with no overlap |

## 3. CoreXY gantry

| Item | Result |
|---|---|
| `front_tensioner_block` | R3 roots, 4.0 mm nut wall. Re-solved: creep 1.51, peak 3.40, printed solid with the shaft nut tight |
| `front_idler_mount` | 16 mm ear. Re-solved: creep 1.79, peak 4.01 |
| `ab_motor_mount` | Four motor screws, prints plate down. Re-solved: creep 2.95 left and 4.37 right |
| `xy_joint` | Plate, idlers and beam all go in and out with no overlap |
| X beam and rail | 359 mm square cut, 34.5 mm in each joint. The 350 mm rail ends 2.1 mm past the carriage at the hard stop |
| Idlers | 6 toothed, 2 smooth. CAD, BOM and manual agree |
| Spacers | 4 x 10 mm and 2 x 1.5 mm. CAD, BOM and manual agree |
| Belt length | 1606.648 mm at all nine poses tested, so tension does not change with position |
| Clashes | None in 14 random gantry poses against the frame, the fixed Z parts and the gantry itself |

## 4. Spool, electrical mounts and jigs

| Item | Result |
|---|---|
| Spool, 24.3 Hz | Stored result is 24.35 Hz with a full spool. I read this value and did not re-solve it. See P2-3 |
| `bed_relay_mount` | 5.5 mm from the Z belt, 26 mm from the lowered bed. Screws reachable |
| `psu_terminal_cover` | The barrier sits midway between FG and -V. No gap wider than 1.2 mm crosses it. A 12.5 mm ball stops 10.6 mm from the nearest mains screw |
| 9.5 mm pitch | Matches Mean Well's catalogue: 9 poles, 9.5 mm |
| IEC inlet | All 5 tabs are covered. A 12.5 mm ball stops at least 19.8 mm away |
| `cal_gauge_fits` | Bores come from the same parameters as the real parts. STL matches the CAD |
| `mgn12_2020_centering_jig` | No overlap with a nominal bar and rail. STL matches the CAD |

## 5. DFM and STL files

- I re-ran `dfm_check.py --strict`: exit 0. Its self-test also passes.
- No layer starts in mid-air on any of the 58 STLs.
- All 48 frame, Z, gantry and jig STLs match the current CAD in volume and area. Each is watertight and a single body.
- `verify_frame_z.py`: 153 checks pass, 0 fail.
- The render agrees with the CAD for the parts in scope.

**The hardware linter passes with 28 items it labels P1.** I reviewed all of them, and none is a functional defect:

| Count | Type | Why it is not a defect |
|---:|---|---|
| 19 | Steep surface area | Short bridges and curves. This affects the finish, not whether the part prints |
| 3 | Small bed contact | The manual specifies a brim |
| 2 | Long bezel parts | They fit diagonally, and the manual says so |
| 3 | Load across the layers | Factors are above 11 |
| 1 | `corner_fascia_accent` match | False alarm. The STL is identical to the CAD, but it is printed turned by 45° |

---

## P2 notes

1. **Stored cap FEA is out of date.** `metrics.json` still holds 1.01 and 4.04, from before the 5.6 mm counterbore. The DFM check reads those values and explains the difference only in a comment. Re-run `fea_structural.py`.
2. **Front bar length has no tolerance.** The front caps clear the bar ends by only 0.4 mm. Specify 350 +0/-0.5 mm and tell the builder to centre the bar.
3. **24.3 Hz assumes firm feet.** The project's own soft-foot case gives 12.0 Hz, and the printer stands on TPU feet. The analysis report shows both. Quote them together.
4. **The centring jig cannot reach the rail ends.** The upper corner brackets block it beyond about 135 mm from the middle. The outer screws at 162.5 and 187.5 mm must be tightened without it. Say so in the manual.
5. **The front caps go in from below.** Add this to manual step 7, because the sideways route is blocked.
6. **The load review comment is old.** `dfm_check.py` says the last full review covered 57 STLs. There are now 58, and none is missing.

## Limits

- The full-assembly clash result was read, not re-run. My random poses did not include the toolhead or the moving bed.
- Other agents changed files during this audit, including `assembly.py`, `component_specs.json` and the manual. None of the audited CAD sources, the STLs or `dfm_check.py` changed. The full-assembly STEP and clash check should be re-run on the final files.
- The ball tests use a simplified PSU model and empty cable openings.

Source for the terminal block: [Mean Well catalogue, page 5](https://www.meanwell.com/catalog/product/files/basic-html/page5.html)
