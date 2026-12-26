# P180 Mini parts list

**Hardware total: $320.94** for 53 lines from 9 vendors, on 2026-12-26. **That is $0.94 over the $320 limit.** The design was $319.86. The independent audit then asked for one more pack of M5×8 screws ($0.39) and a pack of M3 washers ($0.69), and both prevent joints that feel tight but are loose.

Not in the total: shipping, sales tax, import duty, filament, tools and a Klipper host. DIYCNCMart ships from Canada and TriangleLab from overseas, so shipping and duty could be significant. I did not get quotes.

| Category | USD |
|---|---|
| Electronics | 106.28 |
| Motion | 83.85 |
| Toolhead | 55.84 |
| Bed | 47.72 |
| Frame | 14.12 |
| Fasteners | 13.13 |
| **Total** | **320.94** |

| Vendor | USD |
|---|---|
| DIYCNCMart | 190.49 |
| TriangleLab | 55.64 |
| Amazon, two sellers | 48.38 |
| Zoro | 8.44 |
| Walmart | 8.09 |
| Monoprice | 3.82 |
| DFH | 2.49 |
| Newark | 2.03 |
| DigiKey | 1.56 |

## How sure the prices are

- **Grade A, 45 lines:** read on the vendor's own page or product feed.
- **Grade B, 8 lines, $72.32:** read in a search index. Check these before ordering.
- **Flash sales:** the hotend ($27.00, list $35.99) and the bed ($28.64, list $36.71) are sale prices. At list price the total is **$338.00**.
- **SKR Pico:** $29.99 on Amazon in the index, $39.85 at BIQU. The BIQU price adds $9.86.

| Build | USD |
|---|---|
| As listed, run from a PC you own | **320.94** |
| Plus Raspberry Pi Zero 2 W ($17.25, grade B), without a microSD card | 338.19 |
| List prices for hotend and bed, BIQU price for the board, plus the Pi | 365.11 |

## Consumables you are assumed to own

| Item | Note |
|---|---|
| Ferrule kit with crimper | $19.99 if you need one (grade B) |
| Crimpers for JST and insulated terminals | Not priced |
| Filament: PETG, ASA, a little TPU, V-0 PETG for the mains cover | Not priced. About 700 cm³ if printed solid |
| Polyimide tape, zip ties, NLGI #2 lithium grease | Not priced. No PTFE grease on the lead screw |
| Four Ø6 × 3 mm magnets | Optional. One M3 screw holds the cowl without them |

## Cut list

Order all of it cut to length. Nothing is sawn, milled or ground at home.

| Stock | Pieces | Total |
|---|---|---|
| 2040, 6 mm slot | 305 (X arm), 305 (Y beam), 310 (tower), 200 (spine) | 1,120 mm |
| MGN12 rail | 250 (X), 250 (Y), 300 (Z) | 800 mm |
| TR8×2 lead screw | 250 | 250 mm |
| GT2 belt | two of about 690 | 1,380 of 2,000 mm |

## Fastener schedule

"Past" is the screw length beyond the clamped parts.

| Joint | Screw | Qty | Past (mm) | Limit (mm) |
|---|---|---|---|---|
| MGN12H carriages, Z and X | M3×8 | 12 | 3.0 | 3.3 |
| MGN12H carriage, Y, through **M3 washer**, tray and spacer | M3×12 | 4 | 2.5, at worst 3.15 | 3.3; the thread ends at 3.5 |
| NEMA17 motors | M3×8 | 12 | 4.0 | 4.3 |
| PSU case | none | 0 | **0.0** | 2.8 |
| Rails to 2040 | M3×8 | 16 | 4.5 | 5.5 |
| Brackets and mounts to 2040 | M5×8 | 34 | 4.0 | 5.5 |
| Corner brackets, instead of their own 10 mm screws | M5×8 | 10 | 4.0 | 5.5 |
| `z_top_cap`, the Z end stop | M5×8 | 3 | 4.0 | 5.5 |
| `z_bracket` to arm | M5×12 | 4 | 3.5 | 5.5 |
| Feet to 2040 | **M5×8** | 3 | 4.0 | 5.5 |
| Earth bonds | M5×6 | 5 | 3.9 | 5.5 |

T-slots are 6.0 mm deep, so no screw reaches the slot floor. Nuts, inserts and the remaining 29 screws are in `component_specs.json` under `screw_joints`. In all: 132 screws, M3 and M5 only.

The five corner-bracket sets bring M5 screws that the listing gives as 10 mm. Through a 4 mm bracket they would go 6.0 mm into a 6.0 mm slot, with no clearance. **Keep their T-nuts and use our M5×8.** Washers do not fit: the screw heads in the corner sit 0.05 mm apart.

## Check before ordering

1. **Y tray:** ask for confirmation of 170 × 170 mm corner holes on Series B 235.
2. **2040:** ask how the shop bills and tolerances custom cuts.
3. **Lead screw and nut:** 2 mm **lead**. The common 8 mm lead lets the arm fall when power is off.
4. **Motors:** ask for XH2.54 cables in the order note.
5. **Probe:** sold as Omron at $2.59, far below the genuine price. Treat it as a compatible part.
6. **Cut-off:** buy a spare if you can. It works once, and a hot crimp can trip it.
7. **PEI sheet:** the page gives no temperature rating. TriangleLab sells an exact-fit sheet for this bed at $19.44.

## Checks

`python bom/verify_bom.py` passes 65 of 65: arithmetic, budget, evidence grades, every screw depth, stock against use, cut lists, bed and PSU current, cut-off rating, wire lengths, printed-part count, and all 39 geometry checks in `cad/params.py`.

It does not check live prices, stock, or whether the real parts match the listed sizes. Sizes marked "nominal" or "listing" in `component_specs.json` must be measured on arrival.
