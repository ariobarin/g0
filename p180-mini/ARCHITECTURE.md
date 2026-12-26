# P180 Mini architecture

Design study, 2026-12-26. The CAD, STLs and parts list exist and pass their own checks (Rev 1.1). Nothing has been built.

**Decision: a cantilevered bed-slinger**, the same layout as the Bambu Lab A1 mini. One 2040 tower, one 2040 arm, MGN12H rails on X, Y and Z, one lead screw.

- Hardware: **$320.94**, before shipping, tax and duty
- Printed parts: **16 unique, 30 pieces**. The 16th is `z_top_cap`, the Z end stop, added after the independent audit
- A1 mini on sale: **$199** until 5 January 2027, $219 before the sale. The P180 Mini does not beat it on price or on claimed speed.

## Trade study

| | **Cantilever bed-slinger (chosen)** | CoreXZ, two towers | Compact 2020 CoreXY |
|---|---|---|---|
| Hardware cost | **$320.94** (itemised) | about $342 (estimate) | about $359 (estimate) |
| Unique printed parts | **16** (listed) | about 20 (estimate) | about 28 (estimate) |
| 2040 or 2020 pieces | 4 | 7 | about 14 |
| Stepper drivers | 4 | 4 | 4 |
| Z holds with power off | Yes, 2 mm lead screw | **No**: the gantry drops without a brake or counterweight | Yes |
| Moving mass that limits acceleration | Bed and print, 1.32 kg in Y | Bed in Y, gantry in Z | Toolhead only: the best of the three |
| Stiffness | One tower: the weakest | Two towers: better in X | Four-post frame: better, but the bed becomes the cantilever |
| Realistic speed | 300 mm/s, 5,000 mm/s² (target) | Similar, set by the bed | Higher, if the frame is well braced |
| Assembly | Shortest | Longer: two towers to square, long belt path | Longest: cube to square, crossed belts, eight idlers |

How the estimates were made: the CoreXZ and CoreXY costs start from the itemised BOM and add or remove parts at the same shop's prices. Treat them as ±$20. The part counts are judgement. I did not model the stiffness of either.

**Why the cantilever wins.** The toolhead pushes along the arm, where the arm is stiffest. The arm only moves in Z, so it can be a heavy 2040. It needs the fewest parts and no crossed belts. CoreXY prints faster, but costs about $40 more and nearly doubles the printed parts, which brings back the complexity this project set out to remove.

### The stiffness claims in the brief

- **"4.1× stiffness, 2.5× frequency" holds only for one beam shortened from 1.6 to 1.** P300 Pro is a four-post CoreXY, so the ratio does not describe P180 against P300.
- **"Above 80 Hz" is not guaranteed.** It depends on the joint at the foot of the tower, which nobody has measured:

| Joint stiffness (assumed) | Z = 0 | Z = 90 | Z = 180 |
|---|---|---|---|
| 10,000 N·m/rad | 196 Hz | 78 Hz | **48 Hz** |
| 20,000 N·m/rad | 269 Hz | 104 Hz | 62 Hz |
| 50,000 N·m/rad | 394 Hz | 142 Hz | 80 Hz |
| Perfectly rigid | 808 Hz | 218 Hz | 109 Hz |

This is a one-mass model of the tower in X. It leaves out carriage play, base flex, twist and the feet, so expect lower real values, especially near Z = 0. The full beam model in [ENGINEERING_ANALYSIS.md](analysis/ENGINEERING_ANALYSIS.md) replaces it: **about 14 Hz at mid-height**. Measure it with an ADXL345 before setting the input shaper.

## Locked specification

| Item | Value |
|---|---|
| Print volume | 180 × 180 × 180 mm |
| Travel | X 204.6, Y 204.6, Z 184.6 mm. `z_top_cap` stops the arm at Z 181.3 |
| Space needed | 473 × 380 × 376 mm, with spool and full bed sweep |
| Frame | 2040, ordered cut: 305, 305, 310 and 200 mm. The X arm and Y beam are the same piece |
| Rails | MGN12: 250 mm X, 250 mm Y, 300 mm Z. Carriages 1, 1 and 2 (70 mm apart) |
| Z drive | TR8×2, 250 mm, one NEMA17. Stays put when friction exceeds 0.088 |
| Cantilever | 218 mm from Z rail to nozzle at X = +90 |
| X and Y drive | Same motor mount and same idler cap on both axes, turned over |
| Toolhead | TZ-V6-2.0 60 W hotend, HGX-Lite geared direct drive, 5015 blower; 0.46 kg |
| Bed | 186 × 186 mm, 24 V, 86 W, embedded magnets, on a 187 mm aluminium tray |
| Build plate | 200 × 200 mm textured PEI on spring steel |
| Probe | TL-Q5MC2-Z inductive, normally closed, on the SKR Pico's own proximity port |
| Electronics | SKR Pico V1.0, LRS-200-24. Load 168 W of 211 W |
| Bed cut-off | Microtemp G4A01117C, one-shot, 5 A at 24 VDC, in series with the 3.7 A bed |
| Bed temperature limit | 90 °C continuous, 100 °C maximum |
| Speed | 300 mm/s, 3,300 mm/s². The 5,000 mm/s² target fails on bed resonance, not on force: belts can give 23 N; the bed needs 6.6 N |

### Where this departs from the brief

- **Bed power is 86 W, not 100 to 120 W.** It is the only wired 24 V bed of this size I found with magnets already in the plate. The model gives about 5 minutes to 60 °C and 12 minutes to 90 °C, with an assumed heat loss.
- **Bed setpoint stops at 100 °C, not 110 °C.** The seller rates the bed for 110 °C, but a 117 °C fuse opens as low as 112 °C and is only rated to hold closed to 102 °C. A hotter bed needs a higher cut-off, which would exceed the 115 °C the seller gives for the magnets.
- **A 45-minute build is not realistic.** There are 132 screws. At 20 seconds each that is 44 minutes before belts, wiring and squaring. I expect 2 to 3 hours for a first build.
- **Omron D2F-01L was not used.** The inductive probe needs no dock, magnets or moving part.
- **It needs a Klipper host.** The $320.94 assumes a PC you already have, as P300 Pro does. A Raspberry Pi Zero 2 W was indexed at $17.25 at PiShop, which makes a standalone printer **$338.19** plus a microSD card.

## Musk's 5 steps

1. **Question every requirement.** The 300 mm bed is gone, and most of the cost and heat goes with it. A small bed moves cheaply, so it does not need to stay still.
2. **Delete parts.** See the table.
3. **Simplify.** One motor type for three axes, one mount for X and Y, one idler cap for both, one 305 mm cut for two members, M3 and M5 only.
4. **Speed up the build.** Everything arrives cut to length. No milling, sawing or bed soldering.
5. **Automate last.** Auto mesh, sensorless X and Y homing and input shaping are firmware only.

| Deleted | P300 Pro | P180 Mini | Why it can go |
|---|---|---|---|
| Bed relay and control loop | 40 A relay, diode, disc | none | Bed current fell from 9.2 A to 3.6 A, so a fuse with a DC rating carries it directly |
| Bed MOSFET | 25 A module | none | SKR Pico output is rated 10 A |
| Lead screws | 3, with 6 × 608ZZ and a closed belt | 1, none, none | One Z motor under the screw |
| Z guide rods | 8 mm rods, 3 × LM8LUU | none | Two carriages on one rail |
| Printed extruder gearbox | 2 trapped-part faults found in audit | bought assembled | Nothing to insert or mesh |
| Klicky-style probe | switch, magnets, dock, M2 screws | one sensor | |
| Bed magnet sheet and bed soldering | yes | none | Magnets and leads are factory-fitted |
| Screws into the PSU case | M4, at the depth limit | none | Printed cradle |
| Smooth idlers | 2 | none | Belt teeth face both idlers |
| 24 V blade fuses | 2 | none | The PSU limits itself to about 12 A, and a 10 A blade fuse would not trip on a partial short either |
| Purchased screw families | M2, M2.5, M3, M4, M5 | M3, M5 | |

Added back: a two-screw tower corner bracket, a second Z carriage ($5.89) and the thermal cut-off. Each one carries load or stops a fire.

## Against the A1 mini and P300 Pro

| | P180 Mini | Bambu Lab A1 mini | P300 Pro |
|---|---|---|---|
| Print volume | 180³ mm | 180³ mm | 300 × 300 mm class |
| Price | $320.94 in parts; $338.19 with a Pi | **$199 sale, $219 before** | $787.09 in parts |
| Layout | Cantilever bed-slinger | Cantilever bed-slinger | CoreXY, three-point Z |
| Speed and acceleration | 300 mm/s, 3,300 mm/s² (calculated) | **500 mm/s, 10,000 mm/s² (claimed)** | 300 mm/s, 4,300 mm/s² (firmware limit) |
| Bed maximum | 100 °C | 80 °C | 110 °C class |
| Hotend maximum | 285 °C (firmware limit) | 300 °C | not compared |
| Printed parts, unique | **16** | none | 57 |
| Modelled pieces | 367 | not published | 506 |
| Assembly | 2 to 3 h (estimate) | Mostly pre-assembled | Much longer |
| Firmware | Klipper, open | Closed | Klipper, open |
| Multi-colour, app, support | None | AMS lite option, app, warranty | None |

**Buy the A1 mini if you want a printer.** Build the P180 Mini for a hotter bed, open firmware, standard parts you can replace one at a time, or the build itself.

## Assembly order

Checked for trapped parts in CAD (`cad/verify_p180.py`, insertion paths). The [assembly manual](docs/ASSEMBLY_MANUAL.md) has the details.

1. Bolt spine to Y beam (four corner brackets), then tower to spine (back plate, one bracket). Square them.
2. Fit the three rails, then the carriages.
3. Bolt the arm to `z_bracket` **on the bench**, then bolt both to the Z carriages. The other way round, the tower blocks two of the four arm screws.
4. Fit the Z motor, coupler and nut. Drop the lead screw in **from above**. Its top end stays free. Then fit `z_top_cap`.
5. Fit pulleys to motors on the bench; each pulley passes through the 22.5 mm hole in the mount.
6. Bolt `y_belt_spacer` and the tray to the Y carriage **before** the bed: the bed covers those screws.
7. Loop both belts, slide each idler cap outward to tension, tighten.
8. Toolhead, bed, PSU cradles, mains cover, board, wiring.

## Mains safety (US 115 V)

- `mains_cover` encloses the PSU terminals and the back of the inlet, with a wall between pin 3 (earth) and pin 4 (24 V). It needs a tool to open. Print it in a V-0 filament.
- Mains L, N and earth use only the inlet's factory leads, with crimped forks at the PSU.
- PSU earth goes to the Y beam, then the spine, then the tower: five M5×6 screws with rings and lock washers. **Scrape the anodising to bare metal at each one**, then measure under 0.1 Ω from the plug's earth pin to all three.
- The bed, arm and toolhead carry 24 V only and are not earthed.
- Replace the inlet's fuse with T5A. Set the PSU to 115 V before first power.
- The inlet shows no approval mark. If you are not used to mains wiring, use a sealed 24 V supply instead. The one I found, Mean Well GST220A24-R7B, costs $61 to $72.

## Before anyone prints or orders

1. **Ask DIYCNCMart to confirm 170 × 170 mm holes on the Series B 235 tray.** The drawing shows them for Series A.
2. Measure the HGX-Lite mounting holes. No seller publishes them, and `toolhead_plate` depends on them.
3. Measure the bed thickness (5 mm assumed) and the 4010, 5015 and probe bodies.
4. Check the cut-off's position on the bed with a thermocouple before trusting 100 °C. The aluminium tray may keep the fuse cooler than the plate, so it would open late.
5. The Z motor carries about 14 N along its shaft; 10 N is a typical limit for this size. Watch for bearing wear, or add a thrust bearing.
6. Model the tower joint properly, then build it first and measure it.

## Files and sources

- [cad/params.py](cad/params.py): geometry, 39 of 39 checks pass
- [bom/BOM.csv](bom/BOM.csv), [bom/BOM_REPORT.md](bom/BOM_REPORT.md), [bom/component_specs.json](bom/component_specs.json)
- [bom/verify_bom.py](bom/verify_bom.py): 65 of 65 checks pass
- A1 mini: [Bambu Lab specification sheet](https://store.bblcdn.com/6cddc28fcb5a4a34975cfc7a23c83491.pdf), [December 2026 sale prices](https://filamentfeed.com/article/bambu-lab-year-end-sale-199-printers-winter-deals-december-2026) (search index, not read live)
- Cut-off: [Microtemp bulletin](https://www.sos.sk/a_info/resource/h/Microtemp_thermal_fuse_bulletin_091613.pdf). Pi price: [PiShop](https://www.pishop.us/product/raspberry-pi-zero-2-w/). P300 Pro figures come from its own BOM and verification files.
