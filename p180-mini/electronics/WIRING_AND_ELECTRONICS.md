# G0-180 wiring guide

![Wiring diagram](wiring_diagram.png)

Wire lengths, currents and colours: [WIRE_SCHEDULE.csv](WIRE_SCHEDULE.csv). Vector drawing: [wiring_diagram.svg](wiring_diagram.svg).

> **Mains voltage can kill.** Unplug the cord and wait 5 minutes before you open `mains_cover`. If you have never wired mains, have a qualified person do sections 2 and 3, or use a sealed 24 V supply (see `ARCHITECTURE.md`).

This wiring is verified against component datasheets, `WIRE_SCHEDULE.csv`, and Klipper `printer.cfg` ahead of first physical assembly.

## 1. What is on 24 V

| Load | Power | Current | Where |
|---|---|---|---|
| Heated bed | 86 W | 3.6 A, 3.7 A cold | HB: 36 % of its 10 A |
| Hotend | 60 W | 2.5 A | HE |
| Motors | about 13 W | 0.8 A each, extruder 0.55 A | E, X, Y, Z1 |
| Fans | 8 W | 0.35 A | FAN1, FAN2, FAN3 |
| **Total** | **168 W** | **7.0 A** | 79 % of the LRS-200-24's 211 W |

**The bed runs straight from the board.** It needs no relay and no external MOSFET. A one-shot 117 °C cut-off sits in its red lead.

## 2. Mains

Live goes through every protective part in this order:

**Inlet L → fuse → switch 1 → switch 2 → PSU L**

1. Swap the fuse in the inlet drawer for the **T5A 250 V slow-blow** fuse (ELE-05).
2. **Check the factory leads. Do not trust their colours.** The seller says red is live, **black is neutral** and yellow is earth. In the US black means live, so this trap is real.
3. Prove each lead with a meter, cord unplugged from the wall and plugged into the inlet:

| Meter between | Rocker off | Rocker on |
|---|---|---|
| Wide flat blade of the plug (N) and black lead | beep | beep |
| Narrow blade (L) and red lead | **no beep** | beep |
| Round pin (earth) and yellow lead | beep | beep |
| Any lead and any other lead | no beep | no beep |

   If the second row differs, the rocker is not in series with live. Do not use the inlet. Some rockers also switch neutral; then the first row has no beep when off, which is fine.
4. Mark both ends of each lead with sleeve or tape: **L black, N white, earth green**.
5. **Check receptacle insulation:** all five 6.3 mm inlet spade receptacles must be **fully insulated** — reject bare or partly exposed metal terminals (the PSU pin 2 neutral lead passes 0.29 mm from an inlet receptacle inside the closed cover). Slide a secondary insulating sleeve over L and N inside the cover if room allows, and include it in the unpowered trial fit below. This sleeve is not in the BOM.
6. Crimp insulated forks. Leave the earth lead longest, so that it is the last to pull off.
7. Fit to the PSU: **L to 1, N to 2, earth to 3**. Pull each one.
   **Check the fit inside `mains_cover`, cord unplugged.** There are 24 mm behind the five inlet blades: room for 20 mm fully insulated receptacles and an 8 mm wire bend. Lead the wires of PSU 1 and 2 down and to the left, below the upper receptacles. If the cover needs force to close, or presses on a connector, do not power it.
8. **Set the PSU slide switch to 115 V** (US) or 230 V. On the wrong setting the supply fails at first power.

The wall inside `mains_cover` separates pin 3 from pin 4. Print this part in a V-0 filament. The cover must be on, with both screws in, whenever the cord is plugged in.

## 3. Protective earth

Five rings, all with M5×6 screw and split lock washer:

| Bond | From | To |
|---|---|---|
| 1 | PSU pin 3 (second fork) | Y beam |
| 2 and 3 | Y beam | Spine |
| 4 and 5 | Spine | Tower |

**Anodising does not conduct.** Scrape each spot to bright metal under the ring and washer, then fit: metal, ring, washer, screw head.

Measure from the round pin of the plug to the beam, the spine and the tower. **Each must read below 0.1 Ω.** Touch the probes together first and subtract that reading. Most hand meters cannot resolve 0.1 Ω well, so treat anything above 0.3 Ω as a fault.

The bed, arm and toolhead carry only 24 V and have no earth wire.

## 4. 24 V to the board

**Reversed polarity destroys the SKR Pico.** Hold the board with the four motor sockets at the top. POWER is then at the lower right:

| POWER pin | Wire |
|---|---|
| **Upper** | **GND**, two black wires from PSU 5 and 6 |
| **Lower** (square pad, next to the corner) | **+24 V**, two red wires from PSU 7 and 8 |

1. Use two red and two black 18 AWG wires, 900 mm each. Two wires share one twin ferrule at the board.
2. Leave PSU 4 empty: it sits next to the mains wall. Leave 9 empty too.
3. Connect the PSU end only. Close the cover, plug in, switch on.
4. Measure at the loose ferrules: **+24 V on red against black.** Trim it to 24.0 V if needed. Switch off and unplug.
5. Wait until the meter reads below 1 V. Then connect the board.

HE and HB are different from POWER: **their upper pin is the switched one and their lower pin is always +24 V.** Never tin a wire for a screw terminal. Use ferrules.

## 5. Bed and cut-off

1. Cut the **red** bed lead close to the bed.
2. Crimp the Microtemp G4A01117C into the gap with two bare butt connectors. **Never solder it:** the heat opens it for good. Hold each lead with pliers while you work.
3. Insulate the joints with polyimide tape or glass sleeve. Its case is connected to one lead, so insulate the case too.
4. Press its body flat against the underside of the heater plate, away from the thermistor, and fix it with polyimide tape.
5. Red goes to HB lower, black to HB upper. The thermistor goes to THB.
6. Clamp the leads at the bed and at the frame. Push the bed to both ends by hand. The loop must not pull, rub or fold tight. The factory leads are listed as 420 mm; if that is too short, extend them with fine-strand 16 AWG silicone wire.

**What the cut-off does not do:** if the heater sticks on in open air, the plate settles at about 102 to 119 °C and the cut-off may never open. It protects against the worse case, a covered bed. Do not leave the printer running unattended.

## 6. Moving wires

- Use only **fine-strand silicone wire** (ELE-08) on the arm and toolhead. The 18 AWG PVC wire (ELE-09) stays on the frame.
- **24 V is red and black.** Black from HE, HB and the fans is the switched side, not ground. Never join those blacks together.
- Keep the thermistor and probe wires out of the twist of the heater pair.
- Leave a free loop at the toolhead long enough for X at both ends, at Z 0 and at Z 180.

## 7. Probe

TL-Q5MC2-Z, inductive, NPN, normally closed. It plugs into **WD-DET**, the board's isolated proximity port, not into PROBE or Laser:

| WD-DET, top to bottom | Probe wire |
|---|---|
| 24 V | brown |
| GND | blue |
| P_S (signal) | black |

- **Fit jumper JP2** (NPN). Set P21 to P_S – P_2.
- Metal in range, or a broken signal wire, reads as `TRIGGERED`.
- **A missing JP2 reads as `open` for ever.** The nozzle would then be driven into the bed. For this reason `macros.cfg` refuses to home Z until you have done the ruler test and set `variable_probe_tested: True`.

The brief also named an Omron D2F-01L switch. The architecture replaced it with this sensor, and it is not in the BOM.

## 8. Jumpers

| Jumper | Setting |
|---|---|
| X-DIAG, Y-DIAG | Fitted. Leave the X-STOP and Y-STOP sockets empty: they share the same pins |
| JP2, proximity type | Fitted |
| P21, proximity signal | P_S – P_2 |
| USB power | Removed once 24 V is connected |
| Laser socket | Empty. It shares gpio20 with FAN3 |

## 9. Pin map

| Socket | GPIO | Klipper section |
|---|---|---|
| X | step 11, dir 10, en 12, UART 0, DIAG 4 | `stepper_x` |
| Y | step 6, dir 5, en 7, UART 2, DIAG 3 | `stepper_y` |
| Z1 | step 19, dir 28, en 2, UART 1 | `stepper_z` |
| E | step 14, dir 13, en 15, UART 3 | `extruder` |
| HE / TH0 | 23 / 27 | `extruder` |
| HB / THB | 21 / 26 | `heater_bed` |
| FAN1 / FAN2 / FAN3 | 17 / 18 / 20 | `fan`, `hotend_fan`, `electronics_fan` |
| WD-DET | 22 | `probe` |

`software/tests` compares this map, the wire schedule and `printer.cfg`.

**Find the motor coils before plugging in.** Two wires that make the shaft hard to turn when shorted together are one coil. One coil goes to pins 1 and 2 (2B, 1B), the other to pins 3 and 4 (1A, 2A), as printed on the board. Never unplug a motor under power.

## 10. Before first power

- [ ] Selector on your mains voltage, T5A fuse in the drawer
- [ ] Section 2 table measured, all rows correct
- [ ] Earth pin to beam, spine and tower below 0.1 Ω
- [ ] No beep between L or N and the frame
- [ ] No beep between POWER + and –, polarity checked twice
- [ ] Bed red lead: beep through the cut-off, 6 to 7 Ω across the two bed leads
- [ ] Both lids on, no loose strands, wires clear of the belts

## Sources

BTT SKR Pico V1.0 pinout drawing, manual and schematic. Mean Well LRS-200 data sheet. Therm-O-Disc Microtemp G4 bulletin. The inlet's lead colours are the seller's statement and need the meter test above.
