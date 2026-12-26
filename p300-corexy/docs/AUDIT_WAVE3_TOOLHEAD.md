# Audit Wave 3, Specialist 1: extruder, toolhead and airflow

Rev 3.2, audited 2026-12-26. Read-only: only this report was written. All scripts ran on a scratch copy.
Coordinates: u = X, w = front to rear, both from the nozzle. Z is up. Units are mm.

## Verdict: CONDITIONAL PASS

**0 valid P0s.** Three valid P1s remain.

The printed parts can be released as drawn, once the manual's kit measurements (lines 100 to 103) pass. **The gearbox cannot be assembled with the screw the manual and BOM name** (P1-1). A button-head screw already on the BOM fixes it, with no reprint.

| Condition for a full pass | Work |
|---|---|
| P1-1: change the two rear extruder screws to button head | One manual line, two BOM rows |
| P1-2: open the tapped motor ears to 3.2 mm | One manual step |
| P1-3: aim the duct at the print, not at the heater sock | Redraw and reprint `toolhead_part_duct`. ASA printing can start without it |

---

## Valid P1 defects

### P1-1. The specified rear extruder screw stops the tension lever going in

**Documents.** Manual line 684 says "M3×8 **socket head**". BOM row FAS-13 (socket head) counts "rear extruder screws 2".

**CAD.** `toolhead.py:603` draws a **button head**, 1.65 mm high. A socket head is 3.0 mm high. The insertion test therefore passes with a screw the builder is not told to use.

I repeated the test with a 5.5 × 3.0 mm socket head on the left rear screw, at (u -13.2, w 7.2):

| Check | Button head (CAD) | Socket head (manual and BOM) |
|---|---|---|
| Overlap with the lever in its final position | 0.0 mm³, 0.69 mm clear | **5.2 mm³, up to 0.68 mm deep** |
| Largest overlap while the lever slides in 24 mm | 0.0 mm³ | **19.2 mm³** |
| Lever raised 0.5 / 0.8 mm to clear the head | not needed | Still hits the screw / hits the body |
| Lever swung from -8° to +3° | not needed | Hits the screw, the body or both at every angle |

Manual step 7 stops there. The right rear screw clears with either head.

**Why not P0.** The left screw is still easy to reach. Eight of the 20 button heads in FAS-14 are spare. No part has to be reprinted.

**Fix.**
1. Manual line 684: "M3×8 **button head**, 2 mm hex key". The current text says 2.5 mm.
2. BOM: move two screws from FAS-13 (49 to 47 used) to FAS-14 (12 to 14 used).
3. In `verify_xy_toolhead.py`, test the head type that the BOM names.

### P1-2. The motor ears are tapped M3, so the two M3×10 screws cannot clamp the gearbox

- The [LDO drawing for the BOM motor](https://cdn.shopify.com/s/files/1/1834/5761/files/HT-LDO-36STH20-1004AHG_XH_-RevA.pdf?v=1658335385), LDO-36STH20-1004AHG(XH) Rev A, marks the ears **"2-M3"** and draws them with the thread symbol. The flange is 3 mm thick.
- `component_specs.json:234` assumes 3.2 mm clearance holes. The CAD draws 3.2 mm holes in a 2 mm flange.
- Manual step 13 drives each M3×10 through the ear into a brass insert, and says this clamps the motor, plate and body.

A screw threaded into both the ear and the insert cannot pull them together. It locks in whatever gap was there when it entered the insert, up to one 0.5 mm pitch. Only the third plate screw, at (15, 498), then really clamps. The motor flange also has to hold the rear MR63ZZ bearing in place.

**Limit.** This comes from the drawing. I did not measure a motor.

**Fix.** Add to step 13: "If an M3 screw does not drop freely through the motor ears, drill them to 3.2 mm. Cover the pinion and keep chips out of the motor." The screw length still works: 3.4 mm goes into the insert.

### P1-3. The part-cooling jets hit the heater sock, not the print

The outlet **area** is correct. The **aim** is not.

- The mouths span Z 429.95 to 434.0 at u = ±11.4 and point only 2° to 5° down (`toolhead.py:284, 318`).
- The silicone sock starts at Z 430.6 and is 3.1 mm from the mouths. The print surface is at Z 427.

Straight rays from one mouth, evenly spread over its area:

| First thing the air meets | Share |
|---|---:|
| Silicone sock | **78 %** |
| Nozzle hexagon | **13 %** |
| Passes under the sock, still above the print | 9 % |
| Print surface near the nozzle | **0 %** |

Real air spreads, so some cooling will reach the print. This is a line-of-sight check, not a flow simulation. ASA needs little cooling. PLA, including the manual's first test cube, and PETG bridges will suffer, and the fan also cools the heater.

**Fix.** Slope the last part of both passages down so that they aim at Z 427 to 428 under the nozzle, below the sock edge. Keep the duct floor at or above Z 429 and the area at 85 to 95 mm². Add a line-of-sight check to the verifier.

---

## Requested checks

`verify_xy_toolhead.py` re-run on the scratch copy: **112/112 passed**. Nine toolhead STLs match the CAD volume within 0.05 %.

### 1. Gearbox and insertion

| Claim | Result |
|---|---|
| Gears, pins and bearings slide out of the body at 0.0000 mm³ | **Confirmed**, 8 straight paths plus the lever, against the CAD screw heads |
| Drive gear goes in after the lever, as the manual orders it | **Confirmed**, 0.0 mm³ against body, lever and pivot. The verifier tests the reverse order |
| Every part can be assembled in sequence | **Only with the P1-1 fix** |
| Rear M3×8 insertion and key access | **Confirmed** for both head types. A true 2.5 mm hexagon also fits the 3 mm channel |
| Gearbox plate, motor and blower screws, not drawn in the CAD | **No clash** with real socket heads |
| Real LDO motor: 36.5 mm body, 6 ± 0.3 mm shaft, 4 mm pinion | **Fits.** Pinion covers the full 44T width and clears the body by 1.7 mm |
| Ø8.3 mm pocket for ECAS04 | **Matches the BOM listing**, 6 mm deep. Part not measured |
| Gear, pin and bearing sizes match the kit | **Not provable from files.** The manual makes the builder measure first |

### 2. Hotend mounting

| Claim | Result |
|---|---|
| 2.90 mm into a 3.5 mm thread | **Confirmed.** Tip at Z 486.4, thread ends at 485.8 |
| 1.70 mm above the screw heads | **Confirmed**, with 0.96 mm all round |
| 7 mm wrench access | **Confirmed.** Nearest part is 9.59 mm from the nozzle axis. A 17 mm socket clears |
| Hidden carriage screws, as socket heads | **Clear**, 1.35 mm to the heatsink |

The M2.5 thread, its depth and the 15 mm spacing are not confirmed by a drawing. Manual line 103 has the builder measure them before printing.

### 3. Cooling and Klicky

| Claim | Result |
|---|---|
| 46.3 + 46.3 = 92.6 mm² outlets | **Confirmed.** The column just upstream is slightly tighter, 84.6 mm² |
| No blower stall | **Plausible, not proven.** The outlets are about 42 % of the blower opening (222 mm²). Needs a fan curve or a test |
| 3010 exhaust | **Adequate.** 353 mm² of louvres for a 387 mm² fan ring |
| 2.20 mm docked clearance over 300 × 300 | **Confirmed**, 297 positions |
| Magnets lift the probe 2.4 mm at pick-up | **Realistic.** About 5 N of lift for a probe of about 4 g (0.04 N) |
| A print at Y 300 could lift the parked probe | **No.** At the closest offset, 8.6 mm, the magnets push it down |
| Release by moving 35 mm sideways | **Sound.** The magnets catch again at 9 and 18 mm, the fork holds the probe, and the pull is gone by about 24 mm |

Magnet forces are calculated for N35 magnets (1.18 T). They were not measured.

### 4. Renders

Both renders agree with the CAD. `toolhead_cutaway_side.png` shows the low button head behind P1-1, and shows the duct mouths level with the sock (P1-3).

## Limits

No physical part was measured, no airflow was simulated, and no gear wear or print strength was reassessed here.
