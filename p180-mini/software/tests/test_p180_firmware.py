"""P180 Mini firmware, wiring and slicer checks.

Run:  .venv/Scripts/python.exe -m pytest -W error p180-mini/software/tests

macros.cfg is rendered with Jinja2 and Klipper's delimiters, one macro at a time, on a small model of Klipper. The model
knows two things the firmware does not: how far the arm was told to rise, and where it really is. z_top_cap ends its travel.
"""
import configparser
import csv
import json
import math
import re
import runpy
import sys

import jinja2
import pytest

import p180_slice
from conftest import SOFTWARE
from p300_studio import gcode_engine
from p300_studio.controller import VirtualP300
from p300_studio.sample_models import calibration_cube
from p300_studio.slicer import Slicer

ROOT = SOFTWARE.parent
FIRMWARE = SOFTWARE / "firmware"
WIRES = ROOT / "electronics" / "WIRE_SCHEDULE.csv"

# BTT "SKR Pico V1.0-PIN" drawing / Klipper generic-bigtreetech-skr-pico-v1.0.cfg: board socket -> GPIO
BOARD = {"HE": "gpio23", "HB": "gpio21", "TH0": "gpio27", "THB": "gpio26", "FAN1": "gpio17", "FAN2": "gpio18", "FAN3": "gpio20",
         "WD-DET": "gpio22", "X": "gpio11 gpio10 gpio12", "Y": "gpio6 gpio5 gpio7", "Z1": "gpio19 gpio28 gpio2", "E": "gpio14 gpio13 gpio15"}
# Function in the wire schedule -> board socket and config keys
WIRED = {"Bed heater": ("HB", "heater_bed", "heater_pin"), "Bed thermistor": ("THB", "heater_bed", "sensor_pin"),
         "Hotend heater 60 W": ("HE", "extruder", "heater_pin"), "Hotend thermistor": ("TH0", "extruder", "sensor_pin"),
         "Part fan 5015": ("FAN1", "fan", "pin"), "Hotend fan 4010": ("FAN2", "heater_fan hotend_fan", "pin"),
         "Driver fan 4010": ("FAN3", "controller_fan electronics_fan", "pin"), "Probe TL-Q5MC2-Z": ("WD-DET", "probe", "pin"),
         "X motor": ("X", "stepper_x", None), "Y motor": ("Y", "stepper_y", None), "Z motor": ("Z1", "stepper_z", None),
         "Extruder motor": ("E", "extruder", None)}
SAFE_Z, HOP = 8.0, 2.0
STATE, FLAG = "gcode_macro _P180", "z_unhomed_lifted"


def load(name):
    """Same parser settings as Klipper's configfile.py, but duplicates are errors."""
    parser = configparser.RawConfigParser(strict=True, inline_comment_prefixes=(";", "#"))
    parser.read(FIRMWARE / name, encoding="utf-8")
    return parser


def pin(text):
    return text.lstrip("^!~")


@pytest.fixture(scope="module")
def printer():
    return load("printer.cfg")


@pytest.fixture(scope="module")
def macros():
    return load("macros.cfg")


@pytest.fixture(scope="module")
def wires():
    with WIRES.open(encoding="utf-8", newline="") as fh:
        return {row["Circuit"]: row for row in csv.DictReader(fh)}


@pytest.fixture(scope="module")
def specs():
    return json.loads((ROOT / "bom" / "component_specs.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def params():
    sys.path.insert(0, str(ROOT / "cad"))
    try:
        import params as module
        return module
    finally:
        sys.path.remove(str(ROOT / "cad"))


@pytest.fixture
def studio():
    """p300_studio switched to the P180 for one test."""
    saved = [(m, n, getattr(m, n)) for m, n in ((gcode_engine, "CoreXYKinematics"), (gcode_engine, "expand_print_end"),
                                                (p180_slice.controller, "CoreXYKinematics"), (p180_slice.slicer, "expand_print_end"))]
    p180_slice.activate()
    yield p180_slice.load_config()
    for module, name, old in saved:
        setattr(module, name, old)


# ------------------------------------------------------------------ pins and wiring
@pytest.mark.parametrize("circuit", WIRED)
def test_wire_schedule_and_printer_cfg_use_the_same_pin(printer, wires, circuit):
    socket, section, key = WIRED[circuit]
    assert re.match(r"[\w-]+", wires[circuit]["From"])[0] == socket
    used = pin(printer[section][key]) if key else " ".join(pin(printer[section][k]) for k in ("step_pin", "dir_pin", "enable_pin"))
    assert used == BOARD[socket]


def test_every_socket_is_wired_once(wires):
    sockets = [re.match(r"[\w-]+", r["From"])[0] for r in wires.values()]
    used = [s for s in sockets if s in BOARD]
    assert sorted(used) == sorted(BOARD)


def test_no_pin_is_used_twice(printer):
    seen = {}
    for section in printer.sections():
        for key, value in printer[section].items():
            match = re.fullmatch(r"[\^!~]*(gpio\d+)", value)
            if match and key not in ("uart_pin", "tx_pin"):            # the UART is a shared bus
                assert match[1] not in seen, (section, seen.get(match[1]))
                seen[match[1]] = section


def test_drivers(printer, wires):
    for section, address, circuit in (("stepper_x", 0, "X motor"), ("stepper_y", 2, "Y motor"), ("stepper_z", 1, "Z motor"), ("extruder", 3, "Extruder motor")):
        t = printer[f"tmc2209 {section}"]
        assert (t["uart_pin"], t["tx_pin"], int(t["uart_address"])) == ("gpio9", "gpio8", address)
        assert float(t["run_current"]) == float(wires[circuit]["Current_A"]) <= 0.8      # BTT asks for a fan above 0.8 A


def test_power_and_heater_polarity_in_the_schedule(wires):
    """BTT drawing, motors at the top: POWER upper GND, lower +24 V. HE and HB upper switched, lower +24 V."""
    assert "lower pin (+24 V), upper pin (GND)" in wires["24 V feed"]["To"]
    for circuit in ("Bed heater", "Hotend heater 60 W"):
        assert "lower pin (+24 V), upper pin (switched)" in wires[circuit]["From"]


def test_mains_chain_and_colours(wires):
    assert "L > fuse > switch 1 > switch 2" in wires["Mains L, fused and switched"]["From"]
    assert wires["Mains L, fused and switched"]["To"] == "PSU 1 (L)" and "marked black" in wires["Mains L, fused and switched"]["Color"]
    assert wires["Mains N"]["To"] == "PSU 2 (N)" and "marked white" in wires["Mains N"]["Color"]
    for circuit in ("PE, inlet to PSU", "PE, PSU to frame"):
        assert "green" in wires[circuit]["Color"]
    with WIRES.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert sum(r["Circuit"].startswith("PE") for r in rows) == 4
    assert sum((r["End_A"] + r["End_B"]).count("M5 ring") for r in rows) == 5
    assert sum(r["Voltage_Drop_V"] != "" and float(r["Voltage_Drop_V"]) > 0.03 * 24 for r in rows) == 0


def test_wire_lengths_fit_the_bom(specs):
    with WIRES.open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["Cut_Length_mm"].isdigit()]
    for gauge, key in (("22 AWG", "22awg_silicone"), ("18 AWG", "18awg")):
        metres = sum(int(r["Conductors"]) * int(r["Cut_Length_mm"]) for r in rows if r["Gauge"] == gauge) / 1000
        assert metres == pytest.approx(sum(specs["wire_schedule_m"][key].values()), abs=0.01)


def test_wiring_diagram_checks_pass(monkeypatch):
    monkeypatch.setattr("matplotlib.figure.Figure.savefig", lambda *a, **k: None)
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(ROOT / "electronics" / "generate_wiring_diagram.py"))
    assert stop.value.code == 0


# ------------------------------------------------------------------ kinematics and limits
def test_cartesian_kinematics(printer, params):
    assert printer["printer"]["kinematics"] == "cartesian"
    for a in "xy":
        s = printer[f"stepper_{a}"]
        assert float(s["rotation_distance"]) == 20 * 2 == pytest.approx(math.pi * params.PUL["pitch_d"], abs=0.01)
        assert "gear_ratio" not in s
        assert float(s["position_endstop"]) == float(s["position_max"]) >= 180 and float(s["position_min"]) <= 0
    z = printer["stepper_z"]
    assert float(z["rotation_distance"]) == params.SCREW["lead"] == 2 and "gear_ratio" not in z
    assert float(z["position_max"]) == 180 <= params.Z_TRAVEL


def test_axis_ends_are_inside_the_mechanical_travel(printer, params):
    for a, travel in (("x", params.X_MECH), ("y", params.Y_MECH)):
        s = printer[f"stepper_{a}"]
        assert 90 + travel >= float(s["position_max"]) - 2.5 and 90 - travel <= float(s["position_min"]) + 0.01 + 2.5


def test_acceleration_and_shaper_follow_the_fea(printer):
    m = json.loads((ROOT / "analysis" / "results" / "metrics.json").read_text(encoding="utf-8"))
    assert m["failing"] == []
    accel = float(printer["printer"]["max_accel"])
    assert accel == m["shaper"]["max_accel_mm_s2"] <= min(m["shaper"]["accel_limit_mm_s2"].values())
    assert printer["input_shaper"]["shaper_type"] == "mzv"
    for a in "xy":
        peaks = m["shaper"]["fea_hz"][a]
        assert float(printer["input_shaper"][f"shaper_freq_{a}"]) == pytest.approx(sum(peaks) / len(peaks), rel=0.1)


def test_sensorless_homing(printer):
    for a, diag in (("x", "gpio4"), ("y", "gpio3")):
        s, t = printer[f"stepper_{a}"], printer[f"tmc2209 stepper_{a}"]
        assert s["endstop_pin"] == f"tmc2209_stepper_{a}:virtual_endstop" and t["diag_pin"] == f"^{diag}"
        assert float(s["homing_retract_dist"]) == 0 and 0 < int(t["driver_SGTHRS"]) <= 255
        assert "hold_current" not in t


def test_probe_reads_a_broken_wire_as_triggered(printer):
    """NPN NC behind the optocoupler: open output = HIGH = triggered. An inversion here would drive the nozzle into the bed."""
    assert printer["probe"]["pin"] == "gpio22"
    assert printer["stepper_z"]["endstop_pin"] == "probe:z_virtual_endstop"
    assert 0 < float(printer["probe"]["z_offset"]) < 2


def test_mesh_is_reachable(printer):
    mesh, probe = printer["bed_mesh"], printer["probe"]
    for corner in ("mesh_min", "mesh_max"):
        for a, v in zip("xy", map(float, mesh[corner].split(","))):
            assert 0 <= v <= 180
            assert float(printer[f"stepper_{a}"]["position_min"]) <= v - float(probe[f"{a}_offset"]) <= float(printer[f"stepper_{a}"]["position_max"])


# ------------------------------------------------------------------ thermal limits
def test_thermal_limits(printer, macros, specs):
    bed, cut, fw = float(printer["heater_bed"]["max_temp"]), specs["thermal_cutoff"], specs["firmware"]
    state = macros[STATE]
    assert float(state["variable_bed_max"]) == fw["bed_max_c"] <= cut["holding_c"]
    assert float(state["variable_bed_continuous"]) == fw["bed_continuous_max_c"]
    assert fw["bed_max_c"] < bed < cut["open_c"] - cut["tol_minus"]                  # firmware stops before the one-shot part opens
    assert float(state["variable_nozzle_max"]) == fw["hotend_max_c"] == 285
    assert float(printer["extruder"]["max_temp"]) == 295


def test_verify_heater_fits_the_slow_bed(printer):
    m = json.loads((ROOT / "analysis" / "results" / "metrics.json").read_text(encoding="utf-8"))
    v = printer["verify_heater heater_bed"]
    rate = m["thermal"]["warm_up"]["copper_heater"]["ABS"]["rate_5c_below_c_per_min"]
    window, gain = float(v["check_gain_time"]), float(v["heating_gain"])
    assert rate * window / 60 >= 2 * gain                                          # no false stop near 100 C
    assert rate * 60 / 60 < 2                                                      # Klipper's default would stop it
    assert window <= 300 and float(v["max_error"]) <= 120                         # still catches a fallen sensor


# ------------------------------------------------------------------ macros on a model of Klipper
class MacroError(Exception):
    pass


def value(text):
    return {"True": True, "False": False}[text] if text in ("True", "False") else float(text)


class Klipper:
    """Knows only the commands these macros use. Anything else raises, so nothing is skipped silently."""

    IGNORED = {"G90", "G91", "G92", "G4", "M83", "M400", "M140", "M104", "M190", "M106", "M107", "TURN_OFF_HEATERS",
               "BED_MESH_CALIBRATE", "BED_MESH_CLEAR", "BED_MESH_PROFILE", "SET_SKEW", "SKEW_PROFILE", "CLEAR_PAUSE", "RESPOND"}

    PROBE_ON = 3.0                              # nozzle height below which the probe sees the sheet

    def __init__(self, probe_tested=True, height=90.0, stop=math.inf, probe_wire=True):
        self.env = jinja2.Environment("{%", "%}", "{", "}", undefined=jinja2.StrictUndefined)
        cfg, macros = load("printer.cfg"), load("macros.cfg")
        self.override, self.idle = macros["homing_override"]["gcode"], cfg["idle_timeout"]["gcode"]
        self.settings = {s: {k.lower(): value(v) if re.fullmatch(r"-?[\d.]+", v) else v for k, v in cfg[s].items()} for s in cfg.sections()}
        self.macros, self.vars, self.renamed = {}, {}, {}
        for section in macros.sections():
            if section.startswith("gcode_macro "):
                name, body = section.split()[1], macros[section]
                self.macros[name] = body["gcode"]
                self.vars[section] = {k[9:]: value(v) for k, v in body.items() if k.startswith("variable_")}
                if "rename_existing" in body:
                    self.renamed[body["rename_existing"]] = name
        self.vars[STATE]["probe_tested"] = probe_tested
        self.homed, self.pos, self.enabled, self.in_override = set(), {"x": 0.0, "y": 0.0, "z": 0.0}, False, False
        self.relative, self.hot = False, False
        self.raised = 0.0                       # how far the arm was told to go up
        self.height, self.stop, self.top = height, stop, height          # where the nozzle really is, where the arm meets the cap
        self.probe_wire, self.last_query = probe_wire, False
        self.current = {f"stepper_{a}": self.settings[f"tmc2209 stepper_{a}"]["run_current"] for a in "xyz"}
        self.stalls = []                        # motor current of every push against the cap
        self.xy_heights, self.false_z = [], False
        self.log = []

    def printer(self):
        axis_max = {a: self.settings[f"stepper_{a}"]["position_max"] for a in "xyz"}
        return {"toolhead": {"homed_axes": "".join(a for a in "xyz" if a in self.homed), "position": dict(self.pos), "axis_maximum": axis_max},
                "stepper_enable": {"steppers": {f"stepper_{a}": self.enabled for a in "xyz"}}, "pause_resume": {"is_paused": False},
                "extruder": {"can_extrude": self.hot, "target": 0.0}, "heater_bed": {"target": 0.0},
                "probe": {"last_query": self.last_query},
                "configfile": {"settings": self.settings}, **self.vars}

    def run(self, template, params=None, variables=None):
        def fail(message):
            raise MacroError(message)
        text = self.env.from_string(template).render(printer=self.printer(), params=params or {}, rawparams="", action_raise_error=fail, **(variables or {}))
        for line in text.splitlines():
            line = line.split("#")[0].strip()
            if line:
                self.command(line)

    def command(self, line):
        self.log.append(line)
        name, *words = line.split()
        if name == "G28":
            if self.in_override:
                return self.home({w[0].lower() for w in words})
            self.in_override = True
            try:
                return self.run(self.override, {w[0]: w[1:] for w in words})
            finally:
                self.in_override = False
        if name in self.macros:
            return self.run(self.macros[name], dict(w.split("=", 1) for w in words if "=" in w), self.vars[f"gcode_macro {name}"])
        if name in ("M84.1", "M18.1"):
            assert self.renamed[name] == name[:-2]
            self.homed.clear()
            self.enabled = False
        elif name == "SET_GCODE_VARIABLE":
            p = dict(w.split("=", 1) for w in words)
            variables = self.vars[f"gcode_macro {p['MACRO']}"]
            assert p["VARIABLE"] in variables
            variables[p["VARIABLE"]] = value(p["VALUE"])
        elif name == "SET_KINEMATIC_POSITION":
            p = dict(w.split("=", 1) for w in words)
            self.pos.update({a: float(p[a.upper()]) for a in "xyz" if a.upper() in p})
            self.homed |= set(p.get("SET_HOMED", "XYZ").lower())
            self.homed -= set(p.get("CLEAR_HOMED", "").lower())
        elif name == "SET_TMC_CURRENT":
            p = dict(w.split("=", 1) for w in words)
            assert p["STEPPER"] in self.current
            self.current[p["STEPPER"]] = float(p["CURRENT"])
        elif name == "QUERY_PROBE":
            self.last_query = self.triggered()
        elif name == "G1":
            self.move({w[0].lower(): float(w[1:]) for w in words if w[0] in "XYZ"})
        elif name == "M109":
            self.hot = True
        elif name not in self.IGNORED:
            raise AssertionError(f"the model does not know {line!r}")
        if name in ("G90", "G91"):
            self.relative = name == "G91"

    def triggered(self):
        """Open contact = triggered, so a broken wire always reads as triggered."""
        return not self.probe_wire or self.height < self.PROBE_ON

    def move(self, target):
        goal = {a: v + (self.pos[a] if self.relative else 0) for a, v in target.items()}
        for a, v in goal.items():
            if v != self.pos[a]:
                if a not in self.homed:
                    raise MacroError(f"Must home axis first: {a}")
                s = self.settings[f"stepper_{a}"]
                if not s["position_min"] <= v <= s["position_max"]:
                    raise MacroError(f"Move out of range: {a}={v}")
        self.enabled = True
        dz = goal.get("z", self.pos["z"]) - self.pos["z"]
        self.raised += dz
        if self.height + dz > self.stop:
            self.stalls.append(self.current["stepper_z"])
        self.height = min(self.height + dz, self.stop)
        self.top = max(self.top, self.height)
        if {"x", "y"} & set(goal):
            self.xy_heights.append(self.pos["z"])
        self.pos.update(goal)

    def home(self, axes):
        self.enabled = True
        for a in axes:
            if a == "z":
                assert {"x", "y"} <= self.homed
                probe = self.settings["probe"]
                assert (self.pos["x"] + probe["x_offset"], self.pos["y"] + probe["y_offset"]) == pytest.approx((90, 90))
                if self.triggered():
                    raise MacroError("Probe triggered prior to movement")
                self.pos["z"] = self.height = probe["z_offset"]
            else:
                self.xy_heights.append(self.pos["z"])
                self.false_z |= "z" in self.homed and not self.known_z
                self.pos[a] = self.settings[f"stepper_{a}"]["position_endstop"]
            self.homed.add(a)

    known_z = False


@pytest.fixture
def klipper():
    return Klipper()


def test_repeated_g28_x_raises_the_arm_once(klipper):
    for _ in range(40):
        klipper.command("G28 X")
        assert klipper.raised == HOP
        assert klipper.homed == {"x"}                   # Z is not left behind as homed
    assert sum(line.startswith("G1 Z") for line in klipper.log) == 1 and not klipper.false_z


@pytest.mark.parametrize("commands", [["G28 Y"] * 5, ["G28 X", "G28 Y"] * 4, ["G28 X Y"] * 3, ["G28 Y", "G28 X", "G28 X Y"]])
def test_no_mix_of_x_and_y_homing_adds_up(klipper, commands):
    for command in commands:
        klipper.command(command)
    assert klipper.raised == HOP and "z" not in klipper.homed and klipper.vars[STATE][FLAG]


def test_the_model_sees_the_old_fault(klipper):
    """Control: with the memory wiped before each call the arm climbs one hop at a time."""
    for count in range(1, 5):
        klipper.vars[STATE][FLAG] = False
        klipper.command("G28 X")
        assert klipper.raised == count * HOP


@pytest.mark.parametrize("off", ["M84", "M18", "idle timeout"])
def test_motors_off_makes_the_height_unknown_again(klipper, off):
    klipper.command("G28 X")
    klipper.run(klipper.idle) if off == "idle timeout" else klipper.command(off)
    assert not klipper.homed and not klipper.vars[STATE][FLAG]
    for _ in range(3):
        klipper.command("G28 X")
    assert klipper.raised == 2 * HOP                 # one lift per motors-off, not one per G28


def test_a_released_z_motor_counts_as_unknown_height(klipper):
    klipper.command("G28 X")
    klipper.enabled = False                             # SET_STEPPER_ENABLE STEPPER=stepper_z ENABLE=0
    for _ in range(3):
        klipper.command("G28 X")
    assert klipper.raised == 2 * HOP


@pytest.mark.parametrize("first", [[], ["G28 X"], ["G28 X", "G28 Y", "G28 Y"]])
@pytest.mark.parametrize("last", ["G28", "G28 Z"])
def test_z_homing_ends_the_unhomed_state(klipper, first, last):
    for command in [*first, last]:
        klipper.command(command)
    assert klipper.homed == {"x", "y", "z"} and not klipper.vars[STATE][FLAG]
    assert (klipper.pos["x"], klipper.pos["y"], klipper.pos["z"]) == (90, 90, 10)
    assert sum(line.startswith("SET_KINEMATIC_POSITION Z=0") for line in klipper.log) == 1


def test_homing_x_with_z_known_stays_put(klipper):
    klipper.command("G28")
    klipper.known_z = True
    for _ in range(3):
        klipper.command("G28 X")
    assert klipper.pos["z"] == 10 and klipper.homed == {"x", "y", "z"}
    klipper.command("G1 Z0.2")
    klipper.command("G28 X")
    assert klipper.pos["z"] == SAFE_Z


def test_the_head_never_travels_without_clearance(klipper):
    for command in ("G28 Y", "G28 X", "G28", "M84", "G28 X", "G28"):
        klipper.command(command)
    assert min(klipper.xy_heights) >= HOP


def test_z_refuses_to_home_before_the_probe_was_tested(macros):
    assert macros[STATE]["variable_probe_tested"] == "False"             # as delivered
    klipper = Klipper(probe_tested=False)
    for _ in range(3):
        with pytest.raises(MacroError, match="Probe not tested"):
            klipper.command("G28")
        assert "z" not in klipper.homed
    assert klipper.raised == HOP


def test_homing_current_returns_to_the_run_current(klipper):
    klipper.command("G28 X Y")
    currents = [line.split() for line in klipper.log if line.startswith("SET_TMC_CURRENT")]
    assert [(c[1], c[2]) for c in currents] == [("STEPPER=stepper_z", "CURRENT=0.35"), ("STEPPER=stepper_z", "CURRENT=0.8"),
                                                ("STEPPER=stepper_x", "CURRENT=0.5"), ("STEPPER=stepper_x", "CURRENT=0.8"),
                                                ("STEPPER=stepper_y", "CURRENT=0.5"), ("STEPPER=stepper_y", "CURRENT=0.8")]


# ------------------------------------------------------------------ top of Z: the arm must stay on its rail (audit P0-2)
def carriage_end(params, height):
    """Upper end of the upper Z carriage with the nozzle at this height."""
    return params.BED_TOP + height + params.ARM_C + params.PAIR_L / 2


def test_the_cap_stops_the_carriage_before_the_rail_ends(printer, params):
    assert float(printer["stepper_z"]["position_max"]) + 1 <= params.Z_STOP
    assert carriage_end(params, params.Z_STOP) == pytest.approx(params.Z_STOP_FACE)
    assert params.Z_STOP_FACE <= params.Z_RAIL_Z1 - 0.99


@pytest.mark.parametrize("off", ["M84", "M18", "restart"])
@pytest.mark.parametrize("home", ["G28 X", "G28 Y", "G28"])
@pytest.mark.parametrize("height", [170.0, 178.0, 180.0, 181.3])
def test_repeated_motors_off_and_homing_at_the_top_stays_on_the_rail(params, off, home, height):
    """20 rounds of M84 and G28 from the top of Z, with the head put back up by hand after each full home."""
    klipper = Klipper(height=height, stop=params.Z_STOP)
    for _ in range(20):
        if off == "restart":
            klipper = Klipper(height=klipper.height, stop=params.Z_STOP)
        else:
            klipper.command(off)
        before = klipper.raised
        klipper.xy_heights.clear()
        klipper.command(home)
        assert carriage_end(params, klipper.top) <= params.Z_STOP_FACE + 1e-9 < params.Z_RAIL_Z1
        if home == "G28":
            assert klipper.homed == {"x", "y", "z"} and klipper.height == klipper.pos["z"] == 10
            klipper.height = height
        else:
            assert klipper.raised - before == HOP and "z" not in klipper.homed
        assert min(klipper.xy_heights) >= HOP
    assert all(amps <= 0.35 for amps in klipper.stalls)                      # never pushed against the cap at full current


def test_without_the_cap_the_hop_alone_would_not_be_enough(params):
    """Control: the model does push the carriage off the rail if the stop is missing, and the old 8 mm lift did it at once."""
    klipper, rounds = Klipper(height=180.0), 0
    while carriage_end(params, klipper.height) <= params.Z_RAIL_Z1:
        klipper.command("M84")
        klipper.command("G28 X")
        rounds += 1
    assert rounds == 2
    assert carriage_end(params, 180.0 + SAFE_Z) > params.Z_RAIL_Z1 + 5


@pytest.mark.parametrize("height", [0.0, 0.5, 2.0, 5.0])
def test_a_low_arm_gets_clear_of_the_probe_before_z_homes(params, height):
    klipper = Klipper(height=height, stop=params.Z_STOP)
    klipper.command("G28")
    assert klipper.homed == {"x", "y", "z"} and klipper.pos["z"] == klipper.height == 10
    hops = sum(line == "_UNHOMED_HOP" for line in klipper.log)
    assert hops == (2 if height + HOP < Klipper.PROBE_ON else 1)


@pytest.mark.parametrize("height", [0.0, 90.0, 180.0])
def test_a_broken_probe_wire_stops_homing_after_a_bounded_lift(params, height):
    klipper = Klipper(height=height, stop=params.Z_STOP, probe_wire=False)
    with pytest.raises(MacroError, match="Probe still triggered"):
        klipper.command("G28")
    assert klipper.raised == 4 * HOP and "z" not in klipper.homed
    assert carriage_end(params, klipper.top) < params.Z_RAIL_Z1 and klipper.current["stepper_z"] == 0.8


@pytest.mark.parametrize("z", [0.2, 100.0, 175.0, 180.0])
def test_print_start_and_end_stay_in_range(klipper, z):
    klipper.command("PRINT_START BED=60 EXTRUDER=220")
    names = [line.split()[0] for line in klipper.log]
    assert names.index("M190") < names.index("G28") < names.index("BED_MESH_CALIBRATE") < names.index("M109") < names.index("PURGE_LINE")
    klipper.command(f"G1 Z{z}")
    klipper.command("PRINT_END")
    assert klipper.pos["z"] == pytest.approx(min(z + 10, 180)) and klipper.pos["y"] == 180


@pytest.mark.parametrize("line", ["PRINT_START BED=101 EXTRUDER=220", "PRINT_START BED=60 EXTRUDER=286", "PRINT_START BED=60 EXTRUDER=100", "BED_MESH BED=101"])
def test_unsafe_temperatures_are_refused_before_anything_heats(klipper, line):
    with pytest.raises(MacroError):
        klipper.command(line)
    assert klipper.log == [line]


def test_required_macros(macros):
    names = {s.split()[1] for s in macros.sections() if s.startswith("gcode_macro")}
    assert {"PRINT_START", "PRINT_END", "BED_MESH", "PURGE_LINE", "PAUSE", "RESUME", "CANCEL_PRINT", "LOAD_FILAMENT", "UNLOAD_FILAMENT"} <= names
    for section in macros.sections():
        text = macros[section]["gcode"]
        assert text.count("{% if ") == text.count("{% endif %}"), section
        jinja2.Environment("{%", "%}", "{", "}").parse(text)


# ------------------------------------------------------------------ slicer
def test_studio_config_matches_printer_cfg(printer, studio):
    m, s, p, e = studio.machine, studio.slicing, printer["printer"], printer["extruder"]
    assert (m.bed_x, m.bed_y, m.bed_z) == (180, 180, 180)
    for key in ("max_velocity", "max_accel", "max_z_velocity", "max_z_accel", "square_corner_velocity"):
        assert float(p[key]) == getattr(m, key), key
    assert m.nozzle_temp_max == 285 and m.bed_temp_max == 100
    assert float(e["rotation_distance"]) == m.e_rotation_distance
    a, b, c, d = map(float, re.split("[:,]", e["gear_ratio"]))
    assert a / b * c / d == pytest.approx(m.e_gear_ratio, rel=1e-6)
    assert max(s.travel_accel, s.print_accel, s.outer_wall_accel) <= float(p["max_accel"])


def moves(lines):
    return [line.strip() for line in lines if line.strip().startswith("G1 ")]


def test_slicer_models_the_same_moves_as_the_macros(macros):
    assert moves(macros["gcode_macro PURGE_LINE"]["gcode"].splitlines()) == moves(gcode_engine.purge_line_gcode())
    macro, model = moves(macros["gcode_macro PRINT_END"]["gcode"].splitlines()), moves(p180_slice.expand_print_end(100, 180))
    assert (macro[0], macro[-1]) == (model[0], model[-1])


def test_calibration_cube_slices_and_prints(studio):
    result = Slicer(studio).slice(calibration_cube(), "calibration cube")
    a = result.analysis
    assert a.ok and not a.errors, a.errors
    assert "machine: P180 Mini" in result.gcode and "PRINT_START BED=60 EXTRUDER=220" in result.gcode
    virtual = VirtualP300(studio, realtime_factor=0.0)
    assert virtual.kinematics.to_motors(3.0, 4.0)[:2] == (3.0, 4.0)
    xy = [tuple(map(float, m)) for m in re.findall(r"^G[01] X([-\d.]+) Y([-\d.]+)", result.gcode, re.M)]
    assert len(xy) > 1000 and all(0 <= v <= 180 for p in xy for v in p)


def test_the_validator_catches_the_p300_park_move(studio):
    """Control: P300's PRINT_END parks at Y290. The P180 bed must reject it."""
    report = gcode_engine.GCodeAnalyzer(studio).analyze("G28\nG1 X150 Y290 F9000\n")
    assert any(i.code == "OUT_OF_BOUNDS" for i in report.errors)


def test_orca_profile(printer):
    profile = json.loads((FIRMWARE / "orca_p180_profile.json").read_text(encoding="utf-8"))
    p = printer["printer"]
    assert profile["type"] == "machine" and profile["printer_settings_id"] == profile["name"] == "P180 Mini 0.4 nozzle"
    assert profile["printer_structure"] == "i3" and profile["inherits"] == ""
    assert profile["printable_area"] == ["0x0", "180x0", "180x180", "0x180"] and profile["printable_height"] == "180"
    for a in ("x", "y", "extruding", "travel"):
        assert {float(v) for v in profile[f"machine_max_acceleration_{a}"]} == {float(p["max_accel"])}, a
    assert {float(v) for v in profile["machine_max_speed_z"]} == {float(p["max_z_velocity"])}
    assert "PRINT_START BED=" in profile["machine_start_gcode"] and profile["machine_end_gcode"] == "PRINT_END"
    assert "P300" not in json.dumps(profile)
