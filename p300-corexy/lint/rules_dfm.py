"""LINT-DFM: every exported STL, in the orientation it was exported in."""

from __future__ import annotations

import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from .core import rule
from .geometry import ISLAND_AREA, REACH_MAX, STRAND, overhangs

BED, DIAGONAL_FLAG = 256.0, 250.0
COS45 = math.cos(math.radians(45)) + 5e-3            # 0.4 deg slack: 45 deg cones tessellate slightly shallower
STEEP_AREA = 150.0                                   # mm2, one part
CONTACT = 0.25                                       # contact area / XY bounding rectangle
LEDGE_P0, LEDGE_P1 = 25.0, 10.0                      # mm2. Real defects are >= 69; the raster is good to about 12
KT, FOS_PEAK, FOS_CREEP = 2.5, 3.0, 1.35
HERE = Path(__file__).resolve().parent
CAPS = {"max_reach_mm", "max_area_mm2", "max_strand_mm", "max_island_mm2"}


def best_width(mesh) -> float:
    """Smallest square that holds the part when it may be turned on the plate."""
    p = mesh.vertices[:, :2]
    p = p[ConvexHull(p).vertices]
    a = np.radians(np.arange(0, 90, 0.5))
    u = p[:, :1] * np.cos(a) + p[:, 1:] * np.sin(a)
    v = p[:, 1:] * np.cos(a) - p[:, :1] * np.sin(a)
    return float(np.maximum(np.ptp(u, axis=0), np.ptp(v, axis=0)).min())


@rule("LINT-DFM")
def printability(L, p):
    wl = json.loads((HERE / "support_whitelist.json").read_text(encoding="utf-8"))["parts"]
    with ThreadPoolExecutor(6) as ex:
        found = dict(zip(p.stls, ex.map(overhangs, p.stls.values())))
    for stem, m in p.stls.items():
        f = f"cad/exports/stl/{stem}.stl"
        bodies = m.body_count
        L.add(f"LINT-DFM-MESH:{stem}", "P0", m.is_watertight and bodies == 1 and m.volume > 0,
              "watertight single body", f, f"watertight={m.is_watertight}, bodies={bodies}", "watertight, 1 body",
              "Fuse loose solids in the CAD and re-export.")
        z = float(m.bounds[0][2])
        L.add(f"LINT-DFM-ZMIN:{stem}", "P0", abs(z) <= 0.05, "sits on the plate", f, round(z, 3), "|z_min| <= 0.05 mm",
              "Translate the print-oriented part so its lowest face is at Z = 0.")

        ex_, ey, ez = m.extents
        w = max(ex_, ey)
        turned = best_width(m) if w > DIAGONAL_FLAG else w
        L.add(f"LINT-DFM-BED:{stem}", "P0", ez <= BED and turned <= BED, "fits the 256 mm plate", f,
              f"{ex_:.0f} x {ey:.0f} x {ez:.0f} mm, turned {turned:.0f}", "<= 256 mm", "Split the part.")
        if w > DIAGONAL_FLAG:
            L.add(f"LINT-DFM-DIAG:{stem}", "P1", False, "fits only when turned on the plate", f, f"{w:.0f} mm long",
                  "<= 250 mm square to the plate", "Split it, or note the diagonal and the blocked front-left corner in the manual.",
                  "DFM section 3")

        o = found[stem]
        (island, zi), (reach, area, zc), (strand, zs) = o["island"], o["cantilever"], o["strand"]
        what = [t for ok, t in ((island >= ISLAND_AREA, f"starts in mid-air {island:.0f} mm2 at Z {zi:.1f}"),
                                (area >= LEDGE_P1, f"ledge {reach:.1f} mm x {area:.0f} mm2 at Z {zc:.1f}"),
                                (strand > 0, f"strand {strand:.1f} mm at Z {zs:.1f}")) if ok]
        bad = bool(island >= ISLAND_AREA or area >= LEDGE_P0 or strand >= STRAND)
        cap = wl.get(stem)
        if cap is not None:
            if not (CAPS <= cap.keys() and cap.get("justification") and cap.get("reference")):
                L.add(f"LINT-DFM-WAIVER:{stem}", "P0", False, "support whitelist entry is incomplete", "lint/support_whitelist.json",
                      sorted(cap), "justification, reference and four caps", "Complete the entry or delete it.")
            elif (island <= cap["max_island_mm2"] or island < ISLAND_AREA) and area <= cap["max_area_mm2"] \
                    and reach <= cap["max_reach_mm"] and strand <= cap["max_strand_mm"]:
                bad = False
                what = [f"accepted with support ({cap['reference']}): " + "; ".join(what)]
        L.add(f"LINT-DFM-SUPPORT:{stem}", "P0" if bad or area < LEDGE_P1 else "P1", not bad and (cap is not None or area < LEDGE_P1),
              "no unsupported ceiling", f, "; ".join(what) or "none", f"reach < {REACH_MAX:.0f} mm, nothing in mid-air",
              "Reorient, split or add a 45 deg web (docs/DFM_AUDIT.md section 4). If local support is accepted, record it in "
              "lint/support_whitelist.json.", "DFM section 3" + ("; ME P0-15" if stem.startswith("xy_joint") else "; ME P0-5" if stem.startswith("ab_motor") else ""))

        nz, tz = m.face_normals[:, 2], m.triangles[:, :, 2]
        steep = float(m.area_faces[(nz < -COS45) & (tz.min(1) > 0.4)].sum())
        if not bad:                                  # already blocked above; do not report the same metal twice
            L.add(f"LINT-DFM-STEEP:{stem}", "P1", steep <= STEEP_AREA or cap is not None, "steep downward area", f,
                  f"{steep:.0f} mm2, longest bridge {o['bridge'][0]:.1f} mm", f"<= {STEEP_AREA:.0f} mm2",
                  "It bridges or curves rather than hangs, so it prints, but check the finish or reduce it.", "DFM section 3")

        contact = float(m.area_faces[(nz < -0.99) & (tz.max(1) < 0.15)].sum())
        ratio = contact / (ex_ * ey)
        L.add(f"LINT-DFM-CONTACT:{stem}", "P1", ratio >= CONTACT, "bed contact", f, f"{ratio:.0%} ({contact:.0f} mm2)",
              f">= {CONTACT:.0%} of the footprint", "Reorient onto a larger face, or use an 8 mm brim.", "DFM section 3")


def allowables(p) -> dict[str, float]:
    """Strengths used by the project's own analysis. Creep across layers gets the same knock-down as strength."""
    t = p.text("analysis/_common.py")
    xy, z, creep = (float(re.search(rf"^{k}\s*=\s*([\d.]+)", t, re.M).group(1)) for k in ("STRENGTH_XY_PR", "STRENGTH_Z_PR", "CREEP_PR"))
    return {"peak_xy": xy, "peak_z": z, "creep_xy": creep, "creep_z": creep * z / xy}


def case_stress(p, c) -> tuple[float | None, float | None]:
    """Nominal (sustained, peak) stress in MPa."""
    if "metrics" not in c:
        return c.get("sustained_mpa"), c.get("peak_mpa")
    d = p.metrics
    for k in c["metrics"].split("/"):
        d = d[k]
    if "bending_stress_mpa" in d:
        return d["bending_stress_mpa"] * d["static_load_n"] / d["design_load_n"], d["bending_stress_mpa"]
    return d["sustained_vm_mpa"], d["peak_vm_mpa"]


def load_cases() -> list[dict]:
    return json.loads((HERE / "load_cases.json").read_text(encoding="utf-8"))["cases"]


def across_layers(c: dict, build: np.ndarray) -> bool:
    return any(abs(build["XYZ".index(a)]) > math.sin(math.radians(30)) for a in c["stress_axes"])


@rule("LINT-DFM")
def layer_direction(L, p):
    s = allowables(p)
    for c in load_cases():
        stems = [k for k in p.stls if re.fullmatch(c["stl"], k)]
        if not stems:
            L.add(f"LINT-DFM-LAYERS:{c['stl']}", "P0", False, "declared structural part is missing", "cad/exports/stl", None,
                  "at least one STL", "Re-export the part, or update lint/load_cases.json if it was replaced.", c["ref"])
        for k in stems:
            f, cid = f"cad/exports/stl/{k}.stl", f"LINT-DFM-LAYERS:{k}"
            if k not in p.placed:
                L.add(cid, "P0", False, "layer direction cannot be determined", f, "STL matches no STEP solid", "match",
                      "Export STL and STEP from the same CAD state.", c["ref"])
                continue
            b = p.placed[k].build
            axis = "XYZ"[int(np.argmax(np.abs(b)))]
            across = across_layers(c, b)
            sig = c.get("geometry_any") or ([c["geometry"]] if "geometry" in c else [])
            m = p.stls[k]
            stale = sig and not any(abs(m.volume / 1e3 / v - 1) < 0.01 and abs(m.area / 100 / a - 1) < 0.01 for v, a in sig)
            title = f"{c['what']} runs {'ACROSS' if across else 'along'} the layers"
            meas = f"load {c['stress_axes']}, layers stacked along {axis}"
            if stale:
                L.add(cid, "P0", False, f"{c['what']}: load case is STALE", "lint/load_cases.json",
                      f"{k} is now [{m.volume / 1e3:.2f}, {m.area / 100:.1f}]", f"one of {sig}",
                      "The part changed since its stress was calculated. Recalculate and update the case; do not just copy the "
                      "new signature.", c["ref"])
                continue
            safe = False
            if across:
                sus, peak = case_stress(p, c)
                fos = {n: s[a] / (KT * v) for n, a, v in (("creep", "creep_z", sus), ("peak", "peak_z", peak)) if v}
                safe = bool(fos) and fos.get("creep", 9) >= FOS_CREEP and fos.get("peak", 9) >= FOS_PEAK
                meas += ", factors " + (", ".join(f"{n} {v:.2f}" for n, v in fos.items()) or "never calculated")
            L.add(cid, "P1" if safe else "P0", not across, title, f, meas, f"not across layers (P1 if creep >= {FOS_CREEP}, peak >= {FOS_PEAK})",
                  "Large margin on paper: accept it in writing or reorient." if safe else
                  "Reorient or redesign so belt or clamp load follows the filament loops.", c["ref"])
