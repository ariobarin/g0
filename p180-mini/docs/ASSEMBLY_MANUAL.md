# P180 Mini: build it

![P180 Mini](images/p180_iso_front_right.webp)

A small printer, four bars of aluminium and a free Saturday. Take your time, enjoy it.

| | |
|---|---|
| **Time** | 2 to 3 hours to assemble, an estimate. Printing the parts and first calibration come on top |
| **You need** | Hex keys 2, 2.5, 3 and 4 mm, 0.01 mm calipers, a machinist square, feeler gauges, a multimeter, crimpers for ferrules, JST-XH and terminals, a soldering iron with M3 insert tip |
| **Not in the BOM** | Filament, NLGI #2 lithium grease, polyimide tape, zip ties, insulating sleeve, a USB-C cable. Optional: 4 magnets Ø6 × 3 mm for the cowl, a computer or Pi for Klipper |

**Read this first**

- Nobody has built this printer yet. The parts have been checked in calculation and CAD only. **Dry-fit each step** and expect small surprises.
- This manual matches CAD Rev 1.1. Print only STLs from the same revision.
- **Never run the printer without `z_top_cap`.** It is the only thing that stops the arm from leaving the top of its rail.
- Step 7 is mains wiring. Unplug, always.

**Directions:** the spool is on the left, the power switch on the right, the bed slides front to back.

**Tightness:** M5 into aluminium 2.5 N·m. M3 into rails, carriages and motors 0.8 N·m. M3 into inserts 0.5 N·m. If plastic starts to creak, stop.

---

## Step 0. Check what arrived

Fifteen minutes here saves an afternoon later. Order nothing extra and print nothing until this list is done.

**Order questions, ask the seller before you pay**

- [ ] The tray (BED-02) has a **170 × 170 mm** corner pattern on the Series B 235 version
- [ ] The lead screw has **2 mm lead**, not 8 mm

**Calipers out**

| Measure | Should be | If not |
|---|---|---|
| 2040 bars | 305, 305, 310, 200 mm, ends square within 0.05 mm across 40 mm | File the end of the 310 mm tower bar, it sets how upright the tower stands |
| The two 305 mm bars side by side | Same length within 0.2 mm | Use the better one for the arm |
| Slot | 6 mm wide, takes a T-nut | Wrong profile, return it |
| Lead screw, turn the nut 10 times | It moves **20 mm** | 80 mm means 8 mm lead. **Do not use it, the arm would drop** |
| NEMA17 body | 34 mm long, shaft 20 mm | A longer body hits the bed or spine |
| Bed plate thickness | 5.0 mm | Tell the CAD: change `t` in `component_specs.json` |
| Bed holes | 170 × 170 mm | Do not drill the heater |
| Bed resistance | 6 to 7 Ω | Wrong voltage version |
| HGX-Lite mounting holes | **Not published. Measure them** | Change `EXTR_XY` in `cad/toolhead.py`, then print `toolhead_plate` |
| Probe body | 17 mm wide, 28 to 32 mm long | Adjust the probe pocket |
| Fuse | T5A, 5 × 20 mm | Do not use the one that came in the inlet |

**Screws that go into blind holes.** Too long and they bottom out: the joint feels tight and is loose. Put the screw through the real parts and measure what sticks out:

| Joint | Screw | Must stick out |
|---|---|---|
| Z carriages to `z_bracket` | M3×8 | 2.5 to 3.3 mm |
| X carriage to `toolhead_plate` | M3×8 | 2.5 to 3.3 mm |
| **Tray and `y_belt_spacer` to the Y carriage** | **M3×12 with a 0.5 mm M3 washer** | **2.0 to 3.0 mm. Never leave the washer out:** without it the screw can hit the end of the 3.5 mm thread |
| Motors | M3×8 | 3 to 4.3 mm |
| Anything into a 2040 slot | M5, M3 | 3 to 5.5 mm |

Too long? Add one more thin washer under the head.

**Mains connectors, no power near them.** Put the inlet in the empty `mains_cover` and look inside. The room behind the five blades is 24 mm. **All five 6.3 mm female receptacles must be fully insulated — reject bare or partly covered terminals** (PSU neutral lead passes 0.29 mm from a receptacle). It takes 20 mm fully insulated female receptacles and an 8 mm wire bend. If the leads on your inlet are longer, uninsulated, or stiffer than that, stop and replace them with shorter or angled fully insulated receptacles.

---

## Step 1. Print the parts

16 designs, 30 pieces, about 700 cm³ of plastic if printed solid. They are sized for a Bambu P1S. Each STL already lies the right way: **do not turn it.** The direction carries the load.

**For every part:** 0.4 mm nozzle, 0.2 mm layers, **supports off**, 5 top and 5 bottom layers, seam aligned, textured PEI plate. Dry the filament first.

| Part | Pieces | Material | Walls | Infill | Lies on | Notes |
|---|---:|---|---:|---:|---|---|
| `motor_mount` | 2 | PETG | 5 | 40 % gyroid | its lower edge | **Never motor plate down:** the belt would slowly bend it |
| `belt_end_cap` | 2 | PETG | 5 | 40 % gyroid | the belt side | |
| `z_motor_mount` | 1 | PETG | 5 | 40 % gyroid | the rear wall | |
| `z_bracket` | 1 | ASA | 6 | 50 % gyroid | its left end | 5 mm brim. Holds the whole arm |
| `z_top_cap` | 1 | PETG | 5 | 40 % gyroid | its roof | The Z end stop. Do not skip it |
| `toolhead_plate` | 1 | ASA | 5 | 40 % gyroid | the right side | 5 mm brim. Measure the extruder first |
| `hotend_clamp` | 1 | ASA | 4 | 40 % gyroid | the fan face | |
| `part_duct` | 1 | ASA | 3 | 15 % gyroid | the front skin | Slow outer wall, 60 mm/s |
| `y_belt_spacer` | 1 | ASA | 5 | 50 % gyroid | the right face | 5 mm brim |
| `psu_cradle` | 2 | PETG | 4 | 25 % gyroid | the front face | 5 mm brim, small contact area |
| `mains_cover` | 1 | **PETG, V-0 rated** | 4 | 25 % gyroid | the front wall | Must not burn. Do not swap for normal PETG |
| `mcu_tray` | 1 | PETG | 3 | 15 % gyroid | the floor | |
| `mcu_lid` | 1 | PETG | 3 | 15 % gyroid | the roof | |
| `spool_arm` | 1 | PETG | 5 | 30 % gyroid | the front face | |
| `foot` | 5 | TPU 95A | 4 | 40 % gyroid | its bottom | External spool, 25 mm/s |
| `cable_clip` | 8 | PETG | 3 | 100 % | its side | |

| Material | Nozzle | Bed | Part fan | P1S door and lid |
|---|---:|---:|---:|---|
| PETG and V-0 PETG | 250 °C | 75 °C | 30 to 50 % | lid off or door open |
| ASA | 260 °C | 100 °C | 0 to 20 % | closed, wait 15 min to warm up, ventilate the room |
| TPU 95A | 225 °C | 45 °C | 50 % | open |

Use the filament maker's numbers where they differ. Wall counts and infill are this manual's choice; the strength check assumes solid sections.

**Then:** clean the holes, press the M3 inserts in at about 240 °C (PETG) or 260 °C (ASA) until they sit flush, and let them cool before use.

**Optional upgrade, `tower_foot`.** The calculation puts the first sway of the arm at 14 Hz. A printed bar with two more feet across the spine would raise that to about 20 Hz and calm tall prints. It is not in the CAD, the STLs or the BOM, and you do not need it. Details: [ENGINEERING_ANALYSIS.md](../analysis/ENGINEERING_ANALYSIS.md).

---

## Step 2. The frame: four bars

![Exploded view](images/p180_exploded.webp)

| Bar | Length | Job |
|---|---|---|
| Y beam | 305 mm | Lies front to back, carries the bed |
| Spine | 200 mm | Lies left to right, joins beam and tower |
| Tower | 310 mm | Stands up |
| Arm | 305 mm | Goes on later |

1. **Scrape the five earth spots now**, while the bars are loose: two on the left face of the beam, two on the front face of the spine, one on the right face of the tower. Bright metal, about 12 mm across.
2. Slide spare T-nuts into the slots you will close: rails, feet, cradles, board tray.
3. Lay beam and spine on a flat table, 40 mm side upright. Join them with **four corner brackets**. Use their T-nuts, but **our M5×8 screws**: the 10 mm screws of the set reach the slot floor. No washers, there is no room for them. Finger tight.
4. Put the square in the corner. Tighten a little, check, tighten more. **Target: gap under 0.10 mm at 100 mm.**
5. Stand the tower on the left end of the spine. Bolt the **8-hole joint plate** behind it (8 × M5×8) and one corner bracket on its right side. Finger tight.

**Square the tower.** This is the most important minute of the build. An error here tilts the arm.

6. Square against the spine, seen from the front. Then square against the table, seen from the side.
7. Slide a 0.10 mm feeler gauge under the square at 100 mm height. **It must not go in.**
8. Tighten the plate screws crosswise, half a turn at a time. Check both directions again.
9. Screw on the three frame feet with **M5×8**, one each. An M5×12 would hit the slot floor: it feels tight and the foot stays loose. The other two feet belong to the PSU cradles.

---

## Step 3. Rails and carriages

1. Wipe the rails. Keep each carriage on its plastic strip until it moves to the rail: **balls fall out.**
2. Beam: 250 mm rail on top, flush with the front (idler) end of the bar. Arm: 250 mm rail on the front, in the upper slot, flush with the right (idler) end of the bar. **Tower: 300 mm rail on the front, in the slot nearer the bed, positioned with its upper end exactly 5.6 mm below the top of the tower** (4.4 mm above the tower foot) — this exact height is required so `z_top_cap` stops the upper carriage with 1.0 mm of rail still remaining.
3. Use M3×8 with M3 T-nuts in every second hole. Line the rail up with the calipers from the bar edge: **same distance at both ends within 0.05 mm.** Tighten from the middle outward.
4. Slide on the carriages: one on Y, one on X, **two on Z**. Add a little lithium grease. They should glide by hand with no tight spot.

---

## Step 4. The Z drive and the arm

The order matters here. **Arm and bracket are joined on the bench first.** Once the bracket is on the tower, the tower blocks two of the four arm screws after 8 and 12 mm of travel.

1. Bolt `z_motor_mount` to tower and spine. Fit the Z motor (4 × M3×8).
2. **On the bench:** lay the arm in the channel of `z_bracket`. Four M5 T-nuts sit in the rear slots, three below and one above, **6, 28.5 and 73.5 mm (two) from the left end of the arm**. Push the arm against one side of the channel over its whole length, so that it lies parallel. Fit 4 × M5×12 from behind and **tighten them now**. You cannot reach two of them later.
3. Still on the bench: brass nut on the lobe, 4 × M3×16 with lock nuts below. **Leave them loose.**
4. Slide the two Z carriages to mid-height, 70 mm between their centres. Put a box under the arm. Offer arm and bracket up from the front and fit 8 × M3×8. All eight are open from the front as long as the X motor is off.
5. Take the box away and slide the three tower cable clips into the tower slots first (they cannot enter once the top cap is fitted). Set **`z_top_cap`** on the tower, lip to the front, and fit its 3 × M5×8: one in front, one on each side. The roof must sit flat on the tower. *(Fit `z_top_cap` before the lead screw: the lead screw blocks a straight approach to the left M5×8 screw.)*
6. Clamp the 5 mm side of the coupler on the motor shaft. Slide the lead screw up from below or feed it through the nut into the coupler (with `z_top_cap` already fitted and the arm lowered), ensuring it rests solidly on the motor shaft, then tighten the coupler.
7. **Check the stop.** Turn the screw by hand until the upper carriage touches the lip. The whole carriage must still be on the rail, with about 1 mm of rail left above it. If the carriage runs past the end of the rail, loosen the Z rail screws and shift the rail upward until its upper end sits 5.6 mm below the top of the tower. Turn back at once.
8. Turn the screw by hand from bottom to top. If it binds, let the nut find its own place. Then tighten the four nut screws at the **lowest** position and test again.
9. Grease the screw with **NLGI #2 lithium grease. Never PTFE spray or thin oil:** friction is what holds the arm up with the power off.

**Level the arm.** Do it now, before the X motor covers one of the screws. Measure from the arm to the top of the beam rail plane at both ends of X. Loosen the eight M3 screws of the bracket a little, turn the arm in their play until both ends match **within 0.1 mm**, and tighten them crosswise.

**Drop test.** Let go. The arm must stay where it is, also after you tap it. If it sinks, the screw has the wrong lead or the wrong grease.

---

## Step 5. The bed

1. Bolt `y_belt_spacer` and the tray to the Y carriage (4 × M3×12, **an M3 washer under each head, measured in step 0**). Do this before the bed covers them.
2. Fit the thermal cut-off into the red bed lead, see [wiring guide, section 5](../electronics/WIRING_AND_ELECTRONICS.md#5-bed-and-cut-off).
3. Put **two M3 nuts** on each corner screw as spacers and bolt the bed on (4 × M3×20 countersunk, lock nuts below). Snug, not hard: the plate grows when hot.
4. Set the steel sheet on top. The magnets are in the bed. Leave the adhesive magnet in its bag.
5. Push the bed to both ends. Nothing may touch, and the leads must not pull.

---

## Step 6. Motors and belts

X and Y use the same mount and the same end cap, turned over.

1. On the bench: pulley on each motor, loose. Motor on each `motor_mount` (4 × M3×8).
2. Bolt a mount to the rear of the beam and one to the left end of the arm. Slide a `belt_end_cap` with its toothed idler on the other end. Fit the Y idler axle now: later the mains cover is in the way.
3. Cut the belt in two pieces of about 690 mm. **Teeth face inward.** Loop each one round pulley and idler and press both ends into the toothed clamp, at least 6 teeth each.
4. Line the pulley up with the belt and tighten its set screws, one on the flat of the shaft.
5. Slide the end cap outward to tension the belt, then tighten its screws.

**Tune it like a guitar.** Pluck the long free run between pulley and idler (294 mm) and read the note with a phone app:

| Reading | Belt tension | |
|---:|---:|---|
| 115 Hz | 35 N | lower limit |
| **123 Hz** | **40 N** | **aim here, on both axes** |
| 130 Hz | 45 N | upper limit |

---

## Step 7. Toolhead and electronics

![Toolhead](images/p180_toolhead_detail.webp)

1. Bolt `toolhead_plate` to the X carriage (4 × M3×8, measured in step 0).
2. Bolt the probe in its pocket with **2 × M3×20 through its own two holes**. Do this now: the clamp, the fan and the cowl cover these screws.
3. Set the hotend's groove into the plate, add `hotend_clamp` (2 × M3×20). It must not turn. **The probe face sits 2.0 mm above the nozzle tip.** Check with a feeler gauge: 1.8 to 2.2 mm.
4. Bolt on the extruder, then the hotend fan, blowing **onto** the heatsink.
5. Fit the blower in `part_duct`, push the cowl on and hold it with its **one M3×8 screw**. That screw is all it needs. The four pockets are for optional Ø6 × 3 mm magnets; check that they attract before you press them in.
6. Bolt the two cradles to the beam and slide the PSU in, terminals to the front. **No screws into the PSU case.** Fit the two outer feet with M5×20 and lock nuts.
7. Bolt `mcu_tray` to the beam. Lay the board in.

**Now wire it**, following the [wiring guide](../electronics/WIRING_AND_ELECTRONICS.md) from top to bottom. It takes you through mains, earth, 24 V polarity, the probe and the jumpers. Do not skip its measurements. The three that matter most:

- [ ] `mains_cover`, inlet and wires fit together **with the cord unplugged**: no receptacle is bent or pressed, and the cover closes without force. Bend the leads of PSU 1 and 2 down and to the left, so that they pass below the upper receptacles
- [ ] Rocker off: **no** connection from plug L to PSU 1
- [ ] Plug earth pin to beam, spine and tower: **below 0.1 Ω**
- [ ] POWER on the board: **upper pin 0 V, lower pin +24 V**, with the motor sockets at the top

8. Snap in the cable clips. Move X, Y and Z by hand to every end. No wire may pull or rub.
9. Close `mains_cover` with both screws, then `mcu_lid`. To remove `mains_cover` later (with the inlet still in it), take out its two screws, pull it **45 mm forward** (stopping before the Y belt end cap and idler axle at 51 mm), then **slide it to the right**.
10. Fit `spool_arm`, the spool and the PTFE tube. **The spool lifts 4.6 mm, then slides sideways** over the lip of the spindle.

---

## Step 8. Wake it up

**Install**

1. Install Klipper (2025+ release) with Mainsail or Fluidd on your computer or Pi. Do **not** keep `[include mainsail.cfg]` or `[include fluidd.cfg]` in `printer.cfg`, because G0's configs already define those host sections and macros.
2. Build the firmware: `make menuconfig`, choose **Raspberry Pi RP2040**, no bootloader, USB. Run `make`. With 24 V off, fit the **BOOT** and **USB Power** jumpers on the SKR Pico V1.0, plug in USB, and copy `out/klipper.uf2` to the `RPI-RP2` drive (on headless Linux/Pi: `sudo mount /dev/sda1 /mnt && sudo cp out/klipper.uf2 /mnt/ && sudo umount /mnt`). Remove **both** jumpers before powering from 24 V.
3. Copy [printer.cfg](../software/firmware/printer.cfg) and [macros.cfg](../software/firmware/macros.cfg). Put your board's id from `ls /dev/serial/by-id/*` in `[mcu]`.

**Test one thing at a time.** Keep a hand on the power switch.

| # | Do | See |
|---:|---|---|
| 1 | Look at the temperatures | Both near room temperature |
| 2 | Hotend to 50 °C, then bed to 40 °C | Only the right one rises. Fan starts above 50 °C |
| 3 | `STEPPER_BUZZ STEPPER=stepper_x`, then `_y`, `_z`, `extruder` | Only that motor moves, 1 mm first to +. Wrong way: add or remove `!` at `dir_pin` |
| 4 | Put a **steel ruler** under the probe, `QUERY_PROBE` | `TRIGGERED` |
| 5 | Take the ruler away, `QUERY_PROBE` | `open`. Always the same answer? Check jumper JP2. **Do not go on** |
| 6 | Set `variable_probe_tested: True` in `macros.cfg`, `RESTART` | Z may home now |
| 7 | `G28 X`, then `G28 Y` | Arm rises 2 mm **once**, then the axis runs to its end cap and stops softly |
| 8 | `G28` | Goes to the bed centre, rises 2 mm more if the probe still sees the bed, then probes |
| 9 | `G1 Z180 F300`, hand on the power switch | Stops about 1 mm below `z_top_cap`. It must not touch |

Homing grinds? Raise `driver_SGTHRS` by 10. Stops too early? Lower it by 10.

`X` is + to the right. `Y` is + when the bed moves to the front. `Z` is + when the arm moves up.

**Tune**

1. `G1 X90 Y90`: the nozzle must be over the bed centre. If not, correct `position_endstop` and `position_max`.
2. `PID_CALIBRATE HEATER=extruder TARGET=220`, then `PID_CALIBRATE HEATER=heater_bed TARGET=60`, then `SAVE_CONFIG`.
3. With the bed at 60 °C: `G28`, `PROBE_CALIBRATE`, paper test, `ACCEPT`, `SAVE_CONFIG`. Expect about 2 mm.
4. `BED_MESH BED=60`. Over 0.4 mm from left to right means the arm is not level: go back to step 4.
5. Extruder: mark 120 mm of filament, feed 100 mm slowly, correct `rotation_distance`.
6. `SHAPER_CALIBRATE` with an ADXL345. The shipped 65 Hz (X) and 35 Hz (Y) are **calculated guesses**. Then set `max_accel` to what the result allows. It ships at 3,300 mm/s².
7. Print a skew test and enter it with `SET_SKEW`, see the note in `printer.cfg`.

---

## Step 9. First print

1. In OrcaSlicer import [orca_p180_profile.json](../software/firmware/orca_p180_profile.json) as a printer. Use a generic PLA and 0.2 mm profile. Or slice without Orca:

   ```bash
   python p180-mini/software/p180_slice.py slice cube.stl -o cube.gcode --preview
   ```

2. Load PLA with `LOAD_FILAMENT TEMP=215`.
3. Print a 20 mm cube. The bed needs about 6 minutes to reach 60 °C.
4. Watch the first layer. Turn Z up or down with the baby-step buttons until the lines touch and lie flat.
5. Measure the cube: 20.0 mm ± 0.1 in X, Y and Z.

**You built a 3D printer.** Print it a name plate.

| Material | Nozzle | Bed | Warm-up (calculated) |
|---|---:|---:|---:|
| PLA | 215 °C | 60 °C | 6 min |
| PETG | 240 °C | 80 °C | 10 to 13 min |
| ABS, ASA | 250 °C | 90 °C | 14 to 20 min, put a box around it for draughts and **stay with it** |

100 °C works only for short prints and can take up to 40 minutes.

---

## When something is off

| You see | Look at |
|---|---|
| Bed heats, then Klipper stops with `not heating at expected rate` | A draught, a loose thermistor, or a blown cut-off (no beep through the red lead) |
| Bed does not heat at all | The one-shot cut-off opened. Find out why before you replace it |
| Arm sinks with power off | Lead screw is not 2 mm lead, or it has thin oil or PTFE on it |
| Ripples after corners in Y | Run `SHAPER_CALIBRATE`, lower `max_accel` |
| Slow waves on tall prints | The arm sways near 14 Hz. Lower `max_accel`, or make the optional `tower_foot` |
| Squares come out as diamonds | `SET_SKEW` |
| `Probe still triggered after 8 mm of lift` | Broken probe wire, or metal under the probe |
| Homing stops in mid-travel | Lower `driver_SGTHRS`, check for a tight spot |

**Care.** After 10 hours: unplug, retighten the tower, bracket, `z_top_cap` and motor mounts, check the belt note. Every 3 months: fresh grease on the screw and rails, measure the earth connections.
