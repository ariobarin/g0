"""STL to G-code slicer for the P300 CoreXY."""

from __future__ import annotations

import logging
import math
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import trimesh

from . import geometry as geo
from .gcode_engine import (Analysis, GCodeAnalyzer, expand_print_end, expand_print_start,
                           format_time)
from .geometry import Region
from .machine_config import P300Config

log = logging.getLogger(__name__)

CONTOUR_TOLERANCE = 0.005  # mm, simplification of sliced contours
MIN_SPARSE_AREA = 10.0  # mm^2, smaller sparse pockets are printed solid
OVERHANG_ANGLE = 55.0  # degrees from vertical that print without support

SKIRT, BRIM = "Skirt", "Brim"
OUTER, INNER = "Outer wall", "Inner wall"
SPARSE, SOLID = "Sparse infill", "Internal solid infill"
TOP, BOTTOM = "Top surface", "Bottom surface"


class SlicingError(ValueError):
    """The model cannot be sliced (empty, unreadable or larger than the build volume)."""


@dataclass
class Path2D:
    """One continuous extrusion."""

    points: np.ndarray
    role: str
    closed: bool = False

    def length(self) -> float:
        return geo.loop_length(self.points) if self.closed else geo.polyline_length(self.points)


@dataclass
class Layer:
    index: int
    z: float  # nozzle height
    height: float
    region: Region
    paths: list[Path2D] = field(default_factory=list)


@dataclass
class SliceResult:
    gcode: str
    layers: list[Layer]
    analysis: Analysis
    warnings: list[str]

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.gcode, encoding="utf-8", newline="\n")
        return path


# --------------------------------------------------------------------------- mesh handling

def load_mesh(path: str | Path) -> trimesh.Trimesh:
    """Load a binary or ASCII STL (or anything else trimesh reads) as one mesh."""
    try:
        mesh = trimesh.load(path, force="mesh")
    except Exception as exc:
        raise SlicingError(f"cannot read {path}: {exc}") from exc
    if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces):
        raise SlicingError(f"{path} contains no triangles")
    return mesh


def prepare_mesh(mesh: trimesh.Trimesh, config: P300Config, scale: float = 1.0,
                 center: tuple[float, float] | None = None) -> tuple[trimesh.Trimesh, list[str]]:
    """Repair, scale and place a mesh on the bed; checks it against the build volume."""
    machine = config.machine
    warnings: list[str] = []
    if scale <= 0:
        raise SlicingError("scale must be positive")
    mesh = mesh.copy()
    mesh.merge_vertices()
    if not mesh.is_winding_consistent:
        _fix_winding(mesh)
        warnings.append("Some triangles were facing the wrong way and have been flipped.")
    if not mesh.is_watertight:
        warnings.append("Mesh is not watertight; open contours are closed with straight lines.")
    elif mesh.volume < 0:
        mesh.invert()
    mesh.apply_scale(scale)
    low, high = mesh.bounds
    size = high - low
    limits = np.array([machine.bed_x, machine.bed_y, machine.bed_z])
    if np.any(size > limits + 1e-6):
        raise SlicingError("model size {:.1f} x {:.1f} x {:.1f} mm exceeds the {:g} x {:g} x {:g} "
                           "mm build volume".format(*size, *limits))
    if center is None:
        center = (machine.bed_x / 2, machine.bed_y / 2)
    middle = (low + high) / 2
    mesh.apply_translation([center[0] - middle[0], center[1] - middle[1], -low[2]])
    low, high = mesh.bounds
    if np.any(low[:2] < -1e-6) or np.any(high[:2] > limits[:2] + 1e-6):
        raise SlicingError(f"model placed at {center} reaches outside the bed")
    return mesh, warnings


def _fix_winding(mesh: trimesh.Trimesh) -> None:
    """Make neighbouring triangles agree and turn repaired bodies outside out."""
    faces = np.array(mesh.faces)
    by_edge: dict[tuple[int, int], list[tuple[int, bool]]] = defaultdict(list)
    for f, tri in enumerate(faces.tolist()):
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            by_edge[min(a, b), max(a, b)].append((f, a < b))
    neighbours: list[list[tuple[int, bool]]] = [[] for _ in faces]
    for shared in by_edge.values():
        if len(shared) == 2:
            (f, forward_f), (g, forward_g) = shared
            clash = forward_f == forward_g  # good neighbours traverse the edge oppositely
            neighbours[f].append((g, clash))
            neighbours[g].append((f, clash))
    flip: list[bool | None] = [None] * len(faces)
    for seed in range(len(faces)):
        if flip[seed] is not None:
            continue
        flip[seed] = False
        body = [seed]
        for f in body:  # grows while iterating: breadth-first
            for g, clash in neighbours[f]:
                if flip[g] is None:
                    flip[g] = flip[f] != clash
                    body.append(g)
        turned = [f for f in body if flip[f]]
        if not turned:
            continue  # consistent already; may be an intentional cavity
        faces[turned] = faces[turned][:, ::-1]
        a, b, c = np.asarray(mesh.vertices)[faces[body]].transpose(1, 0, 2)
        if np.sum(a * np.cross(b, c)) < 0:
            faces[body] = faces[body][:, ::-1]
    mesh.faces = faces


def layer_planes(height: float, first: float, step: float) -> list[tuple[float, float]]:
    """(nozzle z, layer height) of every layer whose mid-plane lies inside the model."""
    if height <= first / 2:
        return []
    count = max(0, math.ceil((height - first) / step - 0.5 - 1e-6))
    return [(first, first)] + [(first + step * (k + 1), step) for k in range(count)]


def slice_mesh(mesh: trimesh.Trimesh, heights: list[float]) -> tuple[list[Region], int]:
    """Exact cross-sections at the given heights, plus the number of open contours closed.

    Contours are linked through shared mesh edges rather than by comparing coordinates, so
    a watertight mesh always gives closed loops. Vertices exactly on a plane count as above
    it, which removes every degenerate case.
    """
    vertices, faces = np.asarray(mesh.vertices, float), np.asarray(mesh.faces, np.int64)
    tri_z = vertices[faces, 2]
    z_low, z_high = tri_z.min(axis=1), tri_z.max(axis=1)
    count = len(vertices)
    regions, repaired = [], 0
    for z in heights:
        f = faces[(z_low < z) & (z_high >= z)]
        if not len(f):
            regions.append([])
            continue
        above = vertices[f, 2] >= z
        succ = np.roll(f, -1, axis=1)
        above_next = np.roll(above, -1, axis=1)
        rows = np.arange(len(f))
        # Walking a face counter-clockwise seen from outside, the contour enters on the
        # descending edge and leaves on the ascending one with the material on its left.
        down = np.argmax(above & ~above_next, axis=1)
        up = np.argmax(~above & above_next, axis=1)
        keys, points = [], []
        for column in (down, up):
            a, b = f[rows, column], succ[rows, column]
            lo, hi = np.minimum(a, b), np.maximum(a, b)
            t = (z - vertices[lo, 2]) / (vertices[hi, 2] - vertices[lo, 2])
            points.append(vertices[lo, :2] + t[:, None] * (vertices[hi, :2] - vertices[lo, :2]))
            keys.append((lo * count + hi).tolist())
        loops, opened = _link_segments(keys[0], keys[1], points[0], points[1])
        repaired += opened
        loops = [geo.simplify(loop, CONTOUR_TOLERANCE) for loop in loops if len(loop) >= 3]
        regions.append(geo.normalize(loops))
    return regions, repaired


def _link_segments(start: list[int], end: list[int], p0: np.ndarray, p1: np.ndarray):
    """Join segments that share a mesh edge into loops; bridges gaps left by open meshes."""
    by_start: dict[int, list[int]] = defaultdict(list)
    for k, key in enumerate(start):
        by_start[key].append(k)
    has_predecessor = set(end)
    # Open chains must be walked from their free end, so those seeds come first.
    seeds = sorted(range(len(start)), key=lambda k: start[k] in has_predecessor)
    used = [False] * len(start)
    loops, chains = [], []
    for seed in seeds:
        if used[seed]:
            continue
        chain, k = [], seed
        while True:
            used[k] = True
            chain.append(k)
            following = [j for j in by_start.get(end[k], ()) if not used[j]]
            if not following:
                break
            k = following[0]
        if end[chain[-1]] == start[chain[0]]:
            loops.append(p0[chain])
        else:
            chains.append(np.vstack([p0[chain], p1[chain[-1]][None]]))
    opened = len(chains)
    while chains:
        path = chains.pop()
        while chains:
            gaps = [float(np.hypot(*(c[0] - path[-1]))) for c in chains]
            nearest = int(np.argmin(gaps))
            if gaps[nearest] >= float(np.hypot(*(path[0] - path[-1]))):
                break
            path = np.vstack([path, chains.pop(nearest)])
        loops.append(path)
    return loops, opened


# --------------------------------------------------------------------------- infill patterns

def rectilinear_paths(region: Region, angle: float, spacing: float,
                      min_length: float = 0.2) -> list[np.ndarray]:
    """Zig-zag fill whose lines always advance in one direction (monotonic).

    Lines on consecutive scanlines are chained while exactly one follows exactly one, and
    the resulting cells are ordered by their first scanline. Every line is therefore
    printed after the neighbour it leans on.
    """
    lines = geo.scanline_segments(region, angle, spacing)
    cells: list[list[tuple[int, float, float]]] = []
    active: list[int] = []  # cells whose last line is on the previous scanline
    previous = None
    for k, spans in lines:
        spans = spans[spans[:, 1] - spans[:, 0] >= min_length]
        if previous is None or k != previous + 1:
            active = []
        previous = k
        overlaps = [[c for c in active if cells[c][-1][1] < hi and cells[c][-1][2] > lo]
                    for lo, hi in spans]
        claims: dict[int, int] = defaultdict(int)
        for found in overlaps:
            for c in found:
                claims[c] += 1
        following = []
        for (lo, hi), found in zip(spans.tolist(), overlaps):
            if len(found) == 1 and claims[found[0]] == 1:
                cells[found[0]].append((k, lo, hi))
                following.append(found[0])
            else:
                cells.append([(k, lo, hi)])
                following.append(len(cells) - 1)
        active = following
    if not cells:
        return []

    c, s = math.cos(angle), math.sin(angle)
    back = np.array([[c, s], [-s, c]])
    zigzags = []
    for cell in cells:
        pts = []
        for i, (k, lo, hi) in enumerate(cell):
            y = (k + 0.5) * spacing
            pts += [(lo, y), (hi, y)] if i % 2 == 0 else [(hi, y), (lo, y)]
        zigzags.append(np.array(pts) @ back)
    # Drop connectors that would leave the fill area, e.g. across a notch.
    starts = [z[1:-1:2] for z in zigzags]
    ends = [z[2::2] for z in zigzags]
    allowed = geo.offset(region, 0.15 * min(spacing, 1.0), miter_limit=1.0)
    crossed = geo.segments_cross(allowed, np.vstack(starts), np.vstack(ends))
    paths, at = [], 0
    for z, joints in zip(zigzags, starts):
        cuts = np.flatnonzero(crossed[at:at + len(joints)]) * 2 + 2
        at += len(joints)
        paths.extend(np.split(z, cuts))
    return paths


def _thin_curve(line: np.ndarray, max_length: float, max_turn: float = 0.2) -> np.ndarray:
    """Keep one point per ``max_turn`` radians of bending or ``max_length`` of travel.

    Even turning matters for speed: the planner slows down for every corner angle, so a few
    sharp corners cost far more time than many shallow ones.
    """
    step = np.diff(line, axis=0)
    heading = np.unwrap(np.arctan2(step[:, 1], step[:, 0]))
    turn = np.concatenate([[0.0], np.abs(np.diff(heading))])
    progress = np.cumsum(np.maximum(turn / max_turn, np.hypot(*step.T) / max_length))
    keep = np.concatenate([[True], np.diff(np.floor(progress), prepend=0.0) > 0])
    keep[-1] = True
    return line[keep]


def gyroid_paths(region: Region, z: float, density: float, line_width: float) -> list[np.ndarray]:
    """Exact level-set curves of a gyroid cut at height z.

    Solves sin x cos y + sin y cos z + sin z cos x = 0 for y(x) or x(y), whichever is single
    valued per branch at this height. A gyroid has 3.0919 / a surface area per volume for
    cell size a; an isotropic surface leaves pi/4 of that as line length per area.
    """
    if not region:
        return []
    cell = math.pi / 4 * 3.0919 * line_width / density
    scale = 2 * math.pi / cell
    x0, y0, x1, y1 = (v * scale for v in geo.region_bounds(region))
    sz, cz = math.sin(z * scale), math.cos(z * scale)
    along_x = cz * cz >= 0.5
    lo, hi, across_lo, across_hi = (x0, x1, y0, y1) if along_x else (y0, y1, x0, x1)
    u = np.linspace(lo, hi, max(3, math.ceil((hi - lo) / (2 * math.pi / 96)) + 1))
    # Written as a cos(v) + b sin(v) = c, i.e. hypot(a, b) sin(v + phase) = c
    if along_x:  # v = y; the sign flip keeps b positive and the phase continuous
        sign = math.copysign(1.0, cz)
        a, b, c = np.sin(u) * sign, np.full_like(u, abs(cz)), -sz * np.cos(u) * sign
    else:  # v = x; a keeps its sign, so the phase is continuous already
        a, b, c = np.full_like(u, sz), np.cos(u), -np.sin(u) * cz
    phase = np.arctan2(a, b)
    half = np.arcsin(np.clip(c / np.hypot(a, b), -1.0, 1.0))
    turn = 2 * math.pi
    paths = []
    for period in range(math.floor(across_lo / turn) - 1, math.ceil(across_hi / turn) + 2):
        for branch in (half - phase, math.pi - half - phase):
            v = branch + turn * period
            if v.max() < across_lo or v.min() > across_hi:
                continue
            line = _thin_curve(np.column_stack([u, v] if along_x else [v, u]) / scale, cell / 8)
            paths += [p for p in geo.clip_polyline(region, line)
                      if geo.polyline_length(p) >= 2 * line_width]
    return paths


# --------------------------------------------------------------------------- slicer

class Slicer:
    def __init__(self, config: P300Config | None = None):
        self.config = (config or P300Config()).validate()

    # -- public API

    def slice_file(self, path: str | Path, scale: float = 1.0,
                   center: tuple[float, float] | None = None) -> SliceResult:
        return self.slice(load_mesh(path), Path(path).name, scale, center)

    def slice(self, mesh: trimesh.Trimesh, name: str = "model", scale: float = 1.0,
              center: tuple[float, float] | None = None) -> SliceResult:
        s = self.config.slicing
        mesh, warnings = prepare_mesh(mesh, self.config, scale, center)
        planes = layer_planes(float(mesh.bounds[1][2]), s.first_layer_height, s.layer_height)
        regions, repaired = slice_mesh(mesh, [z - h / 2 for z, h in planes])
        if repaired:
            warnings.append(f"Closed {repaired} open contour(s) caused by holes in the mesh.")
        while regions and not regions[-1]:
            regions.pop()
        if not regions:
            raise SlicingError("nothing to print: the model is thinner than one layer")
        layers = [Layer(i, z, h, region)
                  for i, ((z, h), region) in enumerate(zip(planes, regions))]
        self._fill_layers(layers, warnings)
        if not any(layer.paths for layer in layers):
            raise SlicingError("nothing to print: every feature is narrower than one line")
        self._add_adhesion(layers, warnings)
        self._check_purge_area(layers[0], warnings)
        gcode = GCodeWriter(self.config, name).write(layers)
        analysis = GCodeAnalyzer(self.config).analyze(gcode)
        gcode = _finish_header(gcode, analysis)
        warnings += [str(issue) for issue in analysis.issues]
        for text in warnings:
            log.warning("%s", text)
        return SliceResult(gcode, layers, analysis, warnings)

    # -- toolpaths

    def _fill_layers(self, layers: list[Layer], warnings: list[str]) -> None:
        w = self.config.slicing.line_width
        regions = [layer.region for layer in layers]
        thin: list[float] = []
        overhangs: list[float] = []
        previous: tuple | None = None
        for i, layer in enumerate(layers):
            region = layer.region
            if previous and geo.same_region(previous[0], region):
                walls, inner = previous[1], previous[2]
            else:
                walls, inner = self._walls(region)
                # Material that vanishes when shrunk by half a line cannot be printed.
                core = geo.offset(region, -w / 2 + 0.01)
                lost = geo.difference(region, geo.offset(core, w / 2 + 0.05))
                if geo.region_area(lost) > w * w:
                    thin.append(layer.z)
            previous = (region, walls, inner)
            if i and not geo.same_region(region, regions[i - 1]):
                reach = layer.height * math.tan(math.radians(OVERHANG_ANGLE)) + 0.05
                hanging = geo.difference(region, geo.offset(regions[i - 1], reach))
                if geo.region_area(geo.offset(hanging, -0.02)) > 1.0:
                    overhangs.append(layer.z)
            solid, sparse, role = self._classify(i, regions, inner)
            layer.paths = self._order(region, walls, self._infill(layer, solid, sparse, role))
        if thin:
            warnings.append(f"{len(thin)} layer(s) have walls thinner than one {w} mm line that "
                            f"will not print, first at z={thin[0]:.2f} mm.")
        if overhangs:
            warnings.append(f"{len(overhangs)} layer(s) have unsupported overhangs or bridges, first "
                            f"at z={overhangs[0]:.2f} mm; supports are not generated.")

    def _walls(self, region: Region) -> tuple[list[tuple[str, Region]], Region]:
        """Wall centre lines from the outside in, and the area left for infill."""
        s = self.config.slicing
        walls = []
        for k in range(s.wall_count):
            loops = geo.offset(region, -(k + 0.5) * s.line_width)
            if not loops:
                break
            walls.append((OUTER if k == 0 else INNER, loops))
        return walls, geo.offset(region, -s.wall_count * s.line_width)

    def _classify(self, i: int, regions: list[Region], inner: Region) -> tuple[Region, Region, str]:
        """Split the infill area of layer i into solid and sparse parts."""
        s = self.config.slicing
        n = len(regions)
        role = BOTTOM if i == 0 else TOP if i == n - 1 else SOLID
        if not inner:
            return [], [], role
        if s.infill_density >= 1.0:
            return inner, [], role
        exposed: Region = []
        for step, depth in ((1, s.top_layers), (-1, s.bottom_layers)):
            covered = inner
            for j in range(1, depth + 1):
                k = i + step * j
                if not 0 <= k < n or not covered:
                    covered = []
                    break
                if not geo.same_region(regions[k], regions[i]):
                    covered = geo.intersection(covered, regions[k])
            open_part = geo.difference(inner, covered)
            if step == 1 and role == SOLID and open_part:
                above = geo.difference(open_part, regions[i + 1])
                if geo.region_area(above) > 0.5 * geo.region_area(open_part):
                    role = TOP
            exposed = geo.union(exposed, open_part)
        if exposed:
            # Drop slivers, then grow the solid area so that it anchors on the sparse infill.
            sliver = 0.1 * s.line_width
            exposed = geo.offset(geo.offset(exposed, -sliver), sliver + s.line_width)
            exposed = geo.intersection(exposed, inner)
        sparse = geo.difference(inner, exposed)
        small = [loop for island in geo.split_islands(sparse)
                 if geo.region_area(island) < MIN_SPARSE_AREA for loop in island]
        if small:
            exposed = geo.union(exposed, small)
            sparse = geo.difference(sparse, small)
        return exposed, sparse if s.infill_density > 0 else [], role

    def _infill(self, layer: Layer, solid: Region, sparse: Region,
                role: str) -> list[tuple[str, list[np.ndarray]]]:
        s = self.config.slicing
        w = s.line_width
        shrink = -(0.5 - s.infill_overlap) * w
        diagonal = math.radians(45 if layer.index % 2 == 0 else 135)
        fills = [(role, rectilinear_paths(island, diagonal, w))
                 for island in geo.split_islands(geo.offset(solid, shrink))]
        area = geo.offset(sparse, shrink)
        if area:
            if s.infill_pattern == "rectilinear":
                paths = rectilinear_paths(area, diagonal, w / s.infill_density)
            elif s.infill_pattern == "grid":
                spacing = 2 * w / s.infill_density
                paths = [p for angle in (45, 135)
                         for p in rectilinear_paths(area, math.radians(angle), spacing)]
            else:
                paths = gyroid_paths(area, layer.z, s.infill_density, w)
            fills.append((SPARSE, paths))
        return fills

    @staticmethod
    def _order(region: Region, walls: list[tuple[str, Region]],
               fills: list[tuple[str, list[np.ndarray]]]) -> list[Path2D]:
        """Print island by island: inner walls, outer wall, solid infill, sparse infill."""
        islands = geo.split_islands(region)
        if not islands:
            return []

        def owner(points: np.ndarray) -> int:
            if len(islands) == 1:
                return 0
            mid = 0.5 * (points[0] + points[1])
            for k, island in enumerate(islands):
                if geo.points_inside(island, mid)[0]:
                    return k
            return int(np.argmin([np.min(np.hypot(*(np.vstack(isl) - mid).T)) for isl in islands]))

        buckets: list[dict[str, list[Path2D]]] = [defaultdict(list) for _ in islands]
        for role, loops in reversed(walls):
            for loop in loops:
                buckets[owner(loop)][role].append(Path2D(_place_seam(loop), role, closed=True))
        for role, paths in fills:
            for points in paths:
                buckets[owner(points)][role].append(Path2D(points, role))

        ordered: list[Path2D] = []
        at = np.zeros(2)
        remaining = list(range(len(islands)))
        while remaining:
            k = min(remaining, key=lambda r: np.min(np.hypot(*(islands[r][0] - at).T)))
            remaining.remove(k)
            for role in (INNER, OUTER, BOTTOM, SOLID, TOP, SPARSE):
                group = buckets[k].get(role, [])
                if role == SPARSE:
                    group = _nearest_order(group, at)
                ordered += group
                if group:
                    last = group[-1]
                    at = last.points[0] if last.closed else last.points[-1]
        return ordered

    def _add_adhesion(self, layers: list[Layer], warnings: list[str]) -> None:
        s, m = self.config.slicing, self.config.machine
        first = layers[0]
        w = s.line_width
        if s.adhesion == "none" or not first.region:
            return
        if s.adhesion == "skirt":
            role, distances = SKIRT, [s.skirt_gap + (k + 0.5) * w for k in range(s.skirt_loops)]
        else:
            role, distances = BRIM, [(k + 0.5) * w for k in range(round(s.brim_width / w))]
        paths, omitted = [], False
        for d in reversed(distances):  # outside in
            loops = [loop for loop in geo.offset(first.region, d)
                     if role == BRIM or geo.loop_area(loop) > 0]
            x0, y0, x1, y1 = geo.region_bounds(loops)
            if x0 < w / 2 or y0 < w / 2 or x1 > m.bed_x - w / 2 or y1 > m.bed_y - w / 2:
                omitted = True
                continue
            paths += [Path2D(_place_seam(loop), role, closed=True) for loop in loops]
        if omitted:
            warnings.append(f"{role} loops that would leave the bed were omitted.")
        first.paths = paths + first.paths

    @staticmethod
    def _check_purge_area(first: Layer, warnings: list[str]) -> None:
        """PRINT_START purges along the front edge; a part there would print on top of it."""
        purge = [np.array([[9.0, 4.0], [111.0, 4.0], [111.0, 6.6], [9.0, 6.6]])]
        if geo.intersection(first.region, purge):
            warnings.append("The part covers the purge line at the front edge (X10-110, Y5); "
                            "move it back or remove the purge line.")


def _place_seam(loop: np.ndarray) -> np.ndarray:
    """Start the loop at its rearmost corner so that seams line up from layer to layer."""
    score = np.round(loop[:, 1], 2) * 1000 + np.round(loop[:, 0], 2)
    return np.roll(loop, -int(np.argmax(score)), axis=0)


def _nearest_order(paths: list[Path2D], at: np.ndarray) -> list[Path2D]:
    """Greedy ordering of open, reversible paths by distance to the nearest end point."""
    if len(paths) < 2:
        return paths
    ends = np.array([[p.points[0], p.points[-1]] for p in paths])
    free = np.ones(len(paths), dtype=bool)
    result = []
    for _ in paths:
        dist = np.hypot(ends[..., 0] - at[0], ends[..., 1] - at[1])
        dist[~free] = np.inf
        k, end = np.unravel_index(int(np.argmin(dist)), dist.shape)
        free[k] = False
        path = paths[k] if end == 0 else Path2D(paths[k].points[::-1], paths[k].role)
        result.append(path)
        at = path.points[-1]
    return result


# --------------------------------------------------------------------------- G-code output

class GCodeWriter:
    """Turns ordered toolpaths into relative-extrusion G-code."""

    def __init__(self, config: P300Config, name: str = "model"):
        self.config = config
        self.name = " ".join(name.split())
        self.lines: list[str] = []
        self.xy: tuple[float, float] | None = None
        self.z = 0.0
        self.feed: int | None = None
        self.accel: int | None = None
        self.role = ""
        self.retracted = False
        self.e_error = 0.0  # rounding carried over so that long prints do not drift

    def _speed(self, role: str, layer: Layer) -> float:
        s = self.config.slicing
        if layer.index == 0:
            speed = s.first_layer_speed
        else:
            speed = {OUTER: s.outer_wall_speed, INNER: s.inner_wall_speed,
                     SPARSE: s.sparse_infill_speed, TOP: s.top_surface_speed}.get(
                         role, s.solid_infill_speed)
        section = layer.height * s.line_width * s.extrusion_multiplier
        return min(speed, s.max_volumetric_speed / section)

    def _feedrate(self, speed: float) -> str:
        feed = round(speed * 60)
        if feed == self.feed:
            return ""
        self.feed = feed
        return f" F{feed}"

    def _acceleration(self, accel: float) -> None:
        if round(accel) != self.accel:
            self.accel = round(accel)
            self.lines.append(f"M204 S{self.accel}")

    def _retract(self) -> None:
        s = self.config.slicing
        if not self.retracted and s.retraction_length > 0:
            self.lines.append(f"G1 E-{s.retraction_length:g}{self._feedrate(s.retraction_speed)}")
            self.retracted = True

    def _unretract(self) -> None:
        s = self.config.slicing
        if self.retracted:
            self.lines.append(f"G1 E{s.retraction_length:g}{self._feedrate(s.retraction_speed)}")
            self.retracted = False

    def _set_z(self, z: float) -> None:
        if abs(z - self.z) > 1e-6:
            self.lines.append(f"G1 Z{z:.3f}{self._feedrate(self.config.machine.max_z_velocity)}")
            self.z = z

    def _travel(self, x: float, y: float, layer: Layer, stay_inside: bool) -> None:
        """Move without printing; retracts and hops unless the move is short or hidden."""
        s = self.config.slicing
        if self.xy == (x, y) and abs(self.z - layer.z) < 1e-6:
            self._unretract()
            return
        distance = math.hypot(x - self.xy[0], y - self.xy[1]) if self.xy else math.inf
        hidden = (stay_inside and distance < 20.0
                  and not geo.segments_cross(layer.region, np.array(self.xy), np.array([x, y]))[0])
        if distance > s.retraction_min_travel and not hidden:
            self._retract()
            if s.z_hop > 0:
                self._set_z(min(max(self.z, layer.z) + s.z_hop, self.config.machine.bed_z))
        self._acceleration(s.first_layer_accel * 2 if layer.index == 0 else s.travel_accel)
        self.lines.append(f"G0 X{x:.3f} Y{y:.3f}{self._feedrate(s.travel_speed)}")
        self.xy = (x, y)
        self._set_z(layer.z)
        self._unretract()

    def _extrude(self, path: Path2D, layer: Layer, speed: float) -> None:
        s, m = self.config.slicing, self.config.machine
        rounded = np.round(path.points, 3)
        if path.closed:
            rounded = np.vstack([rounded, rounded[:1]])
        points = [tuple(p) for p in rounded.tolist()]
        self._travel(*points[0], layer, stay_inside=path.role not in (OUTER, SKIRT, BRIM))
        if path.role != self.role:
            self.role = path.role
            self.lines += [f";TYPE:{path.role}", f";WIDTH:{s.line_width:g}"]
        if layer.index == 0:
            accel = s.first_layer_accel
        else:
            accel = s.outer_wall_accel if path.role in (OUTER, TOP) else s.print_accel
        self._acceleration(accel)
        # E = layer height x line width x length / filament area x flow ratio
        per_mm = layer.height * s.line_width / m.filament_area * s.extrusion_multiplier
        x0, y0 = points[0]
        for x, y in points[1:]:
            exact = per_mm * math.hypot(x - x0, y - y0) + self.e_error
            e = round(exact, 5)
            if e <= 0 or (x, y) == (x0, y0):
                continue  # below the resolution of E; merged into the next segment
            self.e_error = exact - e
            self.lines.append(f"G1 X{x:.3f} Y{y:.3f} E{e:.5f}{self._feedrate(speed)}")
            x0, y0 = x, y
        self.xy = (x0, y0)

    def _cooling_factor(self, layer: Layer) -> float:
        """Slow-down that keeps a layer above the minimum layer time."""
        s = self.config.slicing
        if s.min_layer_time <= 0:
            return 1.0
        duration = sum(path.length() / self._speed(path.role, layer) for path in layer.paths)
        return min(1.0, duration / s.min_layer_time)

    def _start(self, total: int) -> None:
        s = self.config.slicing
        self.lines += [
            "; generated by p300_studio", f"; model: {self.name}",
            f"; machine: {self.config.machine.name}",
            "; estimated printing time (normal mode) = @TIME@",
            "; filament used [mm] = @LENGTH@", "; filament used [g] = @WEIGHT@",
            f"; total layers count = {total}", f"; layer_height = {s.layer_height:g}",
            f"; first_layer_height = {s.first_layer_height:g}",
            f"; line_width = {s.line_width:g}", f"; wall_loops = {s.wall_count}",
            f"; sparse_infill = {s.infill_pattern} {s.infill_density:.0%}",
            f"; nozzle_temperature = {s.nozzle_temp:g}", f"; bed_temperature = {s.bed_temp:g}", ""]
        if s.gcode_flavor == "klipper":
            self.lines += [
                f"PRINT_START BED={s.bed_temp:g} EXTRUDER={s.nozzle_temp_first_layer:g}",
                f"SET_PRINT_STATS_INFO TOTAL_LAYER={total}"]
        else:
            self.lines += expand_print_start(s.bed_temp, s.nozzle_temp_first_layer)
        self.lines += ["G21", "G90", "M83", "G92 E0", "M107"]

    def write(self, layers: list[Layer]) -> str:
        s, m = self.config.slicing, self.config.machine
        self._start(len(layers))
        fan = 0
        for layer in layers:
            self.lines += [";LAYER_CHANGE", f";Z:{layer.z:.3f}", f";HEIGHT:{layer.height:g}"]
            if s.gcode_flavor == "klipper":
                self.lines.append(f"SET_PRINT_STATS_INFO CURRENT_LAYER={layer.index + 1}")
            self.role = ""
            if layer.index == 1 and s.nozzle_temp != s.nozzle_temp_first_layer:
                self.lines.append(f"M104 S{s.nozzle_temp:g}")
            ramp = min(1.0, layer.index / max(1, s.fan_full_layer - 1))
            wanted = round(255 * s.fan_speed * ramp)
            if wanted != fan:
                fan = wanted
                self.lines.append(f"M106 S{fan}")
            factor = self._cooling_factor(layer)
            for path in layer.paths:
                speed = self._speed(path.role, layer)
                self._extrude(path, layer, max(speed * factor, min(speed, s.min_print_speed)))
        self._retract()
        self.lines += ["M107", ";TYPE:Custom"]
        if s.gcode_flavor == "klipper":
            self.lines.append("PRINT_END")
        else:
            self.lines += [*expand_print_end(self.z, m.bed_z), "M84"]
        return "\n".join(self.lines) + "\n"


def _finish_header(gcode: str, analysis: Analysis) -> str:
    return (gcode.replace("@TIME@", format_time(analysis.print_time), 1)
            .replace("@LENGTH@", f"{analysis.filament_mm:.2f}", 1)
            .replace("@WEIGHT@", f"{analysis.filament_g:.2f}", 1))
