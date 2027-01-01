# P300 CoreXY: engineering analysis, Rev 3.0

Geometry, masses and ratings come from [params.py](../cad/params.py) and [component_specs.json](../bom/component_specs.json). Accelerations, Z limits and motor currents come from [printer.cfg](../software/firmware/printer.cfg). The printed parts are solved from the CAD solids themselves. Results are in [metrics.json](results/metrics.json); Rev 1 and Rev 2 are frozen in [metrics_rev1.json](results/metrics_rev1.json) and [metrics_rev2.json](results/metrics_rev2.json). These are calculations: nothing has been tested on hardware.

## Verdict

**Build hold.** The [review](../docs/BUILD_REVIEW.md) identifies release blockers in heater protection, cold load and tensioner stress. Earlier revision results below are simulation history. The printed-part results use the revised geometry.

Read these limits with it:

- **The plastic strengths are assumed**, not measured on your printer or filament. See [Main assumptions](#main-assumptions).
- **The tensioner result depends on assembly.** Its idler shaft nut must be tight. With a loose nut the creep factor is 0.81 and the part will slowly open.
- **The tensioner margin depends on how stress at a corner is averaged.** Over 2.25 mm (five printed lines, used here) the creep factor is 1.45. Over 1.5 mm it is 1.28 and the peak factor is 2.88, both below the limits.
- **One check passes because it was redefined.** Rev 2 failed "15 N on the nozzle, 0.05 mm". That is a crash load, not a print load. The deflections at 15 N have not changed: 0.053 mm at the beam and 0.069 mm net at the nozzle.
- **Margins under 2 %:** acceleration at the front of the bed (0.99 of the limit), first mode with a full spool (24.3 Hz against 24) and the motor mount in the beam model (1.847; the solid model gives 2.82).

## Rev 1 to Rev 2 to Rev 3.0 orthotropic verification

All revisions are judged against the same limit. A dash means that revision was never checked.

### Printed parts, layer by layer

| Part | Print direction | Check | Limit | Rev 1 | Rev 2 | Current branch |
|---|---|---|---|---|---|---|
| A/B motor mounts | Plate down, 4 bolts | Creep, solid model | ≥ 1.85 | – | 0.73 **fail** | **2.82 pass** |
| | | Peak, solid model | ≥ 3 | – | 2.74 **fail** | **6.34 pass** |
| | | Creep, beam model | ≥ 1.38 | 0.92 **fail** | 1.46 pass | **1.85 pass** |
| Front idler mount, 16 mm ear, 45° gusset | Flat, solid | Creep | ≥ 1.5 | – | 0.19 **fail** | **1.66 pass** |
| | | Peak | ≥ 3 | – | 0.74 **fail** | **3.74 pass** |
| Front idler mount, foot | | Creep, beam model | ≥ 1.38 | 1.41 | 1.41 | **1.41 pass** |
| Front tensioner, shaft nut tight | On its outer side, solid | Creep | ≥ 1.38 | – | – | **1.45 nominal, 1.28 local fail** |
| | | Peak | ≥ 3 | – | – | **3.25 nominal, 2.88 local fail** |
| Plastic in front of the tension nut | | Creep, shear | ≥ 1.5 | – | – | **3.55 pass** |
| Bed yoke cap | Split face down, solid | Peak while tightening | ≥ 3 | – | 0.73 **fail** | **3.74 pass** |
| Bed yoke seat | Flat back down | Peak while tightening | ≥ 3 | – | 0.73 **fail** | **3.99 pass** |
| Yoke cap screw, M3 at 0.2 N·m | | Yield | ≥ 3 | – | – | **6.8 pass** |
| Yoke cap insert | | Shear-out | ≥ 3 | – | – | **4.7 pass** |
| Yoke cap clamp, half relaxed | | Clamp over lifting load | ≥ 3 | – | – | **8.9 pass** |
| Spool holder arm, 25 N | On its side face | Peak, across layers | ≥ 3 | – | 22.4 pass | **22.4 pass** |
| Spool holder leg, 1.25 kg | | Creep | ≥ 11 | – | 3.8 **fail** | **11.7 pass** |
| Spool holder arm, 1.25 kg | | Creep, across layers | ≥ 1.38 | – | – | **11.4 pass** |

The Rev 2 values for the yoke are for its one-piece printed jaw (11 MPa across the layers). For the ear and jaw, Rev 2 is a hand calculation; for the motor mount it is the beam model.

### Frame, motion, heat and fit

| Check | Limit | Rev 1 | Rev 2 | Rev 3.0 |
|---|---|---|---|---|
| Extrusion yield | ≥ 2 | 20 | 26 | **26 pass** |
| **LC2a print**: X beam sag, gravity + 2 N | ≤ 0.05 mm | 0.022 | 0.022 | **0.022 pass** |
| **LC2a print**: nozzle movement, gravity + 2 N | ≤ 0.05 mm | 0.049 | 0.049 | **0.049 pass** |
| **LC2b crash**, 15 N: extrusion yield | ≥ 5 | 63 | 64 | **64 pass** |
| **LC2b crash**, 15 N: XY joint across layers | ≥ 3 | – | – | **7.9 pass** |
| `max_accel` over the shaper limit, X | ≤ 1 | 0.85 | 0.48 | **0.46 pass** |
| Same, Y, bed centre | ≤ 1 | 1.63 **fail** | 0.94 | **0.88 pass** |
| Same, Y, nozzle at the front | ≤ 1 | – | 1.04 **fail** | **0.99 pass** |
| First frame mode, full spool | ≥ 24 Hz | – | 14.5 **fail** | **24.3 pass** |
| Spool arm deflection, 25 N | ≤ 0.5 mm | – | 0.018 | **0.018 pass** |
| Screw friction margin, greased | ≥ 1 | 0.28 **fail** | 1.14 | **1.14 pass** |
| Torque driving the unpowered Z motor | ≤ 0 N·mm | 30 **fail** | -1.5 | **-1.5 pass** |
| Z belt teeth, lifting / bed jammed | ≥ 1.5 / 1 | 1.17 / 0.59 **fail** | 4.45 / 1.04 | **4.45 / 1.04 pass** |
| Z motor torque / screw buckling | ≥ 1.5 / 3 | 1.9 / 12 | 3.8 / 12 | **3.8 / 12 pass** |
| Motor-limited acceleration over `max_accel` | ≥ 1 | 4.3 | 5.5 | **5.8 pass** |
| Belts stay taut | ≥ 1.5 | 13 | 23 | **25 pass** |
| Extrusion error | ≤ 1 % | 23 **fail** | 0 | **0 pass** |
| Bed screw clearance in the plate, 100 °C | ≥ 0.1 mm | -0.11 **fail** | 0.19 | **0.19 pass** |
| Screw head clearance in the magnetic sheet | ≥ 0.1 mm | – | 0.19 | **0.69 pass** |
| Screw head still covers the hole edge | ≥ 0.3 mm | – | – | **0.69 pass** |
| Insulated plate minus nominal disc setting at constant power only | ≥ 5 °C | – | -6.2 **fail** | **8.8 pass** |
| Cut-off stays closed above the firmware limit | ≥ 5 °C | – | 20 | **5 pass** |
| Bed switch load / coldest-bed fuse load | ≤ 80 / 100 % | 92 **fail** / – | 37 / 80 | **37 / 80 pass** |
| 24 V supply, everything on / staged | ≤ 100 / 80 % | 91 / 65 | 91 / 65 | **91 / 66 pass** |
| Bed maximum with foam | ≥ 100 °C | 124 | 124 | **124 pass** |
| Longest wire voltage drop | ≤ 3 % | 0.9 | 0.9 | **0.9 pass** |
| Nut float over 3σ misalignment | ≥ 1 | 0.27 **fail** | 1.02 | **1.49 pass** |
| Nut float over worst case, after alignment | ≥ 1 | 0.14 **fail** | 0.71 **fail** | **1.05 pass** |
| Upper clamp slot over worst-case rod error | ≥ 1 | 0.15 **fail** | 1.11 | **1.11 pass** |
| Room for the X beam, provided minus needed | ≥ 0 mm | -0.6 **fail** | 0.2 | **0.08 pass** |
| Nozzle to rod clamp / beam to pulley, worst case | ≥ 3 / 3.5 mm | 4.4 / 4.2 | 4.4 / 4.2 | **4.4 / 4.2 pass** |

LC2a adds the two loads as if they pointed the same way. In reality extrusion pushes up and gravity pulls down, so the true figures are smaller.

## Do these before and after building

1. **Print the two tensioner blocks, two idler mounts and three yoke caps solid** (100 % infill). At 40 % infill their factors fall to 1.14, 1.32 and 0.87 for creep, and 2.56, 2.96 and 3.50 for peak. The two cap figures were solved before Rev 3.2 opened its insert holes to 5.6 mm; that change alone took 7 % off the solid cap.
2. **Tighten the front idler shaft nuts** until the idler stack is clamped. See the verdict.
3. **Tighten each yoke cap screw to 0.2 N·m only**, then check that the bearing still slides freely.
4. **Measure the input shaper with an ADXL345.** The 56 and 41 Hz in printer.cfg are starting estimates. Then set `max_accel` from the result.
5. **Measure the bed screw heads** when they arrive: 0.9 mm high at most, 6 mm wide. The listing does not state the height.
6. **Add side and rear panels**, 3 mm polycarbonate bolted along the edges. Y racking stiffness rises about ninefold and the lowest mode goes from 24.5 to 31 Hz.

## Where the analysis departs from the first brief

| Brief | Used here | Why |
|---|---|---|
| Moving Y mass about 850 g | **1,134 g** | Toolhead 401 g, 359 mm beam 176 g, X rail 228 g, two carriages 108 g, joints 190 g (from the STL volume), idlers 32 g |
| Lead angle about 17.7° | **20.0°** | 17.7° uses the 8 mm outside diameter. The thread bears at the 7 mm pitch diameter |
| TR8x4 as a self-locking option | Rejected | It needs friction above 0.176; grease gives 0.10 to 0.20 |
| Motors at 1.5 A peak (Rev 1) | 0.8 A RMS, 1.13 A peak | That is what printer.cfg sets. It lowers the Y peak from 41 to 40 Hz |
| 15 N on the nozzle as a print load | 2 N for printing, 15 N as a crash | Pushing plastic out of a 0.4 mm nozzle lifts it by about 1 to 2 N |
| A = 162 mm² | Used for stiffness | The BOM's 490 g/m implies about 181 mm², so stiffness is slightly conservative |

## 1. Structure

**Method.** 3D frame of 366 Timoshenko beam elements and 2,150 free degrees of freedom. It includes semi-rigid corners, linear-guide and bearing stiffness, bolted rail slip, and belts routed as in the CAD. The element matches closed-form cantilever and beam-mode solutions to within 0.01 %. Going to 558 elements leaves the six frequencies unchanged to three figures. The Rev 3.0 model has the four-bolt motor mounts, the 359 mm X beam with its 350 mm rail, front Z yokes bolted to a 350 mm bar, and the braced spool holder. Feet are clamped, as the brief asked.

![Frame deflection](results/fea_frame_deflection.png)

### Load cases

| Case | Result |
|---|---|
| LC1: 10,000 mm/s² diagonal, 45 N per belt span | Toolhead moves 0.12 mm, gantry up to 0.16 mm, corners 0.051 mm, extrusion stress 4.2 MPa |
| LC2a: gantry at mid-span, printing, 2 N | Beam 0.022 mm, nozzle 0.049 mm, loads added |
| LC2b: same, 15 N crash | Beam 0.053 mm, nozzle 0.138 mm, loads added. Nothing yields: 2.3 MPa in the extrusion |
| LC3: 50 N sideways at Z = 450 | See the next table |
| LC4: 3.5 kg bed | H-frame sags 0.089 mm relative to its screws; plate flatness 0.16 mm; tilt 0.34 mm/m |
| LC4: 10 N probe | 0.19 mm at the centre, 0.77 mm and 1.7 mm/m tilt at a corner |

**LC2 in practice.** Extrusion force pushes the nozzle up, against gravity, so the net figure is the realistic one. The beam's own sag profile matters more for first layers: the nozzle sits only 0.010 mm lower at mid-span than near the ends, and a bed mesh removes that. The steel X rail matters. Without it, total nozzle movement rises from 0.14 to 0.26 mm, because the extrusion alone twists easily.

**LC4 in practice.** Most probe deflection is the silicone spacers (47 N/mm each, assumed) and the plate corners overhanging them. Expect about 0.06 mm of false mesh height between centre and corner per newton of probe force. Use the microswitch probe, not nozzle contact.

### Racking (LC3)

| Corner option | X sway | Y sway | Y stiffness |
|---|---|---|---|
| Bare cast angle brackets | 0.408 mm | 0.352 mm | 142 N/mm |
| Printed gussets, 60 mm legs | 0.294 mm | 0.241 mm | 208 N/mm |
| Gussets plus left, right and rear panels | 0.132 mm | 0.028 mm | 1,803 N/mm |

Gussets cut sway by about 30 %. After that the 2020 columns themselves bend, so better brackets add little. X improves less with panels because the front stays open.

### Natural frequencies

![Modes and predicted response](results/fea_modal_frequencies.png)

| Mode | Gussets only | With panels |
|---|---|---|
| 1 | 24.5 Hz, bed + frame sway, X | 31.4 Hz, bed bounce, Z |
| 2 | 25.9 Hz, bed + frame sway, Y | 32.7 Hz, bed on rods, X |
| 3 | 31.5 Hz, bed bounce, Z | 37.7 Hz, gantry + toolhead sway, Y |
| 4 | 37.9 Hz, bed bounce, Z | 38.4 Hz, bed on rods, X |
| 5 | 39.7 Hz, frame + bed sway, X | 43.4 Hz, bed on rods, Y |
| 6 | 41.1 Hz, bed + gantry sway, Y | 50.8 Hz, bed on rods, Y |

**Starting point for Klipper: X 56 Hz, Y 41 Hz, MZV**, as set in printer.cfg. Rev 3.0 gives 56.4 and 40.7 Hz. With panels, expect about 61 and 38 Hz. Without panels there are extra peaks, near 25 Hz in Y and 71 Hz in X, that a single shaper cannot cover. Panels merge or remove them.

| Shaper, at Klipper's 0.12 smoothing target | X (56 Hz) | Y (41 Hz) | X with panels (61 Hz) | Y with panels (38 Hz) |
|---|---|---|---|---|
| ZV | 12,400 | 6,500 | 14,600 | 5,400 |
| MZV | 9,400 | 4,900 | 11,100 | 4,200 |
| EI | 5,800 | 3,000 | 6,800 | 2,600 |

Values are mm/s². Y falls slightly with panels because the frame no longer moves with the gantry; the result is a cleaner single peak. **4,300 mm/s² fits everywhere on the bed, with 1 % to spare at the front** (limit 4,340). It does not fit with panels (4,160) or if the belts are at the soft end of their range (3,710). Lower `max_accel` if the measured Y peak is below 39 Hz. Raising Y further needs stiffer belts (9 mm wide) or a lighter gantry.

**How sure are the frequencies?**

| Change | Mode 1 | X peak | Y peak |
|---|---|---|---|
| Baseline, nozzle at bed centre | 24.5 Hz | 56 Hz | 41 Hz |
| Nozzle at front / rear | 24.5 / 24.4 | 58 / 74 | 38 / 44 |
| Belt stiffness low / high (7.6 / 16.7 kN) | 24.4 / 24.5 | 51 / 75 | 36 / 44 |
| Corner stiffness halved / doubled | 23.3 / 25.3 | 56 / 57 | 41 / 41 |
| Full 1.25 kg spool on the holder | 24.3 | 56 | 41 |
| Feet pinned | 20.0 | 56 | 41 |
| Soft rubber feet | 12.0 | 61 | 41 |

The larger X jumps happen when the second X peak overtakes the first. Use firm feet.

### Printed parts as solids

FDM plastic is weaker between layers than along them. [printed_parts.py](printed_parts.py) solves the CAD solids with [voxel_fea.py](voxel_fea.py), a brick-element solver with separate stiffness and strength along and across the layers.

| Property, ASA/ABS or PETG at the print recipe | Along layers | Across layers |
|---|---|---|
| Short-term strength | 40 MPa | 20 MPa |
| Long-term (creep) limit | 10 MPa | 5 MPa |
| Stiffness | 2,000 MPa | 1,600 MPa |
| Compression, against tension | × 1.3 | × 1.3 |
| Shear between layers, against tension | | × 0.75 |
| 40 % gyroid core, against solid | 30 % of the stiffness | same |

Recipe: 0.20 mm layers, 4 to 5 perimeters, 40 % gyroid, low cooling. Parts listed as solid use 100 % infill.

- **Loads.** 45 N per belt span all the time. For the peak, 80 N, the pull at which a motor loses steps.
- **Notches.** The solid model shows corner stresses directly, averaged over 2.25 mm. The beam model cannot, so it multiplies by 2.5 instead. Only one of the two is ever applied.
- **Contact patches** within 2 mm of a load or support are left out.
- **Resolution check.** With 0.5 mm elements the predicted tensioner creep factor is 1.50 at 2.5 mm averaging and 1.28 at 1.5 mm. Mesh resolution and averaging length are separate sensitivities. The smaller window misses both acceptance thresholds.

| Part | Creep, along / across | Peak, along / across | Movement |
|---|---|---|---|
| Tensioner block, solid, shaft tight | 1.78 / **1.45** | 4.00 / **3.25** | 0.18 mm |
| Same, shaft nut loose | 0.84 / **0.81** | 1.88 / **1.81** | 1.09 mm |
| Same, 40 % infill | 1.50 / **1.14** | 3.37 / **2.56** | 0.21 mm |
| Idler mount, solid | 2.21 / **1.66** | 4.97 / **3.74** | 0.22 mm |
| Same, 40 % infill | 1.98 / **1.32** | 4.45 / **2.96** | 0.31 mm |
| Left motor mount | 4.40 / **2.82** | 9.89 / **6.34** | 0.21 mm |
| Right motor mount | **4.19** / 5.57 | **9.41** / 12.51 | 0.06 mm |
| Yoke cap, solid, tightening load | 1.26 / 0.94 | 5.06 / **3.74** | 0.10 mm |
| Front yoke, tightening load | 2.21 / 1.00 | 8.84 / **3.99** | 0.17 mm |

**Validate clamp relaxation and retention on printed yokes.** Four M3 screws at 0.2 N·m press about 1,330 N onto the bearing. That is close to or above the long-term limit across the layers, so part of the preload fades. The bed needs only about 38 N to stay seated in the worst case, 9 times less than half the starting clamp. The rear yoke was solved once with the same seat and came out 3 % better than the front one.

### Safety factors from the frame model

The peak case doubles the acceleration load for its dynamic effect. Stresses carry a 2.5 concentration for holes and corners.

| Part | Sustained stress | Creep factor | Peak, across layers |
|---|---|---|---|
| A/B motor mounts, 4 bolts, plate down | 2.17 MPa | 1.85 | 3.5 |
| Rev 1 right mount, 4.4 mm plate, same model | 4.36 MPa | 0.92 | 1.7 |
| Front idler mount, foot | 2.83 MPa | 1.41 | 3.0 |
| XY joint | 0.58 MPa | 7.0 | 8.9 |

- This model treats each plate as crossed beams, which overstates the stress. The solid model above is the better guide where both exist.
- The creep limit falls as the motor warms the plastic. Use ASA, not PETG, and keep tension at 45 N per span.

### Spool holder

A full spool weighs 1.25 kg (12.3 N). The design load is 25 N, twice that, to cover the pull when filament snags.

| Item | Result |
|---|---|
| Mandrel, 38 mm outside, 26 mm bore, 25 N at 60 mm | 0.36 MPa, factor 22 across layers |
| Arm deflection at 25 N | 0.018 mm |
| Braced leg, twisted by the spool's sideways offset | 0.69 MPa at 25 N; creep factor 11.7 with the spool at rest |
| Bolts: two M5 into the column, two into the bottom beam | 94 N tension on the worst one |
| Frame drop at the spool / sway at the column top | 0.11 / 0.03 mm at 25 N |

The arm is far stronger than it needs to be. **The spool's mass matters more.** In Rev 2 a full spool hung from the column alone and added a sideways mode at 14.5 Hz. Rev 3.0 also bolts the holder to the bottom beam, so the column no longer twists and the first mode stays at 24.3 Hz, almost the same as without a spool. The model hangs the spool rigidly; a real one rocks on its mandrel, which adds damping.

## 2. Motion

![Motion curves](results/motion_dynamics_curves.png)

### Motor-limited acceleration

0.8 A RMS (1.13 A peak) as in printer.cfg, 24 V, safety factor 1.5, in mm/s²:

| Print speed | Motor torque | X | Y | Diagonal |
|---|---|---|---|---|
| 200 mm/s | 0.206 N·m | 58,100 | 27,800 | 25,300 |
| 300 mm/s | 0.204 N·m | 57,600 | 27,600 | 25,000 |
| 500 mm/s | 0.201 N·m | 56,500 | 27,000 | 19,100 |

These are torque limits from a motor model, not usable settings. They show the motors will not be what limits this machine; resonance is.

### Belt stretch at 4,300 mm/s²

| Axis | Force | Belt stretch | Including motor lag | First ringing peak, no shaper |
|---|---|---|---|---|
| X | 1.7 N | 21 µm | 24 µm | 48 µm |
| Y | 4.9 N | 59 µm | 68 µm | 137 µm |

The belt modulus is my reading of a published fit whose units are not stated. The plausible range moves these by about -28 % to +59 %. Figures are for the bed centre. Belts stay taut throughout at 45 N.

### Z axis

| Screw | Lead angle | Friction needed to hold | Greased (0.10 to 0.20) |
|---|---|---|---|
| TR8x8 (Rev 1, still in the Eco build) | 20.0° | 0.351 | Always back-drives |
| TR8x4 | 10.3° | 0.176 | Usually back-drives |
| **TR8x2 (fitted)** | 5.2° | 0.088 | Holds, margin 1.1 to 2.3 |

TR8x2 holds with 14 % to spare at the slippery end of the greased range. Below a friction of 0.088 the bed would push with about 1 N·mm, which the motor's detent torque still holds. Use grease, not PTFE dry lube.

With TR8x8, only the unpowered motor's detent torque resists. I assumed 22 N·mm, which is typical but not on the listing. At a friction of 0.15 the loaded bed applies 23.7 N·mm and drops; empty (2.5 kg) it applies 16.9 N·mm and just holds. That is luck, not a design margin.

- **TR8x2** needs 30 N·mm to lift, against 69 for TR8x8, and reaches 10 mm/s at 300 rpm. Resolution is 1,600 microsteps per mm.
- **If you build Eco with TR8x8:** park the bed at the bottom at the end of every print, never disable Z mid-print, and fit a Z brake that locks when unpowered. A parking macro does nothing in a power cut.
- **Buckling:** safety factor 12.4 with the load shared, even with the screw tops treated as free.
- **Z belt:** 5.51 teeth engaged, 1.12 N per tooth when lifting, so 4.45 against the 5 N rule. If the bed jams at 0.60 A RMS, it reaches 4.8 N per tooth. The limit is 0.63 A, so do not raise the Z current.

### Extruder

Push force is **57 N at full current**, 1.4 times the 40 N upper need at 20 mm³/s. At the configured 0.55 A RMS it is 45 N, still above that need.

**Config match.** printer.cfg and [machine_config.py](../software/p300_studio/machine_config.py) both use the HGX-Lite values (9.576:1, 53.5 mm). The 23 % over-extrusion found in Rev 1 is gone. Still calibrate by measuring 100 mm of filament.

## 3. Heat and power

![Thermal and power](results/thermal_and_power.png)

| At a constant 220 W | 60 °C | 80 °C | 100 °C | Maximum |
|---|---|---|---|---|
| No insulation | 3.6 min | 6.7 min | 13.9 min | 107 °C |
| 4 mm silicone foam, as in the CAD | 3.6 min | 6.3 min | 10.4 min | 124 °C |
| Holding power with foam | 67 W | 110 W | 158 W | |

**Measure the bed's resistance cold.** Copper traces gain about 30 % resistance by 100 °C, so the 220 W rating matters:

- If 220 W is the **cold** rating (2.62 Ω), power falls to 169 W at 100 °C. An uninsulated bed then stops at 92 °C and never reaches ABS temperature. With foam it takes 19 minutes.
- If 220 W is the **hot** rating (about 2.0 Ω cold), start-up current is **12.0 A**. That was above the SKR Pico's 10 A figure; it is 48 % of the 25 A module and 80 % of the 15 A fuse.

### Expansion to 100 °C

- The plate grows 0.56 mm across 310 mm and 0.43 mm between holes. Each hole moves 0.31 mm outwards from the centre.
- **Rigidly clamped, it would buckle** after only 8 °C of heating and could bow by up to about 6 mm.
- On silicone spacers alone each corner feels just 4.8 N, so the plate stays flat.
- **The screws let it slide.** Flat-under heads in 4.0 mm holes leave 0.19 mm to spare per hole at 100 °C.
- **No spot-face.** The wafer heads are at most 0.9 mm high and sit in 8 mm holes punched through the magnetic sheet, so the steel sheet still lies flat. At 100 °C the head keeps 0.69 mm of side clearance and still overlaps the hole edge by 0.69 mm.

### Electrical

- **Supply hold.** 320 W assumes a 220 W bed. If the rating is at 100 °C, the copper model predicts about 287 W at 22 °C. With both heaters and logic that gives 357 W before motors and 387 W with motors, exceeding the 350 W nameplate. Measure the actual resistance, line and ambient derating, peak overlap and protection behaviour.
- **Staging.** PRINT_START commands the hotend off until the bed reaches target. Estimated stage averages exclude motor holding current and cannot guarantee peak clearance during PWM overlap.
- **MOSFET:** the bed's 9.17 A runs through a 25 A module at 37 %, instead of 92 % of the SKR Pico's reported 10 A.
- **Heater fault hold.** W22 puts the disc in the relay control circuit. The constant-power model reaches about 124 °C while the insulated copper-PTC case reaches only 103.6 °C. The latter cannot demonstrate opening even at the assumed low trip limit of 110 °C. Disc DC switching, thermal contact, independent interruption of both heaters and fuse coordination remain unproven.

| Wire run, from [WIRE_SCHEDULE.csv](../electronics/WIRE_SCHEDULE.csv) | Current | Voltage drop | Heat | Rise |
|---|---|---|---|---|
| W06 supply to board, 14 AWG, 0.57 m | 4.2 A | 0.04 V (0.2 %) | 0.2 W | 1 °C |
| W07 supply to MOSFET, 14 AWG, 0.57 m | 9.2 A | 0.10 V (0.4 %) | 0.9 W | 5 °C |
| W09 MOSFET to bed, 14 AWG, 1.01 m | 9.2 A | 0.17 V (0.7 %) | 1.5 W | 5 °C |
| W15 hotend, doubled 22 AWG, 1.48 m | 2.5 A | 0.22 V (0.9 %) | 0.5 W | 1 °C |

These use copper at 45 °C, so they read slightly higher than the schedule.

## 4. Tolerances

| Stack (mm) | Nominal | Worst case | RSS (3σ) | Needed |
|---|---|---|---|---|
| Nozzle to upper rod clamp | 7.00 | 4.43 | 6.16 | > 3.0 |
| X beam to A/B pulley at Y home | 7.00 | 4.23 | 6.08 | > 3.5 |
| Room behind the X beam ends, both together | 1.28 | 0.08 | 0.68 | > 0 |
| Rail parallelism as assembled | 0 | ±1.05 | ±0.59 | 0.009 |
| Z rod, top against bottom | 0 | ±1.35 | ±0.59 | |
| Screw against nut, as assembled | 0 | ±1.44 | ±0.74 | |
| Screw against nut, after alignment | 0 | ±1.05 | ±0.48 | |

- **Y home stop.** In the CAD the printed motor mount sits only 1.2 mm behind the beam at the 10 mm overtravel position, so the beam meets the mount before the pulley. That makes it the hard stop. It stays at least 8.4 mm clear of the print area in the worst case.
- **Y rails.** Hiwin allows 9 µm of parallelism error and 18 µm of height error; cut lengths give up to 1 mm. Each 0.1 mm of error puts about 77 N sideways on the carriages if both joints are locked. Bolt the left joint, leave the right one loose, slide the gantry end to end, then tighten the second rail and the joint.
- **X beam length.** The beam is cut square to 359 mm (+0, -0.5) and needs no milling. Its ends sit in blind pockets in the XY joints. If the rails end up 1.2 mm closer than nominal, the joints must slide inwards by that much, and the pockets leave 1.28 mm.
- **Z rods.** The upper clamps slide along the beams and are slotted ±1.5 mm across them, against ±1.35 mm worst case. Tighten them with the bed run to each end.
- **Z nuts.** Each nut floats ±1.10 mm on four M3x20 screws in 5.4 mm holes, against ±0.74 mm (3σ) as assembled and ±1.05 mm worst case after alignment. A printed ring spreads the screws over the larger holes. A rigid nut would see about 115 N of side load with the bed low. Tighten the nylocs only until the ring can still slide, then check that every nut still slides at both ends of travel.

### Printed fits

| Feature | CAD (mm) | Accept as printed | Note |
|---|---|---|---|
| M3x5x4 insert boss | Ø4.4 | 4.3 to 4.5 | Boss at least 8 mm across, hole 5.5 mm deep |
| M3 through hole | Ø3.4 | 3.2 to 3.5 | 3.6 or teardrop if horizontal |
| M5 through hole | Ø5.4 | 5.2 to 5.5 | Use washers |
| 608ZZ pocket | Ø22.16 | 21.95 to 22.10 | 14.2 mm deep for two bearings, with a shim under and over the pair |
| LM8LUU pocket | Ø15.16 | 15.00 to 15.15 | Half seat plus bolted cap, not a press fit |
| 8 mm rod clamp | Ø8.10 | 8.00 to 8.20 | 1 mm slit |
| TR8 nut body | Ø12.5 | 12.4 to 12.7 | For the floating nut |
| 2020 pocket | 20.3 | 20.1 to 20.4 | |

ASA shrinks 0.3 to 0.6 %, so scale X and Y to 100.3 to 100.6 %. Uncompensated, a 31 mm motor hole pattern is 0.09 to 0.19 mm short. Print and measure a 100 mm bar for each spool.

## 5. Risks

| Risk | Mitigation | State |
|---|---|---|
| Bed drops at power-off | TR8x2 screws | Closed for Pro. **Open for Eco, which keeps TR8x8** |
| Board bed output overloaded | 25 A MOSFET module | Closed: BOM, wiring and firmware agree |
| Belt-loaded parts creep | Loads along the layers, ASA, solid tensioners and idler mounts | Closed in calculation. **Tensioner relies on a tight shaft nut** |
| Rails or screws bind | 359 mm beam with 1.28 mm end room, slotted clamps, ±1.10 mm nuts | Closed in CAD |
| Over-extrusion | HGX-Lite values | Closed: calibrate on the machine |
| Bed screws bend as the plate grows | Wafer heads, 4.0 mm holes | Closed. Measure the head height on arrival |
| Bed heater sticks on | 115 °C cut-off | **Open: no DC rating found; does not cover an uninsulated bed** |
| Cut-off loses contact | Printed clamp and silicone pad | Open: plastic relaxes near a 100 °C plate. Recheck after the first hot run |
| Y ringing at 4,300 mm/s² | Panels, shaper test | Open until measured |
| Bed misses 100 °C | Foam, resistance check | Open until measured |

## Main assumptions

Replace these with measurements when you can. Each is a named constant in the scripts.

| Input | Value | Basis |
|---|---|---|
| Printed material | See the table under "Printed parts as solids" | Strengths: mid-range of published figures. Creep limits, compression, shear and core factors: assumed |
| Stress averaging at notches | 2.25 mm | Five printed lines. Assumed; see the verdict |
| Screw torque to preload | Factor 0.2, dry | Typical; gives an upper value |
| Belt stiffness | 12.1 kN (7.6 to 16.7) | Published fit, units inferred |
| Corner stiffness | 1.2 (bare), 6.8 (gusset) kN·m/rad | Hand calculation |
| Motor | 1.8 Ω, 3.8 mH, 54 g·cm² | One seller listing; others differ |
| Damping | 5 % | Assumed; it sets peak heights, not frequencies |
| Silicone spacer | E 4 MPa, 16 mm diameter | Assumed |
| Foam | 4 mm, 0.06 W/m·K | Assumed |
| Room | 22 °C, still air | A fan or draught lowers bed temperature |

## Sources

- 2020 section (0.72 cm⁴, 0.07 cm⁴ torsion, 0.48 kg/m): [item Profile 5 20x20](https://www.item24.com/en-nl/profil-5-20x20-natur-37003)
- MGN12H stiffness and rail tolerances: [Hiwin MGN/MGW catalogue 2023](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf), tables 3.77, 3.88 and 3.89
- Belt stiffness: [Nominal Stiffness of GT-2 Belts, Robotics 2018](https://www.mdpi.com/2218-6581/7/4/75)
- Motor electrical data: [17HS4401S 1.5 A listing](https://openelab.io/da/products/hanpose-nema17-42mm-12v-stepper)
- Supply derating: [LRS-350-24 datasheet](https://www.led-card.com/PDF/LRS-350-24.pdf)
- Shaper formulas: Klipper's [shaper_defs.py](https://github.com/Klipper3d/klipper/blob/master/klippy/extras/shaper_defs.py) and [shaper_calibrate.py](https://github.com/Klipper3d/klipper/blob/master/klippy/extras/shaper_calibrate.py)

## Running it

From this folder, run `fea_structural.py` first, because the tolerance script reads its deflections (five to six minutes, mostly the printed solids). Order does not matter for the rest.

```
..\..\.venv\Scripts\python.exe fea_structural.py
..\..\.venv\Scripts\python.exe motion_dynamics.py
..\..\.venv\Scripts\python.exe thermal_power.py
..\..\.venv\Scripts\python.exe tolerance_stackup.py
```
