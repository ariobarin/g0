"""P300 CoreXY - automated FDM design-for-manufacture check for every STL in cad/exports/stl.

    python docs/dfm_check.py                      # measure everything, write docs/dfm_metrics.json
    python docs/dfm_check.py --only xy_joint      # subset, prints only (no JSON written)
    python docs/dfm_check.py --strict             # exit code 1 if any part is FAIL, or its load review is STALE or MISSING
    python docs/dfm_check.py --stl-dir X --out Y  # check another export
    python docs/dfm_check.py --table              # Markdown table from the JSON
    python docs/dfm_check.py --orient --only yoke # try all six faces down, geometry only
    python docs/dfm_check.py --selftest           # slicer against shapes with known answers

The STLs are taken AS EXPORTED (they claim to be in print orientation). Nothing in cad/ is imported or
changed. Needs only trimesh, numpy and scipy.

Two independent methods are used, because neither is enough alone:

  FACETS  exact triangle areas: bed contact, faces with normal.z < -cos(45 deg) above Z = 0.4 mm, grouped into
          contiguous patches. Exact area, but cannot tell a harmless bridge from a floating cantilever.
  SLICES  a small raster slicer (0.2 mm layers, 0.10-0.15 mm pixels). In every layer, material that is not over
          the layer below is one of:
              island      starts in mid-air: touches nothing already printed        -> cannot print
              bridge      anchored on both sides along some direction: span is measured
              cantilever  anchored on one side only: reach is measured
          Slices also give thin walls (what a 1.6 mm disc cannot enter), thin skins, first-layer islands and
          section properties for the interlayer stress check.

WHAT IS MANUAL: LOAD_REVIEW below holds engineering judgement on load direction, tied to the geometry it was made
for by a signature (volume, area, extents). If the geometry changes, the row is reported as STALE and must be
reviewed again. It is never silently reused.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parent.parent
STL_DIR = ROOT / "cad" / "exports" / "stl"
OUT = Path(__file__).resolve().parent / "dfm_metrics.json"
METRICS = ROOT / "analysis" / "results" / "metrics.json"
RANK = {"OK": 0, "WARN": 1, "FAIL": 2}

# ------------------------------------------------------------------ process and printer
BED = 256.0                      # Bambu Lab X1 / P1 / A1 plate, mm
BED_EXCLUDE = (18.0, 28.0)       # X1 / P1 front-left corner the slicer blocks (nozzle wipe / cutter), mm
BRIM = 5.0                       # brim wanted on long ASA parts, per side
LAYER, LINE = 0.20, 0.42
CONTACT_Z = 0.15
OVERHANG_Z = 0.40
COS45 = math.cos(math.radians(45.0))
COS_TOL = 5e-3                    # 0.4 deg: cones drawn at exactly 45 deg tessellate a little shallower
THIN = 1.6                       # 4 perimeters at 0.4 mm
THIN_HARD = 0.8                  # 2 perimeters: below this there is no real wall
SKIN = 0.8                       # 4 layers
SKIN_WARN = 20.0                 # mm2

# ------------------------------------------------------------------ verdict thresholds
ISLAND_FAIL = 0.5                # mm2 of a layer starting in mid-air
CANT_FAIL_REACH, CANT_FAIL_AREA = 3.0, 10.0      # one-sided 90 deg ledge
CANT_WARN_REACH, CANT_WARN_AREA = 1.0, 1.5
PATCH_WARN = 150.0               # mm2 of one steep patch, e.g. the roof of a horizontal bearing bore
LEDGE = 2.0                      # a ledge this shallow prints as a ledge even if it is also a long bridge
BRIDGE_FAIL, BRIDGE_WARN = 25.0, 10.0            # mm span. Short bridges < 10 mm pass.
BRIDGE_MIN_AREA = 3.0
HOLE_MAX = 26.0                  # mm2, up to a 5.7 mm hole
CONTACT_WARN = 0.25              # contact / XY bounding footprint
SLENDER_WARN = 5.0               # height / narrowest first-layer hull width

# ------------------------------------------------------------------ interlayer strength (same as analysis/)
STRENGTH_Z = 20.0                # MPa, short-term, across layers
CREEP = 10.0                     # MPa, long-term limit used by analysis/fea_structural.py (not derated for Z)
KT = 2.5
FOS_PEAK_REQ, FOS_CREEP_REQ = 3.0, 1.38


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


def bed_fit(m: trimesh.Trimesh) -> dict:
    """square = fits at 0 deg; diagonal = fits only when turned; none = does not fit. Margin is per side."""
    hull = convex_hull_2d(m.vertices[:, :2])
    ex, ey, ez = m.extents
    best = None
    for a in np.arange(0.0, 90.0, 0.25):
        t = math.radians(a)
        r = hull @ np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
        w = float(np.ptp(r, axis=0).max())
        if best is None or w < best[1] - 1e-9:
            best = (a, w, r)
    ang, w, r = best
    sq = max(ex, ey) <= BED
    out = {"extents_mm": [round(float(x), 2) for x in m.extents], "height_ok": bool(ez <= BED),
           "fit": "none" if ez > BED or w > BED else "square" if sq else "diagonal",
           "best_angle_deg": 0.0 if sq else float(ang)}
    out["margin_per_side_mm"] = round((BED - (max(ex, ey) if sq else w)) / 2, 2)
    out["brim_fits"] = bool(out["margin_per_side_mm"] >= BRIM)
    if out["fit"] == "diagonal":        # keep-out corner, for both diagonals (r and its mirror image)
        res = []
        for sgn in (1, -1):
            q = r * np.array([sgn, 1.0])
            q = q - (q.max(0) + q.min(0)) / 2 + BED / 2
            res.append(not _hits_corner(q))
        out["clears_x1p1_keepout"] = {"one_diagonal": res[0], "other_diagonal": res[1]}
    return out


def _hits_corner(poly: np.ndarray) -> bool:
    """Separating-axis test: convex polygon against the front-left keep-out rectangle."""
    c = convex_hull_2d(poly)
    rect = np.array([[0, 0], [BED_EXCLUDE[0], 0], list(BED_EXCLUDE), [0, BED_EXCLUDE[1]]], float)
    e = np.roll(c, -1, axis=0) - c
    axes = np.vstack([np.c_[-e[:, 1], e[:, 0]], [[1, 0], [0, 1]]])
    for ax in axes:
        a, b = c @ ax, rect @ ax
        if a.max() <= b.min() + 1e-9 or b.max() <= a.min() + 1e-9:
            return False
    return True


# =============================================================================
# Raster slicer
# =============================================================================
class Slicer:
    def __init__(self, m: trimesh.Trimesh):
        ex, ey, ez = m.extents
        self.px = 0.10 if ex * ey < 7000 else 0.15
        lo = m.bounds[0]
        self.x0, self.y0 = lo[0] - 5 * self.px + 1.7e-4, lo[1] - 5 * self.px + 1.3e-4   # offsets avoid exact ties
        self.nx, self.ny = int(ex / self.px) + 11, int(ey / self.px) + 11
        self.n = max(1, int(round(ez / LAYER)))
        self.t = m.triangles
        self.tz0, self.tz1 = self.t[:, :, 2].min(1), self.t[:, :, 2].max(1)

    def at(self, z: float) -> np.ndarray:
        """Filled section at height z as a boolean image [row = y, col = x] (even-odd scanline fill)."""
        z = z + 1.1e-5
        t = self.t[(self.tz0 < z) & (self.tz1 > z)]
        if not len(t):
            return np.zeros((self.ny, self.nx), bool)
        a, b = t, np.roll(t, -1, axis=1)
        za, zb = a[:, :, 2], b[:, :, 2]
        cross = (za > z) != (zb > z)
        s = (z - za) / np.where(cross, zb - za, 1.0)
        p = (a + s[:, :, None] * (b - a))[cross][:, :2].reshape(-1, 2, 2)              # two crossings per triangle
        r0, r1 = (p[:, 0, 1] - self.y0) / self.px, (p[:, 1, 1] - self.y0) / self.px
        c0, c1 = (p[:, 0, 0] - self.x0) / self.px, (p[:, 1, 0] - self.x0) / self.px
        sw = r0 > r1
        r0, r1 = np.where(sw, r1, r0), np.where(sw, r0, r1)
        c0, c1 = np.where(sw, c1, c0), np.where(sw, c0, c1)
        i0, i1 = np.ceil(r0 - 0.5).astype(int), np.ceil(r1 - 0.5).astype(int)          # rows whose centre is crossed
        cnt = i1 - i0
        k = cnt > 0
        i0, cnt, r0, r1, c0, c1 = i0[k], cnt[k], r0[k], r1[k], c0[k], c1[k]
        rows = np.repeat(i0, cnt) + (np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        f = (rows + 0.5 - np.repeat(r0, cnt)) / np.repeat(r1 - r0, cnt)
        cols = np.ceil(np.repeat(c0, cnt) + f * np.repeat(c1 - c0, cnt) - 0.5).astype(int)
        d = np.zeros((self.ny, self.nx + 1), np.int32)
        np.add.at(d, (rows, np.clip(cols, 0, self.nx)), 1)
        return (np.cumsum(d, axis=1)[:, :-1] % 2).astype(bool)

    def xy(self, rc) -> list[float]:
        return [round(float(self.x0 + (rc[1] + 0.5) * self.px), 1), round(float(self.y0 + (rc[0] + 0.5) * self.px), 1)]


EIGHT = np.ones((3, 3), bool)


def _classify(region: np.ndarray, anchor: np.ndarray, px: float) -> dict:
    """Bridge or cantilever for one unsupported region. Arrays are the padded crop of one region.

    A pixel is bridged if a straight line through it reaches printed support both ways. Bolt holes up to HOLE_MAX are
    crossed (slicers print those with a bridged counterbore or a sacrificial layer). 'multi' is the share that needs a
    second bridge direction. A pixel that no direction can bridge is cantilevered.
    """
    walk = region.copy()
    hl, hn = ndi.label(~region & ~anchor)
    for i, sl in enumerate(ndi.find_objects(hl), 1):
        if sl[0].start > 0 and sl[1].start > 0 and sl[0].stop < region.shape[0] and sl[1].stop < region.shape[1]:
            hole = hl[sl] == i
            if hole.sum() * px * px <= HOLE_MAX:
                walk[sl] |= hole
    holed = bool((walk & ~region).sum() * px * px > 2.0)
    any_ok, any_span = None, None
    rr, cc = np.nonzero(region)
    if len(rr) > 6000:                                                 # sampling keeps big regions cheap
        sel = np.linspace(0, len(rr) - 1, 6000).astype(int)
        rr, cc = rr[sel], cc[sel]
    dist = ndi.distance_transform_edt(~anchor)[rr, cc] * px
    h, w = region.shape
    best = None
    for a in np.arange(0, 180, 15):
        dr, dc = math.sin(math.radians(a)), math.cos(math.radians(a))
        ok = np.ones(len(rr), bool)
        span = np.zeros(len(rr))
        for sg in (1, -1):
            live, hit = np.ones(len(rr), bool), np.zeros(len(rr), bool)
            for k in range(1, int(math.hypot(h, w)) + 2):
                i = np.flatnonzero(live)
                if not len(i):
                    break
                r = np.rint(rr[i] + sg * dr * k).astype(int)
                c = np.rint(cc[i] + sg * dc * k).astype(int)
                inside = (r >= 0) & (r < h) & (c >= 0) & (c < w)
                reg, anc = np.zeros(len(i), bool), np.zeros(len(i), bool)
                reg[inside], anc[inside] = walk[r[inside], c[inside]], anchor[r[inside], c[inside]]
                hit[i[anc]] = True
                live[i[~reg]] = False
                span[i] += px
            ok &= hit
        any_ok = ok.copy() if any_ok is None else any_ok | ok
        any_span = np.where(ok, span, np.inf) if any_span is None else np.minimum(any_span, np.where(ok, span, np.inf))
        frac = float(ok.mean())
        s = float(np.percentile(span[ok], 98)) if ok.any() else 0.0
        if best is None or frac > best[0] + 0.02 or (frac > best[0] - 0.02 and s < best[1]):
            best = (frac, s, ok)
    frac, span, ok = best
    other = any_ok & ~ok
    deep = other & (dist > LEDGE)                                      # pixels beside a wall are a ledge, not a long bridge
    if deep.mean() > 0.05:
        span = max(span, float(np.percentile(any_span[deep], 98)))
    reach = float(dist[~any_ok].max()) if (~any_ok).any() else 0.0
    return {"anchored": float(any_ok.mean()), "multi": float(other.mean()), "holed": holed, "span": span, "reach": reach,
            "max_dist": float(dist.max())}


def slice_metrics(m: trimesh.Trimesh) -> tuple[dict, Slicer]:
    s = Slicer(m)
    px, px2 = s.px, s.px ** 2
    tol = LAYER + px                                                   # what the layer below carries, about 50 deg
    prev = s.at(0.5 * LAYER)
    lab, n1 = ndi.label(prev, EIGHT)
    areas = ndi.sum(prev, lab, range(1, n1 + 1)) * px2 if n1 else np.array([])
    first = {"area_mm2": round(float(prev.sum() * px2), 1), "islands": int(n1),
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
        up = s.at((k + 4.5) * LAYER)[box]
        pr = pr_full[box]
        far = ndi.distance_transform_edt(~pr) * px > 5 * LAYER + px if pr.any() else np.ones_like(pr)
        l2, _ = ndi.label(up & far, EIGHT)
        ids = np.unique(l2[ndi.binary_dilation(reg, EIGHT, iterations=int(1.0 / px))])
        return round(float(np.isin(l2, ids[ids > 0]).sum() * px2), 1)

    for k in range(s.n):
        cur = s.at((k + 0.5) * LAYER) if k else prev
        z = round(k * LAYER, 2)
        a = float(cur.sum() * px2)
        if 2 < k < s.n - 3 and a < amin[0]:
            amin = (a, z)
        same = k > 0 and np.array_equal(cur, prev)
        if same and thin_last is not None and k % 2 == 0:
            thin += [(w_, l_, z, at_) for w_, l_, at_ in thin_last]
        if same:
            run += cur
            continue
        if k:
            new = cur & ~prev
            if new.any():
                r0, r1 = np.flatnonzero(new.any(1))[[0, -1]]
                c0, c1 = np.flatnonzero(new.any(0))[[0, -1]]
                p = 8
                r0, c0, r1, c1 = max(r0 - p, 0), max(c0 - p, 0), r1 + p + 1, c1 + p + 1
                cu, pr = cur[r0:r1, c0:c1], prev[r0:r1, c0:c1]
                held = (ndi.distance_transform_edt(~pr) * px <= tol) if pr.any() else np.zeros_like(pr)
                uns = cu & ~held
                if uns.any():
                    ul, un = ndi.label(uns, EIGHT)
                    for i, sl in enumerate(ndi.find_objects(ul), 1):
                        ar = float((ul[sl] == i).sum() * px2)
                        if ar < 0.15:
                            continue
                        gb = (slice(max(sl[0].start + r0 - 60, 0), sl[0].stop + r0 + 60), slice(max(sl[1].start + c0 - 60, 0), sl[1].stop + c0 + 60))
                        q = (slice(max(sl[0].start - 3, 0), sl[0].stop + 3), slice(max(sl[1].start - 3, 0), sl[1].stop + 3))
                        reg = ul[q] == i
                        anc = (cu & held)[q]
                        com = ndi.center_of_mass(reg)
                        e = {"z": z, "area_mm2": round(ar, 2),
                             "at_xy": s.xy((com[0] + q[0].start + r0, com[1] + q[1].start + c0))}
                        if not (ndi.binary_dilation(reg, EIGHT, iterations=2) & anc).any():
                            e["size_xy"] = [round(float(np.ptp(np.nonzero(reg)[d]) * px + px), 1) for d in (1, 0)]
                            full = np.zeros_like(cur)
                            full[r0:r1, c0:c1] = ul == i
                            e["grown_mm2"] = max(grown(prev, k, gb, full[gb]), e["area_mm2"])
                            ev["island"].append(e)
                            continue
                        c = _classify(reg, anc, px)
                        if c["max_dist"] < 0.6:                        # half a line of extra step: prints
                            continue
                        if c["max_dist"] <= LEDGE and c["span"] > BRIDGE_WARN:
                            c = {"anchored": 0.0, "reach": c["max_dist"]}
                        held_a = ar * c["anchored"]
                        if held_a >= BRIDGE_MIN_AREA:
                            ev["bridge"].append(e | {"area_mm2": round(held_a, 2), "span_mm": round(c["span"], 1),
                                                     "around_hole": c["holed"], "two_directions": c["multi"] > 0.1})
                        if ar - held_a < 0.15 or c["reach"] < 0.6:
                            continue
                        free = ar * (1 - c["anchored"])
                        e |= {"area_mm2": round(free, 2), "reach_mm": round(c["reach"], 1)}
                        e["grown_mm2"] = e["area_mm2"]
                        if c["reach"] >= CANT_FAIL_REACH and free < 4 * CANT_FAIL_AREA and c["anchored"] < 0.5:
                            full = np.zeros_like(cur)
                            full[r0:r1, c0:c1] = ul == i
                            e["grown_mm2"] = max(grown(prev, k, gb, full[gb]), e["area_mm2"])
                        ev["cantilever"].append(e)
            gone = (run > 0) & ~cur                                    # columns that end here: thin skins
            t = gone & (run * LAYER < SKIN - 1e-6)
            if t.any():
                t = ndi.binary_opening(t, iterations=max(1, int(0.4 / px)))
                if t.sum() * px2 > 4:
                    skin += float(t.sum() * px2)
                    skin_z.append(z)
            run = np.where(cur, run + 1, 0).astype(np.int16)
        thin_last = []                                                 # reused while the section does not change
        if cur.any():
            ro, co = np.flatnonzero(cur.any(1)), np.flatnonzero(cur.any(0))
            o0, o1 = ro[0], co[0]
            crop = cur[o0:ro[-1] + 1, o1:co[-1] + 1]
            c = np.pad(crop, 12)
            cd = ndi.distance_transform_edt(c) * px
            core = cd > THIN / 2
            opened = (ndi.distance_transform_edt(~core) * px <= THIN / 2 + 0.5 * px) if core.any() else np.zeros_like(c)
            res = c & ~opened
            if res.any():
                d = cd
                tl, tn = ndi.label(res, EIGHT)
                for i, sl in enumerate(ndi.find_objects(tl), 1):
                    reg = tl[sl] == i
                    ar = float(reg.sum() * px2)
                    if ar < 0.8:
                        continue
                    w = max(2 * float(d[sl][reg].max()) - px, px)
                    if ar / w >= 3.0 and w < THIN - 0.5 * px:          # a wall, not a rounded corner
                        com = ndi.center_of_mass(reg)
                        thin_last.append((round(w, 2), round(ar / w, 1), s.xy((com[0] + sl[0].start - 12 + o0, com[1] + sl[1].start - 12 + o1))))
            if k % 2 == 0:
                thin += [(w_, l_, z, at_) for w_, l_, at_ in thin_last]
        prev = cur

    def top(kind, key):
        return sorted(ev[kind], key=key)[:4]

    big = [e for e in ev["bridge"] if e["area_mm2"] >= BRIDGE_MIN_AREA]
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
        low = {z: min(t[0] for t in thin if t[2] == z) for z in lay}
        win = [max(low[y] for y in lay if z - 1e-6 <= y <= z + 0.81) for z in lay if sum(z - 1e-6 <= y <= z + 0.81 for y in lay) >= 3]
        out["thin_walls"] = {"min_mm": w[0], "min_at_z": w[2], "min_at_xy": w[3], "layers": len(lay), "z_range": [lay[0], lay[-1]],
                             "longest_mm": max(t[1] for t in thin), "min_persistent_mm": min(win, default=None)}
    else:
        out["thin_walls"] = None
    return out, s


# =============================================================================
# Interlayer stress: layers are the planes z = const of the STL
# =============================================================================
def interlayer(s: Slicer, case: dict) -> dict:
    """Worst tension across layers between z0 and z1 for a force F (N) at P (mm), both in STL axes.

    free = 'above' / 'below': which side of the plane carries the load. region = optional x0,x1,y0,y1 crop.
    Unsymmetric bending on the real section, no stress concentration. Shear is 1.5 V / A.
    """
    F, P0 = np.array(case["F"], float), np.array(case["P"], float)
    sg = 1.0 if case["free"] == "above" else -1.0
    worst = {"sigma": -math.inf}
    tau = 0.0
    for z in np.arange(case["z"][0], case["z"][1] + 1e-6, LAYER * 2):
        im = s.at(z)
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
        # sigma = N/A + a x + b y with  int(sigma y) = Mx,  int(sigma x) = -My
        a, b = np.linalg.solve([[Iyy, Ixy], [Ixy, Ixx]], [-M[1], M[0]])
        sig = sg * (F[2] / A + a * x + b * y)
        t = 1.5 * math.hypot(F[0], F[1]) / A
        tau = max(tau, t)
        if sig.max() > worst["sigma"]:
            worst = {"sigma": float(sig.max()), "z": round(float(z), 1), "area": round(A, 1)}
    if worst["sigma"] == -math.inf:
        raise ValueError(f"{case['name']}: no section in z range {case['z']}")
    if worst["sigma"] <= 1e-3:
        return {"case": case["name"], "force_n": round(float(np.linalg.norm(F)), 1), "sustained": case["sustained"],
                "sigma_z_nominal_mpa": 0.0, "note": "layers in compression", "tau_mpa": round(tau, 3)}
    sig = worst["sigma"]
    out = {"case": case["name"], "force_n": round(float(np.linalg.norm(F)), 1), "sustained": case["sustained"],
           "sigma_z_nominal_mpa": round(sig, 3), "at_z": worst["z"], "section_mm2": worst["area"], "tau_mpa": round(tau, 3),
           "fos_peak": round(STRENGTH_Z / (KT * sig), 1)}
    if case["sustained"]:
        out["fos_creep"] = round(CREEP / (KT * sig), 1)
    return out


# =============================================================================
# Manual load-direction review. sig = (volume cm3, surface cm2, x, y, z) of the reviewed geometry.
# status OK / WARN / FAIL is the hand judgement. Each case is then computed on the real section and turns OK into FAIL when
# the peak factor is under 3 or the creep factor under 1.38. Loads: 45 N per belt span, 35 N bed, 12.5 N spool.
# Case coordinates are STL axes (print orientation, centred in XY, bed at Z = 0).
# "fea" names the voxel or beam result of the same part in analysis/results/metrics.json (fea_structural.safety). Its factors
# are read at run time and obey the same limits, so a worse FEA run also turns the part into FAIL. preload = tightening load
# that relaxes: there a creep factor under 1.38 is allowed only as WARN, and only while the half-relaxed clamp and the inserts
# in service still pass.
# Last full review: Rev 3.1, all 57 STLs of the Rev 3.0 geometry.
# =============================================================================
LOAD_REVIEW: dict[str, dict] = {
    'ab_motor_mount_left': {"sig": [40.72, 152.8, 90.0, 59.5, 49.2], "status": 'OK', "fea": 'ab_mount_left',
        "reason": 'Prints plate down since Rev 3.0: the pull of belt A (90 N along Y) now lies in the layer plane; the plate-to-gusset corner carries what is left across layers'},
    'ab_motor_mount_right': {"sig": [40.1, 151.4, 90.0, 59.5, 49.2], "status": 'OK', "fea": 'ab_mount_right',
        "reason": 'Prints plate down since Rev 3.0: the pull of belt B (90 N along Y) now lies in the layer plane; the plate-to-gusset corner carries what is left across layers'},
    'bed_cable_clamp': {"sig": [3.55, 24.3, 34.0, 18.0, 9.0], "status": 'OK',
        "reason": 'Cable drag only; the cable ties close round the saddle itself',
        "cases": [
            {'name': 'cable drag 10 N', 'F': [10.0, 0.0, 0.0], 'P': [4.0, 0.0, 9.0], 'z': [0.2, 7.0], 'free': 'above', 'sustained': False},
        ]},
    'bed_corner_tab': {"sig": [0.9, 8.7, 26.0, 10.4, 4.7], "status": 'WARN',
        "reason": 'Screw load is in compression between insert and slot lip; 8 mm wide round the insert since Rev 3.0, but the lips are still only 1.3 mm. Print solid, do not overtighten',
        "cases": [
            {'name': 'bed screw 60 N', 'F': [0.0, 0.0, 60.0], 'P': [0.0, 0.0, 4.7], 'z': [0.2, 2.6], 'free': 'below', 'sustained': True},
        ]},
    'bed_cutoff_clamp': {"sig": [4.86, 27.8, 42.5, 10.0, 20.0], "status": 'WARN',
        "reason": 'The leaf bends along its layers, but it sits 6 mm under a 100 C plate, so its spring force relaxes. Print in ABS/ASA or better and check at every service that the disc still touches the plate'},
    'bed_relay_mount': {"sig": [18.58, 94.5, 58.0, 55.9, 19.0], "status": 'OK',
        "reason": 'Relay and socket weigh under 1 N and lie against the plate; the screws press its layers together. If the tab screw works loose, a 10 N tug on the socket wires turns the relay against one rail, across layers',
        "cases": [
            {'name': 'relay turned against one rail, 20 N at mid height', 'F': [0.0, 20.0, 0.0], 'P': [3.5, 25.5, 12.0], 'z': [5.4, 11.8], 'free': 'above', 'sustained': False,
             'region': (-12.0, 19.0, 22.0, 33.0)},
        ]},
    'bed_spine_gusset': {"sig": [14.81, 66.1, 66.0, 59.5, 6.0], "status": 'OK',
        "reason": 'Flat plate, bending in the layer plane'},
    'bed_yoke_cap': {"sig": [10.59, 52.1, 45.0, 30.4, 12.9], "status": 'WARN', "fea": 'bed_yoke_cap', "preload": True,
        "reason": 'Two-piece V-block clamp: the four M3x20 screws press the seat onto the bearing. The creep factor at full preload is under 1.38 (tightening to 0.2 N.m), so the clamp relaxes over time; the joint still holds the bed several times over at half preload. Never tighten past 0.2 N.m'},
    'bed_yoke_front': {"sig": [54.06, 163.4, 47.0, 65.2, 67.0], "status": 'WARN', "fea": 'bed_yoke_front', "preload": True,
        "reason": 'Two-piece V-block clamp: the four M3x20 screws press the seat onto the bearing. The creep factor at full preload is under 1.38 (tightening to 0.2 N.m), so the clamp relaxes over time; the joint still holds the bed several times over at half preload. Never tighten past 0.2 N.m',
        "cases": [
            {'name': 'bed weight, half of 35 N at one station', 'F': [17.5, 0.0, 0.0], 'P': [-11.0, -4.6, 55.0], 'z': [21, 41], 'free': 'above', 'sustained': True},
        ]},
    'bed_yoke_front_mirrored': {"sig": [54.06, 163.4, 47.0, 65.2, 67.0], "status": 'WARN', "fea": 'bed_yoke_front', "preload": True,
        "reason": 'Two-piece V-block clamp: the four M3x20 screws press the seat onto the bearing. The creep factor at full preload is under 1.38 (tightening to 0.2 N.m), so the clamp relaxes over time; the joint still holds the bed several times over at half preload. Never tighten past 0.2 N.m',
        "cases": [
            {'name': 'bed weight, half of 35 N at one station', 'F': [-17.5, 0.0, 0.0], 'P': [11.0, -4.6, 55.0], 'z': [21, 41], 'free': 'above', 'sustained': True},
        ]},
    'bed_yoke_rear': {"sig": [121.23, 325.6, 77.9, 54.0, 122.0], "status": 'WARN', "fea": 'bed_yoke_front', "preload": True,
        "reason": 'Two-piece V-block clamp: the four M3x20 screws press the seat onto the bearing. The creep factor at full preload is under 1.38 (tightening to 0.2 N.m), so the clamp relaxes over time; the joint still holds the bed several times over at half preload. Never tighten past 0.2 N.m. Same seat as the front yoke, whose FEA factor is used (the rear one is 3 % better, analysis/printed_parts.py)',
        "cases": [
            {'name': 'bed weight, half of 35 N at one station', 'F': [0.0, -17.5, 0.0], 'P': [17.0, 17.5, 78.0], 'z': [21, 69], 'free': 'above', 'sustained': True},
        ]},
    'cal_gauge_fits': {"sig": [12.81, 79.5, 79.0, 32.0, 9.0], "status": 'OK',
        "reason": 'Workshop aid: fit gauge, unloaded'},
    'corner_bracket_lower': {"sig": [76.6, 271.6, 87.0, 87.0, 95.0], "status": 'OK',
        "reason": 'Racking bends the column leg across layers at low stress',
        "cases": [
            {'name': 'frame racking 10 N at mid column', 'F': [10.0, 0.0, 0.0], 'P': [-26.5, -26.5, 220.0], 'z': [21, 94], 'free': 'above', 'sustained': False},
        ]},
    'corner_bracket_upper': {"sig": [84.05, 280.2, 87.0, 87.0, 95.0], "status": 'OK',
        "reason": 'Racking bends the column leg across layers at low stress',
        "cases": [
            {'name': 'frame racking 10 N at mid column', 'F': [10.0, 0.0, 0.0], 'P': [-26.5, 26.5, 220.0], 'z': [21, 94], 'free': 'above', 'sustained': False},
        ]},
    'corner_fascia': {"sig": [66.29, 295.1, 27.0, 27.0, 249.4], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'corner_fascia_accent': {"sig": [1.76, 27.9, 225.0, 4.7, 1.7], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'crossmember_cleat_left': {"sig": [6.57, 33.3, 23.5, 32.0, 19.5], "status": 'OK',
        "reason": 'Upright flange bends across layers, light load',
        "cases": [
            {'name': '20 N on upright flange', 'F': [-0.0, 20.0, 0.0], 'P': [-2.25, -9.0, 18.0], 'z': [6.4, 15], 'free': 'above', 'sustained': False},
        ]},
    'crossmember_cleat_right': {"sig": [6.57, 33.3, 23.5, 32.0, 19.5], "status": 'OK',
        "reason": 'Upright flange bends across layers, light load',
        "cases": [
            {'name': '20 N on upright flange', 'F': [0.0, 20.0, 0.0], 'P': [2.25, -9.0, 18.0], 'z': [6.4, 15], 'free': 'above', 'sustained': False},
        ]},
    'electronics_tray': {"sig": [99.66, 432.2, 211.5, 145.0, 20.0], "status": 'OK',
        "reason": 'PSU 7.5 N bends the deck in the layer plane'},
    'electronics_tray_mcu': {"sig": [15.97, 189.7, 115.0, 75.0, 5.0], "status": 'OK',
        "reason": 'Under 1 N'},
    'foot_tpu': {"sig": [23.93, 68.3, 50.0, 50.0, 15.0], "status": 'OK',
        "reason": 'Compression'},
    'front_bezel_accent': {"sig": [1.37, 25.2, 283.6, 2.9, 1.7], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'front_idler_mount_left': {"sig": [47.68, 152.5, 96.0, 35.4, 34.0], "status": 'OK', "fea": 'idler_ear',
        "reason": 'Prints top down since Rev 3.0: both belt pulls lie in the layer plane; the inboard ear carries the bending across layers. Print solid'},
    'front_idler_mount_right': {"sig": [47.68, 152.5, 96.0, 35.4, 34.0], "status": 'OK', "fea": 'idler_ear',
        "reason": 'Prints top down since Rev 3.0: both belt pulls lie in the layer plane; the inboard ear carries the bending across layers. Print solid'},
    'front_logo_badge': {"sig": [0.67, 13.4, 52.0, 15.9, 1.6], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'front_tensioner_block': {"sig": [10.36, 49.1, 39.0, 22.4, 29.5], "status": 'WARN', "fea": 'tensioner_block',
        "reason": 'M5 nut now bears on a 4 mm wall and the 90 N belt pull lies in the layer plane, but it is only strong enough printed SOLID and with the idler shaft clamped tight: creep factor 1.17 at 40 % infill and 0.77 with a loose shaft (needs 1.38)'},
    'front_tensioner_block_right': {"sig": [10.36, 49.1, 39.0, 22.4, 29.5], "status": 'WARN', "fea": 'tensioner_block',
        "reason": 'M5 nut now bears on a 4 mm wall and the 90 N belt pull lies in the layer plane, but it is only strong enough printed SOLID and with the idler shaft clamped tight: creep factor 1.17 at 40 % infill and 0.77 with a loose shaft (needs 1.38)'},
    'front_top_bezel': {"sig": [67.73, 305.3, 299.0, 56.0, 16.0], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'iec_inlet_cover': {"sig": [25.48, 202.1, 74.0, 56.7, 23.0], "status": 'OK',
        "reason": 'Protective cover, unloaded'},
    'iec_inlet_mount': {"sig": [40.48, 241.5, 74.0, 57.0, 36.0], "status": 'OK',
        "reason": 'Pulling the mains plug loads the panel root across layers, low stress',
        "cases": [
            {'name': 'plug pulled out, 40 N', 'F': [0.0, 0.0, -40.0], 'P': [0.0, -0.5, 0.0], 'z': [4.4, 26], 'free': 'below', 'sustained': False},
        ]},
    'klicky_dock': {"sig": [22.25, 95.1, 44.0, 31.6, 70.5], "status": 'OK',
        "reason": '64 mm arm with two ribs bends across layers during probe pick-up; adequate',
        "cases": [
            {'name': 'probe pick-up 20 N', 'F': [0.0, -20.0, 0.0], 'P': [0.0, 8.7, 64.0], 'z': [5.4, 52], 'free': 'above', 'sustained': False},
        ]},
    'klicky_probe_body': {"sig": [1.77, 17.1, 31.2, 11.4, 9.6], "status": 'OK',
        "reason": 'Magnet pull only'},
    'klicky_toolhead_mount': {"sig": [2.1, 20.0, 33.0, 20.6, 3.8], "status": 'OK',
        "reason": 'Magnet pull only'},
    'mcu_fan_bracket': {"sig": [7.38, 68.0, 114.2, 13.5, 34.4], "status": 'OK',
        "reason": 'Under 1 N, bridge bends in the layer plane'},
    'mgn12_2020_centering_jig': {"sig": [13.19, 81.3, 25.0, 26.4, 50.0], "status": 'OK',
        "reason": 'Workshop aid: hand pressure only, ribs squeezed in the layer plane'},
    'mosfet_mount': {"sig": [30.33, 159.4, 108.0, 57.0, 11.0], "status": 'OK',
        "reason": 'Module under 1 N; screws press the standoff layers together, wires are tied beside the terminals'},
    'nut_float_ring': {"sig": [0.57, 8.7, 23.0, 23.0, 2.0], "status": 'OK',
        "reason": 'Compression between nut flange and yoke'},
    'psu_terminal_cover': {"sig": [54.89, 373.7, 33.0, 118.0, 51.2], "status": 'OK',
        "reason": 'Protective cover, unloaded'},
    'ptfe_guide_bracket': {"sig": [17.75, 87.2, 65.5, 90.0, 26.0], "status": 'OK',
        "reason": 'Bowden pull bends the arm in the layer plane'},
    'spool_holder_bambu': {"sig": [280.47, 685.7, 161.0, 226.5, 123.0], "status": 'OK',
        "reason": 'Arm and leg carry the spool in the layer plane; the mandrel bends across layers, but the 38/26 mm tube keeps stress very low',
        "cases": [
            {'name': 'full spool 12.5 N at mid mandrel', 'F': [12.5, 0.0, 0.0], 'P': [-23.5, -8.25, 76.5], 'z': [18.4, 75], 'free': 'above', 'sustained': True},
            {'name': 'snag 25 N at mandrel end', 'F': [25.0, 0.0, 0.0], 'P': [-23.5, -8.25, 114.5], 'z': [18.4, 75], 'free': 'above', 'sustained': False},
        ]},
    'toolhead_backplate': {"sig": [35.52, 187.7, 58.0, 46.2, 58.3], "status": 'OK',
        "reason": 'Belt clamps load in the layer plane, and so does the umbilical on its tie post; louvred waist carries extruder inertia across layers',
        "cases": [
            {'name': 'extruder inertia 9 N at Z 515', 'F': [6.4, -6.4, 0.0], 'P': [0.0, -1.4, -20.7], 'z': [1, 30.6], 'free': 'below', 'sustained': False},
        ]},
    'toolhead_cowl_inlay': {"sig": [0.1, 3.4, 53.0, 5.8, 0.8], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'toolhead_extruder_body': {"sig": [26.03, 126.0, 51.6, 34.3, 36.2], "status": 'OK',
        "reason": 'Filament push acts in the layer plane. The body prints on its right side, so the pinch force between the lever and the drive-gear pin pulls across layers (60 N assumed, above any setting of the tension spring)',
        "cases": [
            {'name': 'pinch reaction 60 N at gear height', 'F': [0.0, 0.0, 60.0], 'P': [-7.1, -1.75, 25.0], 'z': [10.0, 24.0], 'free': 'above', 'sustained': True},
        ]},
    'toolhead_front_cowl': {"sig": [12.62, 161.6, 64.0, 90.3, 33.0], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'toolhead_motor_plate': {"sig": [6.77, 46.3, 43.1, 50.9, 11.1], "status": 'OK',
        "reason": 'Motor torque acts in the layer plane. The post holds the rear end of the drive-gear pin and bends across layers under its share of the 60 N pinch force',
        "cases": [
            {'name': 'pin load 40 N on the post', 'F': [40.0, 0.0, 0.0], 'P': [8.2, -7.5, 9.5], 'z': [3.8, 9.4], 'free': 'above', 'sustained': True},
        ]},
    'toolhead_part_duct': {"sig": [8.27, 111.8, 63.9, 26.7, 48.0], "status": 'OK',
        "reason": 'cosmetic or unloaded'},
    'toolhead_tension_lever': {"sig": [2.84, 24.9, 34.2, 15.4, 12.7], "status": 'OK',
        "reason": 'Pinch force bends the lever along its layers; the idler pin pushes against solid material behind its bore. The ears beside the gear, 2.3 and 3.5 mm, are the weak side'},
    'umbilical_mast_clamp': {"sig": [19.69, 84.9, 105.0, 22.0, 50.0], "status": 'OK',
        "reason": 'One profile along X: cable pull bends the mast in the layer plane'},
    'xy_joint_left': {"sig": [58.1, 192.4, 90.0, 76.0, 27.0], "status": 'OK', "fea": 'xy_joint',
        "reason": 'Belt pull is in the layer plane; the columns down to the bolted plate see small interlayer bending. FEA factor is for the beam section of the joint body',
        "cases": [
            {'name': 'idler shafts, plate share through the columns', 'F': [45.0, 23.0, 0.0], 'P': [10.0, 20.0, 27.0], 'z': [7.6, 26.4], 'free': 'above', 'sustained': True},
            {'name': 'X bumper hit, 60 N', 'F': [-60.0, 0.0, 0.0], 'P': [17.1, -2.0, 18.0], 'z': [7.6, 26.4], 'free': 'above', 'sustained': False},
        ]},
    'xy_joint_plate_left': {"sig": [19.7, 78.6, 64.0, 62.0, 10.6], "status": 'OK',
        "reason": 'Flat plate, belt pull in the layer plane; its screws clamp the layers together'},
    'xy_joint_plate_right': {"sig": [19.7, 78.6, 64.0, 62.0, 10.6], "status": 'OK',
        "reason": 'Flat plate, belt pull in the layer plane; its screws clamp the layers together'},
    'xy_joint_right': {"sig": [58.05, 189.7, 90.0, 76.0, 27.0], "status": 'OK', "fea": 'xy_joint',
        "reason": 'Belt pull is in the layer plane; the columns down to the bolted plate see small interlayer bending. FEA factor is for the beam section of the joint body',
        "cases": [
            {'name': 'idler shafts, plate share through the columns', 'F': [-45.0, 23.0, 0.0], 'P': [-10.0, 20.0, 27.0], 'z': [7.6, 26.4], 'free': 'above', 'sustained': True},
            {'name': 'X bumper hit, 60 N', 'F': [60.0, 0.0, 0.0], 'P': [-17.1, -2.0, 18.0], 'z': [7.6, 26.4], 'free': 'above', 'sustained': False},
        ]},
    'z_lower_mount_fl': {"sig": [54.8, 172.9, 65.0, 74.0, 30.7], "status": 'OK',
        "reason": 'Bed load presses the layers together; rod clamp hoop load is in the layer plane'},
    'z_lower_mount_fr': {"sig": [54.8, 172.9, 65.0, 74.0, 30.7], "status": 'OK',
        "reason": 'Bed load presses the layers together; rod clamp hoop load is in the layer plane'},
    'z_lower_mount_rear': {"sig": [68.03, 224.0, 73.0, 96.0, 30.7], "status": 'OK',
        "reason": 'Bed load presses the layers together; rod clamp hoop load is in the layer plane'},
    'z_motor_mount': {"sig": [31.66, 153.1, 100.0, 102.0, 15.0], "status": 'OK',
        "reason": 'Z belt pull is in the layer plane'},
    'z_upper_clamp_front': {"sig": [25.98, 86.3, 65.0, 50.0, 12.0], "status": 'OK',
        "reason": 'Rod clamp hoop load is in the layer plane'},
    'z_upper_clamp_rear': {"sig": [32.76, 120.1, 52.0, 98.0, 12.0], "status": 'OK',
        "reason": 'Rod clamp hoop load is in the layer plane'},
}


def fea_result(rv: dict, safety: dict | None, yoke: dict | None) -> dict:
    """FEA factors for one review row, with the verdict FAIL / WARN / OK. No result in the file = FAIL, never a silent pass."""
    s = (safety or {}).get(rv["fea"])
    if not s or "fos_creep" not in s:
        return {"key": rv["fea"], "status": "FAIL", "note": "no such result in analysis/results/metrics.json"}
    peak = min(v for k, v in s.items() if k.startswith("fos_peak"))
    out = {"key": rv["fea"], "fos_creep": round(s["fos_creep"], 2), "fos_peak": round(peak, 2), "status": "OK"}
    if s.get("build_axis"):
        out["build_axis"] = s["build_axis"]
    if peak < FOS_PEAK_REQ:
        out["status"] = "FAIL"
    if s["fos_creep"] < FOS_CREEP_REQ:
        out["status"] = "FAIL"
        if rv.get("preload") and yoke:
            out["fos_clamp_half_relaxed"] = round(yoke["fos_clamp_half_relaxed"], 2)
            out["fos_insert_creep_service"] = round(yoke["fos_insert_creep_service"], 2)
            if peak >= FOS_PEAK_REQ and out["fos_clamp_half_relaxed"] >= FOS_PEAK_REQ and out["fos_insert_creep_service"] >= FOS_CREEP_REQ:
                out["status"] = "WARN"
    return out


def signature(m: trimesh.Trimesh) -> list[float]:
    return [round(m.volume / 1e3, 2), round(m.area / 100, 1)] + [round(float(x), 1) for x in m.extents]


def same_signature(a, b) -> bool:
    return len(a) == len(b) and all(abs(x - y) <= max(0.06, 0.002 * abs(y)) for x, y in zip(a, b))


# =============================================================================
# Verdict
# =============================================================================
def grade(r: dict) -> tuple[str, list[str], list[str]]:
    fail, warn = [], []
    s, f = r["slices"], r["bed_fit"]
    if not r["watertight"]:
        fail.append("mesh is not watertight")
    if r["bodies"] != 1:
        fail.append(f"{r['bodies']} separate bodies")
    if f["fit"] == "none":
        fail.append(f"does not fit the {BED:.0f} mm bed")
    elif f["fit"] == "diagonal":
        warn.append(f"fits only diagonally, {f['margin_per_side_mm']} mm margin per side" + ("" if f["brim_fits"] else ", no room for a 5 mm brim"))
    isl = [e for e in s["islands"]["worst"] if e["grown_mm2"] >= ISLAND_FAIL]
    if isl:
        fail.append("starts in mid-air: " + ", ".join(f"{e['area_mm2']:g} mm2 at Z {e['z']:g}" for e in isl[:3]))
    for e in s["cantilevers"]["worst"]:
        t = f"cantilever {e['reach_mm']} mm reach, {e['grown_mm2']:g} mm2 at Z {e['z']:g}"
        if e["reach_mm"] >= CANT_FAIL_REACH and e["grown_mm2"] >= CANT_FAIL_AREA:
            fail.append(t)
        elif e["reach_mm"] >= CANT_WARN_REACH and e["grown_mm2"] >= CANT_WARN_AREA:
            warn.append(t)
    curved = [p for p in r["overhang"]["largest"] if p["area_mm2"] - p["flat_area_mm2"] >= PATCH_WARN]
    if curved:                                                         # flat ones are already judged as bridge / cantilever
        p = curved[0]
        warn.append(f"curved roof {p['area_mm2']:g} mm2 at Z {p['z_min']:g}-{p['z_max']:g}")
    if s["bridges"]["worst"]:
        e = s["bridges"]["worst"][0]
        t = f"bridge {e['span_mm']} mm, {e['area_mm2']:g} mm2 at Z {e['z']:g}"
        if e["span_mm"] > BRIDGE_FAIL:
            fail.append(t)
        elif e["span_mm"] > BRIDGE_WARN:
            warn.append(t)
        n = s["bridges"]["awkward"]
        if n["count"]:
            warn.append(f"{n['count']} bridges around a hole or needing two directions, {n['total_mm2']:g} mm2")
    c = r["contact"]
    if c["ratio"] < CONTACT_WARN:
        warn.append(f"bed contact {c['area_mm2']} mm2 is only {c['ratio']:.0%} of the footprint")
    if c["slenderness"] > SLENDER_WARN:
        warn.append(f"slender: height is {c['slenderness']}x the narrowest base width")
    t = s["thin_walls"]
    if t and t["min_persistent_mm"] and t["min_persistent_mm"] < THIN_HARD:
        warn.append(f"wall {t['min_persistent_mm']} mm: under two perimeters")
    if s["thin_skin"]["area_mm2"] >= SKIN_WARN:
        warn.append(f"skin thinner than {SKIN} mm over {s['thin_skin']['area_mm2']:g} mm2")
    lv = r["load_review"]
    if lv["status"] == "FAIL":
        fail.append("strength: " + lv["reason"])
    elif lv["status"] == "WARN":
        warn.append("strength: " + lv["reason"])
    elif lv["status"] in ("STALE", "MISSING"):
        warn.append(f"load-direction review {lv['status']}: review this geometry by hand")
    return ("FAIL" if fail else "WARN" if warn else "PASS"), fail, warn


def load_fea() -> tuple[dict | None, dict | None]:
    try:
        f = json.loads(METRICS.read_text(encoding="utf-8"))["fea_structural"]
        return f["safety"], f["printed_solids"]["yoke_joint"]
    except (OSError, KeyError, ValueError):
        return None, None


def check(path: Path) -> dict:
    m = trimesh.load(path, force="mesh")
    m.apply_translation([0, 0, -m.bounds[0][2]])
    nz, zmax, zmin = m.face_normals[:, 2], m.triangles[:, :, 2].max(1), m.triangles[:, :, 2].min(1)
    contact = float(m.area_faces[(zmax <= CONTACT_Z) & (nz < -0.5)].sum())
    foot = float(m.extents[0] * m.extents[1])
    over = (nz < -COS45 - COS_TOL) & (m.triangles_center[:, 2] > OVERHANG_Z) & (zmin > CONTACT_Z)
    pat = facet_patches(m, over)
    sl, s = slice_metrics(m)
    sig = signature(m)
    r = {"stl": path.name, "signature": sig, "watertight": bool(m.is_watertight), "bodies": int(m.body_count),
         "volume_cm3": round(m.volume / 1e3, 2), "bed_fit": bed_fit(m),
         "contact": {"area_mm2": round(contact, 1), "footprint_mm2": round(foot, 1), "ratio": round(contact / foot, 3),
                     "slenderness": round(float(m.extents[2]) / max(sl["first_layer"].get("hull_min_width_mm", 0.1), 0.1), 2)},
         "overhang": {"total_mm2": round(sum(p["area_mm2"] for p in pat), 1), "patches": len(pat),
                      "flat_90deg_mm2": round(sum(p["flat_area_mm2"] for p in pat), 1), "largest": pat[:4]},
         "slices": sl}
    rv = LOAD_REVIEW.get(path.stem)
    if rv is None:
        r["load_review"] = {"status": "MISSING", "reason": ""}
    elif not same_signature(rv["sig"], sig):
        r["load_review"] = {"status": "STALE", "reason": rv["reason"], "reviewed_signature": rv["sig"]}
    else:
        r["load_review"] = {k: v for k, v in rv.items() if k not in ("sig", "cases")}
        r["load_review"]["cases"] = [interlayer(s, c) for c in rv.get("cases", [])]
        for c in r["load_review"]["cases"]:                            # numbers can only make the judgement worse
            if c.get("fos_peak", 99) < FOS_PEAK_REQ or c.get("fos_creep", 99) < FOS_CREEP_REQ:
                r["load_review"]["status"] = "FAIL"
                r["load_review"]["reason"] += f" [{c['case']}: {c['sigma_z_nominal_mpa']} MPa nominal]"
        if "fea" in rv:
            q = r["load_review"]["fea"] = fea_result(rv, *load_fea())
            if RANK[q["status"]] > RANK[r["load_review"]["status"]]:
                r["load_review"]["status"] = q["status"]
            if q["status"] != "OK" or r["load_review"]["status"] != "OK":
                r["load_review"]["reason"] += f" [FEA {q['key']}: creep {q.get('fos_creep')}, peak {q.get('fos_peak')}]"
    r["verdict"], r["fail"], r["warn"] = grade(r)
    return r


def md_table(parts: list[dict]) -> str:
    """Markdown results table, so the report and the JSON cannot disagree."""
    out = ["| STL | Fit | Contact mm² (ratio) | Overhang mm² total / largest patch @ Z | Worst unsupported feature | Min wall mm | Verdict |",
           "|---|---|---:|---:|---|---:|---|"]
    for r in parts:
        s, c, o = r["slices"], r["contact"], r["overhang"]
        p = o["largest"][0] if o["largest"] else None
        w = []
        for e in s["islands"]["worst"][:1]:
            w.append(f"mid-air start, {e['area_mm2']:.1f} mm² @ Z {e['z']:g} (x{s['islands']['count']})")
        for e in s["cantilevers"]["worst"][:1]:
            if e["reach_mm"] >= CANT_WARN_REACH and e["grown_mm2"] >= CANT_WARN_AREA:
                w.append(f"cantilever {e['reach_mm']} mm, {e['grown_mm2']:.0f} mm² @ Z {e['z']:g}")
        if s["bridges"]["worst"] and not (w and len(w) > 1):
            e = s["bridges"]["worst"][0]
            w.append(f"bridge {e['span_mm']} mm @ Z {e['z']:g}")
        t = (s["thin_walls"] or {}).get("min_persistent_mm")
        out.append(f"| `{r['stl'][:-4]}` | {r['bed_fit']['fit']} | {c['area_mm2']:.0f} ({c['ratio']:.0%}) | "
                   + (f"{o['total_mm2']:.0f} / {p['area_mm2']:.0f} @ {p['z_min']:g}" if p else "0")
                   + f" | {'; '.join(w) or 'none'} | {t if t else '≥ 1.6'} | **{r['verdict']}** |")
    return "\n".join(out)


FACES = {"as exported": None, "top down": ((1, 0, 0), 180), "+X down": ((0, 1, 0), 90), "-X down": ((0, 1, 0), -90),
         "+Y down": ((1, 0, 0), -90), "-Y down": ((1, 0, 0), 90)}                      # axes of the STL as exported


def orient_one(job: tuple) -> dict:
    path, face = job
    m = trimesh.load(path, force="mesh")
    if FACES[face]:
        ax, a = FACES[face]
        m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(a), ax))
        m.vertices = np.round(m.vertices, 5)
    m.apply_translation([0, 0, -m.bounds[0][2]])
    s, _ = slice_metrics(m)
    can = [e for e in s["cantilevers"]["worst"] if e["reach_mm"] >= CANT_FAIL_REACH]
    return {"stl": path.stem, "face": face, "first_layer_mm2": s["first_layer"]["area_mm2"], "islands_mm2": s["islands"]["total_mm2"],
            "cantilever_mm2": round(sum(e["area_mm2"] for e in can), 1), "max_reach": max((e["reach_mm"] for e in can), default=0.0),
            "max_bridge": s["bridges"]["max_span_mm"]}


def selftest() -> int:
    """Shapes with known answers. Boxes touch but do not overlap, so the even-odd fill stays valid."""
    def bx(x0, x1, y0, y1, z0, z1):
        b = trimesh.creation.box((x1 - x0, y1 - y0, z1 - z0))
        return b.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))

    def met(*b):
        return slice_metrics(trimesh.util.concatenate(b))

    ok = True

    def expect(name, got, want, tol):
        nonlocal ok
        good = abs(got - want) <= tol
        ok &= good
        print(f"{'ok  ' if good else 'BAD '} {name}: {got:g} (expected {want:g} +/- {tol:g})")

    m, _ = met(bx(0, 5, 0, 10, 0, 10), bx(25, 30, 0, 10, 0, 10), bx(0, 30, 0, 10, 10, 13))
    expect("bridge span", m["bridges"]["max_span_mm"], 20, 0.8)
    expect("bridge has no cantilever", m["cantilevers"]["count"], 0, 0)
    m, _ = met(bx(0, 10, 0, 10, 0, 10), bx(0, 18, 0, 10, 10, 13))
    expect("cantilever reach", m["cantilevers"]["worst"][0]["reach_mm"], 8, 0.4)
    expect("cantilever area", m["cantilevers"]["worst"][0]["area_mm2"], 80, 4)
    ring = trimesh.creation.annulus(r_min=2.7, r_max=4.6, height=3, sections=96).apply_translation((0, 0, 4.5))
    m, _ = met(trimesh.creation.annulus(r_min=4.6, r_max=9, height=6, sections=96).apply_translation((0, 0, 3)), ring)
    expect("counterbore roof is a bridge around a hole", m["bridges"]["awkward"]["count"], 1, 0)
    expect("counterbore roof is not a cantilever", m["cantilevers"]["count"], 0, 0)
    m, _ = met(bx(0, 50, 0, 2, 0, 8), bx(0, 50, 10, 12, 0, 8), bx(0, 2, 2, 10, 0, 8), bx(48, 50, 2, 10, 0, 8), bx(0, 50, 0, 12, 8, 10))
    expect("long box roof bridges the short way", m["bridges"]["max_span_mm"], 8, 0.8)
    m, _ = met(bx(0, 10, 0, 10, 0, 10), bx(20, 24, 0, 5, 4, 10))
    expect("island area", m["islands"]["worst"][0]["area_mm2"], 20, 1)
    m, _ = slice_metrics(trimesh.creation.cone(radius=10, height=12))
    expect("upright cone, nothing unsupported", m["islands"]["count"] + m["cantilevers"]["count"], 0, 0)
    m, _ = met(bx(0, 20, 0, 1.0, 0, 6), bx(0, 20, 1.0, 1.001, 0, 0.01))
    expect("thin wall", m["thin_walls"]["min_persistent_mm"], 1.0, 0.15)
    m, s = met(bx(-5, 5, -5, 5, 0, 60))
    r = interlayer(s, {"name": "t", "F": [10, 0, 0], "P": [0, 0, 55], "z": [5, 50], "free": "above", "sustained": True})
    expect("bending stress 10 N x 50 mm on 10 x 10", r["sigma_z_nominal_mpa"], 3.0, 0.1)
    r = interlayer(s, {"name": "t", "F": [0, 0, 100], "P": [0, 0, 55], "z": [5, 50], "free": "above", "sustained": True})
    expect("pull 100 N on 10 x 10", r["sigma_z_nominal_mpa"], 1.0, 0.05)
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stl-dir", type=Path, default=STL_DIR)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--only", default="")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--table", action="store_true", help="print the Markdown results table from the existing JSON")
    ap.add_argument("--orient", action="store_true", help="compare all six faces down (use with --only)")
    ap.add_argument("--selftest", action="store_true", help="check the slicer against shapes with known answers")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.orient:
        jobs = [(f, k) for f in sorted(a.stl_dir.glob("*.stl")) if a.only in f.stem for k in FACES]
        with ProcessPoolExecutor(max_workers=max(1, min(8, (os.cpu_count() or 2) - 1))) as pool:
            for r in pool.map(orient_one, jobs):
                print(f"{r['stl']:28} {r['face']:12} first layer {r['first_layer_mm2']:7.0f}  mid-air {r['islands_mm2']:6.1f}  "
                      f"cantilever > {CANT_FAIL_REACH:g} mm: {r['cantilever_mm2']:6.1f} (reach {r['max_reach']:4.1f})  bridge {r['max_bridge']:5.1f}", flush=True)
        return 0
    if a.table:
        sys.stdout.reconfigure(encoding="utf-8")
        print(md_table(json.loads(a.out.read_text(encoding="utf-8"))["parts"]))
        return 0
    files = sorted(f for f in a.stl_dir.glob("*.stl") if a.only in f.stem)
    if not files:
        print(f"no STL files in {a.stl_dir}")
        return 2
    res = []
    pool = ProcessPoolExecutor(max_workers=max(1, min(8, (os.cpu_count() or 2) - 1)))
    for f, r in zip(files, pool.map(check, files)):
        res.append(r)
        s = r["slices"]
        print(f"{r['verdict']:4} {f.stem:28} contact {r['contact']['area_mm2']:7.0f} ({r['contact']['ratio']:4.0%})  "
              f"overhang {r['overhang']['total_mm2']:7.1f}  max patch {(r['overhang']['largest'] or [{'area_mm2': 0}])[0]['area_mm2']:7.1f}  "
              f"islands {s['islands']['total_mm2']:6.1f}  bridge {s['bridges']['max_span_mm']:5.1f}  "
              f"thin {(s['thin_walls'] or {}).get('min_persistent_mm')}", flush=True)
        for t in r["fail"]:
            print("       FAIL", t)
        for t in r["warn"]:
            print("       warn", t)
    n = {v: sum(r["verdict"] == v for r in res) for v in ("PASS", "WARN", "FAIL")}
    rv = {k: sum(r["load_review"]["status"] == k for r in res) for k in ("STALE", "MISSING")}
    print(f"\n{len(res)} STLs: {n['PASS']} PASS, {n['WARN']} WARN, {n['FAIL']} FAIL; load review {rv['STALE']} STALE, {rv['MISSING']} MISSING")
    if not a.only:
        a.out.write_text(json.dumps({
            "summary": {"count": len(res), **n, "load_review": rv},
            "limits": {"bed_mm": BED, "layer_mm": LAYER, "contact_z": CONTACT_Z, "overhang_z": OVERHANG_Z, "overhang_deg": 45,
                       "island_fail_mm2": ISLAND_FAIL, "cantilever_fail": [CANT_FAIL_REACH, CANT_FAIL_AREA],
                       "bridge_warn_fail_mm": [BRIDGE_WARN, BRIDGE_FAIL], "strength_z_mpa": STRENGTH_Z, "creep_mpa": CREEP, "kt": KT,
                       "fos_required_peak_creep": [FOS_PEAK_REQ, FOS_CREEP_REQ]},
            "parts": res}, indent=1), encoding="utf-8")
        print(f"wrote {a.out}")
    return 1 if a.strict and (n["FAIL"] or rv["STALE"] or rv["MISSING"]) else 0


if __name__ == "__main__":
    sys.exit(main())
