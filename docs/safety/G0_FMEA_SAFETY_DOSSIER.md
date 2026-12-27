# G0-300 and G0-180: hardware FMEA and single-fault dossier

2026-12-27. Covers G0-300 (project folder `p300-corexy`, Rev 3.2) and G0-180 (`p180-mini`, Rev 1.1).

![Risk before and after mitigation](g0_fmea_matrix.png)

## Read this first

- **Neither machine has been built.** Every temperature, force and factor here is calculated or read from a data sheet. No failure rate comes from the field.
- **Neither machine is UL listed, CE marked or certified in any other way.** This is an engineering review by its own project. It does not claim conformity with any FMEA, functional safety or product safety standard.
- **Do not run either machine unattended.** Two failure modes have no automatic stop that you can rely on:
  1. **Hotend MOSFET stuck on, both machines (FM-02).** Nothing opens the 60 W circuit. Only pulling the plug does.
  2. **Bed stuck on in open air, G0-180 (FM-05).** The plate settles at 102 to 119 °C. The 117 °C cut-off may never open.
- **Not every electrical fault is stopped by hardware.** The [fault matrix](#single-fault-electrical-protection-matrix) marks each one that is not.
- A qualified person should check the mains wiring before first power.

## Result

| | Before | After |
|---|---:|---:|
| Highest RPN | 450 (FM-01) | **240 (FM-02)** |
| Rows at RPN 200 or more | 18 of 18 | 1 of 18 |
| Rows at RPN 100 or more | 18 of 18 | 3 of 18 |
| Rows with severity 9 or 10 | 10 of 18 | 8 of 18 |

The four highest after mitigation are FM-02 (240), FM-05 (168), FM-10 (135), FM-01 (96). FM-02 barely moves because no hardware was added for it.

**What does the stopping:** hardware that acts by itself in 3 rows, firmware in 3, a check by the builder in 10, and nothing automatic in 2. Most of this design's safety therefore rests on the [hold points](#hold-points) being done.

## How the scores work

RPN = S × O × D, each from 1 to 10. The scores are **engineering judgement**, set for this review. Use them to rank work, not as probabilities.

| Score | Severity S | Occurrence O: chance that the failure reaches the stated effect | Detection D: chance that it is missed first |
|---|---|---|---|
| 9-10 | Shock or fire possible | Expected in most builds | Nothing shows it, or only an alarm that nobody may see |
| 7-8 | Machine badly damaged, burn or pinch | Likely | Found by chance |
| 5-6 | Part replaced, print lost | Occasional | A check exists but can miss it |
| 3-4 | Quality or a harmless stall | Rare | A measured check finds it |
| 1-2 | Hardly noticed | Remote | Found for certain before it does harm |

- **Baseline** is the design before the listed mitigation. Where an audit rejected an earlier revision, it is that revision. Otherwise it is the same machine without the safeguard.
- **Mitigated** assumes that the design is built as documented **and that the check in the row is done**. Skip the check and the row goes back towards its baseline.
- **S falls only where a part limits the harm.** That is so in FM-01, FM-05 and FM-14.
- A severity of 9 or 10 needs its physical check whatever the RPN says.

## Summary

| ID | Machine | Failure mode | Before | After | What stops it |
|---|---|---|---:|---:|---|
| [FM-01](#fm-01) | G0-300 | Bed MOSFET fails shorted, bed stuck on | 450 | **96** | Hardware acts by itself |
| [FM-02](#fm-02) | G0-300, G0-180 | Hotend MOSFET fails shorted, heater stuck on | 270 | **240** | No automatic barrier |
| [FM-03](#fm-03) | G0-300, G0-180 | Thermistor open, shorted or off its seat | 252 | **54** | Firmware only |
| [FM-04](#fm-04) | G0-300 | Disc contacts arc or weld when breaking 9.2 A DC | 360 | **80** | Hardware acts by itself |
| [FM-05](#fm-05) | G0-180 | Bed output fails shorted in open air | 270 | **168** | No automatic barrier |
| [FM-06](#fm-06) | G0-300, G0-180 | Frame bars not connected to earth | 400 | **60** | Physical check by the builder |
| [FM-07](#fm-07) | G0-300 | PSU screw enters the case by more than 3 mm | 360 | **60** | Physical check by the builder |
| [FM-08](#fm-08) | G0-180 | Mains receptacle pressed or bent by the closed cover | 420 | **90** | Physical check by the builder |
| [FM-09](#fm-09) | G0-300, G0-180 | Rocker not in series with Live | 400 | **40** | Physical check by the builder |
| [FM-10](#fm-10) | G0-300, G0-180 | Short in the toolhead or bed cable | 315 | **135** | Physical check by the builder |
| [FM-11](#fm-11) | G0-300 | M5×40 idler shaft nut loose | 294 | **84** | Physical check by the builder |
| [FM-12](#fm-12) | G0-300 | Bed bearing clamp relaxes | 252 | **72** | Physical check by the builder |
| [FM-13](#fm-13) | G0-300, G0-180 | PTFE spray or thin oil on the screw | 210 | **63** | Physical check by the builder |
| [FM-14](#fm-14) | G0-180 | Repeated `G28 X` with Z unhomed walks the arm off its rail | 384 | **45** | Hardware acts by itself |
| [FM-15](#fm-15) | G0-300 | Probe wire broken, or probe left behind or dropped | 252 | **84** | Firmware only |
| [FM-16](#fm-16) | G0-180 | NPN jumper JP2 missing | 280 | **42** | Firmware only |
| [FM-17](#fm-17) | G0-300, G0-180 | TR8×8 screw supplied instead of TR8×2 | 336 | **32** | Physical check by the builder |
| [FM-18](#fm-18) | G0-300, G0-180 | Clone gear or hole spacing differs from the CAD | 210 | **45** | Physical check by the builder |

## Worksheet

### Mains and thermal

<a id="fm-01"></a>
#### FM-01: Bed MOSFET fails shorted, bed stuck on

| Field | |
|---|---|
| Subsystem | G0-300. Bed power, 220 W at 24 V |
| Physical effect | The bed draws its normal 9.2 A, so the 15 A fuse never blows. The plate settles at 92 to 124 °C in open air (calculated). A covered bed was not calculated. |
| Root cause | A MOSFET usually fails switched on. Firmware can only drop its gate, which no longer matters. |
| Baseline S / O / D | 10 / 5 / 9, **RPN 450**. Bed on the board output at 92 % of a reported 10 A, with a 130 °C cut-off that never opens. |
| Implemented mitigation | A 115 °C manual-reset disc under the plate feeds both the MOSFET input and the coil of a relay in the bed supply. When the disc opens, relay contact 30-87 cuts the 9.2 A. The module runs at 37 % of 25 A. |
| Mitigated S / O / D | 8 / 3 / 4, **RPN 96**. S falls because the disc or the bed's own heat loss caps the plate near 120 °C. O falls with the module load. D falls with the relay test. |
| Mandatory physical check | Relay test, bed cold: pull one spade off the disc, power on. The relay stays silent, module `V+` reads 0 V, the bed does not heat. Repeat every few months. |
| Residual risk | The disc opens at 110 to 120 °C. A stuck bed that settles lower than the real trip point never opens it: 103.6 °C if 220 W is the cold rating, 92 to 107 °C without foam. The hot-rated case settles at 119.4 °C, below a disc at its +5 °C limit. A welded relay together with a shorted MOSFET is also uncovered. |
| Evidence | [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) lines 253, 255, 260. [G0-300 AUDIT_WAVE3_ELECTRICAL.md](../../p300-corexy/docs/AUDIT_WAVE3_ELECTRICAL.md) line 102. [G0-300 ELECTRICAL_SAFETY_AUDIT.md](../../p300-corexy/docs/ELECTRICAL_SAFETY_AUDIT.md) line 177. [G0-300 ENGINEERING_ANALYSIS.md](../../p300-corexy/analysis/ENGINEERING_ANALYSIS.md) line 311 |

<a id="fm-02"></a>
#### FM-02: Hotend MOSFET fails shorted, heater stuck on

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. Hotend power, 60 W on `HE` |
| Physical effect | 60 W flows without control into the heater block, next to printed ASA parts and a PTFE sleeve. The final temperature is not calculated anywhere in the project. Treated as a fire and fume hazard. |
| Root cause | Same failure as FM-01, in the board's own output (gpio23). The project documents do not discuss it for the hotend. |
| Baseline S / O / D | 10 / 3 / 9, **RPN 270**. Same circuit. Load is 2.5 A. |
| Implemented mitigation | **None in hardware.** Klipper shuts down when the reading passes 300 °C (G0-300) or 295 °C (G0-180), but a shorted MOSFET ignores the command. The G0-300 7.5 A fuse does not see a fault at 2.5 A. The G0-180 has no 24 V fuse. |
| Mitigated S / O / D | 10 / 3 / 8, **RPN 240**. S and O do not move, because nothing opens the circuit. D gains one point for the shutdown message and the rule to stay with the printer. |
| Mandatory physical check | Never run unattended. Smoke alarm in the room, hand able to reach the plug. If the hotend keeps heating after a shutdown, pull the cord. |
| Residual risk | **Open design gap, highest mitigated RPN in this file.** To close it: a normally open contact in the `HE` +24 V wire, released by an over-temperature sensor on the heater block that does not depend on the board. This is a proposal. It is not designed, sourced or tested. |
| Evidence | [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) lines 73, 144. [G0-300 printer.cfg](../../p300-corexy/software/firmware/printer.cfg) line 160. [G0-180 printer.cfg](../../p180-mini/software/firmware/printer.cfg) line 139. [G0-180 ARCHITECTURE.md](../../p180-mini/ARCHITECTURE.md) line 91. [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) line 1043 |

<a id="fm-03"></a>
#### FM-03: Thermistor open, shorted or off its seat

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. Temperature sensing |
| Physical effect | Open or shorted: the reading leaves its range. Off its seat: the reading stays low while the heater runs at full power. |
| Root cause | Flexed wire, crushed bead, loose bed tape or splice. |
| Baseline S / O / D | 9 / 4 / 7, **RPN 252**. Heater under closed-loop control with no plausibility check. |
| Implemented mitigation | `min_temp` 0 and `max_temp` catch an open or short. `verify_heater` catches a loose sensor: 20 s window on both hotends, 120 s on the G0-300 bed, 240 s on the G0-180 bed. A healthy MOSFET then switches off. The bed cut-offs of FM-01 and FM-05 stand behind the bed only. |
| Mitigated S / O / D | 9 / 2 / 3, **RPN 54**. O and D fall because the check runs all the time. S stays: nothing limits the energy. |
| Mandatory physical check | Both sensors read about 100 kΩ at 25 °C and room temperature in Klipper. Heat the hotend to 50 °C, then the bed to 40 °C: only the right one rises. Send `M112`: both heaters stop. |
| Residual risk | Firmware only on the hotend. A sensor that reads plausibly but wrong is not caught. The G0-180 bed can run up to 4 minutes with a loose sensor. |
| Evidence | [G0-300 printer.cfg](../../p300-corexy/software/firmware/printer.cfg) lines 177, 199. [G0-180 printer.cfg](../../p180-mini/software/firmware/printer.cfg) lines 180, 181. [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) line 308. [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) line 934 |

<a id="fm-04"></a>
#### FM-04: Disc contacts arc or weld when breaking 9.2 A DC

| Field | |
|---|---|
| Subsystem | G0-300. Bed cut-off disc, KSD301 type |
| Physical effect | The only automatic bed protection stays closed when it is needed. The fault is hidden until then. |
| Root cause | The disc is sold with a 250 V AC rating. No figure for 9.2 A at 24 V DC was found. DC has no zero crossing to put out an arc. |
| Baseline S / O / D | 10 / 4 / 9, **RPN 360**. Disc in series with the bed's +24 V wire. |
| Implemented mitigation | The disc now breaks about 0.1 A in the control loop. The 9.2 A is broken by relay ELE-18. In normal use its contact closes while the MOSFET is off. A diode across the coil keeps its voltage spike out of `IN+`. |
| Mitigated S / O / D | 10 / 2 / 4, **RPN 80**. O falls with the current the disc breaks, from 9.2 A to about 0.1 A. D falls with the relay test. |
| Mandatory physical check | Read the relay case: 30 A or more **at 24 V DC**. If only an AC rating is printed, return it. Then run the relay test of FM-01. |
| Residual risk | The relay is an unbranded listing whose title says 40 A. Its DC rating is not proven until you read it. A trip while the bed is on makes it break the full 9.2 A. |
| Evidence | [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) lines 256, 257, 259. [G0-300 BOM.csv](../../p300-corexy/bom/BOM.csv) lines 44, 54. [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) line 88 |

<a id="fm-05"></a>
#### FM-05: Bed output fails shorted in open air

| Field | |
|---|---|
| Subsystem | G0-180. Bed power, 86 W on `HB` |
| Physical effect | The plate settles at 102 to 119 °C and stays there. The magnets are listed for 115 °C at most. A covered bed without a cut-off would reach 197 °C. |
| Root cause | The open bed loses 86 W to the room at about the temperature where the cut-off opens, so the balance point and the trip point overlap. |
| Baseline S / O / D | 10 / 3 / 9, **RPN 270**. Same bed with no cut-off, covered by a box or blanket. |
| Implemented mitigation | One-shot Microtemp G4A01117C in the red bed lead, rated 5 A at 24 V DC, opening at 112 to 117 °C. It opens in every covered case, with the plate at 129 °C at most. Bed power was held to 86 W, 36 % of the output's 10 A. |
| Mitigated S / O / D | 8 / 3 / 7, **RPN 168**. S falls because 86 W and the covered-bed trip cap the plate at 129 °C. D stays high because the open-air case trips nothing. |
| Mandatory physical check | **Never run unattended.** Meter through the red lead: the cut-off beeps, 6 to 7 Ω across the bed. Check the cut-off's temperature against the plate with a thermocouple before you trust 100 °C. |
| Residual risk | **Open.** In open air the cut-off may never open. A lower trip point is not available: this part is only rated to stay closed to 102 °C and the bed target goes to 100 °C. |
| Evidence | [G0-180 ENGINEERING_ANALYSIS.md](../../p180-mini/analysis/ENGINEERING_ANALYSIS.md) lines 115, 116. [G0-180 WIRING_AND_ELECTRONICS.md](../../p180-mini/electronics/WIRING_AND_ELECTRONICS.md) line 92. [G0-180 BOM.csv](../../p180-mini/bom/BOM.csv) line 30. [G0-180 printer.cfg](../../p180-mini/software/firmware/printer.cfg) line 172. [G0-180 ARCHITECTURE.md](../../p180-mini/ARCHITECTURE.md) line 141 |

<a id="fm-06"></a>
#### FM-06: Frame bars not connected to earth

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. Protective earth |
| Physical effect | If Live also touches a bar, the bar stays live. The mains fuse sees no fault current. |
| Root cause | Anodising and printed corner brackets both insulate. Bolting bars together does not earth them. |
| Baseline S / O / D | 10 / 5 / 8, **RPN 400**. Earth assumed through the brackets. |
| Implemented mitigation | G0-300: 12 green jumpers on 22 scraped points, serrated washers, one star point. G0-180: 5 bonds over beam, spine and tower. M5×6 screws, because longer ones hit the slot floor before they clamp. |
| Mitigated S / O / D | 10 / 2 / 3, **RPN 60**. O falls with the bonds. D falls only if the readings are taken. |
| Mandatory physical check | Earth pin of the plug to every bar and the PSU case: **below 0.1 Ω**. That is 14 readings on the G0-300 and 3 bars on the G0-180. Wiggle each jumper. Use a milliohm meter or a 4-wire test. |
| Residual risk | Nothing reports a jumper that loosens later. Most hand meters cannot resolve 0.1 Ω. Repeat every 3 months on the G0-180. The G0-300 documents set no interval: use the same. |
| Evidence | [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) lines 14, 229, 230. [G0-180 WIRING_AND_ELECTRONICS.md](../../p180-mini/electronics/WIRING_AND_ELECTRONICS.md) line 62. [G0-300 AUDIT_WAVE3_ELECTRICAL.md](../../p300-corexy/docs/AUDIT_WAVE3_ELECTRICAL.md) line 141. [G0-180 ASSEMBLY_MANUAL.md](../../p180-mini/docs/ASSEMBLY_MANUAL.md) line 292 |

<a id="fm-07"></a>
#### FM-07: PSU screw enters the case by more than 3 mm

| Field | |
|---|---|
| Subsystem | G0-300. PSU to `electronics_tray` |
| Physical effect | The screw tip nears live parts inside the LRS-350-24. It can put mains on the screw or short the supply. |
| Root cause | An M4×8 through the 5.0 mm tray enters 3.0 mm, or 3.4 mm at worst. Mean Well's limit is 3 mm. A thin print makes it worse. |
| Baseline S / O / D | 10 / 4 / 9, **RPN 360**. M4×8 with no washer. |
| Implemented mitigation | One 0.8 mm washer under each head: 2.2 mm in, 2.7 mm at worst. `verify_bom.py` and `verify_frame_z.py` both check the depth. The G0-180 avoids the fault: its cradle uses no screws into the case. |
| Mitigated S / O / D | 10 / 2 / 3, **RPN 60**. O falls with 0.8 mm of real margin. S stays: the hazard is mains. |
| Mandatory physical check | Before the PSU goes on, push the screw and washer through the bare tray and measure what sticks out: 2.2 mm nominal, **never 3 mm or more**. After fitting, L and N to the case read open. |
| Residual risk | Depends on the washer and on the printed thickness. A forgotten washer returns the row to its baseline. |
| Evidence | [G0-300 FASTENER_AND_ASSEMBLY_AUDIT.md](../../p300-corexy/docs/FASTENER_AND_ASSEMBLY_AUDIT.md) line 19. [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) line 754. [G0-300 frame.py](../../p300-corexy/cad/frame.py) line 373. [G0-300 verify_bom.py](../../p300-corexy/bom/verify_bom.py) line 212. [G0-180 ASSEMBLY_MANUAL.md](../../p180-mini/docs/ASSEMBLY_MANUAL.md) line 200 |

<a id="fm-08"></a>
#### FM-08: Mains receptacle pressed or bent by the closed cover

| Field | |
|---|---|
| Subsystem | G0-180. Mains bay in `mains_cover` |
| Physical effect | A bent terminal or cut insulation puts mains on a neighbour lead or a wall. |
| Root cause | The first bay left 9.1 mm behind the blades, so all five 20 mm receptacles ran into the wall. The inlet's own leads are not documented. |
| Baseline S / O / D | 10 / 6 / 7, **RPN 420**. Rev 1.0 cover, five of five receptacles clash. |
| Implemented mitigation | 24.05 mm behind every blade, 0 clashes with 5 receptacles, 3 forks and 8 wires modelled. Fully insulated receptacles are required. A 12 mm test finger stays 9.0 mm from live metal. |
| Mitigated S / O / D | 10 / 3 / 3, **RPN 90**. O halves, because the modelled fit has almost no reserve. D falls with the trial fit. |
| Mandatory physical check | **Cord unplugged:** fit the inlet, wires and cover. The cover closes without force and no receptacle is bent. Reject bare or partly covered receptacles. If it needs force, do not power it. |
| Residual risk | The PSU 2 lead passes a receptacle at 0.29 mm. That is safe only if both are insulated. A 21 mm receptacle already presses on the wall in the model. The real inlet has not been seen. |
| Evidence | [G0-180 P180_INDEPENDENT_AUDIT.md](../../p180-mini/docs/P180_INDEPENDENT_AUDIT.md) line 33. [G0-180 P180_AUDIT_WAVE2.md](../../p180-mini/docs/P180_AUDIT_WAVE2.md) lines 57, 60, 73. [G0-180 WIRING_AND_ELECTRONICS.md](../../p180-mini/electronics/WIRING_AND_ELECTRONICS.md) line 45. [G0-180 ASSEMBLY_MANUAL.md](../../p180-mini/docs/ASSEMBLY_MANUAL.md) line 63 |

<a id="fm-09"></a>
#### FM-09: Rocker not in series with Live

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. Inlet switch |
| Physical effect | The printer works, but the PSU stays live with the switch off. The emergency action "hand on the power switch" does nothing. |
| Root cause | G0-300: the rocker is a loose part with two tabs of its own. A wire from the fused L tab straight to the PSU bypasses it. G0-180: the seller's black lead is neutral, while black is Live in US practice. |
| Baseline S / O / D | 10 / 5 / 8, **RPN 400**. Old wire W01, fused L straight to PSU 1. |
| Implemented mitigation | G0-300: link W01a from fused L to switch tab 1, W01b from tab 2 to PSU 1. G0-180: prove each factory lead with a meter, then mark it black, white or green. |
| Mitigated S / O / D | 10 / 2 / 2, **RPN 40**. One meter reading finds it for certain. |
| Mandatory physical check | Plug L pin to PSU 1: **closed with the rocker on, open with it off.** If it stays closed, do not plug in. |
| Residual risk | The G0-300 switch breaks one pole. On a reversible plug that can be Neutral. Always unplug before opening a cover. |
| Evidence | [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) lines 226, 298. [G0-300 AUDIT_WAVE3_ELECTRICAL.md](../../p300-corexy/docs/AUDIT_WAVE3_ELECTRICAL.md) lines 51, 134. [G0-180 WIRING_AND_ELECTRONICS.md](../../p180-mini/electronics/WIRING_AND_ELECTRONICS.md) lines 30, 40 |

<a id="fm-10"></a>
#### FM-10: Short in the toolhead or bed cable

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. Moving 24 V cables |
| Physical effect | Strands touch at a flex point. The wire heats up inside its bundle. |
| Root cause | Bending at an unclamped end, stiff PVC wire, or a joint that carries the movement. |
| Baseline S / O / D | 9 / 5 / 7, **RPN 315**. No strain relief at either end of the cables. |
| Implemented mitigation | Fine-strand silicone wire and clamps at both ends. G0-300: 7.5 A fuse for the board, 15 A for the bed. G0-180: no blade fuses. The supply limits itself to about 12 A, and the bed cut-off does not react to current. |
| Mitigated S / O / D | 9 / 3 / 5, **RPN 135**. O falls with the clamps. D stays at 5: a partial short looks like a load. |
| Mandatory physical check | G0-300: move the bed 0 to 300 to 0 mm fifty times by hand, then check the bed resistance while you flex the loop. G0-180: move every axis to every end, no wire pulls or rubs. |
| Residual risk | A partial short below the fuse rating is not cleared on either machine. On the G0-180, 22 AWG toolhead wires sit behind a limit of about 12 A. The G0-300 guide does not allow a single 22 AWG pair for the hotend, but the G0-180 uses one (W14). |
| Evidence | [G0-300 ELECTRICAL_SAFETY_AUDIT.md](../../p300-corexy/docs/ELECTRICAL_SAFETY_AUDIT.md) line 142. [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) lines 174, 187, 253. [G0-180 ARCHITECTURE.md](../../p180-mini/ARCHITECTURE.md) line 91. [G0-180 WIRE_SCHEDULE.csv](../../p180-mini/electronics/WIRE_SCHEDULE.csv) line 15 |

### Mechanical and creep

<a id="fm-11"></a>
#### FM-11: M5×40 idler shaft nut loose

| Field | |
|---|---|
| Subsystem | G0-300. `front_tensioner_block`, 2 pieces |
| Physical effect | Creep factor falls from **1.51 to 0.77** (limit 1.38). The block slowly opens, belt tension fades and layers shift. Movement at the load grows from 0.19 to 1.08 mm. |
| Root cause | The clamped shaft braces the two ears of the block. With a loose nut the ears carry the belt alone. |
| Baseline S / O / D | 7 / 6 / 7, **RPN 294**. Nut tight only until the idler spins. |
| Implemented mitigation | M5 nyloc on the shaft, tightened until spacers and inner races are clamped solid. Block printed solid, on its side, with R3 roots. |
| Mitigated S / O / D | 7 / 3 / 4, **RPN 84**. O falls with the nyloc and the clear instruction. D falls with the 10 hour check. |
| Mandatory physical check | Stack clamped solid, idlers still spin. Check the nuts and both belt tensions after 10 print hours. |
| Residual risk | These are creep factors from assumed plastic strengths, not a measured life. At 40 % infill the factor is 1.17 even with a tight nut. Averaged over 1.5 mm instead of 2.25 mm it is 1.23, below the limit. |
| Evidence | [G0-300 ENGINEERING_ANALYSIS.md](../../p300-corexy/analysis/ENGINEERING_ANALYSIS.md) lines 13, 193, 194, 195. [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) lines 578, 1042 |

<a id="fm-12"></a>
#### FM-12: Bed bearing clamp relaxes

| Field | |
|---|---|
| Subsystem | G0-300. `bed_yoke_cap`, 3 pieces |
| Physical effect | Creep factor is **0.94** against a normal limit of 1.38. The cap loses preload. In the worst case a bed bearing rattles and prints show it. |
| Root cause | Four M3 screws at 0.2 N·m press about 1,330 N onto the bearing, at or above the assumed long-term limit across the layers. |
| Baseline S / O / D | 6 / 7 / 6, **RPN 252**. Rev 2 jaw, peak factor 0.73. |
| Implemented mitigation | Split cap, printed solid, 0.2 N·m limit, peak factor 3.74. With half the clamp gone, the grip is still 8.9 times what the bed needs. |
| Mitigated S / O / D | 6 / 3 / 4, **RPN 72**. The creep itself is expected. O rates the loss of the bearing, which needs far more relaxation. |
| Mandatory physical check | Tighten crosswise to 0.2 N·m. The rod passes under its own weight. Check the torque after 10 print hours, with the bed cold. |
| Residual risk | Accepted with a factor below the limit, because the load fades as the plastic relaxes. Long-term relaxation next to a 100 °C bed is not measured. |
| Evidence | [G0-300 AUDIT_WAVE3_MECHANICAL.md](../../p300-corexy/docs/AUDIT_WAVE3_MECHANICAL.md) lines 24, 28. [G0-300 ENGINEERING_ANALYSIS.md](../../p300-corexy/analysis/ENGINEERING_ANALYSIS.md) lines 38, 203. [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) lines 454, 1042 |

<a id="fm-13"></a>
#### FM-13: PTFE spray or thin oil on the screw

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. TR8×2 lead screws |
| Physical effect | Thread friction can fall below 0.088 and the screw stops locking. With power off the G0-300 bed sinks, or the G0-180 arm drops towards the bed. |
| Root cause | PTFE dry lube is a common choice for printers. Here friction is what holds the axis. |
| Baseline S / O / D | 7 / 5 / 6, **RPN 210**. No lubricant named. |
| Implemented mitigation | Both manuals and both `printer.cfg` files name NLGI #2 lithium grease and forbid PTFE. Greased brass on steel is 0.10 to 0.20. |
| Mitigated S / O / D | 7 / 3 / 3, **RPN 63**. O falls with the instruction, but the margin stays thin: 1.14 at the slippery end. |
| Mandatory physical check | G0-300: 1 kg on the bed at mid-height for 10 minutes, no movement. G0-180: let go of the arm and tap it, it stays. If PTFE got on, clean screw and nut with isopropyl alcohol, grease and test again. |
| Residual risk | Below 0.088 only the motor's detent torque holds. That is an assumed 22 N·mm on the G0-300. The documents claim no detent margin for the G0-180 arm. |
| Evidence | [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) lines 115, 514. [G0-300 ENGINEERING_ANALYSIS.md](../../p300-corexy/analysis/ENGINEERING_ANALYSIS.md) line 266. [G0-180 ENGINEERING_ANALYSIS.md](../../p180-mini/analysis/ENGINEERING_ANALYSIS.md) line 89. [G0-180 ASSEMBLY_MANUAL.md](../../p180-mini/docs/ASSEMBLY_MANUAL.md) lines 153, 157 |

### Kinematics and firmware

<a id="fm-14"></a>
#### FM-14: Repeated `G28 X` with Z unhomed walks the arm off its rail

| Field | |
|---|---|
| Subsystem | G0-180. Z homing |
| Physical effect | Each round after `M84` or a restart lifted the arm 8 mm. From Z 180 one lift put the carriage 5.7 mm past the rail end. It can come off and drop the arm. |
| Root cause | Height is unknown while Z is unhomed, so firmware cannot know that the arm is already at the top. |
| Baseline S / O / D | 8 / 6 / 8, **RPN 384**. Rev 1.0, 8 mm hop, no stop. |
| Implemented mitigation | `z_top_cap` stops the carriage at Z 181.3 with 1.0 mm of rail left. The hop is 2 mm at 0.35 A, about 95 N at stall. Its three M5 screws hold about 1,500 N by friction. A flag stops a second lift while the motor stays on. |
| Mitigated S / O / D | 3 / 5 / 3, **RPN 45**. S falls: the effect is now a harmless stall. O stays high because the stall is expected. The stop is a part, not code. |
| Mandatory physical check | Rail end **5.6 mm** below the top of the tower. Turn the screw by hand until the carriage meets the lip: about 1 mm of rail is left. Never run without `z_top_cap`. |
| Residual risk | With the rail resting on the tower foot, the carriage stops 3.4 mm past its end. A full-current stall reaches 217 N, where the audit estimates a factor of 2.0 for the `z_bracket` nut lobe, below the limit of 3. A real stall is not tested. |
| Evidence | [G0-180 P180_INDEPENDENT_AUDIT.md](../../p180-mini/docs/P180_INDEPENDENT_AUDIT.md) lines 52, 60. [G0-180 P180_AUDIT_WAVE2.md](../../p180-mini/docs/P180_AUDIT_WAVE2.md) lines 29, 83, 149. [G0-180 macros.cfg](../../p180-mini/software/firmware/macros.cfg) line 19 |

<a id="fm-15"></a>
#### FM-15: Probe wire broken, or probe left behind or dropped

| Field | |
|---|---|
| Subsystem | G0-300. Klicky probe |
| Physical effect | Without a probe signal the bed would rise until it meets the nozzle. |
| Root cause | Flexed W19 wire, weak or reversed magnet, wrong dock position. |
| Baseline S / O / D | 7 / 6 / 6, **RPN 252**. Open contact means "not pressed", no attachment check. |
| Implemented mitigation | Normally closed contact: broken wire, lost probe and pressed probe all read as triggered. `KLICKY_ATTACH` queries before and after pickup and stops with "not picked up" before `G28 Z`. Z does not home until `dock_calibrated` is True. |
| Mitigated S / O / D | 7 / 3 / 4, **RPN 84**. O falls because a broken wire is a safe state. D is 4 because of the shorted-wire gap. |
| Mandatory physical check | `QUERY_PROBE`: attached reads open, pressed or docked reads TRIGGERED. Test all three, then stay at the switch for the first homing. |
| Residual risk | **A shorted probe wire reads as attached and is still accepted by the shipped macros.** The bed would then rise into the nozzle, limited by the Z motor at 0.60 A. Fix: require a change from open to closed during pickup. |
| Evidence | [G0-300 WIRING_AND_ELECTRONICS.md](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md) line 126. [G0-300 macros.cfg](../../p300-corexy/software/firmware/macros.cfg) lines 27, 66, 106. [G0-300 AUDIT_WAVE2_MECHATRONICS.md](../../p300-corexy/docs/AUDIT_WAVE2_MECHATRONICS.md) line 106. [G0-300 AUDIT_WAVE3_SOFTWARE.md](../../p300-corexy/docs/AUDIT_WAVE3_SOFTWARE.md) line 62 |

<a id="fm-16"></a>
#### FM-16: NPN jumper JP2 missing

| Field | |
|---|---|
| Subsystem | G0-180. Inductive probe on `WD-DET` |
| Physical effect | The probe reads "open" for ever and the nozzle is driven into the bed. |
| Root cause | JP2 is a loose jumper on the board. Without it the signal never changes. |
| Baseline S / O / D | 7 / 5 / 8, **RPN 280**. Homing allowed straight after wiring. |
| Implemented mitigation | `_HOME_Z` stops with an error until `variable_probe_tested` is True. A broken signal wire reads TRIGGERED and stops homing as well. |
| Mitigated S / O / D | 7 / 2 / 3, **RPN 42**. O falls because the default state blocks the motion. |
| Mandatory physical check | Steel ruler under the probe: TRIGGERED. Ruler away: open. Only then set the flag. |
| Residual risk | The flag records what the builder says, not a measurement. A jumper lost later is not caught. |
| Evidence | [G0-180 WIRING_AND_ELECTRONICS.md](../../p180-mini/electronics/WIRING_AND_ELECTRONICS.md) lines 112, 113. [G0-180 macros.cfg](../../p180-mini/software/firmware/macros.cfg) lines 13, 108. [G0-180 ASSEMBLY_MANUAL.md](../../p180-mini/docs/ASSEMBLY_MANUAL.md) line 231 |

### Supply chain

<a id="fm-17"></a>
#### FM-17: TR8×8 screw supplied instead of TR8×2

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. TR8×2 lead screws |
| Physical effect | The screw needs a friction of 0.351 to lock and grease gives 0.10 to 0.20. The bed or arm drops when power goes. Z also moves four times too far. |
| Root cause | Both are sold as "T8" and look alike. 8 mm lead is the common one. |
| Baseline S / O / D | 8 / 6 / 7, **RPN 336**. Any 8 mm lead screw accepted. |
| Implemented mitigation | Both BOMs name 2 mm lead. Both manuals reject the part at incoming inspection. |
| Mitigated S / O / D | 8 / 2 / 2, **RPN 32**. One measurement decides it. |
| Mandatory physical check | Turn the nut 10 times: it moves **20 mm**. 80 mm means 8 mm lead: do not fit it. Then run the hold test of FM-13. |
| Residual risk | The G0-300 Eco budget option still lists TR8×8. It is a separate design with no CAD and is not covered here. |
| Evidence | [G0-300 ENGINEERING_ANALYSIS.md](../../p300-corexy/analysis/ENGINEERING_ANALYSIS.md) lines 262, 359. [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) line 75. [G0-180 ASSEMBLY_MANUAL.md](../../p180-mini/docs/ASSEMBLY_MANUAL.md) line 42. [G0-180 BOM.csv](../../p180-mini/bom/BOM.csv) line 10 |

<a id="fm-18"></a>
#### FM-18: Clone gear or hole spacing differs from the CAD

| Field | |
|---|---|
| Subsystem | G0-300, G0-180. HGX-Lite extruder |
| Physical effect | G0-300: gears bind or skip in the printed body, so extrusion is wrong. G0-180: the extruder does not bolt to its plate. |
| Root cause | The sellers publish no drawing. The CAD uses 18.66 mm between the filament gears (G0-300) and 34 mm between the foot holes (G0-180). |
| Baseline S / O / D | 5 / 7 / 6, **RPN 210**. Parts printed from the CAD values. |
| Implemented mitigation | Measuring is the first step of both manuals. G0-300: `GEAR_CD` in `toolhead.py`. G0-180: `EXTR_XY`. Correct the value, export again, then print. |
| Mitigated S / O / D | 5 / 3 / 3, **RPN 45**. O falls because the part is measured first. S stays: this costs parts and time. |
| Mandatory physical check | G0-300: **21.66 ±0.1 mm over both 3 mm pins**, both reduction stages 13.5 mm between centres, gear diameters ±0.15 mm. G0-180: measure the foot holes. |
| Residual risk | A second kit from the same seller can differ. Measure each kit. |
| Evidence | [G0-300 ASSEMBLY_MANUAL.md](../../p300-corexy/docs/ASSEMBLY_MANUAL.md) lines 100, 101. [G0-180 ASSEMBLY_MANUAL.md](../../p180-mini/docs/ASSEMBLY_MANUAL.md) line 47. [G0-180 CAD_ECO.md](../../p180-mini/cad/CAD_ECO.md) line 39 |

## Single-fault electrical protection matrix

One fault at a time, everything else healthy. **Only hardware counts here.** Firmware is named in the last column where it helps.

- **Covered:** hardware stops the fault or keeps it from doing harm.
- **Partly:** hardware acts in some cases, or the fault stays hidden.
- **NONE:** no hardware layer.

| # | Fault | G0-300 hardware layer | | G0-180 hardware layer | | What is left |
|---:|---|---|---|---|---|---|
| 1 | Live touches a frame bar or the PSU case | Earth bonds, then the T10A 250 V slow-blow fuse | Covered | Earth bonds, then the T5A 250 V slow-blow fuse | Covered | Holds only while every bond reads below 0.1 Ω. The resistance of the house wiring is not checked here. Make the first power-up on an RCD or GFCI outlet. |
| 2 | Earth wire or jumper lost | None that acts. The V-0 covers and the sleeve over L and N keep Live off the frame | Partly | None that acts. `mains_cover` keeps Live off the frame | Partly | No shock from this fault alone, but nothing reports it. The next mains fault is then live on the frame. |
| 3 | Live shorts to Neutral | T10A fuse | Covered | T5A fuse | Covered | Fuse type matters. Do not use the fuse that comes with the inlet. |
| 4 | Mains wire reaches the 24 V side of the PSU terminals | 3 mm wall between screws 3 and 4, screw 4 empty, sleeve on L and N | Covered | Wall between pins 3 and 4, pin 4 empty | Covered | Prevents the fault, does not clear it. 24 V minus is not earthed on purpose. Isolation inside the PSU is Mean Well's and is not checked here. |
| 5 | Rocker fails closed or is bypassed | None. Fuse and covers still work | **NONE** | None. Fuse and cover still work | **NONE** | Pull the cord. The switch is not an isolator. |
| 6 | Dead short in the bed supply | 15 A blade fuse | Covered | PSU limits itself to about 12 A. No fuse | Partly | G0-180: whether the supply shuts off or holds its limit into this short is not stated in the project. |
| 7 | Dead short in the board or toolhead wiring | 7.5 A blade fuse | Covered | PSU limits itself to about 12 A. No fuse | Partly | A partial short below the limit looks like a load on both machines. G0-180 toolhead wires are 22 AWG. |
| 8 | Bed MOSFET shorted on | 115 °C disc opens relay contact 30-87 | Partly | One-shot 117 °C cut-off in the bed lead | Partly | G0-300: opens only if the plate passes the real trip point, 110 to 120 °C. G0-180: opens in every covered case. In open air the plate settles at 102 to 119 °C and it may never open. |
| 9 | Bed thermistor reads low, heater held on | Same disc and relay | Partly | Same one-shot cut-off | Partly | Same limits as the row above. Firmware normally acts first. |
| 10 | Cut-off disc or relay contact welded | The MOSFET still switches the bed off | Partly | One-shot part, no contact that resets | n/a | Hidden fault. Only the relay test finds it. Welded relay and shorted MOSFET together: nothing stops the bed. |
| 11 | Break in the cut-off loop or relay coil wire | Relay drops out, bed off | Covered | Bed circuit open, bed off | Covered | Fails safe. |
| 12 | **Hotend MOSFET shorted on** | None. The 7.5 A fuse does not see 2.5 A | **NONE** | None. No 24 V fuse | **NONE** | **Open design gap.** Firmware reports it but cannot stop it. Pull the cord. |
| 13 | Hotend thermistor loose or reading low | None | **NONE** | None | **NONE** | Firmware only: `verify_heater`, 20 s window. It needs a working MOSFET. |
| 14 | Board or firmware hangs with a heater on | Bed: disc and relay. Hotend: none | Partly | Bed: one-shot cut-off. Hotend: none | Partly | Hotend uncovered. The bed has the limits given above. |
| 15 | `POWER` connected the wrong way round | None. The board is destroyed | **NONE** | None. The board is destroyed | **NONE** | Property damage. Check polarity twice with a meter before the plug goes in. |
| 16 | Relay coil diode reversed | 7.5 A fuse blows at power-on | Covered | No relay | n/a | Find it first with the 9 V battery test. |

| Count | Covered | Partly | NONE | Does not apply |
|---|---:|---:|---:|---:|
| G0-300 | 7 | 5 | 4 | 0 |
| G0-180 | 4 | 6 | 4 | 2 |

### Why the G0-300 bed relay works with a shorted MOSFET

```
Power    PSU +V 9 --[15 A fuse]-- relay 30 | 87 -- V+ [MOSFET module] OUT -- bed
Control  HB +24 V --[115 °C disc]--+-- MOSFET IN+
                                   +-- relay coil 86 ... 85 -- PSU -V
```

The relay contact is in series with the MOSFET, and its coil does not depend on the MOSFET or on firmware. When the disc opens, the coil loses its supply and the contact opens the 9.2 A. A broken loop wire, a pulled disc or a lost coil supply does the same.

**Its limit is temperature, not wiring.** These are the project's calculated end temperatures for a stuck-on G0-300 bed, against a disc that opens somewhere between 110 and 120 °C:

| Bed | Settles at | Does the disc open? |
|---|---:|---|
| Foam, constant 220 W | 123.8 °C | Yes, with 3.8 °C to spare at the upper limit |
| Foam, 220 W is the hot rating | 119.4 °C | Only if this disc trips below 119.4 °C |
| Foam, 220 W is the cold rating | 103.6 °C | No |
| No foam | 92 to 107 °C | No |

Where the disc stays closed, the bed remains on at that temperature until someone switches it off.

## Residual risks

1. **Hotend stuck on, both machines.** No hardware stop. The end temperature is unknown.
2. **G0-180 bed stuck on in open air.** Settles at 102 to 119 °C, above the 115 °C given for its magnets at the upper end. **Never run it unattended.**
3. **G0-300 bed stuck on below the disc's trip point.** See the table above.
4. **Welded G0-300 relay plus shorted MOSFET.** Hidden first fault, found only by the relay test.
5. **G0-180 has no 24 V fuse.** Its supply limits itself to about 12 A.
6. **Earth bonds can loosen without a sign.** Repeat the readings.
7. **A shorted Klicky wire on the G0-300** reads as an attached probe.
8. **Unproven bought parts:** the DC rating of the relay, the G0-180 inlet (no approval mark stated) and its receptacles, HGX-Lite sizes.
9. **Creep factors rest on assumed plastic strengths.** FM-11 and FM-12 have not been tested.

## Hold points

Stop at each one until it passes.

| | Machine | When | Pass | Rows |
|---|---|---|---|---|
| H1 | Both | Before mains | Earth pin to every bar and the PSU case below 0.1 Ω (14 readings on the G0-300, 3 bars on the G0-180) | FM-06 |
| H2 | Both | Before mains | Plug L pin to PSU 1: closed with the rocker on, open with it off | FM-09 |
| H3 | G0-180 | Before mains | Trial fit of `mains_cover`, cord unplugged. Closes without force, all receptacles fully insulated | FM-08 |
| H4 | G0-300 | Before mains | M4×8 with 0.8 mm washer sticks out of the bare tray by 2.2 mm, never 3 mm or more | FM-07 |
| H5 | G0-300 | Before the bed heats, then every few months | Relay case reads 30 A or more at 24 V DC. Relay test with one disc spade pulled: silent, `V+` at 0 V | FM-01, FM-04 |
| H6 | Both | Every print | Someone is present. Smoke alarm in the room, plug within reach | FM-02, FM-05 |
| H7 | G0-180 | Before Z moves under power | Z rail end 5.6 mm below the tower top. Carriage meets `z_top_cap` with about 1 mm of rail left | FM-14 |
| H8 | Both | Before Z homes | Probe changes state by hand: attached and pressed (G0-300), steel ruler (G0-180) | FM-15, FM-16 |
| H9 | Both | Incoming parts | Lead screw: 10 turns move 20 mm. HGX-Lite measured before its parts are printed | FM-17, FM-18 |
| H10 | Both | After Z assembly | G0-300: 1 kg for 10 minutes, no movement. G0-180: arm stays when released and tapped | FM-13 |
| H11 | Both | After 10 print hours | G0-300: idler shaft nuts, yoke caps at 0.2 N·m, cut-off pressure, power screws. G0-180: tower, `z_bracket`, `z_top_cap` and motor mounts | FM-11, FM-12, FM-14 |

## Open actions

| Priority | Action | Closes |
|---:|---|---|
| 1 | Design an independent over-temperature stop for both hotends | FM-02 |
| 2 | Require an open-to-closed change during Klicky pickup in `macros.cfg` | FM-15 |
| 3 | Add a 24 V fuse for the G0-180 board feed, or show by test that the supply shuts off into a 22 AWG short | FM-10 |
| 4 | Measure the G0-300 bed cold and record which row of the table above applies | FM-01 |
| 5 | Check the `z_bracket` nut lobe at 217 N, as audit wave 2 asked | FM-14 |

## Conflicts found in the project documents

| Where | Conflict | Used here |
|---|---|---|
| [G0-300 ENGINEERING_ANALYSIS.md](../../p300-corexy/analysis/ENGINEERING_ANALYSIS.md), lines 309, 310 and 365 | Says that the cut-off sits in the bed's +24 V line and that its DC rating is open. The wiring guide, wire schedule and audit wave 3 put it in the 0.1 A control loop | Control loop. The analysis text is out of date |
| [G0-300 wiring guide](../../p300-corexy/electronics/WIRING_AND_ELECTRONICS.md), line 336 | Forbids unattended use only "until it has finished several long prints". The manual, line 1043, forbids it always | Always. FM-02 does not get better with print hours |
| Published copy in `publish/p-series` | Its wire schedule still gives W04, the PSU earth wire, as 280 mm. The project now uses 310 mm through a separate path in the rear slot, which closed audit item P1-2 | 310 mm. Update the published copy |

## Rebuild

`tools/fmea_data.py` holds every score and text. `tools/build_dossier.py` writes this file and stops if a cited line no longer says what is claimed. `tools/build_figure.py` draws the image from the same data.
