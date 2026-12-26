"""Self-contained HTML5 canvas viewer for any G-code file."""

from __future__ import annotations

import base64
import json
import math
from pathlib import Path

import numpy as np

from .gcode_engine import Analysis, GCodeAnalyzer, format_time
from .machine_config import P300Config

TEMPLATE = Path(__file__).with_name("viewer_template.html")
JUMP = 255  # record that only repositions the pen (after homing)

# name, CSS colour variable, keywords found in ;TYPE: comments of common slicers
KINDS = (
    ("Outer wall", "--outer", ("outer", "external", "overhang")),
    ("Inner wall", "--inner", ("inner wall", "wall-inner", "perimeter")),
    ("Sparse infill", "--sparse", ("sparse", "internal infill", "fill")),
    ("Solid infill", "--solid", ("solid", "bridge", "gap")),
    ("Top / bottom", "--skin", ("top", "bottom", "skin", "ironing")),
    ("Skirt, brim, purge", "--skirt", ("skirt", "brim", "purge", "support", "custom", "prime")),
    ("Travel", "--travel", ("travel",)),
)
_MATCH_ORDER = (0, 4, 3, 1, 5, 6, 2)  # specific words before generic ones


def classify(role: str) -> int:
    """Index into KINDS for a slicer's role name; unknown extrusions count as inner wall."""
    lower = role.lower()
    for index in _MATCH_ORDER:
        if any(word in lower for word in KINDS[index][2]):
            return index
    return 1


def _encode(values, dtype) -> str:
    return base64.b64encode(np.asarray(values, dtype=dtype).tobytes()).decode("ascii")


def build_html(analysis: Analysis, config: P300Config, name: str = "G-code") -> str:
    """Render an analysed program into one HTML document without external resources."""
    if not analysis.layers:
        raise ValueError("the G-code contains no printed layers to show")
    x, y, t, vs, vc, ve, up, down, kind = ([] for _ in range(9))
    layer_of: list[int] = []
    kind_time = [0.0] * len(KINDS)
    known: dict[str, int] = {}
    index = {stats.index: k for k, stats in enumerate(analysis.layers)}

    def record(px, py, dt, speeds, ramps, k, layer):
        x.append(px), y.append(py), t.append(dt)
        vs.append(speeds[0]), vc.append(speeds[1]), ve.append(speeds[2])
        up.append(ramps[0]), down.append(ramps[1]), kind.append(k), layer_of.append(layer)

    position = None
    current = 0
    part: list[tuple[float, float]] = []  # end points of printed lines
    extra: list[tuple[float, float]] = []  # the same for skirt, brim and purge line
    for m in analysis.moves:
        # Moves before the first layer (purge line) are shown with it.
        current = max(current, index.get(m.layer, 0))
        if position != m.start[:2]:
            record(*m.start[:2], 0.0, (0, 0, 0), (0, 0), JUMP, current)
        if m.role not in known:
            known[m.role] = classify(m.role)
        k = known[m.role]
        planar = math.hypot(m.ratios[0], m.ratios[1]) if m.kinematic else 0.0
        record(*m.end[:2], m.duration, (m.v_start * planar, m.v_cruise * planar, m.v_end * planar),
               ((m.v_cruise - m.v_start) / m.a_limit, (m.v_cruise - m.v_end) / m.a_limit), k, current)
        kind_time[k] += m.duration
        if m.de > 0 and planar > 0:  # a line of plastic, not a prime
            (extra if k == 5 else part).extend((m.start[:2], m.end[:2]))
        position = m.end[:2]

    bounds = np.searchsorted(layer_of, np.arange(len(analysis.layers) + 1)).tolist()
    layer_time = np.bincount(layer_of, weights=t, minlength=len(analysis.layers)).tolist()
    layers = [{"start": bounds[k], "end": bounds[k + 1], "z": round(s.z, 4),
               "time": round(layer_time[k], 4), "filament": round(s.filament, 3),
               "rpm": round(s.peak_rpm, 1)} for k, s in enumerate(analysis.layers)]
    layers[0]["rpm"] = _peak_rpm(analysis, layers[0], config)

    # Frame the part itself: skip skirt and purge line unless there is nothing else.
    px, py = np.array(part or extra or [m.end[:2] for m in analysis.moves]).T
    width = config.slicing.line_width
    machine = config.machine
    stats = [
        ("Print time", format_time(analysis.print_time)),
        ("Layers", str(len(layers))),
        ("Filament", f"{analysis.filament_mm / 1000:.2f} m"),
        ("Weight", f"{analysis.filament_g:.1f} g"),
        ("Material cost", f"{analysis.filament_cost:.2f}"),
        ("Part size", f"{np.ptp(px) + width:.1f} × {np.ptp(py) + width:.1f} × "
                      f"{analysis.bounds_max[2]:.1f} mm"),
        ("Peak stepper_x (X+Y)", f"{analysis.peak_rpm['A']:.0f} rpm"),
        ("Peak stepper_y (X-Y)", f"{analysis.peak_rpm['B']:.0f} rpm"),
        ("Peak flow", f"{analysis.peak_flow:.1f} mm³/s"),
    ]
    data = {
        "name": name, "machine": f"{machine.name} · {machine.bed_x:g} × {machine.bed_y:g} × "
                                 f"{machine.bed_z:g} mm",
        "bed": [machine.bed_x, machine.bed_y], "rotationDistance": machine.xy_rotation_distance,
        "lineWidth": width, "ok": analysis.ok,
        "part": [float(px.min()), float(py.min()), float(px.max()), float(py.max())],
        "issues": [str(issue) for issue in analysis.issues], "stats": stats, "layers": layers,
        "kinds": [{"name": n, "color": c, "time": round(s, 3)}
                  for (n, c, _), s in zip(KINDS, kind_time)],
        "x": _encode(x, "<f4"), "y": _encode(y, "<f4"), "t": _encode(t, "<f4"),
        "vs": _encode(vs, "<f4"), "vc": _encode(vc, "<f4"), "ve": _encode(ve, "<f4"),
        "up": _encode(up, "<f4"), "down": _encode(down, "<f4"), "kind": _encode(kind, "u1"),
    }
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return TEMPLATE.read_text(encoding="utf-8").replace("__P300_DATA__", payload, 1)


def _peak_rpm(analysis: Analysis, first_layer: dict, config: P300Config) -> float:
    """Peak of the first layer including the moves that come before it."""
    count = first_layer["end"]
    peak = max(((max(abs(m.ratios[0] + m.ratios[1]), abs(m.ratios[0] - m.ratios[1])) * m.v_cruise)
                for m in analysis.moves[:count]), default=0.0)
    return round(peak / config.machine.xy_rotation_distance * 60.0, 1)


def write_preview(gcode_path: str | Path, html_path: str | Path | None = None,
                  config: P300Config | None = None, analysis: Analysis | None = None) -> Path:
    """Create the viewer for a G-code file; returns the HTML path."""
    config = config or P300Config()
    gcode_path = Path(gcode_path)
    html_path = Path(html_path) if html_path else gcode_path.with_name(gcode_path.stem + "_preview.html")
    analysis = analysis or GCodeAnalyzer(config).analyze_file(gcode_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(build_html(analysis, config, gcode_path.name), encoding="utf-8")
    return html_path
