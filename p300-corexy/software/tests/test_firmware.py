"""Keeps printer.cfg, macros.cfg, the slicer profiles and p300_studio consistent."""

import configparser
import csv
import json
import re

import pytest

from conftest import SOFTWARE
from p300_studio.gcode_engine import expand_print_end, purge_line_gcode
from p300_studio.machine_config import P300Config

FIRMWARE = SOFTWARE / "firmware"

# BTT "SKR Pico V1.0-PIN" drawing / Klipper generic-bigtreetech-skr-pico-v1.0.cfg
PINS = {
    "stepper_x": {"step_pin": "gpio11", "dir_pin": "gpio10", "enable_pin": "gpio12"},
    "stepper_y": {"step_pin": "gpio6", "dir_pin": "gpio5", "enable_pin": "gpio7"},
    "stepper_z": {"step_pin": "gpio19", "dir_pin": "gpio28", "enable_pin": "gpio2"},
    "extruder": {"step_pin": "gpio14", "dir_pin": "gpio13", "enable_pin": "gpio15",
                 "heater_pin": "gpio23", "sensor_pin": "gpio27"},
    "heater_bed": {"heater_pin": "gpio21", "sensor_pin": "gpio26"},
    "fan": {"pin": "gpio17"},
    "heater_fan hotend_fan": {"pin": "gpio18"},
    "controller_fan electronics_fan": {"pin": "gpio20"},
    "probe": {"pin": "gpio22"},
    "neopixel board_led": {"pin": "gpio24"},
    "tmc2209 stepper_x": {"uart_pin": "gpio9", "tx_pin": "gpio8", "uart_address": "0",
                          "diag_pin": "gpio4"},
    "tmc2209 stepper_y": {"uart_pin": "gpio9", "tx_pin": "gpio8", "uart_address": "2",
                          "diag_pin": "gpio3"},
    "tmc2209 stepper_z": {"uart_pin": "gpio9", "tx_pin": "gpio8", "uart_address": "1"},
    "tmc2209 extruder": {"uart_pin": "gpio9", "tx_pin": "gpio8", "uart_address": "3"},
}


def load(name):
    """Same parser settings as Klipper's configfile.py, but duplicates are errors."""
    parser = configparser.RawConfigParser(strict=True, inline_comment_prefixes=(";", "#"))
    parser.read(FIRMWARE / name, encoding="utf-8")
    return parser


def gear_ratio(text):
    ratio = 1.0
    for pair in text.split(","):
        driven, driving = pair.split(":")
        ratio *= float(driven) / float(driving)
    return ratio


@pytest.fixture(scope="module")
def printer():
    return load("printer.cfg")


@pytest.fixture(scope="module")
def macros():
    return load("macros.cfg")


def test_pinout(printer):
    for section, pins in PINS.items():
        for key, pin in pins.items():
            assert printer[section][key].lstrip("^!~") == pin, (section, key)


def test_no_pin_is_used_twice(printer):
    seen = {}
    for section in printer.sections():
        for key, value in printer[section].items():
            match = re.fullmatch(r"[\^!~]*(gpio\d+)", value)
            if match and key not in ("uart_pin", "tx_pin"):  # the UART is a shared bus
                assert match[1] not in seen, (section, seen.get(match[1]))
                seen[match[1]] = section


def test_sensorless_homing(printer):
    for axis in "xy":
        stepper, driver = printer[f"stepper_{axis}"], printer[f"tmc2209 stepper_{axis}"]
        assert stepper["endstop_pin"] == f"tmc2209_stepper_{axis}:virtual_endstop"
        assert float(stepper["homing_retract_dist"]) == 0
        assert 0 < int(driver["driver_SGTHRS"]) <= 255
        assert "hold_current" not in driver


def test_machine_limits_match_the_studio(printer):
    m = P300Config().machine
    p = printer["printer"]
    assert p["kinematics"] == "corexy"
    assert float(p["max_velocity"]) == m.max_velocity
    assert float(p["max_accel"]) == m.max_accel
    assert float(p["max_z_velocity"]) == m.max_z_velocity
    assert float(p["max_z_accel"]) == m.max_z_accel
    assert float(p["square_corner_velocity"]) == m.square_corner_velocity
    for axis, size in (("x", m.bed_x), ("y", m.bed_y)):
        s = printer[f"stepper_{axis}"]
        assert float(s["position_min"]) == 0
        assert float(s["position_max"]) >= size  # Y goes further, to the probe dock
        assert float(s["position_endstop"]) == float(s["position_max"])
        assert float(s["rotation_distance"]) == m.xy_rotation_distance
    z = printer["stepper_z"]
    screw, motor = (float(v) for v in z["gear_ratio"].split(":"))
    assert float(z["rotation_distance"]) * motor / screw == m.z_travel_per_motor_rev
    assert float(z["position_max"]) == m.bed_z
    e = printer["extruder"]
    assert float(e["rotation_distance"]) == m.e_rotation_distance
    assert gear_ratio(e["gear_ratio"]) == pytest.approx(m.e_gear_ratio, rel=1e-6)
    assert float(e["max_temp"]) == m.nozzle_temp_max
    assert float(e["min_extrude_temp"]) == m.min_extrude_temp
    assert float(e["max_extrude_only_velocity"]) == m.max_e_velocity
    assert float(printer["heater_bed"]["max_temp"]) - 10 == m.bed_temp_max == 100  # highest target


def test_rev3_safety_values(printer, macros):
    assert printer["screws_tilt_adjust"]["screw_thread"] == "CCW-M3"  # the bed screw enters from above
    assert float(printer["verify_heater heater_bed"]["check_gain_time"]) >= 120
    assert float(printer["heater_bed"]["max_temp"]) <= 110
    assert float(printer["printer"]["max_accel"]) == P300Config().slicing.travel_accel == 4300
    start = macros["gcode_macro PRINT_START"]["gcode"]
    assert "heater_bed.max_temp - 10" in start and "extruder.max_temp - 10" in start


def test_z_drive_is_self_locking_tr8x2(printer):
    z = printer["stepper_z"]
    assert float(z["rotation_distance"]) == 2 and gear_ratio(z["gear_ratio"]) == 1
    assert P300Config().machine.z_steps_per_mm == 200 * int(z["microsteps"]) / 2 == 1600
    for key in ("homing_speed", "second_homing_speed"):
        assert float(z[key]) <= float(printer["printer"]["max_z_velocity"]) == 10


def test_acceleration_fits_the_input_shaper(printer):
    """The smoothing limit of an MZV shaper grows with the square of its frequency."""
    shaper = printer["input_shaper"]
    assert shaper["shaper_type"] == "mzv"
    slowest = min(float(shaper["shaper_freq_x"]), float(shaper["shaper_freq_y"]))
    limit = 4900 * (slowest / 41) ** 2  # analysis/fea_structural.py: 4900 mm/s^2 at 41 Hz
    slicing = P300Config().slicing
    assert max(float(printer["printer"]["max_accel"]), slicing.travel_accel, slicing.print_accel) <= limit


WIRES = SOFTWARE.parent / "electronics" / "WIRE_SCHEDULE.csv"


@pytest.mark.skipif(not WIRES.exists(), reason="electronics folder not present")
def test_motor_currents_agree_with_the_wire_schedule(printer):
    with WIRES.open(encoding="utf-8", newline="") as fh:
        current = {row["To"].split(",")[0]: float(row["Current_A"]) for row in csv.DictReader(fh)}
    for motor, section in (("Motor B", "stepper_x"), ("Motor A", "stepper_y"), ("Motor Z", "stepper_z"),
                           ("NEMA14", "extruder")):
        assert current[motor] == float(printer[f"tmc2209 {section}"]["run_current"]), motor
    assert current["Motor Z"] == 0.60


@pytest.mark.skipif(not WIRES.exists(), reason="electronics folder not present")
def test_each_corexy_motor_plugs_into_the_socket_of_its_kinematic_axis():
    """stepper_x turns for X + Y, which is belt B on the rear right motor. '!' on dir_pin cannot repair a swap."""
    with WIRES.open(encoding="utf-8", newline="") as fh:
        socket = {row["From"]: row["To"] for row in csv.DictReader(fh)}
    assert socket["X"] == "Motor B, rear right"
    assert socket["Y"] == "Motor A, rear left"


def test_mesh_is_reachable(printer):
    mesh, probe = printer["bed_mesh"], printer["probe"]
    assert mesh["probe_count"] == "7, 7"
    offsets = float(probe["x_offset"]), float(probe["y_offset"])
    for corner in ("mesh_min", "mesh_max"):
        for value, offset in zip(map(float, mesh[corner].split(",")), offsets):
            assert 0 <= value <= 300 and 0 <= value - offset <= 300
    assert "bed_tilt" not in printer  # Klipper refuses it next to bed_mesh


SPECS = SOFTWARE.parent / "bom" / "component_specs.json"
TOOLHEAD = SOFTWARE.parent / "cad" / "toolhead.py"


@pytest.mark.skipif(not SPECS.exists(), reason="BOM folder not present")
def test_agrees_with_the_bom(printer):
    specs = json.loads(SPECS.read_text(encoding="utf-8"))
    gears = specs["extruder_gears"]
    assert printer["extruder"]["gear_ratio"] == ", ".join(f"{a}:{b}" for a, b in gears["gear_ratio"])
    assert float(printer["extruder"]["rotation_distance"]) == gears["klipper_rotation_distance_start"]
    assert float(printer["stepper_z"]["rotation_distance"]) == specs["leadscrew"]["lead"]
    assert int(P300Config().machine.pulley_teeth) == specs["pulley_20t"]["teeth"]
    # Screw positions: the bed is centred on the print area, the probe has to be over the screw
    offset = float(printer["probe"]["y_offset"])
    section = printer["screws_tilt_adjust"]
    screws = {tuple(map(float, section[f"screw{k}"].split(","))) for k in range(1, 5)}
    holes = specs["heated_bed"]["mount_holes_relative"]
    assert screws == {(150.0 + x, round(150 + y - offset, 6)) for x, y in holes}


@pytest.mark.skipif(not (SPECS.exists() and TOOLHEAD.exists()), reason="CAD folder not present")
def test_agrees_with_the_cad(printer, macros):
    text = TOOLHEAD.read_text(encoding="utf-8")
    dock = [float(v) for v in re.search(r"^DOCK_X, DOCK_Y = (.+?), (.+?)$", text, re.M).groups()]
    probe_y = float(re.search(r"^KLICKY_W = ([\d.]+)", text, re.M)[1])
    bed = json.loads(SPECS.read_text(encoding="utf-8"))["heated_bed"]["center_xy"]
    klicky = macros["gcode_macro _KLICKY"]
    assert float(printer["probe"]["y_offset"]) == probe_y
    assert float(klicky["variable_dock_x"]) == pytest.approx(dock[0] - bed[0] + 150)
    assert float(klicky["variable_dock_y"]) == pytest.approx(dock[1] - probe_y - bed[1] + 150)


def test_dock_is_reachable(printer, macros):
    k = {name: float(value) for name, value in macros["gcode_macro _KLICKY"].items()
         if name in ("variable_dock_x", "variable_dock_y", "variable_approach", "variable_release_x")}
    assert 0 <= k["variable_dock_x"]
    assert k["variable_dock_x"] + k["variable_release_x"] <= float(printer["stepper_x"]["position_max"])
    assert k["variable_dock_y"] <= float(printer["stepper_y"]["position_max"])
    assert k["variable_dock_y"] >= k["variable_approach"]


def test_required_macros(macros):
    names = {s.split()[1] for s in macros.sections() if s.startswith("gcode_macro")}
    assert {"PRINT_START", "PRINT_END", "KLICKY_ATTACH", "KLICKY_DOCK", "PURGE_LINE", "PAUSE",
            "RESUME", "CANCEL_PRINT", "LOAD_FILAMENT", "UNLOAD_FILAMENT"} <= names
    # Homing Z stays blocked until the dock position has been measured
    assert macros["gcode_macro _KLICKY"]["variable_dock_calibrated"] == "False"
    for section in macros.sections():
        text = macros[section]["gcode"]
        assert text.count("{% if ") == text.count("{% endif %}"), section
    for name in names - {"G29", "M84", "M18"}:  # Klipper rejects names such as G53_Z
        assert re.fullmatch(r"[A-Z_]+", name), name


def moves(lines):
    return [line.strip() for line in lines if line.strip().startswith("G1 ")]


def test_studio_models_the_same_moves_as_the_macros(macros):
    macro = moves(macros["gcode_macro PURGE_LINE"]["gcode"].splitlines())
    assert macro == moves(purge_line_gcode())
    macro = moves(macros["gcode_macro PRINT_END"]["gcode"].splitlines())
    model = moves(expand_print_end(100, 300))
    assert (macro[0], macro[2]) == (model[0], model[2])  # the lift in between is computed


def test_orca_profile():
    profile = json.loads((FIRMWARE / "orca_p300_profile.json").read_text(encoding="utf-8"))
    m = P300Config().machine
    # OrcaSlicer needs these to recognise the file as a stand-alone printer preset
    assert profile["type"] == "machine" and profile["printer_settings_id"] == profile["name"]
    assert re.fullmatch(r"\d+(\.\d+){2,3}", profile["version"]) and profile["inherits"] == ""
    assert profile["printable_area"] == ["0x0", "300x0", "300x300", "0x300"]
    assert float(profile["printable_height"]) == m.bed_z
    assert float(profile["machine_max_speed_x"][0]) == m.max_velocity
    assert float(profile["machine_max_acceleration_y"][0]) == m.max_accel
    assert float(profile["machine_max_speed_z"][0]) == m.max_z_velocity
    for axis, limit in (("x", m.max_accel), ("z", m.max_z_accel), ("extruding", m.max_accel), ("travel", m.max_accel)):
        assert set(map(float, profile[f"machine_max_acceleration_{axis}"])) == {limit}, axis
    assert "PRINT_START" in profile["machine_start_gcode"]
    assert profile["machine_end_gcode"] == "PRINT_END"


def test_prusa_profile():
    parser = configparser.RawConfigParser()
    parser.read(FIRMWARE / "prusa_p300_profile.ini", encoding="utf-8")
    profile = parser["printer:P300 CoreXY 0.4 nozzle"]
    m = P300Config().machine
    assert profile["bed_shape"] == "0x0,300x0,300x300,0x300"
    assert float(profile["max_print_height"]) == m.bed_z
    assert float(profile["machine_max_feedrate_x"]) == m.max_velocity
    assert float(profile["machine_max_feedrate_z"]) == m.max_z_velocity
    for axis, limit in (("x", m.max_accel), ("y", m.max_accel), ("z", m.max_z_accel), ("extruding", m.max_accel), ("travel", m.max_accel)):
        assert float(profile[f"machine_max_acceleration_{axis}"]) == limit, axis
    assert profile["end_gcode"] == "PRINT_END"
