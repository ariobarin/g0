"""Pairwise BREP interference check used by verify_xy_toolhead.py."""

from __future__ import annotations

import re

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from hw_lib import B, P

# Overlaps that are the intended model of a real contact (belt envelope includes its teeth).
INTENDED = [
    (r"^belt_", r"(pulley|idler_(left|right)_)"),        # teeth meshed with pulley / idler grooves
    (r"^belt_", r"^toolhead_backplate$"),                # teeth meshed with printed clamp teeth
    (r"_shaft$", r"_front_bell$"),
    (r"^gear_", r"^gear_"),                              # meshing gear envelopes
    (r"^m2p5_fan_", r"^toolhead_backplate$"),            # self-tapping threads in a 2.1 mm pilot
    (r"^M2p5_mcu_fan_", r"^mcu_fan_bracket$"),           # same
]


def frame_context():
    """Plain boxes for the top frame, only used as obstacles / render context."""
    x, y, e, z = P.FRAME_X / 2, P.FRAME_Y / 2, P.EXT, P.FRAME_Z
    out = []
    for sx in (-1, 1):
        a, b = sorted((sx * x, sx * (x - e)))
        out.append((f"frame_top_y_{sx}", B(a, b, -y + e, y - e, z - e, z)))
        for sy in (-1, 1):
            c, d = sorted((sy * y, sy * (y - e)))
            out.append((f"frame_post_{sx}_{sy}", B(a, b, c, d, z - 100, z)))
    for sy in (-1, 1):
        c, d = sorted((sy * y, sy * (y - e)))
        out.append((f"frame_top_x_{sy}", B(-x + e, x - e, c, d, z - e, z)))
    return out


def _vol(a, b) -> float:
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    if not op.IsDone():
        raise RuntimeError("boolean failed")
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), g)
    return abs(g.Mass())


def clashes(items, tol=0.05, skip_same=lambda a, b: False):
    """items: [(name, workplane)] -> [(a, b, mm3)] of unintended overlaps above tol mm3."""
    dat = [(n, w.val(), w.val().BoundingBox()) for n, w in items]
    hits, tested = [], 0
    for i, (na, sa, ba) in enumerate(dat):
        for nb, sb, bb in dat[i + 1:]:
            if (ba.xmin >= bb.xmax or bb.xmin >= ba.xmax or ba.ymin >= bb.ymax or bb.ymin >= ba.ymax
                    or ba.zmin >= bb.zmax or bb.zmin >= ba.zmax):
                continue
            if skip_same(na, nb):
                continue
            if na.startswith("frame_") and nb.startswith("frame_"):
                continue
            # T-slot bolts reach into the solid stand-in beams
            if {na[:6], nb[:6]} & {"frame_"} and (na.startswith("m5_") or nb.startswith("m5_")):
                continue
            if any((re.search(p, na) and re.search(q, nb)) or (re.search(p, nb) and re.search(q, na)) for p, q in INTENDED):
                continue
            tested += 1
            v = _vol(sa, sb)
            if v > tol:
                hits.append((na, nb, round(v, 2)))
    return hits, tested
