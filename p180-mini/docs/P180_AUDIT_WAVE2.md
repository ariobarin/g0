# P180 Mini Rev 1.1: audit wave 2

Date: 2026-12-26. Follows [wave 1](P180_INDEPENDENT_AUDIT.md) (2 P0, 12 P1).

## Verdict: CONDITIONAL PASS

| | Count |
|---|---:|
| **Valid P0** | **0** |
| **Valid P1** | **3**, all in instructions or media. None needs a CAD, BOM or firmware change |
| Wave 1 P0 closed | 2 of 2 |
| Wave 1 P1 closed | 12 of 12 |

Both blockers are closed in the design, and every project check reproduces. The three P1 items below are gaps in what a builder is told. Fix them before release.

Nothing has been built. The fit of the real mains connectors stays a **mandatory hold point**: no mains power until the unpowered trial fit and the meter tests pass.

---

## Valid P1 items

### W2-P1-1. The manual never says where the Z rail goes

The end stop is fixed to the top of the tower, so it only protects the arm if the rail is at the right height. The CAD puts the rail **5.6 mm below the top of the tower** (4.4 mm above its foot). Manual step 3 gives the slot and the sideways alignment, but not this height.

| Rail position | Rail ends at | Carriage stops at | Result |
|---|---:|---:|---|
| As in the CAD | 344.4 mm | 343.4 mm | 1.0 mm of rail left |
| Resting on the foot of the tower | 340.0 mm | 343.4 mm | **3.4 mm past the rail** |

The hand check in step 4.7 would reveal the error, but the manual does not say how to correct it. An overrun of 3.4 mm should not drop the carriage at once, so this is not a P0.

**To close:** add "Z rail: upper end 5.6 mm below the top of the tower" to step 3, and "if not, move the rail" to step 4.7. Also state that the X and Y rails end flush with the bar at the idler end.

### W2-P1-2. Nothing tells the builder that the inlet receptacles must be insulated

The CAD check assumes fully insulated receptacles, and only `component_specs.json` says so. The manual and wiring guide say "20 mm receptacles". They require insulation only for the forks.

This matters because the lead of PSU 2 (N) passes **0.29 mm** from a receptacle. The bought inlet is pre-wired, and its terminals are not documented.

**To close:** add to manual step 0 and wiring section 2: "All five receptacles must be fully insulated. Reject bare or partly covered ones."

### W2-P1-3. The build film still shows Rev 1.0

The MP4 and its contact sheet date from 03:58 and show 22 steps and 356 parts. Rev 1.1 has 367 parts. The film leaves out `z_top_cap`. The script that made it tells the builder that the Y carriage screws must stick out 2.5 to 3.3 mm and mentions no washers. That contradicts the manual on two safety fixes.

The render script and path file were being updated during this audit, so a new film appears to be in progress.

**To close:** publish the Rev 1.1 film, or remove the old one.

---

## P0-1: mains cover. Closed, with a hold point

| Check | Result |
|---|---|
| Free space behind each blade, measured on the solids | **24.05 mm on all 5** (was 9.1) |
| 5 receptacles, 3 forks, 8 wires in the closed cover | 0 clashes |
| Control: same connectors in the old position | 5 of 5 hit the wall, so the test can fail |
| 12 mm finger to live metal, cover on | **9.0 mm**. Unchanged with receptacles and forks counted as live |
| Same test with smaller balls | 4 mm: does not reach. 2.5 mm: does reach. The 12 mm test does not cover this |
| Smallest gaps | PSU 2 lead to receptacle 0.29 mm. Bent wires to mains wall 0.65 mm |

**The connectors are not in `assembly.py` or the STEP file.** They exist only inside the `terminals` check in `verify_p180.py`. A search of the STEP file finds none.

**Is the 0.3 mm gap a hazard?** No, if both sides are insulated. Nothing moves there, and two insulated conductors may touch. It is not an air gap that provides safety. That is why W2-P1-2 matters.

**The fit has almost no reserve:**

| Receptacle, 2.8 mm wire | Result with the modelled 8 mm bend |
|---|---|
| 20 × 8.5 × 5.5 mm | Fits |
| 21 × 8.5 × 5.5 mm | All 5 wires press on the wall |
| 23 × 9.5 × 6.5 mm | Wires press on the wall, and the PSU 2 lead overlaps two receptacles |

Real wire may bend tighter, so this does not prove a misfit. The manual tells the builder to stop if the leads are longer or stiffer than modelled, and not to power a cover that needs force. That gate is adequate and must stay.

## P0-2: Z end stop. Closed

| Check | Result |
|---|---|
| Contact height | Z 181.3. Clear by 1.3 mm at Z 180 |
| Rail left at contact | 1.0 mm (343.4 against 344.4 mm) |
| Contact area with the carriage | 156 mm² |
| Fastening | 3 × M5×8 with T-nuts, each 4.0 mm into a 6.0 mm slot |
| Clashes at the stop, arm and head against frame and bed | 0 in 6 extra poses |
| Printing | Roof down, watertight. The only steep overhangs are the crowns of small screw holes. No support needed |

**Homing, 20 rounds from Z 180** (project's Klipper model, auditor's own loop):

| Sequence | Highest point | Pushes against the stop | Z motor current after |
|---|---:|---|---:|
| `M84` then `G28 X` | Z 181.3 | 20, all at 0.35 A | 0.8 A |
| `M84` then `G28` | Z 181.3 | 20, all at 0.35 A | 0.8 A |
| Restart then `G28 X` | Z 181.3 | 20, all at 0.35 A | 0.8 A |
| Restart then `G28` | Z 181.3 | 20, all at 0.35 A | 0.8 A |

- **It does skip, by design.** The motor stalls and loses steps against the stop. That is harmless, because the height is unknown then and is measured again by the probe.
- **It does not smash.** The auditor's own estimate is 61 to 95 N at 0.35 A, and 217 N at most at full current. The project calculates that the three screws hold about 1,500 N.
- At 0.35 A the motor still has about 4 times the force needed to lift the arm.
- The project's control test shows that without the cap the arm leaves the rail after 2 rounds.

A real stall was not tested. Manual steps 4.7 and 8.9 cover the first check by hand.

---

## Wave 1 P1 items

| Item | Status | Evidence |
|---|---|---|
| 1. ECO sync | Closed | Values match in `params.py`, specs, BOM, manual and FEA |
| 2. Foot screws | Closed | M5×8, 4.0 mm into the slot. Manual step 2.9 names the size |
| 3. Corner brackets | Closed | 10 × M5×8 added. 50 of 60 used |
| 4. J16 washer | Closed | 2.50 mm nominal, 3.20 mm at worst, in a 3.5 mm thread. Washers in the BOM |
| 5. Cowl | Closed | One M3×8 is standard, magnets optional |
| 6. Budget | Closed | **$320.94**, stated as $0.94 over $320 |
| 7. FEA headline | Closed | **0.046 mm and 14.0 Hz**, for the parts in the CAD |
| 8. Acceleration | Closed | 3,300 in `printer.cfg`, slicer settings and Orca profile. Limit 3,360 |
| 9. `tower_foot` | Closed | Optional, not released |
| 10. Comparison row | Closed | Arm sag and whole-machine height change are now separate rows |
| 11. Manual order | Closed | **Bench join comes before the Z carriages.** 4 screws, at positions that match the CAD |
| 12. X home | Closed | 193.3. The auditor finds first contact between 103.3 and 103.4 mm of travel |

---

## Project checks, rerun in a separate copy

| Check | Result |
|---|---|
| `verify_p180.py` | 13 of 13 checks pass. Same results as the shipped report |
| Clashes | 0 in 12 poses, 365 rigid parts, 920 exact checks. Control pose finds 5 |
| Insertion paths | 38 of 38 clear. The wrong arm order is blocked, as it should be |
| DFM, 16 STLs | 0 FAIL. First checker 7 PASS and 9 WARN, second 0 PASS and 16 WARN |
| STEP AP214 re-import | 367 parts, 389 solids, 367 colours, 225 mates |
| `params.py` | 39 of 39 |
| `verify_bom.py` | 65 of 65 |
| `fea_p180.py` | 47 of 47. Metrics identical to the shipped file |
| `pytest -W error` | 106 passed |
| Home positions, not in the 12 poses | 0 clashes at three heights |

**Were tests weakened?** One was relaxed. `verify_bom.py` now allows the total to exceed $320 by the two fastener packs that wave 1 asked for. It prints the overrun, and the documents state it. No hidden weakening was found in the tests reviewed.

---

## Minor items, not blocking

- **The extra sleeve does not fit the story.** Wiring step 2.5 puts one sleeve over L and N and says it must "reach into the cover at both ends". Both leads run entirely inside the cover. The sleeve is not in the CAD check or the BOM. Reword the step and include the sleeve in the trial fit.
- **The second earth fork on PSU 3 is not in the `terminals` check.** A simple test with a shifted fork barrel found room for it.
- **`z_bracket` was not checked for the new stop load.** The auditor's estimate for its nut lobe is a factor of 4.6 at 95 N. At 217 N it is 2.0 across layers, below the project's limit of 3, or 4.0 within them. Add this load case.
- **3,300 mm/s² has a thin margin.** At the low end of the calculated Y range (31.7 Hz) the limit is about 2,940. The planned accelerometer test must decide.
- **X and Y homing runs 1 mm past the rail end** in the CAD. The end caps can move out up to 4 mm for belt tension, which adds to it. Use as little of that range as possible.
- **`z_top_cap` has a 0.3 mm sliver of wall** beside the front screw head. It may not print. It does not appear to carry load.
- `BOM.csv:56` says 0.6 litres of plastic. The STLs total 700 cm³, as the manual says.

---

## Error by the auditor

The brief allowed no changes to project files. **The auditor broke this once by accident.** `generate_wiring_diagram.py` was run in the project folder and rewrote two files:

- `electronics/wiring_diagram.png`: byte-identical to before.
- `electronics/wiring_diagram.svg`: the date and internal IDs changed. The drawing is the same.

The SVG was left as it is, to avoid a second write.

## Not verified

- Any physical part, connector, print, stall, temperature or vibration
- The real inlet: terminal size, insulation, wire gauge and safety approval
- Current prices and stock

## Conditions for a full PASS

1. Add the rail position to the manual (W2-P1-1).
2. Require fully insulated receptacles (W2-P1-2).
3. Replace or remove the Rev 1.0 film (W2-P1-3).

No new CAD, FEA or firmware run is needed for these three.
