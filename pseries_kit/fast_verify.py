"""Parallel verification of parts and assemblies: makeability, insertion paths and multi-pose clashes.

    parallel_dfm_check(stl_dir)                         every STL through a process check, across CPU cores
    check_insertion_path(part, housing, axis, travel)   can this part leave (= enter) in a straight line
    check_build_sequence(steps)                         the same for every step of a build, against what is already there
    parallel_pose_clash_check(module, poses, intended)  exact solid overlap of every pair of parts in every pose

Nothing here knows what the product is. Scripts that call the parallel functions need the usual
``if __name__ == "__main__":`` guard, because Windows starts worker processes by importing the main script.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import math
import multiprocessing
import os
import re
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

_SPAWN = multiprocessing.get_context("spawn")
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np

VOL_TOL = 0.02                      # mm3: overlap below this is boolean noise, not material


def _workers(n: int | None, jobs: int) -> int:
    return max(1, min(n or os.cpu_count() or 2, jobs, 61))          # 61 = Windows limit of ProcessPoolExecutor


def _resolve(spec: str):
    mod, _, fn = spec.partition(":")
    return getattr(importlib.import_module(mod), fn)


# =============================================================================
# 1. Makeability of every part file
# =============================================================================
def _stl_cost(path: Path) -> float:
    """Rough work estimate (layers x pixels) from the bounding box, so the slowest parts start first."""
    size = path.stat().st_size
    with path.open("rb") as f:
        head = f.read(84)
        n = int.from_bytes(head[80:84], "little") if len(head) == 84 else -1
        if n <= 0 or size != 84 + 50 * n:
            return float(size)
        tri = np.frombuffer(f.read(), np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].reshape(-1, 3)
    ex, ey, ez = (float(v) for v in np.ptp(tri, axis=0))
    return ex * ey * ez * (100 if ex * ey < 7000 else 44)


def _dfm_job(checker: str, path: str, profile, review) -> dict:
    t = time.perf_counter()
    try:
        r = _resolve(checker)(path, profile, review)
    except Exception as e:                                          # an unreadable file is a failed part, never a skipped one
        r = {"stl": Path(path).name, "verdict": "FAIL", "fail": [f"check failed: {type(e).__name__}: {e}"], "warn": []}
    return r | {"check_s": round(time.perf_counter() - t, 2)}


def parallel_dfm_check(stl_dir: str | Path | Sequence[str | Path], max_workers: int | None = None, *, profile=None,
                       load_reviews: dict | None = None, out_json: str | Path | None = None, verbose: bool = False,
                       checker: str = "pseries_kit._fdm:check_stl") -> dict:
    """Check every STL (as oriented in the file) for makeability, one part per CPU core.

    stl_dir        folder with *.stl, or a list of files
    max_workers    None = all cores, or this process alone when the batch is too small to gain from starting others
    profile        machine and limits, default FdmProfile() = 256 mm cube. Named machines are in pseries_kit.profiles.
    load_reviews   {file stem: {"sig", "status", "reason", "cases"}} hand reviews of the load direction, tied to the
                   geometry by a signature. None = strength is not judged. With a dict, unreviewed parts get a warning.
    checker        "module:function" taking (path, profile, reviews): plug in another process here.

    Returns {"parts": [...], "summary": {...}, "ok": no part failed, ...}; parts are in file-name order.
    """
    t0 = time.perf_counter()
    files = sorted(Path(stl_dir).glob("*.stl")) if isinstance(stl_dir, (str, Path)) else [Path(f) for f in stl_dir]
    if not files:
        raise FileNotFoundError(f"no STL files in {stl_dir}")
    if profile is None:
        from ._fdm import FdmProfile
        profile = FdmProfile()
    cost = {f: _stl_cost(f) for f in files}
    order = sorted(files, key=lambda f: -cost[f])
    n = _workers(max_workers, len(files))
    if max_workers is None and sum(cost.values()) < 1.6e8:            # a few seconds of work: starting workers would take longer
        n = 1
    done: dict[Path, dict] = {}

    def note(f, r):
        done[f] = r
        if verbose:
            print(f"{r['verdict']:4} {f.stem:32} {r['check_s']:5.2f} s  {'; '.join(r['fail'] + r['warn'])}", flush=True)

    if checker.startswith("pseries_kit._fdm:"):
        from ._fdm import warm_up
        warm_up()
    if n == 1:
        for f in order:
            note(f, _dfm_job(checker, str(f), profile, load_reviews))
    else:
        with ProcessPoolExecutor(n, mp_context=_SPAWN) as pool:
            jobs = {pool.submit(_dfm_job, checker, str(f), profile, load_reviews): f for f in order}
            for j in as_completed(jobs):
                note(jobs[j], j.result())
    parts = [done[f] for f in files]
    count = {v: sum(r["verdict"] == v for r in parts) for v in ("PASS", "WARN", "FAIL")}
    out = {"ok": count["FAIL"] == 0, "summary": {"count": len(parts), **count}, "workers": n,
           "elapsed_s": round(time.perf_counter() - t0, 2), "part_seconds": round(sum(r["check_s"] for r in parts), 2),
           "profile": profile.as_dict() if hasattr(profile, "as_dict") else profile, "parts": parts}
    if out_json:
        Path(out_json).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


# =============================================================================
# Exact geometry helpers
# =============================================================================
def as_shape(obj):
    """cq.Workplane / cq.Shape / list of those -> one cq.Shape holding everything (a Workplane may hold several solids)."""
    import cadquery as cq
    if isinstance(obj, cq.Shape):
        return obj
    vals = [v for v in obj.vals() if isinstance(v, cq.Shape)] if isinstance(obj, cq.Workplane) else [as_shape(o) for o in obj]
    if not vals:
        raise ValueError("no shape in this object")
    return vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)


def _box(shape) -> np.ndarray:
    """Tight bounding box as [[x0, y0, z0], [x1, y1, z1]]."""
    b = shape.BoundingBox()
    return np.array([[b.xmin, b.ymin, b.zmin], [b.xmax, b.ymax, b.zmax]])


def _boxes_meet(a: np.ndarray, b: np.ndarray, tol: float = 1e-4) -> bool:
    return bool((np.minimum(a[1], b[1]) - np.maximum(a[0], b[0]) > tol).all())


@lru_cache(maxsize=256)
def _mesh(shape) -> np.ndarray:
    """Triangles (n, 3, 3) within 0.05 mm of the surface. Cached: one shape is compared with many neighbours."""
    v, f = shape.tessellate(0.05, 0.2)
    return np.array([p.toTuple() for p in v])[np.array(f)]


@lru_cache(maxsize=1024)
def _freeform(shape) -> bool:
    return any(f.geomType() in ("BSPLINE", "BEZIER", "REVOLUTION", "EXTRUSION", "OFFSET", "OTHER") for f in shape.Faces())


def _small_triangles(shape, zone: np.ndarray, edge: float = 3.0) -> np.ndarray:
    """Mesh triangles that reach into the zone, split until their boxes are small."""
    t = _mesh(shape)
    done = []
    while len(t):
        t = t[((t.max(1) > zone[0]) & (t.min(1) < zone[1])).all(1)]
        e = np.linalg.norm(t - np.roll(t, -1, axis=1), axis=2)
        big = e.max(1) > edge
        done.append(t[~big])
        t, e = t[big], e[big]
        k, r = e.argmax(1), np.arange(len(t))                       # cut the longest edge in half
        p, q, o = t[r, k], t[r, (k + 1) % 3], t[r, (k + 2) % 3]
        m = (p + q) / 2
        t = np.concatenate([np.stack([p, m, o], 1), np.stack([m, q, o], 1)])
    return np.concatenate(done) if done else np.empty((0, 3, 3))


def _surely_apart(a, b) -> bool:
    """True only if the surfaces stay apart and neither shape holds the other. Cheap, for shapes whose boolean is not.

    The meshes follow the surfaces within 0.05 mm. No box around a triangle of one may come within 0.4 mm of a box around a
    triangle of the other, so the answer True leaves a wide margin. Every doubt is answered False.
    """
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_State

    from ._rays import boxes_touch
    ba, bb = _box(a), _box(b)
    zone = np.array([np.maximum(ba[0], bb[0]) - 0.4, np.minimum(ba[1], bb[1]) + 0.4])
    ta, tb = (_small_triangles(s, zone) for s in (a, b))
    if len(ta) and len(tb) and (len(ta) * len(tb) > 4e8 or boxes_touch(ta.min(1), ta.max(1), tb.min(1), tb.max(1), 0.4)):
        return False
    for x, y in ((a, b), (b, a)):                                   # no surface contact: each solid is all inside or all outside
        for s in x.Solids():
            p = s.Vertices()[0].toTuple()
            if any(BRepClass3d_SolidClassifier(q.wrapped, gp_Pnt(*p), 1e-6).State() != TopAbs_State.TopAbs_OUT for q in y.Solids()):
                return False
    return True


def common_volume(a, b) -> float:
    """Exact volume shared by two solids, mm3. Raises if the boolean fails: a failed check must never read as 'clear'."""
    if (_freeform(a) or _freeform(b)) and _surely_apart(a, b):      # booleans with spline surfaces can take seconds
        return 0.0
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    if not op.IsDone():                                             # also false if the algorithm reported an error
        raise RuntimeError("boolean intersection failed")
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), g)
    return abs(g.Mass())


def _write_shape(shape, path: Path) -> None:
    """Save once, also when several workers save the same shape at the same moment."""
    if path.exists():
        return
    tmp = path.with_suffix(f".{os.getpid()}")
    shape.exportBin(str(tmp))
    for wait in (0.02, 0.05, 0.1, 0.3, 1.0, None):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:                                     # Windows: another process holds one of the two files
            if path.exists():                                       # complete, because replace is atomic
                return
            if wait is None:
                raise
            time.sleep(wait)


@lru_cache(maxsize=512)
def _read_shape(path: str):
    import cadquery as cq
    return cq.Shape.importBin(path)


# =============================================================================
# 2. Insertion path
# =============================================================================
def _ray_kernels():
    """Compiled on first use: only the insertion check needs them."""
    from ._rays import conflicts, ray_hits
    return ray_hits, conflicts


def _frame(axis: np.ndarray) -> np.ndarray:
    """Rotation whose third row is the axis."""
    u = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
    u /= np.linalg.norm(u)
    return np.array([u, np.cross(axis, u), axis])


def _suspects(part_solids, house_solids, axis: np.ndarray, travel: float, grid: int) -> list[tuple[float, float, float]]:
    """Travel positions where the part probably hits the housing: [(position, first contact, projected area)], largest area first.

    Rays parallel to the axis cut both parts into intervals. An interval pair collides over a known range of travel, so this
    sees every position, not only the sampled ones. It only proposes positions; the exact boolean decides.
    """
    from scipy import ndimage as ndi
    ray_hits, conflicts = _ray_kernels()
    rot = _frame(axis)
    tri = [_mesh(s) @ rot.T for s in part_solids]
    lo, hi = np.min([t.min((0, 1)) for t in tri], 0), np.max([t.max((0, 1)) for t in tri], 0)
    px = max(0.05, float(max(hi[0] - lo[0], hi[1] - lo[1])) / grid)
    nx, ny = int((hi[0] - lo[0]) / px) + 3, int((hi[1] - lo[1]) / px) + 3
    x0, y0 = lo[0] - px * 1.0137, lo[1] - px * 1.0071               # offsets avoid rays through vertices and edges
    p_int = [ray_hits(t, x0, y0, px, nx, ny) for t in tri]
    rows = []
    for s in house_solids:
        t = _mesh(s) @ rot.T
        near = ((t[:, :, 0].max(1) > lo[0]) & (t[:, :, 0].min(1) < hi[0]) & (t[:, :, 1].max(1) > lo[1]) & (t[:, :, 1].min(1) < hi[1]))
        if near.any():
            h = ray_hits(t[near], x0, y0, px, nx, ny)
            rows += [conflicts(*p, *h, travel, 0.02) for p in p_int]
    rows = [r for r in rows if len(r)]
    if not rows:
        return []
    rec = np.concatenate(rows)                                      # pixel, enter, leave
    pix = rec[:, 0].astype(int)
    hit = np.zeros(nx * ny, bool)
    hit[pix] = True
    hit = hit.reshape(ny, nx)
    solid = ndi.binary_opening(hit)                                 # sliding fits graze along one-pixel lines; look at real areas first
    out = []
    for mask, most in ((solid, 6), (hit & ~ndi.binary_dilation(solid, iterations=2), 3)):
        lab, n = ndi.label(mask, np.ones((3, 3)))
        size = np.bincount(lab.ravel(), minlength=n + 1)[1:]
        for g in np.argsort(-size)[:most] + 1:
            r = rec[lab.ravel()[pix] == g]
            ev = np.r_[r[:, 1], r[:, 2]]
            step = np.r_[np.ones(len(r)), -np.ones(len(r))]
            o = np.lexsort((step, ev))
            peak = int(np.argmax(np.cumsum(step[o])))
            at = float(ev[o][peak] + ev[o][min(peak + 1, len(o) - 1)]) / 2
            out.append((min(max(at, 0.0), travel), float(np.percentile(r[:, 1], 2)), float(size[g - 1] * px * px)))
    return out


def check_insertion_path(part_shape, housing_shape, axis_vec, travel_mm: float, steps: int = 12, *, tol_mm3: float = VOL_TOL,
                         grid: int = 300, full_profile: bool = False) -> dict:
    """Can the part travel `travel_mm` along `axis_vec` from its installed position without cutting through the housing?

    part_shape is in its installed position. axis_vec is the direction it comes OUT; a straight way out is also a straight
    way in. Overlap is measured exactly at steps + 1 even positions, plus at every position between them where a ray scan
    of the whole travel sees contact, so a lip thinner than one step is found as well.

    A path that is blocked somewhere stays blocked, so positions beyond the first contact are left out (overlap None) and
    max_overlap_mm3 is the largest value measured, not the largest possible. full_profile=True measures all of them.

    status: "clear"       no overlap above tol_mm3 anywhere
            "trapped"     free where installed, blocked on the way
            "interferes"  already overlaps the housing where installed (press fit, thread, or a modelling error)
    """
    t0 = time.perf_counter()
    part, house = as_shape(part_shape), as_shape(housing_shape)
    axis = np.asarray(axis_vec, float)
    if not np.linalg.norm(axis) > 0 or not travel_mm > 0 or steps < 1:
        raise ValueError("axis_vec must not be zero, travel_mm must be positive and steps at least 1")
    axis = axis / np.linalg.norm(axis)
    ps, hs = part.Solids(), house.Solids()
    if not ps or not hs:
        raise ValueError("part and housing must contain solids")
    pb, hb = [_box(s) for s in ps], [_box(s) for s in hs]
    swept = np.array([np.min([b[0] for b in pb], 0) + np.minimum(axis * travel_mm, 0), np.max([b[1] for b in pb], 0) + np.maximum(axis * travel_mm, 0)])
    near = [i for i, b in enumerate(hb) if _boxes_meet(swept, b)]

    def overlap(d: float) -> float:
        import cadquery as cq
        v = axis * d
        total = 0.0
        for s, b in zip(ps, pb):
            moved = None
            for i in near:
                if _boxes_meet(b + v, hb[i]):
                    moved = moved or s.moved(cq.Location(cq.Vector(*v)))
                    total += common_volume(moved, hs[i])
        return total

    path = {round(float(d), 4): None for d in np.linspace(0, travel_mm, steps + 1)}
    first = math.inf
    if near:
        for at, enter, _area in _suspects(ps, [hs[i] for i in near], axis, float(travel_mm), grid):
            if max(enter, 0.0) >= first:                            # already blocked earlier on the way
                continue
            v = path[round(at, 4)] = overlap(at)
            if v > tol_mm3:
                first = min(first, max(enter, 0.0))
    for d in sorted(path):
        if path[d] is None and (d == 0 or d < first or full_profile):
            path[d] = overlap(d) if near else 0.0
            if path[d] > tol_mm3:
                first = min(first, d)
    bad = [d for d in path if (path[d] or 0.0) > tol_mm3]
    if bad:
        first = min(first, min(bad))
    status = "clear" if not bad else "interferes" if path[0.0] > tol_mm3 else "trapped"
    worst = max(path, key=lambda d: path[d] or 0.0)
    return {"ok": not bad, "status": status, "axis": [round(float(v), 6) for v in axis], "travel_mm": float(travel_mm),
            "installed_overlap_mm3": round(path[0.0], 3), "max_overlap_mm3": round(path[worst], 3),
            "max_overlap_at_mm": worst if bad else None, "first_contact_mm": round(first, 2) if bad else None,
            "positions": [{"mm": d, "overlap_mm3": None if path[d] is None else round(path[d], 3)} for d in sorted(path)],
            "elapsed_s": round(time.perf_counter() - t0, 3)}


def _sequence_job(part_files: list[str], house_files: list[str], route, steps, tol) -> dict:
    """check_insertion_path along every leg of the route [(0, 0, 0), waypoints ..., start of the flight]."""
    import cadquery as cq
    try:
        parts, house = [_read_shape(f) for f in part_files], [_read_shape(f) for f in house_files]
        legs, gone = [], 0.0
        for a, b in zip(route, route[1:]):
            leg = np.subtract(b, a)
            c = check_insertion_path([p.moved(cq.Location(cq.Vector(*a))) for p in parts], house, leg, float(np.linalg.norm(leg)), steps, tol_mm3=tol)
            for key in ("max_overlap_at_mm", "first_contact_mm"):   # counted along the whole route
                c[key] = None if c[key] is None else round(c[key] + gone, 4)
            if legs and c["status"] == "interferes":                # touching at a waypoint is a blocked way, not a tight seat
                c["status"] = "trapped"
            gone += c["travel_mm"]
            legs.append(c)
            if not c["ok"]:
                break
        r = max(legs, key=lambda c: (not c["ok"], c["max_overlap_mm3"])) | {"installed_overlap_mm3": legs[0]["installed_overlap_mm3"], "travel_mm": gone}
        if len(route) > 2:
            r |= {"legs": len(route) - 1, "positions": [p | {"leg": k + 1} for k, c in enumerate(legs) for p in c["positions"]]}
    except Exception as e:
        r = {"ok": False, "status": "error", "error": f"{type(e).__name__}: {e}"}
    return r


def moves_of(step: dict) -> list[dict]:
    """The rigid motions of a step in order: its "moves", or the step itself as the only one."""
    return step["moves"] if "moves" in step else [step]


def route_of(move: dict) -> np.ndarray:
    """Offsets a part passes on its way out: installed (0, 0, 0), the "via" waypoints if any, the start of the flight."""
    return np.array([(0.0, 0.0, 0.0), *move.get("via", ()), move["insertion_vector"]], float)


def check_build_sequence(steps_manifest: Sequence[dict], steps: int = 12, max_workers: int | None = None, tol_mm3: float = VOL_TOL) -> dict:
    """Run check_insertion_path for every step of a build against everything installed before it.

    Takes the same manifest as assembly_video.render_piece_by_piece_video, so the animation and the proof share one source.
    Optional per step: "allow_overlap_mm3" for modelled threads and press fits; "path_check": False for parts that do not go
    in along a straight line (belts, cables). Those are listed as "skipped", not as passed.

    A step with "moves" is several motions, for example a bracket and then its screws from three sides. Each move has its own
    "parts" and "insertion_vector" (and may override the two options above) and is checked against everything before it, the
    earlier moves of the same step included. The step takes the worst status of its moves; one skipped move makes it "skipped".

    "via": [(x, y, z), ...] bends the way: offsets from the installed position that the part passes on its way OUT, before it
    reaches "insertion_vector", for example a spool that is lifted over a lip and then pulled off. Every leg is checked.
    """
    t0 = time.perf_counter()
    rows: list[dict] = []
    split: list[tuple[dict, list[dict]]] = []                       # (row of the step, rows of its moves)
    with tempfile.TemporaryDirectory(prefix="pseries_seq_", ignore_cleanup_errors=True) as tmp:
        placed: list[tuple[str, np.ndarray]] = []
        jobs = []
        for i, st in enumerate(steps_manifest):
            head = {"step_num": st.get("step_num", i + 1), "part_label": st["part_label"], "against": 0}
            subs = []
            for m, mv in enumerate(moves_of(st)):
                shapes = [as_shape(p[0]) for p in mv["parts"]]
                mine = []
                for k, s in enumerate(shapes):
                    f = Path(tmp) / f"{i}_{m}_{k}.bin"
                    _write_shape(s, f)
                    mine.append((str(f), _box(s)))
                route = route_of(mv)
                lengths = np.linalg.norm(np.diff(route, axis=0), axis=1)
                travel, low, high = float(lengths.sum()), route.min(0), route.max(0)
                row = {"move": mv.get("label", m + 1), "parts": len(mine), "against": 0} if "moves" in st else head
                subs.append(row)
                if mv.get("path_check", st.get("path_check", True)) is False:
                    row |= {"ok": True, "status": "skipped"}
                elif not lengths.all():
                    row |= {"ok": False, "status": "error", "error": "insertion_vector or a via leg is zero"}
                else:
                    hit = [f for f, b in placed if any(_boxes_meet(np.array([q[0] + low, q[1] + high]), b) for _, q in mine)]
                    row["against"] = len(hit)
                    if hit:
                        allow = float(mv.get("allow_overlap_mm3", st.get("allow_overlap_mm3", 0.0)))
                        jobs.append((row, ([f for f, _ in mine], hit, route.tolist(), steps, max(tol_mm3, allow))))
                    else:
                        row |= {"ok": True, "status": "clear", "travel_mm": travel}
                placed += mine
            rows.append(head)
            if "moves" in st:
                split.append((head, subs))
        n = _workers(max_workers, len(jobs) or 1)
        if n == 1:
            for row, a in jobs:
                row |= _sequence_job(*a)
        else:
            with ProcessPoolExecutor(n, mp_context=_SPAWN) as pool:
                for row, f in [(row, pool.submit(_sequence_job, *a)) for row, a in jobs]:
                    row |= f.result()
        _read_shape.cache_clear()
    for head, subs in split:                                        # a step is only as good as its worst move
        worst = next(s for s in ("error", "interferes", "trapped", "skipped", "clear") if any(r["status"] == s for r in subs))
        head |= {"ok": all(r["ok"] for r in subs), "status": worst, "against": max(r["against"] for r in subs), "moves": subs}
    count = {s: sum(r["status"] == s for r in rows) for s in ("clear", "trapped", "interferes", "skipped", "error")}
    return {"ok": all(r["ok"] for r in rows), "summary": {"steps": len(rows), **count}, "steps": rows, "workers": n,
            "elapsed_s": round(time.perf_counter() - t0, 2)}


# =============================================================================
# 3. Clash check over many poses
# =============================================================================
def _load_module(spec: str):
    """Import by dotted name or by file path. The folder of a file goes on sys.path so that it finds its neighbours."""
    p = Path(spec)
    if p.suffix != ".py":
        return importlib.import_module(spec)
    p = p.resolve()
    if p.stem in sys.modules and Path(getattr(sys.modules[p.stem], "__file__", None) or "").resolve() == p:
        return sys.modules[p.stem]
    if str(p.parent) not in sys.path:
        sys.path.insert(0, str(p.parent))
    s = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(s)
    sys.modules[p.stem] = mod
    s.loader.exec_module(mod)
    return mod


def flatten_parts(tree: Any) -> list[tuple[str, Any]]:
    """[(name, shape, ...)] or any nesting of dicts / lists of such tuples -> [(name, shape)]."""
    if isinstance(tree, dict):
        return [p for v in tree.values() for p in flatten_parts(v)]
    if isinstance(tree, tuple) and tree and isinstance(tree[0], str):
        return [(tree[0], tree[1])]
    return [p for v in tree for p in flatten_parts(v)]


def _fingerprint(shape, box: np.ndarray) -> str:
    """Geometry hash that ignores position. Two placements of one rigid part match, a part that changed shape does not."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    v = np.array([p.toTuple() for p in shape.Vertices()]).reshape(-1, 3) - box[0]
    v = np.unique(np.round(v, 4) + 0.0, axis=0)
    g, s = GProp_GProps(), GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, g)
    BRepGProp.SurfaceProperties_s(shape.wrapped, s)
    c = g.CentreOfMass()
    num = [g.Mass(), s.Mass(), c.X() - box[0][0], c.Y() - box[0][1], c.Z() - box[0][2], *(box[1] - box[0])]
    h = hashlib.sha1(v.tobytes())
    h.update(repr([f"{x:.4g}" if abs(x) < 1e-3 else f"{x:.3f}" for x in num]).encode())
    h.update(str((len(shape.Faces()), len(shape.Edges()), len(shape.Solids()))).encode())
    return h.hexdigest()[:20] if g.Mass() > 1e-9 else ""


def _scan(tag: str, parts: list, store: str, known: dict) -> dict:
    """List the pairs of one pose whose boxes overlap and save the shapes they need. known: {name: (shape, box, hash)} kept between poses."""
    errors, dat = [], []
    names = [n for n, _ in parts]
    if len(set(names)) != len(names):
        errors.append(f"part names are not unique: {sorted({n for n in names if names.count(n) > 1})[:5]}")
    for n, s in parts:
        old = known.get(n)
        if old is None or old[0] is not s:
            b = _box(s)
            old = known[n] = (s, b, _fingerprint(s, b))
        if old[2]:
            dat.append((n, *old))
        else:
            errors.append(f"{n} has no solid volume, so clashes with it cannot be seen")
    out, files = [], {}
    if dat:
        lo, hi = np.array([d[2][0] for d in dat]), np.array([d[2][1] for d in dat])

    def file(i):
        if i not in files:
            _n, s, b, fp = dat[i]
            files[i] = f"{fp}_{'_'.join(f'{x:.4f}' for x in b[0])}"
            _write_shape(s, Path(store) / f"{files[i]}.bin")
        return files[i]

    for i in range(len(dat) - 1):
        meet = (np.minimum(hi[i], hi[i + 1:]) - np.maximum(lo[i], lo[i + 1:]) > 1e-4).all(1)
        for j in (np.flatnonzero(meet) + i + 1).tolist():
            a, b = sorted((i, j), key=lambda q: (dat[q][3], *dat[q][2][0]))
            key = (dat[a][3], dat[b][3], *(round(float(x), 4) + 0.0 for x in dat[b][2][0] - dat[a][2][0]))
            out.append((dat[a][0], dat[b][0], file(a), file(b), key))
    return {"tag": tag, "parts": len(parts), "pairs": out, "errors": errors}


def _failed(tag: str) -> dict:
    return {"tag": tag, "parts": 0, "pairs": [], "errors": [traceback.format_exc(limit=6)]}


def _parts(spec: str, builder: str, pose: dict) -> list:
    return [(n, as_shape(w)) for n, w in flatten_parts(getattr(_load_module(spec), builder)(**pose))]


def _pose_job(spec: str, builder: str, tag: str, pose: dict, store: str) -> list[dict]:
    """Build one pose from scratch and scan it."""
    t = time.perf_counter()
    try:
        r = _scan(tag, _parts(spec, builder, pose), store, {})
    except Exception:
        r = _failed(tag)
    return [r | {"build_s": time.perf_counter() - t}]


def _placed_job(spec: str, builder: str, placer: str, poses: list, store: str) -> list[dict]:
    """Build the parts once, then only move them for each pose."""
    import cadquery as cq
    t = time.perf_counter()
    out, known = [], {}
    try:
        base = _parts(spec, builder, {})
        place = getattr(_load_module(spec), placer)
        names = {n for n, _ in base}
    except Exception:
        return [_failed(tag) | {"build_s": time.perf_counter() - t} for tag, _ in poses]
    for tag, pose in poses:
        try:
            where = place(**pose)
            lost = sorted(set(where) - names)
            if lost:
                raise KeyError(f"{placer} moves parts that do not exist: {lost[:5]}")
            r = _scan(tag, [(n, s if n not in where else s.moved(where[n]) if isinstance(where[n], cq.Location) else as_shape(where[n])) for n, s in base], store, known)
        except Exception:
            r = _failed(tag)
        out.append(r | {"build_s": time.perf_counter() - t})
        t = time.perf_counter()
    return out


def _pair_job(store: str, jobs: list[tuple]) -> list[tuple]:
    out = []
    for key, a, b in jobs:
        try:
            out.append((key, common_volume(_read_shape(f"{store}/{a}.bin"), _read_shape(f"{store}/{b}.bin")), ""))
        except Exception as e:
            out.append((key, 0.0, f"{type(e).__name__}: {e}"))
    return out


def parallel_pose_clash_check(pose_builder_module, pose_list: Iterable, intended_mesh_pairs: Iterable = (), max_workers: int | None = None, *,
                              builder: str = "build_pose", placer: str | None = None, tol_mm3: float = VOL_TOL, verbose: bool = False) -> dict:
    """Exact solid overlap of every pair of parts, in every pose, across CPU cores.

    pose_builder_module  module object, dotted name or path of a .py file. Its function `builder(**pose)` returns the parts:
                         (name, shape, ...) tuples in any nesting of lists and dicts, e.g. the groups of step_tree.
    pose_list            dicts of keyword arguments, or (tag, dict) pairs
    intended_mesh_pairs  (regex, regex) pairs of names that may overlap, such as meshing gears. An optional third value caps
                         the overlap in mm3; more than that is a clash again.

    placer               for rigid mechanisms, and much faster: name of a function in the same module. builder() is then called
                         once without arguments, and placer(**pose) returns {part name: cq.Location} for the parts that move. A shape
                         instead of a Location replaces the part: use that for belts and cables, which change form.

    Without a placer the poses are built in parallel. A pair of parts that sits the same way relative to each other in several poses is measured
    once. A pose that cannot be built, or a boolean that fails, is an error and makes the result not ok.
    """
    t0 = time.perf_counter()
    spec = pose_builder_module if isinstance(pose_builder_module, (str, Path)) else pose_builder_module.__file__
    spec = str(spec)
    poses = [(p[0], dict(p[1])) if isinstance(p, tuple) else (json.dumps(p, sort_keys=True, default=str), dict(p)) for p in pose_list]
    if not poses:
        raise ValueError("pose_list is empty")
    if len({t for t, _ in poses}) != len(poses):
        raise ValueError("pose tags must be unique")
    rules = [(re.compile(r[0]), re.compile(r[1]), float(r[2]) if len(r) > 2 else math.inf) for r in intended_mesh_pairs]

    def allowed(a: str, b: str) -> float:
        return max((cap for p, q, cap in rules if (p.search(a) and q.search(b)) or (p.search(b) and q.search(a))), default=0.0)

    n = max(1, min(max_workers or os.cpu_count() or 2, 61))
    with tempfile.TemporaryDirectory(prefix="pseries_pose_", ignore_cleanup_errors=True) as store, ProcessPoolExecutor(n, mp_context=_SPAWN) as pool:
        built = {}
        jobs = [pool.submit(_placed_job, spec, builder, placer, poses, store)] if placer else [pool.submit(_pose_job, spec, builder, t, p, store) for t, p in poses]
        for f in as_completed(jobs):
            for r in f.result():
                built[r["tag"]] = r
                if verbose:
                    print(f"built {r['tag']}: {r['parts']} parts, {len(r['pairs'])} pairs to check, {r['build_s']:.1f} s", flush=True)
        t_build = time.perf_counter() - t0
        todo: dict[tuple, tuple] = {}
        for t, _ in poses:
            for _a, _b, fa, fb, key in built[t]["pairs"]:
                todo.setdefault(key, (key, fa, fb))
        work = sorted(todo.values(), key=lambda j: -sum(os.path.getsize(f"{store}/{f}.bin") for f in j[1:]))
        batches = min(len(work), n * 12)                            # interleaved, so the big shapes spread over all batches
        vol: dict[tuple, tuple[float, str]] = {}
        for f in as_completed([pool.submit(_pair_job, store, work[i::batches]) for i in range(batches)]):
            for key, v, err in f.result():
                vol[key] = (v, err)
    out = {}
    total = 0
    for t, _ in poses:
        r = built[t]
        clash, mesh, errors = [], [], list(r["errors"])
        for a, b, _fa, _fb, key in r["pairs"]:
            v, err = vol[key]
            a, b = sorted((a, b))
            if err:
                errors.append(f"{a} x {b}: {err}")
            elif v > tol_mm3:
                (mesh if v <= allowed(a, b) else clash).append((a, b, round(v, 2)))
        total += len(r["pairs"])
        out[t] = {"ok": not clash and not errors, "parts": r["parts"], "candidates": len(r["pairs"]), "clashes": sorted(clash, key=lambda c: -c[2]),
                  "intended": sorted(mesh, key=lambda c: -c[2]), "errors": errors, "build_s": round(r["build_s"], 2)}
        if verbose:
            print(f"{'PASS' if out[t]['ok'] else 'FAIL'} {t}: {len(clash)} clashes, {len(mesh)} intended, {len(errors)} errors", flush=True)
    return {"ok": all(p["ok"] for p in out.values()), "poses": out, "pairs_checked": total, "pairs_computed": len(work), "workers": n,
            "build_phase_s": round(t_build, 2), "elapsed_s": round(time.perf_counter() - t0, 2)}
