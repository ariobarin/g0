# P300 CoreXY software

Slicer, G-code analyzer, simulator, printer controller and Klipper configuration for the
P300 (300 x 300 x 300 mm, CoreXY, BTT SKR Pico v1.0).

## Quick start

Run from this folder. Needs Python 3.11+ and `pip install -r requirements.txt`.

```
python demo_calibration_cube.py                       # slice, check, simulate and preview two models
python -m p300_studio.cli slice part.stl --preview    # part.gcode + part_preview.html
python -m p300_studio.cli analyze part.gcode          # limits, time, filament, motor speed
python -m p300_studio.cli simulate part.gcode         # print on the virtual P300
python -m p300_studio.cli preview part.gcode          # viewer for G-code from any slicer
python -m p300_studio.cli send part.gcode --moonraker http://PRINTER:7125
python -m pytest
```

All settings are in `p300.yaml`; pass a copy with `-c my.yaml`. `send` refuses files that fail
the safety checks unless `--force` is given.

## Contents

| Path | Purpose |
|---|---|
| `p300_studio/machine_config.py` | machine and slicing settings, YAML, validation |
| `p300_studio/geometry.py` | polygon booleans, offsets and clipping (numpy only) |
| `p300_studio/slicer.py` | STL to G-code: walls, solid shells, rectilinear / grid / gyroid infill |
| `p300_studio/gcode_engine.py` | parser, CoreXY kinematics, lookahead planner, safety validator |
| `p300_studio/controller.py` | job control, simulator, serial and Moonraker transports |
| `p300_studio/web_preview.py` | self-contained HTML viewer |
| `firmware/printer.cfg`, `macros.cfg` | Klipper configuration |
| `firmware/orca_p300_profile.json` | OrcaSlicer printer preset |
| `firmware/prusa_p300_profile.ini` | the same for PrusaSlicer, which cannot read the Orca file |

## Before the first power-up

1. **Bed heater.** Let the HB output switch an external 25 A MOSFET module, with a fuse, and a
   relay in the bed supply that a 115 C cut-off under the bed releases (wiring guide, section 6). The 220 W bed draws 9.2 A, or about 12 A cold if 220 W is its hot
   rating, and BTT publishes no limit for HB.
2. **Values taken from `bom/` and `cad/`** (tests compare the ones marked *):
   - X0 Y0 is the front left corner of the print area, CAD (-150, -177).
   - X and Y home without switches at the rear right. The CAD stops are at about X301 and Y311,
     so Y may travel to 311 to reach the probe dock. Fit the DIAG jumpers for X and Y and leave
     the X-STOP and Y-STOP sockets empty.
   - Klicky probe 24.4 mm behind the nozzle*, dock at X32 Y308.6*.
   - Four M3 bed screws on a 240 mm square*, used by `SCREWS_TILT_CALCULATE`.
   - HGX-Lite extruder, 44:10 and 37:17, rotation distance 53.5*.
   - TR8x2 screws driven 1:1, 2 mm per motor turn* (1600 steps/mm). One motor turns all three, so
     the firmware cannot tilt the bed. Z is limited to 10 mm/s and 100 mm/s².
3. **Values that are assumptions:** motor currents (X/Y 0.8 A, Z 0.6 A, extruder 0.55 A),
   Generic 3950 thermistors, `driver_SGTHRS` 90, and all PID values.
4. **Klicky dock.** Homing Z and `PRINT_START` refuse to run until the dock position has been
   checked and `variable_dock_calibrated: True` is set in `macros.cfg`.
   After restart, M84, M18 or idle, manually verify the probe is docked, the work area
   is clear and the bed has at least 20 mm of unobstructed downward travel. Enter the
   measured travel in mm on the first home, e.g. `G28 C100` for 100 mm or `G28 X C100`
   for X commissioning. The first home lowers the bed 15 mm once. Never bake C into a
   slicer. An open probe wire can mimic docking. Home Z before starting a print.
   Even `G28 Y` seeks X first to clear the probe pickup lane. Use `MESH=0` only with a saved default mesh.
   `tests/test_homing_macros.py` runs these macros on a small model of Klipper.
5. **Tune:** `driver_SGTHRS`, PID (`PID_CALIBRATE`), probe `z_offset` (`PROBE_CALIBRATE`),
   extruder `rotation_distance`, input shaper (the shipped frequencies are estimates).
6. Klipper shuts down when a heater *reaches* `max_temp` (300 / 110 C). `PRINT_START` refuses
   targets above 290 / 100 C, and `bed_temp_max` in `p300.yaml` is 100 C.

**The bed stays up without motor power** as long as the TR8x2 thread friction is above 0.088. Greased
brass on steel is 0.10 to 0.20, so the margin is thin at the low end: test it by hand with the power
off, and do not use PTFE lubricants. `PRINT_END` and the idle timeout still lower the bed to Z280.

**Acceleration is 4300 mm/s² with an MZV shaper at 56 / 41 Hz.** Both frequencies are predictions from
`analysis/fea_structural.py`. Measure with an ADXL345 and `SHAPER_CALIBRATE`, then replace them.

### Building from `BOM_BUDGET_300.csv` instead

These files describe the machine in `cad/` and `BOM.csv`. The budget parts need at least:

| Setting | Change |
|---|---|
| `[extruder]` | delete `gear_ratio`, `rotation_distance` about 33.5; YAML `e_gear_ratio: 1`, `e_rotation_distance: 33.5` |
| Z screws | the budget list has TR8x8: `rotation_distance: 8`, YAML `z_lead: 8`. They do not hold the bed without power |
| Hotend limit | 240 C or less with a PTFE-lined hotend: `max_temp`, `nozzle_temp_max` |
| Flow and retraction | much lower `max_volumetric_speed`, longer retraction for the Bowden tube |
| Travel limits, probe offset, dock, bed screws | measure again; the carriage is different |

## Limits

- The slicer has no supports, bridge settings, or thin-wall and gap filling. It warns about
  overhangs and walls that are too thin. Use OrcaSlicer for such parts.
- Print times leave out heating, homing and probing. They were 0.4 to 2.4 % below Klipper's own
  planner in the cases compared.
- An SKR Pico running Klipper does not accept G-code on USB. Print through Moonraker. `--port`
  is for Marlin or for Klipper's pseudo-terminal.
- The simulator's heat capacities and losses are estimates.
