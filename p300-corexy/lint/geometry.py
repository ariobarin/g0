"""Geometry read straight from the exported STEP and STL files. No CadQuery, no CAD source.

The STEP writer puts every solid in world coordinates, so a text scan gives exact vertices and circles in
about a second. Each STL is then located in the assembly by matching its mesh to those vertices. That yields
the real build direction of every printed part and lets rules cast rays through placed parts.
"""

from __future__ import annotations

import itertools
import math
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as ndi
from scipy.spatial import cKDTree


# ============================================================================= STEP
@dataclass
class Solid:
    name: str
    verts: np.ndarray                     # exact BREP vertices, mm
    circles: list                         # (centre, unit axis, radius)

    @cached_property
    def lo(self):
        return self.verts.min(0)

    @cached_property
    def hi(self):
        return self.verts.max(0)

    @property
    def size(self):
        return self.hi - self.lo


@dataclass
class Step:
    solids: dict[str, Solid]
    n_brep: int
    n_products: int
    duplicate_names: list[str]
    moved: int                            # placements that are not the identity

    def match(self, pattern: str) -> list[Solid]:
        return [s for n, s in self.solids.items() if re.search(pattern, n, re.I)]

    def one(self, name: str) -> Solid:
        if name not in self.solids:
            raise LookupError(f"solid '{name}' is not in the assembly STEP")
        return self.solids[name]


_ENT = r"#(\d+)\s*=\s*{}\s*\(\s*'[^']*'\s*,\s*"
_POINT = re.compile(_ENT.format("CARTESIAN_POINT") + r"\(([^()]*)\)")
_DIR = re.compile(_ENT.format("DIRECTION") + r"\(([^()]*)\)")
_AX = re.compile(_ENT.format("AXIS2_PLACEMENT_3D") + r"#(\d+)\s*,\s*#(\d+)\s*,\s*#(\d+)")
_CIRC = re.compile(_ENT.format("CIRCLE") + r"#(\d+)\s*,\s*([-+.\dE]+)")
_VERT = re.compile(_ENT.format("VERTEX_POINT") + r"#(\d+)")


def _vec(s: str) -> np.ndarray:
    return np.array([float(x) for x in s.split(",")])


def read_step(path: Path) -> Step:
    s = path.read_text(encoding="latin1")
    if "END-ISO-10303-21;" not in s[-200:]:
        raise ValueError(f"{path.name} is truncated")
    marks = [(m.start(), m.group(1)) for m in re.finditer(r"=\s*PRODUCT\s*\(\s*'([^']*)'", s)]
    solids, names = {}, Counter()
    for i, (p, name) in enumerate(marks):
        b = s[p:marks[i + 1][0] if i + 1 < len(marks) else len(s)]
        if "MANIFOLD_SOLID_BREP" not in b:
            continue
        names[name] += 1
        pts, dirs, axes = dict(_POINT.findall(b)), dict(_DIR.findall(b)), {a: r for a, *r in _AX.findall(b)}
        verts = np.array([_vec(pts[v]) for _, v in _VERT.findall(b)])
        circles = [(_vec(pts[axes[a][0]]), _vec(dirs[axes[a][1]]), float(r)) for _, a, r in _CIRC.findall(b) if a in axes]
        solids[name] = Solid(name, verts, circles)
    moved = 0
    head = dict(_POINT.findall(s)), dict(_DIR.findall(s)), {a: r for a, *r in _AX.findall(s)}
    for a, b in re.findall(r"ITEM_DEFINED_TRANSFORMATION\s*\(\s*'[^']*'\s*,\s*'[^']*'\s*,\s*#(\d+)\s*,\s*#(\d+)", s):
        pa, pb = ([_vec(head[0][head[2][k][0]]), _vec(head[1][head[2][k][1]]), _vec(head[1][head[2][k][2]])] for k in (a, b))
        moved += any(np.abs(u - v).max() > 1e-6 for u, v in zip(pa, pb))
    return Step(solids, len(re.findall(r"=\s*MANIFOLD_SOLID_BREP\s*\(", s)), len(marks),
                sorted(n for n, c in names.items() if c > 1), moved)


@dataclass
class Screw:
    name: str
    d: float
    length: float                         # under the head
    head_d: float
    head_h: float
    axis: int                             # 0, 1, 2
    sign: int                             # direction the shank points
    seat: float                           # coordinate of the underside of the head, along the axis
    tip: float
    centre: np.ndarray                    # any point on the axis


def as_screw(s: Solid) -> Screw:
    """Recover diameter, length, head and position of an axis-aligned screw from its circles."""
    ax = int(np.argmax(sum(np.abs(a) for _, a, _ in s.circles)))
    cs = [(float(c[ax]), r) for c, a, r in s.circles if abs(a[ax]) > 0.99]
    for r0 in (1.0, 1.25, 1.5, 2.0, 2.5, 3.0):                  # smallest standard shank that runs at least 5 mm
        ts = [t for t, r in cs if abs(r - r0) < 0.01]
        if ts and max(ts) - min(ts) >= 5:
            break
    else:
        raise ValueError(f"{s.name}: no screw shank found")
    ts = [t for t, r in cs if r0 - 0.55 < r < r0 + 0.01]        # includes the chamfered tip
    a, b = min(ts), max(ts)
    lo, hi = min(s.lo[ax], a), max(s.hi[ax], b)
    sign = -1 if hi - b > a - lo else 1                         # the head sticks out past the seat end
    seat, tip = (b, a) if sign < 0 else (a, b)
    head_r = max(r for t, r in cs if (t - seat) * sign < 0.01)
    return Screw(s.name, 2 * r0, round(b - a, 3), round(2 * head_r, 3), round(float(max(hi - b, a - lo)), 3), ax, sign,
                 seat, tip, next(c for c, a, r in s.circles if abs(a[ax]) > 0.99 and abs(r - r0) < 0.01))


SCREWS = r"^m\d(p\d)?_|^tension_screw_|^(front|xy)_shaft_(left|right)(_\d)?$|^lever_pivot_screw$"


# ============================================================================= STL
def load_stls(folder: Path) -> dict[str, trimesh.Trimesh]:
    files = sorted(folder.glob("*.stl"))
    if not files:
        raise FileNotFoundError(f"no STL files in {folder}")
    with ThreadPoolExecutor(4) as ex:
        return dict(zip((f.stem for f in files), ex.map(lambda f: trimesh.load(f, force="mesh"), files)))


@dataclass
class Placement:
    solid: str
    mesh: trimesh.Trimesh                 # in assembly coordinates
    build: np.ndarray                     # print Z axis (layer normal) in assembly coordinates


def _rotations() -> list[np.ndarray]:
    out = []
    for perm in itertools.permutations(range(3)):
        for sg in itertools.product((1, -1), repeat=3):
            m = np.zeros((3, 3))
            m[range(3), perm] = sg
            if np.linalg.det(m) > 0:
                out.append(m)
    return out


ROT = _rotations()
_C = math.sqrt(0.5)
ROT45 = [z @ r for z in (np.array([[_C, -_C, 0], [_C, _C, 0], [0, 0, 1]]), np.array([[_C, _C, 0], [-_C, _C, 0], [0, 0, 1]])) for r in ROT]
FIT = 0.06                                # mm, worst STEP vertex to nearest mesh vertex


def _offset(v: np.ndarray, w: np.ndarray) -> float:
    """Most common difference between two coordinate sets: finds the shift when round ends hide the extents."""
    a, b = np.unique(v.round(2)), np.unique(w.round(2))
    d, n = np.unique((a[:, None] - b[None, :]).round(2), return_counts=True)
    return float(d[np.argmax(n)])


def register(stem: str, mesh: trimesh.Trimesh, step: Step) -> Placement | None:
    """Find rotation and shift that put the print-oriented STL on its STEP solid. None = no solid matches."""
    base = re.sub(r"_(left|right|mirrored|front|rear|fl|fr|accent)\b.*", "", stem)
    ext = np.sort(mesh.extents)
    sizes = {n: np.abs(np.sort(s.size) - ext).max() for n, s in step.solids.items()}
    near = sorted((n for n in step.solids if sizes[n] < 0.5), key=lambda n: (not n.startswith(base), n))
    named = [n for n in step.solids if n.startswith(base) or base.startswith(n)]
    # The angled trim has a shorter STEP name than its STL. A partial
    # match to the neighbouring fascia must not exclude the trim itself.
    angled = list(dict.fromkeys(named + [s.name for s in step.match("accent")]))
    best = None
    for names, rots, vote in ((near, ROT, False), (named, ROT, True), (angled, ROT45, True)):
        for n in names:
            v = step.solids[n].verts
            for r in rots:
                w = mesh.vertices @ r.T
                if not vote and np.abs(np.ptp(w, axis=0) - np.ptp(v, axis=0)).max() > 0.5:
                    continue
                if vote and (np.ptp(w, axis=0) - np.ptp(v, axis=0)).min() < -0.1:
                    continue
                sh = np.array([_offset(v[:, i], w[:, i]) for i in range(3)]) if vote else v.min(0) - w.min(0)
                e = float(cKDTree(w + sh).query(v)[0].max())
                if e <= FIT and (best is None or e < best[0] - 1e-6):
                    best = (e, n, r, sh)
            if best:
                _, n, r, sh = best
                m = trimesh.Trimesh(mesh.vertices @ r.T + sh, mesh.faces, process=False)
                return Placement(n, m, r[:, 2].round(6))
    return None


# ============================================================================= rays
def solid_spans(mesh: trimesh.Trimesh, p, axis: int) -> list[tuple[float, float]]:
    """Material intervals along an axis-parallel line through p, in assembly coordinates."""
    i, j = [k for k in range(3) if k != axis]
    q = np.asarray(p, float)[[i, j]] + (1.37e-4, 2.71e-4)           # stay off exact edges
    t = mesh.triangles
    a, b, c = (t[:, k][:, [i, j]] for k in range(3))
    def cr(u, v):
        return (v[:, 0] - u[:, 0]) * (q[1] - u[:, 1]) - (v[:, 1] - u[:, 1]) * (q[0] - u[:, 0])
    w0, w1, w2 = cr(b, c), cr(c, a), cr(a, b)
    hit = ((w0 > 0) & (w1 > 0) & (w2 > 0)) | ((w0 < 0) & (w1 < 0) & (w2 < 0))
    s = w0[hit] + w1[hit] + w2[hit]
    h = np.sort((w0[hit] * t[hit, 0, axis] + w1[hit] * t[hit, 1, axis] + w2[hit] * t[hit, 2, axis]) / s)
    if len(h) % 2:
        raise ValueError("ray crossed an open mesh")
    return [(float(x), float(y)) for x, y in zip(h[::2], h[1::2]) if y - x > 1e-3]


def blocked(mesh: trimesh.Trimesh, p, axis: int, sign: int, reach: float) -> bool:
    """Is there material within reach of p in the given direction?"""
    o = p[axis]
    return any(0 <= t <= reach for a, b in solid_spans(mesh, p, axis) for t in ((a - o) * sign, (b - o) * sign))


# ============================================================================= raster slices
class Raster:
    """Winding-number slices of a closed mesh on a pixel grid. One pass over the triangles, then any Z is cheap."""

    def __init__(self, mesh: trimesh.Trimesh, px: float, window=None) -> None:
        self.px = px
        lo, hi = (mesh.bounds[0][:2], mesh.bounds[1][:2]) if window is None else (np.array(window[0]), np.array(window[1]))
        self.org = lo - (0 if window is not None else 2 * px) + px * np.array([0.5013, 0.4987])
        self.shape = tuple(np.ceil((hi - lo) / px).astype(int) + (0 if window is not None else 4))
        nz = mesh.face_normals[:, 2]
        keep = np.abs(nz) > 1e-6
        t, sgn = mesh.triangles[keep], np.sign(nz[keep])
        g = (t[:, :, :2] - self.org) / px
        a = np.clip(np.ceil(g.min(1)).astype(int), 0, self.shape)
        b = np.clip(np.floor(g.max(1)).astype(int) + 1, 0, self.shape)
        w = np.maximum(b - a, 0)
        n = w[:, 0] * w[:, 1]
        idx = np.repeat(np.arange(len(t)), n)
        k = np.arange(len(idx)) - np.repeat(np.cumsum(n) - n, n)
        ix, iy = a[idx, 0] + k // np.maximum(w[idx, 1], 1), a[idx, 1] + k % np.maximum(w[idx, 1], 1)
        A, B, C = g[idx, 0], g[idx, 1], g[idx, 2]
        def cr(u, v):
            return (v[:, 0] - u[:, 0]) * (iy - u[:, 1]) - (v[:, 1] - u[:, 1]) * (ix - u[:, 0])
        w0, w1, w2 = cr(B, C) * sgn[idx], cr(C, A) * sgn[idx], cr(A, B) * sgn[idx]
        hit = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (w0 + w1 + w2 > 0)
        idx, w0, w1, w2 = idx[hit], w0[hit], w1[hit], w2[hit]
        self.z = (w0 * t[idx, 0, 2] + w1 * t[idx, 1, 2] + w2 * t[idx, 2, 2]) / (w0 + w1 + w2)
        self.pix = ix[hit] * self.shape[1] + iy[hit]
        self.sgn = sgn[idx]

    def slice(self, z: float) -> np.ndarray:
        m = self.z > z
        return (np.bincount(self.pix[m], self.sgn[m], self.shape[0] * self.shape[1]) > 0.5).reshape(self.shape)


def box_overlap(mesh: trimesh.Trimesh, lo, hi, px: float = 0.25) -> float:
    """Volume in mm3 of a placed mesh inside an axis-aligned box."""
    if (mesh.bounds[0] >= hi).any() or (mesh.bounds[1] <= lo).any():
        return 0.0
    r = Raster(mesh, px, (lo[:2], hi[:2]))
    n = max(1, round((hi[2] - lo[2]) / px))
    dz = (hi[2] - lo[2]) / n
    return float(sum(r.slice(lo[2] + (k + 0.5) * dz).sum() for k in range(n)) * px * px * dz)


_FULL = np.ones((3, 3), bool)


def _run_span(new: np.ndarray, held: np.ndarray, step: tuple[int, int]) -> np.ndarray:
    """Per pixel: length in pixels of the unsupported run along step if both ends rest on held material, else inf."""
    if step[0] < 0:
        return _run_span(new[::-1], held[::-1], (1, step[1]))[::-1]
    if step == (1, 1) or step == (1, 0):                        # shear so the run lies along axis 1
        h, w = new.shape
        i, j = np.indices((h, w))
        if step == (1, 0):
            return _run_span(new.T, held.T, (0, 1)).T
        row, col = i - j + w - 1, j
        N, H = np.zeros((h + w - 1, w), bool), np.zeros((h + w - 1, w), bool)
        N[row, col], H[row, col] = new, held
        return _run_span(N, H, (0, 1))[row, col]
    out = np.full(new.shape, np.inf)
    p = np.pad(new, ((0, 0), (1, 1))).astype(np.int8)
    H = np.pad(held, ((0, 0), (1, 1)))
    d = np.diff(p, axis=1)
    r0, a = np.nonzero(d == 1)                                  # run is columns a..b-1
    _, b = np.nonzero(d == -1)
    ok = H[r0, a] & H[r0, b + 1]
    r0, a, b = r0[ok], a[ok], b[ok]
    n = b - a
    k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    out[np.repeat(r0, n), np.repeat(a, n) + k] = np.repeat(n, n)
    return out


LINT_PX = 0.25


def _low_points(mesh: trimesh.Trimesh, z_min: float) -> list[float]:
    """Heights where a rounded or wedge-shaped feature begins: vertices with no lower neighbour, above the bed."""
    m = trimesh.Trimesh(mesh.vertices.round(4), mesh.faces, process=True)
    z, e = m.vertices[:, 2], m.edges_unique
    low = np.full(len(z), np.inf)
    np.minimum.at(low, e[:, 0], z[e[:, 1]])
    np.minimum.at(low, e[:, 1], z[e[:, 0]])
    down = np.zeros(len(z), bool)
    down[m.faces[m.face_normals[:, 2] < -0.05]] = True
    return np.unique(z[(low >= z - 1e-3) & down & (z > z_min)].round(1)).tolist()


def overhangs(mesh: trimesh.Trimesh, z_min: float = 0.4, px: float = LINT_PX) -> dict:
    """Judge every flat ceiling: starts in mid-air, cantilever (reach) or bridge (span)."""
    nz, z = mesh.face_normals[:, 2], mesh.triangles[:, :, 2]
    flat = (nz < -0.985) & (z.min(1) > z_min)
    lv, inv = np.unique(z[flat].mean(1).round(1), return_inverse=True)
    area = np.bincount(inv, mesh.area_faces[flat], len(lv)) if len(lv) else []
    out = {"island": (0.0, 0.0), "cantilever": (0.0, 0.0, 0.0), "strand": (0.0, 0.0), "bridge": (0.0, 0.0)}   # (area|reach.., z)
    levels = [(float(z[flat][inv == k].min()), 0.1, 1) for k in range(len(lv)) if area[k] >= 1.0]
    levels += [(v, 0.3, 2) for v in _low_points(mesh, z_min) if all(abs(v - u[0]) > 0.05 for u in levels)]
    if not levels:
        return out
    r = Raster(mesh, px)
    a_px = px * px
    for z0, up, grow in levels:                                 # grow: what a 45 deg wall gains over that height
        above, below = r.slice(z0 + up), r.slice(z0 - 0.1)
        held = above & ndi.binary_dilation(below, _FULL, grow)
        new = above & ~held
        lab, n = ndi.label(new, _FULL)
        if not n:
            continue
        touch = np.unique(lab[ndi.binary_dilation(held, _FULL) & new])
        size = np.bincount(lab.ravel(), minlength=n + 1) * a_px
        for k in set(range(1, n + 1)) - set(touch.tolist()):
            if size[k] > out["island"][0]:
                out["island"] = (float(size[k]), z0)
        ground = np.isin(lab, touch) & new
        span = np.minimum.reduce([_run_span(ground, held, s) * f for s, f in
                                  (((0, 1), 1), ((1, 0), 1), ((1, 1), math.sqrt(2)), ((-1, 1), math.sqrt(2)))]) * px
        reach = ndi.distance_transform_edt(~held) * px if held.any() else np.zeros(new.shape)
        free = ground & (span > BRIDGE_MAX)
        cl, m = ndi.label(free, _FULL)
        if m:
            ids = range(1, m + 1)
            for ar, re_ in zip(ndi.sum_labels(free, cl, ids) * a_px, ndi.maximum(reach, cl, ids)):
                if re_ >= REACH_MAX and ar >= CANT_AREA:
                    r0, a0, zc = out["cantilever"]              # worst reach and worst area, Z of the largest
                    out["cantilever"] = (max(r0, float(re_)), max(a0, float(ar)), z0 if ar > a0 else zc)
                elif re_ >= STRAND and re_ > out["strand"][0]:
                    out["strand"] = (float(re_), z0)
        br = ground & (span <= BRIDGE_MAX)
        if br.any() and span[br].max() > out["bridge"][0]:
            out["bridge"] = (float(span[br].max()), z0)
    return out


# Limits of docs/DFM_AUDIT.md section 2
BRIDGE_MAX, REACH_MAX, CANT_AREA, ISLAND_AREA = 25.0, 3.0, 10.0, 1.0
STRAND = 10.0                             # mm, a single extrusion line hanging from one end, whatever its area
