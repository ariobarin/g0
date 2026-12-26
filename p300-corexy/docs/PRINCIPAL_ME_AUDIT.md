# P300 CoreXY Rev 2: principal ME design review

**Verdict: do not print or order yet.** The frame, linear motion and belt layout are sound. There are 16 must-fix items. 15 have exact edits below. One, the extruder gear geometry (P0-1), needs the real gear kit measured first.

- **Appendix A is one patch** that makes every CAD, analysis, firmware and manual edit in this report. It was built and tested on a copy of the project. The live `cad/`, `bom/`, `analysis/` and `software/` folders were not touched.
- **BOM lines are not in the patch.** Add them from the table in section 2.
- Coordinates are in mm in the project frame: X0, Y0 at the frame centre, Z0 under the bottom beams, +Y to the rear.

### Evidence labels

| Label | Meaning |
|---|---|
| **Tested** | Built in CadQuery and checked on the patched copy |
| **Calc** | Result of the project's own analysis scripts |
| **Estimate** | Hand calculation. Use it to rank options, not as a guarantee |
| **Source** | Vendor or project page, listed in section 8 |

### Test results for the patched copy

| Check | Result |
|---|---|
| Interference in 12 machine poses, with real M5 and M3 heads | 0 clashes among 413 parts, in all 12 poses |
| `cad/verify_frame_z.py` | All checks passed |
| `cad/verify_xy_toolhead.py` | 84/84 |
| `cad/assembly.py --verify` | 19/19 |
| STL export | 49 files, watertight, single body |
| Four analysis scripts | All run. Two checks still fail, see F-1 |
| `bom/verify_bom.py` | 32/32 |
| Software tests | 192 passed |

---

## 1. P0: must fix in Rev 2.1

"In patch" means Appendix A already holds the edit.

### P0-1. The printed extruder cannot take the HGX-Lite gears you are buying. NOT in patch

- **Evidence (Source):** published HGX-Lite configs use a rotation distance of 53.5 to 54.1 mm. That needs a drive-gear pitch diameter near **17.0-17.5 mm**.
- **The CAD** draws Ø8.8 mm hobs, 9 mm apart (`toolhead.py`: `DRV`, `_hob`, `drivetrain`). That implies about 28 mm per turn. The firmware value of 53.5 matches the real kit, so the CAD is wrong.
- **The shafts differ too.** The CAD uses a Ø5 shaft in 2 × MR85ZZ. The kit is described as 3 mm shafts with 2 × MR63ZZ.
- **Do now:** do not print `toolhead_extruder_body`, `toolhead_motor_plate` or `toolhead_tension_lever`.
- **Do next:** measure the kit: gear OD and width, centre distances, shaft and bearing sizes. Then redraw the gearbox around a gear centre distance of about 17 mm. Expect the drive axis near u = +8.5 and the idler near u = -8.5.
- **Keep these interfaces:** filament axis (0, 0), deck Z 494.3, the four M3×45 positions in `EXTR_SCREWS`, cowl magnets, blower mount.
- **Alternative:** adopt a proven printed HGX-Lite housing. Check its licence first.

I cannot give an exact edit here without the measured parts. P0-7 fixes the motor ear on the present geometry only. Carry the idea over to the new body.

### P0-2. `front_tensioner_block`: weak and hard to print. In patch, tested

The user is right about this part. One detail differs: in the exported pose (rear face down) it does slice with almost no support, because the worst overhang is 2.1 mm. The real faults are these:

- That pose puts the **belt pull across the layers**. Estimated layer stress is 2.8 MPa, about 7 MPa at the sharp neck corner.
- The outboard side key blocks the flat face that would give the strong pose.

**Redesign:**

| Feature | New geometry (left part) |
|---|---|
| Shape | C-clevis, prints flat on its outboard -X face |
| Outer wall | X -207.0 to -199.5, 7.5 mm thick |
| Arms | X to -179.5. Idler bay Z 441.2 to 461.0 |
| Inner corners | **R3** at both arm roots |
| Outboard guide | Key replaced by a **groove**: 2 mm deep, Z 463.75 to 468.25 |
| Mating key | Moved to `front_idler_mount`: X -207.5 to -205.25, Y -228.5 to -204.6, Z 464 to 468 |
| Print pose | `"-X"` left, `"+X"` right, in `export_xy_toolhead.py` |

Wall and arms now print as continuous loops along the belt pull. The measured cantilever overhang is 3 mm² in total, and the longest bridge is 5.7 mm. **No supports.** Estimated stress at the arm root is 1.8 MPa, in the strong direction.

### P0-3. The tension screw hits the idler shaft. In patch, tested

The screw tip is 1.5 mm from the idler shaft, but the block can travel 1.9 mm. That is a **0.4 mm collision** at full tension.

- Head seat Y -236 → **-237**. Block front Y -224 → **-225**. Nut trap Y **-223.0 to -217.8**.
- `TENSION_RANGE` → **(-1.9, 2.0)**.
- Clearance is now 2.5 mm nominal, 0.6 mm at full travel.
- All M5 nyloc pockets go from 4.2 to **5.2 mm** deep. A DIN 985 nut is 5.0 mm tall, not 4.0.

### P0-4. A/B motors hang on two screws each. In patch, tested

With two rear screws, belt pull puts about **147 N** on each motor A screw and 100 N on each motor B screw (Estimate). **All four screws do fit**, by passing a tongue under the X beam:

| Item | Edit |
|---|---|
| Motor A height | Same as motor B: Z 393.8 to **433.8** |
| Left plate | 12.8 mm thick, so its top stays at Z 446.6 |
| Tongue, both sides | \|X\| 163.0 to 209.8, Y 178.6 to 185.3, top at **Z 439.3** (beam underside is Z 440) |
| Front screws | Y **183.5**, 3.8 mm of plastic, **M3×8 button head** |
| Beam clearance at Y max | Mount 0.70. Screw heads 0.75 (B) and 2.37 (A) |

- Screw load falls to about 27 N rear and 15 N front (Estimate). The creep factor rises from 1.46 to **1.85** (Calc, limit 1.38).
- **Socket heads will not clear.** They are 3.0 mm tall, against 1.65 mm for button heads.
- The beam passes 0.70 mm above the tongue. Check it by hand with a 0.5 mm feeler gauge before powering up.

### P0-5. A/B motor mount printability. In patch, tested

- The hanging cradle wall was a flat 36 mm overhang. Its lower edge is now sloped at **45°**.
- The inner tab and its horizontal M5 at (±151.5, Z 430) are gone. A fourth **M5×10 goes straight down at (±150, 230)**.
- Cooling slots are cut to Y 185-195 and 185-205, so they no longer start in mid-air.
- The worst overhang falls from 36 to 6.6 mm. **One ledge, 6.2 mm deep at Y 219.9, still needs a small support.** It is where the plate steps down beside the frame beam. Removing it would thin the most loaded section.
- The 1.85 creep factor takes no credit for the cradle wall. The model does not separate layer directions, and belt pull still crosses the layers. Use ASA or ABS and five or more walls.

### P0-6. X beam 400 → 399 mm. In patch, tested

`params.py`: `X_BEAM_LEN = 399.0`. `component_specs.json`: `x_beam.length = 399`. This gives 0.7 mm per side. The analysis asks for at least 0.8 mm of total shortening, and this provides 1.0.

### P0-7. Upper NEMA 14 ear sits over the 44T gear. In patch, tested

Turn the motor so its ears lie at **64°** from horizontal instead of 45°.

- Ears move to (u, Z) = **(-19.9, 497.4)** and **(-0.7, 536.7)**, clear of the gear bay.
- Both ears get a normal M3 insert boss, Ø8.4. The hand-countersunk screw in the manual is no longer needed.

### P0-8. Spool holder: 14.5 Hz sway. In patch, tested

**Lowering the spool to Z 140 does not fix it.** It moves the mode from 14.5 to only 15.1 Hz. The spool sits 100 mm forward of the column, so it twists the column at any height.

| Layout | First mode, full spool (Calc) |
|---|---:|
| Rev 2, Z 290 | 14.5 Hz |
| Lowered to Z 140 | 15.1 Hz |
| Stand on the bottom beam only | 17.9 to 21.4 Hz |
| **Column plus bottom beam (patch)** | **24.3 Hz** |
| Same machine, empty spool | 24.4 Hz |

- Mandrel axis moves to **Y 100, Z 115** (`SPOOL_MOUNT_Y`, `SPOOL_MOUNT_Z`).
- Column screws: 2 × M5×10 at **Z 65 and 173**. New foot: 2 × M5×10 down into the right bottom beam at **Y 4 and 60**.
- The foot is 10 mm thick with a 5 mm counterbore. A Ø9.2 bore through the leg gives driver access to the rear foot screw.
- It is one part, 161 × 227 × 123 mm and 281 cm³, and prints without supports.

The spool never limited print speed. Its effect on the shaper limits is under 1 %. The gain is a steadier machine.

### P0-9. Bed screws. In patch, tested

- Real ISO 7380 M3 heads are 5.7 × **1.65** mm. The CAD drew 0.9 mm on a flat plate, so the heads would lift the steel sheet by 1.65 mm.
- Spot-face **Ø7.0 × 1.7 mm**, through-hole Ø4.0. The head then sits 0.05 mm below the surface.
- The screw tips now go deeper. Drill the bar slots **10.5 mm** deep, not 8.5.

### P0-10. Z nut float is too small. In patch, tested

- Float was 0.75 mm. Worst-case misalignment needs more, and the ratio was 0.71 against a target of 1.0.
- Yoke holes Ø4.0 → **Ø4.7**. Float becomes **±1.10 mm**. The worst-case ratio is **1.05**, and 3-sigma is 1.49 (Calc).
- Larger holes leave M3 washers little to sit on, and a bigger washer hits the leadscrew. Print three **`nut_float_ring`** parts instead: Ø23 × Ø10.8 × 2.0 mm with 4 × Ø3.4 holes. They replace the washers.

### P0-11. One 608ZZ cannot hold each leadscrew straight. In patch, tested

- The Z belt pulls sideways at Z 12, about 15.5 mm below the bearing. That is roughly 850 N·mm of tilt (Estimate). A single 608 is not made to resist tilt, and the nut above floats.
- The Ø14 collar face can also rub the bearing shield. SKF allows at most **Ø12.0** against the inner ring (Source).

**Fix:** stack **two 608ZZ** per screw, Z 24 to 38. Raise the pocket top from Z 34 to **Z 40**. Add one **8 × 12 × 0.5 mm shim** below the pair and one above. The collar moves to Z 38.5 to 45.5, with its set screw at Z 42, above the rim. The key slot on the rear mount turns to face forward, away from the beam. The 10-pack of bearings covers all six.

### P0-12. No mount for the 25 A bed MOSFET. In patch, tested

New part `mosfet_mount`, on the front of the crossmember, right of the PSU:

- Plate X 41 to 149, Y 69.8 to 74.8, Z 20.5 to 77. Board centre (95, 52).
- 2 × M5×8 at X **49 and 141**, Z 30. 6 mm standoffs, 4 × M3×12 with captive nuts.
- Slotted holes take both common boards: 54 × 43 mm and 62.8 × 37.8 mm patterns.
- Clearances: 21.2 mm to the bed frame, 18.2 mm to the Pico board.

Measure your board before printing. The heatsink may be live, so keep it off the frame.

### P0-13. `max_accel` is above the calculated limit. In patch, tested

The front-of-bed Y limit is 4,320 mm/s². Set **4300** in all five places: `printer.cfg`, `p300.yaml` (2 values), `machine_config.py` (2), the Orca profile (8) and the Prusa profile (4). The software tests require them to agree. The ratio goes from 1.04 to 0.995, so the margin is thin. The measured shaper result always wins.

### P0-14. Screw heads were drawn too small. In patch, tested

`hw_lib.bhcs` and `frame.m5_screw` drew M5 heads as 2.8 mm tall. The clash check was therefore blind to real heads.

- Heads are now 8.5 × 5.0 (M5 socket) and 5.7 × 1.65 (M3 button).
- **Every M5 head clears.** On the original CAD that was checked in 9 of 12 poses. On the patched CAD it was checked in all 12.
- **One real clash in Rev 2:** M3 *socket* heads on the two hotend screws hit the extruder body (14 mm³). Buy **M3×8 button heads** there.
- XY joint screws: top becomes M5×10, bottom becomes M5×8 in a 5.5 mm counterbore. The bottom head was 2 mm above the nozzle plane and is now 4.5 mm above it.
- Foot screws become M5×10 in a 7.0 mm seat. M5×9 is not a stock size.

### P0-15. `xy_joint` cannot be printed cleanly in one piece. In patch, tested

The roof of the idler bay is a 34 mm overhang, 1,424 mm² in all. Split the part at **Z 441.0**:

- `xy_joint` prints top face down. Worst overhang 2.7 mm.
- `xy_joint_plate` prints underside down. Worst overhang 2.3 mm. It keeps the two lower bearing pads.
- Join them with 2 × **M3×12** from below into inserts, at local (X, Y) = **(-204, -30) and (-189, -18)**. The two M5 idler bolts also clamp the halves together.

### P0-16. Missing BOM lines. NOT in patch

See section 2.

---

## 2. BOM changes for Rev 2.1

Quantities are counted from the patched CAD, plus earth points and rails.

| Item | Needed | Action |
|---|---:|---|
| M5 T-nut | 120 + 22 earth = **142** | FAS-01: 12 → **15 packs** |
| M5×8 SHCS | 74 | 4 packs is enough |
| M5×10 SHCS | 46 | 3 packs is enough |
| **M5×6 SHCS** (earth) | 22 | Add. The slot is 6.0 mm deep. An M5×10 with ring and washer reaches 8.6 mm, so it bottoms out before it clamps |
| M5 serrated washer (earth) | 22 | Add |
| M3×8 **button head** | 6: 4 front motor, 2 hotend | Add a 20-pack |
| M3×45 SHCS | 4 | Add (extruder stack) |
| M3×12 + M3 nut | 4 + 4 | MOSFET mount. Check the M3 kit |
| M3×12 | 4 | XY joint plates. Check the M3 kit |
| M3 heat-set insert | 60 + 5 = 65 | 100-pack is enough |
| M3×16, M3×20 | 1, 2 | Lever pivot, blower. Check the M3 kit |
| M3×25 | 4 bed (button head), 6 other | Check the M3 kit for the 6 |
| M3×6 | 2 | Klicky mount. Check the M3 kit |
| M4×8 + M4 washer | 2 + 2 | Add (PSU) |
| M2.5×5 | 4 | Add (SKR Pico) |
| M2.5×16 self-tapping | 2 | Add (3010 fan). Pilot is now Ø2.1 |
| M2×10 | 2 | Add (probe switch) |
| Shim 8 × 12 × 0.5 | 6 | Add |
| 608ZZ | 6 | Covered by the 10-pack. Correct the note "3 used" |
| Idler spacer Ø8 × Ø5.1 × 10.0 | 4 | Add |
| Idler spacer Ø8 × Ø5.1 × 1.5 | 2 | Add |

The hardware for P0-1 may change once the gear kit is measured. Update `BOM_REPORT.md` lines 150-170 to match, and add the new prices to the totals.

---

## 3. FDM printability and DFM audit

**Method:** I sliced each exported STL at 0.3 mm and measured everything that overhangs by more than 45°. "Reach" is the farthest unsupported point. The tool was checked first on a T, an arch and a 45° block. The pose is the exported one unless stated.

### Parts that needed a change

| Part | Rev 2 problem | Fix | After |
|---|---|---|---|
| `front_tensioner_block` L/R | Side key blocks the flat face. Belt pull across layers. Sharp neck | P0-2 | **No supports**, loops along the pull |
| `ab_motor_mount` L/R | 912 mm², reach 36 | P0-5 | Reach 6.6. **One 6 mm ledge needs support** |
| `xy_joint` L/R | 1,424 mm², reach 34 | P0-15, two parts | **No supports**, reach 2.7 and 2.3 |
| `bed_yoke_rear` | 1,052 mm², reach 10.9, bridge 25 | 45° ramp behind the bar flange. Second deck window removed | Reach 3.0, **no supports** |
| `toolhead_tension_lever` | Reach 9.6 in the exported pose | Export on `"-X"` | **No supports**. Hold for P0-1 |
| `klicky_dock` | Fork wings overhang 7.2 | 45° leads from the arm to the wings | Reach 2.1, **no supports** |
| `spool_holder_bambu` | Printed cleanly, but sways | P0-8 | Reach 2.5, **no supports** |
| `toolhead_extruder_body` | 970 mm², reach 11.5 | Redesign with P0-1. Of the poses tried, `"+X"` down was best: 35 mm² overhang, 12 mm bridge | Open |
| `toolhead_backplate` | 585 mm², reach 13.8 at 31 mm height. Two belt-clamp blocks, about 160 mm² each | Keep the shape: the duct leaves no room for a 45° gusset on the right side. **Paint supports under these two blocks only** | 2 local supports |

### Layer direction and stress risers

| Part | Load against layers | Verdict |
|---|---|---|
| `front_tensioner_block` | Was across, now along | Fixed |
| `ab_motor_mount` | Belt pull across layers | Accept with ASA or ABS. Creep factor 1.85. Inspect after 10 print hours |
| `front_idler_mount` | Favourable | Creep factor 1.41, just above the 1.38 limit. **Do not use PETG** |
| `xy_joint` | Clamp load presses layers together | Good |
| `bed_yoke_*` | Clamp slit opens to the bed face | Good |
| `spool_holder_bambu` | Mandrel bends across layers | Factor 22, good |

### Parts that need no geometry change

| Parts | Measured |
|---|---|
| `corner_bracket_lower`, `corner_bracket_upper` | Reach 1.8 |
| `corner_fascia`, `corner_fascia_accent`, `front_top_bezel`, `front_bezel_accent`, `front_logo_badge` | Clean, bridges up to 6.3 |
| `foot_tpu` | Reach 1.9 |
| `crossmember_cleat_left`, `_right` | Clean |
| `electronics_tray` | Reach 2.0, bridge 13.3 |
| `electronics_tray_mcu`, `iec_inlet_mount` | Clean |
| `mcu_fan_bracket` | Bridge 15.1 |
| `ptfe_guide_bracket` | Reach 0.9 |
| `z_lower_mount_fl`, `_fr`, `_rear` | Clean, bridge 5.5 |
| `z_upper_clamp_front`, `_rear` | Clean |
| `z_motor_mount` | Reach 1.5, bridge 15.1 |
| `bed_yoke_front`, `_mirrored` | Reach 2.1. Two 5 mm² specks at 26 mm height by the nut seat. May leave a small blemish |
| `bed_spine_gusset`, `bed_corner_tab` | Clean |
| `front_idler_mount_left`, `_right` | Reach 2.3 |
| `toolhead_motor_plate`, `toolhead_front_cowl`, `toolhead_cowl_inlay`, `klicky_toolhead_mount` | Clean |
| `toolhead_part_duct` | Reach 3.0, bridge 9.2 |
| `klicky_probe_body` | Reach 2.4 |
| New: `mosfet_mount`, `nut_float_ring` | Reach 1.3, clean |

The patch also corrects the manual's "Supports: None" row for `ab_motor_mount` and `toolhead_backplate`.

---

## 4. FEA and analysis audit

**The solver is sound.** Its closed-form beam checks agree within 0.01 %. Section properties are reasonable. Belt tension, Z torque, buckling, fuse, PSU and wiring numbers hold up. The findings are in the inputs.

| ID | Finding | Action |
|---|---|---|
| **F-1** | Two checks still fail: X-beam sag 0.0534 and nozzle movement 0.0688, limit 0.05. The case adds gravity to a 15 N push that acts the other way. Net sag while printing is 0.019, and both checks pass below about 12 N | **Do not stiffen the beam.** Define the case properly: print load for the limit, 15 N as a crash case with its own limit. The patch leaves them failing |
| **F-2** | The X rail was modelled as 400 mm with 8 screws. The real rail is 350 mm with 7 | In patch. Shaper peaks stay at 56 Hz (X) and 40 Hz (Y) |
| **F-3** | The spool was a rigid mass on the column, so the bracket could not flex | In patch: bracket legs are now modelled |
| **F-4** | A/B mount: left plate height was wrong, and the wall was assumed full length | In patch: plate only, no credit for the wall |
| **F-5** | Creep factors use one plastic strength for all directions | Read 1.85 and 1.41 as upper bounds where load crosses layers |
| **F-6** | Feet are clamped in the model. On TPU feet the first mode is about 19.5 Hz, not 24 Hz (Calc) | Treat all modes under 30 Hz as approximate |
| **F-7** | Beam-trim check compared 400 with itself | In patch: `400.0 - beam` |
| **F-8** | The saved Rev 2 verification shows 19/19, but it used the short M5 heads and left out the tension screw in the sliding check | Rerun it after the patch. The tension screw gap still needs its own check |
| **F-9** | `motion_dynamics.py` uses an 8.51 mm drive radius. That matches the real kit but not the CAD | Closes with P0-1 |

| Check | Rev 2 | Patched | Limit |
|---|---:|---:|---:|
| A/B mount creep factor | 1.46 | **1.85** | ≥ 1.38 |
| Front idler mount creep factor | 1.41 | 1.41 | ≥ 1.38 |
| `max_accel` / Y limit, front | 1.04 | **0.995** | ≤ 1 |
| Nut float, worst case | 0.71 | **1.05** | ≥ 1 |
| Nut float, 3-sigma | 1.02 | **1.49** | ≥ 1 |
| Spool bracket creep factor | 3.81 | **11.7** | ≥ 1.38 |
| X-beam sag with 15 N | 0.0535 | 0.0534 **fails** | ≤ 0.05 |
| Nozzle movement with 15 N | 0.0688 | 0.0688 **fails** | ≤ 0.05 |

---

## 5. P1: worth doing, not blocking

1. **Set acceleration from a real ADXL345 test.** Side cases calculate lower than 4300: soft belts 3,650 and closed panels 4,099 mm/s².
2. **Crossmember cleats:** tighten the crossmember screw first. The other screw blocks its key.
3. **PSU screws:** put a 0.8 mm washer under each M4×8 head. The tip may enter the PSU by 3 mm at most.
4. **Idler spacers and pads:** they must touch the inner race only. If the real idlers have a wide shield, reduce the contact to about Ø7.
5. **608 pocket:** Ø22.16 is a clearance fit. Gravity, the collar and the pulley hub hold the bearing. To stop it lifting, bond a ring of 22 OD × 17 ID × **2.0 mm at most** above the upper bearing with epoxy. Do not use anaerobic retainer: it attacks ABS and ASA.
6. **Assembly order:** tighten the rear yoke and rear rod clamp before fitting the electronics. A key cannot reach them afterwards.
7. **X rail screws:** using all 14 holes adds 11 % beam stiffness sideways but does not move the shaper peaks. Cheap, small gain.
8. **Side panels** raise the first mode from 24 to 31 Hz.
9. **Draw the missing hardware:** rail screws, T-nuts, blower, IEC screws. The clash check cannot see what is not drawn.

---

## 6. Verified PASS

| Item | Result |
|---|---|
| 608ZZ ledge | Ø18 opening, so it touches the outer race only |
| Z pulleys at Z 12 | Set screws reachable. Motor shaft reaches full engagement. Screw end at Z 4 |
| Upward float of the leadscrew | Held by the collar above and the pulley hub below |
| LM8LUU | Bottom lip Ø11.5, two pinch screws, split housing |
| MGN12H carriage bolts, X and Y | 20 × 20 pattern. 3.0 mm engagement in a **3.5 mm** thread, so no bottoming |
| Rail holes | 25 mm pitch survives the cut to 350 mm |
| All 8 belt idlers | Held at both ends. 0.6 to 0.75 mm side clearance. No belt rub |
| M5 heads and tools | Real 8.5 × 5.0 heads clear in all 12 poses |
| X beam travel | X bumpers meet squarely, 131 mm² contact |
| TR8×2 screws | Hold the bed with power off |
| Belts, fuse, PSU, wire drop | Within limits |

---

## 7. Fitting this with the other two audits

[FASTENER_AND_ASSEMBLY_AUDIT.md](FASTENER_AND_ASSEMBLY_AUDIT.md) and [ELECTRICAL_SAFETY_AUDIT.md](ELECTRICAL_SAFETY_AUDIT.md) were written against unpatched Rev 2. I compared their P0 lists and fastener tables, not every line. Where they differ from this patch:

| Topic | Other audit | With this patch |
|---|---|---|
| Tensioner nut | Plain DIN 934 nut, because the pocket is 4.4 mm | Pocket is 5.2 mm. **Keep the nyloc** |
| Tension screw | Shorten to 17.3 mm, or limit travel | **Keep M5×18.** Travel is safe |
| Foot screws | M5×8 | **M5×10** with the new 7.0 mm seat. 5.0 mm enters the 6.0 mm slot |
| Joint top and front idler mount screws | M5×10 and M5×8 | Same, already in patch |
| 3010 fan screws | M3×16 into Ø2.5 holes | Pilot is now Ø2.1 for the **M2.5×16 self-tapping** screws. Choose one, not both |
| Duct screws | M3×6 | Hole is deeper. **M3×8** fits |
| Upper motor ear | Countersunk screw | **Not needed**, see P0-7 |
| MOSFET mount | New `bed_mosfet_mount` at X 145 to 205 | **Use `mosfet_mount`** from this patch. Add two cable-tie slots. Move the point in `harness.py:46` to about (95, 47, 52) |
| Bed cable anchor, Z 192 to 228 | New part on the rear-right column | Still fits. The new spool holder ends at Z 181, 11 mm below it |

Their other findings, such as the IEC cover, bed cut-off, strain relief and corner-tab inserts, are not covered here. They still need doing.

---

## 8. How to apply, and sources

1. Save the code block in Appendix A as `rev21.patch` in the project root.
2. Some project files use Windows line endings. Convert the patched ones to LF first, or the patch will not apply. Run this in the project root:

```bash
python - <<'EOF'
from pathlib import Path
import re
for f in re.findall(r"^\+\+\+ b/(\S+)", Path("rev21.patch").read_text(encoding="utf-8"), re.M):
    p = Path(f); p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n"))
EOF
git -c core.autocrlf=false apply --check rev21.patch && git -c core.autocrlf=false apply rev21.patch
```

3. Add the BOM lines from section 2.
4. Run `cad/assembly.py --export`, then `cad/verify_frame_z.py`, `cad/verify_xy_toolhead.py`, `cad/assembly.py --verify`, the four analysis scripts, `bom/verify_bom.py` and the software tests.
5. Regenerate the renders. Update `ENGINEERING_ANALYSIS.md` with the new numbers.
6. Leave the three extruder parts out of the print queue until P0-1 is closed.

**Sources**

- HGX-Lite rotation distance and kit contents: ProtoXtruder README, github.com/nhchiu/VoronMods; printables.com model 993355. I could not open the TriangleLab product page.
- 608-2Z abutment limits (10 to 12 mm): SKF data through coolenbearings.com and RS.
- MGN12H M3×3.5 thread: lily-bearing.com listing. Not confirmed against a HIWIN drawing.
- MOSFET board sizes: vendor listings. Boards vary.

---

## Appendix A. Tested patch

It changes 18 files. Paths are relative to the project root.

````diff
diff --git a/analysis/fea_structural.py b/analysis/fea_structural.py
index 1468e8a..0612745 100644
--- a/analysis/fea_structural.py
+++ b/analysis/fea_structural.py
@@ -35,7 +35,8 @@ I_RAIL_FLAT = _f * P.RAIL_W * P.RAIL_H ** 3 / 12           # bending across the
 I_RAIL_EDGE = _f * P.RAIL_H * P.RAIL_W ** 3 / 12           # bending across the 12 mm width
 J_RAIL = _f * 0.196 * P.RAIL_W * P.RAIL_H ** 3             # b/t = 1.5 rectangle
 K_SLIP = 20e3                                              # N/mm per M3 rail screw (assumed)
-RAIL_SCREW_S = P.RAIL_LEN / 8                              # 8 screws per rail (fastener schedule)
+RAIL_SCREW_S = 2 * P.RAIL_HOLE_PITCH                       # a screw in every second hole
+X_RAIL_L = P.RAIL_LEN - 2 * P.RAIL_HOLE_PITCH              # the X rail is cut to 350 mm
 
 
 # ---------------------------------------------------------------------------
@@ -64,11 +65,11 @@ EXT_S = Sec("extrusion", E_AL * A_EXT, E_AL * I_EXT, E_AL * I_EXT, G_AL * J_EXT,
             (10.0, 10.0), 1.8, J_EXT)
 
 
-def composite_ei(k_slip: float) -> tuple[float, float]:
+def composite_ei(k_slip: float, L: float = P.RAIL_LEN) -> tuple[float, float]:
     """Moehler gamma-method EI (N.mm^2) of extrusion + bolted rail, rail offset in bending."""
     e = P.EXT / 2 + P.RAIL_H / 2
     ea1, ea2 = E_ST * A_RAIL, E_AL * A_EXT
-    g = 1 / (1 + math.pi ** 2 * ea1 * RAIL_SCREW_S / (k_slip * P.RAIL_LEN ** 2)) if k_slip else 0.0
+    g = 1 / (1 + math.pi ** 2 * ea1 * RAIL_SCREW_S / (k_slip * L ** 2)) if k_slip else 0.0
     a2 = g * ea1 * e / (g * ea1 + ea2)
     a1 = e - a2
     return E_AL * I_EXT + E_ST * I_RAIL_FLAT + g * ea1 * a1 ** 2 + ea2 * a2 ** 2, g
@@ -78,7 +79,7 @@ EI_COMP, GAMMA = composite_ei(K_SLIP)
 _rail = dict(EA=EXT_S.EA + GAMMA * E_ST * A_RAIL, GJ=EXT_S.GJ + G_ST * J_RAIL,
              mu=EXT_S.mu + MU_RAIL * 1e-6)
 Y_RAILED = replace(EXT_S, EIy=EI_COMP, EIz=E_AL * I_EXT + E_ST * I_RAIL_EDGE, **_rail)
-X_RAILED = replace(EXT_S, EIz=EI_COMP, EIy=E_AL * I_EXT + E_ST * I_RAIL_EDGE, **_rail)
+X_RAILED = replace(EXT_S, EIz=composite_ei(K_SLIP, X_RAIL_L)[0], EIy=E_AL * I_EXT + E_ST * I_RAIL_EDGE, **_rail)
 
 
 def rect(b: float, h: float, E: float, Gm: float, rho: float, kind: str) -> Sec:
@@ -114,17 +115,18 @@ def built_up(kind, rects) -> Sec:
 
 
 # Printed sections measured from cad/xy_gantry.py and cad/z_stage.py.
-# A/B motor mounts: rear strip = plate + 4.8 mm cradle wall, side strip = plate only.
+# A/B motor mounts: plate only. The cradle wall has a 45 deg lower edge that runs out at the rear beam,
+# so Rev 2 takes no credit for it (Rev 1: plate + 4.8 mm wall).
 # Rev 2 plate is modelled at 8.5 mm (the CAD has 8.6). The right plate top stays at Z 442.4, 0.6 mm
 # under the lower belt, so that motor sits lower; the left plate grows upwards from Z 438.
 MOUNT_T = 8.5
+MOUNT_T_A = 12.7                                          # left plate: same underside (Z 433.8) as the right one
 MOUNTS = {
     "rev1": {s: (built_up("ab_mount", [(47, 4.4, 440.2), (4.8, 35, 421.5)]), printed(22, 4.4, "ab_mount"), 438.0)
              for s in (-1, 1)},
-    "rev2": {-1: (built_up("ab_mount", [(47, MOUNT_T, 438 + MOUNT_T / 2), (4.8, 34, 421)]),
-                  printed(22, MOUNT_T, "ab_mount"), 438.0),
-             1: (built_up("ab_mount", [(47, MOUNT_T, 442.4 - MOUNT_T / 2),
-                                       (4.8, 34, 442.4 - MOUNT_T - 17)]),
+    "rev2": {-1: (built_up("ab_mount", [(47, MOUNT_T_A, 433.8 + MOUNT_T_A / 2)]),
+                  printed(22, MOUNT_T_A, "ab_mount"), 433.8),
+             1: (built_up("ab_mount", [(47, MOUNT_T, 442.4 - MOUNT_T / 2)]),
                  printed(22, MOUNT_T, "ab_mount"), 442.4 - MOUNT_T)}}
 IDLER_EAR = printed(12, 45, "idler_mount")                # upright ear behind the tensioner block
 JOINT_BODY = built_up("xy_joint", [(50, 10, 436), (50, 7, 464.5), (8.4, 23, 449)])
@@ -393,7 +395,7 @@ def build(joint="gusset", panels=False, feet="fixed", x_head=0.0, z_print=60.0,
     for x in (X0, X1):
         for y in (Y0, Y1):
             col[x, y] = m.line((x, y, 0), (x, y, P.FRAME_Z), EXT_S,
-                               [(x, y, zb), (x, y, P.SPOOL_MOUNT_Z), (x, y, zt)], h)
+                               [(x, y, zb), (x, y, zt), *((x, y, z) for z in SP_COL_Z)], h)
             base = col[x, y]((x, y, 0))
             if feet == "fixed":
                 m.fixed |= {6 * base + d for d in range(6)}
@@ -406,9 +408,6 @@ def build(joint="gusset", panels=False, feet="fixed", x_head=0.0, z_print=60.0,
                 m.link(g, base, [kz / 3, kz / 3, kz, kz * 25, kz * 25, kz * 25])
             for z in (zb, zt):
                 m.mass(col[x, y]((x, y, z)), 0.12)       # bracket (85-96 cm^3) + fasteners
-    m.spool_node = col[X1, Y1]((X1, Y1, P.SPOOL_MOUNT_Z))
-    if spool:                                      # full spool, hung rigidly off the right-rear column
-        m.mass(m.spool_node, P.SPOOL_MASS_LOADED_G / 1e3 + 0.1, SPOOL_OFFSET, size=100.0)
 
     def join(beam_end, col_node, axis):
         k = [K_BOLT * 4] * 3 + [kth] * 3
@@ -421,7 +420,7 @@ def build(joint="gusset", panels=False, feet="fixed", x_head=0.0, z_print=60.0,
         for x in (X0, X1):
             s = 1 if x > 0 else -1
             br = [(x, rf[1], z), (x, P.BASE_CROSS_Y, z), (x, mount_y, z), (x, idl_y, z),
-                  (x, yb, z), (x, -200, z), (x, 200, z)]
+                  (x, yb, z), (x, -200, z), (x, 200, z), *((x, y, z) for y in SP_FOOT_Y)]
             sec = (lambda q: Y_RAILED if abs(q[1]) < 200 else EXT_S) if z == zt else EXT_S
             at = m.line((x, -P.INNER_Y / 2, z), (x, P.INNER_Y / 2, z), sec, br, h)
             beam["y", s, z] = at
@@ -433,6 +432,16 @@ def build(joint="gusset", panels=False, feet="fixed", x_head=0.0, z_print=60.0,
             beam["x", 1 if y > 0 else -1, z] = at
             for x, xx in ((-P.INNER_X / 2, X0), (P.INNER_X / 2, X1)):
                 join(at((x, y, z)), col[xx, y]((xx, y, z)), 0)
+    # Spool bracket: printed legs from the right-rear column and the right bottom Y beam to the hub
+    m.spool_node = m.node((X1, P.SPOOL_MOUNT_Y, P.SPOOL_MOUNT_Z + 8.5))
+    leg, bolt = printed(18, SP_LEG_W, "spool_bracket"), [K_BOLT * 2] * 3 + [K_BOLT * 2 * 9 ** 2] * 3
+    for n, p in [(beam["y", 1, zb]((X1, y, zb)), (X1, y, 24.0)) for y in SP_FOOT_Y] + \
+                [(col[X1, Y1]((X1, Y1, z)), (X1, Y1 - 12.0, z)) for z in SP_COL_Z]:
+        q = m.node(p)
+        m.link(n, q, bolt)
+        m.beam(q, m.spool_node, leg)
+    if spool:
+        m.mass(m.spool_node, P.SPOOL_MASS_LOADED_G / 1e3 + 0.1, SPOOL_OFFSET, size=100.0)
     cz, cy = P.BASE_CROSS_Z, P.BASE_CROSS_Y
     cross = m.line((X0, cy, cz), (X1, cy, cz), EXT_S, [(-85, cy, cz), (85, cy, cz)], h)
     for x, s in ((X0, -1), (X1, 1)):
@@ -652,9 +661,10 @@ SP = S["spool_holder"]
 SP_ID, SP_WAIST = 26.0, 46.0                       # through bore and standoff waist, mm
 SP_ROOT_X = P.FRAME_X / 2 + 7.0 + 12.5              # mandrel shoulder
 SP_LOAD_X = SP_ROOT_X + P.SPOOL_MANDREL_LEN / 2     # spool centre
-SP_RIB, SP_RIB_T, SP_RIB_GAP = 11.0, 18.0, 81.0     # two gusset ribs: width, thickness, spacing
-SP_BOLT_GAP = 108.0                                 # two M5 into the column
-SPOOL_OFFSET = (SP_LOAD_X - P.X_RIGHT_COL, P.SPOOL_MOUNT_Y - P.Y_REAR_COL, 0.0)
+SP_LEG_W = 45.0                                     # mean leg width in the side-frame plane; 18 mm thick in X
+SP_FOOT_Y = (4.0, 60.0)                             # cad/frame.py: two M5 into the right bottom Y beam
+SP_COL_Z = (P.SPOOL_MOUNT_Z - 50.0, P.SPOOL_MOUNT_Z + 58.0)      # two M5 into the right-rear column
+SPOOL_OFFSET = (SP_LOAD_X - P.X_RIGHT_COL, 0.0, -8.5)
 
 
 def spool_check(m: Model) -> dict:
@@ -665,10 +675,8 @@ def spool_check(m: Model) -> dict:
     I = math.pi * (od ** 4 - SP_ID ** 4) / 64
     A = math.pi * (od ** 2 - SP_ID ** 2) / 4
     sig = F * a * od / 2 / I
-    # gusset: the sideways offset of the spool twists the arm, one rib pushed in and the other out
-    out_of_plane = F * SPOOL_OFFSET[0] / SP_RIB_GAP
-    rib_len = abs(SPOOL_OFFSET[1]) - P.EXT / 2 - 29.0            # column face to 29 mm hub radius
-    rib = out_of_plane * rib_len / (SP_RIB * SP_RIB_T ** 2 / 6)
+    # worst case: the front leg alone takes the whole overhang moment about its 18 mm thickness
+    rib = F * SPOOL_OFFSET[0] / (SP_LEG_W * 18.0 ** 2 / 6)
     KT = 2.5
     u = m.solve(m.force(m.spool_node, (0, 0, -F), SPOOL_OFFSET))
     drop = -m.point(u, m.spool_node, SPOOL_OFFSET)[2]
@@ -681,8 +689,8 @@ def spool_check(m: Model) -> dict:
         "fos_across_layers": STRENGTH_Z_PR / (KT * sig), "fos_creep_static": CREEP_PR / (KT * sig * static / F),
         "gusset_rib_stress_mpa": rib, "gusset_rib_fos_in_layer": STRENGTH_XY_PR / (KT * rib),
         "gusset_rib_fos_creep_static": CREEP_PR / (KT * rib * static / F),
-        "bolt_tension_n": F * (abs(SPOOL_OFFSET[1]) - P.EXT / 2) / (SP_BOLT_GAP + 8),
-        "bolt_shear_n": math.hypot(F * SPOOL_OFFSET[0] / SP_BOLT_GAP, F / 2),
+        "bolt_tension_n": F * SPOOL_OFFSET[0] / 9.0 / 2,     # foot pair alone, 9 mm lever to the foot edge
+        "bolt_shear_n": 0.0,                        # the weight presses the foot onto the beam
         "frame_drop_at_spool_mm": drop, "column_top_sway_mm": corners(m, u),
         "extrusion_vm_mpa": m.stresses(u, "extrusion")[0]}
 
diff --git a/analysis/tolerance_stackup.py b/analysis/tolerance_stackup.py
index 8ae6fd5..1774791 100644
--- a/analysis/tolerance_stackup.py
+++ b/analysis/tolerance_stackup.py
@@ -115,7 +115,7 @@ def gantry_fit():
         "slot_travel_needed_pm_mm": math.ceil((stack(0, span_items)["worst_case_pm_mm"] + CUT) * 10) / 10,
         "cad_joint_inward_slide_mm": 0.2,       # web at |X| = 200.2, cad/xy_gantry.py xy_joint()
         "beam_trim_needed_mm": stack(0, span_items)["worst_case_pm_mm"] - 0.4,
-        "beam_cut_length_mm": beam, "beam_trim_provided_mm": P.X_BEAM_LEN - beam,
+        "beam_cut_length_mm": beam, "beam_trim_provided_mm": 400.0 - beam,         # against the 400 mm beam that leaves only 0.2 mm per side
     }
 
 
diff --git a/bom/component_specs.json b/bom/component_specs.json
index e062bde..2bed30f 100644
--- a/bom/component_specs.json
+++ b/bom/component_specs.json
@@ -74,7 +74,7 @@
       },
       {
         "name": "x_beam",
-        "length": 400,
+        "length": 399,
         "qty": 1,
         "finish_length": 399,
         "note": "400 mm nominal in the CAD; saw or file to 399 mm so the XY joints can take up rail spacing error. Ends are notched for the belts, see cad/xy_gantry.py"
@@ -455,7 +455,7 @@
       70
     ],
     "source": "design",
-    "nut_float_radial": 0.75,
+    "nut_float_radial": 1.1,
     "upper_clamp_slot_plus_minus": 1.5
   },
   "fan_5015": {
diff --git a/cad/clash.py b/cad/clash.py
index df58166..dfcd94b 100644
--- a/cad/clash.py
+++ b/cad/clash.py
@@ -16,6 +16,7 @@ INTENDED = [
     (r"^belt_", r"^toolhead_backplate$"),                # teeth meshed with printed clamp teeth
     (r"_shaft$", r"_front_bell$"),
     (r"^gear_", r"^gear_"),                              # meshing gear envelopes
+    (r"^m2p5_fan_", r"^toolhead_backplate$"),            # self-tapping threads in a 2.1 mm pilot
 ]
 
 
diff --git a/cad/export_xy_toolhead.py b/cad/export_xy_toolhead.py
index 7534a8b..6c1bdd9 100644
--- a/cad/export_xy_toolhead.py
+++ b/cad/export_xy_toolhead.py
@@ -20,16 +20,17 @@ STL, REN = OUT / "stl", OUT / "renders"
 PRINT = {
     "ab_motor_mount_left": ("ab_motor_mount_left", "+Y"), "ab_motor_mount_right": ("ab_motor_mount_right", "+Y"),
     "front_idler_mount_left": ("front_idler_mount_left", "-Y"), "front_idler_mount_right": ("front_idler_mount_right", "-Y"),
-    "front_tensioner_block_left": ("front_tensioner_block", "+Y"),
-    "front_tensioner_block_right": ("front_tensioner_block_right", "+Y"),
+    "front_tensioner_block_left": ("front_tensioner_block", "-X"),
+    "front_tensioner_block_right": ("front_tensioner_block_right", "+X"),
     "xy_joint_left": ("xy_joint_left", "+Z"), "xy_joint_right": ("xy_joint_right", "+Z"),
+    "xy_joint_plate_left": ("xy_joint_plate_left", "-Z"), "xy_joint_plate_right": ("xy_joint_plate_right", "-Z"),
     "toolhead_backplate": ("toolhead_backplate", "+Z"), "toolhead_extruder_body": ("toolhead_extruder_body", "+Y"),
-    "toolhead_motor_plate": ("toolhead_motor_plate", "-Y"), "toolhead_tension_lever": ("toolhead_tension_lever", "-Y"),
+    "toolhead_motor_plate": ("toolhead_motor_plate", "-Y"), "toolhead_tension_lever": ("toolhead_tension_lever", "-X"),
     "toolhead_part_duct": ("toolhead_part_duct", "-Z"), "toolhead_front_cowl": ("toolhead_front_cowl", "-Y"),
     "toolhead_cowl_inlay": ("toolhead_cowl_inlay", "-Y"), "klicky_toolhead_mount": ("klicky_toolhead_mount", "+Z"),
     "klicky_probe_body": ("klicky_probe_body", "+Z"), "klicky_dock": ("klicky_dock", "+Y"),
 }
-_ROT = {"-Z": 0, "+Z": 180, "-Y": 90, "+Y": -90}
+_ROT = {"-Z": ((1, 0, 0), 0), "+Z": ((1, 0, 0), 180), "-Y": ((1, 0, 0), 90), "+Y": ((1, 0, 0), -90), "-X": ((0, 1, 0), -90), "+X": ((0, 1, 0), 90)}
 
 
 def export_step(parts, name: str) -> Path:
@@ -49,7 +50,7 @@ def export_stls(parts) -> list[Path]:
         if not printable:
             continue
         stem, face = PRINT[n]                                          # KeyError = new part without an orientation
-        s = solid_check(n, w).rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), _ROT[face])
+        s = solid_check(n, w).rotate(cq.Vector(0, 0, 0), cq.Vector(*_ROT[face][0]), _ROT[face][1])
         bb = s.BoundingBox()
         s = s.translate(cq.Vector(-bb.center.x, -bb.center.y, -bb.zmin))
         path = STL / f"{stem}.stl"
diff --git a/cad/frame.py b/cad/frame.py
index bda154b..3bc42bc 100644
--- a/cad/frame.py
+++ b/cad/frame.py
@@ -121,7 +121,7 @@ def _axis(v: cq.Vector) -> str:
 def m5_screw(p, direction, depth_cb, length) -> cq.Workplane:
     """M5 screw seated in the counterbore cut by m5_cut with the same p and direction."""
     v = cq.Vector(*direction).normalized()
-    return screw((cq.Vector(*p) + v * depth_cb).toTuple(), direction, 5.0, length, 8.6, 2.8, 3.0)
+    return screw((cq.Vector(*p) + v * depth_cb).toTuple(), direction, 5.0, length, 8.5, 5.0, 4.0)
 
 
 def at_corner(wp: cq.Workplane, corner: str) -> cq.Workplane:
@@ -271,7 +271,7 @@ def foot_local() -> cq.Workplane:
     # concentric anti-slip grooves
     for r in (17.0, 13.0):
         body = body.cut(cq.Workplane("XY", origin=(c, c, -P.FOOT_H)).circle(r).circle(r - 1.6).extrude(1.2))
-    body = body.cut(m5_cut((0, 24, -P.FOOT_H), (0, 0, 1), 7.5, reach=P.FOOT_H + 1))
+    body = body.cut(m5_cut((0, 24, -P.FOOT_H), (0, 0, 1), 7.0, reach=P.FOOT_H + 1))
     return body.union(box(14, 30, -2.6, 2.6, -1, 3.0).edges(">Z").chamfer(0.6)).clean()
 
 
@@ -582,6 +582,46 @@ def mcu_parts() -> list[Part]:
     return out
 
 
+# =============================================================================
+# Bed MOSFET module on the front face of the crossmember, right of the PSU, terminals facing the front
+# =============================================================================
+MOS_XZ = (95.0, 52.0)                           # board centre
+MOS_M5_X = (49.0, 141.0)                        # outside the board, so the plate bolts on with the board fitted
+MOS_Y1 = P.BASE_CROSS_Y - HE - 0.2              # back of the plate
+MOS_Y0 = MOS_Y1 - 5.0                           # front of the plate
+MOS_STAND = 6.0
+MOS_HOLE_A, MOS_HOLE_B = (27.0, 21.5), (31.4, 18.9)   # half spacings of the 54 x 43 and 62.8 x 37.8 mm hole patterns
+
+
+@lru_cache(maxsize=None)
+def mosfet_mount() -> cq.Workplane:
+    """Plate with four slotted standoffs that take both common 25 A module patterns. Prints flat on its back."""
+    xc, zc = MOS_XZ
+    b = box(MOS_M5_X[0] - 8, MOS_M5_X[1] + 8, MOS_Y0, MOS_Y1, P.EXT + 0.5, 77.0).edges("|Y").chamfer(3)
+    (ax, az), (bx, bz) = MOS_HOLE_A, MOS_HOLE_B
+    ln, ang = math.hypot(bx - ax, bz - az), math.degrees(math.atan2(bz - az, bx - ax))
+    for sx in (-1, 1):
+        for sz in (-1, 1):
+            x, z, a = xc + sx * (ax + bx) / 2, zc + sz * (az + bz) / 2, ang * sx * sz
+
+            def slot(d, y0, y1):
+                return cq.Workplane("XY").slot2D(ln + d, d).extrude(y1 - y0).rotate((0, 0, 0), (0, 0, 1), a)\
+                    .rotate((0, 0, 0), (1, 0, 0), 90).translate((x, y1, z))
+
+            b = b.union(slot(8.0, MOS_Y0 - MOS_STAND, MOS_Y0 + 0.5))
+            b = b.cut(slot(P.M3_CLEAR_D, MOS_Y0 - 20, MOS_Y1 + 1)).cut(slot(5.8, MOS_Y1 - 3.4, MOS_Y1 + 1))
+    for x in MOS_M5_X:
+        b = b.cut(m5_cut((x, MOS_Y0, P.BASE_CROSS_Z), (0, 1, 0), 1.0, reach=6))
+    return b.clean()
+
+
+def mosfet_module() -> cq.Workplane:
+    """Envelope covering both common boards (60 x 50 and 70 x 45 mm), 33 mm deep over the heatsink."""
+    x, z = MOS_XZ
+    y = MOS_Y0 - MOS_STAND
+    return box(x - 35, x + 35, y - 33, y, z - 25, z + 25)
+
+
 # =============================================================================
 # Spool holder, spool mock-up and reverse-Bowden guide (right-rear column / right top beam)
 # =============================================================================
@@ -595,6 +635,8 @@ SP_YF = P.Y_REAR_COL - HE                       # column face the holder bolts t
 SP_FL = 8.0                                     # bolting flange thickness
 SP_M5_Z = (SP_AXIS_Z - 58.5, SP_AXIS_Z + 49.5)
 SP_HUB_R = 29.0
+SP_FOOT_Y = (4.0, 60.0)                         # two M5 down into the right bottom Y beam: stops the column twisting
+SP_FOOT_T = 10.0                                # 5 mm counterbore + 5 mm grip
 TOL_KEY = 0.15                                  # T-slot key clearance per side
 SP_LIP_R = 25.0                                 # 50 mm lip passes the 55 mm bore, then stands 6 mm proud of the mandrel
 
@@ -630,10 +672,17 @@ def spool_holder() -> cq.Workplane:
     x, k = P.X_RIGHT_COL, P.EXT_SLOT / 2 - TOL_KEY
     key = prism_xy([(x - k, SP_YF - 1), (x + k, SP_YF - 1), (x + k, SP_YF), (x + k - 1.5, SP_YF + 1.5), (x - k + 1.5, SP_YF + 1.5), (x - k, SP_YF)],
                    SP_AXIS_Z - 45, SP_AXIS_Z + 36)     # sits in the T-slot and stops the bracket rotating
-    b = union_all(arm.cut(window), flange, key, core)
+    # leg to the bottom beam; right edge stays 1 mm in front of the crossmember, then rises over the cleat
+    zf, corner = P.EXT, (P.BASE_CROSS_Y - HE - 1.0, 52.0)
+    leg = prism_yz([(SP_FOOT_Y[0] + 9, zf), (corner[0], zf), corner, _tangent(corner, c, SP_HUB_R, -1),
+                    _tangent((SP_FOOT_Y[0] + 9, zf + SP_FOOT_T), c, SP_HUB_R, 1), (SP_FOOT_Y[0] + 9, zf + SP_FOOT_T)], SP_AX0, SP_AX1)
+    foot = box(SP_AX0, SP_AX1, SP_FOOT_Y[0] - 9, corner[0], zf, zf + SP_FOOT_T)
+    b = union_all(arm.cut(window), flange, key, core, leg, foot)
     b = b.cut(rod_dir((SP_AX0 - 1, *c), 26.0, 200, (1, 0, 0)))
     for z in SP_M5_Z:
         b = b.cut(m5_cut((x, SP_YF - SP_FL, z), (0, 1, 0), 2.5, reach=SP_FL + 1))
+    for y in SP_FOOT_Y:                               # the rear screw drops and is driven through a bore in the leg
+        b = b.cut(cyl(x, y, zf - 1, zf + 30, P.M5_CLEAR_D)).cut(cyl(x, y, zf + SP_FOOT_T - 5.0, 160, P.M5_COUNTERBORE_D))
     return b.clean()
 
 
@@ -756,7 +805,7 @@ def _frame_screws() -> list[Part]:
         for c in CORNERS:
             for i, s in enumerate(local):
                 add(f"bracket_{lvl}_{c}_{i + 1}", at_corner(s, c))
-    foot = m5_screw((0, 24, -P.FOOT_H), (0, 0, 1), 7.5, 9)
+    foot = m5_screw((0, 24, -P.FOOT_H), (0, 0, 1), 7.0, 10)
     for c in CORNERS:
         add(f"foot_{c}", at_corner(foot, c))
     y0 = P.BASE_CROSS_Y + HE
@@ -770,6 +819,10 @@ def _frame_screws() -> list[Part]:
         add(f"tray_rear_{i + 1}", m5_screw((x, P.Y_REAR_COL, TRAY_TOP), (0, 0, -1), TRAY_TOP - P.EXT - 5.0, 10))
     for i, x in enumerate(MCU_BOLT_X):
         add(f"mcu_tray_{i + 1}", m5_screw((x, P.BASE_CROSS_Y, P.MCU_Z_RANGE[0] + 5), (0, 0, -1), 1.0, 8))
+    for i, y in enumerate(SP_FOOT_Y):
+        add(f"spool_holder_foot_{i + 1}", m5_screw((P.X_RIGHT_COL, y, P.EXT + SP_FOOT_T), (0, 0, -1), 5.0, 10))
+    for i, x in enumerate(MOS_M5_X):
+        add(f"mosfet_mount_{i + 1}", m5_screw((x, MOS_Y0, P.BASE_CROSS_Z), (0, 1, 0), 1.0, 8))
     for i, z in enumerate(SP_M5_Z):
         add(f"spool_holder_{i + 1}", m5_screw((P.X_RIGHT_COL, SP_YF - SP_FL, z), (0, 1, 0), 2.5, 10))
     for i, y in enumerate(PG_M5_Y):
@@ -796,6 +849,8 @@ def _frame_cached() -> tuple:
         ("electronics_tray_mcu", electronics_tray_mcu(), "printed_dark", True),
         ("mcu_fan_bracket", mcu_fan_bracket(), "printed_accent", True),
         ("iec_inlet_mount", iec_mount(), "printed_dark", True),
+        ("mosfet_mount", mosfet_mount(), "printed_dark", True),
+        ("bed_mosfet_module", mosfet_module(), "motor", False),
         ("spool_holder_bambu", spool_holder(), "printed_dark", True),
         ("ptfe_guide_bracket", ptfe_guide_bracket(), "printed_accent", True),
         ("filament_strand_1_75", filament_strand(), "printed_accent", False),
@@ -830,6 +885,7 @@ def frame_printables() -> dict[str, tuple[cq.Workplane, tuple[float, float, floa
         "electronics_tray_mcu": (electronics_tray_mcu(), (0, 0, 0), 1),
         "mcu_fan_bracket": (mcu_fan_bracket(), (180, 0, 0), 1),
         "iec_inlet_mount": (iec_mount(), (-90, 0, 0), 1),
+        "mosfet_mount": (mosfet_mount(), (-90, 0, 0), 1),
         "spool_holder_bambu": (spool_holder(), (0, -90, 0), 1),
         "ptfe_guide_bracket": (ptfe_guide_bracket(), (0, 0, 0), 1),
     }
diff --git a/cad/hw_lib.py b/cad/hw_lib.py
index 170e131..b543ddb 100644
--- a/cad/hw_lib.py
+++ b/cad/hw_lib.py
@@ -89,9 +89,10 @@ def shcs_z(x, y, d, seat_z, length) -> cq.Workplane:
 
 def bhcs(axis: str, x, y, z, d, length) -> cq.Workplane:
     """Button-head screw. (x,y,z) = underside of head; axis = direction the SHANK points."""
-    h = 0.55 * d
-    s = CZ(0, 0, 0.92 * d, 0, h).edges(">Z").fillet(0.4 * h).union(CZ(0, 0, d / 2, -length, 0))
-    s = s.cut(HEXZ(0, 0, 0.6 * d, h * 0.4, h + 1))
+    # real heads: M5 = ISO 4762 socket head 8.5 x 5.0, M3 = ISO 7380 button 5.7 x 1.65
+    hd, h, af = {5: (8.5, 5.0, 4.0), 3: (5.7, 1.65, 2.0)}.get(d, (1.84 * d, 0.55 * d, 0.6 * d))
+    s = CZ(0, 0, hd / 2, 0, h).edges(">Z").chamfer(0.08 * d).union(CZ(0, 0, d / 2, -length, 0))
+    s = s.cut(HEXZ(0, 0, af, h * 0.45, h + 1))
     rot = {"-Z": None, "+Z": ((1, 0, 0), 180), "+Y": ((1, 0, 0), 90), "-Y": ((1, 0, 0), -90),
            "-X": ((0, 1, 0), 90), "+X": ((0, 1, 0), -90)}[axis]
     if rot:
@@ -100,7 +101,7 @@ def bhcs(axis: str, x, y, z, d, length) -> cq.Workplane:
 
 
 def m5_nut_z(x, y, z0) -> cq.Workplane:
-    return HEXZ(x, y, 8.0, z0, z0 + 4.0).cut(CZ(x, y, 2.5, z0 - 1, z0 + 5))
+    return HEXZ(x, y, 8.0, z0, z0 + 5.0).cut(CZ(x, y, 2.5, z0 - 1, z0 + 6))   # DIN 985 nyloc
 
 
 # --------------------------------------------------------------------------- 2020 extrusion
diff --git a/cad/params.py b/cad/params.py
index f1ec977..1b75b45 100644
--- a/cad/params.py
+++ b/cad/params.py
@@ -74,7 +74,7 @@ Y_RAIL_BASE_Z = FRAME_Z                # 440.0
 Y_CARR_TOP_Z = Y_RAIL_BASE_Z + CARR_ASSY_H  # 453.0
 
 # X beam: 400 mm long 2020 extrusion spanning X = -200..+200
-X_BEAM_LEN = 400.0
+X_BEAM_LEN = 399.0
 X_BEAM_CENTER_Z = 450.0                # spans Z = 440..460 (clears Y rails at X=+-220)
 X_RAIL_BASE_Y_OFFSET = -EXT / 2        # -10.0 from X_BEAM_Y (mounted on front -Y face of X beam)
 X_CARR_FRONT_Y_OFFSET = X_RAIL_BASE_Y_OFFSET - CARR_ASSY_H  # -23.0 from X_BEAM_Y
@@ -175,7 +175,7 @@ Z_MOTOR_PLATE_Z = (20.0, 26.0)
 
 Z_LOWER_CLAMP_TOP_Z = 32.0
 Z_UPPER_CLAMP_Z = (408.0, 420.0)
-Z_SCREW_SUPPORT_TOP_Z = 34.0
+Z_SCREW_SUPPORT_TOP_Z = 40.0
 
 # Bed stack dimensions
 BED_PLATE_X = 310.0
@@ -215,14 +215,14 @@ MCU_Z_RANGE = (40.0, 60.0)
 IEC_FLANGE = (58.0, 48.0)
 IEC_CUTOUT = (47.0, 27.5)
 
-# Bambu Lab Reusable Filament Spool Compatibility (mounted on right rear vertical column)
+# Bambu Lab Reusable Filament Spool Compatibility (braced between right rear column and right bottom beam)
 SPOOL_OD = 200.0                       # Bambu Lab standard spool OD
 SPOOL_WIDTH = 68.0                     # Bambu Lab reusable spool width (67.6 mm nominal)
 SPOOL_BORE_ID = 55.0                   # Bambu Lab center bore (55 mm)
 SPOOL_MANDREL_OD = 38.0                # Printed roller mandrel OD (fits 55 mm bore with easy drop-on)
 SPOOL_MANDREL_LEN = 76.0               # Usable length between frame standoff and end retention lip
-SPOOL_MOUNT_Y = 130.0                  # Right-rear column zone (spool spans Y=+30..+230)
-SPOOL_MOUNT_Z = 290.0                  # Spool spans Z=190..390 (clears floor and top Y rail)
+SPOOL_MOUNT_Y = 100.0                  # spool spans Y = 0..+200, rear tangent under the filament guide
+SPOOL_MOUNT_Z = 115.0                  # spool spans Z = 15..215
 SPOOL_MASS_LOADED_G = 1250.0           # 1 kg filament + 250 g Bambu reusable spool
 
 # ---------------------------------------------------------------------------
diff --git a/cad/toolhead.py b/cad/toolhead.py
index 679fa14..27b7eb6 100644
--- a/cad/toolhead.py
+++ b/cad/toolhead.py
@@ -40,9 +40,10 @@ CD2 = (_STAGES[1][0] + _STAGES[1][1]) * MOD / 2       # 13.5
 DRV = (4.5, 508.0)                                    # drive-gear shaft (u, z)
 CMP = (2.5, DRV[1] + math.sqrt(CD2 ** 2 - 2.0 ** 2))  # compound-gear shaft
 MOT = (-10.3, CMP[1] - math.sqrt(CD1 ** 2 - (CMP[0] + 10.3) ** 2))   # motor shaft
-_E = P.NEMA14_HOLE_PITCH / 2 / math.sqrt(2)
-MOTOR_EARS = [(MOT[0] - _E, MOT[1] - _E), (MOT[0] + _E, MOT[1] + _E)]
-GEARBOX_SCREWS = [MOTOR_EARS[0], (12.6, 499.0)]       # lower ear screw also clamps the gearbox
+EAR_A = math.radians(64.0)                            # ear line from +u: the upper ear clears the 44T bay, so both ears get an insert
+_EU, _EZ = (P.NEMA14_HOLE_PITCH / 2 * f(EAR_A) for f in (math.cos, math.sin))
+MOTOR_EARS = [(MOT[0] - _EU, MOT[1] - _EZ), (MOT[0] + _EU, MOT[1] + _EZ)]     # (-19.9, 497.4), (-0.7, 536.7)
+GEARBOX_SCREWS = [*MOTOR_EARS, (12.6, 499.0)]         # both ear screws also clamp the gearbox
 BODY_REAR = 16.6
 PLATE_REAR = 20.2
 BODY_TOP = 536.0
@@ -96,13 +97,13 @@ def backplate() -> cq.Workplane:
         for z in (P.X_BEAM_CENTER_Z - P.CARR_BOLT_Y / 2, P.X_BEAM_CENTER_Z + P.CARR_BOLT_Y / 2):
             cuts += [CY(u, z, P.M3_CLEAR_D / 2, 0, 30), CY(u, z, P.M3_COUNTERBORE_D / 2, -20, CARR_W - 5)]
     for u in (-12.0, 12.0):                                            # fan screws, self-tapping
-        cuts.append(CY(u, FAN_Z + 12, 1.25, front - 1, -5.0))
+        cuts.append(CY(u, FAN_Z + 12, 1.05, front - 1, -5.0))
     for u, w in EXTR_SCREWS:
         cuts.append(CZ(u, w, P.M3_INSERT_D / 2, DECK - 4.6, DECK + 1))
     for u in (-4.2, 4.2):                                              # Klicky mount inserts
         cuts.append(CZ(u, 14.6, P.M3_INSERT_D / 2, 430, 440.5))
     for u, w in DUCT_SCREWS:
-        cuts.append(CZ(u, w, P.M3_INSERT_D / 2, 430, 440.6))
+        cuts.append(CZ(u, w, P.M3_INSERT_D / 2, 430, 441.4))
     cuts.append(CX(*BL_HOLES[0], P.M3_INSERT_D / 2, 11.8, 20))
     cuts.append(CY(*COWL_MAGNETS[2], MAG_R, -13, -12.0 + MAG_H))
     # belt slots: straight entry on the pitch line, 90 deg wrap, toothed leg running forward
@@ -135,10 +136,11 @@ def extruder_body() -> cq.Workplane:
     r2 = _STAGES[1][0] * MOD / 2 + MOD + 0.5            # 37T tip radius + clearance
     r3 = _STAGES[1][1] * MOD / 2 + MOD + 0.5            # 17T tip radius + clearance
     outline = [(-17, DECK), (16.4, DECK), (16.4, BODY_TOP - 1.5), (14.9, BODY_TOP), (-15.5, BODY_TOP), (-17, BODY_TOP - 1.5)]
-    eu, ez = MOTOR_EARS[0]
+    (eu, ez), (fu, fz) = MOTOR_EARS
+    boss = CY(eu, ez, 4.2, 9.0, BODY_REAR).cut(B(-40, 40, 0, 40, 480, DECK + .1))     # flat over the backplate deck
     body = PY(outline, -12.0, BODY_REAR).edges("<Y").chamfer(0.8)
-    body = fuse(body, CY(*MOT, 12.5, 9.0, BODY_REAR), CY(eu, ez, 4.2, 9.0, BODY_REAR),
-                PY([(-16, DECK + .8), (eu, ez - 4.2), (eu - 3, ez + 3), (-16, 520)], 9.0, BODY_REAR),
+    body = fuse(body, CY(*MOT, 12.5, 9.0, BODY_REAR), boss, CY(fu, fz, 4.2, 10.5, BODY_REAR),
+                PY([(-16, DECK + .8), (eu, DECK + .8), (eu - 3, ez + 3), (-16, 520)], 9.0, BODY_REAR),
                 B(10.7, 16.4, -18.9, -11.0, 516.5, 526.7, 1.0, "|X"))   # blower arm
     cuts = [
         B(-17.1, 9.6, -5.9, 4.4, 502.6, 515.6),                       # gear + lever bay, open to the left
@@ -170,7 +172,7 @@ def motor_plate() -> cq.Workplane:
     outline = [(-8, 495.0), (13.4, 495.0), (16.4, 498), (16.4, BODY_TOP - 1.5), (14.9, BODY_TOP), (-15.5, BODY_TOP), (-17, BODY_TOP - 1.5)]
     body = fuse(PY(outline, BODY_REAR, PLATE_REAR), CY(*MOT, 18.0, BODY_REAR, PLATE_REAR), _ears(4.2, BODY_REAR, PLATE_REAR))
     cuts = [CY(*MOT, 8.2, BODY_REAR - 1, PLATE_REAR + 1), CY(*CMP, 1.55, BODY_REAR - 1, PLATE_REAR - 0.8)]
-    cuts += [CY(u, z, P.M3_CLEAR_D / 2, BODY_REAR - 1, PLATE_REAR + 1) for u, z in MOTOR_EARS + GEARBOX_SCREWS[1:]]
+    cuts += [CY(u, z, P.M3_CLEAR_D / 2, BODY_REAR - 1, PLATE_REAR + 1) for u, z in GEARBOX_SCREWS]
     return carve(body, *cuts)
 
 
@@ -313,7 +315,7 @@ def drivetrain() -> list[Part]:
         ("gear_compound", _gear(*CMP, 13.2, 16.2, st1[0], 1.5).union(_gear(*CMP, 9.8, 13.3, st2[1], 1.5)), "brass", False),
         ("compound_pin", CY(*CMP, 1.5, 5.4, 19.2), "steel", False),
         ("gear_motor_pinion", _gear(*MOT, 13.2, 16.3, st1[1], 1.25), "brass", False),
-        ("lever_pivot_screw", bhcs("+Y", PIVOT[0], -9.4, PIVOT[1], 3, 17), "steel", False),
+        ("lever_pivot_screw", bhcs("+Y", PIVOT[0], -9.4, PIVOT[1], 3, 16), "steel", False),
         ("tension_spring", CX(*TS, 3.0, -21.4, -13.6).cut(CX(*TS, 2.2, -22, -13)), "steel", False),
         ("tension_thumbscrew", knob.union(CX(*TS, 1.5, -21.5, -3.0)), "printed_accent", False),
     ]
@@ -325,9 +327,9 @@ def drivetrain() -> list[Part]:
     for k in (6, 10, 14):
         can = can.cut(CY(*MOT, r + 1, y0 + k, y0 + k + .4).cut(CY(*MOT, r - .5, y0, y1)))
     a, b = MOTOR_EARS
-    d = 3.6 / math.sqrt(2)
+    du, dz = 3.6 * math.sin(EAR_A), 3.6 * math.cos(EAR_A)
     face = fuse(CY(*MOT, r, y0, y0 + 2), _ears(3.6, y0, y0 + 2), CY(*MOT, 8.0, y0 - 2, y0 + 0.1),
-                PY([(a[0] + d, a[1] - d), (b[0] + d, b[1] - d), (b[0] - d, b[1] + d), (a[0] - d, a[1] + d)], y0, y0 + 2))
+                PY([(a[0] + du, a[1] - dz), (b[0] + du, b[1] - dz), (b[0] - du, b[1] + dz), (a[0] - du, a[1] + dz)], y0, y0 + 2))
     face = carve(face, *[CY(u, z, 1.6, y0 - 1, y0 + 3) for u, z in MOTOR_EARS], CY(*MOT, 2.6, y0 - 3, y0 + 3))
     collet = fuse(CZ(0, 0, 4.35, BODY_TOP - 6, BODY_TOP), CZ(0, 0, 5.4, BODY_TOP, BODY_TOP + 2.4),
                   CZ(0, 0, 3.6, BODY_TOP + 2.3, BODY_TOP + 5), CZ(0, 0, 4.8, BODY_TOP + 4.9, BODY_TOP + 6.2))
@@ -425,7 +427,8 @@ def klicky_dock() -> cq.Workplane:
               (x - 12, yb - 8)], 421.5, ztop)
     ribs = [PX([(y + 10, 421.6), (yb - .1, 408), (yb - .1, 421.6)], x + s * 9 - 2, x + s * 9 + 2) for s in (-1, 1)]
     body = fuse(fork, arm, B(x - 22, x + 22, yb - 5, yb, 420.5, 439.5, 1.5, "|Y"), B(x - 12, x + 12, yb - 5, yb, 407.9, 421.6), *ribs)
-    body = body.cut(B(x - 6, x + 6, y + 16, yb - 14, 400, 450, 3.0, "|Z"))          # lightening window
+    body = body.union(PZ([(x - 19.9, y + 10.5), (x + 19.9, y + 10.5), (x + 19.9, y + 11), (x + 12, y + 18.9), (x - 12, y + 18.9), (x - 19.9, y + 11)], 421.5, ztop))   # 45 deg leads, prints without supports
+    body = body.union(PX([(y + 10.5, 419.5), (y + 11, 419.5), (y + 13.1, 421.6), (y + 10.5, 421.6)], x - 12, x + 12))
     cuts = [B(x - 14.0, x + 14.0, y - 10, y + 6.1, KL_Z - 4.7, 450),               # probe deck
             B(x - 16.4, x + 16.4, y - 10, y + 5.5, KL_Z - 4.8, KL_Z - 2.1),       # wing grooves
             B(x - 9.2, x + 9.2, y - 10, y + 5.6, 410, 440)]                       # switch relief
@@ -469,7 +472,7 @@ def build_toolhead(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NOM
     for i, u in enumerate((-12.0, 12.0)):
         add(f"m2p5_fan_{i}", bhcs("+Y", u, FAN_REAR - 10, FAN_Z + 12, 2.5, 16), "steel")
     for i, (u, w) in enumerate(DUCT_SCREWS):
-        add(f"m3_duct_{i}", bhcs("+Z", u, w, 432.6, 3, 7), "steel")
+        add(f"m3_duct_{i}", bhcs("+Z", u, w, 432.6, 3, 8), "steel")
 
     at = (nozzle_x, nozzle_y, 0)
     parts = [(n, w.translate(at), c, pr) for n, w, c, pr in parts]
diff --git a/cad/verify_frame_z.py b/cad/verify_frame_z.py
index 39ab9fa..52e0100 100644
--- a/cad/verify_frame_z.py
+++ b/cad/verify_frame_z.py
@@ -23,7 +23,7 @@ from frame import (
     EXPORT_DIR, SHELL_T, SP_AXIS_Z, SP_LIP_R, SP_X0, SP_XC, SP_Z, STL_DIR, build_frame, frame_printables,
 )
 from z_stage import (
-    BED_HOLE_D, BUMP_Z, COLLAR_H, NUT_FLOAT, NUT_HOLE_D, SLOT_UPPER, STATIONS, Z_STOP_PRINT, bed_frame_z, build_z_stage,
+    BED_HOLE_D, BED_SPOT_H, BUMP_Z, COLLAR_H, NUT_FLOAT, NUT_HOLE_D, SLOT_UPPER, STATIONS, Z_STOP_PRINT, bed_frame_z, build_z_stage,
     carriage_names, z_belt_pitch_length, z_stage_printables,
 )
 
@@ -182,9 +182,9 @@ def main() -> int:
         w = max(top[f"M3_nut_float_{s}_{i}"][0].translate(cq.Vector(slack * 0.98 * math.cos(a), slack * 0.98 * math.sin(a), 0)).intersect(y).Volume()
                 for i in range(1, 5) for a in (k * math.pi / 4 for k in range(8)))
         check(v < VOL_TOL and w < VOL_TOL, f"{s} nut floats +/-{NUT_FLOAT} in 16 directions, its screws +/-{slack:.1f} in 8: overlap {max(v, w):.4f} mm3")
-        b, c = top[f"bearing_608zz_{s}"][1], top[f"lock_collar_t8_8x14x7_{s}"][1]
-        check(abs(b.zmax - c.zmin) < 1e-3 and abs(c.zlen - COLLAR_H) < 1e-3 and abs(c.xlen - 14) < 1e-3,
-              f"{s} T8 lock collar 8x14x7 sits on the 608ZZ: Z={c.zmin:.1f}..{c.zmax:.1f}")
+        b, c = top[f"shim_8x12x05_{s}_2"][1], top[f"lock_collar_t8_8x14x7_{s}"][1]
+        check(abs(b.zmax - c.zmin) < 1e-3 and abs(b.zmin - top[f"bearing_608zz_{s}_2"][1].zmax) < 1e-3 and abs(c.zlen - COLLAR_H) < 1e-3 and abs(c.xlen - 14) < 1e-3,
+              f"{s} T8 lock collar 8x14x7 sits on the shim over the 608ZZ pair: Z={c.zmin:.1f}..{c.zmax:.1f}")
     for s, ax in (("front_left", (1, 0, 0)), ("front_right", (1, 0, 0)), ("rear", (0, 1, 0))):
         c = top[f"z_upper_clamp_{s}"][0]
         bolts = [n for n in top if n.startswith("M5_z_upper_" + {"front_left": "FL", "front_right": "FR", "rear": "rear"}[s])]
@@ -193,7 +193,7 @@ def main() -> int:
     plate = top["heated_bed_plate"][0]
     cones = [f for f in plate.Faces() if f.geomType() == "CONE" and any(
         math.hypot(f.Center().x - x, f.Center().y - y) < 6 for x, y in ((P.BED_CENTER_X + a, P.BED_CENTER_Y + b) for a, b in P.BED_HOLES_REL))]
-    holes_ok = sum(abs(f.BoundingBox().xlen - BED_HOLE_D) < 1e-3 and abs(f.BoundingBox().zlen - P.BED_PLATE_THK) < 1e-3
+    holes_ok = sum(abs(f.BoundingBox().xlen - BED_HOLE_D) < 1e-3 and abs(f.BoundingBox().zlen - (P.BED_PLATE_THK - BED_SPOT_H)) < 1e-3
                    for f in plate.Faces() if f.geomType() == "CYLINDER")
     check(holes_ok == 4 and not cones, f"heated plate: {holes_ok} straight {BED_HOLE_D} mm through-holes, {len(cones)} countersinks")
     grow = 23.5e-6 * 85 * 120                   # 15 -> 100 C at a hole 120 mm from the centre, per axis
diff --git a/cad/xy_gantry.py b/cad/xy_gantry.py
index 4cd3bd8..824295e 100644
--- a/cad/xy_gantry.py
+++ b/cad/xy_gantry.py
@@ -28,7 +28,7 @@ import math
 
 import cadquery as cq
 
-from hw_lib import (B, CX, CY, CZ, HEXY, HEXZ, P, PZ, Part, bhcs, carve, extrusion_x, fuse, gt2_wheel,
+from hw_lib import (B, CX, CY, CZ, HEXY, HEXZ, P, PX, PZ, Part, bhcs, carve, extrusion_x, fuse, gt2_wheel,
                     m5_nut_z, mgn12_rail, mgn12h_carriage, mirror_x, nema17, shcs_z)
 
 # --------------------------------------------------------------------------- derived constants
@@ -59,31 +59,34 @@ X_BEAM_Y_MAX = 174.0                                # brief: verify here
 X_STOP = 150.2                                       # |nozzle X| where the X carriage meets the printed bumper
 BUMPER_X = X_STOP + P.CARR_LEN / 2                   # 172.9, bumper face
 MOUNT_PLATE_T = 8.6                                  # A/B motor plate thickness (creep: was 4.4 on the right)
-MOTOR_A_Z = P.AB_MOTOR_Z_RANGE
 _B_TOP = P.BELT_LOWER_Z - P.BELT_W / 2 - 0.6         # 442.4, just under belt B
 MOTOR_B_DROP = P.AB_MOTOR_Z_RANGE[1] - (_B_TOP - MOUNT_PLATE_T)      # 4.2
 MOTOR_B_Z = tuple(z - MOTOR_B_DROP for z in P.AB_MOTOR_Z_RANGE)      # 393.8 .. 433.8
+MOTOR_A_Z = MOTOR_B_Z                                # same height, so both plates pass a tongue under the X beam
+PLATE_A_T = MOUNT_PLATE_T + MOTOR_B_DROP             # 12.8: left plate top stays at 446.6
+TONGUE_TOP = P.FRAME_Z - 0.7                         # 439.3, under the X beam (Z 440)
+FRONT_SCREW = (183.5, 3.8)                           # Y of the two front motor screws, plastic under their heads
 MOTOR_SEAT = 6.0                                     # plastic under the motor screw heads
-TENSION_RANGE = (-1.9, 3.0)                          # idler slide in Y: forward (tightens) limited by the front beam
+TENSION_RANGE = (-1.9, 2.0)                          # idler slide in Y: forward (tightens) limited by the front beam
 
 
 # --------------------------------------------------------------------------- printed parts (LEFT hand)
-def ab_motor_mount(z0: float) -> cq.Workplane:
+def ab_motor_mount(z0: float, plate_t: float = MOUNT_PLATE_T) -> cq.Workplane:
     """Rear-left bracket for a motor whose front face is at z0."""
-    zb, plate_top = P.FRAME_Z, z0 + MOUNT_PLATE_T
+    zb, plate_top = P.FRAME_Z, z0 + plate_t
     xo, yo = -P.INNER_X / 2, P.INNER_Y / 2          # inner faces of the top beams (-210, 220)
     y_front = X_BEAM_Y_MAX + P.EXT / 2 + 1.2        # stay behind the X beam at Y max
     pad = zb + 8
     xin = -163.0
     body = fuse(
         B(xo + 4.7, xin, y_front, yo - .1, z0, plate_top),
+        B(xo + .2, xin, 178.6, y_front + .1, z0, TONGUE_TOP),                 # tongue under the X beam, takes the front screws
         B(xo + .2, xo + 5, 198, yo - .1, z0, plate_top),
         PZ([(-230, yo - 6), (-140, yo - 6), (-140, 236), (-144, 240), (-226, 240), (-230, 236)], zb, pad)
         .cut(B(-206, xin, 200, yo, zb - 1, pad + 1)),
         B(-230, -201.5, 201.5, yo + 1, zb, pad),
         B(-204, xin - .1, 209.0, 224, plate_top - 1, pad + 4),                # root rib: 12 mm section over the beam edge
-        B(-MX + 21.2, xin + .4, 178.6, yo - .1, z0 - 34, z0 + 1.2),          # inner cradle wall
-        B(xin - .6, -140, yo - 6, yo - .1, 420.4, pad),                       # tab on inner beam face
+        PX([(178.6, z0 + 1.2), (yo - .1, z0 + 1.2), (yo - .1, z0), (yo - 34.1, z0 - 34), (178.6, z0 - 34)], -MX + 21.2, xin + .4),   # cradle wall, 45 deg lower edge
         PZ([(-205.2, 202), (-208.8, 202), (-208.8, 236), (-205.2, 236)], pad - .1, 453),
         cq.Workplane("YZ").polyline([(y_front + .6, plate_top - 1), (y_front + .6, plate_top + 1.5), (yo, 453),
                                      (236, 453), (236, plate_top - 1)]).close().extrude(3.6).translate((xin - 3.6, 0, 0)),
@@ -95,18 +98,19 @@ def ab_motor_mount(z0: float) -> cq.Workplane:
     cuts = [CZ(-MX, MY, P.NEMA17_PILOT_D / 2 + .1, z0 - 1, 470)]
     for sx in (-q, q):
         cuts += [CZ(-MX + sx, MY + q, P.M3_CLEAR_D / 2, z0 - 1, 470),
-                 CZ(-MX + sx, MY + q, P.M3_COUNTERBORE_D / 2, z0 + MOTOR_SEAT, 470)]
+                 CZ(-MX + sx, MY + q, P.M3_COUNTERBORE_D / 2, z0 + MOTOR_SEAT, 470),
+                 CZ(-MX + sx, FRONT_SCREW[0], P.M3_CLEAR_D / 2, z0 - 1, 470),
+                 CZ(-MX + sx, FRONT_SCREW[0], P.M3_COUNTERBORE_D / 2, z0 + FRONT_SCREW[1], 470)]
     for x, y in MOTOR_MOUNT_M5:
         cuts += [CZ(x, y, P.M5_CLEAR_D / 2, zb - 1, 470), CZ(x, y, P.M5_COUNTERBORE_D / 2 + .3, pad - 3, 470)]
-    cuts += [CY(-151.5, P.Z_TOP_BEAM, P.M5_CLEAR_D / 2, 200, 230)]
-    for z in (z0 - 27, z0 - 17, z0 - 7):                                                 # motor cooling slots
-        cuts.append(B(-170, -160, 186, 212, z - 2, z + 2, 1.2, "|X"))
+    for z, y1 in ((z0 - 17, 195), (z0 - 7, 205)):                          # motor cooling slots, clear of the sloped edge
+        cuts.append(B(-170, -160, 185, y1, z - 2, z + 2, 1.2, "|X"))
     body = carve(body, *cuts)
     # keep everything out of the frame beams
     return body.cut(B(-231, xo + .05, 170, 241, 400, zb)).cut(B(-231, -130, yo - .05, 241, 400, zb)).clean()
 
 
-MOTOR_MOUNT_M5 = [(-196.0, P.Y_REAR_COL), (-172.0, P.Y_REAR_COL), (P.X_LEFT_COL, 210.0)]
+MOTOR_MOUNT_M5 = [(-196.0, P.Y_REAR_COL), (-172.0, P.Y_REAR_COL), (P.X_LEFT_COL, 210.0), (-150.0, P.Y_REAR_COL)]
 FRONT_MOUNT_M5 = [(P.X_LEFT_COL, -211.0), (-160.0, P.Y_FRONT_COL), (-143.0, P.Y_FRONT_COL)]
 TB_TOP, TB_BOT = 471.0, 432.0
 TS_Z = 466.0
@@ -126,8 +130,9 @@ def front_idler_mount() -> cq.Workplane:
     body = body.edges(cq.selectors.BoxSelector((-217, -241, 446), (-170, -239, 475))).chamfer(2.0)
     # gusset ribs on the ear, forward of the crossing belt
     body = body.union(PY_rib(-171.5, -152, -240, -236.2, 447, 470))
-    cuts = [B(-209 - g, -207, -230, -200, 464 - g, 468 + g), B(-179.5, -177.5 + g, -230, -200, 464 - g, 468 + g),
-            CY(-FX, TS_Z, P.M5_CLEAR_D / 2, -245, -220), CY(-FX, TS_Z, P.M5_COUNTERBORE_D / 2 + .3, -245, -236)]
+    body = body.union(B(-207.5, -205.25, -228.5, -204.6, 464, 468))        # guide key for the groove in the tensioner block
+    cuts = [B(-179.5, -177.5 + g, -230, -200, 464 - g, 468 + g),
+            CY(-FX, TS_Z, P.M5_CLEAR_D / 2, -245, -220), CY(-FX, TS_Z, P.M5_COUNTERBORE_D / 2 + .3, -245, -237)]
     for x, y in FRONT_MOUNT_M5:
         cuts += [CZ(x, y, P.M5_CLEAR_D / 2, zb - 1, 480), CZ(x, y, P.M5_COUNTERBORE_D / 2 + .3, 444, 480)]
     return carve(body, *cuts)
@@ -140,21 +145,28 @@ def PY_rib(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
 
 
 def front_tensioner_block() -> cq.Workplane:
-    x0, x1, yr = -207.0, -179.5, -204.6
+    """C-clevis for the two front idlers. Prints flat on its outboard (-X) face without supports, so the wall and both
+    arms are laid down as continuous loops in the plane of the belt pull. The outboard guide is a groove (key on the mount)."""
+    x0, xw, x1, yr, r = -207.0, -199.5, -179.5, -204.6, 3.0
+    zb1, zt0 = IDL_LO - .55, IDL_HI + .75                                  # idler bay, 441.2 / 461.0
     body = fuse(
-        B(x0, x1, -224, yr, IDL_HI + .75, TB_TOP),
-        B(x0, -199, -217.4, yr, TB_BOT, TB_TOP), B(x0, -199, -218.9, yr, IDL_LO - .55, TB_TOP),
-        B(x0, x1, -217.4, yr, TB_BOT, IDL_LO - .55),
+        B(x0, x1, -225, yr, zt0, TB_TOP),
+        B(x0, xw, -217.4, yr, TB_BOT, TB_TOP), B(x0, xw, -218.9, yr, zb1, TB_TOP),
+        B(x0, x1, -217.4, yr, TB_BOT, zb1),
     )
     body = body.edges("|Z and >X").chamfer(1.6).faces(">Z").edges().chamfer(0.8)
-    body = fuse(body, B(-209, x0 + .5, -224, yr, 464, 468), B(x1 - .5, -177.5, -222, yr - 2, 464, 468),
+    root = fuse(B(xw - .1, xw + r, -218.9, yr, zt0 - r, zt0 + .1).cut(CY(xw + r, zt0 - r, r, -220, -200)),
+                B(xw - .1, xw + r, -217.4, yr, zb1 - .1, zb1 + r).cut(CY(xw + r, zb1 + r, r, -220, -200)))    # R3 arm roots
+    body = body.union(root)
+    body = fuse(body, B(x1 - .5, -177.5, -222, yr - 2, 464, 468),
                 CZ(-FX, FY, 4.2, IDL_HI + .15, IDL_HI + 1), CZ(-FX, FY, 3.4, IDL_LO - .6, IDL_LO - .15))
     return carve(body,
+                 B(x0 - 1, x0 + 2.0, -230, yr + 1, 463.75, 468.25),
                  CZ(-FX, FY, P.M5_CLEAR_D / 2, 400, 500),
-                 HEXZ(-FX, FY, 8.2, TB_BOT - 1, TB_BOT + 4.2),
+                 HEXZ(-FX, FY, 8.2, TB_BOT - 1, TB_BOT + 5.2),
                  CY(-FX, TS_Z, P.M5_CLEAR_D / 2, -230, -217.2),
-                 HEXY(-FX, TS_Z, 8.2, -222.6, -218.2),
-                 B(-FX - 4.1, -FX + 4.1, -222.6, -218.2, TS_Z, 480))
+                 HEXY(-FX, TS_Z, 8.2, -223.0, -217.8),
+                 B(-FX - 4.1, -FX + 4.1, -223.0, -217.8, TS_Z, 480))
 
 
 def x_homing_bumper(z0, z1) -> cq.Workplane:
@@ -190,19 +202,36 @@ def xy_joint() -> cq.Workplane:
         body = body.union(CZ(x, y, 4.0, zlo - .1, IDL_LO - .1)).union(CZ(x, y, 4.0, IDL_HI + .1, zhi + .1))
     cuts = []
     for x, y in ((s1x, s1y), (s2x, s2y)):
-        cuts += [CZ(x, y, P.M5_CLEAR_D / 2, 400, 500), HEXZ(x, y, 8.2, zb - 1, zb + 4.2)]
+        cuts += [CZ(x, y, P.M5_CLEAR_D / 2, 400, 500), HEXZ(x, y, 8.2, zb - 1, zb + 5.2)]
     for sx in (-10, 10):
         for sy in (-10, 10):
             cuts += [CZ(P.X_LEFT_COL + sx, sy, P.M3_CLEAR_D / 2, 440, 500),
                      CZ(P.X_LEFT_COL + sx, sy, P.M3_COUNTERBORE_D / 2, P.Y_CARR_TOP_Z + 5, 500)]
     for x in (-168.0, -153.0):
         cuts += [CZ(x, 0, P.M5_CLEAR_D / 2, 455, 500), CZ(x, 0, P.M5_COUNTERBORE_D / 2 + .3, zt - 3, 500)]
-    cuts += [CZ(-152.5, 0, P.M5_CLEAR_D / 2, 400, 445), CZ(-152.5, 0, P.M5_COUNTERBORE_D / 2 + .3, 400, zb + 3)]
+    cuts += [CZ(-152.5, 0, P.M5_CLEAR_D / 2, 400, 445), CZ(-152.5, 0, P.M5_COUNTERBORE_D / 2 + .3, 400, zb + 5.5)]
     cuts.append(CZ(P.X_LEFT_COL, 0, 5.5, 440, 500))                        # weight / rail-screw access
     return carve(body, *cuts)
 
 
 # --------------------------------------------------------------------------- belts
+JOINT_M3 = [(-204.0, -30.0), (-189.0, -18.0)]            # lower plate to upper body, M3x12 from below into inserts
+
+
+def xy_joint_parts() -> tuple[cq.Workplane, cq.Workplane]:
+    """(upper body, lower plate) split at the floor of the idler bay, so both print flat without supports."""
+    full, z = xy_joint(), IDL_LO - .75
+    for x, y in JOINT_M3:
+        full = full.cut(CZ(x, y, P.M3_CLEAR_D / 2, 400, z)).cut(CZ(x, y, P.M3_COUNTERBORE_D / 2, 400, JOINT_BOT + 3.5))\
+            .cut(CZ(x, y, P.M3_INSERT_D / 2, z, z + 6.5))
+    upper, *pads = sorted(full.intersect(B(-300, 0, -100, 100, z, 500)).solids().vals(), key=lambda q: -q.Volume())
+    upper = cq.Workplane(obj=upper)
+    lower = full.intersect(B(-300, 0, -100, 100, 400, z)).cut(B(-206.1, -200.1, -1, 12, 440, z))
+    for q in pads:                                              # the two lower bearing-race pads stay on the plate
+        lower = lower.union(cq.Workplane(obj=q))
+    return upper.clean(), lower.clean()
+
+
 def _belt_path(nx: float, xb: float, clamp_u: float, clamp_v: float, turn_r: float):
     """Belt A pitch line, left clamp -> right clamp. Items: ('L',p0,p1) / ('A',c,r,a0,a1)."""
     yb = xb + BELT_Y_FROM_BEAM
@@ -284,7 +313,7 @@ def build_xy_gantry(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NO
     M5L = SHAFT_LEN
 
     # --- motors, pulleys, mounts. Motor B hangs lower so its plate is as thick as the left one.
-    mount_a = ab_motor_mount(MOTOR_A_Z[1])
+    mount_a = ab_motor_mount(MOTOR_A_Z[1], PLATE_A_T)
     mount_b = mirror_x(ab_motor_mount(MOTOR_B_Z[1]))
     add("ab_motor_mount_left", mount_a, "printed_dark", True)
     add("ab_motor_mount_right", mount_b, "printed_dark", True)
@@ -297,9 +326,9 @@ def build_xy_gantry(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NO
         q = P.NEMA17_HOLES / 2
         for i, dx in enumerate((-q, q)):
             add(f"m3_motor_{tag}_{i}", bhcs("-Z", x + dx, y + q, seat, 3, 10), "steel")
+            add(f"m3_motor_{tag}_front_{i}", bhcs("-Z", x + dx, FRONT_SCREW[0], mz[1] + FRONT_SCREW[1], 3, 8), "steel")
         for i, (mx, my) in enumerate(MOTOR_MOUNT_M5):
             add(f"m5_motor_mount_{tag}_{i}", bhcs("-Z", -s * mx, my, P.FRAME_Z + 5, 5, 10), "steel")
-        add(f"m5_motor_mount_{tag}_3", bhcs("+Y", s * 151.5, P.INNER_Y / 2 - 6, P.Z_TOP_BEAM, 5, 10), "steel")
 
     # --- front idler mounts + tensioners
     fm, tb = front_idler_mount(), front_tensioner_block()
@@ -312,9 +341,9 @@ def build_xy_gantry(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NO
         add(f"front_spacer_{tag}", CZ(s * FX, FY, 4, gap0 + .05, gap1 - .05).cut(CZ(s * FX, FY, 2.55, 440, 470)), "steel")
         add(f"front_shaft_{tag}", shcs_z(s * FX, FY, 5, TB_TOP, M5L), "steel")
         add(f"front_shaft_nut_{tag}", m5_nut_z(s * FX, FY, TB_BOT), "steel")
-        add(f"tension_screw_{tag}", bhcs("+Y", s * FX, -236, TS_Z, 5, 18), "red_accent")
+        add(f"tension_screw_{tag}", bhcs("+Y", s * FX, -237, TS_Z, 5, 18), "red_accent")
         for i, (mx, my) in enumerate(FRONT_MOUNT_M5):
-            add(f"m5_front_mount_{tag}_{i}", bhcs("-Z", -s * mx, my, 444, 5, 10), "steel")
+            add(f"m5_front_mount_{tag}_{i}", bhcs("-Z", -s * mx, my, 444, 5, 8), "steel")
 
     # --- Y rails and carriages
     yr = mgn12_rail(P.RAIL_LEN).rotate((0, 0, 0), (0, 0, 1), 90)
@@ -324,10 +353,13 @@ def build_xy_gantry(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NO
         add(f"y_carriage_{tag}", yc.translate((x, xb, P.Y_RAIL_BASE_Z)), "rail_block")
 
     # --- XY joints
-    jl = xy_joint()
+    jl, jp = xy_joint_parts()
     for tag, s in (("left", -1), ("right", 1)):
         j = jl if s < 0 else mirror_x(jl)
         add(f"xy_joint_{tag}", j.translate((0, xb, 0)), "printed_dark", True)
+        add(f"xy_joint_plate_{tag}", (jp if s < 0 else mirror_x(jp)).translate((0, xb, 0)), "printed_dark", True)
+        for i, (mx, my) in enumerate(JOINT_M3):
+            add(f"m3_joint_plate_{tag}_{i}", bhcs("+Z", -s * mx, xb + my, JOINT_BOT + 3.5, 3, 12), "steel")
         z1, z2 = (P.BELT_UPPER_Z, P.BELT_LOWER_Z) if s < 0 else (P.BELT_LOWER_Z, P.BELT_UPPER_Z)
         for k, (sx, sy), z in ((1, S1, z1), (2, S2, z2)):
             x, y = s * sx, xb + sy
@@ -338,8 +370,8 @@ def build_xy_gantry(nozzle_x: float = P.NOMINAL_NOZZLE_X, nozzle_y: float = P.NO
             add(f"xy_shaft_{tag}_{k}", shcs_z(x, y, 5, JOINT_TOP, M5L), "steel")
             add(f"xy_shaft_nut_{tag}_{k}", m5_nut_z(x, y, JOINT_BOT), "steel")
         for i, mx in enumerate((168.0, 153.0)):
-            add(f"m5_joint_top_{tag}_{i}", bhcs("-Z", s * mx, xb, JOINT_TOP - 3, 5, 8), "steel")
-        add(f"m5_joint_bottom_{tag}", bhcs("+Z", s * 152.5, xb, JOINT_BOT + 3, 5, 10), "steel")
+            add(f"m5_joint_top_{tag}_{i}", bhcs("-Z", s * mx, xb, JOINT_TOP - 3, 5, 10), "steel")
+        add(f"m5_joint_bottom_{tag}", bhcs("+Z", s * 152.5, xb, JOINT_BOT + 5.5, 5, 8), "steel")
         for i, (dx, dy) in enumerate(((-10, -10), (10, -10), (10, 10), (-10, 10))):
             add(f"m3_y_carriage_{tag}_{i}", bhcs("-Z", s * -P.X_LEFT_COL + dx, xb + dy, P.Y_CARR_TOP_Z + 5, 3, 8), "steel")
 
diff --git a/cad/z_stage.py b/cad/z_stage.py
index 3e6316f..b08b399 100644
--- a/cad/z_stage.py
+++ b/cad/z_stage.py
@@ -5,7 +5,7 @@ Carriage parts are modelled with z = 0 at the underside of the bed H-frame bars
 lifted by bed_frame_z(z_print), so build_z_stage(0) and build_z_stage(300) are the travel limits.
 The printed bumpers on the lower mounts stop the carriage at Z_STOP_PRINT, 1 mm below the last layer.
 
-Screws are TR8x2 (single start, self-locking). Alignment slack is built in: the nuts float +/-0.75 mm
+Screws are TR8x2 (single start, self-locking). Alignment slack is built in: the nuts float +/-1.10 mm
 on their yokes, the upper rod clamps slide +/-1.5 mm across their beams, and the bed plate can grow
 around M3 screws in 4.0 mm holes.
 
@@ -33,7 +33,10 @@ RSX, RSY = SCREW["rear"]
 RRX, RRY = ROD["rear"]
 
 MNT_Z0 = P.EXT                                  # mounts sit on the bottom beams, above the belt
-BRG_Z0 = P.EXT + 4.0                            # 608 seat; bearing spans Z = 24..31
+BRG_Z0 = P.EXT + 4.0                            # 608 seat; two stacked bearings span Z = 24..38
+BRG_N = 2                                       # stacked 608ZZ per screw: 14 mm of guidance against belt side pull
+SHIM_T = 0.5                                    # 8 x 12 x 0.5 shim: loads the inner race only, clears the ZZ shield
+COLLAR_Z0 = BRG_Z0 + BRG_N * P.BEARING_608_W + SHIM_T   # 38.5
 BRG_D = P.BEARING_608_OD + 2 * P.TOL_PRESS_FIT
 LM_D = P.LM8LUU_OD + 2 * P.TOL_PRESS_FIT
 LM_CZ = -P.SPECS["z_stage"]["linear_bearing_center_below_bar_bottom"]
@@ -53,8 +56,8 @@ PLATE_Z1 = PLATE_Z0 + P.BED_PLATE_THK
 
 Z_STOP_PRINT = 301.0                            # carriage rests on the printed bumpers here
 SLOT_UPPER = 1.5                                # +/- slide of the upper clamp M5 holes, across the beam
-NUT_FLOAT = 0.75                                # +/- lateral float of the brass nuts (4.0 yoke + 3.5 flange holes on M3)
-NUT_HOLE_D = 4.0                                # oversized nut-flange hole in the yokes
+NUT_FLOAT = 1.10                                # +/- lateral float of the brass nuts (4.7 yoke + 3.5 flange holes on M3)
+NUT_HOLE_D = 4.7                                # oversized nut-flange hole in the yokes
 BED_HOLE_D = 4.0                                # straight hole in the heated plate
 
 
@@ -126,7 +129,7 @@ def z_lower_mount_rear() -> cq.Workplane:
     b = b.cut(box(x0 + 11, x1 - 11, 183, 213, z0 - 1, z1 + 1).edges("|Z").fillet(5))
     for xa in (x0, x1 - 5):         # stiffening ribs, clear of the carriage
         b = b.union(prism_yz([(180, z1 - 2), (217, z1 - 2), (217, z1 + 10), (192, z1 + 10)], xa, xa + 5))
-    b = _bearing_seat(b, RSX, RSY, 90)
+    b = _bearing_seat(b, RSX, RSY, -90)
     b = b.union(_bumper(RRX + 1.0, RRX + 12.5, RRY - 11.0, RRY + 17.0, (RRX, RRY)))
     b = b.cut(cyl(RRX, RRY, z0 - 1, z1 + 1, ROD_BORE)).cut(box(x0 - 1, RRX, RRY - 0.8, RRY + 0.8, z0 - 1, z1 + 1))
     bx, bz = RRX - 10.0, z0 + 6.0
@@ -410,6 +413,18 @@ def _cut_nut_seat(b: cq.Workplane, x, y, z_seat, z_bot, z_top) -> cq.Workplane:
     return b
 
 
+RING_T = 2.0
+
+
+@lru_cache(maxsize=None)
+def nut_float_ring() -> cq.Workplane:
+    """Ring under the yoke that floats with the nut: spreads all four M3 screws past the oversized holes. Top at z = 0."""
+    b = cyl(0, 0, -RING_T, 0, 23.0).cut(cyl(0, 0, -RING_T - 1, 1, NUT["body_od"] + 0.6))
+    for i in range(4):
+        b = b.cut(cyl(*_nut_hole(i), -RING_T - 1, 1, P.M3_CLEAR_D))
+    return b.clean()
+
+
 @lru_cache(maxsize=None)
 def nut_float_screw(grip: float) -> cq.Workplane:
     """M3x20 button head on the nut flange, washer and nyloc under the yoke. z = 0 is the flange top.
@@ -419,8 +434,8 @@ def nut_float_screw(grip: float) -> cq.Workplane:
     z = -NUT_FL - grip
     b = cyl(0, 0, -20, 0, 3.0).union(cyl(0, 0, 0, 1.65, 5.7).faces(">Z").edges().fillet(0.7))
     b = b.cut(cq.Workplane("XY", origin=(0, 0, 0.7)).polygon(6, 2.0 / math.cos(math.pi / 6)).extrude(2))
-    b = b.union(cyl(0, 0, z - 0.5, z, 7.0))
-    return b.union(cq.Workplane("XY", origin=(0, 0, z - 4.5)).polygon(6, 5.5 / math.cos(math.pi / 6)).extrude(4)).clean()
+    b = b.union(cyl(0, 0, z - RING_T - 0.5, z - RING_T, 7.0))
+    return b.union(cq.Workplane("XY", origin=(0, 0, z - RING_T - 4.5)).polygon(6, 5.5 / math.cos(math.pi / 6)).extrude(4)).clean()
 
 
 # =============================================================================
@@ -434,7 +449,7 @@ RY_FL = 8.0
 RY_Y0 = REAR_BAR_Y + HE                         # rear face of rear bar
 RY_M5 = [(RRX, HE), (9.0, HE)]                 # (x, z) into the rear slot of the rear bar
 RY_SPINE_Y = REAR_BAR_Y - HE - 13.0
-NUT_BOSS = 2.0                                  # ring under each nut seat, so the washers clear the nut body
+NUT_BOSS = 0.5                                  # flat pad under each nut seat for the float ring to slide on
 
 
 @lru_cache(maxsize=None)
@@ -460,7 +475,7 @@ def bed_yoke_front() -> cq.Workplane:
         b = b.cut(rod_dir((px, y1 + 1, z), P.M3_COUNTERBORE_D, 4, (0, -1, 0)))
         b = b.cut(rod_dir((px, yb - 1, z), P.M3_INSERT_D, 7, (0, 1, 0)))
     # floating nut seat
-    b = b.union(cyl(FLX, FLY, -FY_T - NUT_BOSS, -FY_T + 1, 26.0))
+    b = b.union(cyl(FLX, FLY, -FY_T - NUT_BOSS, -FY_T + 1, 28.0))
     b = _cut_nut_seat(b, FLX, FLY, FY_NUT_Z, -FY_T - NUT_BOSS, 1)
     for x, y in FY_M5:
         b = b.cut(m5_cut((x, y, -FY_T), (0, 0, 1), FY_T - 5.0, reach=FY_T + 1))
@@ -486,9 +501,11 @@ def bed_yoke_rear() -> cq.Workplane:
         b = b.union(prism_yz([(RY_Y0 + 4, -1), (ye, -1), (ye, 8), (yh, LM_Z1 - 1), (RY_Y0 + 4, LM_Z1 + 4)], xa, xa + 5))
     b = b.union(prism_yz([(RY_Y0 + 4, -1), (RY_Y0 + 27, -1), (RY_Y0 + 4, 22)], -9, -4)
                 .intersect(box(-20, 20, 0, 200, -5, BAR_H - 0.5)))      # 45 deg web, halves the flange bridge
-    # lightening windows in the deck between the webs
+    # 45 deg ramp behind the bar flange, so the flange grows out of the deck when printed on the rear face
+    yt = RY_Y0 + RY_FL
+    b = b.union(prism_yz([(yt - 1, -1), (yt + BAR_H - 0.5, -1), (yt - 1, BAR_H - 0.5)], x0, x1).intersect(box(x0, x1, 0, 300, -5, BAR_H - 3.5)))
+    # lightening window in the deck between the webs
     b = b.cut(box(hx0 + 8, hx1 - 8, RY_Y0 + 16, yh - 5, -RY_T - 1, 1).edges("|Z").fillet(3))
-    b = b.cut(box(hx1 + 5, x1 - 9, RY_Y0 + 28, RSY - 17, -RY_T - 1, 1).edges("|Z").fillet(3))
     b = b.cut(cyl(RRX, RRY, LM_Z0 - 0.2, LM_Z1 + 1, LM_D)).cut(cyl(RRX, RRY, zb - 1, LM_Z0 + 1, 11.5))
     b = b.cut(box(RRX - 1, RRX + 1, RRY, ye + 1, zb - 1, LM_Z1 + 1))
     py = RRY + 14.5
@@ -496,7 +513,7 @@ def bed_yoke_rear() -> cq.Workplane:
         b = b.cut(rod_dir((hx0 - 1, py, z), P.M3_CLEAR_D, 28, (1, 0, 0)))
         b = b.cut(rod_dir((hx0 - 1, py, z), P.M3_COUNTERBORE_D, 4, (1, 0, 0)))
         b = b.cut(rod_dir((hx1 + 1, py, z), P.M3_INSERT_D, 7, (-1, 0, 0)))
-    b = b.union(cyl(RSX, RSY, -RY_T - NUT_BOSS, -RY_T + 1, 26.0))
+    b = b.union(cyl(RSX, RSY, -RY_T - NUT_BOSS, -RY_T + 1, 28.0))
     b = _cut_nut_seat(b, RSX, RSY, 0, -RY_T - NUT_BOSS, 30)
     for x, z in RY_M5:
         b = b.cut(m5_cut((x, RY_Y0 + RY_FL, z), (0, -1, 0), 3.0, reach=RY_FL + 1))
@@ -537,7 +554,7 @@ def bed_bars() -> tuple:
     rear = beam_x(P.BED_REAR_BAR_LEN, REAR_BAR_Y, HE)
     spine = beam_y(P.BED_SPINE_LEN, BED_X, HE, (FRONT_BAR_Y + REAR_BAR_Y) / 2)
     for x, y in BED_HOLES:                      # screw-tip clearance into the core
-        h = cyl(x, y, BAR_H - 8.5, BAR_H + 1, P.M3_CLEAR_D)
+        h = cyl(x, y, BAR_H - 10.5, BAR_H + 1, P.M3_CLEAR_D)
         if y == FRONT_BAR_Y:
             front = front.cut(h)
         else:
@@ -557,12 +574,13 @@ def heated_bed() -> cq.Workplane:
     b = box(BED_X - hx, BED_X + hx, BED_Y - hy, BED_Y + hy, PLATE_Z0, PLATE_Z1).edges("|Z").fillet(6)
     b = b.faces(">Z").edges().chamfer(0.4)
     for x, y in BED_HOLES:                      # straight holes: the plate slides under the pan heads as it grows
-        b = b.cut(cyl(x, y, PLATE_Z0 - 1, PLATE_Z1 + 1, BED_HOLE_D))
+        b = b.cut(cyl(x, y, PLATE_Z0 - 1, PLATE_Z1 + 1, BED_HOLE_D)).cut(cyl(x, y, PLATE_Z1 - BED_SPOT_H, PLATE_Z1 + 1, BED_SPOT_D))
     return b.clean()
 
 
 # The screws sit inside the print area, so their heads must hide inside the 1.0 mm magnet layer
-BED_HEAD_D, BED_HEAD_H = 5.5, 0.9
+BED_HEAD_D, BED_HEAD_H = 5.7, 1.65          # ISO 7380 M3 button head, sunk in the spot-face
+BED_SPOT_D, BED_SPOT_H = 7.0, 1.7
 MAGNET_T, MAGNET_HOLE_D = 1.0, 8.0
 
 
@@ -600,7 +618,7 @@ def bed_screw() -> cq.Workplane:
     r, h = BED_HEAD_D / 2, BED_HEAD_H
     pts = [(0, h), (r - 0.4, h), (r, h - 0.4), (r, 0), (1.5, 0), (1.5, -24.6), (1.1, -25), (0, -25)]
     s = cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))
-    return s.cut(cq.Workplane("XY", origin=(0, 0, 0.3)).polygon(6, 2.3).extrude(2))
+    return s.cut(cq.Workplane("XY", origin=(0, 0, 0.7)).polygon(6, 2.3).extrude(2))
 
 
 # =============================================================================
@@ -626,8 +644,11 @@ def _static_parts() -> tuple:
         x, y = SCREW[s]
         out.append((f"leadscrew_tr8x2_{s}", ls.translate((x, y, 0)), "steel", False))
         out.append((f"pulley_20t_8mm_{s}", pul.translate((x, y, P.Z_BELT_Z)), "motor_silver", False))
-        out.append((f"bearing_608zz_{s}", brg.translate((x, y, BRG_Z0)), "steel", False))
-        out.append((f"lock_collar_t8_8x14x7_{s}", col.translate((x, y, BRG_Z0 + P.BEARING_608_W)), "motor", False))
+        for k in range(BRG_N):
+            out.append((f"bearing_608zz_{s}_{k + 1}", brg.translate((x, y, BRG_Z0 + k * P.BEARING_608_W)), "steel", False))
+        for k, zs in enumerate((BRG_Z0 - SHIM_T, COLLAR_Z0 - SHIM_T)):
+            out.append((f"shim_8x12x05_{s}_{k + 1}", cyl(x, y, zs, zs + SHIM_T, 12.0).cut(cyl(x, y, zs - 1, zs + 2, 8.0)), "steel", False))
+        out.append((f"lock_collar_t8_8x14x7_{s}", col.translate((x, y, COLLAR_Z0)), "motor", False))
         out.append((f"smooth_rod_8mm_{s}", rod.translate((*ROD[s], 0)), "steel", False))
     out.append(("pulley_20t_5mm_z_motor", pulley_20t(P.NEMA17_SHAFT_D, False).translate((MX, MY, P.Z_BELT_Z)), "motor_silver", False))
     out.append(("z_belt_gt2_1310", z_belt(), "belt", False))
@@ -673,6 +694,7 @@ def _carriage_parts() -> tuple:
         zs, bot = (0.0, -RY_T) if s == "rear" else (FY_NUT_Z, -FY_T)
         out.append((f"brass_nut_{s}", nut.translate((*SCREW[s], zs)), "brass", False))
         fast = nut_float_screw(zs - bot + NUT_BOSS)
+        out.append((f"nut_float_ring_{s}", nut_float_ring().translate((*SCREW[s], bot - NUT_BOSS)), "printed_accent", True))
         for i in range(4):
             dx, dy = _nut_hole(i)
             out.append((f"M3_nut_float_{s}_{i + 1}", fast.translate((SCREW[s][0] + dx, SCREW[s][1] + dy, zs + NUT_FL)), "steel", False))
@@ -680,7 +702,7 @@ def _carriage_parts() -> tuple:
     for i, (x, y) in enumerate(BED_HOLES):
         out.append((f"bed_spacer_silicone_{i + 1}", sp.translate((x, y, BAR_H)), "red_accent", False))
         out.append((f"bed_corner_tab_{i + 1}", tab.translate((x, y, BAR_H)), "printed_accent", True))
-        out.append((f"M3_bed_screw_{i + 1}", bs.translate((x, y, PLATE_Z1)), "steel", False))
+        out.append((f"M3_bed_screw_{i + 1}", bs.translate((x, y, PLATE_Z1 - BED_SPOT_H)), "steel", False))
 
     def m5(tag, wp):
         out.append((f"M5_{tag}", wp, "steel", False))
@@ -725,6 +747,7 @@ def z_stage_printables() -> dict:
         "bed_yoke_rear": (bed_yoke_rear(), (-90, 0, 0), 1),
         "bed_spine_gusset": (bed_spine_gusset(), (180, 0, 0), 1),
         "bed_corner_tab": (bed_corner_tab(), (0, 0, 0), 4),
+        "nut_float_ring": (nut_float_ring(), (0, 0, 0), 3),
     }
 
 
diff --git a/docs/ASSEMBLY_MANUAL.md b/docs/ASSEMBLY_MANUAL.md
index 74c0926..d3d3f44 100644
--- a/docs/ASSEMBLY_MANUAL.md
+++ b/docs/ASSEMBLY_MANUAL.md
@@ -63,10 +63,13 @@ These are general workshop values. The project analysis does not cover them. Sto
 - [ ] C13 mains cord and USB-C data cable
 - [ ] ASA or ABS, about 2 kg, and TPU 95A, about 100 g
 - [ ] M3×45 SHCS × 4 (extruder stack)
-- [ ] M3×20 BHCS, M3 washers and M3 nyloc nuts, 12 of each (floating Z nuts), if the M3 kit lacks them
+- [ ] M3×20 BHCS and M3 nyloc nuts, 12 of each (floating Z nuts), if the M3 kit lacks them
+- [ ] M3×8 **button head**, 20-pack (A/B motor front holes 4, hotend 2)
+- [ ] Shims 8×12×0.5 mm × 6 (leadscrew bearings)
+- [ ] Idler spacers, Ø8×Ø5.1 mm: 4 × 10.0 mm and 2 × 1.5 mm
 - [ ] M2.5×16 self-tapping × 2 (3010 fan), M2.5 × 4 (SKR Pico), M2×10 × 2 (probe switch), M4×8 × 2 (PSU)
-- [ ] M5 T-nuts, 20 extra. The BOM leaves 4 spare and the earth points need about 21
-- [ ] M5×10 screws and M5 serrated washers, about 21 of each (earth points)
+- [ ] M5 T-nuts, 22 extra for the earth points
+- [ ] M5×6 screws and M5 serrated washers, 22 of each (earth points)
 - [ ] Grease for the brass nuts and MGN12H carriages. **Do not use PTFE lubricant on the leadscrews**
 - [ ] Solder, heat-shrink, cable sleeve, thread-locker, isopropyl alcohol
 
@@ -93,7 +96,7 @@ These are general workshop values. The project analysis does not cover them. Sto
 | Perimeters | 4 |
 | Top / bottom layers | 5 / 5 |
 | Infill | 40 % gyroid |
-| Supports | None in the exported orientation |
+| Supports | None in the exported orientation, except: the 6 mm ledge of `ab_motor_mount_*` and the two belt-clamp blocks of `toolhead_backplate` |
 | Shrinkage compensation, ASA/ABS | Scale X and Y to 100.3-100.6 %. Print and measure a 100 mm bar for each spool |
 
 ### Material
@@ -109,7 +112,7 @@ Print ASA and ABS in an enclosure, with ventilation.
 
 ### Orientation and quantity
 
-All 45 files are in [cad/exports/stl/](../cad/exports/stl). **They are already in print orientation. Do not lay them on another face.** Use the "Face on bed" column to check the slicer view. All parts fit a 256×256×256 mm printer. Turn the two parts marked "diagonal" 45° about the vertical axis.
+All 49 files are in [cad/exports/stl/](../cad/exports/stl). **They are already in print orientation. Do not lay them on another face.** Use the "Face on bed" column to check the slicer view. All parts fit a 256×256×256 mm printer. Turn the two parts marked "diagonal" 45° about the vertical axis.
 
 **Frame and body**
 
@@ -129,7 +132,8 @@ All 45 files are in [cad/exports/stl/](../cad/exports/stl). **They are already i
 | `electronics_tray_mcu.stl` | 1 | Underside | 115×75×5 |
 | `mcu_fan_bracket.stl` | 1 | Fan face | 35×49×15 |
 | `iec_inlet_mount.stl` | 1 | Outer rear face | 74×57×36 |
-| `spool_holder_bambu.stl` | 1 | Flat inner side, mandrel up | 124×121×123 |
+| `spool_holder_bambu.stl` | 1 | Flat inner side, mandrel up | 161×227×123 |
+| `mosfet_mount.stl` | 1 | Flat back | 108×57×11 |
 | `ptfe_guide_bracket.stl` | 1 | Flat underside | 66×90×26 |
 
 **Z stage and bed**
@@ -147,19 +151,22 @@ All 45 files are in [cad/exports/stl/](../cad/exports/stl). **They are already i
 | `bed_yoke_rear.stl` | 1 | Flat rear side | 70×54×122 |
 | `bed_spine_gusset.stl` | 1 | Bar side | 66×60×6 |
 | `bed_corner_tab.stl` | 4 | Insert side | 26×10×5 |
+| `nut_float_ring.stl` | 3 | Either face | 23×23×2 |
 
 **Gantry**
 
 | STL | Qty | Face on bed | Size X×Y×Z (mm) |
 |---|---:|---|---|
-| `ab_motor_mount_left.stl` | 1 | Rear face | 90×49×61 |
-| `ab_motor_mount_right.stl` | 1 | Rear face | 90×53×61 |
+| `ab_motor_mount_left.stl` | 1 | Rear face. Support the 6 mm ledge | 90×53×61 |
+| `ab_motor_mount_right.stl` | 1 | Rear face. Support the 6 mm ledge | 90×53×61 |
 | `front_idler_mount_left.stl` | 1 | Front face | 96×34×35 |
 | `front_idler_mount_right.stl` | 1 | Front face | 96×34×35 |
-| `front_tensioner_block.stl` | 1 | Rear face. Left side | 32×39×19 |
-| `front_tensioner_block_right.stl` | 1 | Rear face | 32×39×19 |
-| `xy_joint_left.stl` | 1 | Top face | 90×76×37 |
-| `xy_joint_right.stl` | 1 | Top face | 90×76×37 |
+| `front_tensioner_block.stl` | 1 | Flat outboard side. Left side | 39×20×30 |
+| `front_tensioner_block_right.stl` | 1 | Flat outboard side | 39×20×30 |
+| `xy_joint_left.stl` | 1 | Top face | 90×76×27 |
+| `xy_joint_right.stl` | 1 | Top face | 90×76×27 |
+| `xy_joint_plate_left.stl` | 1 | Underside | 64×62×11 |
+| `xy_joint_plate_right.stl` | 1 | Underside | 64×62×11 |
 
 **Toolhead and probe: ASA or ABS only**
 
@@ -168,7 +175,7 @@ All 45 files are in [cad/exports/stl/](../cad/exports/stl). **They are already i
 | `toolhead_backplate.stl` | 1 | Top deck | 58×42×58 |
 | `toolhead_extruder_body.stl` | 1 | Rear face | 46×42×36 |
 | `toolhead_motor_plate.stl` | 1 | Front face | 46×42×4 |
-| `toolhead_tension_lever.stl` | 1 | Front face | 15×30×10 |
+| `toolhead_tension_lever.stl` | 1 | Flat side | 30×10×15 |
 | `toolhead_part_duct.stl` | 1 | Outlet end | 61×24×47 |
 | `toolhead_front_cowl.stl` | 1 | Front face | 64×90×33 |
 | `toolhead_cowl_inlay.stl` | 1 | Front face, accent colour | 53×6×1 |
@@ -243,7 +250,7 @@ Order ten 1000 mm sticks of 2020 T-slot. The plan uses eight, with a 3 mm saw ke
 |---|---|
 | X beam, left end | Remove the **upper 9 mm** from the beam end to 180 mm from beam centre. Belt A passes here |
 | X beam, right end | Remove the **lower 11 mm** from the beam end to 180 mm from beam centre. Belt B passes here |
-| Bed front and rear bars | Drill Ø3.4 mm, 8.5 mm deep, in the top slot, 120 mm each side of bar centre. This clears the bed screw tips |
+| Bed front and rear bars | Drill Ø3.4 mm, 10.5 mm deep, in the top slot, 120 mm each side of bar centre. This clears the bed screw tips |
 | One 400 mm MGN12 rail | Cut 25 mm off each end to make **350 mm**. Use an abrasive wheel. Tape the rail holes, keep the cut cool, deburr, and wash out all grit |
 
 Take the carriage off before you cut the rail. Keep it on its plastic slider so the balls stay in.
@@ -299,7 +306,7 @@ One NEMA 17 motor turns three TR8×2 leadscrews through one closed belt.
 
 ### Lower mounts
 
-1. Press a 608ZZ bearing into each lower mount from above, until it sits on the ledge. Push on the outer race only. It occupies Z = 24 to 31.
+1. Lay an 8×12×0.5 mm shim in the centre of each lower mount. Press **two** 608ZZ bearings in from above, one on the other, until the lower one sits on the ledge. Push on the outer race only. They occupy Z = 24 to 38.
 2. Place `z_lower_mount_fl` and `z_lower_mount_fr` on the bottom Y beams, and `z_lower_mount_rear` on the rear bottom beam. Use 3 × **M5×10** each. Leave them just loose.
 3. Set the rod centres from the table above, within 0.5 mm.
 
@@ -317,11 +324,11 @@ The raised pads on the mounts are the **lower bed stops**. They stop the bed at
 
 ### Floating brass nuts
 
-Each nut must slide sideways by **±0.75 mm**. A slightly bent screw then cannot push the bed.
+Each nut must slide sideways by **±1.10 mm**. A slightly bent screw then cannot push the bed.
 
 1. Put a TR8×2 brass nut in each yoke pocket, flange up.
-2. Fit 4 × **M3×20 BHCS** per nut from above. Add a washer and nyloc nut below.
-3. Run each nyloc up until the washer touches. Back off until the washer just turns.
+2. Fit 4 × **M3×20 BHCS** per nut from above. Add `nut_float_ring` below the yoke, then a nyloc nut on each screw. No washers.
+3. Run each nyloc up until the ring touches the yoke. Back off until the ring just slides.
 4. Push the nut with a finger. It must slide in every direction, with no vertical play you can feel.
 
 ### Rods, leadscrews and lock collars
@@ -333,9 +340,9 @@ Install rods and screws from above, before the gantry.
 3. Slide each 8×400 mm rod down through the upper clamp, LM8LUU and lower mount. The rod spans Z = 20 to 420, so its lower end is flush with the underside of the mount.
 4. Grease the leadscrews lightly. Thread each one down through its brass nut.
 5. Before the screw enters the bearing, slide on a **T8 lock collar, 8×14×7 mm**.
-6. Push the screw through the 608ZZ. Fit a 20T **8 mm bore** pulley on the lower end, hub up.
+6. Put an 8×12×0.5 mm shim on the upper bearing. Push the screw through both 608ZZ bearings and both shims. Fit a 20T **8 mm bore** pulley on the lower end, hub up.
 7. Set the lower end of the screw at **Z = 4**.
-8. Seat the collar on the **inner race**, at Z = 31 to 38, and tighten it. The collar carries the bed load. It must not touch the outer race.
+8. Seat the collar on the upper shim, at Z = 38.5 to 45.5, and tighten it. The collar carries the bed load. It must not touch the outer race.
 9. Centre the pulley teeth at **Z = 12**, with about 0.5 mm between hub and bearing. Tighten both set screws with thread-locker.
 
 ### Z motor and 1310 mm belt
@@ -405,9 +412,9 @@ Install rods and screws from above, before the gantry.
 
 ### A/B motor mounts
 
-The mount plates are thickened, 8.6 mm in the current CAD. The left and right parts are different: motor B hangs 4.2 mm lower.
+The mount plates are thickened, 8.6 mm in the current CAD. The left and right parts are different: both motors hang at the same height, and the left plate is 4.2 mm thicker.
 
-1. Bolt motor A to `ab_motor_mount_left` and motor B to `ab_motor_mount_right`. Use 2 × **M3×10** each, in the rear pair of holes.
+1. Bolt motor A to `ab_motor_mount_left` and motor B to `ab_motor_mount_right`. Use 4 screws each: 2 × **M3×10** in the rear pair of holes and 2 × **M3×8 button head** in the front pair, under the X beam. Socket heads do not clear the beam.
 2. Fit a 20T 5 mm bore pulley to each shaft.
 
 | Motor | Position | Hub | Belt centre |
@@ -416,7 +423,7 @@ The mount plates are thickened, 8.6 mm in the current CAD. The left and right pa
 | B | Rear right | Up | **Z = 446** |
 
 3. Put one set screw on the shaft flat. Tighten both with thread-locker.
-4. Bolt each mount to its rear corner with 4 × M5×10: three down into the top beams, one into the inner face of the rear beam.
+4. Bolt each mount to its rear corner with 4 × M5×10, all down into the top beams.
 
 ### Front idlers and tensioners
 
@@ -429,7 +436,7 @@ Spacers are 5 mm bore, 8 mm outside diameter. The 1.5 mm and 10 mm lengths assum
 
 ### X beam and XY joints
 
-1. Fit two idlers in each XY joint. Each has its own M5×40, 10 mm spacer and nyloc nut.
+1. Press two M3 inserts into the underside of each `xy_joint`. Fit `xy_joint_plate` below it with 2 × M3×12, then fit two idlers. Each has its own M5×40, 10 mm spacer and nyloc nut.
 
 | Joint | Inner idler, touches the belt back | Outer idler, touches the belt teeth |
 |---|---|---|
@@ -439,7 +446,7 @@ Spacers are 5 mm bore, 8 mm outside diameter. The 1.5 mm and 10 mm lengths assum
 2. Bolt the 350 mm rail to the **front** face of the X beam, centred, with M3×8 and T-nuts.
 3. Slide the X carriage onto the rail.
 4. Slide the beam into both joints. The top notch goes left and the bottom notch goes right.
-5. Fit 2 × M5×8 from above and 1 × M5×10 from below at each joint. Leave them loose.
+5. Fit 2 × M5×10 from above and 1 × M5×8 from below at each joint. Leave them loose.
 6. Bolt each joint to its Y carriage with 4 × M3×8.
 7. Tighten the left joint. Leave the right joint loose.
 8. Slide the beam from front to rear five times. Tighten the right rail while you move the beam along it. Then tighten the right joint.
@@ -514,7 +521,7 @@ Glue in 12 magnets, 6×3 mm: three pairs for the cowl, three pairs for the Klick
 ### Hotend and cooling
 
 1. Bolt `klicky_toolhead_mount` under the backplate with 2 × M3×6. Lay the probe wires in its groove.
-2. Slide the TZ-V6-2.0 hotend up into the tunnel. Fix it from the top deck with 2 × M3×8.
+2. Slide the TZ-V6-2.0 hotend up into the tunnel. Fix it from the top deck with 2 × M3×8 **button head**. Socket heads hit the extruder.
 3. Fit the 3010 fan to the front with 2 × M2.5×16 self-tapping screws. It must blow **toward** the heatsink.
 4. Fit `toolhead_part_duct` with 2 × M3×8 and one washer each.
 5. Seat the 5015 blower outlet in the duct. Fix the blower with 2 × M3×20 and one washer each.
@@ -527,9 +534,9 @@ Glue in 12 magnets, 6×3 mm: three pairs for the cowl, three pairs for the Klick
 3. Fit the 44T/17T compound gear on its 3 mm pin. The 17T side meshes with the 37T gear.
 4. Fit the idler gear in `toolhead_tension_lever`. Hang the lever on its M3×16 pivot screw.
 5. Fit the tension thumbscrew and spring.
-6. Prepare the **upper motor ear** hole in `toolhead_motor_plate`. It sits over the 44T gear, so an insert or nut does not fit behind it. Countersink the hole on the gear side. Fit an M3×10 countersunk screw from that side, flush with or below the surface. This fix is not in the CAD.
+6. Press an M3 insert into each of the two motor-ear bosses of the extruder body.
 7. Grease the gears lightly. Keep grease off the filament path. Close the gearbox with `toolhead_motor_plate`.
-8. Fit the LDO NEMA 14 with its **10T** pinion. Put a nut on the countersunk screw at the upper ear. Screw the lower ear into the insert in the extruder body.
+8. Fit the LDO NEMA 14 with its **10T** pinion. Turn the motor so its ears line up with the bosses, 64° from horizontal. Screw both ears into the inserts.
 9. Turn the motor by hand. The 9.576:1 gear train must turn with slight backlash and no tight spot.
 10. Cut a short PTFE sleeve to close the gap between extruder and hotend. Square both ends.
 11. Bolt `toolhead_extruder_body` to the backplate with 4 × **M3×45**.
@@ -560,9 +567,9 @@ Glue in 12 magnets, 6×3 mm: three pairs for the cowl, three pairs for the Klick
 
 ### Spool holder
 
-1. Fit two M5 T-nuts in the **front** slot of the right-rear column, at Z = **240** and **348**.
+1. Fit two M5 T-nuts in the **front** slot of the right-rear column, at Z = **65** and **173**, and two in the **top** slot of the right bottom beam, at Y = **4** and **60**.
 2. Set the key of `spool_holder_bambu` into the slot. The mandrel points right, away from the frame.
-3. Fix it with 2 × **M5×10**.
+3. Fix it with 4 × **M5×10**: two into the column, then two down into the beam. Drive the rear foot screw through the bore in the leg.
 4. Lift the spool bore over the lip and lower it onto the mandrel. Filament must leave from the **rear** of the spool, running up.
 5. Spin the spool. It must clear the corner fascia. The CAD gap is 12.5 mm.
 
@@ -574,7 +581,7 @@ Glue in 12 magnets, 6×3 mm: three pairs for the cowl, three pairs for the Klick
 4. Move the toolhead to all four corners. The tube must not pull tight, kink, or touch belts and rails. Correct the length in 20 mm steps.
 5. Push filament through the bell mouth to the extruder. It must slide with light finger force.
 
-A full spool adds a frame sway mode near 14.5 Hz. Remove it before you measure input shaping.
+With the braced spool holder a full spool barely changes the first frame mode: 24.3 Hz against 24.4 Hz empty (calculated).
 
 ---
 
@@ -593,7 +600,7 @@ Keep the mains cord out of the wall until step 7.6.
 3. Bolt the tray to the crossmember with 2 × M5×8, and to the rear bottom beam with 2 × M5×10. Check the PSU centre: **X = -85, Y = 85**.
 4. Bolt `electronics_tray_mcu` to the crossmember, right of the PSU, with 2 × M5×8. Fit the SKR Pico v1.0 with 4 × M2.5 screws.
 5. Fit a 3010 fan in `mcu_fan_bracket`, over the motor drivers.
-6. Mount the **25 A MOSFET module** upright beside the Pico, on insulating standoffs. The CAD has no mount for it. Its heatsink may be live: keep it off the frame.
+6. Bolt `mosfet_mount` to the front of the crossmember with 2 × M5×8, at X = 49 and 141. Fit the **25 A MOSFET module** on its standoffs with 4 × M3×12 and nuts. Its heatsink may be live: keep it off the frame.
 7. Fit the fused IEC C14 inlet in `iec_inlet_mount` with 2 × M3 screws and nuts. Bolt the mount to the tray with 4 × M3×8. Fit a **T10A slow-blow, 250 V** fuse.
 
 ### 7.2 Mains
@@ -632,7 +639,7 @@ Anodising and printed brackets both insulate. None of the 13 frame bars is earth
 | 11 | Rear-right column | Rear top beam |
 | 12 | Left bottom beam | Base crossmember |
 
-4. At each point, scrape a 12 mm circle to **bare metal**. Stack an M5×10 screw, the ring, a serrated washer and the bare bar, with a T-nut in the slot. Two rings may share a screw.
+4. At each point, scrape a 12 mm circle to **bare metal**. Stack an M5×6 screw (an M5×10 hits the slot floor before it clamps), the ring, a serrated washer and the bare bar, with a T-nut in the slot. Two rings may share a screw.
 5. Do not clamp a ring against a printed bracket. The wiring guide suggests the bracket screws, but the plastic under the ring insulates it and can creep loose.
 6. Measure from the **earth pin of the mains cord** to each of the 13 bars and to the PSU case. Subtract the resistance of the meter leads. All 14 readings must be **below 0.1 Ω**. Wiggle each jumper while you measure.
 
@@ -718,7 +725,7 @@ make menuconfig
 
 | Section | Setting | Value |
 |---|---|---|
-| `[printer]` | `max_accel` | **4500** |
+| `[printer]` | `max_accel` | **4300** |
 | `[printer]` | `max_z_velocity`, `max_z_accel` | 10, 100 |
 | `[stepper_x]`, `[stepper_y]` | `rotation_distance` | 40 |
 | `[stepper_z]` | `rotation_distance` | **2** |
@@ -835,7 +842,7 @@ Replace `PRINTER` with the host name. **`send` starts the print.** The demo writ
 ### 8.10 After the first print
 
 1. Remove the spool. Measure resonance with an ADXL345 and run `SHAPER_CALIBRATE`. The shipped 56 Hz (X) and 41 Hz (Y) are calculated estimates.
-2. Set `max_accel` from the result. The calculated limit at the front of the bed is **4,320 mm/s²**, slightly below the shipped 4,500.
+2. Set `max_accel` from the result. The calculated limit at the front of the bed is **4,320 mm/s²**, just above the shipped 4,300.
 3. After 10 print hours, retighten the brackets, motor mounts and power screws. Unplug first. Measure both belts again.
 4. Do not leave the printer unattended.
 
diff --git a/software/firmware/orca_p300_profile.json b/software/firmware/orca_p300_profile.json
index ad12819..b8c99ab 100644
--- a/software/firmware/orca_p300_profile.json
+++ b/software/firmware/orca_p300_profile.json
@@ -44,12 +44,12 @@
         "60"
     ],
     "machine_max_acceleration_x": [
-        "4500",
-        "4500"
+        "4300",
+        "4300"
     ],
     "machine_max_acceleration_y": [
-        "4500",
-        "4500"
+        "4300",
+        "4300"
     ],
     "machine_max_acceleration_z": [
         "100",
@@ -60,16 +60,16 @@
         "5000"
     ],
     "machine_max_acceleration_extruding": [
-        "4500",
-        "4500"
+        "4300",
+        "4300"
     ],
     "machine_max_acceleration_retracting": [
         "5000",
         "5000"
     ],
     "machine_max_acceleration_travel": [
-        "4500",
-        "4500"
+        "4300",
+        "4300"
     ],
     "machine_max_jerk_x": [
         "5",
diff --git a/software/firmware/printer.cfg b/software/firmware/printer.cfg
index bc0aa76..e446106 100644
--- a/software/firmware/printer.cfg
+++ b/software/firmware/printer.cfg
@@ -38,7 +38,7 @@ max_velocity: 300
 # Limited by resonance, not by the motors: analysis/fea_structural.py puts the Y peak near 40 Hz,
 # where an MZV shaper supports about 4800 mm/s^2 at the bed centre and 4300 with the nozzle at the
 # front. Set it from SHAPER_CALIBRATE.
-max_accel: 4500
+max_accel: 4300
 # TR8x2 screws turn four times faster than TR8x8 for the same bed speed: 10 mm/s is 300 rpm
 max_z_velocity: 10
 max_z_accel: 100
diff --git a/software/firmware/prusa_p300_profile.ini b/software/firmware/prusa_p300_profile.ini
index d56c77d..328be4b 100644
--- a/software/firmware/prusa_p300_profile.ini
+++ b/software/firmware/prusa_p300_profile.ini
@@ -15,13 +15,13 @@ machine_max_feedrate_x = 300
 machine_max_feedrate_y = 300
 machine_max_feedrate_z = 10
 machine_max_feedrate_e = 60
-machine_max_acceleration_x = 4500
-machine_max_acceleration_y = 4500
+machine_max_acceleration_x = 4300
+machine_max_acceleration_y = 4300
 machine_max_acceleration_z = 100
 machine_max_acceleration_e = 5000
-machine_max_acceleration_extruding = 4500
+machine_max_acceleration_extruding = 4300
 machine_max_acceleration_retracting = 5000
-machine_max_acceleration_travel = 4500
+machine_max_acceleration_travel = 4300
 machine_max_jerk_x = 5
 machine_max_jerk_y = 5
 machine_max_jerk_z = 0.4
diff --git a/software/p300.yaml b/software/p300.yaml
index 98275dc..62e5ac2 100644
--- a/software/p300.yaml
+++ b/software/p300.yaml
@@ -15,7 +15,7 @@ machine:
   e_rotation_distance: 53.5
   e_gear_ratio: 9.576471
   max_velocity: 300.0
-  max_accel: 4500.0
+  max_accel: 4300.0
   square_corner_velocity: 5.0
   max_z_velocity: 10.0
   max_z_accel: 100.0
@@ -52,7 +52,7 @@ slicing:
   outer_wall_accel: 3000.0
   print_accel: 4000.0
   first_layer_accel: 1000.0
-  travel_accel: 4500.0
+  travel_accel: 4300.0
   max_volumetric_speed: 20.0
   retraction_length: 0.8
   retraction_speed: 45.0
diff --git a/software/p300_studio/machine_config.py b/software/p300_studio/machine_config.py
index 0fa60b6..0b29ed4 100644
--- a/software/p300_studio/machine_config.py
+++ b/software/p300_studio/machine_config.py
@@ -49,7 +49,7 @@ class MachineConfig:
 
     # Motion limits
     max_velocity: float = 300.0
-    max_accel: float = 4500.0  # Y resonance with an MZV shaper, analysis/fea_structural.py
+    max_accel: float = 4300.0  # Y resonance with an MZV shaper, analysis/fea_structural.py
     square_corner_velocity: float = 5.0
     max_z_velocity: float = 10.0
     max_z_accel: float = 100.0
@@ -141,7 +141,7 @@ class SliceSettings:
     outer_wall_accel: float = 3000.0
     print_accel: float = 4000.0  # until the input shaper has been measured
     first_layer_accel: float = 1000.0
-    travel_accel: float = 4500.0
+    travel_accel: float = 4300.0
 
     # Flow ceiling the slicer plans to; keep below machine.max_volumetric_flow
     max_volumetric_speed: float = 20.0
````
