# Audit Wave 3: kinematics, homing, software and linter honesty

Rev 3.2, P300-Pro. Audited 2026-12-26 by Specialist 4. No project file was changed except this one. All reruns and deliberate defects ran on copies.

## Verdict: CONDITIONAL PASS

- **0 valid P0s.**
- **1 valid P1:** one screw is bought with the wrong head type and collides with the extruder tension lever.
- Firmware, homing, probe macros and studio software: no P0 or P1 found.
- Linter: no rule was cheated or weakened. It does have one old blind spot, which let the P1 through.

**Condition:** fix P1-1 before anyone assembles the toolhead. It needs no CAD change and no extra purchase.

## P1-1: the rear M3×8 socket-head screw hits the tension lever

The CAD draws the two rear extruder screws with button heads. The BOM and the manual tell the builder to fit socket heads, which are 1.35 mm taller.

| Source | What it says |
|---|---|
| `cad/toolhead.py:603`, `cad/hw_lib.py:103` | Drawn as a button head, Ø5.7 × 1.65 mm |
| `bom/BOM.csv:67` (FAS-13) | M3×8 **socket head**, "rear extruder screws 2" |
| `docs/ASSEMBLY_MANUAL.md:684` | "two rear screws, **M3×8 socket head**", 2.5 mm key |
| `cad/toolhead.py:278` | Relief in the lever is at Z 498.2. The screw seat is at Z 496.3, so only 1.9 mm is available |

I put real head sizes on the left screw (`m3_extruder_3`) and measured the overlap with `toolhead_tension_lever`:

| Head | Lever closed | Lever open 8° to load filament |
|---|---|---|
| ISO 4762 socket, nominal 5.5 × 3.0 | **6.74 mm³, 0.68 mm deep** | **27.7 mm³** |
| ISO 4762 socket, smallest allowed 5.32 × 2.86 | **3.71 mm³, 0.52 mm deep** | **23.0 mm³** |
| ISO 7380 button, 5.7 × 1.65 (as drawn) | 0, gap 0.65 mm | 0 |

**Effect:** the lever cannot reach its closed position, and it is blocked further when it opens. The idler gear cannot sit correctly against the filament. The right screw (`m3_extruder_2`) clears.

**Why P1 and not P0:** it is not a safety hazard. It shows up during assembly, and spare parts already in the BOM fix it.

**Why no check caught it:**
- The clash, lever-swing and key-access checks all use the drawn button head.
- `LINT-FAST-HEAD:M3` (`lint/rules_fast.py:182`) accepts any M3 head of about 1.65 mm or more. It never compares the drawn head with the head that is bought. The M5, hotend and bed screw checks do look at the bought head.

I checked 42 M3 screws that are drawn as buttons but bought as socket heads, in all 12 machine poses. This was the only collision.

**Fix:**
1. Use 2 × M3×8 **button head** from FAS-14. The pack has 20 and only 12 are used.
2. In `BOM.csv`, change FAS-13 from 49 to 47 used and FAS-14 from 12 to 14 used. Update the same counts in `BOM_REPORT.md:199-200`, and in `component_specs.json` and `verify_bom.py` where they appear.
3. In manual step 3, change to button head and a **2 mm** key. Key access is already verified for 2 mm.
4. Make the M3 lint rule compare drawn and bought head types, or list the allowed differences.

## What I verified

### CoreXY and homing: pass

- Motor B on the X socket is `stepper_x` (X+Y). Motor A on the Y socket is `stepper_y` (X−Y). This matches Klipper's CoreXY definition and the belt paths in the CAD.
- Both `dir_pin` lines need the same sign, and they have it. The absolute sign depends on the motor coil wiring, so no file can prove it. The direction test in manual section 8.2 covers this and its table is correct.
- Homing to X = 300 and Y = 311 agrees with the CAD.
- The 15 mm bed drop happens once under repeated homing. It resets on M84, M18, idle timeout, a released Z motor and a Z home. From the Z 280 park it ends at Z 295, before the stop at 301.
- 214 of 214 software tests pass, including exactly 20 homing-macro tests. The kinematic simulation passes 24 of 24.

### Klipper safety and Klicky: pass

- `CCW-M3`, `rotation_distance: 2`, `max_accel: 4300` and `check_gain_time: 120` are present and correct.
- A missing probe stops the macro before `G28 Z` is sent.
- I checked the macros against the public Klipper source, including `SET_HOMED`, `CLEAR_HOMED` and the renamed M84 and M18.

### Linter honesty: pass

- 574 of 602 pass, 0 P0, 28 P1. The result is identical on the current files, including the STEP exported at 03:24.
- Compared with the report from before Rev 3.2 (584 checks), no severity was lowered and no safety limit was loosened. `DEPTH:hotend` was raised from P1 to P0. There are 19 new checks.
- One check was removed, `LENGTH:M3x16`, because that screw is no longer drawn. `verify_bom.py` still covers it.
- The waiver list is empty.
- "0 P0" does not mean "no findings". The 28 P1 lint failures are real output and do not block the release gate.

I planted defects to see which check catches them:

| Planted defect | Caught by |
|---|---|
| Z rotation 8, `CW-M3`, accel 5000, gain time 60, swapped direction pins, relay missing or bypassed, 130 °C cut-off, missing M2.5×6 or M3×45, too few M3×8 | Linter, P0 |
| 10 A fast fuse, or no mains fuse | `verify_bom.py`. The linter gives only a P1 and exits 0 |
| Missing washers, ECAS04 or spring | `verify_bom.py` only |
| Wrong home position, drop guard removed or not reset, probe check removed, swapped motor plugs, bed limit 130 °C | Software tests only |
| One direction pin not inverted, or the second `QUERY_PROBE` removed | **Nothing** |

The linter alone is therefore not a full release gate. Run it together with `verify_bom.py` and the software tests.

### BOMs: pass, except P1-1

- `BOM.csv`: 46 of 46 pass. My own sum is $787.09. It includes the bed relay, M2.5×6 screws and washers, T10A fuse, ECAS04, tension spring and M3×45 screws.
- `BOM_BUDGET_300.csv`: 26 of 26 pass. My own sum is $297.78. **It cannot be matched to the Rev 3.2 CAD**, because the Eco version has no CAD. `BUDGET_OPTIONS.md` says so openly. The fuse holders and bed cut-off are outside the $297.78, which is also disclosed.

## Limits of this audit

- **The full verification run was not completed.** I stopped it after 8 of 17 suites, all passing: both BOMs, software tests, strict printability, linter and DFM self-tests, frame and Z geometry, and the full assembly in 12 poses. Those runs used a copy from about 03:08.
- Project files changed after 03:04, mainly `POWER` terminal wording, the wiring drawing and the STEP export. I reran the linter, both BOM checks, the software tests and the kinematic simulation on a copy from 03:33. All passed.
- I did not rerun the FEA, motion, thermal, tolerance or toolhead geometry suites. Several of their saved results are older than their inputs, so rerun `verify/verify_all.py --full` before release.
- `cli.py`, `geometry.py` and `web_preview.py` were covered only by the tests. I did not read them.
- This was a review of files. Nothing was tested on real hardware.
