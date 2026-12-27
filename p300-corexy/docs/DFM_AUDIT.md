# P300 CoreXY: FDM printability and manufacturing audit

> Historical audit. See the [current build review](BUILD_REVIEW.md) and [current per-part results](dfm_metrics.json) for the revised geometry.

Scope: the 45 STLs in `cad/exports/stl` (64 printed pieces) and every cut or machined part. Date: 2026-12-25.
Checker: [`dfm_check.py`](dfm_check.py). Raw numbers: [`dfm_metrics.json`](dfm_metrics.json).

## 1. Verdict

**Do not release Rev 2 for printing.**

| Grade | STLs | Printed pieces |
|---|---:|---:|
| PASS: Support-Free | **16** | 20 |
| WARN: Minor Bridge/Small Support | **12** | 21 |
| FAIL: Redesign Required | **17** | 23 |
| **Total** | **45** | **64** |

Of the 17 FAILs, 13 fail on geometry (the three bed yokes also fail on strength). Four fail on strength only: both front idler mounts and both tensioner blocks.
The assembly manual (line 96) says "Supports: None in the exported orientation". That is wrong for the 13 geometry FAILs.

### Top blockers

| # | Blocker | Evidence | Fix |
|---:|---|---|---|
| 1 | `xy_joint_left/right`: a plate prints in mid-air | 506 mm² tongue reaching 34 mm at Z 28, plus two 27 mm² washers that start in air at Z 26.4 | Split at assembly Z = 441 (§4.1) |
| 2 | `ab_motor_mount_left/right`: motor plate hangs off a thin strip | 670 / 869 mm² reaching 36 / 40 mm at Z 20, standing on a 6.5 mm wide base | Print plate-down with one flat top face (§4.2) |
| 3 | Front belt-tension path is weak across layers | Idler-mount ear 10.8 MPa against a 20 MPa layer strength (factor 0.8 of 3 required). Tensioner nut is held by a 1.4 mm skin | Ear ≥ 16 mm; clamp through the full block (§4.3, §4.4) |
| 4 | Bed yokes: clamp splits the layers, and lobes start in air | About 11 MPa at the manual's 0.5 N·m; two 6 mm² mid-air starts each; rear flange 267 mm² reaching 10 mm | Bolted bearing cap, flat-roofed nut slot, 45° flange web (§4.5) |
| 5 | X-beam end notches | 9 mm and 11 mm deep × 20 mm long, through the extrusion core. Needs a mill | Square-cut 359 mm beam; checked, no notch needed (§6) |
| 6 | Hardened X rail cut 400 → 350 mm | Abrasive wheel, 25 mm off each end | Buy one 350 mm MGN12H rail |
| 7 | Bed plate spot-facing | Ø7 × 1.7 mm into a 3 mm heater PCB, 1.3 mm left | Countersunk screws, or the low heads the CAD already assumes |
| 8 | Six more geometry FAILs | Corner brackets, backplate, extruder body, tension lever, Klicky dock | §4.6 to §4.10. Turning over fixes the lever, and most of the extruder body |

### One premise in the brief is wrong

The brief names the `front_tensioner_block` C-arm as a floating cantilever. In the exported orientation it is not: the whole C-arm lies on the bed. Only the right-hand key starts in air, by 1.7 mm and 6.8 mm² at Z 2, which is minor. The part still fails, because of its nut pocket.

## 2. Method and limits

The script measures each STL as exported:

- **Facets:** area with `normal.z < -cos 45°` above Z 0.4, grouped into touching patches. Bed contact is the area at Z ≤ 0.15.
- **Slices:** 0.2 mm layers on a 0.10 or 0.15 mm grid. Each unsupported region is a *mid-air start*, a *bridge* (held at both ends) or a *cantilever* (held at one side).
- **Walls:** thinnest wall under 1.6 mm. Bed fit on 256 × 256 mm, square then diagonal.

| Check | WARN | FAIL |
|---|---|---|
| Mid-air start | | ≥ 0.5 mm² |
| Cantilever | ≥ 1 mm and ≥ 1.5 mm² | reach ≥ 3 mm and ≥ 10 mm² |
| Bridge | > 10 mm, or around a hole, or in two directions | > 25 mm |
| Bed contact / slenderness | < 25 % / > 5 | |
| Wall / top skin | < 0.8 mm | |
| Strength across layers | geometry changed since review | below required factor |
| Bed fit / mesh | diagonal only | no fit, or not one watertight body |

Strength limits match `analysis/`: 20 MPa across layers, 10 MPa long-term creep, stress concentration 2.5. Required factors are 3 (peak) and 1.38 (creep).

All 12 built-in self-tests pass, all 45 meshes are single watertight bodies, and mirrored pairs agree.

**Limits**

- This is not a slicer run, and nothing was test-printed.
- Stresses are beam hand-calculations on the real sections, not FEA. The idler ear, yoke clamp and tensioner skin figures are simplified models, good for ranking and not for certification.
- Redesigns marked **tested** were modelled in a temporary copy and passed through the same checker. They were not checked in the assembly for clashes unless stated. Those marked **proposal** were not modelled.

## 3. All 45 STLs

"Mid-air start" and "cantilever" need support. A bridge does not, up to about 10 mm. Walls of 1.6 mm or more are not itemised.

| STL | Fit | Contact mm² (ratio) | Overhang mm² total / largest patch @ Z | Worst unsupported feature | Min wall mm | Verdict |
|---|---|---:|---:|---|---:|---|
| `ab_motor_mount_left` | square | 533 (12%) | 1278 / 697 @ 20.1 | cantilever 35.7 mm, 670 mm² @ Z 20; bridge 14.2 mm @ Z 16 | 1.3 | **FAIL** |
| `ab_motor_mount_right` | square | 533 (11%) | 1511 / 723 @ 20.1 | cantilever 39.9 mm, 869 mm² @ Z 20; bridge 14.2 mm @ Z 16 | 1.3 | **FAIL** |
| `bed_corner_tab` | square | 146 (54%) | 6 / 6 @ 4 | none | ≥ 1.6 | **WARN** |
| `bed_spine_gusset` | square | 2529 (64%) | 0 | none | ≥ 1.6 | **PASS** |
| `bed_yoke_front` | square | 1581 (54%) | 1189 / 553 @ 26.24 | mid-air start, 6.2 mm² @ Z 26.2 (x2); cantilever 1.6 mm, 14 mm² @ Z 33 | ≥ 1.6 | **FAIL** |
| `bed_yoke_front_mirrored` | square | 1581 (54%) | 1189 / 553 @ 26.24 | mid-air start, 6.2 mm² @ Z 26.2 (x2); cantilever 1.6 mm, 14 mm² @ Z 33 | ≥ 1.6 | **FAIL** |
| `bed_yoke_rear` | square | 1564 (41%) | 2262 / 893 @ 70 | mid-air start, 6.6 mm² @ Z 26.2 (x2); cantilever 10.3 mm, 267 mm² @ Z 70 | ≥ 1.6 | **FAIL** |
| `corner_bracket_lower` | square | 256 (3%) | 354 / 67 @ 70 | cantilever 18.6 mm, 16 mm² @ Z 45; bridge 1.5 mm @ Z 35.6 | 1.05 | **FAIL** |
| `corner_bracket_upper` | square | 256 (3%) | 354 / 67 @ 70 | cantilever 18.6 mm, 16 mm² @ Z 37; bridge 1.5 mm @ Z 35.6 | 1.05 | **FAIL** |
| `corner_fascia` | square | 268 (37%) | 7 / 7 @ 237.4 | bridge 4.7 mm @ Z 237.4 | ≥ 1.6 | **WARN** |
| `corner_fascia_accent` | square | 1058 (100%) | 0 | none | ≥ 1.6 | **PASS** |
| `crossmember_cleat_left` | square | 729 (97%) | 37 / 21 @ 13.28 | bridge 1.5 mm @ Z 12.6 | ≥ 1.6 | **PASS** |
| `crossmember_cleat_right` | square | 729 (97%) | 37 / 21 @ 13.28 | bridge 1.5 mm @ Z 12.6 | ≥ 1.6 | **PASS** |
| `electronics_tray` | square | 10465 (39%) | 268 / 60 @ 4 | bridge 17.6 mm @ Z 4 | 1.35 | **WARN** |
| `electronics_tray_mcu` | square | 7980 (92%) | 0 | none | ≥ 1.6 | **PASS** |
| `foot_tpu` | square | 1092 (44%) | 350 / 149 @ 1.2 | bridge 9.3 mm @ Z 1.2 | ≥ 1.6 | **WARN** |
| `front_bezel_accent` | diagonal | 822 (100%) | 0 | none | ≥ 1.6 | **WARN** |
| `front_idler_mount_left` | square | 1818 (56%) | 167 / 52 @ 4 | bridge 9.3 mm @ Z 4 | ≥ 1.6 | **FAIL** |
| `front_idler_mount_right` | square | 1818 (56%) | 167 / 52 @ 4 | bridge 9.3 mm @ Z 4 | ≥ 1.6 | **FAIL** |
| `front_logo_badge` | square | 464 (53%) | 0 | none | ≥ 1.6 | **PASS** |
| `front_tensioner_block` | square | 643 (52%) | 126 / 48 @ 18 | cantilever 1.7 mm, 7 mm² @ Z 2; bridge 8.7 mm @ Z 18 | 0.9 | **FAIL** |
| `front_tensioner_block_right` | square | 643 (52%) | 126 / 48 @ 18 | cantilever 1.7 mm, 7 mm² @ Z 2; bridge 8.7 mm @ Z 18 | 0.9 | **FAIL** |
| `front_top_bezel` | diagonal | 8646 (52%) | 1241 / 909 @ 1.4 | bridge 2.7 mm @ Z 1.4 | ≥ 1.6 | **WARN** |
| `iec_inlet_mount` | square | 2688 (64%) | 145 / 18 @ 12.2 | bridge 3.5 mm @ Z 31 | ≥ 1.6 | **PASS** |
| `klicky_dock` | square | 1088 (78%) | 284 / 207 @ 53 | cantilever 6.6 mm, 192 mm² @ Z 53; bridge 5.7 mm @ Z 48 | ≥ 1.6 | **FAIL** |
| `klicky_probe_body` | square | 215 (59%) | 152 / 30 @ 3.1 | cantilever 2.2 mm, 22 mm² @ Z 2.4; bridge 5.7 mm @ Z 3 | ≥ 1.6 | **WARN** |
| `klicky_toolhead_mount` | square | 654 (96%) | 0 | none | ≥ 1.6 | **WARN** |
| `mcu_fan_bracket` | square | 501 (29%) | 500 / 309 @ 10 | cantilever 4.1 mm, 6 mm² @ Z 10; bridge 14.6 mm @ Z 10 | ≥ 1.6 | **WARN** |
| `ptfe_guide_bracket` | square | 1262 (21%) | 60 / 16 @ 10.98 | bridge 1.5 mm @ Z 11.6 | ≥ 1.6 | **WARN** |
| `spool_holder_bambu` | square | 5546 (37%) | 637 / 22 @ 10.98 | bridge 1.5 mm @ Z 11.6 | ≥ 1.6 | **PASS** |
| `toolhead_backplate` | square | 857 (36%) | 1574 / 167 @ 30.8 | mid-air start, 1.2 mm² @ Z 36 (x2); cantilever 13.5 mm, 158 mm² @ Z 30.8 | 1.16 | **FAIL** |
| `toolhead_cowl_inlay` | square | 124 (40%) | 0 | none | ≥ 1.6 | **PASS** |
| `toolhead_extruder_body` | square | 1103 (57%) | 1620 / 363 @ 22.5 | cantilever 11.0 mm, 219 mm² @ Z 22.4; bridge 28.0 mm @ Z 22.4 | 0.5 | **FAIL** |
| `toolhead_front_cowl` | square | 3756 (65%) | 133 / 133 @ 0.8 | bridge 2.7 mm @ Z 0.8 | 1.18 | **PASS** |
| `toolhead_motor_plate` | square | 1410 (73%) | 8 / 8 @ 2.8 | bridge 2.6 mm @ Z 2.8 | ≥ 1.6 | **PASS** |
| `toolhead_part_duct` | square | 777 (53%) | 795 / 366 @ 13 | cantilever 8.6 mm, 8 mm² @ Z 8.4; bridge 8.4 mm @ Z 13 | 1.1 | **WARN** |
| `toolhead_tension_lever` | square | 323 (70%) | 136 / 104 @ 8.4 | cantilever 9.2 mm, 69 mm² @ Z 8.4; bridge 11.0 mm @ Z 8.4 | ≥ 1.6 | **FAIL** |
| `xy_joint_left` | square | 3278 (48%) | 1634 / 746 @ 27 | mid-air start, 27.3 mm² @ Z 26.4 (x2); cantilever 33.7 mm, 506 mm² @ Z 28 | ≥ 1.6 | **FAIL** |
| `xy_joint_right` | square | 3278 (48%) | 1634 / 746 @ 27 | mid-air start, 27.3 mm² @ Z 26.4 (x2); cantilever 33.9 mm, 506 mm² @ Z 28 | ≥ 1.6 | **FAIL** |
| `z_lower_mount_fl` | square | 4304 (90%) | 138 / 46 @ 2.6 | bridge 4.5 mm @ Z 2.6 | ≥ 1.6 | **PASS** |
| `z_lower_mount_fr` | square | 4304 (90%) | 138 / 46 @ 2.6 | bridge 4.5 mm @ Z 2.6 | ≥ 1.6 | **PASS** |
| `z_lower_mount_rear` | square | 4972 (71%) | 142 / 71 @ 2.6 | bridge 4.7 mm @ Z 2.6 | ≥ 1.6 | **PASS** |
| `z_motor_mount` | square | 4743 (46%) | 196 / 49 @ 2 | cantilever 1.1 mm, 36 mm² @ Z 2 | ≥ 1.6 | **WARN** |
| `z_upper_clamp_front` | square | 2276 (70%) | 66 / 26 @ 7.25 | bridge 1.7 mm @ Z 9 | ≥ 1.6 | **PASS** |
| `z_upper_clamp_rear` | square | 2848 (56%) | 74 / 26 @ 7.25 | bridge 1.7 mm @ Z 9 | ≥ 1.6 | **PASS** |

Notes on the table:

- `spool_holder_bambu` shows 637 mm² of overhang because its 45° cones are meshed about 0.7° too shallow. The largest patch is 22 mm². It is not a defect.
- `front_idler_mount_*` and `front_tensioner_block*` fail on strength, so their geometry columns look harmless.
- The wall column covers walls that persist over several layers. `bed_corner_tab` has a 0.6 mm local wall beside its insert that comes from the CAD dimensions (4.4 mm hole in a 5.6 mm neck).

**Bed fit.** 43 STLs fit square. `front_top_bezel` (299 mm) and `front_bezel_accent` fit only on the diagonal, with 14.5 mm and 26.7 mm to spare per side. For the bezel, use the diagonal that avoids the front-left 18 × 28 mm exclusion corner of an X1 or P1; the other one hits it.

**Parts on a small base.** Corner brackets (3 %), motor mounts (11 to 12 %, 6.5 mm wide strip under a 60 mm tall part), `ptfe_guide_bracket` (21 %) and `mcu_fan_bracket` (29 %). Use an 8 mm brim on all of them until they are redesigned.

## 4. Redesign for every FAIL

### 4.1 `xy_joint_left`, `xy_joint_right`

**Defect:** the plate under the beam pocket has nothing below it. No single face down fixes this.

**Redesign**
1. Split at assembly Z = 441 into an upper and a lower plate.
2. Give the whole web, which starts at Z 440.5, to the upper plate.
3. Grow the two idler washers from the lower plate. They must overlap it by at least 1 mm.
4. Clamp the two with the existing M5 × 40 idler shafts. Add two 4 mm dowels so belt load is not carried by screw friction.
5. Print the upper plate top-down and the lower plate bottom-down.

**Tested:** the upper plate becomes WARN (bridges 9.3 mm). The lower plate has no mid-air start and no cantilever that fails, but in my trial the washers came out as loose bodies, which is why step 3 asks for the overlap.

### 4.2 `ab_motor_mount_left`, `ab_motor_mount_right`

**Defect:** see §1. Also two 4.7 mm ridges at Z 4, and a 112 mm² ledge at Z 16. Slenderness is 9.45.

**Redesign (proposal)**
1. Bring every top feature to one flat plane and print the motor plate on it.
2. Let the cradle wall grow upwards from the plate, with 45° gussets.
3. Move anything that must stand above that plane into a separate screwed-on piece.

Belt load then lies in the layers. Turning today's part over does not work: it leaves an 1173 mm² cantilever. **Tested and rejected:** cutting off the cradle wall alone; the plate still fails at Z 4 and Z 16, and the loose cradle needs its own orientation.

### 4.3 `front_idler_mount_left`, `front_idler_mount_right`

**Defect:** the inboard ear is 8.25 mm wide, stands 23.4 mm tall across the layers, and takes the 90 N belt resultant through the block key. Stress is 10.5 to 10.8 MPa: factor 0.8 peak and 0.4 creep. At half the load it is 5.2 MPa and still fails. It passes only below about 23 N.

The share taken by the M5 tension screw is unknown. Clearances are 0.20 mm at the screw and 0.25 mm at the ear, so they are too close to call. `analysis/` covers the 12 mm front plate but not this ear.

**Redesign (proposal)**
1. Widen the ear to at least 16 mm and add a 45° root gusset. Hand estimate: 2.44 MPa, factors 3.3 and 1.64.
2. Move the M5 at X = -160 to about X = -156 for tool access, and mirror it on the right.
3. Re-run the clash check. On plan, the gantry stays behind the ear by about 2.6 mm at full front travel.

### 4.4 `front_tensioner_block`, `front_tensioner_block_right`

**Defect:** the nut pocket leaves 1.4 mm (7 layers) between nut and block face, and that skin carries 90 N. Shear is about 2.9 MPa before stress concentration, so the creep factor is about 0.8. The pocket floor is 0.27 mm at the hex corners.

**Redesign (proposal)**
1. Delete the nut pocket.
2. Use two M3 screws at X = ±189, each offset by ±6 mm, through the full depth of the block.
3. Put nuts and washers on the rear face, so tension squeezes the layers together.
4. Chamfer the right-hand key at 45° to remove its 1.7 mm ledge.

`FASTENER_AND_ASSEMBLY_AUDIT.md` (P0-3) also finds the pocket too narrow for the specified nyloc. Its thinner-nut fix solves the fit, not the weak skin.

### 4.5 `bed_yoke_front`, `bed_yoke_front_mirrored`, `bed_yoke_rear`

**Defects**
- The LM8LUU clamp slit opens to the bed, so its jaws bend across the layers. At 0.5 N·m per M3 (about 830 N each): 11.0 MPa front, 10.3 MPa rear, factor 0.7 to 0.8.
- The lobe between the two upper nut holes starts in air (6.2 to 6.6 mm², two each).
- Rear only: the bar flange overhangs 10.3 mm (267 mm²), and one window bridges 25.1 mm.

**Redesign**

| Step | Status |
|---|---|
| Remove the lobe: one flat-roofed slot from hole to hole, 11.3 mm wide | **Tested:** no mid-air start, bridge 12.3 mm |
| Rear: 45° web along the whole underside of the bar flange, with Ø10.5 driver holes | **Tested:** cantilever gone |
| Rear: 3 mm rib down the middle of the 25 mm window | **Tested:** long bridge gone |
| Replace the split clamp with a separate bearing cap, its screws running along the print Z axis | Proposal |
| Teardrop the bearing bore (553 / 534 mm² curved roof) | Proposal |

With the tested steps both yokes grade WARN on geometry. The clamp still fails on strength until the cap is built. As a stopgap, limit those screws to 0.1 N·m (about 2.2 MPa). **Tested and rejected:** turning the nut-hole pattern by 45°; it leaves larger mid-air starts of 10 to 11 mm².

### 4.6 `corner_bracket_lower`, `corner_bracket_upper`

**Defect:** each gusset toe starts as an 18.6 mm whisker at Z 45 (lower) or Z 37 (upper).

**Redesign**
1. Cut the underside of each web at 45°, starting at the shell plate. **Tested** on the lower bracket: FAIL becomes WARN. The upper has the same detail at a different height.
2. Give the 1.5 mm panel recess ledge at Z 70 a 45° edge, and print with an 8 mm brim (proposal).

### 4.7 `klicky_dock`

**Defect:** the fork wings overhang 6.6 mm (192 mm²) at Z 53.

**Redesign:** a 45° flare under each wing, from the 23 mm wide post out to the fork, and a 45° lip over the window. **Tested:** FAIL becomes WARN. Check probe and magnet clearance before adopting it.

### 4.8 `toolhead_backplate`

**Defects:** belt blocks overhang 13.5 mm (158 mm² each) at Z 30.8; blower arm 7.4 mm (44 mm²) at Z 8.2; louvre roofs 6.6 mm; two 1 mm² mid-air starts at Z 36.

**Redesign**
1. Add a 45° wedge under each belt block, starting on the side post. **Tested:** removes both 13.5 mm cantilevers. The part still fails on the other items.
2. Chamfer the underside of the blower arm at 45° (proposal).
3. Change the louvres to 45° diamond or teardrop slots (proposal).
4. Extend the features that start at Z 36 down to the material below (proposal).

### 4.9 `toolhead_extruder_body`

**Defects:** lever-bay roof overhangs 11.0 mm (219 mm²) and bridges 28 mm; the gear bay overhangs 6.8 mm. Only **0.5 mm** of plastic separates the thumbscrew pilot from the PTFE bore.

**Redesign**
1. Print with the +X face down (blower-arm side). **Tested:** FAIL becomes WARN, contact 1180 mm², longest bridge 11.3 mm.
2. End the thumbscrew pilot at local X = -3.8 instead of -2.6, which leaves at least 1.6 mm (proposal).
3. The filament pinch load then crosses the layers. Recheck its strength before release.

### 4.10 `toolhead_tension_lever`

**Defect:** the idler ear overhangs 9.2 mm (69 mm²) and is only 1.3 mm thick.

**Redesign:** print with the outer (-X) face down. **Tested:** FAIL becomes WARN, longest bridge 6.1 mm, and pinch load stays in the layers. Also thicken the ear to at least 2 mm if the idler stack allows (proposal).

### What the WARN parts need

| STL | Reason | Action |
|---|---|---|
| `bed_corner_tab` | 0.6 mm wall round the M3 insert | Widen the 5.6 mm neck to ≥ 7.6 mm |
| `corner_fascia` | 249 mm tall, slenderness 12.9 | 8 mm brim, slow outer wall |
| `electronics_tray` | A rib bridges a vent slot by 17.6 mm and blocks it | Move the slot or stop the rib short |
| `foot_tpu` | 9.3 mm bridge in TPU | Cone the counterbore at 45° |
| `front_bezel_accent`, `front_top_bezel` | Diagonal fit only | Follow the note in §3 |
| `klicky_probe_body` | 2.2 mm wings | 45° chamfer |
| `klicky_toolhead_mount` | 0.6 mm skin over the magnets | Make it ≥ 0.8 mm; recheck magnet pull |
| `mcu_fan_bracket` | 13 to 14.6 mm bridges, 4.1 mm ledge | 45° flare under the fan ring |
| `ptfe_guide_bracket` | 21 % contact | Brim |
| `toolhead_part_duct` | 8.4 mm internal roof (341 mm²) that cannot be supported; 0.9 mm splitter starts as a strand | Peak the roof at 45°; root the splitter in the wall |
| `z_motor_mount` | 1.1 mm slotted counterbore ledge | Acceptable |

## 5. Load direction against the layers

Stress is nominal, across the layers. Required factors: peak ≥ 3, creep ≥ 1.38.

| Part | Load | MPa | Peak / creep factor | Result |
|---|---|---:|---:|---|
| `front_idler_mount_*` ear | 90 N belt | 10.5 to 10.8 | 0.8 / 0.4 | **FAIL** |
| `front_tensioner_block*` nut skin | 90 N belt | 2.9 shear | – / 0.8 | **FAIL** |
| `bed_yoke_front*` clamp | 2 × M3 at 0.5 N·m | 11.0 | 0.7 / 0.4 | **FAIL** |
| `bed_yoke_rear` clamp | 2 × M3 at 0.5 N·m | 10.3 | 0.8 / 0.4 | **FAIL** |
| `ab_motor_mount_left` / `_right` | 90 N belt, straight across layers | 0.81 / 0.54 | 9.9 / 5.0 (left) | Wrong direction, enough section |
| `spool_holder_bambu` | 12.5 N cantilever | 0.11 | 72 / 36 | Wrong direction, safe |
| `spool_holder_bambu` | 25 N at the tip | 0.45 | 17.9 peak | Safe |
| `bed_yoke_front*` / `_rear` | 17.5 N each (half the 35 N bed) | 0.14 / 0.54 | 14.8 / 7.4 (rear) | Safe |
| `xy_joint_*` | 50.5 N, lower plate's share of the idler load | 0.24 | 34 / 17 | Safe |
| `toolhead_backplate` louvred waist | 9 N extruder inertia | 0.76 | 10.6 peak | Safe |
| `klicky_dock` | 20 N probe pick-up | 1.63 | 4.9 peak | Safe |
| `corner_bracket_*` | 10 N frame racking | 0.54 | 14.8 peak | Safe |
| `toolhead_extruder_body`, `toolhead_tension_lever` | Filament pinch | in-plane | | Safe as exported. Recheck the body if turned (§4.9) |
| `iec_inlet_mount` | 40 N plug pull | 0.06 | 133 peak | Safe |
| Rod clamps, Z belt pull | | in-plane | | Safe |

## 6. Machined and cut parts

| Part | Operation today | Workshop needed | Remove it in CAD? |
|---|---|---|---|
| **X beam, 2020** | Trim to 399 mm, then notch both ends: upper 9 mm (left), lower 11 mm (right), 20 mm long | Mill, or slow saw and file. The cut runs through the core, 1 mm off centre, and leaves 94 / 86 of 180 mm² | **Yes.** Square-cut to **359 mm** |
| **X rail, MGN12** | Cut 400 → 350 mm, 25 mm off each end | Abrasive wheel; hardened steel; grit near the raceways | **Yes.** Buy 350 mm. Change XY-01 to 2 × 400 mm + 1 × 350 mm |
| **Heated bed** | Spot-face Ø7 × 1.7 mm and open holes 3 → 4 mm, for the BOM's button heads | Drill press or mill on a live heater PCB; 1.3 mm left | **Yes.** M3 × 25 countersunk screws and a hand countersink, or the ≤ 0.9 mm low heads drawn in CAD |
| **Bed bars, 2020** | Drill Ø3.4 × 8.5 mm in the slot to clear screw tips | Drill press | **Yes.** Compressed spacer 16 → 17 mm with countersunk M3 × 25: tip stops 5 mm into the 6 mm slot, insert still engaged 3.6 mm |
| **`toolhead_motor_plate`** | Hand countersink on the upper ear, stated only in the manual | Hand tool | **Yes.** Model it |
| Other 2020 members | Square cuts, matched within 0.2 mm in sets | Mitre saw or vendor cut | No. Order cut to length |
| Earth points | Scrape off anodising | Hand tool | No. Needed for earthing |
| Belts, PTFE, Ø8 magnet holes | Knife, punch | Hand tool | No |
| Idler spacers (6) | Not in the BOM (found by the fastener audit) | None if bought | Buy stock spacers; do not turn them |
| Lead screws, 8 mm rods | Stock or vendor lengths | None | No |

No lathe work and no tapping are needed.

**359 mm beam: what was checked.** Lengths of 358, 359 and 360 mm were tried against the CAD. At 359 mm there is no belt overlap, the belt gap is 2.76 mm (2.00 mm with the notches), and it does not clash with the present joint. It still covers the 350 mm rail and all joint bolts stay engaged. The cost: pocket engagement drops from 55 to about 35 mm, so recheck gantry stiffness in `analysis/`. Fill the empty pocket behind the beam end with plastic.

**Countersunk bed screws: open point.** They locate the plate, so its 0.31 mm of thermal growth must be taken up by the silicone spacers and tabs. Check that before changing the BOM.

**608 bearing seats.** The manual accepts 21.95 to 22.10 mm, but the CAD bore is 22.16 mm. Assembly therefore depends on the holes printing small. Print a test ring first, or make the window and the CAD agree.

## 7. Rev 3.0 re-check

Run from `p300-corexy`:

```
../.venv/Scripts/python.exe -B docs/dfm_check.py --selftest
../.venv/Scripts/python.exe -B docs/dfm_check.py --strict        # exit code 1 on any FAIL; about 85 s
../.venv/Scripts/python.exe -B docs/dfm_check.py --table         # table in section 3
../.venv/Scripts/python.exe -B docs/dfm_check.py --only xy_joint_left --orient   # try all six faces
```

**A clean run does not clear strength.** Load reviews are entered by hand in `LOAD_REVIEW` and tied to the geometry reviewed. When a part changes, its review is marked STALE and the grade drops to at most WARN on that point, even if it was a strength FAIL. Redo the review for each STALE or MISSING part and update its entry.

Release gate for Rev 3.0:

- [ ] 0 FAIL, and no STALE or MISSING load reviews
- [ ] Clash check re-run after §4.1, §4.3, §4.5, §4.7 and §4.8
- [ ] No mill, abrasive or drill-press step left in the BOM or manual
- [ ] Manual line 96 ("Supports: None") true, or corrected part by part
- [ ] Test prints: one yoke, one XY joint half, one idler mount pulled to 90 N
