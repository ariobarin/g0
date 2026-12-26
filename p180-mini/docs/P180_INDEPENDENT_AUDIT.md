# P180 Mini: independent audit

Date: 2026-12-26. Scope: CAD, DFM, electrical safety, firmware, FEA and the published comparison. The auditor changed no project file except this one.

## Verdict: CONDITIONAL PASS

The design is sound on paper and its CAD proof is reproducible. It is **not ready to release for building or for mains power**.

- **2 P0 blockers:** the mains terminals are not shown to fit, and repeated homing can push the Z carriage off its rail.
- **12 P1 items:** mostly documents that still describe the design before the CAD changes.
- No wiring error that would shock someone or start a fire was found in the documents. Nothing has been built or measured, so this is a review of a design, not of a machine.

### How each result was obtained

| Label | Meaning |
|---|---|
| **Rerun** | The project's own script, run again by the auditor in a separate copy |
| **Independent** | The auditor's own calculation or CAD check |
| **Read** | Taken from the project files or a maker's document, not recalculated |

---

## P0 blockers

### P0-1. The mains terminals are not shown to fit behind the inlet

**Gate: close before mains power is connected.**

The CAD contains the inlet and its five blades, but no receptacles, forks or mains wires. The "0 clashes" result therefore does not cover them.

| Independent check | Result |
|---|---|
| Free space behind the blade tips, up to the mains wall | **9.1 mm** |
| 20 mm insulated 6.3 mm receptacle on each blade | Runs about 4 mm into the wall, on **all 5 blades** |
| 21 mm insulated #6 fork on PSU pin 1 | Overlaps the inlet body by 38 mm³ |
| The same fork on pins 2, 3, 5 and 7 | Clear |

`params.py:344-345` only checks that the inlet body has 3 mm to spare. It ignores the connectors and the wire bend.

The connector sizes above are typical ones chosen by the auditor. The leads supplied with the real inlet were not available, so this is a likely misfit, not a proven one. Bent terminals or a cover that presses on live connectors would defeat the insulation the design relies on.

**To close:** add the real receptacles, forks and wire bends to the CAD, or trial-fit the real parts unpowered. If they do not fit, use a deeper cover or flag (right-angle) receptacles. Then repeat the finger test and the meter tests.

### P0-2. Homing at the top can push the upper Z carriage off its rail

**Gate: close before the first tall print.**

| Independent geometry check | Height |
|---|---|
| Upper end of the carriage at Z 180 | 342.1 mm |
| End of the Z rail | 344.4 mm |
| Upper end after the 8 mm homing lift | **350.1 mm, 5.7 mm past the rail** |

This can happen in normal use:

1. A tall print ends. `PRINT_END` leaves the arm at or near Z 180.
2. The idle timeout runs `M84`, or the machine restarts. Klipper forgets the height, and the lift flag is cleared.
3. The next `G28` sets Z to 0 and lifts 8 mm (`macros.cfg:37-50`).

There is no rail stop and no top endstop. The flag prevents a second lift only while the Z motor stays on. Each `M84` or restart followed by `G28 X` or `G28 Y`, without a finished Z home, adds another 8 mm. The tests cover repeated homing in one session and miss this case.

**To close:** fit a solid stop at the top of the rail. Also either lower `position_max` for Z to about 174, or move the arm down before the motors switch off. Add a test that starts at Z 180 with Z unhomed, and one that repeats `M84` then `G28 X`.

---

## P1 items: sync and polish

### Fix before ordering or printing

**P1-1. The eight CAD changes are not carried into the source documents.** `CAD_ECO.md` says so openly.

| ECO | Still wrong in | Needed |
|---|---|---|
| 1. Cradle feet | `params.py:99` | X 135 → 165. The FEA already uses its own, wider value |
| 2. Foot screws | `component_specs.json:39-40`, `BOM_REPORT.md:75` | J09 M5×12, stack 8 → **M5×8, stack 4**. J10 stack 13 → 9 |
| 3. Probe screws | `component_specs.json:54` | One M3×12 → two M3×20 |
| 4. Mains cover | `params.py:102` | Y -73 → -70 |
| 5. Arm screws | Manual | X -174 and -151.5 |
| 6. Spool | Manual | Lift 4.6 mm, then slide off |
| 7. Cowl magnets | BOM | See P1-5 |
| 8. `z_bracket` | `params.py` `ARMG`, FEA model, manual | 60 × 14 mm plate; prints on its left end |

**P1-2. The listed foot screw is too long.** An M5×12 through the CAD's 4 mm foot web goes 8 mm into a 6 mm slot. The independent check shows 36 mm³ of screw inside the beam. It would feel tight while the foot stays loose. The M5×8 in the CAD is clear. Manual step 2.9 gives no screw size.

**P1-3. The corner-bracket screws may bottom out.** The CAD draws M5×8. `BOM_REPORT.md:78` says the kit's screws are listed as 10 mm, which gives 6.0 mm of screw in a 6.0 mm slot. That is zero clearance on the joints that keep the frame square. `CAD_ECO.md` counts them as ten extra M5×8. Only 3 spare M5×8 are in the BOM. Buy 10 M5×8 or washers.

**P1-4. J16 can bottom in the carriage, and the fix is not in the BOM.** The M3×12 screws reach 3.0 mm nominally, 3.41 mm at 3 sigma and **3.65 mm at worst, in a 3.5 mm thread**. The manual rightly asks for a measurement and suggests a thin M3 washer, but none is listed. A 0.5 mm washer gives 2.5 mm nominal and 3.15 mm at worst. Add the washers, or make `y_belt_spacer` 0.5 mm thicker.

**P1-5. Decide how the cowl is held.** Recommendation: **the single J27 screw is the released design, and the magnets are optional.** The screw already holds the cowl, and the four Ø6 × 3 mm magnets are not in the BOM. The manual should stop treating them as a required step.

**P1-6. The budget has no room for these fixes.** The BOM total is $319.86 against $320. Washers, extra screws or magnets will exceed it. State the new total.

### Fix before publishing the numbers

**P1-7. The FEA headline describes a machine that does not exist.** "45 of 45" applies to the stiff bracket **plus** `tower_foot`, which is in neither CAD nor BOM. The "as drawn" 0.060 mm is the old bracket. The text admits the first point, but the headline and the comparison table still use those figures.

| Configuration | Height change across X | First mode at Z 90 |
|---|---|---|
| Old bracket, published as "as drawn" | 0.060 mm | 13.9 Hz |
| **Current CAD, published model** | **0.037 mm** | **14.4 Hz** |
| **Current CAD, real foot size and arm bolts (independent)** | **0.039 mm** | **14.2 Hz** |
| Bracket plus `tower_foot`, the 45/45 case | 0.034 mm | 21.9 Hz |

The current CAD meets the 0.05 mm limit. Lead with about 0.04 mm and 14 Hz, and rerun the FEA on the finished bracket.

**P1-8. The acceleration limit has no margin.** The FEA assumes Ø30 mm feet; the CAD foot is Ø24 mm with a counterbore. With the real contact area the Y limit falls from 3,520 to **3,380 mm/s²**, below the configured 3,500. Set 3,300 until an accelerometer test is done. The X resonance also moves to 66–71 Hz, against the 63 Hz start value.

**P1-9. `tower_foot`: keep it out of the released design.** The bracket alone meets the sag limit, and the brief fixes the count at 15 parts. Offer the foot as an optional upgrade for ringing on tall prints, where it raises the first mode by about half.

**P1-10. One comparison row is not like for like.** "Sag of the X member" sets the P180's whole-machine nozzle height change against the P300's beam sag only (0.022 mm). This makes the P180 look worse, not better. Relabel the row or calculate both the same way.

### Fix before assembly

**P1-11. The manual's order and some statements are wrong.**

- Step 7 fits the clamp and fan before the probe. The CAD proof only gets the probe in with the cowl, fan and clamp **off**.
- Mains cover screws go in before the inlet is wired. The Y idler needs the cover off. Neither is in the manual.
- Manual line 75 says `z_bracket` prints on "the arm face". The STL lies on its left end.
- README line 43 and manual line 98 say the stiff bracket is not in the CAD. It is.
- `ARCHITECTURE.md:3`, `BOM.csv:55` and `BOM_REPORT.md:48` say no CAD or STLs exist.
- `BOM.csv:56` allows PTFE grease, while the build documents forbid PTFE spray on the lead screw. Name one approved lithium grease.
- The manual gives about 570 cm³ of plastic. The current parts total 654 cm³.

**P1-12. X home is set 0.7 mm too far.** `printer.cfg:50-51` uses 194. In the CAD the X carriage touches the end cap at about X 103.3 from centre, so the value should be near **193.3**, as on Y. The 12 clash poses do not include the home positions. The X90 Y90 calibration step would correct the error.

---

## Verified clean

### CAD and DFM

The full `verify_p180.py` proof was **rerun**. Every result matched the shipped report; only the run times differed.

| Claim | Result |
|---|---|
| Clashes | 0 in 12 poses, 354 rigid parts, 894 exact checks. The control pose finds 5, so the test can fail |
| Insertion paths | 32 of 32 clear |
| DFM | 0 FAIL over 15 STLs |
| STEP re-import | Clean: 356 parts, 378 solids, 217 mates |
| Parameters | 36 of 36 |
| BOM | 61 of 61, $319.86 |
| Stability | Centre of mass stays 50 mm inside the feet |

Three claims need more careful wording:

- **"All 129 blind screw depths safe" is too strong.** All 129 screws are in range at **nominal** size, but not all enter blind threads. They split into 72 in slots, 16 in carriages, 12 in motors, 15 in inserts and 14 in locknuts. J16 can fail at worst-case tolerance (P1-4).
- **The nominal depths do hold.** No screw enters the PSU case. Carriage screws reach 3.0 mm and motor screws 4.0 mm.
- **"0 FAIL" is not "all pass".** One checker gives 6 PASS and 9 WARN, the other 0 PASS and 15 WARN. Watch the 21.4 mm bridge in `mains_cover`, the 0.72 mm wall in `part_duct` and the 15 % bed contact of `z_bracket`.

Belts, the PTFE tube, the harness and the mains connectors are outside the clash proof.

### Electrical

| Item | Result |
|---|---|
| Rocker in series with fused Live | Correct: L → fuse → switch → PSU 1, with a meter test |
| SKR Pico POWER polarity | Correct: GND on top, 24 V below, matching the maker's pin drawing |
| Heater outputs, fans, motors, UART | Match the pin drawing and Klipper's SKR Pico example |
| PSU barriers | 8 barriers at 9.5 mm **pitch**; the mains wall is solid. 9.5 mm is the spacing, not a thickness |
| Touch protection | A 12 mm test finger stays 9.0 mm from live metal with the cover on |
| Protective earth | 5 bare-metal bonds, consistent in CAD, wire list and guide, with a 0.1 Ω test |
| Bed drive | 3.6 A, 3.69 A cold: 36 % of the 10 A output and 74 % of the cut-off's rating |
| 117 °C cut-off | The maker lists the G4 series at 5 A / 24 V DC, resistive, with UL/CSA and VDE |
| Probe jumper | BTT's manual confirms: jumper fitted for NPN, removed for PNP |

Two limits on the cut-off:

- The maker calls DC interruption "highly application sensitive" and recommends testing. It also advises against continuous use above 92 °C at the cut-off. The firmware's 90 °C long-run limit fits; 100 °C is for short use only.
- It does not protect an **open** bed, which levels out at 102–119 °C without tripping. The project says so.

### Firmware

- All 61 firmware tests pass (**rerun**).
- Z will not home until the ruler test is done and `probe_tested` is set. This is a good guard against a missing jumper.
- Repeated `G28 X` or `G28 Y` in one session lifts the arm only once. P0-2 is the case outside that guard.
- Klipper's source accepts `CLEAR_HOMED=Z` as used here.

### FEA and comparison

- `fea_p180.py` was **rerun**: 45 of 45, with metrics identical to the shipped file.
- The method suits this job: a beam model with joint, carriage and foot stiffness, checked against a known solution.
- The report is candid: 5,000 mm/s² is not reached, tall prints may ring, and the A1 mini is cheaper and faster.
- The P300 figures checked (24.5 Hz, 56/41 Hz, 0.022 mm, $787.09) match its files.
- The A1 mini's 500 mm/s and 10,000 mm/s² are the maker's claims and are labelled that way.

---

## Risks the project already states

- Z motor axial load is about 14 N, against a typical 10 N rating.
- The lead screw holds the arm with a friction margin of only 1.14. The arm may drop with the motor off.
- The bed tray and HGX-Lite hole patterns are assumed. Measure the real parts before printing.

## Not verified

- Any physical part, print, wire, temperature or vibration
- The real inlet: lead gauge, terminal size and safety approval
- The A1 mini's $199 price and 80 °C bed, and the P300's 4,300 mm/s², 53/53 checks and bed heating times
- Current shop prices and stock

## Conditions for a full PASS

1. Prove the mains connectors fit (P0-1).
2. Add a Z stop, a safe lift and the two missing tests (P0-2).
3. Carry all eight ECOs into the parameters, BOM, manual and FEA, then rerun every check (P1-1 to P1-6).
4. Publish the current CAD's figures as the headline (P1-7 to P1-10).
5. Correct the manual and X home (P1-11, P1-12).

## Outside sources

- [Microtemp thermal cut-off bulletin](https://www.sos.sk/a_info/resource/h/Microtemp_thermal_fuse_bulletin_091613.pdf), page 4 for ratings
- [BIGTREETECH SKR Pico](https://github.com/bigtreetech/SKR-Pico): pin drawing and manual
- [Klipper](https://github.com/Klipper3d/klipper): `force_move.py` and the generic SKR Pico configuration
- [Tom's Hardware on the A1 mini](https://www.tomshardware.com/news/bambu-lab-launches-multicolor-3d-printer-for-under-dollar500)
