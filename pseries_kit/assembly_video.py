"""Piece-by-piece assembly animation: every part flies in along its real insertion vector, in build order.

    render_piece_by_piece_video(steps, "build.mp4", "Gearbox", "24 steps")

One step of the manifest:
    {"step_num": 7, "group_name": "02 Drive", "part_label": "Motor", "qty": 1,
     "source_type": "BUY",                      MAKE or BUY (PRINT and ORDER are accepted as MAKE by FDM and BUY)
     "process": "CNC",                          MAKE: FDM, CNC, SHEET, PCB ...        BUY: COTS ...
     "tags": ["6061-T6", "2 setups"],           MAKE: material, machine, anything true of the part
     "dfm": "PASS",                             MAKE: verdict, or the part's result from fast_verify.parallel_dfm_check
     "vendor": "DigiKey", "sku": "...", "price": 12.5,                               BUY
     "badge": "...",                            replaces the composed badge text
     "callout": "4x M3x8 into the plate",       how it is joined
     "insertion_vector": (0, 0, 120),           from the installed position to the start of the flight, mm
     "camera_azimuth": -50, "camera_elevation": 25,     degrees; azimuth 0 looks from +X, -90 from -Y, Z is up
     "view_radius": 80,                         optional close-up: mm shown around the parts; default fits parts and flight
     "parts": [(shape, (r, g, b)), ...],        in installed position
     "moves": [{"insertion_vector": ..., "parts": [...]}, ...]}    instead of "parts": several motions one after the other,
                                                for example a bracket and then its screws, each along its own axis
     "via": [(0, 0, 8), ...]                    waypoints of a bent way, offsets passed from the installed position outward

The card shows only what the manifest says: a MAKE step without "dfm" reads "DFM NOT CHECKED". Pass the result of
fast_verify.check_build_sequence as path_results to show the measured insertion result as well.
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RATE = 48000
SLATE = np.array([0.50, 0.54, 0.60])            # settled parts drift toward this while a new one flies
BG_TOP, BG_LOW = (0.80, 0.83, 0.87), (0.95, 0.96, 0.97)
CARD, INK, SOFT, TRACK = (22, 27, 34), (240, 244, 248), (150, 161, 176), (52, 60, 72)
TEAL, AMBER, RED, GREY = (45, 201, 172), (246, 178, 64), (238, 92, 92), (120, 131, 146)
KIND = {"MAKE": ("MAKE", True), "BUY": ("BUY", False), "PRINT": ("3D PRINT", True), "ORDER": ("ORDER", False)}
# shares of one step: camera move ends, flight starts, part locks
CAM_END, FLY_START, LOCK = 0.42, 0.16, 0.66


# =============================================================================
# Text and card
# =============================================================================
def _font(size: float, bold: bool = False):
    for f in (("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(f, round(size))
        except OSError:
            pass
    return ImageFont.load_default(size=round(size))


def _wrap(d: ImageDraw.ImageDraw, text: str, font, width: float, most: int) -> list[str]:
    lines, cur = [], ""
    for w in str(text).split():
        t = f"{cur} {w}".strip()
        if cur and d.textlength(t, font=font) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines = [ln for ln in [*lines, cur] if ln]
    cut = len(lines) > most
    lines = lines[:most]
    for i, ln in enumerate(lines):
        if d.textlength(ln, font=font) > width or (cut and i == most - 1):
            while ln and d.textlength(ln + "…", font=font) > width:
                ln = ln[:-1]
            lines[i] = ln.rstrip() + "…"
    return lines


def _badges(step: dict, path_result: dict | None) -> list[tuple[str, tuple]]:
    """[(text, color)]: where the part comes from, then what was checked."""
    word, make = KIND[step["source_type"]]
    if step.get("badge"):
        text = str(step["badge"])
    elif make:
        process = step.get("process") if step["source_type"] == "MAKE" else None
        text = " · ".join(str(x) for x in [word, process, *step.get("tags", ())] if x)
    else:
        price = step.get("price")
        price = f"${price:,.2f}" if isinstance(price, (int, float)) else price
        text = " · ".join(str(x) for x in [word, step.get("vendor"), step.get("sku"), price, *step.get("tags", ())] if x)
    out = [(text, TEAL if make else AMBER)]
    if make:
        v = step.get("dfm")
        v = v.get("verdict") if isinstance(v, dict) else v
        out.append((f"DFM {v}", {"PASS": TEAL, "WARN": AMBER, "FAIL": RED}.get(v, GREY)) if v else ("DFM NOT CHECKED", GREY))
    if path_result:
        st = path_result["status"]
        out.append({"clear": ("PATH CLEAR", TEAL), "skipped": ("PATH NOT CHECKED", GREY)}.get(st, (f"PATH {st.upper()}", RED)))
    return out


def _card(step: dict, i: int, n: int, k: float, path_result: dict | None) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """RGBA card of one step and the pixel box of its progress track."""
    w, m = round(600 * k), 30 * k
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    small, name, body, pill = _font(21 * k, True), _font(38 * k, True), _font(25 * k), _font(20 * k, True)
    title = _wrap(d, step["part_label"] + (f"  ×{step['qty']}" if step.get("qty", 1) != 1 else ""), name, w - 2 * m, 2)
    note = _wrap(d, step.get("callout", ""), body, w - 2 * m, 3)
    rows, x = [[]], 0.0
    for text, color in _badges(step, path_result):
        text = _wrap(d, text, pill, w - 2 * m - 28 * k, 1)[0]
        pw = d.textlength(text, font=pill) + 28 * k
        if rows[-1] and x + pw > w - 2 * m:
            rows.append([])
            x = 0.0
        rows[-1].append((x, pw, text, color))
        x += pw + 10 * k
    h = round(2 * m + (70 + 48 * len(title) + 48 * len(rows) + (6 + 34 * len(note) if note else 0) - 14) * k)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 20 * k, fill=(*CARD, 238))
    y = m - 6 * k
    label = f"Step {step.get('step_num', i + 1):02d} / {n:02d}" if isinstance(step.get("step_num", 1), int) else f"Step {step['step_num']} / {n}"
    d.text((m, y), label, font=small, fill=INK)
    group = _wrap(d, step["group_name"], small, w - 2 * m - d.textlength(label, font=small) - 24 * k, 1)
    if group:
        d.text((w - m, y), group[0], font=small, fill=SOFT, anchor="ra")
    y += 38 * k
    track = (round(m), round(y), round(w - m), round(y + 7 * k))
    d.rounded_rectangle(track, 3 * k, fill=TRACK)
    y += 26 * k
    for ln in title:
        d.text((m, y), ln, font=name, fill=INK)
        y += 48 * k
    y += 12 * k
    for row in rows:
        for x, pw, text, color in row:
            d.rounded_rectangle((m + x, y, m + x + pw, y + 38 * k), 19 * k, fill=(*(round(c * 0.22 + b * 0.78) for c, b in zip(color, CARD)), 255), outline=color, width=max(1, round(1.5 * k)))
            d.text((m + x + 14 * k, y + 19 * k), text, font=pill, fill=color, anchor="lm")
        y += 48 * k
    if note:
        y += 6 * k
        for ln in note:
            d.text((m, y), ln, font=body, fill=(206, 214, 224))
            y += 34 * k
    return im, track


def _title_card(title: str, lines: Sequence[str], k: float) -> Image.Image:
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    big, body, m, w = _font(60 * k, True), _font(28 * k), 40 * k, 1000 * k
    head = _wrap(d, title, big, w, 2)
    text = [ln for s in lines if s for ln in _wrap(d, s, body, w, 2)]
    wide = max(*(d.textlength(t, font=big) for t in head), *(d.textlength(t, font=body) for t in text), 1) if head or text else 1
    im = Image.new("RGBA", (round(wide + 2 * m), round(2 * m + 72 * k * len(head) + 40 * k * len(text))), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 24 * k, fill=(*CARD, 238))
    y = m - 8 * k
    for t in head:
        d.text((m, y), t, font=big, fill=INK)
        y += 72 * k
    y += 8 * k
    for t in text:
        d.text((m, y), t, font=body, fill=SOFT)
        y += 40 * k
    return im


def _paste(frame: np.ndarray, card: np.ndarray, x: int, y: int, alpha: float) -> None:
    """Blend an RGBA array into the frame, clipped to it."""
    h, w = min(card.shape[0], frame.shape[0] - y), min(card.shape[1], frame.shape[1] - x)
    if h <= 0 or w <= 0 or alpha <= 0:
        return
    c = card[:h, :w]
    a = c[:, :, 3:4].astype(np.float32) * (alpha / 255)
    roi = frame[y:y + h, x:x + w]
    roi[:] = (roi * (1 - a) + c[:, :, :3] * a + 0.5).astype(np.uint8)


# =============================================================================
# Sound
# =============================================================================
def _whoosh(seconds: float, rng) -> np.ndarray:
    from scipy.signal import butter, sosfilt
    n = max(int(seconds * RATE), 64)
    t = np.linspace(0, 1, n)
    x = rng.standard_normal(n)
    low = sosfilt(butter(2, [180, 700], "bandpass", fs=RATE, output="sos"), x)
    high = sosfilt(butter(2, [700, 2600], "bandpass", fs=RATE, output="sos"), x)
    y = (low * t + 0.6 * high * (1 - t)) * np.sin(np.pi * t ** 0.6) ** 2
    return 0.10 * y / (np.abs(y).max() + 1e-9)


def _click(rng) -> np.ndarray:
    n = int(0.16 * RATE)
    t = np.arange(n) / RATE
    f = 1 + 0.05 * rng.uniform(-1, 1)
    y = 0.9 * np.sin(2 * np.pi * 2100 * f * t) * np.exp(-t * 170) + 0.8 * np.sin(2 * np.pi * 310 * f * t) * np.exp(-t * 55)
    y += 0.7 * rng.standard_normal(n) * np.exp(-t * 520)
    late = int(0.022 * RATE)                                        # second, softer contact: the latch
    y[late:] += 0.45 * np.sin(2 * np.pi * 2900 * f * t[:-late]) * np.exp(-t[:-late] * 260)
    return 0.30 * y / np.abs(y).max()


def _write_wav(path: Path, seconds: float, events: list[tuple[float, float]]) -> None:
    from scipy.io import wavfile
    rng = np.random.default_rng(7)
    mix = np.zeros(int(round(seconds * RATE)) + RATE)
    for start, lock in events:
        for at, y in ((start, _whoosh(lock - start, rng)), (lock, _click(rng))):
            i = int(at * RATE)
            y = y[:max(len(mix) - i, 0)]
            mix[i:i + len(y)] += y
    mix = np.tanh(mix[:int(round(seconds * RATE))])
    wavfile.write(path, RATE, (np.repeat(mix[:, None], 2, 1) * 32767).astype(np.int16))


# =============================================================================
# Scene
# =============================================================================
def _poly(shapes, tol: float):
    """One vtkPolyData with split normals and one with the feature edges, for several shapes together."""
    import vtk
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    v, f, n = [], [], 0
    for s in shapes:
        a, b = s.tessellate(tol, 0.25)
        if b:
            v.append(np.array([p.toTuple() for p in a]))
            f.append(np.array(b, np.int64) + n)
            n += len(a)
    if not v:
        raise ValueError("nothing to draw in this step")
    v, f = np.vstack(v), np.vstack(f)
    pts, cells = vtk.vtkPoints(), vtk.vtkCellArray()
    pts.SetData(numpy_to_vtk(v, deep=True))
    cells.SetCells(len(f), numpy_to_vtkIdTypeArray(np.c_[np.full(len(f), 3), f].ravel(), deep=True))
    raw = vtk.vtkPolyData()
    raw.SetPoints(pts)
    raw.SetPolys(cells)
    clean = vtk.vtkCleanPolyData()                                  # joins the faces, so seams and smooth joins draw no line
    clean.SetInputData(raw)
    clean.ToleranceIsAbsoluteOn()
    clean.SetAbsoluteTolerance(1e-4)
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(clean.GetOutputPort())
    normals.SetFeatureAngle(30.0)
    normals.SplittingOn()
    normals.ConsistencyOff()
    normals.Update()
    edges = vtk.vtkFeatureEdges()
    edges.SetInputConnection(clean.GetOutputPort())
    edges.SetFeatureAngle(30.0)
    edges.BoundaryEdgesOff()
    edges.NonManifoldEdgesOff()
    edges.ManifoldEdgesOff()
    edges.ColoringOff()
    edges.Update()
    return normals.GetOutput(), edges.GetOutput(), v.min(0), v.max(0)


class _Group:
    """All shapes of one color in one step: a surface, its edges, and a ghost that shows through what hides it."""

    def __init__(self, polys, color, width):
        import vtk
        self.color = np.array(color, float)
        dark = self.color.mean() < 0.3
        self.line = np.minimum(self.color + 0.20, 1) if dark else self.color * 0.45

        def actor(poly):
            m = vtk.vtkPolyDataMapper()
            m.SetInputData(poly)
            m.ScalarVisibilityOff()
            a = vtk.vtkActor()
            a.SetMapper(m)
            return a

        self.face, self.edge, self.ghost = actor(polys[0]), actor(polys[1]), actor(polys[0])
        p = self.face.GetProperty()
        p.SetInterpolationToPhong()
        p.SetAmbient(0.24)
        p.SetDiffuse(0.74)
        p.SetSpecular(0.22)
        p.SetSpecularPower(28)
        self.edge.GetMapper().SetResolveCoincidentTopologyToPolygonOffset()
        self.edge.GetProperty().SetLineWidth(width)
        self.edge.GetProperty().LightingOff()
        self.ghost.GetProperty().SetColor(*(c / 255 for c in TEAL))
        self.ghost.GetProperty().LightingOff()
        self.ghost.GetProperty().BackfaceCullingOn()
        self.ghost.VisibilityOff()
        self.state = None

    def set(self, offset=(0.0, 0.0, 0.0), muted=0.0, glow=0.0, opacity=1.0, visible=True, ghost=0.0):
        s = (*np.round(offset, 4), round(muted, 3), round(glow, 3), round(opacity, 3), visible, round(ghost, 3))
        if s == self.state:
            return
        self.state = s
        for a in (self.face, self.edge, self.ghost):
            a.SetVisibility(bool(visible))
            a.SetPosition(*offset)
        self.ghost.SetVisibility(bool(visible and ghost > 0.01))
        self.ghost.GetProperty().SetOpacity(ghost)
        hot = np.array(TEAL) / 255
        c = self.color * (1 - 0.55 * muted) + SLATE * 0.55 * muted
        self.face.GetProperty().SetColor(*(c * (1 - 0.06 * glow) + hot * 0.06 * glow))
        e = self.line * (1 - 0.5 * muted) + SLATE * 0.5 * muted
        self.edge.GetProperty().SetColor(*(e * (1 - 0.6 * glow) + hot * 0.6 * glow))
        for a in (self.face, self.edge):
            a.GetProperty().SetOpacity(opacity)


def _smooth(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def _direction(az: float, el: float) -> np.ndarray:
    a, e = math.radians(az), math.radians(el)
    return np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])


_FIELDS = ("group_name", "part_label", "source_type", "insertion_vector", "camera_azimuth", "camera_elevation")


def _validate(steps: Sequence[dict]) -> None:
    if not steps:
        raise ValueError("steps_manifest is empty")
    for i, s in enumerate(steps):
        lost = [f for f in _FIELDS if f not in s]
        if lost:
            raise ValueError(f"step {i + 1}: missing {lost}")
        if s["source_type"] not in KIND:
            raise ValueError(f"step {i + 1}: source_type must be one of {sorted(KIND)}")
        if ("moves" in s) == ("parts" in s) or ("moves" in s and not s["moves"]):
            raise ValueError(f"step {i + 1}: needs either parts or moves")
        for m in [s, *s.get("moves", ())]:
            if len(m["insertion_vector"]) != 3 or not any(m["insertion_vector"]):
                raise ValueError(f"step {i + 1}: insertion_vector must be three numbers and not zero")
        if not all(m.get("parts") for m in s.get("moves", [s])):
            raise ValueError(f"step {i + 1}: no parts")


def _along(route: np.ndarray, share: float) -> tuple[np.ndarray, np.ndarray]:
    """(offset at this share of the route, the points of the route from the installed position up to it)."""
    size = np.linalg.norm(np.diff(route, axis=0), axis=1)
    left = share * size.sum()
    done = [route[0]]
    for a, b, d in zip(route, route[1:], size):
        done.append(a + (b - a) * min(1.0, left / d))
        left -= d
        if left <= 0:
            break
    return done[-1], np.array(done)


def _windows(count: int) -> list[tuple[float, float]]:
    """(start, lock) of every move as shares of the step. The flights overlap, the locks come one by one."""
    span = LOCK - FLY_START
    fly = span if count == 1 else span * max(0.34, 1.6 / (count + 0.6))
    late = (span - fly) / max(count - 1, 1)
    return [(FLY_START + j * late, FLY_START + j * late + fly) for j in range(count)]


def render_piece_by_piece_video(steps_manifest: Sequence[dict], output_mp4_path: str | Path, title: str, subtitle: str,
                                resolution: tuple[int, int] = (1920, 1080), fps: int = 30, *, step_seconds: float = 2.8,
                                intro_seconds: float = 2.0, outro_seconds: float = 3.5, tess_tol: float = 0.08,
                                path_results: dict | None = None, contact_sheet_path: str | Path | None = None, crf: int = 18,
                                verbose: bool = False) -> dict:
    """Render the build as an H.264 + AAC MP4 and a 3 x 3 contact sheet taken from the finished file.

    A step may override its length with "seconds". path_results is the result of fast_verify.check_build_sequence.
    Returns paths, timings and what ffprobe reads from the file. Raises if encoding fails.
    """
    import vtk
    from vtkmodules.util.numpy_support import vtk_to_numpy

    from .fast_verify import as_shape, moves_of, route_of
    t0 = time.perf_counter()
    _validate(steps_manifest)
    W, H = resolution
    if W % 2 or H % 2:
        raise ValueError("resolution must be even in both directions")
    k = H / 1080
    n = len(steps_manifest)
    checks = path_results["steps"] if path_results else [None] * n
    if len(checks) != n:
        raise ValueError("path_results does not belong to this manifest")

    # --- geometry, tessellated once
    ren, over = vtk.vtkRenderer(), vtk.vtkRenderer()
    groups, box = [], []
    for s in steps_manifest:
        by: dict[tuple, list] = {}
        for m, mv in enumerate(moves_of(s)):
            for shape, color in mv["parts"]:
                by.setdefault((m, tuple(float(c) for c in color)), []).append(as_shape(shape))
        g, lo, hi = [], np.full(3, np.inf), np.full(3, -np.inf)
        for (m, color), shapes in by.items():
            face, edge, a, b = _poly(shapes, tess_tol)
            g.append(_Group((face, edge), color, 1.3 * k))
            g[-1].move, g[-1].mid = m, (a + b) / 2
            lo, hi = np.minimum(lo, a), np.maximum(hi, b)
            ren.AddActor(g[-1].face)
            ren.AddActor(g[-1].edge)
            over.AddActor(g[-1].ghost)
        groups.append(g)
        box.append((lo, hi))
    t_tess = time.perf_counter() - t0
    lo_all, hi_all = np.min([b[0] for b in box], 0), np.max([b[1] for b in box], 0)
    center_all, r_all = (lo_all + hi_all) / 2, float(np.linalg.norm(hi_all - lo_all)) / 2

    # --- camera keys: (focal point, radius to show, azimuth, elevation), azimuth unwrapped to the short way round
    keys, prev_az = [], None
    done_lo, done_hi = np.full(3, np.inf), np.full(3, -np.inf)
    for s, (lo, hi) in zip(steps_manifest, box):
        done_lo, done_hi = np.minimum(done_lo, lo), np.maximum(done_hi, hi)
        v = np.array(s["insertion_vector"], float)
        near = v * min(1.0, 0.45 * r_all / np.linalg.norm(v))       # long flights start outside the frame
        a, b = np.minimum(lo, lo + near), np.maximum(hi, hi + near)
        focus = 0.6 * (lo + hi) / 2 + 0.4 * (a + b) / 2             # nearer to the joint than to the flight
        r = float(np.clip(np.linalg.norm(b - a) / 2 * 1.45, 0.40 * r_all, 1.05 * r_all))
        if s.get("view_radius"):                                    # small parts in a big machine
            focus, r = (lo + hi) / 2, float(s["view_radius"])
        az = float(s["camera_azimuth"])
        if prev_az is not None:
            az = prev_az + (az - prev_az + 180) % 360 - 180
        prev_az = az
        keys.append((focus, r, az, float(np.clip(s["camera_elevation"], -85, 85))))
    start = (center_all, r_all, keys[0][2] - 25, 24.0)
    end = (center_all, r_all * 1.04, keys[-1][2], 24.0)

    # --- lights and window
    ren.GradientBackgroundOn()
    ren.SetBackground(*BG_LOW)
    ren.SetBackground2(*BG_TOP)
    ren.AutomaticLightCreationOff()
    for pos, power in (((-0.6, 0.9, 1.2), 0.80), ((1.4, 0.3, 0.7), 0.38), ((0.0, 0.0, 1.0), 0.26), ((0.2, -1.0, 0.1), 0.18)):
        lamp = vtk.vtkLight()                                       # fixed to the camera, so no view is ever dark
        lamp.SetLightTypeToCameraLight()
        lamp.SetPosition(*pos)
        lamp.SetFocalPoint(0, 0, 0)
        lamp.SetIntensity(power)
        ren.AddLight(lamp)
    line = vtk.vtkLineSource()
    guide = vtk.vtkActor()
    guide.SetMapper(vtk.vtkPolyDataMapper())
    guide.GetMapper().SetInputConnection(line.GetOutputPort())
    guide.GetProperty().SetColor(*(c / 255 for c in TEAL))
    guide.GetProperty().SetLineWidth(2.2 * k)
    guide.GetProperty().LightingOff()
    over.AddActor(guide)
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(W, H)
    win.SetMultiSamples(8)
    win.SetNumberOfLayers(2)
    over.SetLayer(1)
    over.InteractiveOff()
    win.AddRenderer(ren)
    win.AddRenderer(over)
    cam = ren.GetActiveCamera()
    over.SetActiveCamera(cam)
    cam.SetViewAngle(28.0)
    half = math.radians(14.0)

    def look(key, shift: float):
        p, r, az, el = key
        d = _direction(az, el)
        dist = r / math.sin(half)
        cam.SetFocalPoint(*p)
        cam.SetPosition(*(p + d * dist))
        cam.SetViewUp(0, 0, 1)
        cam.SetWindowCenter(-shift, 0)                              # the card covers the lower left, so the subject sits right of the middle
        ren.ResetCameraClippingRange()                              # tight around what is visible: depth precision hides hidden edges

    def mix(a, b, t):
        return tuple(x * (1 - t) + y * t for x, y in zip(a, b))

    # --- timeline
    length = [float(s.get("seconds", step_seconds)) for s in steps_manifest]
    windows = [_windows(len(moves_of(s))) for s in steps_manifest]
    begin = np.concatenate([[intro_seconds], intro_seconds + np.cumsum(length)])
    frames = int(round((begin[-1] + outro_seconds) * fps))
    seconds = frames / fps
    cards = [_card(s, i, n, k, c) for i, (s, c) in enumerate(zip(steps_manifest, checks))]
    cards = [(np.asarray(im), tr) for im, tr in cards]
    made = sum(KIND[s["source_type"]][1] for s in steps_manifest)
    intro = np.asarray(_title_card(title, [subtitle], k))
    outro = np.asarray(_title_card(title, [subtitle, f"{n} steps · {made} make · {n - made} buy"], k))
    margin = round(54 * k)
    shift_max = 0.20 if W > H else 0.0
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.SetInputBufferTypeToRGB()
    grab.ReadFrontBufferOff()

    def pose(t: float):
        """Put actors and camera where they belong at time t. Returns (card, x, y, alpha, step index, progress)."""
        guide.VisibilityOff()
        if t < begin[0]:
            for g in (g for gs in groups for g in gs):
                g.set()
            u = t / begin[0]
            look(mix(start, (*start[:2], start[2] + 14, start[3]), u), 0.0)
            return intro, margin, H - margin - intro.shape[0], min(1, u * 5, (1 - u) * 6), None, 0.0
        if t >= begin[-1]:
            for g in (g for gs in groups for g in gs):
                g.set()
            u = (t - begin[-1]) / max(outro_seconds, 1e-6)
            e = _smooth(u / 0.45)
            look(mix(keys[-1], (*end[:2], end[2] + 50 * u, end[3]), e), shift_max * (1 - e))
            return outro, margin, H - margin - outro.shape[0], min(1, max(0, u - 0.2) * 5), None, 1.0
        i = int(np.searchsorted(begin, t, "right")) - 1
        u = (t - begin[i]) / length[i]
        wins = windows[i]
        settle = _smooth((u - LOCK) / 0.18)
        mute = _smooth(u / 0.12) * (1 - settle)
        for j, gs in enumerate(groups):
            for g in gs:
                if j < i:
                    g.set(muted=mute)
                elif j > i:
                    g.set(visible=False)
        fly = []
        for (a, b), mv in zip(wins, moves_of(steps_manifest[i])):
            x = min(max((u - a) / (b - a), 0.0), 1.0)
            fly.append((x, *_along(route_of(mv), (1 - x) ** 3)))    # cubic ease-out
        for g in groups[i]:
            x, off, _ = fly[g.move]
            g.set(offset=off, glow=1 - settle, opacity=min(1.0, x * 8), visible=u >= wins[g.move][0], ghost=0.09 * min(1.0, x * 8) * (1 - settle))
        lead = next((m for m, (x, *_) in enumerate(fly) if u >= wins[m][0] and x < 1), None)     # the guide line follows the next part to lock
        if lead is not None:
            x, _, way = fly[lead]
            c = (box[i][0] + box[i][1]) / 2 if len(fly) == 1 else np.mean([g.mid for g in groups[i] if g.move == lead], axis=0)
            pts = vtk.vtkPoints()
            for p in way:
                pts.InsertNextPoint(*(c + p))
            line.SetPoints(pts)
            guide.GetProperty().SetOpacity(0.7 * (1 - x))
            guide.VisibilityOn()
        first = (*start[:2], start[2] + 14, start[3]) if i == 0 else keys[i - 1]
        e = _smooth(u / CAM_END)
        look(mix(first, keys[i], e), shift_max * (e if i == 0 else 1.0))
        card, _ = cards[i]
        fade = min(1.0, u / 0.10) if i == 0 else 1.0
        return card, margin, H - margin - card.shape[0], fade, i, (i + _smooth(u / LOCK)) / n

    out = Path(output_mp4_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.stem + ".part.mp4")
    with tempfile.TemporaryDirectory(prefix="pseries_vid_", ignore_cleanup_errors=True) as tmp:
        wav, log = Path(tmp) / "sfx.wav", Path(tmp) / "ffmpeg.log"
        _write_wav(wav, seconds, [(b + p * d, b + q * d) for b, d, w in zip(begin, length, windows) for p, q in w])
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
               "-i", str(wav), "-map", "0:v", "-map", "1:a", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264",
               "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(part)]
        with log.open("wb") as err:
            enc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
            try:
                for f in range(frames):
                    card, x, y, alpha, i, progress = pose(f / fps)
                    win.Render()
                    grab.Modified()
                    grab.Update()
                    im = grab.GetOutput()
                    a = vtk_to_numpy(im.GetPointData().GetScalars()).reshape(H, W, 3)[::-1].copy()
                    _paste(a, card, x, y, alpha)
                    if i is not None and alpha >= 1:
                        x0, y0, x1, y1 = cards[i][1]
                        a[y + y0:y + y1 + 1, x + x0:x + x0 + round((x1 - x0) * progress)] = TEAL
                    enc.stdin.write(a.tobytes())
                    if verbose and f % (fps * 5) == 0:
                        print(f"  frame {f}/{frames}", flush=True)
                enc.stdin.close()
                code = enc.wait(timeout=600)
            except OSError:
                code = enc.wait(timeout=60) or 1                    # the encoder died; its log says why
            except BaseException:
                enc.kill()
                enc.wait()
                with contextlib.suppress(OSError):                  # the first error matters, not a leftover file
                    part.unlink(missing_ok=True)
                raise
            finally:
                win.Finalize()
        if code:
            part.unlink(missing_ok=True)
            raise RuntimeError(f"ffmpeg failed: {log.read_text(errors='replace')[-1500:]}")
    part.replace(out)
    t_render = time.perf_counter() - t0 - t_tess

    # nine moments: flights and locked parts across the build, and the finished assembly
    moments = [t for b, d in zip(begin, length) for t in (b + (FLY_START + 0.18 * (LOCK - FLY_START)) * d, b + 0.86 * d)]
    moments = [moments[round(j)] for j in np.linspace(0, len(moments) - 1, 8)] + [seconds - 2 / fps]
    sheet = make_contact_sheet(out, moments, contact_sheet_path or out.with_name(out.stem + "_contact_sheet.png"))
    return {"mp4": str(out), "contact_sheet": str(sheet), "steps": n, "frames": frames, "seconds": round(seconds, 3),
            "size_mb": round(out.stat().st_size / 1e6, 2), "probe": probe(out), "tessellate_s": round(t_tess, 2), "render_s": round(t_render, 2),
            "render_fps": round(frames / t_render, 1), "elapsed_s": round(time.perf_counter() - t0, 2)}


# =============================================================================
# The finished file
# =============================================================================
def probe(mp4: str | Path) -> dict:
    """What ffprobe reads from the file, and whether the index is at the front (faststart)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next(s for s in j["streams"] if s["codec_type"] == "audio")
    head = Path(mp4).read_bytes()
    return {"video": v["codec_name"], "width": v["width"], "height": v["height"], "pix_fmt": v["pix_fmt"], "fps": v["r_frame_rate"],
            "frames": int(v.get("nb_frames", 0)), "audio": a["codec_name"], "audio_kbps": round(int(a.get("bit_rate", 0)) / 1000), "seconds": round(float(j["format"]["duration"]), 3),
            "faststart": 0 <= head.find(b"moov") < head.find(b"mdat")}


def make_contact_sheet(mp4: str | Path, seconds: Sequence[float], output_png: str | Path, cols: int = 3, tile_width: int = 640) -> Path:
    """Decode frames of a video at the given times and tile them, so the sheet shows what the file really contains."""
    tiles = []
    for t in seconds:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={tile_width}:-2:flags=lanczos",
                            "-f", "image2pipe", "-c:v", "ppm", "-"], capture_output=True, check=True)
        if not r.stdout:
            raise RuntimeError(f"no frame at {t:.2f} s in {mp4}")
        tiles.append(Image.open(io.BytesIO(r.stdout)).convert("RGB"))
    w, h = tiles[0].size
    gap = 6
    rows = -(-len(tiles) // cols)
    sheet = Image.new("RGB", (cols * w + (cols + 1) * gap, rows * h + (rows + 1) * gap), CARD)
    d, f = ImageDraw.Draw(sheet), _font(15, True)
    for i, (im, t) in enumerate(zip(tiles, seconds)):
        x, y = gap + (i % cols) * (w + gap), gap + (i // cols) * (h + gap)
        sheet.paste(im, (x, y))
        d.text((x + w - 10, y + 8), f"{t:.1f} s", font=f, fill=CARD, anchor="ra")
    output_png = Path(output_png)
    output_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_png)
    return output_png
