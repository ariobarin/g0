"""Command line: python -m p300_studio.cli slice|analyze|simulate|preview|send|config|demo"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .controller import (JobProgress, MoonrakerClient, PrinterController, PrinterError,
                         SerialTransport, Telemetry, VirtualP300)
from .gcode_engine import Analysis, GCodeAnalyzer, format_time
from .machine_config import ADHESION_TYPES, GCODE_FLAVORS, INFILL_PATTERNS, ConfigError, P300Config
from .sample_models import write_samples
from .slicer import Slicer, SlicingError
from .web_preview import write_preview

# option -> (slicing field, type, help)
OVERRIDES = {
    "layer-height": ("layer_height", float, "layer height in mm"),
    "first-layer-height": ("first_layer_height", float, "first layer height in mm"),
    "line-width": ("line_width", float, "extrusion width in mm"),
    "walls": ("wall_count", int, "number of perimeters"),
    "top-layers": ("top_layers", int, "solid top layers"),
    "bottom-layers": ("bottom_layers", int, "solid bottom layers"),
    "nozzle-temp": ("nozzle_temp", float, "nozzle temperature in C (all layers)"),
    "bed-temp": ("bed_temp", float, "bed temperature in C"),
    "flow": ("extrusion_multiplier", float, "extrusion multiplier"),
}


def load_config(args: argparse.Namespace) -> P300Config:
    config = P300Config.load(args.config) if args.config else P300Config()
    s = config.slicing
    for option, (name, _, _) in OVERRIDES.items():
        value = getattr(args, option.replace("-", "_"), None)
        if value is not None:
            setattr(s, name, value)
            if name == "nozzle_temp":
                s.nozzle_temp_first_layer = value
    if getattr(args, "infill", None) is not None:
        s.infill_density = args.infill / 100.0
    for name in ("infill_pattern", "adhesion", "gcode_flavor"):
        if getattr(args, name, None):
            setattr(s, name, getattr(args, name))
    return config.validate()


def run_simulation(path: Path, config: P300Config, factor: float = 0.0,
                   quiet: bool = False) -> VirtualP300:
    """Stream a file to the virtual printer while showing progress."""
    state = {"line": 0, "total": 1, "shown": 0.0}

    def show(t: Telemetry) -> None:
        now = time.monotonic()
        if quiet or now - state["shown"] < 0.2:
            return
        state["shown"] = now
        print(f"\r{state['line'] / state['total']:6.1%}  {t.state:<9} layer {max(t.layer, 0) + 1:<4} "
              f"nozzle {t.nozzle:5.1f}/{t.nozzle_target:.0f}  bed {t.bed:5.1f}/{t.bed_target:.0f}  "
              f"X{t.x:7.2f} Y{t.y:7.2f} Z{t.z:7.2f}  t={format_time(t.time)}   ", end="", flush=True)

    def progress(p: JobProgress) -> None:
        state["line"], state["total"] = p.line, p.total

    printer = VirtualP300(config, on_telemetry=show, realtime_factor=factor)
    try:
        PrinterController(printer, config).stream_file(path, progress)
    finally:
        if state["shown"]:
            print()
    print(f"Simulated print finished: {format_time(printer.time)} including heating and homing, "
          f"{format_time(printer.motion_time)} moving, {printer.filament_mm / 1000:.2f} m filament.")
    return printer


def report(analysis: Analysis) -> int:
    print(analysis.summary())
    return 0 if analysis.ok else 1


def cmd_slice(args: argparse.Namespace) -> int:
    config = load_config(args)
    result = Slicer(config).slice_file(args.stl, args.scale, tuple(args.center) if args.center else None)
    output = result.save(args.output or Path(args.stl).with_suffix(".gcode"))
    print(f"Wrote {output}")
    if args.preview:
        print(f"Wrote {write_preview(output, None, config, result.analysis)}")
    for warning in result.warnings[:len(result.warnings) - len(result.analysis.issues)]:
        print(f"WARNING {warning}")
    return report(result.analysis)


def cmd_analyze(args: argparse.Namespace) -> int:
    return report(GCodeAnalyzer(load_config(args)).analyze_file(args.gcode))


def cmd_simulate(args: argparse.Namespace) -> int:
    run_simulation(Path(args.gcode), load_config(args), args.speed)
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    print(f"Wrote {write_preview(args.gcode, args.output, load_config(args))}")
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    config = load_config(args)
    analysis = GCodeAnalyzer(config).analyze_file(args.gcode)
    if not analysis.ok and not args.force:
        report(analysis)
        print("Not sent: the file fails the safety checks (use --force to override).")
        return 1
    if args.moonraker:
        MoonrakerClient(args.moonraker, args.api_key).print_file(args.gcode)
        print("Uploaded and started.")
        return 0
    transport = SerialTransport(args.port, args.baud)
    controller = PrinterController(transport, config)
    try:
        controller.stream_file(args.gcode, lambda p: print(f"\r{p.fraction:6.1%}", end="", flush=True))
        print("\nFinished.")
    except KeyboardInterrupt:
        controller.emergency_stop()
        print("\nEmergency stop sent.")
        return 130
    finally:
        transport.close()
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    load_config(args).save(args.output)
    print(f"Wrote {args.output}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Slice, validate, preview and simulate every built-in model."""
    config = load_config(args)
    directory = Path(args.output)
    status = 0
    for name, stl in write_samples(directory).items():
        print(f"\n=== {name} ===")
        result = Slicer(config).slice_file(stl)
        gcode = result.save(directory / f"{name}.gcode")
        html = write_preview(gcode, None, config, result.analysis)
        status |= report(result.analysis)
        run_simulation(gcode, config, quiet=True)
        for path in (stl, gcode, html):
            print(f"  {path}")
    return status


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="p300_studio", description="Slicer, G-code analyzer, "
                                     "simulator and controller for the P300 CoreXY printer.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-c", "--config", help="YAML configuration (default: built-in P300 values)")
    process = argparse.ArgumentParser(add_help=False)
    for option, (_, kind, text) in OVERRIDES.items():
        process.add_argument(f"--{option}", type=kind, help=text)
    process.add_argument("--infill", type=float, metavar="PERCENT", help="sparse infill, 0-100")
    process.add_argument("--infill-pattern", choices=INFILL_PATTERNS)
    process.add_argument("--adhesion", choices=ADHESION_TYPES)
    process.add_argument("--gcode-flavor", choices=GCODE_FLAVORS,
                         help="klipper uses the PRINT_START macro, reprap writes plain G-code")
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("slice", parents=[common, process], help="slice an STL file")
    p.add_argument("stl")
    p.add_argument("-o", "--output", help="G-code file (default: next to the STL)")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--center", type=float, nargs=2, metavar=("X", "Y"))
    p.add_argument("--preview", action="store_true", help="also write the HTML viewer")
    p.set_defaults(run=cmd_slice)

    p = commands.add_parser("analyze", parents=[common], help="validate a file, estimate time and cost")
    p.add_argument("gcode")
    p.set_defaults(run=cmd_analyze)

    p = commands.add_parser("simulate", parents=[common], help="print on the virtual P300")
    p.add_argument("gcode")
    p.add_argument("--speed", type=float, default=0.0,
                   help="1 = real time, 10 = ten times faster, 0 = as fast as possible")
    p.set_defaults(run=cmd_simulate)

    p = commands.add_parser("preview", parents=[common], help="write the HTML toolpath viewer")
    p.add_argument("gcode")
    p.add_argument("-o", "--output")
    p.set_defaults(run=cmd_preview)

    p = commands.add_parser("send", parents=[common], help="print on a real machine")
    p.add_argument("gcode")
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("--moonraker", metavar="URL", help="Klipper host, e.g. http://p300.local:7125")
    target.add_argument("--port", help="serial port of a printer that accepts G-code")
    p.add_argument("--baud", type=int, default=250000)
    p.add_argument("--api-key")
    p.add_argument("--force", action="store_true", help="send even if the safety checks fail")
    p.set_defaults(run=cmd_send)

    p = commands.add_parser("config", parents=[common, process], help="write a YAML configuration file")
    p.add_argument("output")
    p.set_defaults(run=cmd_config)

    p = commands.add_parser("demo", parents=[common, process], help="run everything on the sample models")
    p.add_argument("-o", "--output", default="demo_output")
    p.set_defaults(run=cmd_demo)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except (ConfigError, SlicingError, PrinterError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
