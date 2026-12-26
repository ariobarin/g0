"""p300_studio for the P180 Mini: same slicer and checks, with Cartesian motors and the P180 PRINT_END.

    .venv/Scripts/python.exe p180-mini/software/p180_slice.py slice part.stl -o part.gcode
    .venv/Scripts/python.exe p180-mini/software/p180_slice.py demo -o demo_output

All p300_studio commands work. p180.yaml is used unless you pass -c. Nothing in p300-corexy/ is changed on disk.
Do not run p300_studio directly for this machine: it would park at Y290 and count CoreXY motor speeds.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "p180.yaml"
sys.path.insert(0, str(HERE.parents[1] / "p300-corexy" / "software"))

from p300_studio import cli, controller, gcode_engine, slicer  # noqa: E402
from p300_studio.machine_config import P300Config  # noqa: E402


class CartesianKinematics(gcode_engine.CoreXYKinematics):
    """One motor per axis: "A" is X, "B" is Y."""

    @staticmethod
    def to_motors(dx, dy, dz=0.0, de=0.0):
        return dx, dy, dz, de

    @staticmethod
    def to_cartesian(da, db, dz=0.0, de=0.0):
        return da, db, dz, de


def expand_print_end(z: float, bed_z: float) -> list[str]:
    """Plain G-code equivalent of PRINT_END in firmware/macros.cfg."""
    lift = max(min(10.0, bed_z - z), 0.0)
    return ["G91", "G1 E-2 F2700", f"G1 Z{lift:.3f} F600", "G90", "G1 X0 Y180 F9000", "M104 S0", "M140 S0", "M106 S0"]


def activate() -> None:
    for module in (gcode_engine, controller):
        module.CoreXYKinematics = CartesianKinematics
    for module in (gcode_engine, slicer):
        module.expand_print_end = expand_print_end


def load_config() -> P300Config:
    return P300Config.load(CONFIG)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    activate()
    if argv and not argv[0].startswith("-") and not any(a in ("-c", "--config") or a.startswith("--config=") for a in argv):
        argv[1:1] = ["-c", str(CONFIG)]
    return cli.main(argv)


if __name__ == "__main__":
    sys.exit(main())
