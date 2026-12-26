"""FDM process check: is one STL, as oriented, makeable by layered extrusion on a given machine?

This is the process plug-in behind ``fast_verify.parallel_dfm_check``. Nothing here knows what product the part belongs
to. The machine and the limits come from an ``FdmProfile``.

The measurements are those of the reference checker (facets + raster slices). The slow whole-image distance
transforms are replaced with sparse numba kernels that give the SAME pixels: a distance threshold on a pixel grid
only depends on the integer d^2 = dx^2 + dy^2, so stamping a disc from every boundary pixel is exact, not an
approximation. ``test_kit.py`` checks the measurements against shapes with known answers.

    FACETS  exact triangle areas: bed contact, faces steeper than the overhang limit, grouped into patches
    SLICES  material that is not over the layer below is an island (mid-air start), a bridge or a cantilever;
            also thin walls, thin skins, first-layer islands and section properties
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import trimesh
from numba import njit
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

EIGHT = np.ones((3, 3), bool)
RANK = {"OK": 0, "WARN": 1, "FAIL": 2}


@dataclass(frozen=True)
class FdmProfile:
    """Machine envelope, process settings and verdict limits. Lengths in mm, areas in mm2, stresses in MPa."""
    name: str = "FDM 256"
    build_volume: tuple[float, float, float] = (256.0, 256.0, 256.0)
    keepout: tuple[float, float] | None = None      # x, y size of a blocked plate corner at the origin
    brim: float = 5.0
    layer: float = 0.20
    contact_z: float = 0.15
    overhang_z: float = 0.40
    overhang_deg: float = 45.0
    overhang_tol: float = 5e-3                      # on the cosine: cones drawn at exactly the limit tessellate shallower
    thin: float = 1.6                               # walls thinner than this are reported
    thin_hard: float = 0.8                          # below this there is no real wall
    skin: float = 0.8
    skin_warn: float = 20.0
    island_fail: float = 0.5
    cant_fail_reach: float = 3.0
    cant_fail_area: float = 10.0
    cant_warn_reach: float = 1.0
    cant_warn_area: float = 1.5
    patch_warn: float = 150.0
    ledge: float = 2.0
    bridge_fail: float = 25.0
    bridge_warn: float = 10.0
    bridge_min_area: float = 3.0
    hole_max: float = 26.0
    contact_warn: float = 0.25
    slender_warn: float = 5.0
    strength_z: float = 20.0                        # short term, across layers
    creep: float = 10.0
    kt: float = 2.5
    fos_peak: float = 3.0
    fos_creep: float = 1.38

    def as_dict(self) -> dict:
        return asdict(self)


# =============================================================================
# numba kernels (compiled once, cached on disk, shared by all worker processes)
# =============================================================================
@njit(cache=True)
def _fill(t, tz0, tz1, z, x0, y0, px, ny, nx):
    """Even-odd scanline fill of the section at height z. t is (n, 3, 3)."""
    d = np.zeros((ny, nx + 1), np.uint8)
    rlo, rhi = ny, -1
    r, c = np.empty(3), np.empty(3)
    for n in range(t.shape[0]):
        if not (tz0[n] < z and tz1[n] > z):
            continue
        k = 0
        for i in range(3):
            j = (i + 1) % 3
            za, zb = t[n, i, 2], t[n, j, 2]
            if (za > z) != (zb > z):
                s = (z - za) / (zb - za)
                c[k] = (t[n, i, 0] + s * (t[n, j, 0] - t[n, i, 0]) - x0) / px
                r[k] = (t[n, i, 1] + s * (t[n, j, 1] - t[n, i, 1]) - y0) / px
                k += 1
        a, b = (1, 0) if r[0] > r[1] else (0, 1)
        i0, i1 = int(math.ceil(r[a] - 0.5)), int(math.ceil(r[b] - 0.5))
        for row in range(i0, i1):
            f = (row + 0.5 - r[a]) / (r[b] - r[a])
            col = int(math.ceil(c[a] + f * (c[b] - c[a]) - 0.5))
            d[row, min(max(col, 0), nx)] ^= 1
            rlo, rhi = min(rlo, row), max(rhi, row)
    out = np.zeros((ny, nx), np.bool_)
    for row in range(rlo, rhi + 1):
        v = np.uint8(0)
        for col in range(nx):
            v ^= d[row, col]
            out[row, col] = v != 0
    return out


@njit(cache=True)
def _advance(cur, prev, run, max_run):
    """One layer step. Returns pixel count, changed flag, box of the new pixels, box and count of thin skins that end here."""
    ny, nx = cur.shape
    n = new = skin = 0
    changed = False
    b = np.array([ny, -1, nx, -1, ny, -1, nx, -1])
    for y in range(ny):
        for x in range(nx):
            c, p = cur[y, x], prev[y, x]
            if c:
                n += 1
                if not p:
                    changed = True
                    new += 1
                    b[0], b[1], b[2], b[3] = min(b[0], y), max(b[1], y), min(b[2], x), max(b[3], x)
            elif p:
                changed = True
                if run[y, x] <= max_run:
                    skin += 1
                    b[4], b[5], b[6], b[7] = min(b[4], y), max(b[5], y), min(b[6], x), max(b[7], x)
    return n, changed, new, skin, b


@njit(cache=True)
def _update_run(cur, run):
    for y in range(cur.shape[0]):
        for x in range(cur.shape[1]):
            run[y, x] = run[y, x] + 1 if cur[y, x] else 0


@njit(cache=True)
def _held(cu, pr, off):
    """Pixels of cu within the disc `off` of any pixel of pr, i.e. what the layer below carries."""
    ny, nx = cu.shape
    out = np.zeros((ny, nx), np.bool_)
    for y in range(ny):
        for x in range(nx):
            if not cu[y, x]:
                continue
            if pr[y, x]:
                out[y, x] = True
                continue
            for k in range(off.shape[0]):
                i, j = y + off[k, 0], x + off[k, 1]
                if 0 <= i < ny and 0 <= j < nx and pr[i, j]:
                    out[y, x] = True
                    break
    return out


@njit(cache=True)
def _thin(c, r_core, r_open):
    """Connected residues of c after opening with a disc: pixels no full-width disc can cover.

    c is padded by at least max(radius) + 2. Rows of r_core / r_open are (dy, dx, d2). Returns, per 8-connected residue
    in raster order: pixel count, largest d2 to the background, sum of y, sum of x.
    """
    ny, nx = c.shape
    big = np.int32(1 << 30)
    d2 = np.full((ny, nx), big, np.int32)
    for y in range(1, ny - 1):
        for x in range(1, nx - 1):
            if not c[y, x] and (c[y - 1, x] or c[y + 1, x] or c[y, x - 1] or c[y, x + 1]):
                for k in range(r_core.shape[0]):
                    i, j, v = y + r_core[k, 0], x + r_core[k, 1], r_core[k, 2]
                    if v < d2[i, j]:
                        d2[i, j] = v
    opened = np.zeros((ny, nx), np.bool_)
    for y in range(1, ny - 1):
        for x in range(1, nx - 1):
            if c[y, x] and d2[y, x] == big:
                opened[y, x] = True
                if not ((c[y - 1, x] and d2[y - 1, x] == big) and (c[y + 1, x] and d2[y + 1, x] == big)
                        and (c[y, x - 1] and d2[y, x - 1] == big) and (c[y, x + 1] and d2[y, x + 1] == big)):
                    for k in range(r_open.shape[0]):
                        opened[y + r_open[k, 0], x + r_open[k, 1]] = True
    n = 0
    for y in range(ny):
        for x in range(nx):
            if c[y, x] and not opened[y, x]:
                n += 1
    lab = np.full((ny, nx), -1, np.int32) if n else np.full((1, 1), -1, np.int32)
    root, ys, xs = np.empty(n, np.int32), np.empty(n, np.int32), np.empty(n, np.int32)
    n = 0
    if root.size:
        for y in range(1, ny - 1):
            for x in range(1, nx - 1):
                if c[y, x] and not opened[y, x]:
                    lab[y, x], root[n], ys[n], xs[n] = n, n, y, x
                    for q in (lab[y, x - 1], lab[y - 1, x - 1], lab[y - 1, x], lab[y - 1, x + 1]):
                        if q >= 0:
                            a, b = q, np.int32(n)
                            while root[a] != a:
                                a = root[a]
                            while root[b] != b:
                                b = root[b]
                            if a < b:
                                root[b] = a
                            else:
                                root[a] = b
                    n += 1
    num = np.full(n, -1, np.int32)
    m = 0
    out = np.zeros((n, 4), np.int64)
    for i in range(n):
        r = i
        while root[r] != r:
            r = root[r]
        root[i] = r
        if num[r] < 0:
            num[r] = m
            m += 1
        g = num[r]
        out[g, 0] += 1
        out[g, 1] = max(out[g, 1], d2[ys[i], xs[i]])
        out[g, 2] += ys[i]
        out[g, 3] += xs[i]
    return out[:m]


@njit(cache=True)
def _rays(walk, anchor, rr, cc, dr, dc, px, nmax):
    """For each start pixel: does the line through it reach an anchor both ways over walkable pixels, and how long is it."""
    h, w = walk.shape
    n = len(rr)
    ok, span = np.ones(n, np.bool_), np.zeros(n)
    for i in range(n):
        for sg in (1, -1):
            hit = False
            for k in range(1, nmax):
                r, c = int(np.rint(rr[i] + sg * dr * k)), int(np.rint(cc[i] + sg * dc * k))
                inside = 0 <= r < h and 0 <= c < w
                span[i] += px
                if inside and anchor[r, c]:
                    hit = True
                if not (inside and walk[r, c]):
                    break
            ok[i] &= hit
    return ok, span


def _disc(limit: float, px: float, strict: bool = False) -> np.ndarray:
    """Rows (dy, dx, d2) of every offset whose distance passes `sqrt(d2) * px <= limit`, in the same float arithmetic."""
    n = int(limit / px) + 2
    y, x = np.mgrid[-n:n + 1, -n:n + 1]
    d2 = y * y + x * x
    k = (np.sqrt(d2.astype(float)) * px <= limit)
    return np.c_[y[k], x[k], d2[k]].astype(np.int32)


# =============================================================================
# Facet measurements
# =============================================================================
def facet_patches(m: trimesh.Trimesh, mask: np.ndarray) -> list[dict]:
    """Contiguous (edge-connected) patches of the masked faces, largest first."""
    idx = np.flatnonzero(mask)
    if not len(idx):
        return []
    adj = m.face_adjacency
    adj = adj[mask[adj].all(axis=1)]
    n = len(m.faces)
    _, lab = connected_components(coo_matrix((np.ones(len(adj)), (adj[:, 0], adj[:, 1])), shape=(n, n)), directed=False)
    tri, area, nz = m.triangles, m.area_faces, m.face_normals[:, 2]
    out = []
    for g in np.unique(lab[idx]):
        f = idx[lab[idx] == g]
        v = tri[f].reshape(-1, 3)
        out.append({"area_mm2": round(float(area[f].sum()), 2), "z_min": round(float(v[:, 2].min()), 2),
                    "z_max": round(float(v[:, 2].max()), 2),
                    "flat_area_mm2": round(float(area[f][nz[f] < -0.985].sum()), 2),
                    "size_xy": [round(float(x), 1) for x in np.ptp(v[:, :2], axis=0)],
                    "centre_xy": [round(float(x), 1) for x in (v[:, :2].max(0) + v[:, :2].min(0)) / 2]})
    return sorted(out, key=lambda p: -p["area_mm2"])


def convex_hull_2d(p: np.ndarray) -> np.ndarray:
    from scipy.spatial import ConvexHull
    return p[ConvexHull(p).vertices]


def bed_fit(m: trimesh.Trimesh, prof: FdmProfile) -> dict:
    """square = fits as exported or turned 90 deg; diagonal = only at another angle; none = does not fit. Margin is per side."""
    bx, by, bz = prof.build_volume
    hull = convex_hull_2d(m.vertices[:, :2])
    ex, ey, ez = (float(v) for v in m.extents)
    best = None
    for a in np.arange(0.0, 90.0 if bx == by else 180.0, 0.25):
        t = math.radians(a)
        r = hull @ np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
        w, h = np.ptp(r, axis=0)
        g = float(min(bx - w, by - h))
        if best is None or g > best[1] + 1e-9:
            best = (a, g, r)
    ang, gap, r = best
    flat = {0.0: min(bx - ex, by - ey), 90.0: min(bx - ey, by - ex)}
    sq_ang = 0.0 if flat[0.0] >= 0 else 90.0
    sq = flat[sq_ang] >= 0
    out = {"extents_mm": [round(v, 2) for v in (ex, ey, ez)], "height_ok": bool(ez <= bz),
           "fit": "none" if ez > bz or (gap < 0 and not sq) else "square" if sq else "diagonal",
           "best_angle_deg": sq_ang if sq else float(ang)}
    out["margin_per_side_mm"] = round((flat[sq_ang] if sq else gap) / 2, 2)
    out["brim_fits"] = bool(out["margin_per_side_mm"] >= prof.brim)
    if out["fit"] == "diagonal" and prof.keepout:   # blocked corner, for both diagonals (r and its mirror image)
        res = []
        for sgn in (1, -1):
            q = r * np.array([sgn, 1.0])
            q = q - (q.max(0) + q.min(0)) / 2 + np.array([bx, by]) / 2
            res.append(not _hits_corner(q, prof.keepout))
        out["clears_keepout"] = {"one_diagonal": res[0], "other_diagonal": res[1]}
    return out


def _hits_corner(poly: np.ndarray, corner: tuple[float, float]) -> bool:
    """Separating-axis test: convex polygon against the blocked corner rectangle."""
    c = convex_hull_2d(poly)
    rect = np.array([[0, 0], [corner[0], 0], list(corner), [0, corner[1]]], float)
    e = np.roll(c, -1, axis=0) - c
    for ax in np.vstack([np.c_[-e[:, 1], e[:, 0]], [[1, 0], [0, 1]]]):
        a, b = c @ ax, rect @ ax
        if a.max() <= b.min() + 1e-9 or b.max() <= a.min() + 1e-9:
            return False
    return True


# =============================================================================
# Raster slicer
# =============================================================================
class Slicer:
    def __init__(self, m: trimesh.Trimesh, layer: float):
        ex, ey, ez = m.extents
        self.layer = layer
        self.px = 0.10 if ex * ey < 7000 else 0.15
        lo = m.bounds[0]
        self.x0, self.y0 = float(lo[0] - 5 * self.px + 1.7e-4), float(lo[1] - 5 * self.px + 1.3e-4)   # offsets avoid exact ties
        self.nx, self.ny = int(ex / self.px) + 11, int(ey / self.px) + 11
        self.n = max(1, int(round(ez / layer)))
        self.t = np.ascontiguousarray(m.triangles, dtype=np.float64)
        self.tz0, self.tz1 = self.t[:, :, 2].min(1), self.t[:, :, 2].max(1)

    def at(self, z: float) -> np.ndarray:
        """Filled section at height z as a boolean image [row = y, col = x]."""
        return _fill(self.t, self.tz0, self.tz1, z + 1.1e-5, self.x0, self.y0, self.px, self.ny, self.nx)

    def xy(self, rc) -> list[float]:
        return [round(float(self.x0 + (rc[1] + 0.5) * self.px), 1), round(float(self.y0 + (rc[0] + 0.5) * self.px), 1)]


def _classify(region: np.ndarray, anchor: np.ndarray, px: float, prof: FdmProfile) -> dict:
    """Bridge or cantilever for one unsupported region. Arrays are the padded crop of one region.

    A pixel is bridged if a straight line through it reaches printed support both ways. Bolt holes up to hole_max are
    crossed. 'multi' is the share that needs a second bridge direction. A pixel no direction can bridge is cantilevered.
    """
    walk = region.copy()
    hl, _ = ndi.label(~region & ~anchor)
    for i, sl in enumerate(ndi.find_objects(hl), 1):
        if sl[0].start > 0 and sl[1].start > 0 and sl[0].stop < region.shape[0] and sl[1].stop < region.shape[1]:
            hole = hl[sl] == i
            if hole.sum() * px * px <= prof.hole_max:
                walk[sl] |= hole
    holed = bool((walk & ~region).sum() * px * px > 2.0)
    any_ok, any_span = None, None
    rr, cc = np.nonzero(region)
    if len(rr) > 6000:                              # sampling keeps big regions cheap
        sel = np.linspace(0, len(rr) - 1, 6000).astype(int)
        rr, cc = rr[sel], cc[sel]
    dist = ndi.distance_transform_edt(~anchor)[rr, cc] * px
    walk, anchor = np.ascontiguousarray(walk), np.ascontiguousarray(anchor)
    nmax = int(math.hypot(*region.shape)) + 2
    best = None
    for a in np.arange(0, 180, 15):
        ok, span = _rays(walk, anchor, rr, cc, math.sin(math.radians(a)), math.cos(math.radians(a)), px, nmax)
        any_ok = ok.copy() if any_ok is None else any_ok | ok
        reach = np.where(ok, span, np.inf)
        any_span = reach if any_span is None else np.minimum(any_span, reach)
        frac = float(ok.mean())
        s = float(np.percentile(span[ok], 98)) if ok.any() else 0.0
        if best is None or frac > best[0] + 0.02 or (frac > best[0] - 0.02 and s < best[1]):
            best = (frac, s, ok)
    frac, span, ok = best
    other = any_ok & ~ok
    deep = other & (dist > prof.ledge)              # pixels beside a wall are a ledge, not a long bridge
    if deep.mean() > 0.05:
        span = max(span, float(np.percentile(any_span[deep], 98)))
    reach = float(dist[~any_ok].max()) if (~any_ok).any() else 0.0
    return {"anchored": float(any_ok.mean()), "multi": float(other.mean()), "holed": holed, "span": span, "reach": reach,
            "max_dist": float(dist.max())}


def slice_metrics(m: trimesh.Trimesh, prof: FdmProfile) -> tuple[dict, Slicer]:
    s = Slicer(m, prof.layer)
    lay_h, px, px2 = prof.layer, s.px, s.px ** 2
    tol = lay_h + px                                # what the layer below carries, about 50 deg
    r_held, r_core, r_open = _disc(tol, px), _disc(prof.thin / 2, px), _disc(prof.thin / 2 + 0.5 * px, px)
    pad = max(12, int(r_open[:, 0].max()) + 3)
    max_run = max((k for k in range(1, int(prof.skin / lay_h) + 3) if k * lay_h < prof.skin - 1e-6), default=0)
    prev = s.at(0.5 * lay_h)
    lab, n1 = ndi.label(prev, EIGHT)
    areas = np.bincount(lab.ravel())[1:] * px2 if n1 else np.array([])
    first = {"area_mm2": round(float(np.count_nonzero(prev) * px2), 1), "islands": int(n1),
             "smallest_island_mm2": round(float(areas.min()), 2) if n1 else 0.0}
    rows, cols = np.nonzero(prev)
    if len(rows) > 3:
        hull = convex_hull_2d(np.c_[cols, rows] * px)
        first["hull_min_width_mm"] = round(min(float(np.ptp(hull @ np.array([math.cos(t), math.sin(t)])))
                                               for t in np.radians(np.arange(0, 180, 2))), 1)
    ev: dict[str, list] = {"island": [], "bridge": [], "cantilever": []}
    thin: list[tuple] = []
    run = prev.astype(np.int16)
    skin = 0.0
    skin_z: list[float] = []
    amin = (1e9, 0.0)
    thin_last: list | None = None

    def grown(pr_full: np.ndarray, k: int, box, reg: np.ndarray) -> float:
        """Material 4 layers higher that hangs off this region: catches gussets that start as a feather edge."""
        up = s.at((k + 4.5) * lay_h)[box]
        pr = pr_full[box]
        far = ndi.distance_transform_edt(~pr) * px > 5 * lay_h + px if pr.any() else np.ones_like(pr)
        l2, _ = ndi.label(up & far, EIGHT)
        ids = np.unique(l2[ndi.binary_dilation(reg, EIGHT, iterations=int(1.0 / px))])
        return round(float(np.isin(l2, ids[ids > 0]).sum() * px2), 1)

    for k in range(s.n):
        z = round(k * lay_h, 2)
        if k:
            cur = s.at((k + 0.5) * lay_h)
            count, changed, n_new, n_skin, b = _advance(cur, prev, run, max_run)
        else:
            cur, count, changed, n_new, n_skin = prev, np.count_nonzero(prev), True, 0, 0
        a = float(count * px2)
        if 2 < k < s.n - 3 and a < amin[0]:
            amin = (a, z)
        if not changed:
            if thin_last is not None and k % 2 == 0:
                thin += [(w_, l_, z, at_) for w_, l_, at_ in thin_last]
            _update_run(cur, run)
            continue
        if n_new:
            p = 8
            r0, c0, r1, c1 = max(b[0] - p, 0), max(b[2] - p, 0), b[1] + p + 1, b[3] + p + 1
            cu = np.ascontiguousarray(cur[r0:r1, c0:c1])
            held = _held(cu, np.ascontiguousarray(prev[r0:r1, c0:c1]), r_held)
            uns = cu & ~held
            if uns.any():
                ul, _ = ndi.label(uns, EIGHT)
                for i, sl in enumerate(ndi.find_objects(ul), 1):
                    ar = float((ul[sl] == i).sum() * px2)
                    if ar < 0.15:
                        continue
                    gb = (slice(max(sl[0].start + r0 - 60, 0), sl[0].stop + r0 + 60), slice(max(sl[1].start + c0 - 60, 0), sl[1].stop + c0 + 60))
                    q = (slice(max(sl[0].start - 3, 0), sl[0].stop + 3), slice(max(sl[1].start - 3, 0), sl[1].stop + 3))
                    reg = ul[q] == i
                    anc = held[q]
                    com = [float(v.mean()) for v in np.nonzero(reg)]
                    e = {"z": z, "area_mm2": round(ar, 2),
                         "at_xy": s.xy((com[0] + q[0].start + r0, com[1] + q[1].start + c0))}

                    def grow():
                        full = np.zeros_like(cur)
                        full[r0:r1, c0:c1] = ul == i
                        return max(grown(prev, k, gb, full[gb]), e["area_mm2"])

                    if not (ndi.binary_dilation(reg, EIGHT, iterations=2) & anc).any():
                        e["size_xy"] = [round(float(np.ptp(np.nonzero(reg)[d]) * px + px), 1) for d in (1, 0)]
                        e["grown_mm2"] = grow()
                        ev["island"].append(e)
                        continue
                    c = _classify(reg, anc, px, prof)
                    if c["max_dist"] < 0.6:         # half a line of extra step: prints
                        continue
                    if c["max_dist"] <= prof.ledge and c["span"] > prof.bridge_warn:
                        c = {"anchored": 0.0, "reach": c["max_dist"]}
                    held_a = ar * c["anchored"]
                    if held_a >= prof.bridge_min_area:
                        ev["bridge"].append(e | {"area_mm2": round(held_a, 2), "span_mm": round(c["span"], 1),
                                                 "around_hole": c["holed"], "two_directions": c["multi"] > 0.1})
                    if ar - held_a < 0.15 or c["reach"] < 0.6:
                        continue
                    free = ar * (1 - c["anchored"])
                    e |= {"area_mm2": round(free, 2), "reach_mm": round(c["reach"], 1)}
                    e["grown_mm2"] = e["area_mm2"]
                    if c["reach"] >= prof.cant_fail_reach and free < 4 * prof.cant_fail_area and c["anchored"] < 0.5:
                        e["grown_mm2"] = grow()
                    ev["cantilever"].append(e)
        if k:
            if n_skin:                              # columns that end here: thin skins
                w = (slice(b[4], b[5] + 1), slice(b[6], b[7] + 1))
                t = ndi.binary_opening(prev[w] & ~cur[w] & (run[w] <= max_run), iterations=max(1, int(0.4 / px)))
                if t.sum() * px2 > 4:
                    skin += float(t.sum() * px2)
                    skin_z.append(z)
            _update_run(cur, run)
        thin_last = []                              # reused while the section does not change
        if count:
            ro, co = np.flatnonzero(cur.any(1)), np.flatnonzero(cur.any(0))
            o0, o1 = ro[0] - pad, co[0] - pad
            c = np.zeros((ro[-1] + 1 - ro[0] + 2 * pad, co[-1] + 1 - co[0] + 2 * pad), bool)
            c[pad:-pad, pad:-pad] = cur[ro[0]:ro[-1] + 1, co[0]:co[-1] + 1]
            for cnt, d2, sy, sx in _thin(c, r_core, r_open).tolist():
                ar = cnt * px2
                if ar < 0.8:
                    continue
                w = max(2 * (math.sqrt(d2) * px) - px, px)
                if ar / w >= 3.0 and w < prof.thin - 0.5 * px:                    # a wall, not a rounded corner
                    thin_last.append((round(w, 2), round(ar / w, 1), s.xy((sy / cnt + o0, sx / cnt + o1))))
            if k % 2 == 0:
                thin += [(w_, l_, z, at_) for w_, l_, at_ in thin_last]
        prev = cur

    def top(kind, key):
        return sorted(ev[kind], key=key)[:4]

    big = [e for e in ev["bridge"] if e["area_mm2"] >= prof.bridge_min_area]
    out = {
        "pixel_mm": px, "layers": s.n, "first_layer": first,
        "min_section_area_mm2": {"area": round(amin[0], 1), "z": amin[1]},
        "islands": {"count": len(ev["island"]), "total_mm2": round(sum(e["area_mm2"] for e in ev["island"]), 1),
                    "worst": top("island", lambda e: -e["area_mm2"])},
        "bridges": {"count": len(big), "total_mm2": round(sum(e["area_mm2"] for e in big), 1),
                    "max_span_mm": max((e["span_mm"] for e in big), default=0.0),
                    "awkward": {"count": sum(e["around_hole"] or e["two_directions"] for e in big),
                                "total_mm2": round(sum(e["area_mm2"] for e in big if e["around_hole"] or e["two_directions"]), 1)},
                    "worst": sorted(big, key=lambda e: -e["span_mm"])[:4]},
        "cantilevers": {"count": len(ev["cantilever"]), "total_mm2": round(sum(e["area_mm2"] for e in ev["cantilever"]), 1),
                        "worst": top("cantilever", lambda e: -e["grown_mm2"] * e["reach_mm"])},
        "thin_skin": {"area_mm2": round(skin, 1), "z": sorted(set(skin_z))[:6]},
    }
    if thin:
        lay = sorted({t[2] for t in thin})
        w = min(thin, key=lambda t: t[0])
        # a wall must persist for 3 samples (about 1 mm of height) to count, so feather edges do not dominate
        low: dict[float, float] = {}
        for t in thin:
            low[t[2]] = min(t[0], low.get(t[2], 1e9))
        win = []
        for z in lay:
            near = [low[y] for y in lay if z - 1e-6 <= y <= z + 4 * lay_h + 0.01]
            if len(near) >= 3:
                win.append(max(near))
        out["thin_walls"] = {"min_mm": w[0], "min_at_z": w[2], "min_at_xy": w[3], "layers": len(lay), "z_range": [lay[0], lay[-1]],
                             "longest_mm": max(t[1] for t in thin), "min_persistent_mm": min(win, default=None)}
    else:
        out["thin_walls"] = None
    return out, s


# =============================================================================
# Interlayer stress and the optional, caller-supplied load-direction review
# =============================================================================
def interlayer(s: Slicer, case: dict, prof: FdmProfile) -> dict:
    """Worst tension across layers between z0 and z1 for a force F (N) at P (mm), both in STL axes.

    free = 'above' / 'below': which side of the plane carries the load. region = optional x0,x1,y0,y1 crop.
    Unsymmetric bending on the real section, no stress concentration. Shear is 1.5 V / A.
    """
    F, P0 = np.array(case["F"], float), np.array(case["P"], float)
    sg = 1.0 if case["free"] == "above" else -1.0
    worst = {"sigma": -math.inf}
    tau = 0.0
    for z in np.arange(case["z"][0], case["z"][1] + 1e-6, s.layer * 2):
        im = s.at(float(z))
        if "region" in case:
            x0, x1, y0, y1 = case["region"]
            xs, ys = s.x0 + (np.arange(s.nx) + .5) * s.px, s.y0 + (np.arange(s.ny) + .5) * s.px
            im = im & ((xs >= x0) & (xs <= x1))[None, :] & ((ys >= y0) & (ys <= y1))[:, None]
        r, c = np.nonzero(im)
        if len(r) < 10:
            continue
        x, y = s.x0 + (c + .5) * s.px, s.y0 + (r + .5) * s.px
        A = len(r) * s.px ** 2
        cx, cy = x.mean(), y.mean()
        x, y = x - cx, y - cy
        da = s.px ** 2
        Ixx, Iyy, Ixy = (y * y).sum() * da, (x * x).sum() * da, (x * y).sum() * da
        M = np.cross(P0 - np.array([cx, cy, z]), F)
        a, b = np.linalg.solve([[Iyy, Ixy], [Ixy, Ixx]], [-M[1], M[0]])
        sig = sg * (F[2] / A + a * x + b * y)
        tau = max(tau, 1.5 * math.hypot(F[0], F[1]) / A)
        if sig.max() > worst["sigma"]:
            worst = {"sigma": float(sig.max()), "z": round(float(z), 1), "area": round(A, 1)}
    if worst["sigma"] == -math.inf:
        raise ValueError(f"{case['name']}: no section in z range {case['z']}")
    head = {"case": case["name"], "force_n": round(float(np.linalg.norm(F)), 1), "sustained": case["sustained"]}
    if worst["sigma"] <= 1e-3:
        return head | {"sigma_z_nominal_mpa": 0.0, "note": "layers in compression", "tau_mpa": round(tau, 3)}
    sig = worst["sigma"]
    out = head | {"sigma_z_nominal_mpa": round(sig, 3), "at_z": worst["z"], "section_mm2": worst["area"], "tau_mpa": round(tau, 3),
                  "fos_peak": round(prof.strength_z / (prof.kt * sig), 1)}
    if case["sustained"]:
        out["fos_creep"] = round(prof.creep / (prof.kt * sig), 1)
    return out


def signature(m: trimesh.Trimesh) -> list[float]:
    """(volume cm3, surface cm2, x, y, z): ties a hand review to the geometry it was made for."""
    return [round(m.volume / 1e3, 2), round(m.area / 100, 1)] + [round(float(x), 1) for x in m.extents]


def _same_signature(a, b) -> bool:
    return len(a) == len(b) and all(abs(x - y) <= max(0.06, 0.002 * abs(y)) for x, y in zip(a, b))


def _apply_review(rv: dict | None, sig: list, s: Slicer, prof: FdmProfile) -> dict:
    if rv is None:
        return {"status": "MISSING", "reason": ""}
    if not _same_signature(rv["sig"], sig):
        return {"status": "STALE", "reason": rv["reason"], "reviewed_signature": rv["sig"]}
    out = {k: v for k, v in rv.items() if k not in ("sig", "cases")}
    out["cases"] = [interlayer(s, c, prof) for c in rv.get("cases", [])]
    for c in out["cases"]:                          # numbers can only make the judgement worse
        if c.get("fos_peak", 99) < prof.fos_peak or c.get("fos_creep", 99) < prof.fos_creep:
            out["status"] = "FAIL"
            out["reason"] += f" [{c['case']}: {c['sigma_z_nominal_mpa']} MPa nominal]"
    return out


# =============================================================================
# Verdict
# =============================================================================
def grade(r: dict, prof: FdmProfile) -> tuple[str, list[str], list[str]]:
    fail, warn = [], []
    s, f = r["slices"], r["bed_fit"]
    if not r["watertight"]:
        fail.append("mesh is not watertight")
    if r["bodies"] != 1:
        fail.append(f"{r['bodies']} separate bodies")
    if f["fit"] == "none":
        fail.append("does not fit the {:.0f} x {:.0f} x {:.0f} mm build volume".format(*prof.build_volume))
    elif f["fit"] == "diagonal":
        warn.append(f"fits only diagonally, {f['margin_per_side_mm']} mm margin per side" + ("" if f["brim_fits"] else f", no room for a {prof.brim:g} mm brim"))
    isl = [e for e in s["islands"]["worst"] if e["grown_mm2"] >= prof.island_fail]
    if isl:
        fail.append("starts in mid-air: " + ", ".join(f"{e['area_mm2']:g} mm2 at Z {e['z']:g}" for e in isl[:3]))
    for e in s["cantilevers"]["worst"]:
        t = f"cantilever {e['reach_mm']} mm reach, {e['grown_mm2']:g} mm2 at Z {e['z']:g}"
        if e["reach_mm"] >= prof.cant_fail_reach and e["grown_mm2"] >= prof.cant_fail_area:
            fail.append(t)
        elif e["reach_mm"] >= prof.cant_warn_reach and e["grown_mm2"] >= prof.cant_warn_area:
            warn.append(t)
    curved = [p for p in r["overhang"]["largest"] if p["area_mm2"] - p["flat_area_mm2"] >= prof.patch_warn]
    if curved:                                      # flat ones are already judged as bridge / cantilever
        p = curved[0]
        warn.append(f"curved roof {p['area_mm2']:g} mm2 at Z {p['z_min']:g}-{p['z_max']:g}")
    if s["bridges"]["worst"]:
        e = s["bridges"]["worst"][0]
        t = f"bridge {e['span_mm']} mm, {e['area_mm2']:g} mm2 at Z {e['z']:g}"
        if e["span_mm"] > prof.bridge_fail:
            fail.append(t)
        elif e["span_mm"] > prof.bridge_warn:
            warn.append(t)
        n = s["bridges"]["awkward"]
        if n["count"]:
            warn.append(f"{n['count']} bridges around a hole or needing two directions, {n['total_mm2']:g} mm2")
    c = r["contact"]
    if c["ratio"] < prof.contact_warn:
        warn.append(f"bed contact {c['area_mm2']} mm2 is only {c['ratio']:.0%} of the footprint")
    if c["slenderness"] > prof.slender_warn:
        warn.append(f"slender: height is {c['slenderness']}x the narrowest base width")
    t = s["thin_walls"]
    if t and t["min_persistent_mm"] and t["min_persistent_mm"] < prof.thin_hard:
        warn.append(f"wall {t['min_persistent_mm']} mm: under two perimeters")
    if s["thin_skin"]["area_mm2"] >= prof.skin_warn:
        warn.append(f"skin thinner than {prof.skin} mm over {s['thin_skin']['area_mm2']:g} mm2")
    lv = r.get("load_review")
    if lv:
        if lv["status"] == "FAIL":
            fail.append("strength: " + lv["reason"])
        elif lv["status"] == "WARN":
            warn.append("strength: " + lv["reason"])
        elif lv["status"] in ("STALE", "MISSING"):
            warn.append(f"load-direction review {lv['status']}: review this geometry by hand")
    return ("FAIL" if fail else "WARN" if warn else "PASS"), fail, warn


def check_mesh(m: trimesh.Trimesh, name: str, prof: FdmProfile = FdmProfile(), reviews: dict | None = None) -> dict:
    """All measurements and the verdict for one mesh in print orientation. reviews: {stem: review}, or None to skip."""
    if not len(m.faces):
        raise ValueError("mesh has no faces")
    m.apply_translation([0, 0, -m.bounds[0][2]])
    nz, zmax, zmin = m.face_normals[:, 2], m.triangles[:, :, 2].max(1), m.triangles[:, :, 2].min(1)
    contact = float(m.area_faces[(zmax <= prof.contact_z) & (nz < -0.5)].sum())
    foot = float(m.extents[0] * m.extents[1])
    steep = -math.cos(math.radians(prof.overhang_deg)) - prof.overhang_tol
    pat = facet_patches(m, (nz < steep) & (m.triangles_center[:, 2] > prof.overhang_z) & (zmin > prof.contact_z))
    sl, s = slice_metrics(m, prof)
    sig = signature(m)
    r = {"stl": name, "signature": sig, "watertight": bool(m.is_watertight), "bodies": int(m.body_count),
         "volume_cm3": round(m.volume / 1e3, 2), "bed_fit": bed_fit(m, prof),
         "contact": {"area_mm2": round(contact, 1), "footprint_mm2": round(foot, 1), "ratio": round(contact / foot, 3),
                     "slenderness": round(float(m.extents[2]) / max(sl["first_layer"].get("hull_min_width_mm", 0.1), 0.1), 2)},
         "overhang": {"total_mm2": round(sum(p["area_mm2"] for p in pat), 1), "patches": len(pat),
                      "flat_90deg_mm2": round(sum(p["flat_area_mm2"] for p in pat), 1), "largest": pat[:4]},
         "slices": sl}
    if reviews is not None:
        r["load_review"] = _apply_review(reviews.get(Path(name).stem), sig, s, prof)
    r["verdict"], r["fail"], r["warn"] = grade(r, prof)
    return r


def check_stl(path: str | Path, prof: FdmProfile = FdmProfile(), reviews: dict | None = None) -> dict:
    path = Path(path)
    return check_mesh(trimesh.load(path, force="mesh"), path.name, prof, reviews)


def warm_up() -> None:
    """Compile (or load from the disk cache) every kernel, so that workers never compile at the same time."""
    prof = FdmProfile()
    b = [trimesh.creation.box((4, 4, 2)).apply_translation((0, 0, 1)), trimesh.creation.box((10, 4, 1)).apply_translation((3, 0, 2.5)),
         trimesh.creation.box((1, 4, 2)).apply_translation((7.5, 0, 1))]
    slice_metrics(trimesh.util.concatenate(b), prof)
