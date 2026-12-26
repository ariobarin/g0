"""Runs macros.cfg on a small model of Klipper and watches where the bed really goes.

The templates are rendered with Jinja2 and Klipper's own delimiters, one macro at a time and with
the printer state of that moment, as Klipper does. The model knows two things the firmware does
not: how far the bed was really lowered, and how far it still can go.
"""

import re

import jinja2
import pytest

from test_firmware import load

SAFE_Z = 15.0
STATE = "gcode_macro _HOMING_STATE"
FLAG = "z_unhomed_dropped"


class MacroError(Exception):
    pass


def value(text):
    return {"True": True, "False": False}.get(text) if text in ("True", "False") else float(text)


class Klipper:
    """Only the commands the homing path uses. Anything else raises, so nothing is skipped silently."""

    IGNORED = {"G90", "G4", "M400", "SET_TMC_CURRENT", "QUERY_PROBE", "SAVE_GCODE_STATE", "RESTORE_GCODE_STATE",
               "TURN_OFF_HEATERS"}

    def __init__(self, calibrated=True, pickup_works=True):
        self.env = jinja2.Environment("{%", "%}", "{", "}", undefined=jinja2.StrictUndefined)
        cfg, macros = load("printer.cfg"), load("macros.cfg")
        self.override = macros["homing_override"]["gcode"]
        self.idle = cfg["idle_timeout"]["gcode"]
        self.settings = {s: {k: value(v) if re.fullmatch(r"-?[\d.]+", v) else v for k, v in cfg[s].items()}
                         for s in cfg.sections()}
        self.macros, self.vars, self.renamed = {}, {}, {}
        for section in macros.sections():
            if section.startswith("gcode_macro "):
                name, body = section.split()[1], macros[section]
                self.macros[name] = body["gcode"]
                self.vars[section] = {k[9:]: value(v) for k, v in body.items() if k.startswith("variable_")}
                if "rename_existing" in body:
                    self.renamed[body["rename_existing"]] = name
        self.vars["gcode_macro _KLICKY"]["dock_calibrated"] = calibrated
        self.pickup_works = pickup_works
        self.homed, self.pos, self.enabled = set(), {"x": 0.0, "y": 0.0, "z": 0.0}, False
        self.attached, self.in_override = False, False
        self.lowered = 0.0          # how far the bed really is below its power-on height
        self.z_marked_during_xy = False
        self.xy_clearance = []      # known room under the nozzle at every X or Y move
        self.log = []

    # ---- state as the templates see it
    def printer(self):
        axis_max = {a: self.settings[f"stepper_{a}"]["position_max"] for a in "xyz"}
        return {"toolhead": {"homed_axes": "".join(a for a in "xyz" if a in self.homed), "position": dict(self.pos),
                             "axis_maximum": axis_max},
                "stepper_enable": {"steppers": {f"stepper_{a}": self.enabled for a in "xyz"}},
                "probe": {"last_query": not self.attached}, "pause_resume": {"is_paused": False},
                "configfile": {"settings": self.settings}, **self.vars}

    def run(self, template, params=None, variables=None):
        def fail(message):
            raise MacroError(message)
        text = self.env.from_string(template).render(printer=self.printer(), params=params or {}, rawparams="",
                                                     action_raise_error=fail, **(variables or {}))
        for line in text.splitlines():
            if line.strip():
                self.command(line.strip())

    def command(self, line):
        self.log.append(line)
        name, *words = line.split()
        if name == "G28":
            axes = {w[0].lower() for w in words}
            if self.in_override:
                return self.home(axes)
            self.in_override = True
            try:
                return self.run(self.override, {w[0]: w[1:] for w in words})
            finally:
                self.in_override = False
        params = dict(w.split("=", 1) for w in words) if "=" in line else {}
        if name in self.macros:
            return self.run(self.macros[name], params, self.vars[f"gcode_macro {name}"])
        if name in ("M84.1", "M18.1"):
            assert self.renamed[name] == name[:-2]
            self.homed.clear()
            self.enabled = False
        elif name == "SET_GCODE_VARIABLE":
            variables = self.vars[f"gcode_macro {params['MACRO']}"]
            assert params["VARIABLE"].lower() in variables
            variables[params["VARIABLE"].lower()] = value(params["VALUE"])
        elif name == "SET_KINEMATIC_POSITION":
            self.pos.update({a: float(params[a.upper()]) for a in "xyz" if a.upper() in params})
            self.homed |= set(params.get("SET_HOMED", "XYZ").lower())
            self.homed -= set(params.get("CLEAR_HOMED", "").lower())
        elif name == "G1":
            self.move({w[0].lower(): float(w[1:]) for w in words if w[0] in "XYZ"})
        elif name not in self.IGNORED:
            raise AssertionError(f"the model does not know {line!r}")

    def move(self, target):
        for axis, goal in target.items():
            if axis not in self.homed and goal != self.pos[axis]:
                raise MacroError(f"Must home axis first: {axis}")
        self.enabled = True
        self.lowered += target.get("z", self.pos["z"]) - self.pos["z"]
        if {"x", "y"} & set(target):
            self.see_xy()
            if target.get("y") == self.vars["gcode_macro _KLICKY"]["dock_y"] and self.pickup_works:
                self.attached = not self.attached
        self.pos.update(target)

    def see_xy(self):
        self.xy_clearance.append(self.pos["z"])

    def home(self, axes):
        self.enabled = True
        for axis in axes:
            if axis == "z":
                assert self.attached and {"x", "y"} <= self.homed
                self.pos["z"] = self.settings["probe"]["z_offset"]
            else:
                self.see_xy()
                self.z_marked_during_xy |= "z" in self.homed
                self.pos[axis] = self.settings[f"stepper_{axis}"]["position_endstop"]
            self.homed.add(axis)

    @property
    def flag(self):
        return self.vars[STATE][FLAG]


@pytest.fixture
def klipper():
    return Klipper()


def test_repeated_g28_x_lowers_the_bed_once(klipper):
    for _ in range(30):                             # 30 x 15 mm would be 450 mm on a 300 mm axis
        klipper.command("G28 X")
        assert klipper.lowered == SAFE_Z
        assert klipper.homed == {"x"}               # Z is not left behind as homed
    assert sum(line.startswith("G1 Z") for line in klipper.log) == 1


@pytest.mark.parametrize("commands", [["G28 Y"] * 4, ["G28 X", "G28 Y"] * 3, ["G28 X Y"] * 3, ["G28 Y", "G28 X", "G28 X Y"]])
def test_no_mix_of_x_and_y_homing_adds_up(klipper, commands):
    for command in commands:
        klipper.command(command)
    assert klipper.lowered == SAFE_Z and "z" not in klipper.homed and klipper.flag


def test_the_model_sees_the_old_fault(klipper):
    """Control: with the memory wiped before each call, the bed walks down 15 mm at a time again."""
    for count in range(1, 5):
        klipper.vars[STATE][FLAG] = False
        klipper.command("G28 X")
        assert klipper.lowered == count * SAFE_Z


@pytest.mark.parametrize("off", ["M84", "M18", "idle timeout"])
def test_motors_off_makes_the_height_unknown_again(klipper, off):
    klipper.command("G28 X")
    klipper.run(klipper.idle) if off == "idle timeout" else klipper.command(off)
    assert not klipper.homed and not klipper.flag
    for _ in range(3):
        klipper.command("G28 X")
    assert klipper.lowered == 2 * SAFE_Z            # one drop per motors-off, not one per G28


def test_a_released_z_motor_counts_as_unknown_height(klipper):
    klipper.command("G28 X")
    klipper.enabled = False                         # SET_STEPPER_ENABLE STEPPER=stepper_z ENABLE=0
    klipper.command("G28 X")
    klipper.command("G28 X")
    assert klipper.lowered == 2 * SAFE_Z


@pytest.mark.parametrize("first", [[], ["G28 X"], ["G28 X", "G28 Y", "G28 Y"]])
@pytest.mark.parametrize("last", ["G28", "G28 Z"])
def test_z_homing_ends_the_unhomed_state(klipper, first, last):
    for command in first:
        klipper.command(command)
    klipper.command(last)
    assert klipper.homed == {"x", "y", "z"} and not klipper.flag
    assert klipper.pos["z"] == 10 and not klipper.attached
    drops = [line for line in klipper.log if line.startswith("SET_KINEMATIC_POSITION Z=0")]
    assert len(drops) == 1
    klipper.command("M84")
    before = klipper.lowered
    klipper.command("G28 X")
    klipper.command("G28 X")
    assert klipper.lowered == before + SAFE_Z       # the next cold start gets its drop


def test_homing_x_with_z_known_only_lifts_to_the_safe_height(klipper):
    klipper.command("G28")
    before = klipper.lowered
    for _ in range(3):
        klipper.command("G28 X")
    assert klipper.pos["z"] == SAFE_Z and klipper.lowered == before + 5
    assert klipper.homed == {"x", "y", "z"} and not klipper.flag


def test_the_head_never_travels_without_clearance(klipper):
    for command in ("G28 Y", "G28 X", "G28", "G28 X", "M84", "G28 X", "G28"):
        klipper.command(command)
    assert min(klipper.xy_clearance) >= SAFE_Z


@pytest.mark.parametrize("fault", [{"calibrated": False}, {"pickup_works": False}])
def test_a_failed_z_home_does_not_leave_a_false_z(fault):
    klipper = Klipper(**fault)
    for _ in range(3):
        with pytest.raises(MacroError, match="Klicky"):
            klipper.command("G28")
        assert "z" not in klipper.homed
    assert klipper.lowered == SAFE_Z and not klipper.z_marked_during_xy
