# P300 CoreXY Rev 3.1: mechatronics, electrical safety, BOM and firmware audit (wave 2)

Date: 2026-12-26. Independent, read-only review. This report is the only project file I wrote.

## Verdict: FAIL for mains power-on as documented

Two P0 defects are open. Both are in the 115 V section and both have small fixes. The verdict becomes **CONDITIONAL PASS** once they are closed.

Kinematics, firmware values, the bed cut-off circuit and the earth bonds are sound. I found no P0 in motion or firmware.

| | Count | Summary |
|---|---:|---|
| P0 | 2 | Inlet switch wiring undefined; mains/24 V barrier in the wrong place |
| P1 | 7 | Listed below. Fix P1-1 and P1-2 before the first power-on too |
| P2 | 11 | Notes |

### What this verdict rests on

- **Read or derived by me:** CAD source, firmware, wiring files, BOM, Klipper master source, the BTT pinout image, the Mean Well LRS-350 datasheet and the inlet's shop page.
- **Re-run by me:** `verify_all.py`, fast and `--full`, on a copy outside the project.
- **Not tested:** no hardware exists. Nothing here was measured on a real part.
- **Scaled, not dimensioned:** the position of the PSU terminal block along the case is scaled from the Mean Well drawing. The 9.5 mm pitch is printed on it.

---

## Valid P0 Defects (Must Fix Before Power-On / First Print)

### P0-1. The mains switch is not wired in the documents

**Evidence**

- The BOM part (ELE-03, dfh.fm) is listed as "Switch: 2Pin, Socket: 3Pin". That is **five** terminals. The photo shows a separate rocker in a shared housing. On this style of inlet the builder normally adds the link from fuse to switch.
- The project knows only **three** tabs: the CAD, the lint rule and the BOM ("5 used: 3 on the IEC inlet, 2 on the cut-off disc").
- `WIRE_SCHEDULE.csv` W01 runs from "IEC inlet, **fused** L tab" straight to PSU 1. The manual (7.2) and wiring guide (section 5) say "fused **and switched** L". No file says where the switched terminal is, and no link wire exists anywhere.

**Consequence:** a builder who follows the wire schedule bypasses the switch. The PSU is live whenever the cord is in. The manual's emergency action in 8.3 and 8.4 is "a hand on the power switch", which would then do nothing. A builder who notices two spare tabs must improvise mains wiring.

**What limits it:** the pre-power check "L to N, inlet switch off: open" (manual, pre-power table) would expose the bypass, but the manual gives no remedy. The shop page does not show the rear, so an internal link is possible but unproven.

**Fix**

1. Add wire W01a: fused L tab to switch input, 18 AWG, two insulated spades, inside `iec_inlet_cover`.
2. Start W01 at the switch output. Change the schedule, guide, manual, diagram, CAD tabs, lint rule and spade count (5 becomes 7 of 10).
3. Add a continuity check from the cord's L pin to PSU screw 1: closed with the switch on, open with it off.
4. Check the cover still closes over seven spades and the link. Or specify an inlet that comes pre-wired and has a datasheet.

### P0-2. The printed barrier does not separate mains from 24 V on a real LRS-350

**Evidence**

- `cad/frame.py:476` spreads nine terminals evenly over the case, which gives a 10.78 mm pitch. The real pitch is **9.5 mm**, and the block does not start where the CAD assumes. The same formula is in `electronics/harness.py:35` and `lint/rules_elec.py:51`.

| Item | CAD, Y mm | Real PSU, Y mm |
|---|---:|---:|
| Terminal 3, FG | 63.4 | 57.1 |
| Divider between 3 and 4 | 68.8 | about 61.8 |
| **Terminal 4, -V** | 74.2 | **66.6** |
| Terminal 5, -V | 85.0 | 76.1 |
| Printed wall | 67.3 to 70.3 | lands on terminal 4 |

- W06 puts the 24 V return on **terminal 4**, which is on the mains side of the wall. The 24 V wire exit starts at Y 74, so that wire must cross the wall or share the mains chamber.
- The P0 lint check `mains_barrier` passes because it tests the wall against the same wrong positions. That pass is not evidence.

**Consequence:** either the cover does not seat over the terminal 4 screw and fork, or a 24 V wire that leads to the board and USB ground lies with 115 V wires.

**What limits it:** the earth terminal sits between N and -V, and all these wires are insulated. I rate it P0 because the barrier is the project's own P0 requirement and it is not met.

**Fix**

1. **Now, with the printed cover:** leave terminal 4 empty. Put W06 and W07 returns on terminals 5 and 6. Confirm on the real PSU that the wall clears the terminal 4 screw.
2. **Properly:** measure the PSU, use the 9.5 mm pitch and real offset in all three files, move the wall to about Y 61.8, move the wire windows, then export and lint again.

---

## Valid P1 Defects (Worth Fixing Before Release)

**P1-1. The diagram draws the board's POWER plug upside down. Fix before power-on.**
`generate_wiring_diagram.py:163-169` draws +24V on top and GND below. On the SKR Pico the **upper** pin is GND and the **lower** pin is +24 V. The guide text is right, and the polarity check would catch the error. But the diagram draws other sockets in physical pin order, so a builder may copy it and reverse the board supply. Swap the two pins.

**P1-2. Repeated X or Y homing drives the bed into its lower stops. Fix before homing.**
While Z is unhomed, every `G28 X` or `G28 Y` sets Z to 0, lowers the bed 15 mm and forgets Z again (`macros.cfg:122-139`). Manual 8.3 says only "the first homing move" does this. It then asks for many tuning moves and ten more homings. About ten moves use up the 150 mm available from mid-height. The Z motor then stalls against the stops at 0.6 A.
*Fix:* lift once per session with a flag variable. Correct the manual.

**P1-3. The Klicky dock intrudes on the last 3 mm of the print area.**
With the probe docked and the nozzle above Y 297, at roughly X 2 to 62, the toolhead's probe mount passes over the docked probe with **0.0 mm** nominal gap. At Y 295 the gap is 2.0 mm. The gap to the dock fork is 0.6 mm at Y 299 to 300. No verifier pose covers this strip, so 24/24 and 19/19 do not test it. Docking slides the same faces together on purpose, so expect rubbing or a snagged probe, not a certain crash.
*Fix:* move or lower the dock, or block X 0 to 65, Y above 296 in the slicer. Add the strip to the verifiers. The 20 mm calibration cube at bed centre is not affected.

**P1-4. Mains wires run about 90 to 100 mm in the open.**
L and N leave the inlet cover and enter the PSU cover as single-insulated cores cut from the 3-core lead. The machine is open-framed and neither gland clamps the wire. The terminals are touch-safe; the wires between them have only basic insulation.
*Fix:* keep the outer jacket on this run, or add a sleeve or duct. Clamp both ends.

**P1-5. Mains colours are reused for 24 V.**
W06 is cut from the black and white cores of the mains lead (`verify_bom.py:251`, BOM ELE-09). Black is L and white is N under the same cover.
*Fix:* use red and black wire for W06, or require coloured sleeves at both ends.

**P1-6. The T10A slow-blow fuse is not in the BOM.**
The guide and manual require T10A. The BOM says "Fuse included", and the shop gives no rating or speed for it. The manual's "You add only" list omits the fuse. A fast fuse may open on the 60 A inrush.
*Fix:* add a T10A, 250 V, 5×20 mm fuse line. Tell the builder to discard the supplied fuse unless it is marked T10A.

**P1-7. The bed relay (ELE-18) has no CAD solid and no mount.**
The README and manual admit this. It hangs on one M5×6 screw in a reserved box that was checked only by bounding boxes. It carries 9.2 A and is the safety contact.
*Fix:* model the real part, print a mount with an anti-rotation feature and clamp the 14 AWG splices. Until then the manual's check with the bed fully down is mandatory.

### P2 notes

1. Klicky pickup accepts a **shorted probe wire** as "attached". Require an open-to-closed change during pickup.
2. If sensorless homing aborts, X and Y stay at 0.5 A until restart.
3. The umbilical has less slack than stated. The 570 mm loop is calculated from the beam at Z 440, but the mast ties it at about Z 540. My estimate is a ratio of 1.15, not 1.35. It still reaches; dry-fit it before cutting, as the guide says.
4. The bed loop reaches a 322 mm chord, not 303 mm, against 370 mm of cable. It still reaches.
5. The inlet cover leaves about 17 mm behind the tabs. Straight spades may not fit. Consider flag terminals.
6. `WIRING_AND_ELECTRONICS.md:58` describes swapped motor plugs as exchanging X and Y. One axis is also mirrored. The table in manual 8.2 is right.
7. Earth points with two rings leave only about 2 mm of thread in the T-nut. Consider M5×8 there after checking slot depth.
8. README line 9 says the STEP shows "every part, screw and earth point". The relay is missing, as the same README says later.
9. P300-Eco leaves the bed cut-off and fuse holders outside its $297.78 (SAF-01 and SAF-02, $0.00, "EXTRA"). It is disclosed, but a safe Eco costs more than its headline.
10. Only 2 of 150 M5 T-nuts are spare.
11. Klipper needs a host computer. The BOM report lists it as an optional upgrade; the manual's "You add only" list omits it.

---

## Verified Clean (What Actually Passes Principal Mechatronics Scrutiny)

### 24 V safety and protective earth

| Item | Result |
|---|---|
| Cut-off circuit | Correct. +V 9, 15 A fuse, relay 30 to 87 (normally open), MOSFET. The 115 °C disc (normally closed) feeds both IN+ and the coil |
| Failure behaviour | Bed supply opens if the disc trips, the loop breaks or the board loses power. A shorted MOSFET alone is covered |
| Remaining gap | A welded relay together with a shorted MOSFET. Disclosed, with a periodic test |
| Back-EMF | Relay diode required, and its polarity is tested with a 9 V battery. The disc breaks about 0.1 A, not 9.2 A |
| Touch safety | PSU terminals 1 to 3 and the three modelled inlet tabs are enclosed. V-0 filament is specified. The switch tabs in P0-1 are not modelled |
| Earth bonds | 22 points, 12 jumpers, all 13 bars, M5×6 with serrated washers. CAD, BOM, guide and manual agree |
| Moving wires | Fine-strand silicone, clamped at both ends, lengths calculated. See P2 notes 3 and 4 |
| Supply and fuses | 13.3 A of 14.6 A. LRS-350 pin order, 115 V setting and inrush match the datasheet |

### Kinematics, homing and probe

| Item | Result |
|---|---|
| Belt equation | Derived from `_belt_path`: motor B moves with X+Y, motor A with X−Y |
| Motor mapping | **B to `stepper_x`, A to `stepper_y`** is correct. Config, diagram, schedule, manual and simulation agree |
| `dir_pin` | Both `!`. Equal polarity is right for this layout. The absolute sign depends on the coil wiring, so the manual 8.2 test is essential |
| Homing | X to **maximum 300**, Y to maximum 311. The audit brief said X_min = 0. That is wrong; config, CAD and manual agree with each other |
| Probe interlock | `QUERY_PROBE` runs before and after pickup, and homing stops before any Z plunge if the probe is missing |
| Dock gate | Z will not home until the dock is calibrated |

`CCW-M3`, `rotation_distance: 2`, `max_accel: 4300`, bed `check_gain_time: 120`, D2F-01L and the Generic 3950 thermistor are present and consistent. `CCW-M3` is right for these screws by Klipper's own logic.

The 4,300 mm/s² limit relies on calculated input-shaper values. The README says so. Measure before relying on it.

### BOM

- P300-Pro lines add up to **$760.83**, and P300-Eco to **$297.78**, as claimed.
- Price grades are honest: 42 Pro lines, $578.53, were never seen on a vendor page, and the report says so.
- The report states plainly that the Pro misses the $300 cap by $460.83.
- Gaps: the missing fuse (P1-6), the link wire (P0-1) and the relay mount (P1-7).

### PENDING items are real stale evidence, not hidden failures

I ran `verify_all.py --full` on a copy: **16 of 17 suites pass**.

| Suite | Result |
|---|---|
| BOM / budget / software tests | 42/42, 26/26, 194/194 |
| FEA / motion / thermal / tolerance | 27/27, 9/9, 11/11, 6/6 |
| Gantry and toolhead / full assembly / kinematics | 86/86, 19/19, 24/24 |
| Printability | 57 STLs: 24 PASS, 33 WARN, 0 FAIL |
| Hardware lint | 557/584, 0 P0, 27 P1 remarks |
| Traceability | **11 of 12 pass, 0 fail, 1 pending** |

- Five of the six PENDING requirements clear with a refresh. The project still has to run `--full` itself.
- REQ-12 stays pending. The STEP files are 25 minutes older than `component_specs.json`.
- Both videos were made about four hours before the current STEP. Do not present them as the current design.
- **0 P0 in the lint does not mean 0 P0 in the machine.** Both P0 defects here pass the lint, because the lint compares the CAD with the CAD's own assumptions about purchased parts.

---

## Order of work

1. Get the real inlet and PSU. Identify all five inlet terminals with a meter and measure the PSU terminal positions.
2. Close P0-1 and P0-2, then reprint `psu_terminal_cover`.
3. Fix P1-1 and P1-2.
4. Before release, close the other P1 items, export the STEP files, run `--full` and rebuild the videos.
