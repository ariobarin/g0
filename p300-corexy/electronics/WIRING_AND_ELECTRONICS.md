# P300 CoreXY: wiring and electronics

> **G0-300 build hold. Keep the machine unpowered.** The heater fault analysis, mains protection and mechanical fit checks still have open findings. See the [build review](../docs/BUILD_REVIEW.md) before buying, printing or assembling. Published v1.0 files predate this revision.

Use the [wired cut plan](../cad/exports/wired/cut_plan.csv) for preliminary length estimates. The base schedule below identifies endpoints. Recalculate drop for actual lengths and crimps.

![Wiring diagram](wiring_diagram.png)

Vector version: [wiring_diagram.svg](wiring_diagram.svg). Both are drawn by [generate_wiring_diagram.py](generate_wiring_diagram.py), which reads the GPIO numbers and motor currents from [printer.cfg](../software/firmware/printer.cfg).

> **This machine contains mains voltage.** Unplug the cord before opening the electronics bay and wait 5 minutes for the supply's capacitors. If you have never wired mains, have someone qualified check sections 5 and 7 before you plug in.

## 1. Read this first

- **The power terminal is printed `POWER`, not `VIN`.** The motor sockets are printed `E`, `X`, `Y`, `Z1`, `Z2`. The names `XM`, `YM`, `ZAM`, `ZBM`, `EM` exist only in BTT's schematic.
- **Drive the bed through an external MOSFET module.** I found no BTT document that gives a current rating for the `HB` output. The "10 A" figure in the project files is unconfirmed, and this bed draws 9.2 A. See section 6.
- **The Klicky probe goes on `PROBE` (GPIO22)**, as in printer.cfg. That socket works only with selector jumper P21 in the `P_2`-`PROBE` position.
- **The frame is not earthed by assembly.** Anodising and printed corner brackets both insulate, so every bar needs a bonding jumper. See section 5.
- **The inlet's rocker switch is a loose part with two tabs of its own.** It switches nothing until you fit the short link W01a from the fused L tab to it. See section 5.
- **All wiring parts are in [BOM.csv](../bom/BOM.csv)** (ELE-04 to ELE-19, table below). You supply only the C13 mains cord, the USB-C data cable, a JST crimp tool, solder and heat-shrink. [verify_bom.py](../bom/verify_bom.py) counts the wire schedule against the BOM.

| BOM line | Part | Used for |
|---|---|---|
| ELE-04 | 14 AWG silicone wire, red and black | W06, W07, W09: board feed, bed module feed, bed. 2.17 m of 3.05 m per colour |
| ELE-05 | 22 AWG **silicone** wire, fine strand (0.08 mm), 200 C | Toolhead umbilical, bed thermistor, cut-off loop, motors. Do not use PVC hook-up wire: it stiffens, and its fewer, thicker strands break where a cable flexes |
| ELE-07 | 25 A bed MOSFET module | W07-W09, runs at 37% |
| ELE-08, ELE-17 | 115 C manual-reset bimetal cut-off and thermal pad, held by the printed `bed_cutoff_clamp` | In the 24 V control wire (0.1 A), not in the heater wire. Clamped to the underside of the plate |
| ELE-18 | 24 V relay, 40 A, with socket and diode | Cuts the bed supply when the cut-off opens |
| ELE-09 | 18 AWG 3-core lead, 3 m | W01a to W05: mains and earth jumpers. Use documented solid insulating tubing over L and N. **No 24 V in this wire:** its black and white are mains colours here |
| ELE-10 | M5 ring terminals | 26: 12 earth jumpers and the star point |
| FAS-11, FAS-12 | M5x6 screws, M5 serrated washers | 22 bare-metal earth points |
| ELE-11, 12, 13 | Spades, 18 AWG forks, 14 AWG forks | 5 on the inlet and 2 on the cut-off disc, 3 and 4 on the PSU |
| ELE-14 | Ferrules with tool | 11, every other screw terminal |
| ELE-15, 16 | Blade-fuse holders and fuses | 15 A for the bed, 7.5 A for the board |
| ELE-19 | **T10A 250 V glass fuse, 5x20 mm, slow-blow** | Mains fuse in the drawer of the inlet, with spares. Do not trust the fuse that comes with the inlet: the listing states neither its rating nor its speed |

## 2. Power budget

| Load | Power | Current at 24 V |
|---|---:|---:|
| Heated bed 310x310 | 220 W | 9.17 A |
| Hotend heater | 60 W | 2.50 A |
| 4 steppers with drivers | 30 W | 1.25 A |
| 4 fans and board | 10 W | 0.42 A |
| **Nominal, all on** | **320 W** | **13.33 A** |

The LRS-350-24 delivers 14.6 A (350 W), so nominal load is 91%. With 220 W specified hot, the estimated cold all-on load rises to 387 W. Hold until actual cold resistance, supply derating, fuse coordination and overlap are validated. Its datasheet gives 6.8 A input at 115 V, 3.4 A at 230 V, 60 A inrush and hiccup overload protection at 110-140%. Full output holds up to 50 C ambient and down to 100 V input.

With the bed on an external module, the SKR Pico carries about 4.1 A. With the bed on `HB`, it carries all 13.33 A. The board's own input fuse is 20 A.

## 3. SKR Pico V1.0 connectors

Checked against BTT's pinout drawing, manual and schematic, Klipper's `generic-bigtreetech-skr-pico-v1.0.cfg`, and this project's printer.cfg. All agree.

### Motors

| Socket | Schematic name | Motor | Step | Dir | Enable | UART address | Run current |
|---|---|---|---|---|---|---|---|
| `X` | XM1 | **B, rear right** | gpio11 | !gpio10 | !gpio12 | 0 | 0.8 A |
| `Y` | YM1 | **A, rear left** | gpio6 | !gpio5 | !gpio7 | 2 | 0.8 A |
| `Z1` | ZAM1 | Z | gpio19 | gpio28 | !gpio2 | 1 | 0.60 A |
| `Z2` | ZBM1 | leave empty | shares the `Z1` driver | | | | |
| `E` | EM1 | Extruder | gpio14 | !gpio13 | !gpio15 | 3 | 0.55 A |

- **Motor A plugs into `Y` and motor B into `X`. This is not a typing error.** Klipper turns `stepper_x` for X + Y and `stepper_y` for X - Y. In this machine the belt on the rear-right motor (B) moves with X + Y, and the belt on the rear-left motor (A) with X - Y. With the plugs swapped, X and Y moves are exchanged and one of them is also mirrored. No `!` on a `dir_pin` can correct that. [kinematic_envelope_sim.py](../verify/kinematic_envelope_sim.py) checks the wire schedule against the belt path in the CAD.
- Currents are RMS and come from `run_current` in printer.cfg. Z stays at 0.60 A on purpose: with the TR8x2 screws that is ample for the bed, and it limits the load on the Z belt if something jams.
- All drivers share one UART: `uart_pin: gpio9`, `tx_pin: gpio8`.
- Pin order, left to right with the sockets at the top edge: **2B, 1B, 1A, 2A**. Pins 1-2 are one coil and pins 3-4 are the other.
- Motor lead colours are not standard, and the 6-pin motor plug has its own order. **Check every finished cable at the board plug before you connect it:** pins 1-2 read about 2-5 ohm, pins 3-4 read the same, and 1-3, 1-4, 2-3 and 2-4 are open. A split coil makes the motor buzz without turning and can damage the driver.
- If a motor runs backwards, change `!` on its `dir_pin`. Do not swap wires on a powered board: that can destroy the driver.

### Heaters, sensors, fans, probe

| Socket | GPIO | Connected to | Pins |
|---|---|---|---|
| `POWER` | - | PSU | **+24 V: square pad, at the board corner. GND: round pad, next to `HB`.** See the box below. **Reversed polarity destroys the board** |
| `HE` | gpio23 | Hotend heater, 60 W | Lower pin +24 V, upper pin switched |
| `HB` | gpio21 | Bed MOSFET module input | Lower pin +24 V, **through the cut-off disc** to IN+. Upper pin switched, to IN- |
| `TH0` | gpio27 | Hotend NTC 100K | GND, signal. 4.7k pull-up on board, no polarity |
| `THB` | gpio26 | Bed NTC 100K | GND, signal. No polarity |
| `FAN1` | gpio17 | 5015 part fan | Pin 1 +24 V, pin 2 switched |
| `FAN2` | gpio18 | 3010 hotend fan | Pin 1 +24 V, pin 2 switched |
| `FAN3` | gpio20 | Two 3010 board fans in parallel, 0.12 A | Pin 1 +24 V, pin 2 switched. Shares its pin with `Laser` |
| `PROBE` | gpio22 | Klicky probe | Signal, GND |
| `TYPE-C` | - | Klipper host | USB data |

Upper and lower in this table mean **the board held with the motor sockets at the top**. `HE`, `HB` and `POWER` are then on the right edge.

> **`POWER` polarity.** Go by the pad and the neighbour, not by left, right, top or bottom, because those change when the board is turned:
>
> | Pin | Pad | Where | Mark under the board | Wire |
> |---|---|---|---|---|
> | **+24 V** | square | at the board corner | `+` | red |
> | **GND** | round | next to the `HB` terminal | `-` | black |
>
> | How you hold the board | `POWER` is at the | Upper pin | Lower pin |
> |---|---|---|---|
> | Motor sockets at the top | lower right | GND | **+24 V** |
> | Turned half round, motor sockets at the bottom | upper left | **+24 V** | GND |
>
> Source: BTT's [pin drawing](https://github.com/bigtreetech/SKR-Pico/blob/master/Hardware/BTT%20SKR%20Pico%20V1.0-PIN.pdf) and [underside print](https://github.com/bigtreetech/SKR-Pico/blob/master/Hardware/BTT%20SKR%20Pico%20V1.0-BOTTOM.pdf). Look for the `+` and `-` under your own board before you connect. Then measure +24 V on the red ferrule against the black one, switch off, wait until it reads below 1 V, and only then fit the wires.

"+24 V" on heaters and fans is live whenever the PSU is on. The board switches the other wire.

### Leave empty or optional

| Socket | GPIO | Note |
|---|---|---|
| `X-STOP`, `Y-STOP` | gpio4, gpio3 | **Must stay empty.** Sensorless homing uses these pins |
| `Z-STOP` | gpio25 | Unused, the probe is the Z endstop |
| `E0-STOP` | gpio16 | Spare. Optional filament sensor |
| `SERVOS` / `RGB` | gpio29 / gpio24 | Spare |
| Raspberry Pi header | gpio0, gpio1 | 5 V for a Pi (3.5 A fuse), or UART |

`X/Y/Z-STOP` pin order is signal, GND, **5 V**. Plugging a fan or probe in there can damage it.

### Jumpers

| Jumper | Setting | Why |
|---|---|---|
| X-DIAG, Y-DIAG | Fitted | Sensorless homing |
| E0-DIAG | Removed | Keeps `E0-STOP` usable |
| P21 | `P_2` to `PROBE` | Connects gpio22 to the `PROBE` socket |
| USB Power | Fitted only for flashing on the bench | Remove it before 24 V is connected |
| Boot | Fitted only while flashing | Fit, press Reset, copy `klipper.uf2` to the RPI-RP2 drive, remove |

### Klicky probe

- Wire the microswitch **COM and NC**, one wire to each signal magnet. Closed means attached and not pressed.
- Open means pressed **or** not attached, so a broken wire reads as triggered. The macros use this to detect a missing probe.
- The switch is an Omron **D2F-01L**: gold-alloy contacts rated 0.1 A at 30 V DC, made for small signals. Do not substitute the D2F-5L. It looks the same, but its 5 A silver contacts are not reliable at 3.3 V and under 1 mA.
- `PROBE` goes to the RP2040 without a buffer. Never let 24 V touch it.
- If it picks up noise, move it to `E0-STOP` (signal and GND only) and set `pin: ^gpio16`. That input is filtered.

## 4. Wire harness

The table below and [WIRE_SCHEDULE.csv](WIRE_SCHEDULE.csv) are the base estimates from [harness.py](harness.py). **For the wired variant use the [individual blank lengths](../cad/exports/wired/cut_plan.csv)** and dry-fit all runs. Its longer paths require fresh voltage-drop calculations.

<!-- harness:start -->
| ID | Circuit | From (end) | To (end) | Wire | Cut length | Current | Drop | Route |
|---|---|---|---|---|---:|---:|---:|---|
| W01a | Mains L link (black) | IEC inlet, fused L tab (insulated spade) | IEC inlet, switch tab 1 (insulated spade) | 18 AWG, black | 90 mm | 6.8 A | 0.03 V | behind the inlet, inside its closed cover |
| W01b | Mains L, switched (black) | IEC inlet, switch tab 2 (insulated spade) | PSU 1 (L) (fork) | 18 AWG, black | 350 mm | 6.8 A | 0.10 V | left end of the PSU. With W02 in one insulating sleeve, 150 mm long, both ends inside the covers |
| W02 | Mains N (white) | IEC inlet, N tab (insulated spade) | PSU 2 (N) (fork) | 18 AWG, white | 320 mm | 6.8 A | 0.09 V | with W01b, in the same sleeve |
| W03 | PE (green) | IEC inlet, PE tab (insulated spade) | PE star point (M5 ring) | 18 AWG, green | 140 mm | fault only | - | direct, longest slack of the three |
| W04 | PE (green) | PE star point (M5 ring) | PSU 3 (FG) (fork) | 18 AWG, green | 310 mm | fault only | - | beside the sleeve of W01b and W02, through the rear slot of psu_terminal_cover |
| W05 | PE jumpers, 12 pcs | frame bar (M5 ring) | next bar (M5 ring) | 18 AWG, green | 120 mm | fault only | - | inner bar faces, 40-50 mm from the corner, bare metal, see section 5 |
| W06 | 24 V to board | PSU 7 (+V, 7.5 A fuse), 5 (-V) (fork) | POWER: red to + (square pad at the board corner), black to - (round pad next to HB) (ferrule 2.5 mm2) | 2 x 14 AWG, red +24 V, black 0 V | 570 mm | 4.1 A | 0.04 V | base channel in front of the PSU, never beside mains |
| W07 | 24 V to bed module | PSU 9 (+V, 15 A fuse), 6 (-V) (fork) | relay 30 (+V), MOSFET V- (-V) (splice (+V), ferrule 2.5 mm2 (-V)) | 2 x 14 AWG, red +24 V, black 0 V | 570 mm | 9.2 A | 0.09 V | with W06, both cut to the longer run |
| W08 | Bed switch signal | HB, - pin (switched) (ferrule 0.5 mm2) | MOSFET IN- (as module) | 22 AWG | 120 mm | signal | - | over the crossmember, board to module |
| W09 | Bed power | MOSFET OUT (ferrule 2.5 mm2) | bed pads (solder + strain relief) | 2 x 14 AWG, red OUT+, black OUT- | 1010 mm | 9.2 A | 0.15 V | right bottom beam, clamp on the rear-right column at Z 210, free loop, clamp on the bed spine |
| W10 | Bed thermistor | THB (JST-XH 2-pin) | bed NTC (splice + heat-shrink) | 2 x 22 AWG | 1050 mm | signal | - | with W09, outside the loop |
| W11 | Motor A | Y (JST-XH 4-pin) | Motor A, rear left (JST-XH 6-pin) | 4 x 22 AWG | 970 mm | 0.8 A | 0.08 V | rear-right riser, rear top beam |
| W12 | Motor B | X (JST-XH 4-pin) | Motor B, rear right (JST-XH 6-pin) | 4 x 22 AWG | 580 mm | 0.8 A | 0.05 V | rear-right riser |
| W13 | Motor Z | Z1 (JST-XH 4-pin) | Motor Z (JST-XH 6-pin) | 4 x 22 AWG | 170 mm | 0.6 A | 0.01 V | base |
| W14 | Extruder motor | E (JST-XH 4-pin) | NEMA14 (as motor) | 4 x 22 AWG | 1510 mm | 0.55 A | 0.09 V | rear-right riser, rear top beam, toolhead umbilical |
| W15 | Hotend heater | HE (ferrule 1.0 mm2 (two 22 AWG)) | heater lead (crimp splice) | 4 x 22 AWG | 1480 mm | 2.5 A | 0.20 V | rear-right riser, rear top beam, toolhead umbilical; two wires per pole |
| W16 | Hotend thermistor | TH0 (JST-XH 2-pin) | NTC lead (JST-XH pair) | 2 x 22 AWG | 1530 mm | signal | - | rear-right riser, rear top beam, toolhead umbilical, apart from W15 |
| W17 | Part fan 5015 | FAN1 (JST-XH 2-pin) | fan lead (JST-XH pair) | 2 x 22 AWG | 1560 mm | 0.15 A | 0.02 V | rear-right riser, rear top beam, toolhead umbilical |
| W18 | Hotend fan 3010 | FAN2 (JST-XH 2-pin) | fan lead (JST-XH pair) | 2 x 22 AWG | 1560 mm | 0.06 A | 0.01 V | rear-right riser, rear top beam, toolhead umbilical |
| W19 | Klicky probe | PROBE (JST-XH 2-pin) | toolhead magnets (solder to screw or lug) | 2 x 22 AWG | 1540 mm | signal | - | rear-right riser, rear top beam, toolhead umbilical, apart from W15 |
| W20 | Board fans 2 x 3010 | FAN3 (JST-XH 2-pin) | both fans over the drivers, in parallel (fans' own leads) | 2 x 22 AWG | 150 mm | 0.12 A | - | on the board tray |
| W21 | USB data | TYPE-C (USB-C plug) | Klipper host (USB-A plug) | USB cable | 1500 mm | - | - | bought cable, 1.5 m, max 1.8 m |
| W22 | Bed cut-off loop, +24 V | HB, + pin (+24 V), and MOSFET IN+ (ferrule 0.5 mm2) | 115 C cut-off disc (insulated spade) | 2 x 22 AWG | 1050 mm | 0.1 A | 0.01 V | with W10: out to the disc and back, so the disc is in series with the control +24 V |
| W23 | Relay coil | MOSFET IN+ and MOSFET V- (ferrule 1.0 mm2 (IN+, with W22) and 2.5 mm2 (V-, with W07)) | relay 86 (+), 85 (-) (splice) | 2 x 22 AWG | 120 mm | 0.08 A | - | module to relay, front of the crossmember |
| W24 | Bed +24 V after the relay | relay 87 (relay socket lead) | MOSFET V+ (ferrule 4 mm2) | 12 AWG, red | 120 mm | 9.2 A | 0.01 V | lead of the relay socket. Lengthen it with 14 AWG if it is short |

Totals: 14 AWG 2.15 m per colour, 18 AWG 2.6 m, 22 AWG 36.1 m of single conductor. Free umbilical loop 570 mm (farthest nozzle corner is 421 mm from the anchor), free bed loop 370 mm (303 mm between its clamps at either end of the Z travel).
<!-- harness:end -->

### Gauge rules

| Use | Wire |
|---|---|
| Bed power, both sections | 14 AWG silicone, 200 C, fine strand |
| Mains and PE | 18 AWG, 300 V or better, 105 C. Black L, white N, green PE |
| 24 V to the board | 14 AWG silicone, **red +24 V, black 0 V**, with a 7.5 A fuse. Direct bed drive is excluded. |
| Hotend heater | 18 AWG, or two 22 AWG per pole. Never a single 22 AWG |
| Motors, fans, sensors, cut-off loop | 22 AWG silicone, fine strand, 200 C. **Not PVC** in the umbilical or the bed loop |

### Routing

- **Mains** stays at the left end of the PSU, between the inlet and terminals 1-3, under the printed `psu_terminal_cover`. Its barrier wall stands between screw 3 (earth) and screw 4 (-V). The screws are 9.5 mm apart and the wall sits midway between the two. The inlet's live tabs sit inside the closed box of `iec_inlet_mount`. Keep mains 10 mm away from all 24 V wiring.
- **Insulation between covers.** Reserve 150 mm of smooth, solid mains-rated tubing (at least 300 V, at most 7 mm OD) over W01b and W02. The wired model shows 148 mm including about 123 mm between inner faces. Verify the actual wall, temperature, abrasion and cable fit. Braid, split loom and an undocumented salvaged jacket cannot serve this function.
  - Both ends of the sleeve reach at least 10 mm inside a cover. No basic insulation may be visible from outside.
  - Use qualified strain relief and verify retention, edge protection and no contact load under pull. A cable tie alone is insufficient. Give PE more slack than L and N.
- **PSU position:** centred at X -85, Y 85 over the base crossmember, clear of the rear leadscrew.
- **Bed MOSFET module:** on `mosfet_mount`, front face of the base crossmember, centred at X 95, Y 47, Z 52.
- **Bed cut-off relay:** on the printed `bed_relay_mount`, front slot of the base crossmember, right of the module, at X 152-210. Two M5x8 with T-nuts hold the mount, one M5x10 with a nyloc nut holds the relay by its tab, and two rails stop it from turning. The socket points left, toward the module. Tie the wires to the two pairs of slots in the mount, so that the splices do not hang on the socket. The CAD models a common 28 mm cube relay: measure yours, and check that a loaded spool and the Z belt stay clear.
- **Wired variant.** The 24-link carrier concept replaces the free span with about 295 mm on a 35 mm radius. The free-loop instructions and 370 mm estimate apply only to the base design. Qualify actual wire bend limits, anchors and articulation before use.
- **Base bed loop.** Run W09, W10 and W22 along the right bottom beam to the rear-right column. Clamp them there with `bed_cable_clamp` at (215, 215, 210). The free loop runs to a second clamp on the **bed spine**, about 70 mm behind the frame centre. Leave a slack bend between that clamp and the solder pads, so the joints never flex.
- **Test the bed loop:** move the bed 0-300-0 mm fifty times by hand. The loop may not rest on the board or its fan at the bottom, or touch the rear leadscrew. Then check the bed resistance while you flex the loop.
- **Umbilical:** clamp it with `umbilical_mast_clamp` at the middle of the rear top beam and tie it to the post on `toolhead_backplate`. Bend radius at least 30 mm.
- Twist the heater wires together. Run the `TH0` and `PROBE` pairs on the other side of the sleeve.
- Move the toolhead to all four corners and the bed through full travel by hand. Nothing may pull tight or touch the belts.

### Terminations

- **Never tin a wire that goes under a screw.** Solder creeps under pressure, the joint loosens, heats up and can burn. Use ferrules, or fork terminals on the PSU.
- Ferrule sizes: 0.5 mm² for 22 AWG, 1.0 mm² for two 22 AWG, 2.5 mm² for 14 AWG.
- Tug every crimp. Retighten all power screws after the first hour of heating.
- Use fully insulated spades on all five tabs of the inlet and check their width against the tabs (4.8 or 6.3 mm).

## 5. Mains and protective earth

| PSU screw | Label | Wire |
|---|---|---|
| 1 | L | Black W01b, from switch tab 2 of the inlet: fused and switched |
| 2 | N | White |
| 3 | FG (earth) | Green |
| 4 | -V | **Leave empty.** It is the screw next to the mains barrier |
| 5, 6 | -V | Black: W06 from the board on 5, W07 from the bed module on 6 |
| 7, 8, 9 | +V | Red: W06 on 7, 8 free, W07 on 9 |

The Live path, with nothing in parallel to it:

```
cord L pin -> [T10A fuse] -> fused L tab --W01a--> switch tab 1 -> [rocker] -> switch tab 2 --W01b--> PSU screw 1 (L)
cord N pin ----------------> N tab ----------------------------W02-----------------------------> PSU screw 2 (N)
cord PE pin ---------------> PE tab --W03--> star point on the frame --W04-----------------------> PSU screw 3 (FG)
```

**Identify the five tabs of the inlet with a meter, not by their position.** Do this on the bench, with the fuse fitted and no wire connected:

- PE is the tab that beeps to the middle (earth) pin.
- L and N are the tabs that beep to the two flat pins. The one that goes open when you pull the fuse out is **fused L**. If neither does, the fuse sits elsewhere: stop.
- The other two tabs beep to each other with the rocker on, and to nothing with it off. They are switch 1 and switch 2, and either way round is fine.
- If your inlet has only three tabs, or the switch tabs beep to L or N, it is wired differently inside. Stop and work out the switch path first. If a tab lights the lamp of the rocker, it needs N as well: follow the maker's drawing.

1. **Fuse selection is open.** ELE-19 is a candidate only. A qualified reviewer must verify interrupt rating at the installation, fuse curve against measured inrush, holder rating, conductor protection and fault clearing before use. A T10A marking alone cannot establish these.
2. **Switch the live wire.** Fit W01a from the fused L tab to switch tab 1, and W01b from switch tab 2 to PSU screw 1. **Never run a wire from the fused L tab straight to the PSU:** the machine would run, but the rocker would not switch it off. Check with a meter from the L pin of the cord to PSU screw 1: closed with the switch on, open with it off.
3. **Voltage selector.** With the unit isolated and verified dead, have a qualified person match the switch and actual PSU input ranges to the measured local supply. Record the setting before closing the enclosure.
4. **PE star point:** an M5 screw on the rear bottom beam. Scrape the anodising to bare metal and use a serrated washer. The inlet's earth wire goes here first, then one wire to PSU screw 3.
5. **Bond every bar:** 12 green jumpers with M5 ring terminals link the 12 outer bars and the crossmember at **22 bare-metal points**. At each point scrape a 12 mm circle on the inner face of the bar, 40-50 mm from the corner, to bare aluminium. Stack an **M5x6** screw, the ring, a **serrated washer** and the bar, with a T-nut in the slot. Two rings may share a screw. Never clamp a ring against a printed part: the plastic insulates it and creeps loose.
6. **Target:** below 0.1 ohm from the earth pin of the cord to every bar and the PSU case. Subtract the resistance of your meter leads.
7. **24 V side:** do not link -V to earth on purpose. A desktop PC will usually do so through USB.

A mains-powered bed is outside this design. It would need its own earth wire and an SSR.

## 6. Bed MOSFET

### Recommended: external module

```
Heater circuit, 9.2 A, 14 AWG
PSU +V (9) --[15 A fuse]-- relay 30 | relay 87 -- V+  [ MOSFET ]  OUT+ ---- bed
PSU -V (6) -------------------------------------- V-  [ module ]  OUT- ---- bed

Control circuit, 0.1 A, 22 AWG
SKR Pico HB + pin (+24 V) ------[115 C cut-off disc]--+-- IN+  [ MOSFET module ]
                                                      +-- relay coil 86 (+) ... 85 (-) -- V-
SKR Pico HB - pin (switched) ---------------------------- IN-
```

- Load: 9.17 A on a 25 A module is 37%. If 220 W turns out to be the bed's hot rating, it draws about 12 A cold, or 48%.
- Terminal names differ between modules. Follow the marking on yours.
- Mount it on `mosfet_mount`, on the front of the crossmember, with clear air around the heatsink. Many heatsinks are live, so keep them off the frame.
- **Fuses.** The proposed 15 A branch fuse sees only 9.2 A under a stuck-on bed fault. Verify both DC branches against actual fault currents and the [LRS-350 hiccup response](https://www.meanwell.com/Upload/PDF/LRS-350/LRS-350-SPEC.PDF). Neither clearing time nor wire protection has been established.
- **Thermal cut-off:** 115 C, normally closed, manual reset, in series with the +24 V control wire from `HB`. When it opens, it removes the MOSFET input and the relay coil together.
- **Open hazard.** Even the insulated plate can settle below the disc threshold (about 103.6 C with copper PTC). A shorted MOSFET bypasses firmware control. Require independent, validated disconnection for both heaters.
- **DC switching is a hold.** Require documented DC breaking capacity for the actual disc, including the inductive coil and suppression. The AC rating does not establish this even at 0.1 A.
- **Relay.** Verify actual 24 V DC contact rating, socket rating and coil suppression polarity from the part drawing before any power is applied. Reverse polarity can short the supply through the diode. Do not use a battery to test for a short.
  - A broken coil circuit should release the relay. A mechanically detached but connected disc can remain closed.
  - Account for welded contacts and switching a live load during a fault.
  - Validate an independent heater disconnect with fault evidence before commissioning.
  - Require evidence for cap temperature, pad compression and clamp preload after hot soak and cycling. Plastic relaxation can isolate the sensor.
  - The firmware limit of 110 C coincides with the low end of the assumed 115 ±5 C disc range.
  - Plate equilibrium does not bound local hot spots or establish disc temperature.
  - A one-shot 115 C alloy fuse is not a substitute. Typical ones may only be held at about 85 C, so a 100 C bed ages them until they open.
- No change to printer.cfg is needed: `heater_pin: gpio21` stays.

### Direct bed drive excluded

No documented rating was found to qualify the board terminals and switching path for this load. Do not bypass the module.

## 7. Proposed commissioning checklist

**Blocked.** Do not energize this prototype. The [release gates](../docs/BUILD_REVIEW.md) require a qualified review of the installed equipment and a safe commissioning procedure.

### A. Unplugged, cord out of the wall

- [ ] PSU selector matches your mains voltage
- [ ] Inlet fuse and holder verified for actual supply, interrupt rating, inrush, conductor protection and fault current
- [ ] Link W01a fitted from the fused L tab to switch tab 1. No wire runs from the fused L tab to the PSU
- [ ] L and N in their outer sleeve, both ends inside the covers, no black or white insulation in sight
- [ ] PSU screw 4 empty. Red and black only on the 24 V side
- [ ] No tinned wire under any screw, no loose strands, every wire passes a tug test
- [ ] `psu_terminal_cover` and the closed `iec_inlet_mount` fitted. A finger cannot reach any mains metal
- [ ] Bed and umbilical cables clamped at both ends
- [ ] Cut-off pressed tight to the plate by its clamp, reset button pressed in
- [ ] Jumpers set as in section 3
- [ ] Polarity at `POWER` checked twice: red at the board corner (`+` under the board), black next to `HB` (`-`). Reversed power will destroy the board

| Measure | Expect |
|---|---|
| Earth pin to each frame bar and PSU case | below 0.1 ohm |
| L to earth, N to earth, switch on | open, above 1 Mohm |
| **Cord L pin to PSU screw 1, switch on, then off** | **closed (below 1 ohm), then open. If it stays closed, the switch is bypassed: do not plug in** |
| Cord N pin to PSU screw 2 | closed, below 1 ohm |
| L to N at the cord, switch off | open |
| +24 V to GND at `POWER` | not a short; reading climbs as capacitors charge |
| Hotend heater, unplugged from board | 9.6 ohm (60 W); 14.4 ohm means 40 W |
| Bed heater, unplugged from module | about 2.6 ohm |
| Cut-off loop W22, both ends unplugged | below 1 ohm. Open means the disc has tripped |
| Relay 30 to 87, no power | open |
| Relay suppression and harness polarity | Exact part drawing matches socket pinout and intended polarity. Reject uncertain or conflicting markings. |
| Heater wires to hotend block, bed wires to bed plate | open |
| Hotend and bed NTC at 25 C | about 100 kohm |
| Each motor cable at the board plug, order 2B-1B-1A-2A | pins 1-2 and pins 3-4 about 2-5 ohm, every other pair open |
| Probe attached / pressed / docked | closed / open / open |

### B. PSU alone, both blade fuses out, terminal cover on

- [ ] Plug in, switch on, green LED lights. Switch off: the LED must go out within a minute, with the cord still plugged in
- [ ] Measure 23.5 to 24.5 V at the supply side of a fuse holder. The trimmer is under the cover beside live terminals: leave it to a qualified person
- [ ] Switch off, unplug, wait for the LED to go out

### C. Board only, heaters and motors unplugged

- [ ] Connect `POWER`, switch on, power LED lights, nothing gets warm
- [ ] Klipper connects. Both sensors read room temperature
- [ ] `QUERY_PROBE` changes when you press the switch

### D. One load at a time, power off before each plug

- [ ] Fans: right fan reacts to each command, hotend fan starts above 50 C
- [ ] `STEPPER_BUZZ` for each motor. `stepper_x` turns the **rear-right** motor (B), `stepper_y` the **rear-left** motor (A). Each alone moves the head diagonally
- [ ] Relay test, bed cold: relay clicks when 24 V comes on. Power off, pull one spade off the disc, power on. The relay must stay silent, `V+` of the module must read 0 V and the bed must not heat. Power off, refit the spade
- [ ] Hotend to 50 C: `TH0` rises, `THB` does not
- [ ] Bed to 40 C: `THB` rises, `TH0` does not
- [ ] Emergency stop turns off both heaters
- [ ] Bed to 60 C for 10 minutes, then check every power terminal: below 60 C to the touch probe
- [ ] Home X and Y with a hand on the switch, then tune `driver_SGTHRS`
- [ ] Set the dock position, then home Z

Do not leave the printer unattended until it has finished several long prints. Keep a smoke alarm in the room.

## 8. Klipper host

- **PC (default):** one USB-C data cable. The PC must stay on for the whole print.
- **Pi Zero 2 W (optional):** 5 V and GND from the Raspberry Pi header, data through a USB OTG adapter to `TYPE-C`. Printer.cfg stays the same.

## Sources

- BTT SKR Pico pinout, manual and schematic: [github.com/bigtreetech/SKR-Pico](https://github.com/bigtreetech/SKR-Pico)
- [Klipper generic SKR Pico config](https://github.com/Klipper3d/klipper/blob/master/config/generic-bigtreetech-skr-pico-v1.0.cfg)
- [LRS-350-24 datasheet, distributor copy](https://www.led-card.com/PDF/LRS-350-24.pdf)
- Motor coil resistance, fan currents and wire resistance are typical values, not taken from these documents.
