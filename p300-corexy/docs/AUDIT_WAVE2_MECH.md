# Audit Wave 2: mechanical, manufacturing and FEA

Rev 3.1, audited 2026-12-26. Builder assumed: Bambu Lab P1S, ASA/PETG, hand tools only.
Coordinates: u = X, w = front to rear, Z up, in mm. No project file other than this report was changed.

## Verdict: FAIL

**Two valid P0 defects remain. Both are in the extruder gearbox.**

1. The 37T gear and the drive shaft cannot be put into the printed extruder body.
2. The modelled gear train does not appear to match the HGX-Lite kit in the BOM.

I found no P0 in the frame, Z stage, gantry, or the rest of the toolhead. Those parts can go ahead. **Do not print `toolhead_extruder_body`, `toolhead_motor_plate` or `toolhead_tension_lever`** until the gearbox is redrawn around a measured kit.

The release gates all pass (linter 0 P0, DFM 0 FAIL) because no gate checks whether a part can be inserted.

---

## Valid P0 defects

### P0-1. The 37T gear and drive shaft cannot be inserted (measured)

`cad/toolhead.py:184-186` cuts these spaces into a body that prints as one solid:

| Feature | Space in the body | Part that must go in | Way in |
|---|---|---|---|
| 37T bay | Ø20.5, w = 9.4 to 13.0 | Ø19.5 × 2.8 gear | Right face: a slot about **5.3 × 3.6 mm**. Rear: closed by a **3.6 mm wall**, w = 13.0 to 16.6 |
| Drive shaft | w = -5.2 to 13.0 (18.2 mm) | Ø3 × 17.8 shaft | **None.** 6.8 mm of solid plastic in front, 3.6 mm behind |

The gear bay opening on the right only reaches the filament gear. The motor plate starts at w = 16.6, behind the integral wall, so removing it does not help.

**How I checked.** I searched for any continuous path out, with three directions of travel and two tilts, on a 0.25 mm voxel model.

| Case | Result |
|---|---|
| 37T gear, Ø19.0 (0.5 mm under drawn size) | No path. Moves at most 0.5 mm, tilts 2° |
| 37T gear shrunk to Ø18.0 × 2.2 | No path. Moves at most 1.0 mm |
| Shaft, Ø3 × 17.8 | No path. Moves at most 0.2 mm, tilts 4° |
| Shaft shrunk to Ø2.6 × 16.0 | No path. Moves at most 1.25 mm |
| First and third cases, on the exported STL | Same result |
| Control: 44T compound gear | Escapes to the rear, as intended |

Manual line 675 ("Fit the 3 mm drive shaft with its filament gear and the 37T gear") therefore cannot be done. Interference checks miss this because the parts do fit once they are in place.

**Fix, for the geometry as drawn.** Extend the 37T bay cut to the rear face (`CY(*DRV, r2, 9.4, BODY_REAR + 1)`). I tested this: the body stays one solid, and gear and shaft both slide out to the rear with zero overlap. The motor plate then needs a stop for the shaft, about Ø3 at most, because the 44T teeth pass 2.0 mm from the shaft centre. Do not apply this alone: P0-2 may change the whole layout.

### P0-2. The modelled gear train does not appear to match the kit (strong evidence, not confirmed on the TriangleLab part)

The CAD has a 4.8 mm wide filament gear at w = ±2.4 and a **separate** 37T gear at w = 9.8 to 12.6. Both have plain 3 mm round bores on one rotating 3 mm shaft (`toolhead.py:359-377`).

**The published build evidence shows something else.** [ProtoXtruder](https://github.com/nhchiu/VoronMods/blob/main/Extruders/ProtoXtruder/README.md) is an open design built on the HGX-Lite kit. Its parts list, exploded view and photo show:

| Item | ProtoXtruder | P300 CAD |
|---|---|---|
| 37T gear | Appears to be one piece with the large filament gear. No separate 37T is listed | Separate gear, 7.4 mm behind the filament gear |
| 3 mm shafts | **16, 16 and 24 mm** | 17.8, 9.7 and 13.8 mm |
| Large gears | Turn on fixed pins, with a bearing inside each gear | Drive gear turns with its shaft |
| 2 × MR63ZZ | On the 44T/17T compound gear | On the drive shaft |

The 16 mm pins are also too long for the lever bay (10.3 mm) and the compound pin bore (14.0 mm).

**The CAD fails on its own terms too.** Nothing carries torque from the 37T gear to the filament gear: no key, flat, set screw or press fit is modelled or mentioned in the manual. A 50 N filament push needs about 0.43 N·m through that plain round shaft.

The project's own data also disagrees with itself. `bom/component_specs.json:258-260` says a 5 mm drive shaft on MR85ZZ bearings. The CAD uses 3 mm and MR63ZZ.

**What is not proven.** The TriangleLab page gives no shaft, bearing or gear dimensions, and kit versions differ. The manual's measuring step (line 99 and the note at line 287) covers diameters and spacing. It does not ask for shaft lengths or whether the 37T is a separate part.

**Fix.** Buy the kit first. Measure every gear, bore, shaft and bearing. Redraw the body, motor plate and lever around those numbers, or adopt a published HGX-Lite housing.

---

## Valid P1 defects

### P1-1. Hotend screws: the drawn size contradicts the project's own data

- The CAD drives 2 × M3×8 about 5.4 mm into the hotend (`toolhead.py:528`).
- `component_specs.json:465-467` records **M2.5 threads, 3.5 mm deep**.
- The manual's fallback, M2.5×5 with a washer (lines 84 and 100), collides with the extruder:

| Screw | Head top | Extruder underside at 494.3 |
|---|---|---|
| M3×8 button head | below | Clears |
| M2.5 button head, no washer | below | Clears |
| M2.5 socket head | 494.4 | Hits by 0.1 mm |
| M2.5 socket head and 0.5 mm washer | 494.9 | **Hits by 0.6 mm** |

This would be a P0 without the manual's instruction to measure the thread before printing. I could not confirm the thread from a second source.

**Fix.** Draw M2.5 holes and a deeper head recess, or specify M2.5 button heads. Add the screws to the BOM.

### P1-2. Yoke cap inserts are left with 1.0 mm of thread if fitted as the manual says

- The insert bore runs from c = 3.0 to the outer face, and the lower bores end at c = 10.0 (`z_stage.py:468-486`).
- The M3×20 tip reaches c = 7.0.
- The manual says to press inserts flush (line 314). A 4 mm insert then sits at c = 6 to 10 and gets **1.0 mm** of thread.
- The FEA assumes the insert is on the shoulder, at c = 3 to 7, with 4.0 mm of thread (`printed_parts.py:146`).

At 0.2 N·m the thread may still hold, but two turns are not a sound joint, and the published 1.00 and 4.04 factors describe a different assembly.

**Fix.** Tell the builder to push these 12 inserts down to the shoulder, 3 mm below flush, using a long M3 screw as a guide. Or shorten the bore so that flush is correct.

### P1-3. The hotend linter rule cannot fail on a wrong screw

`lint/rules_fast.py:64` passes if the key `mount_thread_depth` exists. It never compares the value with the screw. The recorded value contradicts the CAD and the rule still passes.

**Fix.** Compare thread size and depth with the modelled screw. This will correctly fail today.

### P1-4. No gate checks assembly order

P0-1 passed 584 linter checks, the DFM check and the interference check. **Fix.** Add a removal-path test for every part that sits inside a printed body.

### P1-5. Extruder hardware is missing from the BOM

The manual fits a tension thumbscrew and spring (line 678) and a 4 mm PTFE collet (line 685). None has a BOM line. The first two were raised before, in `FASTENER_AND_ASSEMBLY_AUDIT.md:78`. They may come with the kit, but the BOM does not say so.

### P1-6. The front tensioner has a thin creep margin

| Condition | Creep factor (limit 1.38) | Peak factor (limit 3) |
|---|---|---|
| Solid, nut tight, stress averaged over 2.25 mm | 1.51 | 3.40 |
| Same, averaged over 1.5 mm | **1.23** | **2.76** |
| 40 % infill | **1.17** | **2.63** |
| Nut loose | **0.77** | **1.74** |

The pass depends on the averaging length and on a nut clamping through plastic that relaxes. The analysis says this openly, so it is not hidden. It is still not a robust margin.

**Fix.** Thicken the ear or add a metal sleeve around the shaft so that the clamp does not depend on plastic. Until then, keep the 10-hour retightening step.

### P1-7. The bed relay has no modelled mount

ELE-18 is not in the CAD and has no printed bracket. It hangs from one M5×6 through a tab of unknown thickness (manual line 748). With the bed at Z = 301, its stated envelope clears the nearest MOSFET mount by 1.0 mm. I did not check other bed heights.

**Fix.** Model the relay and print a small bracket.

### P1-8. Part cooling is heavily restricted

The two duct outlets total **50.4 mm²**, against about 222 mm² at the blower outlet (23 %). My hand estimate is roughly a quarter of free flow, using an assumed fan curve. That suits ASA. It is likely weak for PLA and for PETG bridges.

**Fix.** Enlarge the outlets, or test the airflow before release.

---

## Honesty check of the analysis and gates

**I found no case where a Rev 3.1 rule was weakened to hide a physical failure.**

- **Preload rule in `dfm_check.py`.** It lowers a creep FAIL to WARN for preloaded parts if the half-relaxed clamp still holds. This is documented and reasonable, because the load falls as the plastic creeps.
- **`bed_yoke` creep at 1.00.** Reproduced. It is the tightening load, which relaxes. The clamp factor at half preload is 8.9.
- **Re-solved FEA.** `printed_parts.py` reproduced the published factors.
- **Small inconsistency.** The linter's spool mode limit is 20 Hz and the analysis uses 24 Hz.
- **Real weakness.** Some checks prove that data exists, not that it fits (P1-3), and no check covers insertion (P1-4).

---

## Verified clean

| Item | Evidence |
|---|---|
| Lead screw support | Dual 608ZZ, shims and collar form a sound thrust path |
| Bearing caps | Gauge and part bores match: 608 pocket 22.16, LM8LUU 15.16 |
| Yoke cap screw access | By code review, all reachable with a 2.5 mm key |
| Insert pull-out | Cap inserts are pulled into their shoulder, not out |
| MGN12H screws | 3.0 mm into a 3.5 mm thread |
| 359 mm X beam | Square cut, 34.5 mm engagement, 3 × M5 per joint |
| Idlers | Double shear with spacers. Idler ear creep 1.79 |
| Motor mounts | Creep 2.95 left, 4.37 right |
| Nozzle access | Nearest part is 9.59 mm from the axis. A 7 mm socket fits |
| 3010 exhaust | About 350 mm² of louvres for a fan annulus of about 400 mm². Hand calculation |
| Filament gears and lever | Both go in from the sides with no overlap |
| STL files | Frame, Z-stage and jig volumes match the CAD. No stale or missing files |
| Printability | 57 STLs: 24 PASS, 33 WARN, 0 FAIL. No unsupported islands found |

**Optional, not a defect.** The spool turns on a plain Ø38 plastic mandrel. The BOM leaves **four** spare 608ZZ bearings (10 bought, 6 used), enough for a roller holder.

## Limits of this audit

- I did not re-run `motion_dynamics.py`, `thermal_power.py` or `tolerance_stackup.py`. I read their published results only.
- Gantry and toolhead STLs were compared with the CAD by the project linter. I checked only the extruder body STL myself.
- No physical part was measured. P0-2 and P1-1 depend on vendor parts that need calipers.

## Needed for a pass

1. Measure a real HGX-Lite kit and redraw the gearbox (P0-1, P0-2).
2. Show a clear insertion path for every gearbox part.
3. Correct the hotend screws and the yoke cap insert instruction (P1-1, P1-2).
