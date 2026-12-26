"""2D polygon kernel for the slicer: exact booleans, offsets and clipping (numpy only).

A *region* is a list of closed loops, each an (N, 2) float array in mm without a repeated
end point. Outer boundaries run counter-clockwise and holes clockwise, so the interior is
always on the left of every edge.

Booleans use a planar arrangement. Coordinates are snapped to a 0.1 um integer grid, every
edge is split at every intersection, the winding number on both sides of each piece is
evaluated with exact integer predicates, and the pieces that separate inside from outside
are chained back into loops.

Offsetting displaces every edge along its normal. The displaced curve equals the original
boundary plus (outset) or minus (inset) one quad per edge and one wedge per opening corner.
Its winding number is therefore positive exactly on the offset region, so collapsing,
splitting and merging features all come out of the same arrangement step.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence

import numpy as np

GRID = 1e-4  # mm per integer unit; cross products of 300 mm vectors stay exact in int64
MIN_AREA = 1e-3  # mm^2; smaller loops are numerical debris

Region = list[np.ndarray]


# --------------------------------------------------------------------------- basics

def loop_area(loop: np.ndarray) -> float:
    """Signed area (positive for counter-clockwise)."""
    p = loop - loop[0]
    q = np.roll(p, -1, axis=0)
    return 0.5 * float(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]))


def region_area(region: Region) -> float:
    return sum(loop_area(loop) for loop in region)


def loop_length(loop: np.ndarray) -> float:
    return float(np.sum(np.hypot(*(np.roll(loop, -1, axis=0) - loop).T)))


def region_bounds(region: Region) -> tuple[float, float, float, float]:
    pts = np.vstack(region)
    return (*pts.min(axis=0), *pts.max(axis=0))


def region_edges(region: Region) -> tuple[np.ndarray, np.ndarray]:
    """All edges of a region as (start points, end points)."""
    if not region:
        return np.empty((0, 2)), np.empty((0, 2))
    return np.vstack(region), np.vstack([np.roll(loop, -1, axis=0) for loop in region])


def same_region(a: Region, b: Region) -> bool:
    return a is b or (len(a) == len(b) and all(np.array_equal(p, q) for p, q in zip(a, b)))


def points_inside(region: Region, points: np.ndarray) -> np.ndarray:
    """Even-odd containment test for an (N, 2) array of points."""
    points = np.atleast_2d(points)
    a, b = region_edges(region)
    inside = np.zeros(len(points), dtype=bool)
    if not len(a):
        return inside
    for start in range(0, len(points), 512):
        px = points[start:start + 512, 0:1]
        py = points[start:start + 512, 1:2]
        spans = (a[:, 1] <= py) != (b[:, 1] <= py)
        side = (b[:, 0] - a[:, 0]) * (py - a[:, 1]) - (px - a[:, 0]) * (b[:, 1] - a[:, 1])
        to_right = np.where(b[:, 1] > a[:, 1], side > 0, side < 0)
        inside[start:start + 512] = np.count_nonzero(spans & to_right, axis=1) % 2 == 1
    return inside


# --------------------------------------------------------------------------- arrangement

def _cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]


def _merge_edges(p: np.ndarray, q: np.ndarray, w: np.ndarray):
    """Orient edges canonically, add up the winding of duplicates, drop cancelled ones."""
    swap = (p[:, 0] > q[:, 0]) | ((p[:, 0] == q[:, 0]) & (p[:, 1] > q[:, 1]))
    lo, hi = np.where(swap[:, None], q, p), np.where(swap[:, None], p, q)
    w = np.where(swap[:, None], -w, w)
    keep = np.any(lo != hi, axis=1)
    lo, hi, w = lo[keep], hi[keep], w[keep]
    if not len(lo):
        return lo, hi, w
    key = np.hstack([lo, hi])
    order = np.lexsort(key.T[::-1])
    key, w = key[order], w[order]
    first = np.concatenate([[True], np.any(key[1:] != key[:-1], axis=1)])
    total = np.add.reduceat(w, np.flatnonzero(first), axis=0)
    key = key[first]
    keep = np.any(total != 0, axis=1)
    return key[keep, :2], key[keep, 2:], total[keep]


def _candidate_pairs(p: np.ndarray, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Index pairs of edges whose bounding boxes (grown by one unit) overlap."""
    xmin, xmax = p[:, 0] - 1, q[:, 0] + 1  # canonical edges have p.x <= q.x
    ymin, ymax = np.minimum(p[:, 1], q[:, 1]) - 1, np.maximum(p[:, 1], q[:, 1]) + 1
    order = np.argsort(xmin, kind="stable")
    ends = np.searchsorted(xmin[order], xmax[order], side="right")
    counts = ends - np.arange(len(order)) - 1
    left, right = [], []
    start = 0
    while start < len(order):  # batches bound the memory of dense inputs
        stop = start + max(1, int(np.searchsorted(np.cumsum(counts[start:]), 2_000_000)))
        c = counts[start:stop]
        i = np.repeat(np.arange(start, start + len(c)), c)
        j = i + 1 + np.arange(len(i)) - np.repeat(np.cumsum(c) - c, c)
        i, j = order[i], order[j]
        hit = (ymin[i] <= ymax[j]) & (ymin[j] <= ymax[i])
        left.append(i[hit])
        right.append(j[hit])
        start = stop
    return np.concatenate(left), np.concatenate(right)


def _split_edges(p: np.ndarray, q: np.ndarray, w: np.ndarray):
    """Split edges at all crossings and touching vertices until none are left."""
    for _ in range(20):
        p, q, w = _merge_edges(p, q, w)
        if len(p) < 2:
            break
        i, j = _candidate_pairs(p, q)
        if not len(i):
            break
        a, b, c, d = p[i], q[i], p[j], q[j]
        ab, cd = b - a, d - c
        d1, d2 = _cross(ab, c - a), _cross(ab, d - a)
        d3, d4 = _cross(cd, a - c), _cross(cd, b - c)
        cut_edge, cut_point = [], []

        # Vertices lying on (within 3/4 unit of) another edge
        for edge, base, vec, point, dist in ((i, a, ab, c, d1), (i, a, ab, d, d2),
                                             (j, c, cd, a, d3), (j, c, cd, b, d4)):
            len2 = np.sum(vec * vec, axis=1)
            along = np.sum((point - base) * vec, axis=1)
            near = dist.astype(float) ** 2 <= 0.5625 * len2
            hit = near & (along > 0) & (along < len2)
            cut_edge.append(edge[hit])
            cut_point.append(point[hit])

        # Proper crossings
        hit = (np.sign(d1) * np.sign(d2) < 0) & (np.sign(d3) * np.sign(d4) < 0)
        t = d3[hit] / (d3[hit] - d4[hit])
        x = np.rint(a[hit] + ab[hit] * t[:, None]).astype(np.int64)
        for edge, e0, e1 in ((i[hit], a[hit], b[hit]), (j[hit], c[hit], d[hit])):
            interior = np.any(x != e0, axis=1) & np.any(x != e1, axis=1)
            cut_edge.append(edge[interior])
            cut_point.append(x[interior])

        edge = np.concatenate(cut_edge)
        if not len(edge):
            break
        point = np.vstack(cut_point)
        along = np.sum((point - p[edge]) * (q[edge] - p[edge]), axis=1)
        order = np.lexsort((along, edge))
        edge, point = edge[order], point[order]
        whole = np.ones(len(p), dtype=bool)
        whole[edge] = False
        first = np.concatenate([[True], edge[1:] != edge[:-1]])
        last = np.concatenate([edge[1:] != edge[:-1], [True]])
        starts = np.where(first[:, None], p[edge], np.vstack([point[:1], point[:-1]]))
        p, q, w = (np.vstack([p[whole], starts, point[last]]),
                   np.vstack([q[whole], point, q[edge[last]]]),
                   np.vstack([w[whole], w[edge], w[edge[last]]]))
    return _merge_edges(p, q, w)


def _side_windings(p: np.ndarray, q: np.ndarray, w: np.ndarray):
    """Winding numbers immediately left and right of every canonical edge."""
    left = np.zeros_like(w)
    right = np.zeros_like(w)
    mid2 = p + q  # doubled midpoints stay integral
    delta = q - p
    steep = np.abs(delta[:, 1]) > np.abs(delta[:, 0])
    # Steep edges cast a ray towards +x, shallow ones towards +y.
    for mask, axis in ((steep, 1), (~steep, 0)):
        index = np.flatnonzero(mask)
        if not len(index):
            continue
        index = index[np.argsort(mid2[index, axis])]
        lo = 2 * np.minimum(p[:, axis], q[:, axis])
        hi = 2 * np.maximum(p[:, axis], q[:, axis])
        for start in range(0, len(index), 64):
            rows = index[start:start + 64]
            m = mid2[rows]
            near = np.flatnonzero((lo <= m[-1, axis]) & (hi > m[0, axis]))
            spans = (lo[near] <= m[:, axis:axis + 1]) & (hi[near] > m[:, axis:axis + 1])
            spans &= near != rows[:, None]
            side = (delta[near, 0] * (m[:, 1:2] - 2 * p[near, 1])
                    - delta[near, 1] * (m[:, 0:1] - 2 * p[near, 0]))
            if axis == 1:  # the edge is to the right of the midpoint
                upward = delta[near, 1] > 0
                hit = spans & np.where(upward, side > 0, side < 0)
                sign = np.where(upward, 1, -1)
            else:  # the edge is above the midpoint; canonical edges all run towards +x
                hit = spans & (side < 0)
                sign = np.full(len(near), -1)
            ahead = (hit * sign).astype(np.int64) @ w[near]
            if axis == 1:
                up = (delta[rows, 1] > 0)[:, None]
                left[rows] = np.where(up, ahead + w[rows], ahead)
                right[rows] = np.where(up, ahead, ahead - w[rows])
            else:
                left[rows] = ahead
                right[rows] = ahead - w[rows]
    return left, right


def _chain(p: np.ndarray, q: np.ndarray) -> list[np.ndarray]:
    """Link directed edges into loops, taking the sharpest left turn at shared vertices."""
    starts = [tuple(v) for v in p.tolist()]
    ends = [tuple(v) for v in q.tolist()]
    outgoing: dict[tuple[int, int], list[int]] = defaultdict(list)
    for k, v in enumerate(starts):
        outgoing[v].append(k)
    used = [False] * len(starts)
    loops = []
    for seed in range(len(starts)):
        if used[seed]:
            continue
        used[seed] = True
        path = [starts[seed]]
        edge = seed
        while ends[edge] != path[0]:
            here, prev = ends[edge], starts[edge]
            choices = [k for k in outgoing[here] if not used[k]]
            if not choices:  # a gap left by snapping; it is closed with a straight edge
                path.append(here)
                break
            if len(choices) > 1:
                ix, iy = here[0] - prev[0], here[1] - prev[1]

                def turn(k: int) -> float:
                    ox, oy = ends[k][0] - here[0], ends[k][1] - here[1]
                    return math.atan2(ix * oy - iy * ox, ix * ox + iy * oy)

                edge = max(choices, key=turn)
            else:
                edge = choices[0]
            used[edge] = True
            path.append(here)
        if len(path) >= 3:
            loops.append(np.array(path, dtype=np.int64))
    return loops


def _drop_collinear(loop: np.ndarray) -> np.ndarray:
    """Remove vertices within half a grid unit of the line through their neighbours."""
    while len(loop) > 3:
        before = loop - np.roll(loop, 1, axis=0)
        after = np.roll(loop, -1, axis=0) - loop
        chord = before + after
        straight = ((np.abs(_cross(before, after)) <= 0.5 * np.hypot(*chord.T))
                    & (np.sum(before * after, axis=1) >= 0))
        # Never drop two neighbours in one pass: the deviation would accumulate.
        index = np.flatnonzero(straight)
        keep = np.ones(len(loop), dtype=bool)
        previous = -2
        for k in index:
            if k != previous + 1 and not (k == len(loop) - 1 and not keep[0]):
                keep[k] = False
                previous = k
        if keep.all():
            break
        loop = loop[keep]
    return loop


def _boolean(a: Region, b: Region, inside: Callable[[np.ndarray, np.ndarray], np.ndarray]) -> Region:
    parts_p, parts_q, parts_w = [], [], []
    for column, region in enumerate((a, b)):
        for loop in region:
            pts = np.rint(np.asarray(loop) / GRID).astype(np.int64)
            winding = np.zeros((len(pts), 2), dtype=np.int64)
            winding[:, column] = 1
            parts_p.append(pts)
            parts_q.append(np.roll(pts, -1, axis=0))
            parts_w.append(winding)
    if not parts_p:
        return []
    p, q, w = _split_edges(np.vstack(parts_p), np.vstack(parts_q), np.vstack(parts_w))
    if not len(p):
        return []
    left, right = _side_windings(p, q, w)
    in_left = inside(left[:, 0], left[:, 1])
    in_right = inside(right[:, 0], right[:, 1])
    forward, backward = in_left & ~in_right, in_right & ~in_left
    loops = _chain(np.vstack([p[forward], q[backward]]), np.vstack([q[forward], p[backward]]))
    result = []
    for loop in loops:
        loop = _drop_collinear(loop) * GRID
        if len(loop) >= 3 and abs(loop_area(loop)) >= MIN_AREA:
            result.append(loop)
    return result


def normalize(loops: Iterable[np.ndarray]) -> Region:
    """Resolve self-intersections and overlaps: keeps every point with winding > 0."""
    return _boolean(list(loops), [], lambda a, b: a > 0)


def union(a: Region, b: Region) -> Region:
    if not a or not b:
        return a or b
    return _boolean(a, b, lambda x, y: (x > 0) | (y > 0))


def intersection(a: Region, b: Region) -> Region:
    if not a or not b:
        return []
    if same_region(a, b):
        return a
    return _boolean(a, b, lambda x, y: (x > 0) & (y > 0))


def difference(a: Region, b: Region) -> Region:
    if not a or not b:
        return a
    if same_region(a, b):
        return []
    return _boolean(a, b, lambda x, y: (x > 0) & (y <= 0))


# --------------------------------------------------------------------------- offsetting

def _offset_loop(loop: np.ndarray, d: float, miter_limit: float, arc_tolerance: float) -> np.ndarray:
    """Raw displaced curve of one loop; self-intersections are resolved by the caller."""
    vec = np.roll(loop, -1, axis=0) - loop
    length = np.hypot(vec[:, 0], vec[:, 1])
    loop, vec, length = loop[length > 0], vec[length > 0], length[length > 0]
    unit = vec / length[:, None]
    normal = np.column_stack([unit[:, 1], -unit[:, 0]])  # points out of the material
    before = np.roll(normal, 1, axis=0)
    cos = np.clip(np.sum(before * normal, axis=1), -1.0, 1.0)
    sin = before[:, 0] * normal[:, 1] - before[:, 1] * normal[:, 0]
    opening = sin * d > 0
    # Closing corners can use the intersection of the displaced edges directly, provided
    # the material trimmed off both ends of each edge fits within that edge.
    with np.errstate(divide="ignore"):
        trim = np.where(opening, 0.0, abs(d) * np.sqrt((1 - cos) / np.maximum(1 + cos, 1e-12)))
    fits = trim + np.roll(trim, -1) < length
    simple = fits & np.roll(fits, 1)

    out: list[np.ndarray] = []
    for k in range(len(loop)):
        v, n0, n1 = loop[k], before[k], normal[k]
        if cos[k] > 1 - 1e-12:
            out.append(v + n1 * d)
        elif not opening[k]:
            if simple[k]:
                out.append(v + (n0 + n1) * (d / (1 + cos[k])))
            else:
                out.extend((v + n0 * d, v, v + n1 * d))
        elif 2.0 <= miter_limit ** 2 * (1 + cos[k]):
            out.append(v + (n0 + n1) * (d / (1 + cos[k])))
        else:  # the miter would be too long: round the corner instead
            angle = math.atan2(sin[k], cos[k])
            if abs(sin[k]) < 1e-12:  # a 180 degree spike
                angle = math.copysign(math.pi, d)
            step = 2 * math.acos(max(0.0, 1 - min(arc_tolerance / abs(d), 1.0)))
            count = max(1, math.ceil(abs(angle) / max(step, 1e-3)))
            base = math.atan2(n0[1], n0[0])
            for i in range(count + 1):
                phi = base + angle * i / count
                out.append(v + d * np.array([math.cos(phi), math.sin(phi)]))
    return np.array(out)


def offset(region: Region, distance: float, miter_limit: float = 2.0,
           arc_tolerance: float = 0.01) -> Region:
    """Grow (distance > 0) or shrink (distance < 0) a normalized region.

    Corners stay sharp up to ``miter_limit`` times the distance and are rounded beyond it.
    """
    if not region or abs(distance) < GRID:
        return region
    return normalize([_offset_loop(loop, distance, miter_limit, arc_tolerance)
                      for loop in region if len(loop) >= 3])


def simplify(loop: np.ndarray, tolerance: float) -> np.ndarray:
    """Douglas-Peucker simplification of a closed loop."""
    n = len(loop)
    if n < 5:
        return loop
    far = int(np.argmax(np.hypot(*(loop - loop[0]).T)))
    if far == 0:
        return loop
    pts = np.vstack([loop, loop[:1]])
    keep = np.zeros(n + 1, dtype=bool)
    keep[[0, far, n]] = True
    stack = [(0, far), (far, n)]
    while stack:
        i, j = stack.pop()
        if j - i < 2:
            continue
        chord = pts[j] - pts[i]
        rel = pts[i + 1:j] - pts[i]
        len2 = float(chord @ chord)
        t = np.clip(rel @ chord / len2, 0, 1) if len2 > 0 else np.zeros(len(rel))
        dist = np.hypot(*(rel - t[:, None] * chord).T)
        k = int(np.argmax(dist))
        if dist[k] > tolerance:
            k += i + 1
            keep[k] = True
            stack += [(i, k), (k, j)]
    result = loop[keep[:-1]]
    return result if len(result) >= 3 else loop


def split_islands(region: Region) -> list[Region]:
    """Group loops into islands: one outer boundary followed by its holes."""
    outers = [loop for loop in region if loop_area(loop) > 0]
    islands: list[Region] = [[loop] for loop in outers]
    areas = [loop_area(loop) for loop in outers]
    for hole in region:
        if loop_area(hole) > 0:
            continue
        probe = 0.5 * (hole[0] + hole[1])
        owners = [k for k, loop in enumerate(outers) if points_inside([loop], probe)[0]]
        if owners:
            islands[min(owners, key=areas.__getitem__)].append(hole)
    return islands


# --------------------------------------------------------------------------- lines vs regions

def segments_cross(region: Region, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """For each segment a[k]-b[k]: does it properly cross the region boundary?"""
    a, b = np.atleast_2d(a), np.atleast_2d(b)
    p, q = region_edges(region)
    crossed = np.zeros(len(a), dtype=bool)
    if not len(p):
        return crossed
    ex, ey = (q - p).T
    for start in range(0, len(a), 256):
        s, e = a[start:start + 256, None, :], b[start:start + 256, None, :]
        dx, dy = e[..., 0] - s[..., 0], e[..., 1] - s[..., 1]
        d1 = dx * (p[:, 1] - s[..., 1]) - dy * (p[:, 0] - s[..., 0])
        d2 = dx * (q[:, 1] - s[..., 1]) - dy * (q[:, 0] - s[..., 0])
        d3 = ex * (s[..., 1] - p[:, 1]) - ey * (s[..., 0] - p[:, 0])
        d4 = ex * (e[..., 1] - p[:, 1]) - ey * (e[..., 0] - p[:, 0])
        crossed[start:start + 256] = np.any((d1 * d2 < 0) & (d3 * d4 < 0), axis=1)
    return crossed


def scanline_segments(region: Region, angle: float, spacing: float) -> list[tuple[int, np.ndarray]]:
    """Intersect a region with parallel lines.

    Returns (line index, (M, 2) array of [start, end] positions along the line) in a frame
    rotated by ``angle`` radians. Line k lies at (k + 0.5) * spacing, independent of the
    region, so that infill stacks up from layer to layer.
    """
    p, q = region_edges(region)
    if not len(p):
        return []
    c, s = math.cos(angle), math.sin(angle)
    rot = np.array([[c, -s], [s, c]])  # row vectors times rot rotate by -angle
    p, q = p @ rot, q @ rot
    lo, hi = np.minimum(p[:, 1], q[:, 1]), np.maximum(p[:, 1], q[:, 1])
    # Half-open rule lo <= y < hi gives every vertex to exactly one of its edges.
    first = np.ceil(lo / spacing - 0.5).astype(np.int64)
    count = np.maximum(np.ceil(hi / spacing - 0.5).astype(np.int64) - first, 0)
    edge = np.repeat(np.arange(len(p)), count)
    if not len(edge):
        return []
    k = first[edge] + np.arange(len(edge)) - np.repeat(np.cumsum(count) - count, count)
    t = ((k + 0.5) * spacing - p[edge, 1]) / (q[edge, 1] - p[edge, 1])
    x = p[edge, 0] + t * (q[edge, 0] - p[edge, 0])
    order = np.lexsort((x, k))
    k, x = k[order], x[order]
    lines, starts = np.unique(k, return_index=True)
    result = []
    for line, xs in zip(lines.tolist(), np.split(x, starts[1:])):
        result.append((line, xs[:len(xs) // 2 * 2].reshape(-1, 2)))
    return result


def clip_polyline(region: Region, line: np.ndarray) -> list[np.ndarray]:
    """Parts of an open polyline that lie inside a region."""
    p, q = region_edges(region)
    if len(line) < 2 or not len(p):
        return []
    lo, hi = line.min(axis=0), line.max(axis=0)
    near = np.all((np.minimum(p, q) <= hi) & (np.maximum(p, q) >= lo), axis=1)
    p, q = p[near], q[near]
    if not len(p):
        return [line] if points_inside(region, line[0])[0] else []
    a, d = line[:-1, None, :], np.diff(line, axis=0)[:, None, :]
    e = q - p
    rel = p - a
    denom = d[..., 0] * e[:, 1] - d[..., 1] * e[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (rel[..., 0] * e[:, 1] - rel[..., 1] * e[:, 0]) / denom
    s0 = d[..., 0] * rel[..., 1] - d[..., 1] * rel[..., 0]
    s1 = d[..., 0] * (q[:, 1] - a[..., 1]) - d[..., 1] * (q[:, 0] - a[..., 0])
    seg, edge = np.nonzero(((s0 < 0) != (s1 < 0)) & (t >= 0) & (t <= 1))
    cuts = np.unique(np.concatenate([[0.0], seg + t[seg, edge], [float(len(line) - 1)]]))
    cuts = cuts[np.concatenate([[True], np.diff(cuts) > 1e-9])]

    def at(u: np.ndarray) -> np.ndarray:
        k = np.minimum(u.astype(int), len(line) - 2)
        return line[k] + (u - k)[:, None] * (line[k + 1] - line[k])

    # Testing every piece on its own keeps grazing contacts from flipping the others.
    inside = points_inside(region, at(0.5 * (cuts[:-1] + cuts[1:])))
    pieces = []
    k = 0
    while k < len(inside):
        if not inside[k]:
            k += 1
            continue
        first = k
        while k < len(inside) and inside[k]:
            k += 1
        u0, u1 = cuts[first], cuts[k]
        corners = np.arange(math.floor(u0) + 1, math.ceil(u1))
        pieces.append(at(np.concatenate([[u0], corners, [u1]])))
    return pieces


def polyline_length(line: Sequence | np.ndarray) -> float:
    return float(np.sum(np.hypot(*np.diff(np.asarray(line), axis=0).T)))
