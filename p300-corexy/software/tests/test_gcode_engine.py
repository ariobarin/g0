import math
from pathlib import Path

import pytest

from p300_studio.gcode_engine import (CoreXYKinematics, GCodeAnalyzer, Move, TrapezoidalPlanner,
                                      parse_line)
from p300_studio.machine_config import P300Config

READY = "G28\nM109 S210\nG90\nM83\nG1 X100 Y100 Z1 F9000\n"


def analyze(body, config=None):
    return GCodeAnalyzer(config).analyze(READY + body)


# ------------------------------------------------------------------ parser

def test_parser():
    c = parse_line("N12 G1 X10.5 Y-3 E.25 F1200 ; wall *77")
    assert (c.name, c.comment) == ("G1", "wall *77")
    assert c.params == {"X": 10.5, "Y": -3.0, "E": 0.25, "F": 1200.0}
    assert parse_line("g1x1y2").params == {"X": 1.0, "Y": 2.0}
    assert parse_line("G1 X5*34").params == {"X": 5.0}
    assert parse_line("G1 (move) X5").params == {"X": 5.0}
    assert parse_line("G28 X").params == {"X": None}
    assert parse_line("PRINT_START BED=60 EXTRUDER=215").params == {"BED": "60", "EXTRUDER": "215"}
    assert parse_line("M117 Hello X1").params == {"TEXT": "Hello X1"}
    assert parse_line("   ") is None
    assert parse_line(";LAYER:3").comment == "LAYER:3"


# ------------------------------------------------------------------ kinematics

def test_corexy_transform(config):
    k = CoreXYKinematics(config)
    assert k.to_motors(10, 0) == (10, 10, 0, 0)
    assert k.to_motors(0, 10) == (10, -10, 0, 0)
    assert k.to_motors(10, 10, 1, 2) == (20, 0, 1, 2)
    assert k.to_motors(10, -10) == (0, 20, 0, 0)
    for x, y in ((3.2, -7.1), (-120, 44)):
        assert k.to_cartesian(*k.to_motors(x, y))[:2] == pytest.approx((x, y))
    assert k.to_steps(40, -20, 8, 0) == (3200, -1600, 12800, 0)
    assert k.belt_rpm(300) == 450
    assert k.z_rpm(10) == pytest.approx(300)


def test_peak_rpm_and_steps():
    straight = analyze("G1 X250 F18000\n")
    assert straight.peak_rpm["A"] == straight.peak_rpm["B"] == pytest.approx(450)
    diagonal = analyze("G1 X250 Y250 F18000\n")
    assert diagonal.peak_rpm["A"] == pytest.approx(450 * math.sqrt(2))
    # From the home position (150, 150, 10) to (100, 100, 1): A = -100 mm, B = 0
    assert analyze("").motor_steps == {"A": 100 * 80, "B": 0, "Z": 9 * 1600, "E": 0}


# ------------------------------------------------------------------ planner

def plan(config, *points, speed=100.0, accel=1000.0):
    planner = TrapezoidalPlanner(config)
    return planner.plan([planner.prepare(Move(tuple(a), tuple(b), 0.0, speed, accel))
                         for a, b in zip(points, points[1:])])


def test_trapezoid_and_triangle(config):
    (m,) = plan(config, (0, 0, 0), (100, 0, 0))
    # 5 mm up, 90 mm cruise, 5 mm down at 1000 mm/s^2
    assert m.v_cruise == 100
    assert m.duration == pytest.approx(0.1 + 0.9 + 0.1)
    (m,) = plan(config, (0, 0, 0), (4, 0, 0))
    assert m.v_cruise == pytest.approx(math.sqrt(1000 * 4))
    assert m.duration == pytest.approx(2 * math.sqrt(4 / 1000))


def test_collinear_moves_do_not_slow_down(config):
    whole = sum(m.duration for m in plan(config, (0, 0, 0), (100, 0, 0)))
    pieces = plan(config, *[(x, 0, 0) for x in range(0, 101)])
    assert sum(m.duration for m in pieces) == pytest.approx(whole)


def test_corner_speeds(config):
    a, b = plan(config, (0, 0, 0), (100, 0, 0), (100, 100, 0))
    assert a.v_end == b.v_start == pytest.approx(5.0)  # square corner velocity
    a, b = plan(config, (0, 0, 0), (100, 0, 0), (0, 0, 0))
    assert a.v_end == pytest.approx(0, abs=1e-6)  # reversal
    a, b = plan(config, (0, 0, 0), (100, 0, 0), (200, 20, 0))
    assert 5 < a.v_end < 100


def test_profile_is_continuous_and_within_limits(cube, config):
    machine = config.machine
    previous = None
    for m in cube.analysis.moves:
        assert max(m.v_start, m.v_end) <= m.v_cruise + 1e-9 <= m.v_limit + 2e-9
        for v in (m.v_start, m.v_end):  # reachable within the move
            assert m.v_cruise ** 2 - v ** 2 <= 2 * m.a_limit * m.distance + 1e-6
        if m.kinematic:
            assert abs(m.ratios[2]) * m.v_cruise <= machine.max_z_velocity + 1e-9
            assert math.hypot(*m.ratios[:2]) * m.v_cruise <= machine.max_velocity + 1e-9
        if previous is not None:
            assert m.v_start == pytest.approx(previous.v_end, abs=1e-9)
        previous = m


def test_z_and_extruder_limits():
    z = analyze("G1 Z101 F60000\n").moves[-1]
    assert (z.v_cruise, z.a_limit) == pytest.approx((10, 100))
    e = analyze("G1 E-50 F60000\n").moves[-1]
    assert e.v_cruise == pytest.approx(60)


def test_time_against_klipper():
    """The file header holds the duration computed by Klipper's own planner for this file."""
    text = (Path(__file__).parent / "data" / "klipper_reference.gcode").read_text()
    reference = float(text.splitlines()[0].split("=")[1])
    config = P300Config()  # limits Klipper was given when the reference was made
    config.machine.max_accel, config.machine.max_z_velocity, config.machine.max_z_accel = 8000, 15, 200
    result = GCodeAnalyzer(config).analyze("G28\nM109 S215\n" + text)
    assert result.ok and len(result.moves) > 1000
    assert result.motion_time == pytest.approx(reference, rel=0.01)


def test_dwell_counts_towards_print_time():
    assert analyze("G4 P1500\nG4 S2\n").print_time - analyze("").print_time == pytest.approx(3.5)


# ------------------------------------------------------------------ modal behaviour

def test_absolute_relative_and_g92():
    r = analyze("G91\nG1 X10 F6000\nG1 X10\nG90\nG92 X0\nG1 X5 Y120\n")
    assert r.ok
    assert r.moves[-1].end == pytest.approx((125, 120, 1))


def test_extrusion_modes_give_the_same_filament():
    relative = analyze("M83\nG1 X110 E1 F1200\nG1 X120 E1\n")
    absolute = analyze("M82\nG92 E0\nG1 X110 E1 F1200\nG1 X120 E2\nG92 E0\nG1 X130 E0\n")
    assert relative.filament_mm == pytest.approx(2)
    assert absolute.filament_mm == pytest.approx(2)


def test_g90_keeps_relative_extrusion_in_klipper_only(config):
    body = "M83\nG90\nG1 X110 E1 F1200\nG1 X120 E1\n"
    assert analyze(body, config).filament_mm == pytest.approx(2)
    config.slicing.gcode_flavor = "reprap"
    assert analyze(body, config).filament_mm == pytest.approx(1)


@pytest.mark.parametrize("line, turns", [
    ("G2 X110 Y90 I0 J-10", 0.25),
    ("G3 X110 Y90 I0 J-10", 0.75),
    ("G3 X120 Y100 I10 J0", 0.5),
    ("G2 X100 Y100 I10 J0", 1.0),
    ("G2 X110 Y90 R10", 0.25),
    ("G2 X110 Y90 R-10", 0.75),
    ("G3 X110 Y90 R10", 0.25),
])
def test_arcs(line, turns):
    r = analyze(line + " E2 F3000\n")
    assert r.ok
    assert r.print_mm == pytest.approx(turns * 2 * math.pi * 10, rel=1e-3)
    assert r.filament_mm == pytest.approx(2)


def test_filament_statistics(config):
    r = analyze("G1 X200 E100 F600\n", config)
    grams = 100 * math.pi * 0.875 ** 2 / 1000 * 1.24
    assert r.filament_g == pytest.approx(grams)
    assert r.filament_cost == pytest.approx(grams / 1000 * 20)


# ------------------------------------------------------------------ validator

@pytest.mark.parametrize("body, code", [
    ("G1 X301", "OUT_OF_BOUNDS"),
    ("G1 Y-0.1", "OUT_OF_BOUNDS"),
    ("G1 Z300.5", "OUT_OF_BOUNDS"),
    ("G1 Z-1", "OUT_OF_BOUNDS"),
    ("M104 S301", "OVER_TEMP_NOZZLE"),
    ("M140 S111", "OVER_TEMP_BED"),
    ("M190 S-5", "OVER_TEMP_BED"),
    ("M104 S0\nG1 X110 E1 F600", "COLD_EXTRUSION"),
    ("G1 X200 E40 F6000", "EXCESSIVE_FLOW"),
    ("G1 E50 F1200", "EXCESSIVE_FLOW"),
    ("G2 X150 Y100 I2 J0", "BAD_ARC"),
    ("G1 X50 F0", "BAD_FEEDRATE"),
])
def test_validator_errors(body, code):
    result = analyze(body + "\n")
    assert [issue.code for issue in result.errors] == [code]
    assert not result.ok


def test_arc_that_bulges_out_of_the_bed():
    result = analyze("G1 X10 Y100\nG2 X10 Y140 I0 J20 F3000\n")  # both end points are inside
    assert [i.code for i in result.errors] == ["OUT_OF_BOUNDS"]


def test_unhomed_and_unheated_programs():
    result = GCodeAnalyzer().analyze("G1 X10 F600\n")
    assert [i.code for i in result.errors] == ["UNHOMED_MOVE"]
    result = GCodeAnalyzer().analyze("G28\nM104 S210\nM83\nG1 X10 E1 F600\n")
    assert result.ok and [i.code for i in result.warnings] == ["COLD_EXTRUSION_RISK"]


def test_normal_retraction_is_not_flagged():
    result = analyze("G1 X110 E0.4 F1200\nG1 E-0.8 F2700\nG0 X150 F18000\nG1 E0.8 F2700\n")
    assert result.ok and result.peak_flow < 24


def test_repeated_issues_are_counted():
    result = analyze("G1 X310\nG1 X320\nG1 Y310\n")
    assert [(i.message[0], i.count) for i in result.errors] == [("X", 2), ("Y", 1)]


def test_unknown_commands_are_warnings():
    result = analyze("M9999\n@pause\nSET_SOMETHING A=1\n")
    assert result.ok and [i.code for i in result.warnings] == ["UNKNOWN_COMMAND"] * 3
