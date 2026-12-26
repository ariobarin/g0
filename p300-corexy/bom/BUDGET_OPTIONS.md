# P300 budget options

Prices read 2026-12-25 and 26. Parts lists: [BOM_BUDGET_300.csv](BOM_BUDGET_300.csv) (Eco), [BOM.csv](BOM.csv) (Pro). Check: [verify_budget_300.py](verify_budget_300.py), 26 of 26 pass.

## Result

**P300-Eco costs $297.78 in parts.** That excludes shipping, tax, items you are assumed to own, and two safety parts I recommend.

| What you count | USD |
|---|---:|
| **Parts to buy (the BOM total)** | **297.78** |
| Plus fuse holders and a bed thermal cut-off, recommended | 320.51 |
| Plus the assumed-owned items, if you own none of them | 385.16 |
| Shipping from 11 shops | not quoted; one parcel alone is about $48 |

So $300 covers the parts, **not the delivered cost**. Expect about $350-$400 delivered if you already own the consumables. That range is my estimate, since only one shop publishes a rate.

There is $0.22 to spare against $298 and $2.22 against $300. One price change breaks it: the SKR Pico is listed at its AliExpress price of $25.55, and at Amazon's $29.99 the total is $302.22.

**The Eco version has no CAD yet.** The existing models are for the Pro. The wheel plates, dual-Z mounts, bed frame and toolhead still have to be drawn before anyone orders parts.

## The three tiers

| | Tier 1: P300-Eco | Tier 2: P300-Donor | Tier 3: P300-Pro |
|---|---|---|---|
| **Parts cost** | **$297.78** | **$514.15** | **$787.09** as listed, $719.12 at the lowest price seen for each part |
| How | All new parts | Used Ender 3 Max at $90, plus new frame and motion | All new parts |
| Build volume | 300x300x300 | 300x300x300 | 300x300x300 |
| XY motion | V-slot wheels on 2020 | 3x MGN12H rails | 3x MGN12H rails |
| Z motion | 2 TR8x8 screws, 1 motor, synced belt, wheel guides | 3 TR8x2 screws, 1 motor, synced belt, rods | 3 TR8x2 screws, 1 motor, synced belt, rods |
| Bed without power | **Can drop** | Holds | Holds |
| Extruder | Bowden, 1:1 dual gear | Donor's Bowden | Direct drive, 9.5:1 |
| Hotend | V6 type, PTFE-lined: 240 C | Donor's: about 240 C | TZ-V6 60 W: 290 C |
| Acceleration, design target | 4,000 mm/s² | 4,000-4,300 mm/s² | 4,300 mm/s² |
| Bed surface | G10 sheet, clipped | Donor's plate | Magnetic textured PEI |
| Bed levelling | 4 springs + probe mesh | 4 springs + probe mesh | Spacers + probe mesh |
| Homing | Sensorless XY, Klicky Z | Donor switches | Sensorless XY, Klicky Z |
| PSU | Mean Well LRS-350-24 | Donor's | Mean Well LRS-350-24 |
| TPU | Slow, poor | Slow, poor | Good |
| Main risk | Undrawn parts, wheel wear, price drift | Condition of a used printer | Cost |

Acceleration figures are design targets, not measurements. Wheel preload and a 300 mm-wide gantry set the real limit. Tune with input shaping.

The donor price comes from a single $90 listing. Another I found was $200 plus $172 shipping, so Tier 2 only works with a local pickup.

**My recommendation:** build Eco only if $300 in parts is a hard limit. If you can reach about $790 plus shipping, build the Pro. Its CAD exists, its bed holds without power, and it has direct drive and rails.

## What changed, and why

| Area | Pro | Eco | Reason |
|---|---|---|---|
| Frame | 10 m black T-slot, $60.50 | 10 m silver V-slot, $59.39 | Wheels need V-slot |
| XY guides | 3 rails, $63.67 | Wheels and eccentrics, $9.89 | Biggest saving |
| Z | 3 TR8x2 screws, rods, long bearings, $117.78 | 2 TR8x8 screws, wheels on two uprights, $24.45 | Fewer parts |
| Motors | 5-pack + NEMA14, $58.95 | 4x NEMA17, $35.96 | Extruder motor sits on the frame |
| Toolhead | $92.52 | $22.44 | Bowden |
| Bed | $86.83 | $39.08 | G10 and springs, no insulation |
| Electronics | $220.10 | $82.64 | Assumes signal wire, ferrules and connectors are owned; fuses and cut-off are listed separately |
| Fasteners | $52.98 | $11.75 | Bulk packs, M3 screws assumed owned |

The frame is $17-21 above the $38-42 you suggested. A 6-pack of T-slot at $36.89 covers the 12 outer bars, but the V-slot pieces it lacks bring it back to the same price.

### XY: V-slot wheels, not 8 mm rods

| | 2x 8 mm rod + LM8UU | 2020 V-slot + wheels |
|---|---:|---:|
| Bending stiffness EI | 80 N·m² | 490 N·m² |
| Sag at mid-span, 0.5 kg over 400 mm | 0.081 mm | 0.013 mm |
| Mass of a 400 mm beam | 316 g | about 200 g |
| Extra cost | about $17 per rod kit | $9.89 for all 16 wheels |

The wheels win on stiffness, mass and price. The beam uses a typical catalogue value of 0.70 cm⁴, and the sag figures ignore wheel and bearing flex. The downside is wear: set the preload lightly, park the printer cold, and expect to replace wheels. MGN12 rails bolt onto the same extrusion later.

### Z: two synced screws, not belted Z

One motor turns two TR8x8 screws at X ±183 through an 852 mm closed loop. The bed cannot twist out of sync. **It can drop when power is off:** TR8x8 needs a thread friction above 0.35 to hold, and greased brass gives 0.10 to 0.20. Park the bed at the bottom after each print. TR8x2 screws would fix it for about $9 more, which takes the total to about $306.85, over the cap. The loop path is 851.7 mm, with at least 5.1 teeth engaged on each pulley.

A belt-lifted Z in the KevinAkaSam style would save roughly $13 on screws. It also needs a reduction or brake to stop the bed falling at power-off, which uses up the saving.

### Bed: G10

G10 is $8.77 against $18.57 for the PEI set. The sheet is 304.8 mm, so it just covers 300x300. It needs cleaning and clips, and the clips take a little of the edge. Wear a mask when cutting or sanding it. A 310x310 PEI set was live at $14.29 if you can add $5.52.

### PSU: kept the Mean Well

A generic 24 V supply would save about $8-12. The cheapest live one ($11.99) showed no safety listing I could verify. This part carries mains and runs near 300 W, so I would not economise here.

## Assumed owned, not in the total

| Item | Price if you need it |
|---|---:|
| Ferrules with crimping tool. **Required**, do not substitute tinned wire | 19.99 |
| PETG filament, 1 kg, plus access to a working printer | 14.99 |
| 22 AWG hook-up wire | 7.09 |
| M3 screw assortment | 6.81 |
| C13 mains cord | 6.49 |
| JST-XH connector kit | 5.99 |
| Bed clips | 3.29 |
| **Total** | **64.65** |

Recommended safety parts, also outside the total: fuse holders with fuses ($8.99) and a 115 C manual-reset cut-off ($13.74, eBay, grade B), $22.73 together. Hawco 311-834 is cheaper at GBP 5.06 before tax and UK shipping. A 130 C cut-off is too hot: a stuck, insulated 220 W bed settles near 124 C. Wire it in the control wire with a relay in the bed supply, as in the [wiring guide](../electronics/WIRING_AND_ELECTRONICS.md). The relay costs $15.30 more. If money is tight, skip something else first.

Tools, solder, heat-shrink and a PC to run Klipper are also assumed.

## How reliable the prices are

| Grade | Meaning | USD |
|---|---|---:|
| A | Read on the shop's own page or product feed | 176.10 |
| B | Shown by a search index, not confirmed in a cart | 121.68 |

- **Check every B line before ordering:** SKR Pico, PSU, bed, lead screws, 14 AWG wire, G10.
- The G10 price is the weakest. The next offer found was $18.19, and I could not check for a minimum order.
- **DIYCNCMart supplies 24 of the 38 lines** ($61.08). It ships from Canada and overseas, at about $20 per kg express. The parcel is about 2.4 kg, half of it screws and T-nuts, so buying those locally may be cheaper overall.
- The hotend listing does not state heater wattage or thermistor type. Measure the heater: 14.4 ohm is 40 W.
- The MOSFET module and mains lead are unbranded. Inspect them before use.

## Firmware changes for Eco

In [printer.cfg](../software/firmware/printer.cfg), relative to the Pro:

- `[printer] max_accel: 4000`
- `[extruder]`: delete `gear_ratio`, set `rotation_distance: 33.5` and calibrate, `max_temp: 250`
- `[tmc2209 extruder] run_current: 0.7`
- `[firmware_retraction] retract_length: 4`, and expect `pressure_advance` between 0.3 and 0.8
- `[screws_tilt_adjust]`: four screws, M3 thread
- `[stepper_z] rotation_distance: 8` for the TR8x8 screws (the Pro uses 2), and `z_lead: 8` in [p300.yaml](../software/p300.yaml)

Wiring is the same as in [WIRING_AND_ELECTRONICS.md](../electronics/WIRING_AND_ELECTRONICS.md). The extruder motor is on the frame, so its cable is shorter.
