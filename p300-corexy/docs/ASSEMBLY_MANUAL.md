# P300 CoreXY: assembly and commissioning manual, Rev 3.2

> **G0-300 build hold. Keep the machine unpowered.** The heater fault analysis, mains protection and mechanical fit checks still have open findings. See the [build review](BUILD_REVIEW.md) before buying, printing or assembling. Published v1.0 files predate this revision.

This manual covers the **G0-300 (P300-Pro)** build: [BOM.csv](../bom/BOM.csv), [CAD parameters](../cad/params.py), [full assembly STEP](https://github.com/ariobarin/g0/releases/download/v1.0/P300_CoreXY_Full_Assembly.step), [printer.cfg](../software/firmware/printer.cfg). P300-Eco has no CAD and cannot be built from it.

Use matching local exports from `python cad/assembly.py --export` and `python cad/assembly.py --wired`. The steps below are a draft for review.

> **Danger.** Mains voltage and stored energy can be lethal. A qualified person must isolate and verify the equipment is dead before access. A fixed delay alone cannot establish that.

![Complete P300](images/full_iso_front_right.webp)

## Contents

- [Pre-build checklist](#pre-build-checklist)
- [Section 1: 3D printing guide](#section-1-3d-printing-guide)
- [Section 2: extrusions and frame](#section-2-extrusions-and-frame)
- [Section 3: Z stage and heated bed](#section-3-z-stage-and-heated-bed)
- [Section 4: CoreXY gantry and belts](#section-4-corexy-gantry-and-belts)
- [Section 5: toolhead and Klicky probe](#section-5-toolhead-and-klicky-probe)
- [Section 6: spool holder and filament guide](#section-6-spool-holder-and-filament-guide)
- [Section 7: electronics and earth](#section-7-electronics-and-earth)
- [Section 8: firmware, calibration, first print](#section-8-firmware-calibration-first-print)
- [Troubleshooting](#troubleshooting)

## Conventions

- Dimensions are in mm. X = 0, Y = 0 is the frame centre. Z = 0 is the underside of the bottom extrusions.
- Seen from the front, +X is right, +Y is rear, +Z is up.
- Klipper X0 Y0 is the front-left corner of the print area, at CAD (-150, -177).
- SHCS is a socket-head cap screw. BHCS is a button-head cap screw.

### Tightening torque

These are general workshop values. The project analysis does not cover them. Stop earlier if plastic starts to deform.

| Joint | Torque |
|---|---:|
| M5 into T-nut, through a printed part | 2.5-3 N·m |
| M3 rail screws, M3 into MGN12H carriage | 0.8-1.0 N·m |
| M3 into heat-set insert, M3 rod clamp screws | 0.5 N·m |
| **Bed yoke cap screws** | **0.2 N·m.** More dents the bearing or pulls the insert |
| Pulley and lock-collar set screws | 0.7 N·m |
| M5×40 idler shafts | **Front shafts on hold.** Verify the inner-race stack and preload in a fixture before specifying the clamp. Both idlers must spin freely. |
| Floating Z-nut screws, bed screws | Set by position. See Section 3 |

## Pre-build checklist

### Tools

- [ ] Metric hex keys, 1.5 to 5 mm, including a ball-end 4 mm key
- [ ] Torque screwdriver that reads 0.2 to 3 N·m, or practise 0.2 N·m on a spare screw
- [ ] Temperature-controlled soldering iron with an M3 heat-set tip
- [ ] Machinist square, 100 mm or longer
- [ ] Calipers, 0.01 mm resolution, and a 1 m tape or rule
- [ ] Ferrule crimper (BOM line ELE-14)
- [ ] Insulated-terminal crimper for M5 rings, forks and spades
- [ ] JST-XH crimper
- [ ] Multimeter that resolves 0.1 Ω
- [ ] Mitre saw or hacksaw with a guide, flat file, deburring tool
- [ ] Drill, 3.4 mm and 4.0 mm bits, 8 mm hole punch, eye protection
- [ ] Scraper or abrasive pad to remove anodising at earth points
- [ ] Manufacturer drawings for the relay coil, suppression diode and socket

### Materials to add to the BOM order

All screws, nuts, washers, shims and T-nuts are in [BOM.csv](../bom/BOM.csv). You add only:

- [ ] C13 mains cord and USB-C data cable
- [ ] ASA or ABS, about 2 kg, TPU 95A, about 100 g, and a small amount of UL 94 V-0 filament for the three mains parts, about 120 g
- [ ] **NLGI #2 lithium grease**, without PTFE, for the leadscrews, MGN12H carriages and extruder gears. See [Lubrication](#lubrication)
- [ ] Lint-free cloths, to degrease the rails
- [ ] Solder, heat-shrink, cable sleeve, cable ties, thread-locker, isopropyl alcohol

### Incoming inspection

- [ ] Leadscrews are **TR8×2, single start**. One turn moves the nut 2 mm. TR8×8 looks similar and lets the bed drop when power is off
- [ ] M5 screw heads are 8.5 mm wide. The counterbores are 9.2 mm, so flanged heads do not fit
- [ ] Bed is 310×310×3 mm, 24 V, **220 W**, with a 240×240 mm hole pattern
- [ ] NEMA 14 motor has a **10-tooth** pinion
- [ ] Z belt is a closed loop of **1310 mm, 655 teeth**
- [ ] Extrusion slot is 6 mm wide and accepts the T-nuts
- [ ] Brass nut flange is 22 mm, with a 16 mm bolt circle
- [ ] X rail is a stock **350 mm** MGN12 rail. It needs no cutting
- [ ] M3×25 bed screws have a flat head **0.9 mm high or less** and 6 mm wide. The listing does not state the height. Reject taller heads
- [ ] Hotend mounting thread is **M2.5, 3.5 mm deep**. The design uses two M2.5×6 button heads with a 0.5 mm washer (FAS-30, FAS-31). **Measure yours before you print `toolhead_backplate`.** M3 screws do not fit
- [ ] The mains fuses are marked **T10A or T10AH, 250 V**, 5×20 mm. T means slow-blow. A fast fuse (F) can blow at power-on
- [ ] ECAS04 PTFE fitting: measure its body. The pocket in `toolhead_extruder_body` is 8.3 mm wide and 6 mm deep
- [ ] The bed cut-off is marked **115 °C, normally closed, manual reset**
- [ ] The bed relay has a **24 V coil**, a normally open contact, a diode across the coil, and a contact rating of 30 A or more **at 24 V DC** on its case. If only an AC rating is printed, return it
- [ ] Eight 20T idlers: **six toothed (XY-04) and two smooth (XY-07)**. Spin each one. All eight must have the same height
- [ ] The magnetic base is rated **110-120 °C or more**. Many standard sheets are rated 80 °C and lose their pull on a hot bed
- [ ] The probe switch is marked **D2F-01L**. The D2F-5L looks the same, but its contacts are made for higher currents and are unreliable at 3.3 V
- [ ] The 22 AWG wire has soft **silicone** insulation and fine strands. PVC wire stiffens and breaks in the moving cables

### Caliper QC gate

**Do this before you print any mount.** The CAD uses published sizes, and clone parts differ. Write each result down. If one fails, change the part or the CAD value first. The accept limits are workshop values, not test results.

| # | Measure | CAD value | Accept | If it fails |
|---:|---|---|---|---|
| 1 | HGX-Lite gears. Put the two filament gears on their 3 mm pins, mesh their black 37T spurs, and measure **over both pins** | 21.66 mm, so 18.66 mm between centres | ±0.1 mm | Do not print the extruder body, motor plate or lever. Correct `GEAR_CD` in [toolhead.py](../cad/toolhead.py) and export again |
| | HGX-Lite outside diameters: filament gear, 44T, 37T, 17T, 10T pinion | 18.0, 23.0, 19.5, 9.5, 6.0 mm. Both reduction stages are 13.5 mm between centres | ±0.15 mm | Same. A different tooth count also changes `gear_ratio` |
| | HGX-Lite pins and bearings. Check too that each filament gear and its 37T spur turn **as one part** | Pins 3 × 16 mm (2) and 3 × 24 mm (1). A 3×5×8 mm needle bearing in each filament gear. Two MR63ZZ, 3×6×2.5 mm, on the compound gear | Lengths ±0.2 mm | Same. Do not force or shorten parts |
| 2 | TZ-V6 hotend, the two top holes: thread, depth, spacing | **M2.5**, 3.5 mm deep, 15.0 mm apart | An M2.5 screw turns in by hand for 3 mm | Do not print `toolhead_backplate`. Correct `HE_SCREWS`, `HE_THREAD` and `HE_DECK` in [toolhead.py](../cad/toolhead.py) and export again. Keep at least 0.2 mm between the screw tip and the end of the thread |
| 3 | MGN12H: carriage length and width, hole pattern, rail underside to carriage top | 45.4 × 27.0 mm, M3 at 20 × 20 mm, 13.0 mm | Pattern ±0.1, height ±0.1 mm. All three carriages alike | A short MGN12**C** carriage has a 20 × 15 mm pattern: return it |
| 4 | 2020 extrusion: outside width and slot opening | 20.0 and 6.0 mm | 19.9-20.1 and 6.0-6.3 mm. The 5.8 mm key of `cal_gauge_fits` slides in | Return the bars. The keys and T-nuts do not fit 5 mm slots |
| 5 | Heated bed: hole pattern, and the gap from each hole to the nearest heater track or solder pad | 240.0 × 240.0 mm. The holes are opened to 4.0 mm | ±0.3 mm. **No copper inside an 8 mm circle** round each hole | Do not drill. A screw head on a track shorts the bed. Return it |
| 6 | MOSFET module: hole pattern, board size, height with heatsink | 54 × 43 or 62.8 × 37.8 mm, M3. Board up to 70 × 50 mm, 33 mm high | Within 0.2 mm of either pattern, or between the two: the slots join them | Change `MOS_HOLE_A` or `MOS_HOLE_B` in [frame.py](../cad/frame.py) before printing `mosfet_mount` |

Then print `cal_gauge_fits` and test the real parts in it: see [Test the fits](#test-the-fits).

### Lubrication

| Part | Use | Why |
|---|---|---|
| TR8×2 leadscrews and brass nuts | **NLGI #2 grease ONLY.** A thin film | The bed holds itself only while the thread friction stays above 0.088. Greased brass on steel is 0.10 to 0.20. **Dry PTFE spray or PTFE oil can go below 0.088**, and then only the motor's small detent torque holds the bed when power is off |
| MGN12H rails and carriages | Degrease, then NLGI #2 grease | Clone rails arrive in preservative oil, often with grinding dust in it |
| Extruder gears | A trace of the same grease | Keep it off the filament path |
| LM8LUU bearings and 8 mm rods | A thin film of the same grease | Dry linear bearings score the rods |

If PTFE lubricant ever got on a leadscrew, clean the screw and the nut with isopropyl alcohol, grease them again, and repeat the self-lock test in [Align the axis](#align-the-axis).

---

## Section 1: 3D printing guide

### Settings

| Setting | Value |
|---|---|
| Nozzle | 0.4 mm |
| Layer height | 0.20 mm |
| Perimeters | 4, or 5 on the gantry and Z-stage parts |
| Top / bottom layers | 5 / 5 |
| Infill | 40 % gyroid |
| **Infill, parts marked "solid"** | **100 %** |
| Part cooling | Low: 0-20 % for ASA/ABS, up to 30 % for PETG. Full fan only on bridges |
| Supports | Off. See [Supports and bridges](#supports-and-bridges) |
| Shrinkage compensation, ASA/ABS | Scale X and Y to 100.3-100.6 %. Print and measure a 100 mm bar for each spool |

**Seven parts must be solid:** `front_tensioner_block`, `front_tensioner_block_right`, both `front_idler_mount_*` and the three `bed_yoke_cap`. At 40 % infill the first five will slowly creep under belt tension, and the caps lose part of their margin.

### Material

| Parts | Material |
|---|---|
| Frame, Z stage, trays, spool holder | ASA or ABS preferred. PETG is the minimum, for an open frame only |
| Gantry: `ab_motor_mount_*`, `front_idler_mount_*`, `front_tensioner_block*`, `xy_joint_*` | **ASA or ABS only.** They carry constant belt load, some beside a warm motor |
| Toolhead and Klicky parts | **ASA or ABS only** |
| `bed_cutoff_clamp` | **ASA or ABS only.** It sits 6 mm below a 100 °C plate |
| `bed_relay_mount` | **ASA or ABS only.** The relay coil runs warm |
| `psu_terminal_cover`, `iec_inlet_cover`, `iec_inlet_mount` | A filament sold with a **UL 94 V-0** rating. They enclose mains terminals. Ordinary ASA, ABS and PETG are not flame-retardant |
| `foot_tpu` | TPU 95A |

Print ASA and ABS in an enclosure, with ventilation.

### Why the orientation matters

Printed plastic is about half as strong between layers as along them. The exported files turn each part so that its main load runs along the layers. The analysis uses these assumed values for ASA, ABS and PETG at the recipe above:

| Property | Along layers | Across layers |
|---|---:|---:|
| Short-term strength | 40 MPa | 20 MPa |
| Limit for a constant load (creep) | 10 MPa | 5 MPa |
| Stiffness | 2,000 MPa | 1,600 MPa |

They are typical figures, not measurements of your filament. Weak layer bonding lowers the right-hand column first, so dry the filament, keep the fan low, and avoid draughts. If a test piece snaps cleanly between layers by hand, raise the nozzle temperature by 5-10 °C before you print structural parts.

ASA and PETG have the same strength in this table. PETG softens at a lower temperature, so it is ruled out near the motors, the bed and the hotend.

Some loads still cross the layers: the column legs of the corner brackets and the bending of the spool mandrel. Their calculated safety factors are above 10.

### Supports and bridges

The linter checked every exported file. **No part has an overhang that needs support.** These places print without support but deserve a look:

| Part | What to expect | What to do |
|---|---|---|
| `ab_motor_mount_right` | Bridge, 16.5 mm | Full fan for the bridge layers |
| `z_motor_mount` | Bridge, 14.0 mm | Same |
| `bed_yoke_front`, `_mirrored`, `bed_yoke_rear` | Bridges, 12.5 mm at most | Same. Check that the bearing seat is clean |
| `toolhead_extruder_body` | Bridges, 9.8 mm at most | Same. Clear the gear bays, the bearing seat and the narrow key channel |
| `toolhead_part_duct` | Bridges, 5.7 mm, in the roof of both outlets | Full fan for these layers. Look into both mouths and clear any strings |
| `bed_relay_mount` | Bridge, 7.8 mm, over the nut pocket | None |
| `front_idler_mount_*`, `ab_motor_mount_left`, `xy_joint_*`, `xy_joint_plate_*` | Bridges, 7.5 mm at most | None |
| `front_tensioner_block*`, `toolhead_backplate`, `spool_holder_bambu`, `front_top_bezel` | Steep surfaces and bridges under 5 mm | A slightly rough underside is normal |
| `corner_bracket_lower`, `corner_bracket_upper` | Only 13 % of the footprint touches the bed | 5 mm brim |
| `ptfe_guide_bracket` | 21 % touches the bed | 5 mm brim |
| `corner_fascia` | Tall and thin | 8 mm brim |

If your printer cannot bridge 17 mm cleanly, paint support under that one bridge only. The linter allows bridges up to 25 mm. That is a design rule, not a test on your machine.

### Orientation and quantity

All 58 files are in [cad/exports/stl/](../cad/exports/stl). **They are already in print orientation. Do not lay them on another face.** Use the "Face on bed" column to check the slicer view. All parts fit a 256×256×256 mm printer. Turn the two parts marked "diagonal" 45° about the vertical axis.

**Frame, electronics and body**

| STL | Qty | Face on bed | Size X×Y×Z (mm) |
|---|---:|---|---|
| `corner_bracket_lower.stl` | 4 | Beam end, column leg up. Brim | 87×87×95 |
| `corner_bracket_upper.stl` | 4 | Beam end, column leg up. Brim | 87×87×95 |
| `corner_fascia.stl` | 4 | Standing on end. Brim | 27×27×249 |
| `corner_fascia_accent.stl` | 4 | Flat, accent colour | 225×5×2 |
| `foot_tpu.stl` | 4 | Ground face | 50×50×15 |
| `front_top_bezel.stl` | 1 | Front face, diagonal | 299×56×16 |
| `front_bezel_accent.stl` | 1 | Back face, diagonal, accent colour | 284×3×2 |
| `front_logo_badge.stl` | 1 | Back face, accent colour | 60×15×2 |
| `crossmember_cleat_left.stl` | 1 | Base flange | 24×32×20 |
| `crossmember_cleat_right.stl` | 1 | Base flange | 24×32×20 |
| `electronics_tray.stl` | 1 | Top of deck | 212×145×20 |
| `electronics_tray_mcu.stl` | 1 | Underside | 115×75×5 |
| `mcu_fan_bracket.stl` | 1 | Rear edge | 114×14×34 |
| `mosfet_mount.stl` | 1 | Flat back | 108×57×11 |
| `bed_relay_mount.stl` | 1 | Flat back, rails up. ASA or ABS | 58×56×19 |
| `psu_terminal_cover.stl` | 1 | Outer side. V-0 filament | 33×118×51 |
| `iec_inlet_mount.stl` | 1 | Outer rear face. V-0 filament | 74×57×36 |
| `iec_inlet_cover.stl` | 1 | Closed face. V-0 filament | 74×57×23 |
| `umbilical_mast_clamp.stl` | 1 | Side of the mast, lying down | 105×22×50 |
| `spool_holder_bambu.stl` | 1 | Flat inner side, mandrel up | 161×227×123 |
| `ptfe_guide_bracket.stl` | 1 | Flat underside. Brim | 66×90×26 |

**Z stage and bed**

| STL | Qty | Face on bed | Size X×Y×Z (mm) |
|---|---:|---|---|
| `z_lower_mount_fl.stl` | 1 | Underside | 65×74×31 |
| `z_lower_mount_fr.stl` | 1 | Underside | 65×74×31 |
| `z_lower_mount_rear.stl` | 1 | Underside | 73×96×31 |
| `z_upper_clamp_front.stl` | 2 | Beam side. The same part fits left and right | 65×50×12 |
| `z_upper_clamp_rear.stl` | 1 | Beam side | 52×98×12 |
| `z_motor_mount.stl` | 1 | Flat underside | 100×102×15 |
| `bed_yoke_front.stl` | 1 | Flat outer side. Left station | 47×65×67 |
| `bed_yoke_front_mirrored.stl` | 1 | Flat outer side. Right station | 47×65×67 |
| `bed_yoke_rear.stl` | 1 | Flat rear side | 78×54×122 |
| `bed_yoke_cap.stl` | 3 | Split face. **Solid** | 45×30×13 |
| `bed_spine_gusset.stl` | 1 | Bar side | 66×60×6 |
| `bed_corner_tab.stl` | 4 | Insert side | 26×10×5 |
| `nut_float_ring.stl` | 3 | Either face | 23×23×2 |
| `bed_cable_clamp.stl` | 2 | Flat base | 34×18×9 |
| `bed_cutoff_clamp.stl` | 1 | On its side. ASA or ABS | 43×10×20 |

**Gantry: ASA or ABS only**

| STL | Qty | Face on bed | Size X×Y×Z (mm) |
|---|---:|---|---|
| `ab_motor_mount_left.stl` | 1 | Top face | 90×60×49 |
| `ab_motor_mount_right.stl` | 1 | Top face | 90×60×49 |
| `front_idler_mount_left.stl` | 1 | Top face. **Solid** | 96×35×34 |
| `front_idler_mount_right.stl` | 1 | Top face. **Solid** | 96×35×34 |
| `front_tensioner_block.stl` | 1 | Flat outboard side. Left side. **Solid** | 39×25×30 |
| `front_tensioner_block_right.stl` | 1 | Flat outboard side. **Solid** | 39×25×30 |
| `xy_joint_left.stl` | 1 | Top face | 90×76×27 |
| `xy_joint_right.stl` | 1 | Top face | 90×76×27 |
| `xy_joint_plate_left.stl` | 1 | Underside | 64×62×11 |
| `xy_joint_plate_right.stl` | 1 | Underside | 64×62×11 |

**Toolhead and probe: ASA or ABS only**

| STL | Qty | Face on bed | Size X×Y×Z (mm) |
|---|---:|---|---|
| `toolhead_backplate.stl` | 1 | Top deck | 58×46×58 |
| `toolhead_extruder_body.stl` | 1 | Flat right side | 52×34×36 |
| `toolhead_motor_plate.stl` | 1 | Motor face, post up | 43×51×11 |
| `toolhead_tension_lever.stl` | 1 | Flat left side | 34×15×13 |
| `toolhead_part_duct.stl` | 1 | Outlet end | 64×24×48 |
| `toolhead_front_cowl.stl` | 1 | Front face | 64×90×33 |
| `toolhead_cowl_inlay.stl` | 1 | Front face, accent colour | 53×6×1 |
| `klicky_toolhead_mount.stl` | 1 | Underside | 33×21×4 |
| `klicky_probe_body.stl` | 1 | Magnet face | 31×11×10 |
| `klicky_dock.stl` | 1 | Rear, bolting face | 44×32×71 |

**Workshop aids: not part of the machine**

| STL | Qty | Face on bed | Size X×Y×Z (mm) |
|---|---:|---|---|
| `cal_gauge_fits.stl` | 1 | Underside, labels up. Same filament as the real parts | 79×32×9 |
| `mgn12_2020_centering_jig.stl` | 2 | Open end, channel upright. ASA, ABS or PETG | 25×26×50 |

### Test the fits

**Print `cal_gauge_fits` first**, with the filament, profile and shrinkage setting of the real parts. Let it cool fully. Try the real parts:

| Feature on the gauge | Good fit | If not |
|---|---|---|
| `608ZZ` pocket, 22.16 mm | Bearing goes in with firm thumb pressure and does not fall out | Change the X-Y hole compensation in the slicer by 0.05 mm: smaller holes if loose, larger if it will not go in |
| `608 ALT` pocket, 22.00 mm | For comparison only. The real mounts use the 22.16 mm size | If only this one holds the bearing, your profile prints holes too large |
| LM8LUU bore | Bearing slides in by hand and does not rattle | Same correction |
| Boss marked 4.4 | M3 insert goes in straight and flush, and the boss does not split | Correct the iron temperature or hole compensation |
| M5 and M3 holes, M5 recess | Screws drop through, the M5 head sits in its recess | Correct the hole compensation |
| Key marked 5.8 | Slides along the slot of a 2020 bar | Over-extrusion, or a 5 mm slot |

Change one setting, print the gauge again, and use that setting for **all** parts. Do not ream single parts.

Then print one `bed_corner_tab` and one `z_upper_clamp_front`. Test the insert and the rod before you print the rest. **Measure the extruder kit before you print the toolhead:** the CAD follows the drawing of the kit, not a measured one. See row 1 of the [caliper QC gate](#caliper-qc-gate).

| Feature | CAD (mm) | Accept (mm) |
|---|---:|---:|
| M3 insert hole | 4.40 | 4.3-4.5 |
| 8 mm rod clamp | 8.15 | 8.00-8.20 |
| 608ZZ pocket | 22.16 | 21.95-22.10 |

The LM8LUU bearings sit in open half-round seats under a bolted cap, so they need no tight pocket.

### Brass M3×5×4 heat-set inserts

46 inserts in total.

| Part | Inserts |
|---|---:|
| `bed_yoke_cap` | 4 each, 12 in all |
| `toolhead_backplate` | 9 |
| `toolhead_extruder_body` | 5 |
| `electronics_tray`, `electronics_tray_mcu` | 4 each |
| `xy_joint_left`, `xy_joint_right` | 2 each |
| `iec_inlet_mount`, `psu_terminal_cover` | 2 each |
| `bed_corner_tab` | 1 each, 4 in all |

1. Set the iron to about 245 °C for ASA/ABS, or 220 °C for PETG.
2. Stand the insert in the hole, narrow end first. Hold the iron vertical.
3. Press lightly and let the heat work. Stop when 0.5 mm still stands proud.
4. Remove the iron. Press the insert flush with a flat metal plate and hold for 5 s.
   - **Exception, the 12 inserts of `bed_yoke_cap`:** they sit at the bottom of the 5.6 mm counterbore, on the shoulder, 6 mm below the outer face. Push them down with the tip of the iron or a long M3 screw. An M3×20 from the yoke side must then show its tip level with the brass, with **4 mm of thread** in it.
5. When cold, run an M3 screw through the thread to clear it.
6. In `bed_corner_tab`, press the insert in **from below**. The bed screw then pulls it tighter.

---

## Section 2: extrusions and frame

![Frame](images/frame_iso.webp)

### Cut list

Order ten 1000 mm sticks of 2020 T-slot. The plan uses eight, with a 3 mm saw kerf. Every bar has plain square ends. **Nothing is milled or notched.**

| Part | Length (mm) | Qty |
|---|---:|---:|
| Vertical column | 440 | 4 |
| X horizontal | 420 | 4 |
| Y horizontal | 440 | 4 |
| Base crossmember | 460 | 1 |
| X beam | **359** (+0 / -0.5) | 1 |
| Bed front bar | **350** | 1 |
| Bed rear bar | 260 | 1 |
| Bed spine | 220 | 1 |

| Stick | Cuts (mm) |
|---|---|
| 1 | 460 + 440 |
| 2, 3, 4 | 440 + 440 each |
| 5 | 440 + 420 |
| 6 | 420 + 420 |
| 7 | 420 + 359 |
| 8 | 350 + 260 + 220 |

1. Cut each set of equal parts against one fixed stop. Lengths within a set must match within **0.2 mm**.
2. Check each end with the square. File it if light shows across the 20 mm face. Deburr the slots.
3. Do not cut the X beam long. Its ends sit in closed pockets in the XY joints with 0.6 mm of room each. In the worst case the frame uses all of it, and a long beam would bind the gantry.

### Holes in the bed bars

The only machining is four holes. Drill Ø3.4 mm, 10.5 mm deep, in the **top slot of the bed front and rear bars**, 120 mm each side of the bar centre. They clear the tips of the bed screws.

The X rail is a stock 350 mm part. Do not cut it.

### Build the frame

The finished frame is **460 × 480 × 440 mm** (X × Y × Z).

1. Work on a flat surface.
2. Lay out the bottom rectangle. Columns run the full height at the corners. Two 420 mm X bars and two 440 mm Y bars butt between them.
3. Slide a `corner_bracket_lower` down each column from its top end until its webs rest on the beams. It does not go on from the side: the webs sit inside the frame. Each takes 6 × **M5×8** with T-nuts: four into the beams, two into the column. Tighten by hand only.
4. Slide a `corner_bracket_upper` onto the top of each column **before the top bars**, webs down. Start its two column screws. Then lower the four top bars onto the webs and start the other four screws per corner. The 8 brackets use 48 screws.
5. Measure both outer diagonals of each rectangle. Push on the long diagonal until the pair differs by **less than 0.5 mm**.

| Rectangle | Nominal diagonal |
|---|---:|
| Top and bottom, 460×480 | 664.8 mm |
| Front and rear, 460×440 | 636.6 mm |
| Left and right, 480×440 | 651.2 mm |

6. Tighten in two passes, in a cross pattern, bottom corners first.
7. Measure all diagonals again. If any pair differs by 0.5 mm or more, loosen that face and repeat.
8. Measure between the left and right top beams at the front and rear. The values must match within 0.2 mm. The Y rails mount here.

### Base crossmember

1. Lay the 460 mm bar **on top of** the bottom Y beams. It spans Z = 20 to 40. The Z belt passes 5 mm below it.
2. Set its centreline at **Y = +85**. Its front face is then 295 mm from the inner face of the front bottom beam.
3. Fit `crossmember_cleat_left` and `crossmember_cleat_right` behind it. Each takes 2 × M5×8: one forward into the crossmember, one down into the Y beam.
4. **Tighten the forward (horizontal) screw first, then the vertical one.** Once the vertical screw is in, its head blocks the key for the other.

### Feet and trim

1. Fit **three** `foot_tpu` parts, 1 × M5×10 each: front left, front right and rear left. Snug only, the TPU squeezes.

| Foot | Screw goes into | Moulded key sits in |
|---|---|---|
| Front left, rear right | Bottom Y beam | Bottom X beam |
| Front right, rear left | Bottom X beam | Bottom Y beam |

   **Leave the rear-right foot off.** It covers a Z motor screw. Support that corner on a 15 mm block. You fit the foot in [Section 3](#z-motor-and-1310-mm-belt), after the Z belt is tensioned.
2. Stop here until Section 7 is finished. The trim gets in the way of wiring.
3. Snap a `corner_fascia` into the outer slots of each column, between the brackets. Glue in its `corner_fascia_accent`.
4. Snap `front_top_bezel` onto the front top beam. Glue in `front_bezel_accent` and the G0-300 `front_logo_badge`.

**Check before Section 3:** diagonals within 0.5 mm, frame does not rock on three feet and the block, crossmember at Y = 85.

---

## Section 3: Z stage and heated bed

One NEMA 17 motor turns three TR8×2 leadscrews through one closed belt.

![Z stage](images/z_stage_iso.webp)

| Station | Leadscrew (X, Y) | 8 mm rod (X, Y) |
|---|---|---|
| Front left | (-183, -160) | (-183, -125) |
| Front right | (183, -160) | (183, -125) |
| Rear | (0, 160) | (-35, 160) |

### Lower mounts

1. Press **two** 608ZZ bearings in from above, one on the other, until the lower one sits on the ledge. Push on the outer race only. They occupy Z = 24 to 38. The 12 mm shim would fall through the 18 mm opening. Fit it from below in step 6 of the screw installation.
2. Place `z_lower_mount_fl` and `z_lower_mount_fr` on the bottom Y beams, and `z_lower_mount_rear` on the rear bottom beam. Use 3 × **M5×10** each. Leave them just loose.
3. Set the rod centres from the table above, within 0.5 mm.

The raised pads on the mounts are the **lower bed stops**. They stop the bed at 301 mm, 1 mm past the firmware limit. They keep the rear yoke off the PSU. Do not trim them.

### Floating brass nuts

Do this on the bench, **before** the yokes are bolted to the bed bars. The front bar later covers one nut screw on each front yoke.

Each nut must slide sideways by **±1.10 mm**. A slightly bent screw then cannot push the bed.

1. Put a TR8×2 brass nut in the pocket of each yoke, flange up.
2. Fit 4 × **M3×20 button head** per nut from above. Put `nut_float_ring` below the yoke, then a nyloc nut on each screw. No washers.
3. Run each nyloc up until the ring touches the yoke. Back off until the ring just slides.
4. Push the nut with a finger. It must slide in every direction, with no vertical play you can feel.

### Bed H-frame

1. Lay out the 350 mm front bar, 220 mm spine and 260 mm rear bar. The front and rear bar centrelines are **240 mm** apart.
2. Press the inserts into four `bed_corner_tab` parts. Slide two into the top slot of the front bar and two into the rear bar. Centre them over the drilled holes.
3. Join the front bar and spine with `bed_spine_gusset` and 3 × M5×8.
4. Bolt `bed_yoke_front` (left) and `bed_yoke_front_mirrored` (right) to the front bar, 2 × M5×10 each.
5. Bolt `bed_yoke_rear` to the rear bar with 2 × M5×10, and to the spine with 1 × M5×10. Use the short arm of the key. **Tighten these three screws fully now.** The bed plate, and later the PSU, block them.

**Bearings and caps**

6. Lay an LM8LUU in the half-round seat of each yoke, on the lower lip.
7. Slide a `bed_yoke_cap` over it **from below**, inserts outward. The front bar blocks the way in from the side. Fit 4 × **M3×20 socket head** per cap from the yoke side.
8. Tighten in a cross pattern, a little at a time, to **0.2 N·m**. A gap of about 0.4 mm stays open between cap and yoke. That is correct: do not close it.
9. Slide a rod through each bearing. It must pass under its own weight, and the bearing must not turn in the yoke. If the rod drags, loosen all four screws and start again.

The plastic relaxes and the caps lose some grip. With half of it gone, the calculated grip is still 8.9 times what the bed needs.

### Rods, leadscrews and lock collars

Install rods and screws from above, before the gantry.

1. Fit two `z_upper_clamp_front` parts under the top Y beams and `z_upper_clamp_rear` under the rear top beam. Use 2 × M5×10 each. Leave them loose.
2. Pass the H-frame in through the **front opening**. It is too wide to drop in from the top past the clamps. Support it level on equal blocks, about 150 mm high.
3. Wipe the rods clean and put a thin film of grease on them. Slide each 8×400 mm rod down through the upper clamp, LM8LUU and lower mount. The rod spans Z = 20 to 420, so its lower end is flush with the underside of the mount. **Before the leadscrews go in, slide the H-frame up and down by hand.** It must move freely on all three rods.
4. Degrease the leadscrews with isopropyl alcohol. Put on a thin film of **NLGI #2 grease**, never PTFE spray or oil. Thread each one down through its brass nut.
5. Before the screw enters the bearing, slide on a **T8 lock collar, 8×14×7 mm**.
6. Seat an 8×12×0.5 mm shim on the upper inner race. Pass the screw through this shim and both bearings. From below, slip the second shim over the shaft against the lower inner race and hold it while fitting the 20T **8 mm bore** pulley, hub up.
7. Set the lower end of the screw at **Z = 4**.
8. Seat the collar on the upper shim, at Z = 38.5 to 45.5, and tighten it. The collar carries the bed load. It must not touch the outer race.
9. Centre the pulley teeth at **Z = 12**, with about 0.5 mm between hub and bearing. Tighten both set screws with thread-locker.

### Z motor and 1310 mm belt

![Z belt from below](images/z_belt_bottom_view.webp)

1. Bolt `z_motor_mount` into the rear-right corner with 3 × M5×8.
2. Fit the Z motor on top, shaft down, with 4 × M3×8 from below. Leave the screws just loose.
3. Fit a 20T **5 mm bore** pulley, teeth centred at Z = 12.
4. Match the height of the three bed stations within **0.2 mm**. Measure from the bottom beams to the H-frame at each station and turn single leadscrews to correct it.
5. Loop the **1310 mm closed GT2 belt** around the outside of all four pulleys: front left, front right, motor, rear. Do not turn a leadscrew while you do this.
6. Slide the motor to the **rear** in its ±5 mm slots until the belt is snug. The long front run should move about 5 mm under light finger pressure at its middle.
7. Tighten the motor screws, 0.5 N·m. Measure the three stations again.
8. **Now fit the rear-right `foot_tpu`**, 1 × M5×10 up into the bottom Y beam. Take the block away. To adjust the belt later, remove this foot first.

**PSU clearance check.** The PSU goes in later at (X = -85, **Y = 85**), Z = 40 to 70. Leave it out for now.

| Clearance | CAD value |
|---|---:|
| Z belt to crossmember | 5.0 mm |
| Z belt to electronics tray | 5.5 mm |
| Z belt to PSU | 25.0 mm |
| Rear yoke to PSU, bed at 300 mm | 5.9 mm |
| PSU to rear rod and leadscrew | 13.5 mm |

### Align the axis

Three rods with three LM8LUU bearings bind if one rod leans. Let the bed itself set the rods: it pulls each clamp to the right place while the screws are loose. Always move the bed by turning one pulley by hand, with the motor unplugged.

1. **Bottom.** Run the bed to its lowest position. Tighten the lower mounts, then their rod clamps, one M3×25 and nut each. Work in this order: front left, front right, rear.
2. **Top.** Run the bed to the top. Let the upper clamps settle in their ±1.5 mm slots. Tighten their M5 screws in the same order.
3. Tighten the upper rod clamps: M3×20 and nut at the front, M3×25 and nut at the rear.
4. **Cycle the bed five times** over the full travel. Feel the turning force and note where it rises:

| Force rises | Cause | Correction |
|---|---|---|
| Near the bottom | A lower mount is off | Stop the bed at the bottom. Loosen the 3 × M5 of the tight station, turn the pulley back and forth, tighten again |
| Near the top | An upper clamp is off | Same, at the top, with the 2 × M5 of that upper clamp |
| Evenly over the whole travel | A yoke cap is too tight, or an LM8LUU sits skewed | Loosen the four cap screws and tighten them again to 0.2 N·m |
| Once per turn | A bent leadscrew, or its nut is not floating | Check the nut float. Roll the screw on a flat table |

   To find the tight station, loosen one upper clamp at a time. The force drops when you loosen the right one. Correct one station, cycle five times, then look again. You are done when **ten strokes in a row feel the same** from end to end.
5. Push each brass nut sideways at the top, middle and bottom of travel. If one no longer slides, realign that station. The worst-case tolerance is larger than the float, so do not skip this.
6. **Self-lock test:** put 1 kg on the bed at mid-height and leave it for 10 minutes. The bed must not move.

> **Hold point: rear yoke and rear clamps.** Check these now, because the electronics tray and PSU block them later: 3 × M5 and 4 × M3 on the rear yoke, 3 × M5 on `z_lower_mount_rear`, and the M3 rod clamp screws of the lower and upper rear mounts. If one needs work after Section 7, take the tray out.

### Heated bed

1. Check that no heater track or solder pad is within 2 mm of the four mounting holes. Open the holes to **Ø4.0 mm**, straight through. Do not countersink or spot-face them. The plate grows 0.31 mm at each hole at 100 °C and must be free to slide.
2. Measure the heads of the four M3×25 screws: **0.9 mm high or less**, 6 mm wide. The screws are inside the print area. The magnetic sheet has 8 mm holes around them and must stand higher than the heads. Do not use normal button heads: they are 1.65 mm high.
3. Deburr the holes. Measure the heater: about **2.6 Ω**. Measure heater to plate: open circuit.
4. Bolt one `bed_cable_clamp` to the right side of the spine, 64 mm behind the frame centre, 1 × M5×10.
5. Bolt `bed_cutoff_clamp` to the top of the spine, 60 mm in front of the frame centre, 1 × M5×10. The arm points right.
6. Set the **115 °C manual-reset cut-off** in the clamp, metal cap up. Put the 1 mm silicone thermal pad on the cap. The cut-off goes in the **24 V control wire** (W22), not in the heater wire: see [7.4](#74-24-v-and-signals).
7. Stick the 300×300 mm foil insulation to the underside of the plate. Cut a clearance hole for each spacer, and a 25 mm hole where the cut-off touches. **The pad must touch bare metal, not foam.**
8. Use the magnetic base rated **110-120 °C or more** (BED-06, 120 °C). Trim it to 310×310 mm. Punch four Ø8 mm holes at the 240×240 mm pattern. Clean the plate with isopropyl alcohol and stick the base down from one edge.
9. Put four silicone spacers over the corner tabs. Lower the plate onto them.
10. Fit the four M3×25 screws. Tighten in a cross pattern until each spacer is compressed from 18 mm to **16.0 mm**.
11. Look in from the side. The clamp arm must be bent slightly down, with the cut-off pressed flat on the plate. Slide a strip of paper between pad and plate: it must not go in.
12. Slide a straightedge over all four screws. It must not catch.
13. Lay the PEI steel sheet on the magnet. Do not drill it.

**After the first hot run**, let the bed cool, unplug, and repeat step 11. The printed arm can relax beside a 100 °C plate. Without firm contact the cut-off does nothing.

**Thermal protection remains unverified.** The disc is intended to drop the relay and MOSFET input. Even with insulation the copper-PTC model reaches only 103.6 °C at the plate. A 115 °C disc may stay closed indefinitely. A 15 A fuse cannot detect normal bed current through a shorted switch. Keep the machine unpowered pending the [build review](BUILD_REVIEW.md).

**Check before Section 4:** full Z travel by hand without a tight spot, all nuts float, bed holds 1 kg unpowered, all four feet fitted, rear yoke and rear clamps tight.

---

## Section 4: CoreXY gantry and belts

![Gantry from above](images/xy_gantry_top.webp)

### Y rails

1. **Degrease and relubricate all three MGN12H rails.** Clone rails come in preservative oil that can hold grinding dust.
   - Wipe the rail with isopropyl alcohol until the cloth stays clean.
   - Keep the carriage on the rail: the balls can fall out. Drip isopropyl alcohol into both ends, slide it over its full travel, wipe, and repeat until the liquid runs clear. Do not use acetone: it attacks the plastic end caps.
   - Let it dry for 30 minutes. Work NLGI #2 grease into the ball tracks from both sides, or through the grease port.
   - Slide it 20 full strokes and wipe off the excess. It must run without rough spots. A little drag from fresh grease is normal.
2. Set a 400 mm rail on each top Y beam, centred at X = ±220, from Y = -200 to +200. Use 8 × M3×8 with M3 T-nuts per rail. Leave the screws loose.
3. **Centre the left rail with two `mgn12_2020_centering_jig`.** Press one over rail and beam near each end of the rail, until its shoulders sit on the beam. Tighten the two M3 screws under the windows of each jig. Move the jigs along and tighten the rest. The carriage must be out of the way, and the jigs come off afterwards.
   - Check a jig once: turn it end for end. If the rail moves sideways, the error is half of that movement. Reject a jig with more than 0.1 mm.
   - Without jigs, measure to the beam edge at both ends and the middle, within 0.1 mm, and tighten from the centre outwards.
4. Press a jig on the right rail only to place it roughly. Then leave the right rail loose. Tape the rail ends so the carriages cannot run off.

### A/B motor mounts

The left and right mounts are different parts. Both motors hang at the same height.

1. Bolt motor A to `ab_motor_mount_left` and motor B to `ab_motor_mount_right`, with 4 × **M3×8 button head** each. The front pair enters 4.2 mm and the rear pair 4.0 mm into nominal 4.5 mm holes. Measure actual under-head length, seat thickness and available thread depth before fitting. Reject bottoming or any loss of clamp. Do not use longer screws. Socket heads do not clear the X beam.
2. Fit a 20T 5 mm bore pulley to each shaft.

| Motor | Position | Hub | Belt centre |
|---|---|---|---:|
| A | Rear left | Down | **Z = 456** |
| B | Rear right | Up | **Z = 446** |

3. Put one set screw on the shaft flat. Tighten both with thread-locker.
4. Bolt each mount to its rear corner with 4 × M5×10, all down into the top beams.

### Front idlers and tensioners

1. Bolt `front_idler_mount_left` and `front_idler_mount_right` to the front corners, 3 × **M5×8** each. An M5×10 meets the slot floor before it clamps.
2. In `front_tensioner_block` (left) and `front_tensioner_block_right`, stack a lower idler, a 1.5 mm spacer and an upper idler. **Use toothed idlers (XY-04) here, four in all.** The belt teeth touch them. Fit an **M5×40** from above and an M5 nyloc below.
3. **Stop before tightening or applying belt load.** The unloaded front CAD leaves 0.15 mm at each end of the stack. The bearings are simplified envelopes. Do not pull the plastic arms together to take up the modeled gap or add that gap to the middle spacer. Confirm the inner-race projection, race contact diameter, flange clearance and spacer length on a fixture first. Require both idlers to turn independently, with the inner races retained and the two belt planes unchanged. The local strength check fails even with an ideal clamp. See the [front idler hold](BUILD_REVIEW.md#front-idler-contact).
4. Insert the M5 nyloc from above, flats toward the slot sides and nylon ring to the rear. Slide each block into its mount and fit the M5×18 from the front. Limit travel to −1.9 to +0.5 mm from nominal. Confirm at least one full thread through the locking ring throughout. Check for screw bottoming before loading.
5. The slack position is fully rearward at +0.5 mm from nominal. The front limit is −1.9 mm. Total travel is 2.4 mm.

Spacers are 5 mm bore, 8 mm outside diameter. The 1.5 mm and 10 mm lengths assume idlers 8.5 mm high. Measure yours and correct the spacer to keep the belt centres at Z = 446 and 456.

### X beam and XY joints

1. Press two M3 inserts into the underside of each `xy_joint`, and two 4×10 mm dowel pins into each `xy_joint_plate`.
2. Set two idlers in each joint: one **smooth** (XY-07) and one **toothed** (XY-04), placed as in the table. **The smooth back of a belt must never run on a toothed idler:** the teeth press into it, and the belt position ripples. Each has its own M5×40, 10 mm spacer and nyloc nut. Push the plate on over the dowels and fit 2 × **M3×12** from below. Tighten the shaft nuts until the stacks are clamped and the idlers still spin.

| Joint | Inner idler, touches the belt back: **smooth** | Outer idler, touches the belt teeth: **toothed** |
|---|---|---|
| `xy_joint_left` | Z = 456 | Z = 446 |
| `xy_joint_right` | Z = 446 | Z = 456 |

3. Bolt the stock 350 mm rail to the **front** face of the 359 mm X beam, centred, with M3×8 and T-nuts at every second hole. Use the two centring jigs as on the Y rails. The beam then shows 4.5 mm at each end.
4. Slide the X carriage onto the rail.
5. Start the joint screws and T-nuts by two turns: 2 × M5×10 from above and 1 × M5×8 from below at each joint. Line the T-nuts up with the slots.
6. Push the square beam ends into the pockets of both joints. Either end goes left. Centre the beam: there must be a gap at **both** ends, about 0.6 mm each. Leave the screws loose.
7. Bolt each joint to its Y carriage with 4 × M3×8.
8. Tighten the left joint. Leave the right joint loose.
9. Slide the beam from front to rear five times. Tighten the right rail while you move the beam along it. Then tighten the right joint.
10. Square the beam. Measure from each Y carriage to the rear beam. The two values must match within 0.3 mm.

**X hard stop.** Each XY joint has a printed bumper. The X carriage meets it at X = ±150.2 mm. Slide the carriage to both ends. It must hit the bumper squarely, before anything else touches. Sensorless homing uses the right-hand bumper.

### Route the belts

Bolt `toolhead_backplate` to the X carriage first: 4 × **M3×8** from the front, through the hotend tunnel. The hotend covers these screws later.

**Routing reference only. Leave both belts slack and uncut while the front joint is on hold.** The plan allows two 1700 mm lengths of 6 mm GT2 belt. The nominal CAD path is 1604.0 mm per loop.

**Belt A, upper plane at Z = 456**

The upper-left backplate slot leads to the inner idler of the left joint. The belt back touches this idler. The path continues around motor A, the front-left upper idler, the front-right upper idler and the outer idler of the right joint. It ends at the upper-right backplate slot.

**Belt B, lower plane at Z = 446**

The lower-right backplate slot leads to the inner idler of the right joint. The belt back touches this idler. The path continues around motor B, the front-right lower idler, the front-left lower idler and the outer idler of the left joint. It ends at the lower-left backplate slot.

Both ends remain loose until the front idler joint passes qualification. The clamp path enters from the side, wraps around the 4 mm nose and exits at the front. Five printed ridges engage the teeth. The belts stay in their respective planes.

### Tension the belts

**Design target only, on hold.** The local tensioner analysis fails at 45 N per span. The following 40 to 45 N tuning procedure is for review pending qualification. Do not tension this revision.

The frequency depends on the free length you pluck. **110 Hz means 40 to 45 N only on a free span of about 340 mm.**

| Free span | Frequency for about 43 N |
|---|---:|
| **412.5 mm: full outer run, motor to front idler** | **90 Hz** |
| 340 mm: outer run with the belt held 340 mm from one end | 110 Hz |

At 110 Hz on the full 412.5 mm run, the tension is about 64 N. That overloads the mounts.

The values assume a belt of 7.7 g/m. For another belt, use `T = 4 × m × L² × f²`, with T in N, m in kg/m, L in m and f in Hz.

1. Only after the front idler hold is cleared, start at the fully rearward setting and seat the belt ends in their clamps. Turn both M5×18 screws clockwise in equal quarter turns, checking tension each time. One turn advances the block 0.8 mm. Stop at the target or the travel limit, whichever comes first. If it runs out, back off and pull the belt one tooth further through its clamp.
2. Pluck the outer run of belt A on the left. Read it with a phone tuner or spectrum app.
3. Pluck the outer run of belt B on the right. At 412.5 mm and 7.7 g/m, target 90 Hz on each. Both must be inside 40–45 N (about 87.4–92.6 Hz) and within **3 Hz** of each other. For example 90/93 Hz fails the force limit. Both screws affect both loops. If one loop is tighter, unload both and re-index that belt at the clamp before retensioning.
4. Slide the gantry through its full travel ten times. Measure again.
5. Check beam squareness again. Unequal belts pull the beam out of square.
6. Trim each belt tail to about 10 mm only after both tension limits and squareness pass again.

**Check before Section 5:** smooth XY travel, belts matched, beam square, belts not rubbing on flanges, joints or the beam.

---

## Section 5: toolhead and Klicky probe

| Outside | Section through the nozzle |
|---|---|
| ![Toolhead](images/toolhead_iso.webp) | ![Toolhead section](images/toolhead_cutaway_side.webp) |

### Magnets

Glue in 12 magnets, 6×3 mm: three pairs for the cowl, three pairs for the Klicky probe. **Check polarity against the mating part before the glue sets.** Every pair must attract.

### Hotend and cooling

1. Bolt `klicky_toolhead_mount` under the backplate with 2 × M3×6. Lay the probe wires in its groove.
2. Slide the TZ-V6-2.0 hotend up into the tunnel. Fix it from the top deck with 2 × **M2.5×6 button head, each with one 0.5 mm washer**. They go 2.9 mm into a thread 3.5 mm deep. Without the washer they can bottom out before they clamp. Tighten to 0.3 N·m at most. Check both screws twice: the extruder covers them.
3. Fit the 3010 fan to the front with 2 × M2.5×16 self-tapping screws. It must blow **toward** the heatsink.
4. Fit `toolhead_part_duct` with 2 × M3×8. A washer does not fit the recess.
5. Seat the 5015 blower outlet in the duct. Fit **only the lower blower screw**, M3×20 with a washer, into the backplate. The upper screw goes into the extruder, which is not there yet.
6. Check the heights. The nozzle tip is at **Z = 427**. The lowest point of the duct is at Z = 429, 2 mm higher. Both outlets point down and inward. Their jets meet 1.9 mm below the nozzle tip and pass 2 mm under the silicone sock. Look up from below: the sock must not hang into the line from a mouth to the nozzle tip.

### HGX-Lite extruder

The gearbox is open at the rear. **Bolt the empty body to the toolhead first:** its two rear screws sit at the bottom of the gear bays, and the gears cover them. Everything else then goes in from the rear or the left, and the motor plate closes it.

1. Press the five M3 inserts into `toolhead_extruder_body`: three on the motor side, one for the tension screw, one in the blower arm.
2. Cut a short PTFE sleeve to close the gap between extruder and hotend. Square both ends and put it in place.
3. Set the empty body on the backplate. Fit the two rear screws, **M3×8 button head (FAS-14, 1.65 mm head height)**, through the open bays using a 2.0 mm hex key — **do not substitute 3.0 mm socket heads**, which collide with the tension lever. Then fit 2 × **M3×45** from the top at the front.
4. **Fit the upper blower screw**, M3×20 with a washer, into the arm of the extruder body. Check that the blower outlet is still seated in the duct.
5. Press one **MR63ZZ** bearing into the front pocket of the body and one into `toolhead_motor_plate`.
6. Put a needle bearing in each filament gear. Each gear and its black 37T spur are one unit.
7. Put the idler gear in `toolhead_tension_lever` from the open side that faces the filament. It is a close fit: let the gear come in from slightly above, about 10° from level. Do not spread the fork. Push a 16 mm pin through both. Slide the lever into the bay from the left. Push the **24 mm pin** in from the rear as its pivot.
8. Fit the tension screw from the left: **M3×16** with an M3 washer, then the spring (TH-09), through the lever into the insert. Turn it in only until the spring starts to press.
9. Push the drive gear in from the rear, spur to the rear, on its 16 mm pin.
10. Put the 44T/17T compound gear in its front bearing. The 17T side meshes with the 37T of the drive gear.
11. Grease the gears lightly. Keep grease off the filament path.
12. Close the gearbox with `toolhead_motor_plate`. Its post must take the end of the drive pin, and its bearing the end of the compound shaft. Do not pull it closed with screws: if it stands off, a part is out of place. Fit 1 × M3×8 in the bottom hole on the blower side.
13. Fit the LDO NEMA 14 with its **10T** pinion. **Check the two motor mounting ears first:** per the LDO-36STH20-1004AHG drawing, the ears may arrive tapped M3 rather than smooth clearance holes; if tapped, drill both ears out to Ø3.2 mm so the screws clamp the motor, plate, and body cleanly without thread jacking. Turn the motor so its ears line up with the bosses, 76° from horizontal, and fit 2 × **M3×10**, one in each ear.
14. Turn the motor by hand. The 9.576:1 gear train must turn with slight backlash and no tight spot. Swing the lever: it must open and spring back.
15. Press the ECAS04 PTFE fitting (TH-08) into the pocket on top of the extruder. If it is loose, fix it with a little epoxy round the outside. Keep the bore clean.

### Magnetic cowl

1. Bond `toolhead_cowl_inlay` into `toolhead_front_cowl`.
2. Offer the cowl to the toolhead about 3 mm too high, then let it sink as it closes. Three magnets hold it. There are no screws. To take it off, lift it 3 mm while you ease it forward: pulled straight out, it catches on the duct.
3. Check that it does not touch the belts, blower or wires. Leave it off until Section 7 is finished.

### Klicky probe and dock

1. Check the [Omron D2F-01L straight PCB drawing, pp. 3–4](https://omronfs.omron.com/en_US/ecb/products/pdf/en-d2f.pdf) against the part. With the lever down, confirm the two outer contacts are COM and NC by continuity. The model allows 3.5 mm outer terminals and a centre terminal shortened to 0.8 mm. Do not modify the switch until pin assignment, permitted lead trimming and insulation from the middle magnet have been confirmed. Reject any switch that cannot seat flat. Before inserting the switch, clear the two front holes to Ø2.1 mm and tap the rear Ø1.6 mm pilots M2×0.4. Insert 2 × M2×10 socket screws from the front. Verify thread retention on a coupon of the actual material, check there is no switch movement, and verify docking with the heads and tips installed. The rear plastic thread is only 1.88 mm deep. Reject stripped, loose or cracked parts.
2. Wire **COM** and **NC** to the two outer magnets. The centre magnet has no wire. Do not solder to a magnet: heat ruins it. The two shallow slots are for separate contact tabs. Their retention and electrical continuity still require a sample test.
3. Wire the two matching magnets on the toolhead side to cable W19.
4. Measure at the cable end. The circuit is **closed** with the probe attached, and **open** when the switch is pressed or the probe is removed.
5. Bolt `klicky_dock` to the inner face of the rear top beam, left of centre, with 2 × M5×10 at X = -134 and -102. The dock centre is at **(-118, 156)**.
6. Slide the probe into the dock by hand. It must sit level and leave without force.

**Check before Section 6:** nozzle 2 mm below the duct, gears free, probe circuit correct, toolhead reaches all four corners by hand.

---

## Section 6: spool holder and filament guide

`spool_holder_bambu` is sized for the Bambu Lab reusable spool: **Ø200 × 68 mm, Ø55 mm bore**. The mandrel is Ø38 × 76 mm with a Ø50 mm end lip.

### Spool holder

1. Fit two M5 T-nuts in the **front** slot of the right-rear column, at Z = **65** and **173**, and two in the **top** slot of the right bottom beam, at Y = **4** and **60**.
2. Set the key of `spool_holder_bambu` into the slot. The mandrel points right, away from the frame.
3. Fix it with 4 × **M5×10**: two into the column, then two down into the beam. Drive the rear foot screw through the bore in the leg.
4. Lift the spool bore over the lip and lower it onto the mandrel. Filament must leave from the **rear** of the spool, running up.
5. Spin the spool. It must clear the corner fascia. The CAD gap is 12.5 mm.

### Reverse-Bowden guide

1. **Tighten the rear-right upper corner bracket for the last time.** The guide covers its rear screw. Take the guide off again for the 10-hour retightening.
2. Bolt `ptfe_guide_bracket` to the outer face of the **right top beam** with 2 × **M5×8**, at Y = **113** and **131**. The bell mouth faces down.
3. Cut 720 mm of 2×4 mm PTFE tube with square ends. The CAD uses 670 mm of free tube between the bracket and the extruder (`TUBE_FREE_LEN` in [assembly.py](../cad/assembly.py)). Keep every bend above 40 mm radius.
4. Push one end 18 mm into the top socket of the bracket, until it stops. Push the other end fully into the extruder collet.
5. Move the toolhead to all four corners. The tube must not pull tight, kink, or touch belts and rails. Correct the length in 20 mm steps.
6. Push filament through the bell mouth to the extruder. It must slide with light finger force.

With the braced spool holder a full spool barely changes the first frame mode: 24.3 Hz against 24.5 Hz empty (calculated).

---

## Section 7: electronics and earth

![Wiring diagram](../electronics/wiring_diagram.png)

Full pinout: [WIRING_AND_ELECTRONICS.md](../electronics/WIRING_AND_ELECTRONICS.md). Wire list: [WIRE_SCHEDULE.csv](../electronics/WIRE_SCHEDULE.csv). Vector drawing: [wiring_diagram.svg](../electronics/wiring_diagram.svg).

**Hold before cutting or powering.** For the wired variant use the [individual prototype blanks](../cad/exports/wired/cut_plan.csv) in place of every length below. The base schedule identifies terminals and wire types. Check all [open safety items](BUILD_REVIEW.md).

### 7.1 Mount the parts

1. **Isolate and verify dead.** Have a qualified person match the PSU selector to the measured local supply and the input ranges on the actual unit. Stop if either is unknown. Record the setting before closing the bay.
2. Check the hold point at the end of [Align the axis](#align-the-axis). The rear yoke and rear clamps must be tight **before** the tray goes in.
3. On the bench, bolt the Mean Well LRS-350-24 to `electronics_tray` with 2 × M4×8 from below, **one 0.8 mm washer under each head**. They then enter the PSU by 2.2 mm. The limit is 3 mm. The terminals face left.
4. Bolt the tray to the crossmember with 2 × M5×8, and to the rear bottom beam with 2 × M5×10. Use a ball-end key at the front left screw. Check the PSU centre: **X = -85, Y = 85**.
5. Bolt `electronics_tray_mcu` to the crossmember, right of the PSU, with 2 × M5×8. Fit the SKR Pico v1.0 with 4 × M2.5×5 screws.
6. Fit **two** 3010 fans on `mcu_fan_bracket` with 2 × M2.5×16 self-tapping screws each, blowing **down** onto the motor drivers. Bolt the bracket to the tray with 4 × M3×8 button head.
7. Bolt `mosfet_mount` to the front of the crossmember with 2 × M5×8, at X = 49 and 141. Fit the **25 A MOSFET module** on its standoffs with 4 × M3×12 and nuts. Its heatsink may be live: keep it off the frame.
8. Mount the **bed relay** on the printed `bed_relay_mount`, right of the MOSFET module. Press an **M5 nyloc nut** into the hex pocket on the back of the mount first. Bolt the mount to the front slot of the crossmember with 2 × M5×8, at X = 159 and 201. Plug the relay into its socket, lay it between the two rails with the socket pointing left, and fit 1 × **M5×10** through its tab. Tie the wires to the slots in the mount. Then run the bed to its lowest position by hand and check that nothing touches.
9. Fit the fused IEC C14 inlet in `iec_inlet_mount` with 2 × M3×12 and nuts. Bolt the mount to the tray with 4 × M3×8. **Identify its five tabs first**, see 7.2. Fit a **T10A slow-blow, 250 V** 5×20 mm fuse from ELE-19, marked `T10A` or `T10AL`. Do not use the fuse that came with the inlet unless it carries that marking.

### 7.2 Mains

| Wire | From | To | Size |
|---|---|---|---|
| **W01a, black** | Inlet, fused L tab | Inlet, **switch tab 1** | 18 AWG |
| **W01b, black** | Inlet, **switch tab 2** | PSU 1 (L) | 18 AWG |
| W02, white | Inlet N | PSU 2 (N) | 18 AWG |
| W03, green | Inlet PE | PE star point | 18 AWG |
| **W04, green, 310 mm** | PE star point | PSU 3 (FG), **through the rear slot of `psu_terminal_cover`** | 18 AWG |

The inlet has **five tabs**: L, N and PE of the socket, and two of the rocker switch. The switch is a separate part inside. **Without W01a and W01b it switches nothing.** A wire from the L tab straight to the PSU makes the printer work, but it stays live with the switch off.

1. **Find the tabs with a meter**, on the bench, fuse fitted, nothing connected. Mark each one.
   - PE beeps to the middle pin.
   - L and N beep to the two flat pins. The one that goes open when you take the fuse out is the **fused L**.
   - The other two beep to each other only with the rocker on. They are switch 1 and switch 2, in either order.
   - Three tabs instead of five, or a switch tab that beeps to L or N: stop, and work out the inside of your inlet first.
2. Cut all mains wire from the 18 AWG lead ELE-09. Use insulated spades at the inlet and forks at the PSU. Fit W01a first.
3. **Sleeve L and N.** Reserve 150 mm of documented solid insulating tubing suitable for the actual mains voltage, temperature and abrasion exposure. Dry-fit W01b and W02 together before termination. The CAD path is about 148 mm with about 123 mm between inner faces. Verify at least 10 mm beyond each inner face after strain relief and a pull test. Reject gaps, braid, split loom and unverified salvaged jacket.
4. Keep mains wires apart from all 24 V wiring. **Black in the mains harness is Live. Black in the 14 AWG silicone pair is 0 V.** Never mix the two wire types.
5. Connect the 24 V wires W06 and W07 to the PSU as well, before you fit the cover. **Leave PSU screw 4 empty:** it is the one next to the mains barrier.
6. Lay the wires in `psu_terminal_cover`: mains through the rear slot into the **upper** duct, 24 V through the **lower** duct to the front. The slot is 11.5 × 8.4 mm: the sleeve with L and N lies at its outer end, toward the left side of the printer, and the green earth wire **W04** beside it. Never lead W04 through the 24 V side. Leave its slack inside the cover, so that earth comes tight last. Set it over the terminals. Its barrier must drop **between screw 3 (FG) and screw 4 (-V)** and touch no screw or fork. Fit 2 × **M3×10** from below, through the tray.
7. Lay the sleeve with L and N in the upper slot of `iec_inlet_cover` and PE in the lower slot. Close the cover on the inlet mount with 2 × **M3×10**. The heads sit 11 mm deep.
8. **Prove the switch**, cord out of the wall: measure from the L pin of the inlet to the fork of W01b. Rocker on: below 1 Ω. Rocker off: open. If it stays closed, the switch is bypassed.
9. Try to reach any mains terminal with a finger. **You must not be able to touch one.** Do not plug in the cord with either cover off.

### 7.3 Bond the frame: 12 earth jumpers

Anodising and printed brackets both insulate. None of the 13 frame bars is earthed until you bond it.

The jumpers need **22 bare-metal points**, listed with coordinates as `EARTH_POINTS` in [frame.py](../cad/frame.py).

1. Make the **PE star point** on the rear bottom beam: an M5×6 screw, a serrated washer and bare metal. Connect W03 first, then W04, which runs through the rear slot of `psu_terminal_cover` to PSU screw 3.
2. Dry-fit 12 separate green 18 AWG jumpers with M5 rings. Use the numbered W05 blanks in the [wired cut plan](../cad/exports/wired/cut_plan.csv). Jumper 4 has a 164 mm nominal path and a 230 mm blank. Check every bar individually before trimming.
3. Fit them on the inner faces of the bars, 40 to 50 mm from the corner:

| # | From | To |
|---:|---|---|
| 1 | Rear bottom beam | Rear-left column |
| 2 | Rear bottom beam | Rear-right column |
| 3 | Rear-left column | Left bottom beam |
| 4 | Rear-right column | Right bottom beam |
| 5 | Left bottom beam | Front-left column |
| 6 | Right bottom beam | Front-right column |
| 7 | Front-left column | Front bottom beam |
| 8 | Front-left column | Front top beam |
| 9 | Front-right column | Right top beam |
| 10 | Rear-left column | Left top beam |
| 11 | Rear-right column | Rear top beam |
| 12 | Left bottom beam | Base crossmember |

4. At each point, scrape a 12 mm circle to **bare metal**. Stack an M5×6 screw (an M5×10 hits the slot floor before it clamps), the ring, a serrated washer and the bare bar, with a T-nut in the slot. Two rings may share a screw.
5. Never clamp a ring against a printed bracket. The plastic insulates the ring and can creep loose.
6. Measure from the **earth pin of the mains cord** to each of the 13 bars and to the PSU case. Subtract the resistance of the meter leads. All 14 readings must be **below 0.1 Ω**. Wiggle each jumper while you measure.

Do not apply power until all 14 readings pass.

### 7.4 24 V and signals

| Circuit | Connection |
|---|---|
| Board supply, W06 | **Red:** PSU +V 7, **7.5 A fuse**, `POWER` **+** pin: square pad, at the board corner. **Black:** PSU -V 5 to `POWER` **-** pin: round pad, next to `HB`. 14 AWG silicone |
| Bed supply, W07 and W24 | PSU +V 9, **15 A fuse**, relay contact 30. Relay contact 87 to MOSFET `V+`. PSU -V 6 to MOSFET `V-`. W07 is 14 AWG red and black. W24 is the red **12 AWG socket pigtail** with a 4 mm² ferrule at V+ |
| Bed output, W09 | MOSFET output straight to the bed. 14 AWG |
| Bed cut-off loop, W22 | `HB` +24 V pin (`+` under the board), **115 °C cut-off**, back to MOSFET `IN+`. Two 22 AWG wires, about 0.1 A |
| Bed control, W08 | `HB` switched pin (`-` under the board) to MOSFET `IN-` |
| Relay coil, W23 | MOSFET `IN+` to coil 86 (+), coil 85 (-) to MOSFET `V-` |
| Motors | **A (rear left) to `Y`, B (rear right) to `X`**, Z to `Z1`, extruder to `E`. Leave `Z2` empty |
| Hotend | Heater to `HE`, **two 22 AWG wires per pole**. Thermistor to `TH0` |
| Bed thermistor | `THB` |
| Fans | 5015 to `FAN1`, hotend 3010 to `FAN2`, both board 3010 fans in parallel to `FAN3` |
| Klicky | `PROBE`, signal and GND only. **24 V on this socket destroys the RP2040** |

1. Fit the **X-DIAG** and **Y-DIAG** jumpers. Remove E0-DIAG. Leave the `X-STOP` and `Y-STOP` sockets **empty**.
2. Set jumper P21 to `P_2`-`PROBE`.
3. **Check the coils of each motor at the board plug, before you plug it in.** The Pico pin order, left to right with the sockets at the top edge, is **2B-1B-1A-2A**.
   - Pins 1-2 (2B-1B) and pins 3-4 (1A-2A) are the two coils: 2 to 5 Ω each.
   - Pins 1-3, 1-4, 2-3 and 2-4 must all be **open**.
   - Any other result means that two wires are in the wrong place. Move the crimps in the plug. Do not trust wire colours: they vary between makers. A split coil makes the motor buzz without turning and can destroy the driver.
4. **Bed cable, base design only.** The wired concept instead uses a 35 mm radius carrier with a 295 mm moving span. Its brackets and pivots have no fabrication release. Do not substitute the following free loop for that geometry. For the base design, fit the second `bed_cable_clamp` to the front face of the rear-right column at Z = 210, 1 × M5×10. Tie W09, W10 and W22 into this clamp and into the one on the bed spine, two cable ties each. Leave a free loop between the clamps and a slack bend before the solder pads.
5. **Toolhead cable.** Bolt `umbilical_mast_clamp` to the top of the rear top beam with 2 × M5×10, at X = 8 and 26. Tie the cable into its groove and to the post at the rear of `toolhead_backplate`. Keep bends above 30 mm radius.
6. **Verify relay polarity from the part drawing.** Confirm the socket pinout and suppression diode orientation without energizing the circuit. Reject unknown or contradictory markings. Never test polarity by shorting a battery through a diode.
7. Move the toolhead to all four corners and the bed through its full travel, fifty times for the bed. No cable may pull tight, rub, or reach a belt, a fan or the rear leadscrew.

### 7.5 Checks before power

**Ferrules and crimps**

- [ ] Every wire under a screw has a ferrule or a fork. **Never tin a wire for a screw terminal**
- [ ] Ferrule sizes: 0.5 mm² for 22 AWG, 1.0 mm² for two 22 AWG, 2.5 mm² for 14 AWG and 4 mm² for the W24 12 AWG lead. Confirm crimp and terminal approval for every combination, especially shared W07/W23 and W22/W23 ends, before assembly.
- [ ] Every crimp passes a firm tug test. No loose strands
- [ ] `POWER` polarity checked twice: red at the board corner (`+` printed under the board), black next to `HB` (`-`). The board has no margin for a swap
- [ ] Link W01a fitted. No wire runs from the fused L tab to the PSU. PSU screw 4 is empty
- [ ] Sleeve over L and N ends inside both covers
- [ ] Mains fuse reads T10A or T10AL, 250 V
- [ ] `psu_terminal_cover` and `iec_inlet_cover` fitted. No finger can touch mains metal
- [ ] Bed cable and toolhead cable clamped at both ends
- [ ] 115 °C cut-off closed: loop W22 below 1 Ω with both ends unplugged. Its cap pressed on the plate
- [ ] Relay contact 30 to 87 open without power

**Meter readings, cord out of the wall**

| Measure | Expect |
|---|---|
| Earth pin to 13 bars and PSU case | Below 0.1 Ω |
| L to earth and N to earth, inlet switch on | Above 1 MΩ |
| **L pin of the cord to PSU 1, inlet switch on, then off** | **Below 1 Ω, then open.** If it stays closed, do not plug in |
| L to N, inlet switch off | Open |
| +24 V to GND at `POWER` | No short |
| Hotend heater, disconnected | About 9.6 Ω |
| Bed heater, disconnected | About 2.6 Ω |
| Each heater to its metal body | Open |
| Each thermistor at 25 °C | About 100 kΩ |

### 7.6 Smoke test

**STOP. These are proposed commissioning procedures. The [safety holds](BUILD_REVIEW.md) remain open.**

Have qualified personnel isolate and verify absence of hazardous voltage before each wiring change. If you see smoke or sparks, smell burning, or hear the PSU click, switch off and unplug.

1. **Qualified commissioning only, after release.** Require a documented inspection and safe test procedure for the actual protected assembly. A power LED cannot establish isolation. Do not expose or adjust live mains terminals.
2. **Board only.** Unplug the cord. Fit the 7.5 A fuse. Leave the heaters, motors, fans and the 15 A bed fuse out. Switch on for 5 minutes. Nothing may get hot.
3. **One load at a time.** Continue in Section 8.2, after flashing Klipper.

---

## Section 8: firmware, calibration, first print

### 8.1 Flash Klipper to the RP2040

Klipper and Moonraker must already be installed on the host.

1. On the host, run:

```bash
cd ~/klipper
make menuconfig
```

| Option | Value |
|---|---|
| Micro-controller architecture | Raspberry Pi RP2040 |
| Bootloader offset | No bootloader |
| Communication interface | USB |

2. Run `make clean`, then `make`. The output is `out/klipper.uf2`.
3. Switch the 24 V supply **off**. Fit the USB Power and Boot jumpers on the Pico. Connect USB and press Reset.
4. Copy `klipper.uf2` to the `RPI-RP2` drive.
5. Unplug USB. **Remove both jumpers.** Then switch the 24 V supply on and reconnect USB.
6. Find the board: `ls /dev/serial/by-id/*`
7. Copy [printer.cfg](../software/firmware/printer.cfg) and [macros.cfg](../software/firmware/macros.cfg) to the Klipper config folder. Put the board path in `[mcu] serial`.
8. Verify these values:

| Section | Setting | Value |
|---|---|---|
| `[printer]` | `max_accel` | **4300** |
| `[printer]` | `max_z_velocity`, `max_z_accel` | 10, 100 |
| `[stepper_x]`, `[stepper_y]` | `rotation_distance` | 40 |
| `[stepper_z]` | `rotation_distance` | **2** |
| `[extruder]` | `rotation_distance`, `gear_ratio` | 53.5, `44:10, 37:17` |
| `[probe]` | `y_offset`, `z_offset` | 24.4, 5.0 |
| `[bed_mesh]` | `probe_count` | 7, 7 |

### 8.2 Test one load at a time

Switch off and unplug before you connect each load.

1. Both thermistors read room temperature.
2. `M106 S255` runs only the 5015 blower. `M106 S0` stops it.
3. `QUERY_PROBE` reports **open** with the probe attached, and **TRIGGERED** when you press the switch.
4. `STEPPER_BUZZ STEPPER=stepper_x` moves only **motor B, rear right**. `STEPPER_BUZZ STEPPER=stepper_y` moves only **motor A, rear left**. If they are the other way round, switch off and swap the two motor plugs. Repeat with `stepper_z` and `extruder`.
5. `SET_HEATER_TEMPERATURE HEATER=extruder TARGET=50` heats only the hotend. Set it back to 0.
6. The bed relay clicks when the 24 V supply comes on. `SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=40` heats only the bed. Set it back to 0.
7. **Test the cut-off, bed cold.** Switch off, unplug, and pull one spade off the cut-off disc. Switch on. The relay must stay silent, MOSFET `V+` must read 0 V, and the bed must not heat. Switch off, unplug, and refit the spade. Repeat this test every few months.
8. Set both heaters to 40 °C and send `M112`. Both must switch off. Recover with `FIRMWARE_RESTART`.

Never unplug a motor while the board has power. In a CoreXY both motors turn for every X or Y move, so read the result like this:

| Command | The head moves | Correction |
|---|---|---|
| X+ and Y+ | Both backwards | Change `!` on **both** `dir_pin` lines |
| X+ | Along Y | Change `!` on **one** `dir_pin`, then test again |
| X+ and Y+ | One correct, one backwards | **Motor plugs A and B are swapped.** Swap the plugs. No `!` can correct this |

If Z or the extruder turns the wrong way, change `!` on its own `dir_pin`.

### 8.3 Tune sensorless homing

X homes right, against the bumper. Y homes to the rear.

1. With power isolated, clear the bed, centre the head, dock the probe by hand and position the bed near mid-height. Measure unobstructed **downward travel** to the first obstruction. After restart, M84, M18 or idle, the first home requires `C` followed by that measured distance in mm (20–300). It lowers the bed once by 15 mm. Stop if clearance is uncertain. Never automate this acknowledgement. An open probe circuit can also mean a broken wire.
2. Switch on. Keep a hand on the power switch.
3. `SET_TMC_FIELD STEPPER=stepper_x FIELD=SGTHRS VALUE=255`. This is the most sensitive setting.
4. Send `G28 X C<mm>` using the measured value, for example `G28 X C100` only with 100 mm of verified travel. It should stop almost at once. If the head moves the wrong way, switch off and use the table in [8.2](#82-test-one-load-at-a-time).
5. Return the head to the centre. Lower the value in steps of 10 until X travels the whole way and stops with one light touch. This value is the **maximum**.
6. Stop at the first unreliable result. Never drive into a hard impact to find the threshold. Use the lowest setting that still gives repeatable light contact as the **minimum**.
7. Calculate minimum + (maximum - minimum) / 3. Write it to `driver_SGTHRS` in `[tmc2209 stepper_x]`. The shipped value of 90 is only a starting point.
8. Repeat with `stepper_y` and `G28 Y`. Y homing also homes X and backs off to X290 before moving toward the rear. Send `RESTART`.
9. Repeat the clearance measurement and include `C` on the first home. Home X and Y ten times. The position must repeat within 0.1 mm.
10. Send the head to X150 Y150 and measure to the bed edges. If the nozzle is off centre, correct `position_endstop` and `position_max` together.

### 8.4 Calibrate the Klicky dock

Z does not home until this is done.

1. Put the probe in the dock by hand. Lower the bed at least 20 mm below the nozzle. Repeat the downward clearance measurement in 8.3 and send `G28 X C<mm>`, then `G28 Y`.
2. Approach from the front: `G90`, then `G1 X32 Y268.6 F3000`.
3. Move back in small steps toward **X32 Y308.6**. Stop when the magnets meet squarely. The Y limit is 311.
4. Read the position with `GET_POSITION`.
5. In [macros.cfg](../software/firmware/macros.cfg), write it to `variable_dock_x` and `variable_dock_y`. Set **`variable_dock_calibrated: True`**. Send `RESTART`.
6. Check the probe is back in its dock and repeat the clearance measurement. Home X and Y with `G28 X Y C<mm>`. Run `KLICKY_ATTACH` and `KLICKY_DOCK` ten times. Every cycle must work.
7. Send `G28` with a hand on the power switch. The head picks up the probe, homes Z and docks the probe. After any restart repeat the clearance check and use `G28 C<mm>`. Complete Z homing before PRINT_START.

### 8.5 PID

```
PID_CALIBRATE HEATER=extruder TARGET=220
SAVE_CONFIG
PID_CALIBRATE HEATER=heater_bed TARGET=60
SAVE_CONFIG
```

`SAVE_CONFIG` restarts Klipper, so wait for it before the second run.

### 8.6 Z offset

The shipped `z_offset: 5.0` is too small on purpose. It keeps the nozzle high until you calibrate.

1. Clean the nozzle. Hold the bed at 60 °C for 10 minutes.
2. After a restart or motor release, recheck docking, head position and downward clearance per 8.3. Use `G28 C<mm>` with the measured value. Otherwise use `G28`. Then send `PROBE_CALIBRATE`.
3. **Pull the probe off by hand** before you lower the nozzle.
4. Lower with `TESTZ Z=-0.5`, then `TESTZ Z=-0.1`, until paper just drags.
5. Send `ACCEPT`, then `SAVE_CONFIG`. The static lever model is illustrative. The specified maximum free position gives 10.8 mm below the nozzle at the modeled mounting height. Measure the actual trigger point and overtravel. Stop if the housing can contact the bed.
6. Put the probe back in the dock.

### 8.7 Bed screws and 7×7 mesh

1. After `SAVE_CONFIG` restarts the controller, repeat the clearance check and `G28 C<mm>` before heating. Once homed and stable at 60 °C, send `G28`, then `SCREWS_TILT_CALCULATE`.
2. Set the bed heater to 0 and let it cool enough to touch. Lift off the PEI sheet, turn the screws as reported, and refit the sheet. Heat and repeat until the corners agree within 0.05 mm.
3. If one side is off by more than 0.3 mm, do not use the screws. Match the three Z stations again: [Z motor and 1310 mm belt](#z-motor-and-1310-mm-belt), step 4.
4. Send `BED_MESH_CALIBRATE`, then `SAVE_CONFIG`. It probes **7 × 7 = 49 points** from (15, 30) to (285, 285).

### 8.8 Extruder

1. Heat to 220 °C. Mark the filament 120 mm above the extruder inlet.
2. Send `M83`, then `G1 E100 F100`.
3. Measure from the inlet to the mark. Actual length = 120 - remaining.
4. New `rotation_distance` = 53.5 × actual / 100. Repeat until the error is below 0.5 %.

### 8.9 Slice and print the calibration cube

**With `p300_studio`.** In PowerShell, from the `p300-corexy` folder:

```powershell
cd software
$py = "..\..\.venv\Scripts\python.exe"
& $py demo_calibration_cube.py
& $py -m p300_studio.cli analyze demo_output\calibration_cube.gcode
& $py -m p300_studio.cli simulate demo_output\calibration_cube.gcode
& $py -m p300_studio.cli send demo_output\calibration_cube.gcode --moonraker http://PRINTER:7125
```

Replace `PRINTER` with the host name. **`send` starts the print.** The demo writes a 20 mm cube, its G-code and an [HTML preview](../software/demo_output/calibration_cube_preview.html).

**With OrcaSlicer**

1. Import [orca_p300_profile.json](../software/firmware/orca_p300_profile.json). For PrusaSlicer, use [prusa_p300_profile.ini](../software/firmware/prusa_p300_profile.ini).
2. Open [calibration_cube.stl](../software/demo_output/calibration_cube.stl). Use PLA, 0.20 mm layers, 215 °C nozzle and 60 °C bed.
3. Check that the start G-code calls `PRINT_START` with `BED` and `EXTRUDER`, and the end G-code calls `PRINT_END`.

**First print**

1. Clean the PEI sheet with alcohol. Load PLA.
2. Start the print and stay beside it. Watch homing, probing, docking and the purge line.
3. Adjust the first layer in steps: `SET_GCODE_OFFSET Z_ADJUST=-0.02 MOVE=1` moves the nozzle closer.
4. After the print, send `Z_OFFSET_APPLY_PROBE`, then `SAVE_CONFIG`.
5. Measure the cold cube. Aim for 20.0 ±0.15 mm.

### 8.10 After the first print

1. Remove the spool. Measure resonance with an ADXL345 and run `SHAPER_CALIBRATE`. The shipped 56 Hz (X) and 41 Hz (Y) are calculated estimates.
2. Set `max_accel` from the result. The calculated limit at the front of the bed is **4,340 mm/s²**, just above the shipped 4,300.
3. After 10 print hours on a released build, disconnect power before inspecting the brackets, motor mounts, idler shafts and electrical terminals. Follow the qualified torque specifications. Do not tighten the front shafts on this revision. Take off the PTFE guide to reach the rear-right upper bracket. Check the yoke caps at 0.2 N·m, the cut-off pressure and the relay test. Wipe the leadscrews and renew the NLGI #2 grease. Measure both belts again.
4. Do not leave the printer unattended.

---

## Troubleshooting

| Symptom | Check |
|---|---|
| Head moves diagonally on an X-only move | One motor is stalled, unplugged or reversed |
| One axis is mirrored, the other is right | Motor plugs A and B swapped |
| Motor buzzes and does not turn | Split coil: pin order 2B-1B-1A-2A at the plug |
| X stops in mid-travel while homing | `driver_SGTHRS` too high, tight rail, belts too tight |
| X grinds at the bumper | `driver_SGTHRS` too low, or X-DIAG jumper missing |
| Probe pick-up fails | Dock position, magnet polarity, jumper P21, broken W19 wire |
| Z binds at the top or bottom | Upper clamps, rod alignment, brass nut float |
| Bed sinks without power | TR8×8 screws fitted, PTFE lubricant on the screws, loose lock collar |
| Print sheet slides or lifts on a hot bed | Magnetic base rated below 110 °C |
| Prints are skewed | Beam not square, unequal belts |
| Bed does not heat | 15 A fuse, tripped 115 °C cut-off, relay not clicking, MOSFET input polarity |
| 7.5 A fuse blows at power-on | Relay coil wires swapped: the diode shorts the 24 V |
| 115 °C cut-off tripped | Find the cause first: a MOSFET stuck on, or a lost bed thermistor. Replace a stuck MOSFET before you press the reset button |
| Bed bearing rattles or drags | Yoke cap screws: 0.2 N·m, gap even on both sides |
| PSU clicks and restarts | Short or overload. Unplug and repeat step 7.5 |
