# P300 CoreXY: fastener, bearing, thread-depth and tool-access audit

Audited 2026-12-25 against `cad/*.py`, `bom/BOM.csv`, `bom/component_specs.json`, `docs/ASSEMBLY_MANUAL.md` and `electronics/WIRING_AND_ELECTRONICS.md`. No project file was changed.

## Verdict

**Do not order or assemble yet.** There are 5 P0 and 22 P1 findings. The P0s are cheap to fix: screw lengths, washers, one nut type and six spacers. None needs a new layout.

| Class | Meaning |
|---|---|
| **P0** | Cannot assemble as specified, or damages hardware or defeats a safety function |
| **P1** | A workaround exists, but it should be fixed |
| **VERIFIED OK** | Checked by arithmetic or solid geometry. No change needed |

### P0 findings

| ID | Problem | Numbers | Fix |
|---|---|---|---|
| **P0-1** | PSU screws have no margin to the live-side limit | Tray 5.0 mm, M4×8: enters **3.0 mm** nominal, **3.4 mm** worst case. Datasheet limit 3 mm | M4×8 **with one 0.8 mm M4 washer (Ø9)** under each head: 2.2 mm nominal, 2.7 mm worst case |
| **P0-2** | Earth-bond screws hit the slot floor before they clamp | M5×10 minus ring 0.8 and serrated washer 0.6 leaves **8.6 mm** in a **6.0 mm** slot | **M5×6** at all 22 earth points: 4.6 mm with one ring, 3.8 mm with two. M5×8 with one ring still bottoms, at 6.6 mm |
| **P0-3** | The front tensioner pocket is too narrow for the specified nyloc | Pocket 4.4 mm, DIN 985 M5 nut **5.0 mm** | Plain **DIN 934 M5 nut, 4.0 mm**, with thread-locker. An ISO 4032 nut (4.7 mm) does not fit either |
| **P0-4** | The hotend screw heads hold the extruder off its seat | Recess 2.4 mm, M3 socket head **3.0 mm**: 0.6 mm proud. The extruder body sits directly on top | **M3×8 button head** (1.65 mm) × 2, or deepen the recess to 3.2 mm |
| **P0-5** | Six idler spacers are neither in the BOM nor on the manual's shopping list, and there is no STL | Bore 5, OD 8: **4 × 10.0 mm** and **2 × 1.5 mm** | Buy or turn them. Size them from the real idler height, see [section 3](#corexy-idlers) |

## Method and limits

- I rebuilt the CAD in memory and swapped every modelled M5, M3 and M2.5 screw for true socket-head sizes. The CAD draws low heads: M5 at 2.8 mm, where a real one is 5.0 mm. I then tested all heads for collisions in seven machine poses.
- I ran a straight hex-key corridor out of every modelled screw head, for both the short and the long arm. This covers all 149 modelled screws in the finished machine, cowl on and bed at 200 mm. Unmodelled screws were traced by hand.
- I measured the plastic wall around the insert holes by solid intersection, in steps of 0.1 mm.
- "Protrusion" is the screw length past the plastic. The CAD slot is **6.0 mm** deep. Cheap extrusion varies, so measure yours.
- Mean Well limits were read from the LRS-350 drawing (file dated 2025-09-12): "4-M4 L=3mm" on the bottom, "4-M4 (Both Sides) L=5mm" on the sides. DIN 985 and DIN 934 M5 heights (5 and 4 mm) come from McMaster listings. Screw-head, washer and hex-key sizes are standard catalogue values that I did not look up again.
- The contents of the 631-piece M3 kit (FAS-03) **could not be read**: eBay refused the page. A similar 630-piece kit seems to hold 30 pieces of M3×8 and no M3×6, M3×10 or M3×45.
- Nothing was checked on physical parts.

---

## 1. Fastener reconciliation

### M5

"As specified" follows the CAD and the manual. "Corrected" applies the fixes in this report.

| Item | Where used | As specified | Corrected | In BOM | Status |
|---|---|---:|---:|---:|---|
| M5×6 SHCS | Earth points | 0 | **22** | **0** | **P0-2.** Buy 25 |
| M5×8 SHCS | Brackets 48, cleats 4, tray front 2, board tray 2, PTFE guide 2, spine gusset 3, Z motor mount 3, XY joint top 4 | 68 | 74 | 80 | **VERIFIED OK**, 6 spare |
| M5×10 SHCS | Feet 4, tray rear 2, spool holder 2, lower Z mounts 9, upper clamps 6, bed yokes 7, A/B mounts 8, front idler mounts 6, XY joint bottom 2, dock 2 | 48, plus 22 earth = 70 | 42 | 60 | **VERIFIED OK** once earth uses M5×6. As specified it is 10 short |
| M5×18 SHCS | Belt tensioners | 2 | 2 | 20 | Quantity OK. Length limits travel, see P1-3 |
| M5×40 SHCS | Idler shafts: 4 joint, 2 front | 6 | 6 | 10 | **VERIFIED OK** |
| M5×12 | None | 0 | 0 | 0 | Not needed |
| M5 T-nut | 116 structural, 22 earth | 138 | 138 | 120 | **P1-1.** 18 short |
| M5 nyloc, DIN 985 | Idler shafts 6, tensioners 2 | 8 | 6 | 20 | **VERIFIED OK** for the shafts |
| M5 plain nut, DIN 934, 4.0 mm | Tensioners | 0 | **2** | **0** | **P0-3** |
| M5 serrated star washer | Earth points | 22 | 22 | **0** | **P1-1** |
| M5 ring terminal | 12 jumpers × 2, plus W03 and W04 | 26 | 26 | 50 | **VERIFIED OK** |
| Idler spacer 5×8×10 mm | XY joints | 4 | 4 | **0** | **P0-5** |
| Idler spacer 5×8×1.5 mm | Front idlers | 2 | 2 | **0** | **P0-5** |

The 22 earth points come from the 12-jumper table. They assume two rings share one screw at the foot of each column. Without sharing there are 25.

### M3

| Item | Where used | Required | In BOM | Status |
|---|---|---:|---:|---|
| M3×6 | Klicky mount 2 (button head). Corrected duct 2, gearbox 1 | 2, corrected 5 | Not named | **P1-1** |
| M3×8 SHCS | Rails 24, Y carriages 8, X carriage 4, Z motor 4, IEC mount 4. Unlisted: fan bracket 2, gearbox 1. As specified, also hotend 2 and duct 2 | 51, corrected 46 | Kit, count unknown | **P1-1.** Buy a separate pack of 50 |
| M3×8 BHCS | Hotend | 2 | **0** | **P0-4** |
| M3×10 SHCS | A/B motors 4, lower NEMA 14 ear 1 | 5 | Not named | **P1-1** |
| M3×10 countersunk | Upper NEMA 14 ear | 1 | **0** | **P1-1** |
| M3×12 SHCS | IEC inlet. The manual gives no length | 2 | Kit, "confirm" | OK if in the kit |
| M3×16 | Lever pivot 1. Corrected fan screws 2, button head | 1, corrected 3 | Not named | **P1-1** |
| M3×20 SHCS | Front yoke pinch 4, front upper clamps 2, blower 2 | 8 | Kit, "confirm" | OK if in the kit |
| M3×20 BHCS | Floating Z nuts | 12 | 20 | **VERIFIED OK** |
| M3×25 SHCS | Lower rod clamps 3, rear upper clamp 1, rear yoke pinch 2 | 6 | Not named | The 16 spare BED-05 button heads also fit |
| M3×25 BHCS | Bed plate | 4 | 20 | **VERIFIED OK** |
| M3×30 | None | 0 | Kit, "confirm" | Not needed. Remove from the BOM note |
| M3×45 SHCS | Extruder stack | 4 | **0** | **P1-1** |
| M3×20 thumbscrew and spring | Extruder tension | 1 set | Not listed | **P1-1.** Check the HGX-Lite kit first |
| M3 plain nut, 2.4 mm | Rod clamps 6, IEC inlet 2, upper ear 1 | 9 | Kit | OK. A 4 mm nyloc does **not** fit the 2.7 mm clamp slots |
| M3 nyloc | Floating Z nuts | 12 | 20 | **VERIFIED OK** |
| M3 flat washer, Ø7 | Z nuts 12, blower 2. As specified, also duct 2 | 14, as specified 16 | Kit | OK if in the kit |
| M3 T-nut | Rails 24. Corrected bed corners 4 | 24, corrected 28 | 25 | Rails OK. 3 short if P1-6 is adopted |
| M3×5×4 insert | Backplate 9, extruder 4, tray 4, yokes 6, board tray 2, corner tabs 4 | 29 | 100 | **VERIFIED OK.** `component_specs.json` says 60 |

### Small screws, M4 and collars

| Item | Where used | Required | In BOM | Status |
|---|---|---:|---:|---|
| M2×10 | Klicky switch | 2 | **0** | **P1-1**, also see P1-9 |
| M2.5×6 | SKR Pico posts | 4 | **0** | **P1-1.** Holes are Ø2.1, so use thread-forming screws |
| M2.5×16 self-tapping | Hotend fan | 2 | **0** | Replace with M3×16, see P1-8 |
| M4×8 SHCS | PSU | 2 | **0** | **P1-1** |
| M4 washer, 0.8 mm | PSU | 2 | **0** | **P0-1** |
| M4×6 | None | 0 | 0 | Do not use: only 1.0 mm of thread |
| MOSFET standoffs and screws | Bed MOSFET module | Undefined | **0** | **P1-1.** The CAD has no mount |
| T8 lock collar 8×14×7 | Leadscrews | 3 | 3 | **VERIFIED OK**, no spare |

**Head type.** The BOM buys socket heads for every M5 screw. They fit all Ø9.2 counterbores and hit nothing in the seven poses. Bracket heads stand 2 mm proud on the outside, which is only cosmetic.

---

## 2. Thread engagement and bottoming

### Purchased parts with blind threads

| Joint | Stack | Enters | Limit | Status |
|---|---|---:|---:|---|
| XY joint to Y carriage, 8 × M3×8 | 5.0 mm plastic, no washer | **3.0 mm** | 3.5 mm | **VERIFIED OK** |
| Backplate to X carriage, 4 × M3×8 | 5.0 mm plastic, no washer | **3.0 mm** | 3.5 mm | **VERIFIED OK** |
| Motors A and B, 4 × M3×10 | 6.0 mm plastic in the 8.6 mm plate | **4.0 mm** | 4.5 mm | **VERIFIED OK** |
| Z motor, 4 × M3×8 | 4.0 mm plastic in the 6 mm plate | **4.0 mm** | 4.5 mm | **VERIFIED OK** |
| PSU bottom, 2 × M4×8 | 5.0 mm deck, no washer | **3.0 mm** | 3.0 mm | **P0-1** |
| PSU side holes | Not used | - | 5.0 mm | **VERIFIED OK** |
| Hotend top, 2 × M3×8 | 2.6 mm plastic | **5.4 mm** | Unknown. CAD assumes 6 mm | **P1-7** |

> **Carriage warning.** An M3×10 here enters 5.0 mm. That is 1.5 mm past the thread and into the ball path. Keep the M3×10 motor screws in a separate bag, and test each carriage hole with a screw by hand first.

### M5 into the 6.0 mm slot

| Plastic under head | Screw | Protrusion | Joints | Status |
|---:|---|---:|---|---|
| 4.0 mm | M5×8 | 4.0 mm | Brackets, cleats, tray front, board tray, gusset, Z motor mount, PTFE guide | **VERIFIED OK** |
| 5.0 mm | M5×10 | 5.0 mm | Lower mounts, upper clamps, yokes, A/B mounts (3 of 4), tray rear, dock | **VERIFIED OK** |
| 5.5-6.0 mm | M5×10 | 4.0-4.5 mm | Spool holder, A/B side screw, XY joint bottom | **VERIFIED OK** |
| **4.0 mm** | **M5×10** | **6.0 mm** | Front idler mounts, 6 screws | **P1-2** |
| **5.0 mm** | **M5×8** | **3.0 mm** | XY joint top, 4 screws | **P1-4** |
| **4.5 mm TPU** | **M5×10** | **5.5 mm**, more as TPU squashes | Feet, 4 screws | **P1-5** |
| 1.4 mm ring and washer | M5×10 | 8.6 mm | Earth points | **P0-2** |

### Other blind or nutted joints

| Joint | Result | Status |
|---|---|---|
| Floating Z nuts, M3×20 BHCS | Stack 18.4 mm front, 19.0 mm rear with washer and nyloc. 1.0 mm or more past the nut | **VERIFIED OK** |
| Front yoke pinch, M3×20 | 2.75 mm of the 4 mm insert engaged | **VERIFIED OK** |
| Rear yoke pinch, M3×25 | Full 4 mm engaged | **VERIFIED OK** |
| Lower rod clamps, M3×25 | Nut fully engaged. M3×20 would not reach it | **VERIFIED OK** |
| Front upper clamps, M3×20 | Nut full, 0.1 mm past it | **VERIFIED OK**, tight |
| Rear upper clamp, M3×25 | Nut fully engaged | **VERIFIED OK** |
| Extruder stack, M3×45 | 41.7 mm of plastic, 3.3 mm in the insert | **VERIFIED OK** |
| Blower, M3×20 with 0.5 mm washer | 0.3 mm short of the hole bottom. **Without the washer it bottoms by 0.2 mm** | **VERIFIED OK** with washer |
| IEC mount to tray, M3×8 | 4.0 mm plastic, 4.0 mm in the insert | **VERIFIED OK** |
| Lower NEMA 14 ear, M3×10 | 4.4 mm into a 4.6 mm hole. M3×12 bottoms | **VERIFIED OK** |
| Bed plate, M3×25 | Tip 7.7 mm below the bar top. The drilled hole is 8.5 mm deep | **VERIFIED OK** |

### Walls around the Ø4.4 mm insert holes

Target: 1.6 mm or more, equal to a boss of Ø7.6 mm.

| Insert | Wall (mm) | Status |
|---|---:|---|
| Both yokes, 6 | ≥ 3.5 | **VERIFIED OK** |
| Extruder tension screw | ≥ 3.5 | **VERIFIED OK** |
| Electronics tray, 4; backplate duct, 2 | 2.8 | **VERIFIED OK** |
| Board fan bosses, 2; extruder blower; lower motor ear | 2.0 | **VERIFIED OK** |
| Backplate blower | 1.9 | **VERIFIED OK** |
| Backplate extruder (12.6, 7.2) | 1.6 | **VERIFIED OK**, at the limit |
| Backplate extruder (±12.4, -8.6) | **1.4** | **P1-10** |
| Backplate Klicky (±4.2, 14.6) | **1.2** | **P1-10** |
| Backplate extruder (-13.2, 7.2) | **1.1** | **P1-10** |
| Bed corner tabs, 4 | **0.6** | **P1-6** |
| Gearbox (12.6, 499.0) | **0: opens into the 37T gear bay** | **P1-11** |

---

## 3. Bearings and kinematics

### 608ZZ and lock collar

| Check | Result | Status |
|---|---|---|
| Collar against the outer race | Collar Ø14. The outer-race shoulder is about Ø19, so it is clear | **VERIFIED OK** |
| Collar on the inner race only | The inner shoulder is about Ø12.1, smaller than the collar. The CAD's 1 mm chamfer leaves a Ø12 face, but the purchased collar may be square-edged and rub the shield | **P1-12** |
| Downward load | The ledge is Ø18 bore, 4 mm thick, and carries the outer race | **VERIFIED OK** |
| Screw lift | 0.5 mm between pulley hub and bearing, then only friction holds the bearing in its Ø22.16 pocket | **P1-13** |
| Collar set screw | A level 1.5 mm key scrapes the mount rim by 0.4 mm. Tilt the key about 3° | **VERIFIED OK** |

### LM8LUU

| Check | Result | Status |
|---|---|---|
| Downward retention | Ø11.5 lip under the Ø15 shell | **VERIFIED OK** |
| Upward retention | No lip. Two M3 screws at 0.5 N·m give about 830 N each, against a few newtons of drag | **VERIFIED OK**. Confirm the bearing cannot be pushed out by hand |
| Crushing | About 4.7 MPa on the steel shell, which shrinks it by about 2 µm | **VERIFIED OK** |
| Clamp closure | Needs about 0.5 mm of the 2 mm slit | **VERIFIED OK** |
| Floating nut | ±0.75 mm is available. The project's worst case after alignment is 1.05 mm, and its 3σ case 0.48 mm | **VERIFIED OK**, with the manual's slide test |

### CoreXY idlers

| Check | Result | Status |
|---|---|---|
| Double shear, joints | 10 mm plastic below, 7 mm above | **VERIFIED OK** |
| Double shear, front blocks | 9.2 mm below, 10 mm above | **VERIFIED OK** |
| Flange clearance | 0.55 mm or more axially. 0.6 mm radially in the joints. Ø8 printed bosses touch only the inner race | **VERIFIED OK** |
| Shaft nuts, joints | Nyloc fully engaged, 2.2 mm of thread beyond | **VERIFIED OK** |
| Shaft nuts, front | Nyloc engaged, only 0.2 mm beyond | **VERIFIED OK**, tight |
| Nut pockets | 4.2 mm deep, so the 5 mm nyloc stands 0.8 mm proud and hits nothing | **VERIFIED OK** |
| Spacers | Missing | **P0-5** |

Measure the real idler height `h` before cutting spacers. The brackets fix the total at 18.5 mm:

- Joint spacer = **18.5 - h** (10.0 mm for h = 8.5; 9.5 mm for h = 9.0)
- Front spacer = **18.5 - 2h** (1.5 mm for h = 8.5; 0.5 mm for h = 9.0)

Do not use standard M5 washers against the idlers. They are Ø10 and rub the shields.

---

## 4. Tool access and assembly order

### Step-by-step trace

| Manual step | Finding | Status |
|---|---|---|
| Frame brackets | All 48 heads are on the outside | **VERIFIED OK**. See P1-14 for the rear-right upper one |
| Crossmember cleats | The vertical screw head blocks the key for the horizontal one | **P1-15** |
| Feet | Screws are reachable. The rear-right foot then sits under a Z motor screw | **P1-16** |
| Lower Z mounts | Clear from above | **VERIFIED OK** |
| Bed H-frame, brass nuts | The bar corner overlaps the path of one nut screw on each front yoke | **P1-17** |
| Rear yoke M5 at X = -35 | Only the short arm fits. Tighten before the bed plate goes on | **VERIFIED OK** |
| H-frame into the frame | 408 mm wide. It does not drop in past the upper clamps. Pass it through the 420 mm front opening | **VERIFIED OK** |
| Rods, screws, collars, Z pulleys, Z belt | Rods and screws go in from above. The pulleys hang free, so the closed belt loops on from below | **VERIFIED OK** |
| Bed screws under the PEI sheet | The steel sheet lifts off and the magnet has Ø8 holes. Use a 2.0 mm key | **VERIFIED OK** |
| A/B motors | Only the two rear screws exist, by design: the X beam needs the front space. Both are clear from above. Tilting load is about 55 N on the pair | **VERIFIED OK** |
| XY joint bottom M5 | Clear from below with the bed down. The head ends 2 mm above the bed surface | **VERIFIED OK** |
| X beam into joints | Start the T-nuts two turns and align them with the slot before sliding the beam in | **VERIFIED OK** |
| Backplate to X carriage | Heads are about 24 mm deep. Use the **long arm** of a 2.5 mm key, before hotend, fan and duct | **VERIFIED OK** |
| Hotend, then extruder | Hotend screws are covered later. Check them first | **P0-4** |
| Blower before extruder | The upper blower insert is in the extruder, which is not fitted yet | **P1-18** |
| Upper NEMA 14 ear | The countersunk head is sealed inside the gearbox while the nut is tightened | **P1-19** |
| Tray and IEC mount | The tray's rear M5 screws must go in before the IEC mount. The manual has this right | **VERIFIED OK** |
| Tray front screw at X = -145 | A tray rib touches the key by about 0.4 mm | **P1-20** |
| Probe dock | Only the short arm fits | **VERIFIED OK** |

---

## 5. P1 findings and fixes

| ID | Problem | Exact fix |
|---|---|---|
| **P1-1** | Parts missing from `BOM.csv`. The manual lists some as extras, but not M3×10 countersunk, the thumbscrew or the MOSFET hardware | Use the [order list](#6-order-list) |
| **P1-2** | Front idler mounts: M5×10 through 4.0 mm of plastic touches the slot floor, **0.0 mm margin**. The screw can feel tight while the belt mount is loose. [xy_gantry.py](../cad/xy_gantry.py), `front_idler_mount` | **M5×8** × 6 (4.0 mm protrusion) |
| **P1-3** | The M5×18 tension screw hits the idler shaft after **1.5 mm** of travel. The manual promises 1.9 mm. The checker skips this screw in its slide test | Treat 1.0 mm as the usable travel and pull the belts tight by hand first. For full travel, shorten the screw to **17.3 mm**, and start with the block no more than 2 mm behind its CAD position so the nut still catches |
| **P1-4** | XY joint top screws reach only 3.0 mm, about 1.2 mm of it below the slot lip | **M5×10** × 4 (5.0 mm protrusion) |
| **P1-5** | Foot screws have 0.5 mm of margin, which the soft TPU uses up. The CAD draws M5×9, which is not a stock size | **M5×8** × 4. Snug only |
| **P1-6** | Corner-tab inserts have 0.6 mm of plastic beside them and will melt through | Replace each tab with an **M3 T-nut** in the bar slot, 4 in total. A wider boss cannot fit a 6 mm slot |
| **P1-7** | The hotend's thread depth is assumed, not measured | Measure it. Use M3×8 only if it is 5.9 mm deep or more, otherwise **M3×6** (3.4 mm engaged) |
| **P1-8** | The fan screw holes are Ø2.5 mm, so an M2.5 screw has nothing to cut into. A socket head also hits the cowl | **M3×16 button head** × 2 into the Ø2.5 holes. They end 1.2 mm short of the bottom. Open the cowl reliefs from Ø5.8 to **Ø6.2** |
| **P1-9** | Klicky switch screws: Ø2.1 through holes in a 9.8 mm body give an M2×10 no thread, and no room for a nut at the rear | Make the rear wall pilot **Ø1.7 mm**. Fit the screws from the front |
| **P1-10** | Five backplate inserts have walls of 1.1 to 1.4 mm | Move (-13.2, 7.2) to **(-12.6, 7.2)** and (±12.4, -8.6) to **(±12.4, -8.3)**, in both parts. For the Klicky pair use **Ø4.2 OD inserts in Ø4.0 holes** (about 1.4 mm wall). They carry little load |
| **P1-11** | The gearbox insert at (12.6, 499.0) breaks into the 37T bay, with no axial gap to the gear | **M3, Ø4.2 OD × 3 mm insert** in a Ø4.0 × 3.2 mm hole. The manual names no screw here: use **M3×6** (2.4 mm engaged). An M3×8 then bottoms |
| **P1-12** | A square-edged collar can rub the bearing shield | Chamfer the lower edge 1 mm × 45°, or add a shim 8 ID × **12 OD max** × 0.5 mm |
| **P1-13** | If the motor drives on after the bed reaches its lower stops, the screws can jack themselves and the bearings upward | Fill the 0.5 mm gap above the pulley hub with an 8 × 12 × 0.5 mm shim. Bond a ring **22.0 OD × 17 ID × 2.5 mm** above each bearing with epoxy. Avoid anaerobic retainer on ABS or ASA |
| **P1-14** | The PTFE guide covers the rear-right upper bracket screw at Y = 170 | Final-tighten that bracket before fitting the guide. Remove the guide for the 10-hour retightening |
| **P1-15** | Cleat screw order | Tighten the **horizontal** M5 first, then the vertical one |
| **P1-16** | Only 19 mm between the rear-right Z motor screw and the foot | Fit the **rear-right foot after** the Z belt is tensioned |
| **P1-17** | The front bar overlaps the screw-head path by 0.5 mm on each front yoke | Fit the brass nuts **before** bolting the front yokes to the bar |
| **P1-18** | Blower order | Fit the lower blower screw only. Add the upper one **after** the extruder is bolted down |
| **P1-19** | Upper NEMA 14 ear | Bolt the motor to the plate on the bench **first**, holding the countersunk head with a 2 mm key. Then close the gearbox. Tighten the nut with a thin 5.5 mm open spanner: a socket does not fit beside the motor |
| **P1-20** | Tray rib beside the front screw | Use a ball-end 4 mm key, or trim the rib from 4 mm to 3 mm |
| **P1-21** | Duct screws: a Ø7 washer does not fit the Ø6.2 recess. Without it, an M3×8 reaches the hole bottom with no margin | **M3×6, no washer** × 2 (2.6 mm engaged) |
| **P1-22** | Three loose details. The lever pivot runs in Ø3.1 clearance holes with nothing to hold it. The Klicky mount recess is Ø5.8, tight for a Ø5.7 button head. The board fan has no screws | Pilot the pivot's rear wall at **Ø2.5 mm** (from w = 4.4 to 8.6), so the M3×16 gets 2.2 mm of thread. Open the Klicky recess to **Ø6.2** and use button heads, since socket heads stand 1.3 mm below the magnet face. Bond the fan into its pocket |

---

## 6. Order list

Buy these in addition to the current BOM. Quantities include the corrections above.

| Item | Needed | Buy |
|---|---:|---:|
| M5×6 SHCS | 22 | 25 |
| M5 T-nut, hammer head | 18 short | 20-30 |
| M5 serrated washer | 22 | 25 |
| M5 plain nut, DIN 934, 4.0 mm | 2 | 10 |
| Spacer 5×8×10 mm | 4 | 4, after measuring the idlers |
| Spacer 5×8×1.5 mm | 2 | 2, after measuring the idlers |
| M4×8 SHCS and M4 washer 0.8 mm | 2 each | 10 each |
| M3×6 BHCS | 5: Klicky 2, duct 2, gearbox 1 | 10 |
| M3×8 SHCS | 46 | 50 |
| M3×8 BHCS | 2 | 10 |
| M3×10 SHCS | 5 | 10 |
| M3×10 countersunk | 1 | 5 |
| M3×16 BHCS | 3 | 10 |
| M3×45 SHCS | 4 | 5 |
| M3 T-nut | 3 short | 10 |
| M3 insert, Ø4.2 OD × 3 mm | 3 | 10 |
| M2.5×6 thread-forming | 4 | 10 |
| M2×10 | 2 | 5 |
| Shim 8 × 12 × 0.5 mm | 3, or 6 with P1-12 | 10 |
| M3 thumbscrew and spring | 1 set | Only if the gear kit lacks it |
| Insulated standoffs for the MOSFET module | Match the module | 4 |

Check that the M3 kit holds at least 2 × M3×12, 8 × M3×20, 9 plain nuts and 14 washers.

## 7. Documents to correct

| File | Change |
|---|---|
| `BOM.csv` | Add section 6. Change the FAS-03 note: drop M3×30, name the lengths really needed |
| `component_specs.json` | Insert count 60 → 29. Magnets 8 → 12. Add small screws, spacers and earth hardware to the schedule, so `verify_bom.py` can check them |
| `ASSEMBLY_MANUAL.md` | P0-1 to P0-4 and the order fixes P1-14 to P1-19. State the fan-bracket screws (2 × M3×8) and the gearbox screw. The front-right and rear-left feet bolt into the X beams, not the Y beams |
| `WIRING_AND_ELECTRONICS.md` | Section 5 and W05 still say to put earth rings under bracket screws. The manual correctly forbids this |
| `cad/*.py` | Model real socket heads. Include the tension screw in the slide test. Fix the P1 hole positions |
