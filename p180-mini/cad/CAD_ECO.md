# P180 Mini: CAD changes, Rev 1.1

Changes to the paper design, found while drawing it (ECO-1 to ECO-8) and by the independent audit (ECO-9 to ECO-13). **All of them are now in `params.py`, `component_specs.json`, the BOM, the manual and the FEA.** The CAD files no longer hold positions of their own for them.

Proof: `python cad/verify_p180.py`, results in `exports/verification_report.json`.

| No. | Before | Now | Why |
|---|---|---|---|
| ECO-1 | Cradle feet at X 135 | X 165, on an ear beside the PSU | The J10 screw tip would sit about 8 mm inside the PSU case |
| ECO-2 | J09 M5x12, stack 8. J10 stack 13 | J09 **M5x8**, stack 4. J10 M5x20, stack 9 | M5x12 goes 8 mm into a 6 mm slot |
| ECO-3 | J24 one M3x12 | **Two M3x20** through the sensor's own holes, 3.0 mm into the insert | Omron's drawing has two 3.3 mm holes, 10.5 mm apart. 3.0 mm is under the 4 mm target; accepted for a 25 g probe |
| ECO-4 | Mains cover ends at Y -73 | Reaches the cradle at Y -70, with a hood | A strip above the live terminals was open |
| ECO-5 | Arm screws at X -188 and -166 | X -174 and -151.5 | The arm ends at X -180: the outer screw had no extrusion behind it |
| ECO-6 | Spool on a plain spindle | Stop lip on the top half only | A full lip (58 mm) does not pass the 55 mm bore. Lift 4.6 mm, slide off |
| ECO-7 | Cowl held by magnets and J27 | **J27, one M3x8, is the standard.** The four magnet pockets are optional | The magnets are not in the BOM and the cowl does not need them |
| ECO-8 | `z_bracket` plate 29 x 8.5 mm | Plate **60 x 14 mm**, 6 x 25 rib, 25 mm corner gusset, channel for the arm. Prints on its left end | Stiffness, former change request FEA-1 |
| **ECO-9** | 9.1 mm behind the inlet blades | **24.1 mm**. The cover is 15 mm wider, X 157 to 172 | Audit P0-1: 20 mm receptacles did not fit |
| **ECO-10** | Nothing at the top of the Z rail | New printed part **`z_top_cap`**, 3 x M5x8. The upper carriage meets it at Z 181.3, 1 mm before the rail ends | Audit P0-2: homing could push the arm off its rail |
| **ECO-11** | J16 M3x12, 3.0 mm into a 3.5 mm thread | **M3 washer, 0.5 mm**, under each head: 2.5 mm | Audit P1-4: 3.65 mm at worst |
| **ECO-12** | Corner brackets with the 10 mm screws of their set | **Our M5x8** (J29) | Audit P1-3: 6.0 mm of screw in a 6.0 mm slot |
| **ECO-13** | Bracket on the tower first, then the arm | **Arm and bracket joined on the bench first** | The tower blocks two of the four arm screws |

## Details

- **ECO-8:** the extra 5.5 mm grows forward, above and below the arm. Behind the arm the plate stays 8.5 mm, so no axis moves. Below the arm it is 57 mm wide, not 60, to pass beside the steel sheet. The Z nut screw holes are 4.4 mm, as the tolerance analysis asks.
- **ECO-9:** the right cover screw moved from X 163 to X 179, out of the way of the wider inlet bay. The check `terminals` puts five 20 x 8.5 x 5.5 mm receptacles with bent 2.8 mm wires, three forks and their leads into the closed cover: 0 clashes. In the old position all five receptacles hit the wall. These are nominal sizes; the leads of the bought inlet are not published.
- **ECO-10:** the brief fixed the count at 15 unique parts. **This is the 16th.** The arm needs a solid stop, and no bought part of the BOM can do it.

## Optional, not released

**`tower_foot`:** a printed bar across the spine with two more feet. It raises the first mode at Z 90 from 14.0 to 19.6 Hz. The released design meets the 0.05 mm limit without it (0.046 mm, with it 0.043 mm). See `analysis/ENGINEERING_ANALYSIS.md`.

## Stock

50 of 60 M5x8, 6 of 20 M3x20, 15 of 25 inserts, 49 of 50 M5 T-nuts, 4 of 50 M3 washers.

## Assumed, check on the real part

- **HGX-Lite:** the seller does not publish the foot hole pattern. The CAD uses 34 mm spacing, 8.5 mm behind the nozzle axis. The gears are representative in size and tooth count.
- **Magnet pockets:** 0.7 mm of plastic is left behind each magnet in the cowl.
- M3 screws are drawn with the socket head from the BOM (5.5 x 3.0 mm). The 6.4 mm counterbores also take 5.7 mm button heads.

## Not in the clash proof

- The PTFE tube and the toolhead harness bend in use. They are drawn for one pose and left out.
- The belts are drawn for the home position. Their clamped ends do not travel with the bed or the head in the check.
- Screwdriver and hex key bodies. The insertion check moves the screws themselves along their way out.

## Order of work that the geometry requires

1. Arm and `z_bracket` together on the bench, then onto the Z carriages. Level the arm with the eight carriage screws before the X motor goes on.
2. Z motor mount screws before the coupler and lead screw. `z_top_cap` after the arm is on the rail.
3. Mains cover screws before the inlet is wired in for good; the cover then comes off forward with the inlet in it.
4. Y idler axle before the mains cover.
5. Probe before the hotend clamp, the hotend fan and the cowl.
