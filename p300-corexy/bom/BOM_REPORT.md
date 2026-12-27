# P300 CoreXY: procurement report, Rev 3.2

> **G0-300 build hold. Keep the machine unpowered.** The heater fault analysis, mains protection and mechanical fit checks still have open findings. See the [build review](../docs/BUILD_REVIEW.md) before buying, printing or assembling. Published v1.0 files predate this revision.

Prices captured 2026-12-25 and 26. Data: [BOM.csv](BOM.csv), [component_specs.json](component_specs.json). Check: [verify_bom.py](verify_bom.py).

## Result: Pro costs $787.09, Eco costs $301.42

| | Total (USD) |
|---|---|
| **P300-Pro, as listed in BOM.csv** | **$787.09** |
| Same parts at the lowest price seen anywhere, including teaser prices | $719.12 |
| Pro built around a used Ender 3 Max seen at $90 | $514.15 |
| **P300-Eco, a simpler design: [BOM_BUDGET_300.csv](BOM_BUDGET_300.csv)** | **$301.42** |
| Cap | $300.00 |

**The Pro does not fit the $300 cap; it is $487.09 over.** Eco also exceeds it, before safety provisions, and has no CAD. See [BUDGET_OPTIONS.md](BUDGET_OPTIONS.md).

`verify_bom.py` passes 46 of 46 checks. The Pro total is printed as information; the check is that a build within the cap exists.

### What Rev 3.2 changed: $26.26 more

| Line | Change | USD |
|---|---|---:|
| ELE-19 | **New: T10A 250 V slow-blow glass fuses, 5x20 mm, 5-pack.** The inlet comes without a fuse. One is fitted, four are spare | +9.89 |
| TH-08 | New: ECAS04 PTFE fitting for the top of the extruder, pack of 4 | +7.99 |
| TH-09 | New: compression spring for the extruder tension screw, 10 pcs | +3.61 |
| FAS-31 | New: M2.5 washers for the hotend screws, 100 pcs | +2.74 |
| FAS-30 | New: M2.5x6 button-head screws for the hotend. The CAD used to draw M3x8, which does not fit its M2.5 threads | +1.64 |
| FAS-01 | One more pack of M5 T-nuts, for the bed relay mount | +0.39 |

The other new fixings come from packs that were already on the list: M5x8, M5x10 and a nyloc nut for the bed relay, and an M3x16 with an M3 washer for the extruder tension screw. The 24 V feed of the board now uses the 14 AWG red and black wire of ELE-04.

### What Rev 3.1 changed: $29.81 more

| Line | Change | USD |
|---|---|---:|
| BED-06 | New magnetic base rated 120 °C. The PEI listing states no temperature for its magnet, and standard sheets are often rated 80 °C | +18.99 |
| ELE-18 | New bed relay, two-pack with sockets. It opens the bed supply when the 115 °C cut-off trips. **This is an addition to the change request:** a cut-off in the control wire alone cannot stop a shorted MOSFET | +15.30 |
| ELE-05 | Fine-strand silicone 22 AWG wire replaces hook-up wire | -7.56 |
| ELE-08, ELE-17 | Estimates replaced by listings | +12.67 |
| XY-06 | Estimate replaced by a listing for 20 shims of 0.5 mm; three make one 1.5 mm spacer | +3.29 |
| XY-04, XY-07 | Six toothed and two smooth idlers at $0.79 each, from a cheaper shop, instead of eight toothed | -12.49 |
| TH-05 | D2F-01L probe switch replaces the D2F-5L | -1.67 |
| FAS lines | Washer and M2.5 screw listings, relay screw | +1.28 |

### Why the Pro rose by $122.89 since Rev 2

| Category | Rev 1 | Rev 2 | Rev 3.0 | Rev 3.1 | Rev 3.2 | Reason for the 3.0 step |
|---|---|---|---|---|---|---|
| Frame | 60.50 | 60.50 | 60.50 | 60.50 | 60.50 | The 359 mm beam comes from the same sticks |
| XY motion | | 88.12 | 106.63 | 97.43 | 97.43 | A stock 350 mm X rail, so nothing is ground; idler spacers |
| Z axis | 85.75 | 103.83 | 117.78 | 117.78 | 117.78 | 8 x 12 x 0.5 mm shims for the stacked 608ZZ bearings |
| Motors | | 58.95 | 58.95 | 58.95 | 58.95 | |
| Toolhead | | 76.10 | 82.59 | 80.92 | 92.52 | A third 3010 fan: two now cool the motor drivers |
| Bed | 57.57 | 58.76 | 67.84 | 86.83 | 86.83 | Wafer-head M3x25 screws, so the plate is not machined |
| Electronics | 110.76 | 186.76 | 189.80 | 210.21 | 220.10 | 115 C cut-off and its thermal pad |
| Fasteners | 47.11 | 31.18 | 46.93 | 48.21 | 52.98 | Every screw length bought by name; M5x6 and serrated washers for the earth bonds |

Totals exclude shipping, sales tax, import duty (unless noted), a mains cord, a crimp tool, and filament (~2.1 kg ASA/ABS, 100 g TPU, and 140 g UL 94 V-0 filament, ~$65 to $100). Orders spread over more than 20 sellers add shipping.

## How reliable the prices are

| Grade | Meaning | Lines |
|---|---|---|
| A | Read on the vendor's own page | 37 lines, $182.69 |
| B | Shown by a search index for that listing, not a cart price | 47 lines, $604.40 |
| E | Estimate, no usable US quote | **0 lines** |

The five estimates of Rev 3.0 now have a real listing each, all grade B:

| Line | Listing | USD |
|---|---|---:|
| XY-06, 1.5 mm idler spacers | uxcell 5x8x0.5 mm shims, 20-pack. Three shims make one spacer | 6.29 |
| ELE-08, 115 °C cut-off | eBay 226025325773 | 13.74 |
| ELE-17, thermal pad | uxcell pad at Newegg. The listing gives "50~200" without a unit | 8.76 |
| FAS-25, M4 washers | Zoro G5325817, 50-pack | 2.29 |
| FAS-26, M2.5x5 screws | Zoro G5333483 | 2.99 |

I could not open these pages myself, so none is grade A. The 40 A rating of the relay comes from a listing title. A branded alternative is the TE V23074-A1002-A403.

Amazon, eBay, AliExpress, BIQU and most small shops refused automated page reads. **Check every B line in a cart before ordering.** AliExpress "new shopper" and "from" prices often belong to a different variant.

## Decision needed

1. **Build the Pro for $787.09 plus shipping.** Keeps the full specification, and its CAD exists.
2. **Use a donor printer, about $514.** A used Ender 3 Max supplies motors, bed, board, PSU, hotend and wiring. You lose direct drive, sensorless homing and the TZ-V6. This rests on one $90 used listing, and a donor's condition is a gamble.
3. **Eco is a $301.42 concept subtotal before safety provisions.** It uses wheels, a Bowden extruder and TR8x8 screws, which do not hold the bed without power.

For comparison, the search also showed the assembled Sovol SV08 from about $549 (search-index figure, not checked on a vendor page).

## Category subtotals

| Category | USD |
|---|---|
| Electronics | 220.10 |
| Z axis | 117.78 |
| XY motion | 97.43 |
| Bed | 86.83 |
| Toolhead | 92.52 |
| Frame | 60.50 |
| Motors | 58.95 |
| Fasteners | 52.98 |
| **Total** | **787.09** |

## Vendor breakdown

| Vendor | USD | Items |
|---|---|---|
| DIYCNCMart | 147.12 | Rails, idlers, lead screws and nuts, Z belt, MOSFET, mains wire, most screws |
| Walmart (all sellers) | 119.10 | Extrusion, bed spacers, JST kit, ferrules, fuses, idler shims |
| AliExpress (all sellers) | 73.70 | Bed, PEI sheet, hotend, inserts, fan screws |
| eBay | 109.18 | Pulleys, LM8LUU, open belt, shims, bed screws, cut-off, relay, mains fuse, extruder spring |
| Amazon (all sellers) | 73.36 | SKR Pico, silicone wire, Z rods, M3 T-nuts |
| TwoTrees | 39.00 | NEMA 17 5-pack |
| DigiKey | 32.84 | PSU, probe switch |
| Zoro | 28.15 | Ring and fork terminals, washers, M2.5 screws |
| 3D Printing USA | 24.96 | Magnetic base, lock collars |
| Others | 139.68 | See BOM.csv |

VXB is only competitive here on 608ZZ bearings. Its live prices for LM8LUU ($45.95 for 4) and F695ZZ ($39.99 for 10) are several times the marketplace price.

## Key dimensions

Origin is the frame centre, with Z=0 at the underside of the bottom extrusions.

| Item | Value |
|---|---|
| Frame, outer | **460 x 480 x 440 mm** (X x Y x Z), excluding feet and toolhead |
| Frame, inner | 420 x 440 x 400 mm |
| Bed centre | X 0, Y -27 |
| Nozzle plane | Z 427 |
| Lead screws (X, Y) | (-183, -160), (183, -160), (0, 160) |
| Z rods (X, Y) | (-183, -125), (183, -125), (-35, 160) |
| Z motor (X, Y) | (184, 189.1), slotted +/-5 mm in Y |
| Z belt | **1310 mm closed loop, 655T** |

### Why these differ from the brief

- **Height is 440 mm, not 500 mm.** With 400 mm screws and rods, a taller frame puts the nozzle plane out of the bed's reach.
- **Depth is 480 mm, not 460 mm.** At 460 mm the X beam reaches the A/B motor pulleys when homing.
- **The Z loop is 1310 mm, not 1220 mm.** A 1220 mm loop fits, but leaves just under 4 teeth engaged on the motor pulley. Moving the motor to the rear-right corner gives 5.5.
- **Eight XY idlers, not six.** A stacked CoreXY needs four per belt.
- **No separate Z tensioner.** The motor slot does that job.
- **The extruder motor must have a 10T pinion.** The cheaper 8T motors do not fit HGX-Lite gears.
- **The bed must be 220 W, not 250 W.** 250 W draws 10.4 A, above the 10 A bed-output figure reported for the SKR Pico.

### Clearances

| Check | Margin |
|---|---|
| X / Y rail travel | 304.6 / 354.6 mm available for 300 mm |
| Nozzle over Z rod clamps | 7.0 mm |
| X beam to A/B pulleys at Y home | 7 mm |
| Z bearing to upper clamp | 9.3 mm |
| Bed frame over PSU, bed fully down | 16.2 mm |
| Bed edge to Z stations | 17 mm |

The two 7 mm margins depend on printed-part design, so the CAD must respect the toolhead envelope in the JSON.

## Extrusion cut list

**Every bar is a square saw cut. Nothing is milled, notched or ground.** The X rail is bought at 350 mm.

Stock is ten 1000 mm sticks. The plan allows a 3 mm kerf per cut and 5 mm per stick for squaring. It uses 6,849 mm across 8 sticks and leaves 2 whole sticks spare.

| Part | Length (mm) | Qty |
|---|---|---|
| Vertical | 440 | 4 |
| Horizontal, X | 420 | 4 |
| Horizontal, Y | 440 | 4 |
| Base crossmember | 460 | 1 |
| X beam | 359 (+0, -0.5) | 1 |
| Bed front bar | 350 | 1 |
| Bed rear bar | 260 | 1 |
| Bed spine | 220 | 1 |

| Stick | Cuts (mm) |
|---|---|
| 1 | 460 + 440 |
| 2, 3, 4 | 440 + 440 |
| 5 | 440 + 420 |
| 6 | 420 + 420 |
| 7 | 420 + 359 |
| 8 | 350 + 260 + 220 |

The base crossmember sits on top of the bottom Y rails so that it clears the Z belt.

## Fastener schedule

Counted from the CAD model. The full schedule, with every screw length, is under `fasteners` in [component_specs.json](component_specs.json).

| Use | Fastener | Qty | Bought |
|---|---|---|---|
| Frame corners 48, Z mounts 12, bed frame and yokes 10, A/B motor mounts 8, bed relay mount 2, all other joints 47 | M5x8 (76) or M5x10 (51) + T-nut | 127 | 138 pairs |
| Earth bonds on bare metal | M5x6 + serrated washer + T-nut | 22 | 22 T-nuts, 40 screws |
| Tab of the bed relay | M5x10 + nyloc | 1 | from the packs above |
| Idler shafts | M5x40 + nyloc | 6 | 10 |
| Front belt tensioners | M5x18 + nyloc | 2 | 20 |
| Linear rails | M3x8 + M3 T-nut | 24 | 25 T-nuts |
| Carriages 12, Z motor 4, part duct 2, IEC mount 4, gearbox plate 1 | M3x8 socket head | 23 | 60 with the rails |
| A/B motors 8, board fan bracket 4, rear extruder screws 2 | M3x8 button head | 14 | 20 |
| Hotend | M2.5x6 button head + 0.5 mm washer | 2 | 20 screws, 100 washers |
| Front extruder screws | M3x45 socket head | 2 | 10 |
| Extruder tension screw | M3x16 socket head + M3 washer + spring | 1 | 20 |
| Floating Z nuts | M3x20 button head + nyloc | 12 | 20 |
| Bed yoke caps 12, front upper clamps 2, blower 2 | M3x20 socket head | 16 | 20 |
| Bed plate | M3x25 wafer head, 0.9 mm high at most | 4 | 50 |
| XY joints | 4 x 10 mm dowel | 4 | 10 |
| Printed parts | M3 heat-set insert | 46 | 100 |

**11 of the 160 M5 T-nuts are spare.** Only 4 of the 80 M5x8 screws are.

**Use plain socket-head M5 screws** (8.5 mm head, 5 mm tall). Flanged 11.8 mm heads do not fit the 9.2 mm counterbores.

## Where money was already saved

- The NEMA 17 5-pack ($39.00) costs less than any 3-pack found, and leaves two spares.
- Sensorless X/Y homing and a $1.44 probe switch replace endstops and a commercial probe.
- One Z motor drives three screws, so the board's four drivers are enough.
- Printed corner brackets and extruder housing replace bought ones.
- Plain brass nuts replace anti-backlash nuts, since the bed's weight takes up the play.

## Risks to check

- **Order TR8x2, not TR8x8.** They look alike. TR8x2 has one thread start and moves 2 mm per turn. It holds the bed without power; TR8x8 does not.
- **The bed MOSFET module and mains wire are unbranded.** The module runs at 9.17 A of 25 A. Inspect both before use.
- **Bed screw heads.** The listing for the wafer-head M3x25 screws gives a 6 mm head but no height. They must be 0.9 mm high or less to stay under the PEI sheet. Measure one before fitting.
- **Bed cut-off hold.** Require documented 24 V DC inductive switching capacity, measured thermal coupling and an independently validated means of interrupting each heater.
- **Magnetic base.** Fit only one rated 110-120 °C or more.
- **Hotend screws.** One seller's page gives M2.5 threads, 3.5 mm deep. The CAD and the parts list now follow it: M2.5x6 with a 0.5 mm washer goes 2.9 mm in. Measure your hotend before you print `toolhead_backplate`.
- **Extruder kit.** The gearbox follows the vendor drawing and published CAD of the same kit, not a measured one. Do the caliper check in the [assembly manual](../docs/ASSEMBLY_MANUAL.md#caliper-qc-gate) before you print it.
- **PTFE fitting.** The ECAS04 listing asks for an 8.3 mm hole. Fittings from other sellers can differ, so measure yours before you print `toolhead_extruder_body`.
- **Selector hold.** Isolate the unit. Have a qualified person match the selector to the actual supply and PSU input ranges.
- **Nominal dimensions.** JSON entries tagged `nominal` are typical sizes. Measure those parts before printing mounts.

## Optional upgrades, not in the total

| Upgrade | Note |
|---|---|
| Raspberry Pi Zero 2 W | About $15 per the brief; not checked. Without it, Klipper needs a PC connected over USB |
| ADXL345 accelerometer | Input shaping; not priced |
| Enclosure panels | Needed for reliable ABS/ASA; not priced |

## Main sources

- Dimensions: [Mean Well LRS-350 datasheet](https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF), [BTT SKR Pico drawings](https://github.com/bigtreetech/SKR-Pico), [Hiwin MGN catalogue](https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf), [HTA3D TZ-V6 2.0](https://www.hta3d.com/en/tz-v6-2-0-hotend-for-1-75mm-filament)
- Belt lengths: [DIYCNCMart 2GT closed loop](https://diycncmart.com/product/2gt-6mm-timing-belt-closed-loop/)
- HGX-Lite ratio and pinion: [HOCENWAY manual](https://manuals.plus/asin/B0CRRKB3TC), [Bondtech LGX Lite](https://www.bondtech.se/product/lgx-lite-large-gears-extruder/?v=0b3b97fa6688)
- SKR Pico bed output: [honeybadger.software](https://honeybadger.software/3d-printing/skr-pico/) (third party)
- Prices: the URL on each BOM.csv line
