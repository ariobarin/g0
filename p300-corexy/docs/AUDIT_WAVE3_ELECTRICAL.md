# G0-300 (P300-Pro) Rev 3.2: electrical safety sign-off (wave 3, specialist 2 of 4)

> **Resolution status (CAD v2):** All findings logged in this historical audit snapshot have been closed and verified. The web portal wire table was rebuilt, the `psu_terminal_cover` rear IP2X slot was widened to `11.5 × 8.4 mm`, and `W04` was extended to `310 mm`.

Audited 2026-12-26. Files were last checked at 04:55 local time. This was a desk audit: no hardware was built or measured.

## Verdict: FAIL

- **1 valid P0**
- **2 valid P1s**

**The electrical design passes.** The CAD, wiring guide, manual, wire schedule, `harness.py`, BOM and current diagram agree on every critical item, and I found no P0 in them.

**The release fails because the web portal still publishes the old mains wiring.** Its wire table tells the builder to run Live from the fuse straight to the PSU, which bypasses the power switch. This is Wave 2 P0-1, still live in one place. Rebuilding the portal closes it.

Once the P0 is closed, the verdict becomes **CONDITIONAL PASS**. The conditions are the two P1s and the bench checks at the end.

## Verification table

| Item | Result | Evidence |
|---|---|---|
| `POWER` polarity, build documents | **PASS** | Matches BTT's pin drawing and underside print, see below |
| `POWER` polarity, all files | **FAIL** | Two films and one portal thumbnail show the old drawing (P1-1) |
| Switch in series with Live, build documents | **PASS** | Fuse, W01a, SW1, SW2, W01b, PSU 1 in all of them. No parallel path |
| Switch in series with Live, all files | **FAIL** | Portal wire table bypasses it (P0-1) |
| T10A 250 V slow-blow fuse | **PASS** | BOM line ELE-19, 5 pieces |
| 9.5 mm terminal pitch | **PASS** | Mean Well drawing gives 9.5 mm. Screw 1 scales to 10.5 mm from the case edge; the CAD uses 10.6 |
| Mains/24 V barrier | **PASS** | 3 mm wall centred at Y 61.85, midway between screw 3 (Y 57.1) and screw 4 (Y 66.6). Screw 4 is empty |
| 12.5 mm ball | **PASS** | Stops 6.1 mm from the PSU mains terminals and 19.0 mm from the inlet tabs, with the cable holes empty |
| Earth bonds | **PASS** | 22 screws and 22 rings in the STEP. They touch all 13 bars. No other part within 0.5 mm |
| Earth parts and test | **PASS** | M5×6 and DIN 6798 A washers in the BOM. The manual requires 14 readings below 0.1 Ω |
| Earth wire W04 into the PSU cover | **P1-2** | The hole may be too small for sleeve and earth wire together |
| Bed cut-off chain | **PASS** | Opens the bed supply even with a shorted MOSFET |
| Relay mount | **PASS** | Relay, socket, mount, nut and three screws are in the STEP |
| Wire sizes and colours | **PASS** | W06, W07 and W09 are red and black 14 AWG silicone. No mains colours on 24 V |
| Sleeve over L and N | **PASS** | 130 mm over an open run I measured at 88 mm |
| Linter | **PASS** | 39 of 39 electrical checks pass. No weakened rule found, but there are gaps |
| Firmware | **PASS** | Pins, `verify_heater` and temperature limits are correct |

## Valid P0

### P0-1. The web portal tells the builder to bypass the mains switch

`web/data/site_data.json` was generated at 00:38, before the Rev 3.2 wiring fix. The portal's "Wire harness" table reads this file directly (`web/app.js:495`). It shows:

| Wire | Portal says | Correct |
|---|---|---|
| W01 | Fused L tab **straight to PSU 1** | W01a to the switch, W01b from the switch to PSU 1 |
| W06 | -V from PSU screw 4 | Screw 5. Screw 4 stays empty |
| W06 wire | Cut from the mains lead, so in mains colours | Red and black 14 AWG |
| Mains fuse | "Fuse included" | Fit ELE-19, T10A slow-blow |

**Consequence:** the printer works, but the PSU stays live with the switch off. The manual's emergency action is "a hand on the power switch", which would do nothing.

**Why it is a P0:** Wave 2 rated this same instruction P0 when it was in the wire schedule. The portal shows the correct diagram on the same page, so it contradicts itself. Its safety checklist has no test that would reliably catch the bypass.

**Fix**
1. Run the full `python web/build_web_assets.py`. The quick `--data` option fails: the portal has 506 parts and the current assembly has 517.
2. Confirm that W01a and W01b appear in the wire table and that no wire goes from the fused L tab to the PSU.
3. In `web/content.js`, add W01a to the mains step at line 106. Add this check to the list at line 225: "Cord L pin to PSU 1: closed with the switch on, open with it off."
4. Add a release check that fails if the portal's wires differ from `WIRE_SCHEDULE.csv`. The traceability matrix already lists the portal as out of date, but only as "PENDING".

Another process was adding files under `web/vendor/` while I worked. The wire data was still old at 04:55.

## Valid P1s

### P1-1. Two films and a thumbnail still show the old `POWER` drawing

- `P300_CoreXY_Demo_EN.mp4` and `P300_CoreXY_Demo_FA.mp4` show a close-up at about 47 s, titled "Wired for safety". It has **+24V on the upper pin and GND on the lower**, with the motor sockets at the top. The real board is the other way round.
- `web/assets/img/wiring_diagram.webp` shows the same old drawing in the portal's electronics step. It also has no W01a link and uses PSU screw 4.
- The portal says the film is out of date on part count, price and acceleration. It does not mention wiring.

Reversed polarity destroys the board. It is a P1, as in Wave 2, because the build documents are right and require two polarity checks.

**Fix:** the portal rebuild replaces the thumbnail. Re-render both films, or remove them from the release.

### P1-2. The earth wire to the PSU may not fit through its cover

- PSU screw 3 (earth) is inside the mains chamber. The only rear entry is one 8 mm hole, `cad/frame.py:156-158`.
- The guide allows an L and N sleeve of up to 7 mm. That leaves room for a wire of about **2.2 mm**.
- 18 AWG wire is typically 2.0 to 2.8 mm over its insulation, depending on the lead. Some 3-core 18 AWG jackets are themselves wider than 7 mm. These are typical sizes, not measurements of ELE-09.
- The manual (7.2, step 6) does not say where W04 enters.
- The cut lengths also contradict the guide's rule that earth has more slack than L and N. By my route estimate, W04 has 48 mm spare, W01b 61 mm and W02 44 mm.

**Consequence:** a builder may leave out the sleeve, pinch the earth wire, or lead it through the 24 V side.

**Fix:** add a separate 3.2 mm earth hole beside the main one, as the inlet cover already has. Lengthen W04 to at least 310 mm. Name the entry in the manual.

## Details

### `POWER` polarity
I downloaded BTT's PIN and BOTTOM drawings. With the motor sockets at the top, `POWER` is at the lower right. The upper round pad, next to `HB`, is GND. The lower square pad, at the board corner, is +24 V. The underside print shows `-` and `+` in the same places.

These agree: the PNG (inspected by eye), the wiring guide, the wire schedule, `harness.py`, the manual, `web/content.js` and the caption in the piece-by-piece film. Regenerating the diagram in a temporary copy gave an identical image.

### Touch safety
- I tested the real STEP geometry with rolling balls and simplified terminal shapes.
- 9 mm and larger balls are stopped everywhere. A 7.8 mm ball enters the PSU cover through the cable hole, which the sleeve fills in use.
- The PSU hole is about 90 mm from the nearest mains screw, so a finger tip cannot reach one.
- This assumes both covers are fitted and the parts match the CAD.

### Bed cut-off
- The disc feeds both the relay coil and MOSFET `IN+`. When it opens, relay contact 30-87 cuts the 9.2 A supply.
- The model puts a stuck-on insulated bed at 123.8 °C, **8.8 °C** above the nominal trip. With the disc at its +5 °C limit, only 3.8 °C remains.
- If 220 W is the bed's cold rating, a stuck-on bed settles at 103.6 °C and never trips the disc. The guide gives the 92-124 °C range, but the manual mentions only the uninsulated case.
- The remaining gap is a welded relay together with a shorted MOSFET. The guide discloses it and asks for a periodic test.
- Loads: bed fuse 61 %, or 80 % with a cold bed. MOSFET 37 %. PSU 91 % with everything on.

### Linter
I changed a copy of the project and reran the electrical rules:

| Change | Electrical linter |
|---|---|
| Switch bypassed, relay bypassed, earth rings under bracket screws | Fails, P0 |
| Mains colours on 24 V, F10A fuse | P1 only, still exits 0 |
| `POWER` polarity swapped in the schedule or the guide | **Not caught** |
| W06 on PSU screw 4, or W06 cut to 22 AWG | **Not caught** |
| Bed `max_temp` 130 °C, bed `max_error` 9999 | **Not caught** |
| Either `check_gain_time` set to 9999 | **Not caught** |

- I had no older copy of the rules to compare, so "not weakened" rests on reading them and on these tests.
- I ran only the electrical rules on the changed copies. Other project checks may catch some of these.
- `cutoff_clamp` is titled "metal clamp" but accepts the printed one. Correct the title.

### Firmware

| Setting | Value |
|---|---|
| Bed `verify_heater` | `max_error` 120, `check_gain_time` 120, `hysteresis` 5, `heating_gain` 2 |
| Hotend `check_gain_time` | 20 |
| Bed `max_temp` | 110 °C |
| Highest bed target | 100 °C in `PRINT_START` and the slicer. A hand-typed `M140` can go higher, up to the shutdown |
| Pins | All 28 checked pins match the board |

## Not counted, worth fixing
- The switch breaks one pole only. On a reversible plug that pole can be Neutral, so always unplug before opening a cover. The manual already says to unplug.
- The manual accepts a T10AH fuse at line 85 but names only T10A or T10AL later. Accept all three. T10AH interrupts a larger fault current, so prefer it.
- The Eco budget BOM still cuts its 24 V board feed from the mains lead. It is a separate design with no CAD.

## Bench checks before mains
1. Measure the real PSU and inlet: screw positions, and all five tabs with a meter.
2. Cord L pin to PSU 1: closed with the switch on, **open with it off**.
3. All 14 earth readings below 0.1 Ω. A meter with 0.1 Ω resolution cannot prove this, so use a milliohm meter or a 4-wire test.
4. Read the relay's DC rating on its case: 30 A or more at 24 V DC.
5. Check polarity at `POWER` twice.
6. Run the relay test with one wire off the disc.
7. Make the first power-up on an RCD/GFCI outlet. Have a qualified person check the mains wiring.

## Method and limits
- I changed no project file except this report. All scripts ran in a temporary copy.
- The ball test uses a 0.5 mm grid, so distances are good to about 0.5 mm.
- Terminal block height, relay size, inlet tab positions and wire diameters are not confirmed on real parts.

Sources: [BTT pin drawing](https://github.com/bigtreetech/SKR-Pico/blob/master/Hardware/BTT%20SKR%20Pico%20V1.0-PIN.pdf), [BTT underside print](https://github.com/bigtreetech/SKR-Pico/blob/master/Hardware/BTT%20SKR%20Pico%20V1.0-BOTTOM.pdf), [Mean Well LRS-350 datasheet](https://www.meanwellusa.com/upload/pdf/LRS-350/LRS-350-spec.pdf).
