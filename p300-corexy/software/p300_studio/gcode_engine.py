"""G-code parser, CoreXY kinematics, lookahead planner and safety validator."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from .machine_config import P300Config

# --------------------------------------------------------------------------- parsing

_COMMAND = re.compile(r"([GMT])\s*(\d+)(?:\.(\d+))?", re.I)
_WORD = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))?", re.I)
_EXTENDED = re.compile(r"[A-Z_][A-Z0-9_]+", re.I)
_KEY_VALUE = re.compile(r"([A-Z_][A-Z0-9_]*)=(\"[^\"]*\"|\S+)", re.I)
_LINE_NUMBER = re.compile(r"\s*N\d+\s*", re.I)
_PARENTHESES = re.compile(r"\([^)]*\)")


@dataclass
class Command:
    """One parsed line. ``name`` is e.g. 'G1' or a macro name such as 'PRINT_START'."""

    name: str
    params: dict[str, float | str | None] = field(default_factory=dict)
    comment: str = ""
    line_number: int = 0

    def number(self, key: str, default: float | None = None) -> float | None:
        value = self.params.get(key)
        if value is None:
            return default
        try:
            return float(value)
        except ValueError:
            return default


def parse_line(line: str, line_number: int = 0) -> Command | None:
    """Parse one line; returns None when it holds neither a command nor a comment."""
    code, _, comment = line.partition(";")
    comment = comment.strip()
    code = _PARENTHESES.sub("", code).partition("*")[0]
    match = _LINE_NUMBER.match(code)
    if match:
        code = code[match.end():]
    code = code.strip()
    if not code:
        return Command("", {}, comment, line_number) if comment else None
    match = _COMMAND.match(code)
    if match:
        letter, number, sub = match.groups()
        name = f"{letter.upper()}{int(number)}" + (f".{sub}" if sub else "")
        rest = code[match.end():]
        if name in ("M117", "M118"):  # free text, not parameters
            return Command(name, {"TEXT": rest.strip()}, comment, line_number)
        params = {k.upper(): (float(v) if v else None) for k, v in _WORD.findall(rest)}
        return Command(name, params, comment, line_number)
    match = _EXTENDED.match(code)
    if match:
        params = {k.upper(): v.strip('"') for k, v in _KEY_VALUE.findall(code[match.end():])}
        return Command(match.group().upper(), params, comment, line_number)
    return Command("?", {"TEXT": code}, comment, line_number)


def parse_gcode(source: str | Iterable[str]) -> Iterator[Command]:
    lines = source.splitlines() if isinstance(source, str) else source
    for number, line in enumerate(lines, 1):
        command = parse_line(line, number)
        if command is not None:
            yield command


# --------------------------------------------------------------------------- kinematics

class CoreXYKinematics:
    """Cartesian <-> motor transforms: "A" = X + Y, "B" = X - Y (Klipper stepper_x / stepper_y).

    These letters name the kinematic axes. On the P300 frame X + Y is the rear right motor, which the CAD and the
    wiring guide call motor B; X - Y is the rear left one, motor A.
    """

    def __init__(self, config: P300Config):
        self.machine = config.machine

    @staticmethod
    def to_motors(dx: float, dy: float, dz: float = 0.0, de: float = 0.0):
        return dx + dy, dx - dy, dz, de

    @staticmethod
    def to_cartesian(da: float, db: float, dz: float = 0.0, de: float = 0.0):
        return 0.5 * (da + db), 0.5 * (da - db), dz, de

    def to_steps(self, da: float, db: float, dz: float = 0.0, de: float = 0.0):
        """Microsteps (signed, rounded) for motor displacements in mm."""
        m = self.machine
        return (round(da * m.xy_steps_per_mm), round(db * m.xy_steps_per_mm),
                round(dz * m.z_steps_per_mm), round(de * m.e_steps_per_mm))

    def belt_rpm(self, belt_speed: float) -> float:
        return belt_speed / self.machine.xy_rotation_distance * 60.0

    def z_rpm(self, z_speed: float) -> float:
        return z_speed / self.machine.z_travel_per_motor_rev * 60.0


# --------------------------------------------------------------------------- moves and planner

@dataclass(slots=True)
class Move:
    """A straight move, plus the velocity profile once it has been planned."""

    start: tuple[float, float, float]
    end: tuple[float, float, float]
    de: float
    feedrate: float  # requested mm/s
    accel: float  # requested mm/s^2
    role: str = ""
    layer: int = -1
    line_number: int = 0
    distance: float = 0.0
    kinematic: bool = True  # False for extrude-only moves
    ratios: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    v_limit: float = 0.0
    a_limit: float = 0.0
    v_start: float = 0.0
    v_cruise: float = 0.0
    v_end: float = 0.0
    duration: float = 0.0


class TrapezoidalPlanner:
    """Lookahead planner with Klipper's junction-deviation (square corner velocity) model.

    Compared with Klipper's own planner on the demo prints, motion times agree within 1 %.
    Klipper's default ``minimum_cruise_ratio`` smoothing, which is not modelled, adds 1-2 %.
    """

    def __init__(self, config: P300Config, square_corner_velocity: float | None = None):
        self.machine = config.machine
        scv = (square_corner_velocity if square_corner_velocity is not None
               else self.machine.square_corner_velocity)
        self._corner = scv ** 2 * (math.sqrt(2.0) - 1.0)  # junction deviation * accel

    def prepare(self, move: Move) -> Move:
        """Apply the per-axis speed and acceleration limits to a move."""
        m = self.machine
        d = [e - s for s, e in zip(move.start, move.end)]
        distance = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
        if distance < 1e-9:
            move.kinematic = False
            move.distance = distance = abs(move.de)
            move.ratios = (0.0, 0.0, 0.0, math.copysign(1.0, move.de))
            move.v_limit = min(move.feedrate, m.max_e_velocity)
            move.a_limit = m.max_e_accel
            return move
        move.distance = distance
        move.ratios = (d[0] / distance, d[1] / distance, d[2] / distance, move.de / distance)
        velocity = min(move.feedrate, m.max_velocity)
        accel = min(move.accel, m.max_accel)
        if d[2]:
            z_ratio = distance / abs(d[2])
            velocity = min(velocity, m.max_z_velocity * z_ratio)
            accel = min(accel, m.max_z_accel * z_ratio)
        move.v_limit, move.a_limit = velocity, accel
        return move

    def junction_v2(self, prev: Move, move: Move) -> float:
        """Highest squared speed at the corner between two prepared moves."""
        if not (prev.kinematic and move.kinematic):
            return 0.0
        limit = min(prev.v_limit, move.v_limit) ** 2
        r0, r1 = prev.ratios, move.ratios
        de = abs(r1[3] - r0[3])
        if de > 1e-9:
            limit = min(limit, (self.machine.e_instant_corner_velocity / de) ** 2)
        cos_theta = -(r0[0] * r1[0] + r0[1] * r1[1] + r0[2] * r1[2])
        sin_half = math.sqrt(max(0.5 * (1.0 - cos_theta), 0.0))
        cos_half = math.sqrt(max(0.5 * (1.0 + cos_theta), 0.0))
        if sin_half < 1.0 - 1e-12 and cos_half > 1e-9:
            limit = min(limit, self._corner * sin_half / (1.0 - sin_half))
            # The approximating arc may not reach past the middle of either move.
            quarter_tan = 0.25 * sin_half / cos_half
            limit = min(limit, 2.0 * move.distance * move.a_limit * quarter_tan,
                        2.0 * prev.distance * prev.a_limit * quarter_tan)
        return limit

    def plan(self, moves: list[Move], v_entry: float = 0.0) -> list[Move]:
        """Fill in the velocity profile of prepared moves; the last one ends at rest."""
        n = len(moves)
        if not n:
            return moves
        v2 = [0.0] * (n + 1)
        v2[0] = v_entry ** 2
        reach = [2.0 * m.a_limit * m.distance for m in moves]
        for i in range(1, n):
            v2[i] = min(self.junction_v2(moves[i - 1], moves[i]), v2[i - 1] + reach[i - 1])
        for i in range(n - 1, 0, -1):
            v2[i] = min(v2[i], v2[i + 1] + reach[i])
        for i, m in enumerate(moves):
            start, end = v2[i], v2[i + 1]
            peak = max(min(m.v_limit ** 2, 0.5 * (start + end + reach[i])), start, end)
            m.v_start, m.v_cruise, m.v_end = math.sqrt(start), math.sqrt(peak), math.sqrt(end)
            ramp = (2.0 * peak - start - end) / (2.0 * m.a_limit)
            m.duration = ((2.0 * m.v_cruise - m.v_start - m.v_end) / m.a_limit
                          + max(m.distance - ramp, 0.0) / m.v_cruise)
        return moves


# --------------------------------------------------------------------------- interpreter

@dataclass
class Issue:
    severity: str  # "error" or "warning"
    code: str
    message: str
    line_number: int = 0
    count: int = 1

    def __str__(self) -> str:
        times = f" (x{self.count})" if self.count > 1 else ""
        return f"{self.severity.upper()} {self.code} line {self.line_number}: {self.message}{times}"


@dataclass
class HeatEvent:
    heater: str  # "extruder" or "heater_bed"
    target: float
    wait: bool


@dataclass
class DwellEvent:
    seconds: float


@dataclass
class HomeEvent:
    axes: str
    position: tuple[float, float, float]


@dataclass
class FanEvent:
    speed: float


@dataclass
class HaltEvent:
    reason: str


Event = Move | HeatEvent | DwellEvent | HomeEvent | FanEvent | HaltEvent | Issue

# Accepted but without effect on motion, heat or safety analysis.
_IGNORED = {
    "", "T0", "M0", "M2", "M30", "M17", "M20", "M21", "M23", "M24", "M25", "M27", "M31", "M73", "M75", "M76", "M77",
    "M105", "M110", "M114", "M115", "M117", "M118", "M119", "M155", "M201", "M203", "M205", "M220",
    "M221", "M400", "M420", "M900", "M486", "BED_MESH_CLEAR", "SET_PRESSURE_ADVANCE",
    "SET_PRINT_STATS_INFO", "EXCLUDE_OBJECT_DEFINE", "EXCLUDE_OBJECT_START",
    "EXCLUDE_OBJECT_END", "PAUSE", "RESUME", "RESPOND", "SET_INPUT_SHAPER",
}


def purge_line_gcode() -> list[str]:
    """The front-edge priming line; identical to PURGE_LINE in firmware/macros.cfg."""
    return [";TYPE:Purge", "G90", "M83", "G1 Z5 F600", "G1 X10 Y5 F9000", "G1 Z0.3 F600",
            "G1 X110 E12 F1200", "G1 Y5.6 F3000", "G1 X10 E12 F1200", "G1 E-0.8 F2700",
            "G1 Z2 F600", "G1 X10 Y10 F9000", "G1 E0.8 F2700"]


def expand_print_start(bed: float, nozzle: float) -> list[str]:
    """Plain G-code equivalent of the PRINT_START Klipper macro."""
    return ["G90", "M83", "M104 S0", f"M140 S{bed:g}", f"M190 S{bed:g}", "M104 S150", "G28", "G29",
            f"M109 S{nozzle:g}", *purge_line_gcode()]


def expand_print_end(z: float, bed_z: float) -> list[str]:
    """Plain G-code equivalent of the PRINT_END Klipper macro."""
    lift = max(min(10.0, bed_z - z), 0.0)
    # Bed almost at the bottom, as _PARK_BED does: frees the print and rests the screws.
    park = max(bed_z - 20.0 - z - lift, 0.0)
    return ["G91", "G1 E-2 F2700", f"G1 Z{lift:.3f} F600", "G90", "G1 X150 Y290 F9000",
            "M104 S0", "M140 S0", "M106 S0", "G91", f"G1 Z{park:.3f} F600", "G90"]


class GCodeInterpreter:
    """Modal G-code state machine. Yields events and safety issues in program order."""

    ARC_RESOLUTION = 0.5  # mm per chord for G2/G3

    def __init__(self, config: P300Config, require_homing: bool = True):
        self.config = config
        self.machine = config.machine
        self.require_homing = require_homing
        self.position = [0.0, 0.0, 0.0]
        self.e_position = 0.0  # logical E
        self.offset = [0.0, 0.0, 0.0]  # G92: machine = logical + offset
        self.absolute = True
        self.e_absolute = True
        self.scale = 1.0  # G20/G21
        self.feedrate = 25.0
        self.accel = self.machine.max_accel
        self.homed: set[str] = set()
        self.targets = {"extruder": 0.0, "heater_bed": 0.0}
        self.waited_hot = False
        self.retracted = 0.0
        self.fan = 0.0
        self.halted = False
        self.role = ""
        self.layer = -1
        self.layer_z: float | None = None
        self._layers_from_comments = False

    # -- helpers

    def _number(self, cmd: Command, key: str) -> float | None:
        value = cmd.number(key)
        return None if value is None else value * self.scale

    def _comment(self, text: str) -> None:
        upper = text.upper()
        if upper.startswith("TYPE:"):
            self.role = text[5:].strip()
        elif upper.startswith("LAYER_CHANGE"):
            self._layers_from_comments = True
            self.layer += 1
        elif upper.startswith("LAYER:") and upper[6:].strip().isdigit():
            self._layers_from_comments = True
            self.layer = int(upper[6:])

    def _check_target(self, target: tuple[float, ...], cmd: Command) -> Iterator[Issue]:
        m = self.machine
        for axis, value, start, limit in zip("XYZ", target, self.position,
                                             (m.bed_x, m.bed_y, m.bed_z)):
            if abs(value - start) < 1e-9:
                continue
            if self.require_homing and axis.lower() not in self.homed:
                yield Issue("error", "UNHOMED_MOVE", f"{axis} moves before it is homed",
                            cmd.line_number)
            elif not -1e-6 <= value <= limit + 1e-6:
                yield Issue("error", "OUT_OF_BOUNDS",
                            f"{axis}={value:.3f} is outside 0..{limit:g} mm", cmd.line_number)

    def _move(self, target: tuple[float, float, float], de: float, cmd: Command) -> Iterator[Event]:
        yield from self._check_target(target, cmd)
        if de > 0:
            minimum = self.machine.min_extrude_temp
            if self.targets["extruder"] < minimum:
                yield Issue("error", "COLD_EXTRUSION",
                            f"extrusion with a hotend target of {self.targets['extruder']:g} C "
                            f"(minimum {minimum:g} C)", cmd.line_number)
            elif not self.waited_hot:
                yield Issue("warning", "COLD_EXTRUSION_RISK",
                            "extrusion without waiting for the hotend (M109)", cmd.line_number)
        printing = de > 0 and target != tuple(self.position)
        if (printing and not self._layers_from_comments and self.role != "Purge"
                and target[2] != self.layer_z):
            self.layer_z = target[2]
            self.layer += 1
        if target == tuple(self.position) and de == 0:
            return
        move = Move(tuple(self.position), target, de, self.feedrate, self.accel,
                    self.role if de > 0 else "Travel", self.layer, cmd.line_number)
        self.position = list(target)
        yield move

    # -- command handlers

    def _linear(self, cmd: Command) -> Iterator[Event]:
        target = list(self.position)
        for i, axis in enumerate("XYZ"):
            value = self._number(cmd, axis)
            if value is not None:
                target[i] = value + (self.offset[i] if self.absolute else self.position[i])
        yield from self._set_feedrate(cmd)
        yield from self._move(tuple(target), self._extrusion(cmd), cmd)

    def _set_feedrate(self, cmd: Command) -> Iterator[Issue]:
        feed = self._number(cmd, "F")
        if feed is None:
            return
        if feed <= 0:
            yield Issue("error", "BAD_FEEDRATE", f"feedrate F{feed:g} is not positive",
                        cmd.line_number)
        else:
            self.feedrate = feed / 60.0

    def _extrusion(self, cmd: Command) -> float:
        value = self._number(cmd, "E")
        if value is None:
            return 0.0
        if self.e_absolute and self.absolute:
            de = value - self.e_position
            self.e_position = value
        else:
            de = value
            self.e_position += value
        return de

    def _arc(self, cmd: Command) -> Iterator[Event]:
        x0, y0, z0 = self.position
        target = list(self.position)
        for i, axis in enumerate("XYZ"):
            value = self._number(cmd, axis)
            if value is not None:
                target[i] = value + (self.offset[i] if self.absolute else self.position[i])
        x1, y1, z1 = target
        yield from self._set_feedrate(cmd)
        clockwise = cmd.name == "G2"
        radius = self._number(cmd, "R")
        if radius is not None:
            dx, dy = x1 - x0, y1 - y0
            chord = math.hypot(dx, dy)
            if chord < 1e-9 or chord > 2 * abs(radius) + 1e-6:
                yield Issue("error", "BAD_ARC", f"no arc of radius {radius:g} reaches the end point",
                            cmd.line_number)
                return
            height = math.sqrt(max(radius ** 2 - chord ** 2 / 4, 0.0))
            if clockwise == (radius > 0):
                height = -height
            i, j = dx / 2 - dy / chord * height, dy / 2 + dx / chord * height
        else:
            i, j = self._number(cmd, "I") or 0.0, self._number(cmd, "J") or 0.0
        r = math.hypot(i, j)
        cx, cy = x0 + i, y0 + j
        if r < 1e-9 or abs(math.hypot(x1 - cx, y1 - cy) - r) > max(0.05, 0.005 * r):
            yield Issue("error", "BAD_ARC", "arc centre and end point do not match", cmd.line_number)
            return
        a0 = math.atan2(y0 - cy, x0 - cx)
        sweep = math.atan2(y1 - cy, x1 - cx) - a0
        if clockwise:
            sweep = -((-sweep) % (2 * math.pi)) or -2 * math.pi
        else:
            sweep = sweep % (2 * math.pi) or 2 * math.pi
        if math.hypot(x1 - x0, y1 - y0) < 1e-6:
            sweep = math.copysign(2 * math.pi, sweep)
        steps = max(1, math.ceil(abs(sweep) * r / self.ARC_RESOLUTION))
        de = self._extrusion(cmd) / steps
        for k in range(1, steps + 1):
            f = k / steps
            point = ((x1, y1, z1) if k == steps else
                     (cx + r * math.cos(a0 + sweep * f), cy + r * math.sin(a0 + sweep * f),
                      z0 + (z1 - z0) * f))
            yield from self._move(point, de, cmd)

    def _home(self, cmd: Command) -> Iterator[Event]:
        m = self.machine
        axes = [a for a in "XYZ" if a in cmd.params] or list("XYZ")
        if "Z" in axes:  # Z is probed at the bed centre, which needs X and Y
            if len(axes) == 1 and not {"x", "y"} <= self.homed:
                axes = list("XYZ")
            position = [m.bed_x / 2, m.bed_y / 2, m.home_z_hop]
        else:
            position = [m.home_x if "X" in axes else self.position[0],
                        m.home_y if "Y" in axes else self.position[1], self.position[2]]
        self.position = position
        for axis in axes:
            self.offset["XYZ".index(axis)] = 0.0
            self.homed.add(axis.lower())
        yield HomeEvent("".join(axes), tuple(position))

    def _heat(self, heater: str, cmd: Command, wait: bool) -> Iterator[Event]:
        target = cmd.number("S", cmd.number("R"))
        if target is None:
            return
        yield from self.set_target(heater, target, wait, cmd.line_number)

    def set_target(self, heater: str, target: float, wait: bool, line: int = 0) -> Iterator[Event]:
        hotend = heater == "extruder"
        limit = self.machine.nozzle_temp_max if hotend else self.machine.bed_temp_max
        if not 0 <= target <= limit:
            yield Issue("error", "OVER_TEMP_NOZZLE" if hotend else "OVER_TEMP_BED",
                        f"{'nozzle' if hotend else 'bed'} target {target:g} C is outside "
                        f"0..{limit:g} C", line)
        if hotend:
            if target < self.machine.min_extrude_temp:
                self.waited_hot = False
            elif wait:
                self.waited_hot = True
        self.targets[heater] = target
        yield HeatEvent(heater, target, wait)

    def _macro(self, lines: list[str], cmd: Command) -> Iterator[Event]:
        role = self.role
        for line in lines:
            sub = parse_line(line, cmd.line_number)
            if sub is not None:
                yield from self.execute(sub)
        self.role = role

    def execute(self, cmd: Command) -> Iterator[Event]:
        """Run one command. The generator must be exhausted to apply all of its effects."""
        if cmd.comment:
            self._comment(cmd.comment)
        name = cmd.name
        if name in ("G0", "G1"):
            yield from self._linear(cmd)
        elif name in ("G2", "G3"):
            yield from self._arc(cmd)
        elif name == "G4":
            yield DwellEvent((cmd.number("P", 0.0) or 0.0) / 1000.0 + (cmd.number("S", 0.0) or 0.0))
        elif name == "G10":
            s = self.config.slicing
            self.e_position -= s.retraction_length
            yield from self._firmware_retract(-s.retraction_length, cmd)
        elif name == "G11":
            s = self.config.slicing
            self.e_position += s.retraction_length
            yield from self._firmware_retract(s.retraction_length, cmd)
        elif name in ("G20", "G21"):
            self.scale = 25.4 if name == "G20" else 1.0
        elif name == "G28":
            yield from self._home(cmd)
        elif name in ("G29", "BED_MESH_CALIBRATE"):
            if self.require_homing and self.homed != {"x", "y", "z"}:
                yield Issue("error", "UNHOMED_MOVE", "bed mesh before homing", cmd.line_number)
        elif name in ("G90", "G91"):
            self.absolute = name == "G90"
            if self.config.slicing.gcode_flavor == "reprap":
                self.e_absolute = self.absolute  # Klipper keeps the M82/M83 mode instead
        elif name == "G92":
            keys = [k for k in "XYZE" if k in cmd.params] or list("XYZE")
            for key in keys:
                value = self._number(cmd, key) or 0.0
                if key == "E":
                    self.e_position = value
                else:
                    i = "XYZ".index(key)
                    self.offset[i] = self.position[i] - value
        elif name in ("M82", "M83"):
            self.e_absolute = name == "M82"
        elif name in ("M104", "M109"):
            yield from self._heat("extruder", cmd, name == "M109")
        elif name in ("M140", "M190"):
            yield from self._heat("heater_bed", cmd, name == "M190")
        elif name in ("M106", "M107"):
            self.fan = 0.0 if name == "M107" else min(max(cmd.number("S", 255.0) / 255.0, 0.0), 1.0)
            yield FanEvent(self.fan)
        elif name == "M204":
            accel = cmd.number("S")
            if accel is None:
                accel = cmd.number("P")
            if accel is not None and accel > 0:
                self.accel = min(accel, self.machine.max_accel)
        elif name == "SET_VELOCITY_LIMIT":
            accel = cmd.number("ACCEL")
            if accel:
                self.accel = min(accel, self.machine.max_accel)
        elif name == "M112":
            self.halted = True
            yield HaltEvent("M112 emergency stop")
        elif name in ("M18", "M84"):
            self.homed.clear()
        elif name == "TURN_OFF_HEATERS":
            for heater in self.targets:
                yield from self.set_target(heater, 0.0, False, cmd.line_number)
        elif name == "PRINT_START":
            s = self.config.slicing
            bed = cmd.number("BED", s.bed_temp)
            nozzle = cmd.number("EXTRUDER", s.nozzle_temp_first_layer)
            yield from self._macro(expand_print_start(bed, nozzle), cmd)
        elif name == "PRINT_END":
            yield from self._macro(expand_print_end(self.position[2], self.machine.bed_z), cmd)
        elif name == "PURGE_LINE":
            yield from self._macro(purge_line_gcode(), cmd)
        elif name not in _IGNORED:
            text = cmd.params.get("TEXT", name) if name == "?" else name
            yield Issue("warning", "UNKNOWN_COMMAND", f"'{text}' is not understood and was skipped",
                        cmd.line_number)

    def _firmware_retract(self, de: float, cmd: Command) -> Iterator[Event]:
        feed, self.feedrate = self.feedrate, self.config.slicing.retraction_speed
        yield from self._move(tuple(self.position), de, cmd)
        self.feedrate = feed


# --------------------------------------------------------------------------- analysis

@dataclass
class LayerStats:
    index: int
    z: float
    time: float = 0.0
    filament: float = 0.0
    peak_rpm: float = 0.0


@dataclass
class Analysis:
    """Result of analysing a G-code program."""

    moves: list[Move]
    issues: list[Issue]
    print_time: float  # s, motion + dwell; excludes heating, homing and probing
    motion_time: float
    filament_mm: float
    filament_g: float
    filament_cost: float
    extruded_volume: float  # mm^3
    travel_mm: float
    print_mm: float
    bounds_min: tuple[float, float, float] | None  # of extruding moves
    bounds_max: tuple[float, float, float] | None
    peak_rpm: dict[str, float]
    peak_flow: float  # mm^3/s
    motor_steps: dict[str, int]  # total absolute microsteps
    role_time: dict[str, float]
    layers: list[LayerStats]

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        rows = [
            ("Result", "PASS" if self.ok else f"FAIL - {len(self.errors)} error type(s)"),
            ("Print time", f"{format_time(self.print_time)} (without heating, homing, probing)"),
            ("Filament", f"{self.filament_mm / 1000:.2f} m / {self.filament_g:.1f} g / "
                         f"{self.filament_cost:.2f} cost units"),
            ("Layers", str(len(self.layers))),
            ("Peak motor speed", f"X+Y {self.peak_rpm['A']:.0f}  X-Y {self.peak_rpm['B']:.0f}  "
                                 f"Z {self.peak_rpm['Z']:.0f} rpm"),
            ("Peak flow", f"{self.peak_flow:.1f} mm3/s"),
        ]
        if self.bounds_min:
            low = " ".join(f"{v:.2f}" for v in self.bounds_min)
            high = " ".join(f"{v:.2f}" for v in self.bounds_max)
            rows.append(("Printed bounds", f"[{low}] .. [{high}] mm"))
        text = "\n".join(f"{k + ':':<18}{v}" for k, v in rows)
        return "\n".join([text, *map(str, self.issues)])


def format_time(seconds: float) -> str:
    total = int(round(seconds))
    hours, minutes, secs = total // 3600, total % 3600 // 60, total % 60
    return f"{hours}h {minutes}m {secs}s" if hours else f"{minutes}m {secs}s"


class GCodeAnalyzer:
    """Runs a whole program through interpreter, planner, kinematics and validator."""

    def __init__(self, config: P300Config | None = None):
        self.config = config or P300Config()

    def analyze_file(self, path: str | Path) -> Analysis:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return self.analyze(fh)

    def analyze(self, source: str | Iterable[str]) -> Analysis:
        machine, slicing = self.config.machine, self.config.slicing
        interpreter = GCodeInterpreter(self.config)
        planner = TrapezoidalPlanner(self.config)
        kinematics = CoreXYKinematics(self.config)
        issues: dict[tuple[str, str], Issue] = {}
        moves: list[Move] = []
        segment: list[Move] = []  # moves since the last full stop
        dwell = 0.0

        def report(issue: Issue) -> None:
            # One entry per problem type and axis, counting repetitions.
            key = (issue.code, issue.message[:2] if issue.code in
                   ("OUT_OF_BOUNDS", "UNHOMED_MOVE") else
                   issue.message if issue.code == "UNKNOWN_COMMAND" else "")
            if key in issues:
                issues[key].count += 1
            else:
                issues[key] = issue

        def flush() -> None:
            planner.plan(segment)
            moves.extend(segment)
            segment.clear()

        for command in parse_gcode(source):
            for event in interpreter.execute(command):
                if isinstance(event, Move):
                    segment.append(planner.prepare(event))
                elif isinstance(event, Issue):
                    report(event)
                elif isinstance(event, DwellEvent):
                    flush()
                    dwell += event.seconds
                elif isinstance(event, HomeEvent) or (isinstance(event, HeatEvent) and event.wait):
                    flush()
            if interpreter.halted:
                report(Issue("warning", "EMERGENCY_STOP", "program contains M112",
                             command.line_number))
                break
        flush()

        area = machine.filament_area
        peak = {"A": 0.0, "B": 0.0, "Z": 0.0}
        steps = {"A": 0.0, "B": 0.0, "Z": 0.0, "E": 0.0}
        role_time: dict[str, float] = {}
        layers: dict[int, LayerStats] = {}
        low, high = [math.inf] * 3, [-math.inf] * 3
        filament = travel = printed = peak_flow = motion = primed = 0.0
        for m in moves:
            rx, ry, rz, re_ = m.ratios
            ra, rb, _, _ = kinematics.to_motors(rx, ry)
            rpm_a = kinematics.belt_rpm(abs(ra) * m.v_cruise)
            rpm_b = kinematics.belt_rpm(abs(rb) * m.v_cruise)
            peak["A"], peak["B"] = max(peak["A"], rpm_a), max(peak["B"], rpm_b)
            peak["Z"] = max(peak["Z"], kinematics.z_rpm(abs(rz) * m.v_cruise))
            for axis, ratio, scale in (("A", ra, machine.xy_steps_per_mm),
                                       ("B", rb, machine.xy_steps_per_mm),
                                       ("Z", rz, machine.z_steps_per_mm),
                                       ("E", re_, machine.e_steps_per_mm)):
                steps[axis] += abs(ratio) * m.distance * scale
            motion += m.duration
            role_time[m.role or "Unlabelled"] = role_time.get(m.role or "Unlabelled", 0) + m.duration
            filament += m.de
            fed = m.de + min(primed, 0.0)  # filament beyond refilling a retraction
            primed = min(primed + m.de, 0.0)
            if m.kinematic and m.de > 0:
                printed += m.distance
                for point in (m.start, m.end):
                    for i in range(3):
                        low[i], high[i] = min(low[i], point[i]), max(high[i], point[i])
            elif m.kinematic:
                travel += m.distance
            if m.de > 0 and (m.kinematic or fed > 1.0):
                flow = re_ * m.v_cruise * area
                peak_flow = max(peak_flow, flow)
                if flow > machine.max_volumetric_flow * 1.001:
                    report(Issue("error", "EXCESSIVE_FLOW",
                                 f"{flow:.1f} mm3/s exceeds the hotend limit of "
                                 f"{machine.max_volumetric_flow:g} mm3/s", m.line_number))
            if m.layer >= 0:
                stats = layers.get(m.layer)
                if stats is None:
                    stats = layers[m.layer] = LayerStats(m.layer, m.end[2])
                if m.kinematic and m.de > 0:
                    stats.z = m.end[2]
                stats.time += m.duration
                stats.filament += m.de
                stats.peak_rpm = max(stats.peak_rpm, rpm_a, rpm_b)

        grams = filament * area / 1000.0 * slicing.filament_density
        return Analysis(
            moves=moves, issues=sorted(issues.values(), key=lambda i: (i.severity, i.line_number)),
            print_time=motion + dwell, motion_time=motion, filament_mm=filament, filament_g=grams,
            filament_cost=grams / 1000.0 * slicing.filament_cost_per_kg,
            extruded_volume=filament * area, travel_mm=travel, print_mm=printed,
            bounds_min=tuple(low) if printed else None, bounds_max=tuple(high) if printed else None,
            peak_rpm=peak, peak_flow=peak_flow,
            motor_steps={k: round(v) for k, v in steps.items()},
            role_time=role_time, layers=[layers[k] for k in sorted(layers)])
