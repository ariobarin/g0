# P300 CoreXY: Electrical Safety, Thermal Protection and Firmware/CAD Audit

Audit date: 2026-12-25. Covers `cad/`, `bom/`, `analysis/`, `electronics/`, `software/` and `docs/ASSEMBLY_MANUAL.md` as they stood that day. This was a desk audit: CAD queries, datasheets, Klipper source and simulation. No hardware was tested and no project file was changed.

## Verdict: do not connect mains yet

There are **10 P0** and **17 P1** findings. The electrical design on paper is mostly sound: gauges, fuse ratings, pinout and coordinates check out. The main problem is that several protective parts the documents rely on do not exist in the CAD or BOM.

| P0 | Finding | Fix in one line |
|---|---|---|
| [P0-1](#p0-1) | PSU terminals 1-3 can be touched; the cover the manual refers to does not exist | Add a V-0 terminal cover |
| [P0-2](#p0-2) | IEC inlet mount is open at the front; a finger reaches the live tabs | Add a closing cover with cable exits |
| [P0-3](#p0-3) | Mains and 24 V wires share one unseparated corridor | Two-level duct, plus a wall between pins 3 and 4 |
| [P0-4](#p0-4) | Earth-bond instructions contradict each other; hardware is short | Delete the bracket-screw instruction; buy the parts |
| [P0-5](#p0-5) | Bed MOSFET module has no mount | Add `bed_mosfet_mount` |
| [P0-6](#p0-6) | Toolhead umbilical has no strain relief at either end | Add a mast and a toolhead clamp |
| [P0-7](#p0-7) | Bed cable is anchored in mid-air; no clamps; 14 AWG is short | Move the anchor to the rear-right column |
| [P0-8](#p0-8) | Bed cut-off has no mount and may never trip | Add a 115 °C cut-off and a metal clamp |
| [P0-9](#p0-9) | Board fan bracket collides with the real board's motor sockets | Redesign it against BTT's STEP file |
| [P0-10](#p0-10) | `screw_thread` is inverted, so bed levelling diverges | `CCW-M3` |

**Order of work:** close P0-1 to P0-4 before any mains connection. Close P0-5 to P0-9 before heaters or motion run. Close P0-10 before levelling.

**The requested `verify_heater` check:** the nominal bed does **not** false-trip at 95 °C. It climbs at **0.0708 °C/s** and Klipper needs 0.0333 °C/s. A weaker bed or missing foam does trip it. See [P1-1](#p1-1).

### How findings are classified

- **P0:** someone can be hurt, a protective function is missing, or a part or function does not work as documented.
- **P1:** it works, but the margin, service life or practice is poor.
- **VERIFIED OK:** checked, with the evidence listed.

Coordinates are CAD millimetres. "Free" means a test box was checked against the parts named, not that a finished part was modelled.

---

## P0 findings

<a id="p0-1"></a>
### P0-1. PSU mains terminals are exposed

**Evidence**
- `cad/frame.py:445-474` models the terminal bay open at the top and left.
- A 12 mm finger probe gets within **1.4-1.7 mm** of terminals 1-3 from the left and **4.0 mm** from above. No part is in the way.
- `ASSEMBLY_MANUAL.md:610` says "Refit the PSU terminal cover". There is no such cover in the CAD, STL list or BOM, and the Mean Well datasheet photo shows none. The wiring checklist (`WIRING_AND_ELECTRONICS.md:221`) also assumes one.

**Fix**
1. Add `psu_terminal_cover` to `cad/frame.py`, `frame_printables()` and the exports.
   - Envelope: **X -209..-174, Y 26..144, Z 41..78**. This is free of the frame and Z stage.
   - Walls at least 2.4 mm. Closed on top, left and both ends. No opening wider than 4 mm.
   - Must need a tool to remove. Do not screw into the PSU case.
2. Print it in a filament with a **UL 94 V-0** data sheet. Ordinary PETG and ASA are normally only HB.
3. Alternative: buy Mean Well's **TBC-09** cover and add it to the BOM. P0-3 still needs a separation wall.
4. Change manual line 610 to: "Fit `psu_terminal_cover`. A 12 mm rod must not reach any terminal."

<a id="p0-2"></a>
### P0-2. IEC inlet tabs are exposed

**Evidence**
- `iec_mount()` (`cad/frame.py:396-420`) is closed at the rear, sides, floor and roof, but its **whole front face at Y = 204 is open**.
- The tabs sit at Y 207-215 (`frame.py:437-438`). A 12 mm probe reaches within **0.5 mm** of all three.
- There is no wire exit. The scheduled W01/W02 route passes through the side wall.
- Insulated spades help, but they are not a barrier. Any unused fuse or switch tab stays bare.

**Fix**
1. Add `iec_inlet_cover`: **X -152..-78, Y 188..204, Z 40..97** (free). Hold it with 2 × M3 screws in heat-set inserts, V-0 material.
2. Give it one grommeted cable exit on the left (-X) side for L and N, leading into the mains duct of P0-3. Give the earth wire its own exit towards the star point at (-165, 220, 22).
3. Add a cable-tie saddle inside, so a pull on the wires never reaches the spades.
4. Use **fully** insulated spades that match the tab width (4.8 or 6.3 mm). Insulate every unused tab.

<a id="p0-3"></a>
### P0-3. Mains and 24 V are not separated

**Evidence**
- At the PSU's left end, mains runs at about X = -198, Z 60 and 24 V at X = -198.5, Z 45. That is **about 15 mm apart**, with no wall or tie points.
- Mains arrives from the rear, so it passes DC pins 9 to 4 before reaching pins 1 and 2.
- The guide's rule is 10 mm separation (`WIRING_AND_ELECTRONICS.md:152`). Nothing holds the wires there.
- The 24 V side is deliberately not earthed. A loose live wire touching it may not blow the fuse, and could put mains on the bed, hotend and USB cable.

**Fix:** make the cover in P0-1 a two-level duct.

| Zone | Envelope | Contents |
|---|---|---|
| Outer duct, upper | X -226..-211, Y 26..200, Z 60..78 | L, N and PE only |
| Outer duct, lower | X -226..-211, Y 26..142, Z 41..57 | W06 and W07 only |
| Floor between them | 3 mm, unbroken | - |
| Terminal wall | 3 mm at **Y = 68.8**, between pins 3 and 4, full height | - |

- The combined envelope X -226..-192.6, Y 26..200, Z 41..78 is free. The closest part is the crossmember at 1.0 mm. I checked it against the frame and the bed at Z = 301 only, so repeat the clash test on the real part.
- The mains wires turn in from the upper duct to pins 1-3, behind their own closed outer wall. The 24 V wires pass outside that wall in the lower duct, on their way to the front of the PSU.
- Tie L, N and PE together within 25 mm of the terminals. Do the same for the DC group. A wire that comes loose must not be able to reach the other group.
- Design target: at least 8 mm surface distance between mains and 24 V metal. This is my target, not a certified value.

<a id="p0-4"></a>
### P0-4. Protective-earth instructions conflict and parts are missing

**Evidence**
- `WIRING_AND_ELECTRONICS.md:180` and W05 in `WIRE_SCHEDULE.csv` say to put the rings **under the bracket screws**.
- `ASSEMBLY_MANUAL.md:636` says never to do that. **The manual is right:** the printed bracket insulates the ring and creeps under load.
- The manual's 12 jumpers do connect all 13 bars. They need **21 bare-metal contact points**, or 22 if the star has its own screw.
- `cad/frame.py` contains **no bond points**.
- `BOM.csv` buys 120 M5 T-nuts and uses 116. Only 4 are left, so it is **17 short** (18 with a separate star). It lists no serrated washers. The manual mentions both only as extras (lines 68-69).

**Fix**
1. Replace guide line 180 with: "Bond every bar with 12 green jumpers. Give each contact its own M5×10 screw, ring, serrated washer and T-nut on **bare aluminium**. Never clamp a ring against a printed part." Change the W05 route to "inner bar faces, 40-50 mm from the corner".
2. Add to `BOM.csv`: 30 M5 T-nuts (covers this and the new mounts below), 25 M5×10 screws, 25 M5 external-tooth washers.
3. Add the star and the 21 points to the CAD as named markers, so the clash check protects them. The star at (-165, 220..230, 22) is free: 3 mm to the bracket, 7 mm to the tray.
4. Do not apply mains until all 14 readings (13 bars and the PSU case) pass. See P1-12 for the meter.

**Contact points, from the manual's jumper table**

| Bar | Points | Bar | Points |
|---|---:|---|---:|
| Rear bottom beam (+ star) | 2 | Front-right column | 2 |
| Rear-left column | 3 | Front bottom beam | 1 |
| Rear-right column | 3 | Front top beam | 1 |
| Left bottom beam | 3 | Right, left, rear top beams | 1 each |
| Right bottom beam | 2 | Base crossmember | 1 |
| Front-left column | 3 | **Jumper ring ends** | **24** |

Twenty-four jumper ends reduce to 21 screws where two rings share one, as the manual allows.

<a id="p0-5"></a>
### P0-5. The bed MOSFET module has no mount

**Evidence**
- `ASSEMBLY_MANUAL.md:596` says so directly: "The CAD has no mount for it."
- `electronics/harness.py:46` assumes a position of (175, 100, 50), but nothing is there. This 9.2 A module may also have a live heatsink.

**Fix**
1. Add `bed_mosfet_mount`, bolted to the top slot of the base crossmember with 2 × M5×8 and T-nuts.
2. Envelope: **X 145..205, Y 96..132, Z 40..104** (upright, preferred) or **X 144..204, Y 78..134, Z 41..81** (flat). Both are free of the frame and the Z stage over Z 0-301.
3. Listed module sizes disagree (60×50×33 mm and 70×45 mm). **Measure the delivered part first**, then use slotted M3 holes. The 70 mm version needs the envelope checked again.
4. Use nylon standoffs of at least 6 mm. Keep 10 mm clear around the heatsink, and shroud it if it is live.
5. Add two cable-tie slots within 30 mm of the terminals.

<a id="p0-6"></a>
### P0-6. The toolhead umbilical has no strain relief

**Evidence**
- `harness.py:51` places an anchor at (0, 215, 440), but there is no such part. A search of `cad/` finds no clamp on the frame or toolhead.
- That point is below the top of the toolhead (Z about 536-542) and beside belts at Z 446-456, so the loop can sag into them.
- The bundle has **16 conductors**, including the hotend supply. A pulled heater or thermistor wire can short, arc or read falsely.

**Fix**
1. Add `umbilical_mast` to the rear top beam: **X -15..15, Y 221..239, Z 440..560**, 2 × M5 and T-nuts, with a cable clamp at the top. This is free of the frame and Z stage. **I did not check it against the gantry, the toolhead sweep or the PTFE tube.**
2. Add `toolhead_cable_clamp` on `toolhead_backplate`: a two-screw saddle or two tie slots at least 20 mm apart, holding the sleeve, not single wires.
3. Keep the 570 mm free loop (the farthest reach is 421 mm) and a bend radius of at least 30 mm.
4. Set `ANCHOR` in `harness.py` to the new clamp and regenerate the wire schedule. Lengths will change.
5. Test: pull the sleeve with 20 N. No connector may move.

<a id="p0-7"></a>
### P0-7. The bed cable has no real anchor, and the wire is too short

**Evidence**
- `BED_ANCHOR = (200, 100, 230)` (`harness.py:55`) is in **mid-air**. The closest part, the spool holder, is 47 mm away. The schedule says "right post".
- The text asks for clamps at both ends (`WIRING_AND_ELECTRONICS.md:154`), but none is modelled or in the BOM.
- With 300 mm of Z travel and no clamp, the 9.2 A solder joints take all the bending. A cracked joint can arc under the bed.
- With a real anchor, W09 grows from 810 to **880-900 mm**. With W07 at 650 mm that is 1.53-1.55 m per colour. ELE-04 supplies **1.524 m**.

**Fix**
1. Add `bed_cable_anchor` to the rear-right column: **X 211..229, Y 205..220, Z 192..228** (free, 4.0 mm to the spool holder), 2 × M5 and T-nuts.
2. Add `bed_cable_clamp` to the moving bed **frame**, not the heated plate. Put it within 50 mm of the solder pads, and leave a slack loop between clamp and pads.
3. Set `BED_ANCHOR` to (220, 212, 210) and regenerate the schedule.
4. Buy **2 × ELE-04**, or 3 m per colour of fine-strand 14 AWG silicone.
5. Test: move the bed 0-300-0 fifty times by hand or at low speed. Then check resistance while flexing the loop.

<a id="p0-8"></a>
### P0-8. The bed thermal cut-off may never trip

**Evidence**
- A MOSFET usually fails switched on. Klipper's shutdown at 110 °C cannot open it, so the cut-off is the only automatic protection.
- With the bed stuck on, the project's own model (`analysis/thermal_power.py`) settles **below 130 °C in every case**:

| Bed | Final plate temperature |
|---|---:|
| Foam, constant 220 W | 123.8 °C |
| Foam, 220 W is the hot rating | 119.4 °C |
| Foam, 220 W is the cold rating | 103.6 °C |
| No foam | 92-107 °C |

- The cut-off has no clamp in the CAD or BOM. The manual only says "against the underside" (line 383). A poor contact makes it run cooler still.
- The RY part is listed for 250 V. I found no datasheet, so its holding temperature and **DC rating are unknown**.

**Fix**
1. Add a **manual-reset, normally closed bimetal cut-off: 115 °C ±5 °C, at least 15 A at 24 V DC or more**, in series with bed +24 V. Many of these are rated for AC only, so check the DC figure.
2. Keep the 130 °C one-shot in series as a backup, but replace the unbranded part with one that has a datasheet and a DC rating.
3. Add `bed_cutoff_clamp`: an **aluminium** strap over both bodies with thermal pad or paste, metal to metal on the plate and **under the foam**. Do not use a printed clamp or adhesive alone.
4. Cap bed targets at **100 °C** (P1-3), so the 115 °C part does not trip in normal use.
5. Remaining gap: a cold-rated bed stuck on settles near 104 °C and trips nothing. Do not leave the printer unattended without a smoke alarm.
6. Test the bimetal on the bench with a thermocouple before fitting it.

<a id="p0-9"></a>
### P0-9. The board fan bracket collides with the SKR Pico

**Evidence**
- I placed BTT's own STEP model at the CAD position and intersected it with `mcu_fan_bracket()` (`cad/frame.py:516-532`). The overlap is **373 mm³ across 10 solids**.
- It cuts into **all four motor sockets** (E, X, Y, Z1), which sit at board x 6.5-58.4, y 52.2-59.9. It also hits three 5.2 mm tall parts. The foot blocks the motor plugs.
- The project's clash check misses this because the mock-up (`frame.py:551-582`) puts the sockets on the wrong edge.
- The real drivers are in one row at board x = 12.8, 25.9, 39.0 and 52.1, y = 39.8. The 30 mm fan covers x 18-48 and **misses the two outer drivers**.
- The tray itself fits: the overlap is 1.3 mm³, from the pins under the terminals.

**Fix**
1. Replace the mock-up with BTT's STEP file, and rerun the clash check.
2. Remove the rear wall and foot. Carry the fan on a bridge from the tray's side rails, outside board x 0-85.
3. Use **two 3010 fans** side by side on `FAN3`, centred at board (17.5, 34) and (47.5, 34), which is CAD **(60, 116) and (90, 116)**. They cover all four drivers and stay clear of the plugs.
4. Raise the bridge floor from Z 49 to **Z 52 or more**. The tallest part under it reaches Z 50.2. The fan top then rises above Z 60, so update `MCU_Z_RANGE` and check the clearance again.
5. Put the right-hand leg at CAD Y 118-134, clear of the power terminals. Add one 3010 fan to the BOM.

<a id="p0-10"></a>
### P0-10. `screw_thread` is inverted

This is a function failure, not a hazard, apart from the risk of scraping the bed.

**Evidence**
- `printer.cfg:275` has `screw_thread: CW-M3`. In Klipper, `CW` means a clockwise turn **raises** the bed.
- Here the M3 screw enters from above into a fixed insert, so a clockwise turn **lowers** it.
- `SCREWS_TILT_CALCULATE` would therefore give every correction in the wrong direction.

**Fix**

```ini
[screws_tilt_adjust]
screw_thread: CCW-M3
```

Test: turn one screw a quarter turn as told and run it again. The error must shrink.

---

## P1 findings

<a id="p1-1"></a>
### P1-1. `verify_heater` margin on the bed is thin

Klipper needs 2 °C of rise every 60 s, or **0.0333 °C/s**. I used the project's thermal model (1066 J/K total) and Klipper's own check logic.

| Case | dT/dt at 95 °C | Time for 2 °C | dT/dt at 100 °C |
|---|---:|---:|---:|
| **Foam, constant 220 W (nominal)** | **0.0708 °C/s** | **28 s** | 0.0591 |
| Foam, 220 W is the hot rating | 0.0738 | 27 s | 0.0589 |
| Foam, 220 W is the cold rating | 0.0244 | 82 s | 0.0103 |
| No foam, constant 220 W | 0.0380 | 53 s | 0.0225 |
| No foam, 220 W is the hot rating | 0.0411 | 49 s | 0.0224 |
| No foam, 220 W is the cold rating | never reaches 95 °C | - | - |

A slow rise alone does not fault. The error must also build up to `max_error`, so I simulated the full PID loop:

| Case and target | `check_gain_time: 60` | `check_gain_time: 120` |
|---|---|---|
| Foam, constant 220 W, 60-105 °C | OK, 29-47 s spare | OK |
| Foam, cold rating, 100 °C | OK, only **2 s** spare | OK, 50 s spare |
| Foam, cold rating, 105 °C | **Fault** at 13.1 min, 94.2 °C | OK, but never reaches 105 °C |
| No foam, constant 220 W, 100 °C | OK, 13 s spare | OK, 73 s spare |
| No foam, constant 220 W, 105 °C | **Fault** at 12.8 min, 98.3 °C | OK, 54 s spare |
| No foam, cold rating, 100 °C | **Fault** at 10.7 min, 84.1 °C | Fault, correctly: the target is out of reach |

**Fix** in `printer.cfg:193-197`:

```ini
[verify_heater heater_bed]
max_error: 120
check_gain_time: 120
hysteresis: 5
heating_gain: 2
```

Do not lower `heating_gain` or raise `max_error`. Measure the cold bed resistance as well: 2.6 Ω means 220 W cold. A clearly lower value means the rating is hot, with a higher cold current. The model assumes 22 °C still air and typical foam properties.

### P1-2. `max_accel` exceeds the analysed limit

| Condition | MZV limit, mm/s² |
|---|---:|
| Nozzle at bed centre | 4808 |
| **Nozzle at the front** | **4321** |
| With panels | 4099 |
| Softer belts | 3650 |
| Configured | **4500** |

This affects ringing, not safety. **Fix:** set **4300** (or 3600 to cover every case) until `SHAPER_CALIBRATE` gives measured values. Change all of these together:

- `software/firmware/printer.cfg:41`
- `software/p300.yaml:18` and `:55`
- `software/p300_studio/machine_config.py:52` and `:144`
- `software/firmware/orca_p300_profile.json:46-72` (X, Y, extruding, travel)
- `software/firmware/prusa_p300_profile.ini:18, 19, 22, 24`

### P1-3. Temperature limits equal the shutdown limits

`macros.cfg:218-222`, `p300.yaml:29` and `machine_config.py:67` accept a bed target of 110 °C, and the macro accepts a 300 °C nozzle. Those are also Klipper's shutdown points, so any overshoot stops the print. **Fix:** keep `max_temp` as it is and cap the targets.

```jinja
{% if bed > 100 or bed < 0 %}
{% if nozzle > 290 or nozzle < cfg.extruder.min_extrude_temp %}
```

Also change the two error messages, and set `bed_temp_max: 100.0` in both Python and YAML files. `M140` and `M104` sent by hand bypass this guard.

### P1-4. Umbilical wire has poor flex life

- **Current is fine:** 2.5 A over two 22 AWG wires is 1.25 A each, about 1 °C rise and 0.2 V drop.
- **Bending is the problem:** common 7-strand 22 AWG has 0.254 mm strands, which strain about **0.42 %** at a 30 mm radius. Fine silicone wire with 0.08 mm strands sees about 0.13 %. The strand count of the SparkFun wire was not published where I looked, so the 7-strand figure is an assumption.
- One broken wire of a parallel pair goes unnoticed and overloads the other.

**Fix:** use one **18 AWG fine-strand silicone** wire per pole for W15 (20 AWG is the minimum), and fine-strand 24-26 AWG for signals and fans. Keep 22 AWG for fixed wiring only.

### P1-5. The bed thermistor uses the same hook-up wire

W10 moves with the bed and passes near a 100 °C plate. **Fix:** 24-26 AWG fine-strand silicone or PTFE, clamped with W09 but not twisted with it.

### P1-6. JST-XH is used as an inline connector

W11-W13 and W16-W18 use it at the motor, sensor or fan end. XH is a wire-to-board family with little locking force. **Fix:** JST-SM or Molex Micro-Fit 3.0 for inline joints, supported at the toolhead clamp.

### P1-7. PSU mounting screws have no margin

An M4×8 screw through the 5 mm tray enters the PSU by exactly **3.0 mm**, which is Mean Well's maximum. A thinner print could push it into live parts. The screws are also missing from `BOM.csv`. **Fix:** add a 1 mm M4 washer under each head (2.0 mm engagement), and add 2 × M4×8 and 2 washers to the BOM.

### P1-8. Only one mains pole is switched and fused

On a reversible plug, such as Schuko, that pole may be neutral. The PSU then stays live when switched off. **Fix:** use an inlet with a **double-pole** switch. Confirm the supplied fuse is marked T10A 250 V. Always unplug before opening a cover.

### P1-9. 24 V reuses mains wire colours

W06 is cut from the mains lead, so black and white carry 24 V in one place and mains in another. **Fix:** use red and black 18 AWG for W06, or sleeve both ends in red and black and label them "24 V DC".

### P1-10. PSU overload may act before the bed fuse

The PSU limits at 110-140 % (16-20 A). A 15 A fuse does not open quickly there, so a short may show up as the PSU cycling rather than a blown fuse. A partial fault of 12-16 A may clear neither. The 14 AWG wire itself is still protected. **Fix:** keep the 15 A fuse. Add to the manual: "If the PSU cycles on and off, unplug it and look for a bed short. Do not fit a larger fuse."

### P1-11. X beam and bed frame are not earthed

Neither is one of the 13 bonded bars. This is acceptable only while mains and 24 V stay separated (P0-3). **Fix:** run a fine-strand 18 AWG earth in the bed cable to the bed frame. The X beam is optional.

### P1-12. The specified meter cannot prove the earth limit

The manual asks for a meter with 0.1 Ω resolution (line 55) to prove less than 0.1 Ω. **Fix:** use a milliohm meter or a 4-wire test: pass 1 A from a bench supply and check for less than 100 mV.

### P1-13. EU harmonics

Note 10 in the LRS-350 datasheet limits its use on EU public mains above 75 W. The docs mention Europe. **Fix:** specify a PSU with active PFC for EU builds, and check its size and terminal layout.

### P1-14. Board output rating is unconfirmed

A search result for the BIQU FAQ gives **240 W at 24 V** for the bed output. The page refused direct access, so I could not read it. At that rating 220 W would be 92 % load. **Fix:** keep the external module. Remove the "bed straight on `HB`" alternative, or mark it "not supported".

### P1-15. USB Power jumper and "P21" label need a check

- The rule to remove **USB Power** before using 24 V is sound and consistent across the docs. No readable BTT text confirmed it.
- BTT's pin drawing confirms bridging gpio22 to `PROBE`, but not the name "P21".

**Fix:** keep both rules, and add a photo of the real board with each jumper marked.

### P1-16. Z travel before probe calibration

`z_offset: 5.0` errs on the safe side, with the nozzle high. It also means a command of Z = 300 can really reach about 303 mm, past the bumpers at 301 mm. **Fix:** do not go above **Z 290** until `PROBE_CALIBRATE` is saved. Add that to the manual.

### P1-17. Wiring lengths are generated from unmodelled points

The MOSFET, both cable anchors and the earth star are bare coordinates in `harness.py:45-55`. That is how P0-5 to P0-7 went unnoticed. **Fix:** take those coordinates from the CAD parts, and fail the build if a point is more than 5 mm from its part.

---

## VERIFIED OK

### Mains and 24 V

| Item | Evidence |
|---|---|
| Mains chain order | C14, T10A in live, rocker, PSU L. Earth goes to the star first, then PSU terminal 3 |
| PSU terminal numbering | Matches the datasheet: 1 L, 2 N, 3 earth, 4-6 -V, 7-9 +V, pin 1 at the front |
| 18 AWG mains with T10A | 6.8 A at 115 V. A slow-blow fuse suits the 60 A inrush |
| PSU load | 318 W peak, 91 % |
| 14 AWG for the bed | 9.17 A, 0.10-0.12 V drop per section |
| 18 AWG to the board | 4.1 A, 0.10 V drop |
| 15 A bed fuse | 61 % load; about 80 % with a cold, hot-rated bed |
| 7.5 A board fuse | 54 % load |
| 25 A MOSFET module | 37 % load |
| MOSFET control | Its input is fed by the board, so a dead board turns the bed off |
| Cut-off current | 61 % of the 15 A listed. DC rating is open, see P0-8 |
| Earth jumper network | 12 jumpers connect all 13 bars. 26 rings needed, 50 bought. About 1.85 m of green wire needed, 3 m bought |

### SKR Pico

| Item | Evidence |
|---|---|
| GPIO, UART addresses, heaters, fans, sensors | Match Klipper's generic SKR Pico config and BTT's pin drawing |
| X-DIAG and Y-DIAG fitted, X/Y stop sockets empty | Confirmed by the BTT manual |
| Probe selector to `PROBE` | Confirmed on the pin drawing |
| 24 V input polarity | +24 V is the square `POWER` pad at the board corner, GND the round pad next to `HB`. Confirmed on BTT's pin drawing and underside print |
| Tray hole pattern | Matches BTT's STEP model |

### Firmware against CAD

| Item | Firmware | CAD | Result |
|---|---|---|---|
| Origin | X0 Y0 | (-150, -177) | OK |
| X endstop | 300 | Bumper at 300.2 | OK |
| Y endstop | 311 | Hard stop at 311.2 | OK |
| Klicky dock X | 32.0 | -118 + 150 = 32.0 | OK |
| Klicky dock Y | 308.6 | 156 - 24.4 + 177 = 308.6 | OK, inside 311 |
| Probe offsets | x 0, y 24.4 | 0, 24.4 | OK |
| `z_offset` | 5.0 | 5.8-8.1 | OK, deliberately safe; must be calibrated |
| Safe Z and mesh Z | 15 and 12 | Probe hangs up to 8.1 | OK |
| Mesh area | Nozzle Y 5.6-260.6 | Inside travel | OK |
| Bed screw positions | `screws_tilt_adjust` | Match | OK, direction wrong (P0-10) |
| Z `rotation_distance` | 2 | TR8x2, 2 mm lead, 1:1 | OK, 1600 steps/mm |
| X/Y `rotation_distance` | 40 | GT2 × 20 teeth | OK |
| Extruder `rotation_distance` | 53.5 with gearing | Matches `component_specs.json` | OK, calibrate |
| Undocking sideways | 35 mm | Clears the dock by 0.6 mm | OK but tight; test slowly |
| Extruder `verify_heater` | 120 / 20 / 5 / 2 | Klipper defaults | OK |

---

## BOM additions

| Item | Qty | For |
|---|---:|---|
| M5 T-nut, 6 mm slot | 30 | P0-4 to P0-7 |
| M5×10 screw | 25 | P0-4 |
| M5 external-tooth washer | 25 | P0-4 |
| M5×8 screw | 6 | P0-5 to P0-7; check spares first |
| 14 AWG silicone, red and black | 1 more kit | P0-7 |
| 115 °C manual-reset NC cut-off, 15 A DC | 1 | P0-8 |
| 130 °C one-shot with datasheet and DC rating | 1 | P0-8 |
| Aluminium strap and thermal pad | 1 set | P0-8 |
| 3010 fan, 24 V | 1 | P0-9 |
| Nylon M3 standoffs | 4 | P0-5 |
| UL 94 V-0 filament | 1 spool | P0-1 to P0-3 |
| M4×8 screw and M4 washer | 2 each | P1-7 |
| 18 AWG and 24-26 AWG fine-strand silicone | as cut | P1-4, P1-5 |

New printed parts: `psu_terminal_cover` (with duct), `iec_inlet_cover`, `bed_mosfet_mount`, `umbilical_mast`, `toolhead_cable_clamp`, `bed_cable_anchor`, `bed_cable_clamp`, and a revised `mcu_fan_bracket`.

## Release gate before mains

- [ ] A 12 mm rod touches no mains metal at the PSU or the inlet
- [ ] A tug on each mains wire moves no terminal, and no loose wire can cross to the 24 V side
- [ ] All 14 earth readings are below 0.1 Ω by milliohm meter or 4-wire test
- [ ] Voltage selector is set to the local mains
- [ ] Open circuit from L and N to earth, and from L and N to 24 V
- [ ] Bed cut-offs are clamped to bare aluminium and read closed when cold
- [ ] First power-up is on a GFCI/RCD outlet, with all 24 V loads unplugged

## What this audit did not verify

- **No physical tests.** Real contact resistance, temperatures and wire flex life are unknown.
- **New parts are envelopes only.** Each needs modelling and a full clash check. The mast has not been checked against the moving gantry.
- **Unbranded parts:** MOSFET module size and quality, RY cut-off behaviour, inlet tab width and the supplied fuse.
- **Bed rating:** whether 220 W is the hot or cold figure. This drives P1-1 and P0-8.
- **Compliance:** this is an engineering review, not a certification. Have a qualified electrician check the mains wiring.

## Sources

- [Mean Well LRS-350 datasheet](https://www.meanwellusa.com/upload/pdf/LRS-350/LRS-350-spec.pdf): terminals, overload, inrush, screw depth, Note 10
- [Klipper](https://github.com/Klipper3d/klipper): `verify_heater.py`, `screws_tilt_adjust.py`, generic SKR Pico config
- [BTT SKR-Pico repository](https://github.com/bigtreetech/SKR-Pico): manual, pin drawing, schematic, STEP model
- [BIQU SKR Pico FAQ](https://support.biqu3d.com/hc/en-us/articles/6339966579865-SKR-PICO-V1-0-FAQs): seen through a search result only
- Project files as cited by line
