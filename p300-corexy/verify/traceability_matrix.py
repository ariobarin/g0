#!/usr/bin/env python3
"""P300 CoreXY - requirements traceability: 12 requirements, each tied to live evidence.

    python verify/traceability_matrix.py             # judge the evidence on disk, exit 0 only if all 12 PASS
    python verify/traceability_matrix.py --selftest  # spoil the evidence on purpose and prove the matrix notices

Status of a check
    PASS     the evidence is up to date and meets the limit
    FAIL     the evidence is up to date and misses the limit, or no longer has the expected shape
    PENDING  the evidence is missing, or older than the files it describes. Its last value is shown but not trusted
A requirement is FAIL if any check fails, else PENDING if any is pending, else PASS. NOTE rows are open remarks that
do not decide the status. This script runs no analysis: verify_all.py makes the evidence, this judges it.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from functools import cached_property

sys.dont_write_bytecode = True
import _evidence as ev  # noqa: E402

ROOT = ev.ROOT
sys.path[:0] = [str(ROOT), str(ROOT / "cad")]
from lint.core import Project  # noqa: E402

FOS_CREEP, FOS_PEAK = 1.35, 3.0
MU_GREASE = 0.10                             # lower end for greased brass on steel, as in analysis/motion_dynamics.py
TITLES = {
    "REQ-01": "300 x 300 x 300 mm print volume, no interference in 12 machine poses",
    "REQ-02": "Bambu Lab reusable spool, 200 x 68 mm, first sway mode at 20 Hz or more",
    "REQ-03": "Z axis locks itself when power is lost",
    "REQ-04": "Mains touch safety, bare-metal earth, 115 C bed cut-off, external 25 A MOSFET",
    "REQ-05": "No milling and no abrasive cutting",
    "REQ-06": "Every printed part prints without FAIL findings",
    "REQ-07": "Printed parts hold their loads along and across layers, also over time",
    "REQ-08": "Screws never bottom out, and the BOM matches the model",
    "REQ-09": "CoreXY belts keep their length and the filament tube never kinks",
    "REQ-10": "Software works from STL to Klipper",
    "REQ-11": "Honest budget: P300-Eco within $300, P300-Pro without estimated prices",
    "REQ-12": "STEP files re-import cleanly, and web and video show the current design",
}


class Live:
    """Design files read directly. They are the design, so they are never stale."""

    @cached_property
    def project(self) -> Project:
        return Project(ROOT)

    @cached_property
    def params(self):
        import params
        return params

    @cached_property
    def bed_hole_circles(self) -> list[tuple[float, float, float]]:
        """(radius, height above the plate underside, hole index) of every circle around a bed screw hole in the CAD."""
        import z_stage as Z
        body, out = Z.heated_bed().val(), []
        z0 = body.BoundingBox().zmin
        for e in body.Edges():
            if e.geomType() == "CIRCLE":
                c = e.arcCenter()
                hit = [i for i, (x, y) in enumerate(Z.BED_HOLES) if math.hypot(c.x - x, c.y - y) < 0.01]
                out += [(round(e.radius(), 4), round(c.z - z0, 4), i) for i in hit]
        return out


class Matrix:
    def __init__(self, loader=ev.load, live: Live | None = None):
        self.loader, self.live, self.cache, self.rows = loader, live or Live(), {}, []

    def get(self, name):
        if name not in self.cache:
            self.cache[name] = self.loader(name)
        return self.cache[name]

    def check(self, req: str, id: str, what: str, sources: str, fn, limit: str, note: bool = False) -> None:
        """`sources`: evidence names, space separated ('' = design files). fn(*data) returns (ok, measured)."""
        got = [self.get(s) for s in sources.split()]
        stale = [f"{g.path}: {g.reason}" for g in got if not g.fresh]
        measured, ok = None, False
        if any(g.how == "missing" for g in got):
            status = "PENDING"
        else:
            try:
                ok, measured = fn(*[g.data for g in got])
                status = "PENDING" if stale else "PASS" if ok else "FAIL"
            except Exception as e:  # noqa: BLE001  evidence that cannot be read is never a pass
                status, measured = "PENDING" if stale else "FAIL", f"cannot be read: {type(e).__name__}: {e}"
        if note and status in ("PASS", "FAIL"):
            if ok:
                return                       # nothing to remark
            status = "NOTE"
        self.rows.append({"req": req, "id": f"{req}.{id}", "status": status, "what": what, "measured": measured, "limit": limit,
                          "evidence": [g.path for g in got] or ["design files"], "why_pending": stale if status == "PENDING" else [],
                          "last_value_met_limit": bool(ok) if status == "PENDING" and measured is not None else None,
                          "rerun": sorted({g.rerun for g in got if not g.fresh}) if status == "PENDING" else []})

    def status(self, req: str) -> str:
        s = [r["status"] for r in self.rows if r["req"] == req and r["status"] != "NOTE"]
        return "FAIL" if "FAIL" in s else "PENDING" if "PENDING" in s or not s else "PASS"


# --- readers ----------------------------------------------------------------------------------------------------
def lint(*prefixes: str, severity=("P0",)):
    def fn(rep):
        c = [x for x in rep["checks"] if x["id"].startswith(prefixes) and x["severity"] in severity]
        missing = [p for p in prefixes if not any(x["id"].startswith(p) for x in rep["checks"])]
        if missing:
            return False, f"no such lint rule ran: {', '.join(missing)}"
        bad = [f"{x['id'].removeprefix('LINT-')} ({x['measured']})" for x in c if x["status"] != "PASS"]
        return not bad, f"{len(c) - len(bad)}/{len(c)} pass" + (f". Failing: {'; '.join(bad)}" if bad else "")
    return fn


def p1_remarks(*prefixes: str):
    def fn(rep):
        bad = [f"{x['title']}: {x['measured']}" for x in rep["checks"] if x["id"].startswith(prefixes) and x["severity"] == "P1" and x["status"] != "PASS"]
        return not bad, "; ".join(bad)
    return fn


def gates(*ids: str):
    """Named gates of kinematic_sim.json, or every gate that starts with 'prefix*'."""
    def fn(sim):
        rows = [r for r in sim["gates"] if any(r["id"].startswith(i[:-1]) if i.endswith("*") else r["id"] == i for i in ids)]
        lost = [i for i in ids if not any(r["id"].startswith(i.rstrip("*")) for r in rows)]
        if lost:
            return False, f"gate not evaluated: {lost}"
        bad = [f"{r['name']} = {r['measured']}" for r in rows if not r["pass"]]
        return not bad, "; ".join(bad) if bad else rows[0]["measured"] if len(rows) == 1 else f"{len(rows)}/{len(rows)} gates pass"
    return fn


def suite(rec):
    return rec["exit_code"] == 0, rec["summary"]


def met(section: str = "checks"):
    """Every check an analysis script makes about the current revision, recomputed from its value and limit."""
    def fn(d):
        bad, rows = [], d[section]
        for c in rows:
            rev = max((k for k in c if re.fullmatch(r"rev\d+", k)), key=lambda k: int(k[3:]))
            op, lim = c["limit"].split()
            if c[rev] is None or not (c[rev] >= float(lim) if op == ">=" else c[rev] <= float(lim)) or op not in (">=", "<="):
                bad.append(f"{c['check']} = {c[rev]}")
        return bool(rows) and not bad, f"{len(rows) - len(bad)}/{len(rows)} pass" + (f". Failing: {'; '.join(bad)}" if bad else "")
    return fn


def assembly_check(pattern: str):
    def fn(d):
        c = [x for x in d["checks"] if re.search(pattern, x["name"], re.I)]
        return bool(c) and all(x["pass"] is True for x in c), "; ".join(x["detail"][:160] for x in c) or "check not found"
    return fn


# --- the matrix -------------------------------------------------------------------------------------------------
def build(m: Matrix) -> None:
    L = m.live

    # ---- 01 volume and clashes
    def volume():
        P = L.params
        cfg = L.project.cfg
        cad, fw = (P.BUILD_X, P.BUILD_Y, P.BUILD_Z), tuple(float(cfg[f"stepper_{a}"]["position_max"]) for a in "xyz")
        return cad == (300, 300, 300) and all(f >= c for f, c in zip(fw, cad)), f"CAD {cad[0]:g} x {cad[1]:g} x {cad[2]:g} mm, firmware travel {fw[0]:g} x {fw[1]:g} x {fw[2]:g} mm"

    def poses(d):
        q = d["poses"]
        clash = sum(len(v["clashes"]) for v in q.values())
        whole = all(v["pairs"] == math.comb(v["parts"], 2) and v["parts"] > 0 for v in q.values())
        corners = sum(bool(re.search(r"(front|rear) (left|right)", k)) for k in q)
        return len(q) >= 12 and not clash and whole and corners >= 4, f"{len(q)} poses, {corners} of them bed corners, {clash} clashes, {max(v['parts'] for v in q.values())} parts"

    def frame_z(t):
        bad = [x.strip()[7:90] for x in t.splitlines() if x.strip().startswith("[FAIL]")]
        end = [x for x in t.splitlines() if x.startswith("RESULT:")]
        return bool(end) and not bad and "FAIL" not in end[-1], (end[-1] if end else "no result line") + (f". {'; '.join(bad)}" if bad else "")

    m.check("REQ-01", "volume", "Print volume in the CAD, reachable by the firmware", "", volume, "300 x 300 x 300 mm")
    m.check("REQ-01", "poses", "Exact solid overlap of every pair of parts", "assembly", poses, "0 clashes in 12 poses, all pairs")
    m.check("REQ-01", "assembly", "All other full-assembly checks", "assembly", lambda d: (d["passed"] == d["total"] == len(d["checks"]) > 0 and all(c["pass"] is True for c in d["checks"]),
                                                                                       f"{d['passed']}/{d['total']} pass"), "all")
    m.check("REQ-01", "frame_z", "Frame and Z stage over the full Z travel", "frame_z", frame_z, "no FAIL line")
    m.check("REQ-01", "xy_toolhead", "Gantry and toolhead clearances", "xy_toolhead", lambda d: (d["passed"] == d["total"] == len(d["checks"]) > 0, f"{d['passed']}/{d['total']} pass"
            + "".join(f"; {c['name']}: {c['detail']}" for c in d["checks"] if not c["pass"])[:300]), "all")
    m.check("REQ-01", "corners", "Simulated tool path through all 8 corners", "kinematic", gates("stress_corners", "stress_gcode"), "reached without G-code errors")

    # ---- 02 spool
    def spool():
        P = L.params
        return (P.SPOOL_OD, P.SPOOL_WIDTH) == (200, 68) and P.SPOOL_MANDREL_OD < P.SPOOL_BORE_ID and P.SPOOL_MANDREL_LEN > P.SPOOL_WIDTH, \
            f"spool {P.SPOOL_OD:g} x {P.SPOOL_WIDTH:g} mm, bore {P.SPOOL_BORE_ID:g} on a {P.SPOOL_MANDREL_OD:g} x {P.SPOOL_MANDREL_LEN:g} mm mandrel"

    m.check("REQ-02", "size", "Spool size and mandrel fit", "", spool, "200 x 68 mm, mandrel smaller than bore")
    m.check("REQ-02", "mode", "First frame mode with a full 1.25 kg spool", "fea", lambda d: (d["modal"]["spool_full"]["freq_hz"][0] >= 20, f"{d['modal']['spool_full']['freq_hz'][0]:.1f} Hz"), ">= 20 Hz")
    m.check("REQ-02", "mode_lint", "Linter agrees on the sway mode", "lint", lint("LINT-FEA-SPOOL"), "pass")
    m.check("REQ-02", "clearance", "Spool and holder to everything that moves", "assembly", assembly_check(r"^spool, holder"), ">= 5 mm")

    # ---- 03 self-locking
    def thread():
        P, s = L.params, L.project.specs["leadscrew"]
        dm = s["diameter"] - s["pitch"] / 2
        mu = s["lead"] / (math.pi * dm) * math.cos(math.radians(15))
        leads = {P.Z_LEADSCREW_LEAD, float(s["lead"]), float(L.project.cfg["stepper_z"]["rotation_distance"])}
        return leads == {2.0} and mu < MU_GREASE, f"lead {'/'.join(f'{v:g}' for v in sorted(leads))} mm in CAD, BOM data and firmware, critical friction {mu:.4f}"

    m.check("REQ-03", "thread", "Critical friction of TR8x2, computed here from the thread", "", thread, f"lead 2 mm everywhere, below {MU_GREASE:.2f} (greased brass on steel)")
    m.check("REQ-03", "backdrive", "Torque of the 3.5 kg bed on the dead motor at friction 0.10", "motion",
            lambda d: (lambda f: (f["hold_torque_poweroff_mu010_nmm"] <= 0 and f["lock_margin_mu010"] > 1, f"{f['hold_torque_poweroff_mu010_nmm']:.2f} N.mm, margin {f['lock_margin_mu010']:.2f}"))(d["z_axis"]["fitted_screw"]), "<= 0 N.mm")
    m.check("REQ-03", "lint", "Linter agrees on both", "lint", lint("LINT-FEA-LOCK"), "pass")
    m.check("REQ-03", "dry_lube", "Slippery grease (friction 0.08) lets the screw move", "motion", lambda d: (lambda r: (r["drive_torque_nmm"] <= 0,
            f"{r['drive_torque_nmm']:.2f} N.mm drives the motor, {r['verdict']} ({r['detent_nmm']:.0f} N.mm). Keep PTFE dry-lube off the screws"))(d["z_axis"]["power_off"]["TR8x2"]["mu=0.08, full 3.5 kg"]),
            "<= 0 N.mm", note=True)

    # ---- 04 electrical safety
    def cutoff():
        s, bom = L.project.specs, L.project.bom
        trip, fet = s["bed_thermal_cutoff"]["trip_c"], s["bed_mosfet"]
        sold = [r.id for r in bom if re.search(r"\b115 ?°?C\b", r.text) and re.search(r"cut-?off|thermostat|KSD", r.text, re.I)]
        mos = [r.id for r in bom if re.search(r"mosfet", r.text, re.I)]
        load = L.project.specs["heated_bed"]["power_w"] / L.project.specs["heated_bed"]["voltage"]
        return trip == 115 and fet["rated_a"] >= 25 and bool(sold) and bool(mos), f"{trip} C ({', '.join(sold) or 'not in BOM'}), {fet['rated_a']} A module ({', '.join(mos) or 'not in BOM'}) for {load:.1f} A"

    m.check("REQ-04", "touch", "Mains terminals and inlet tabs covered, barrier to 24 V", "lint", lint("LINT-ELEC-TOUCH"), "all P0 pass")
    m.check("REQ-04", "earth", "Protective earth on bare metal with its own screws", "lint", lint("LINT-ELEC-EARTH"), "all P0 pass")
    m.check("REQ-04", "parts", "115 C cut-off and 25 A MOSFET specified and bought", "", cutoff, "115 C, >= 25 A, both in the BOM")
    m.check("REQ-04", "cutoff", "Cut-off opens below the stuck-on bed temperature", "lint", lint("LINT-ELEC-CUTOFF"), "all P0 pass")
    m.check("REQ-04", "thermal", "Bed, fuse, supply and wire loads", "thermal", met(), "all")
    m.check("REQ-04", "other", "Strain relief, board keep-outs and bed wire", "lint", lint("LINT-ELEC-RETAIN", "LINT-ELEC-KEEPOUT", "LINT-ELEC-WIRE"), "all P0 pass")
    m.check("REQ-04", "remarks", "Electrical remarks (P1)", "lint", p1_remarks("LINT-ELEC"), "none", note=True)

    # ---- 05 no machining
    def stock():
        P, r = L.params, L.project.specs["linear_rail"]
        bar = [c for c in L.project.specs["frame"]["cuts"] if c["name"] == "x_beam"]
        ok = P.X_BEAM_LEN == 359 and [c["length"] for c in bar] == [359] and "finish_length" not in bar[0] and P.X_RAIL_LEN == r["x_length"] == 350 and {"axis": "X", "length": 350, "qty": 1} in r["pieces"]
        return ok, f"X beam {P.X_BEAM_LEN:g} mm, X rail {P.X_RAIL_LEN:g} mm, bought at length"

    def bed_holes():
        c = L.bed_hole_circles
        n = {i for *_, i in c}
        t = L.params.BED_PLATE_THK
        plain = all(sorted((r, z) for r, z, k in c if k == i) == sorted({(c[0][0], 0.0), (c[0][0], t)}) for i in n)
        return len(n) == 4 and plain, f"{len(n)} holes of {2 * c[0][0]:g} mm, " + ("straight through" if plain else "stepped or countersunk")

    m.check("REQ-05", "stock", "X beam and X rail lengths", "", stock, "359 mm square cut, 350 mm stock rail")
    m.check("REQ-05", "beam", "X beam in the STEP file has plain ends, and rail as sold", "lint", lint("LINT-CAD-XBEAM", "LINT-CAD-XRAIL", severity=("P0", "P1")), "pass")
    m.check("REQ-05", "bed", "Screw holes in the heated bed", "", bed_holes, "straight, no spot-face")

    # ---- 06 printability
    def stl_set(d):
        disk, rep = {p.name for p in ev.expand([ev.STLS])}, {q["stl"] for q in d["parts"]}
        return disk == rep, f"{len(rep)} parts measured, {len(disk)} STL files" + (f", differing: {', '.join(sorted(disk ^ rep)[:6])}" if disk != rep else "")

    def dfm(d):
        bad = [f"{q['stl'].removesuffix('.stl')} ({q['fail'][0]})" for q in d["parts"] if q["verdict"] == "FAIL"]
        return not bad and d["summary"]["FAIL"] == 0, f"{len(d['parts'])} parts: {d['summary']['PASS']} PASS, {d['summary']['WARN']} WARN, {len(bad)} FAIL" + (f". {'; '.join(bad)}" if bad else "")

    def stale_reviews(d):
        old = [q["stl"].removesuffix(".stl") for q in d["parts"] if q["load_review"].get("status") == "STALE"]
        return not old, f"{len(old)} out of date" + (f": {', '.join(old)}" if old else "")

    m.check("REQ-06", "strict", "Slice-level check of every part (dfm_check.py --strict)", "dfm", dfm, "0 FAIL")
    m.check("REQ-06", "complete", "Every exported STL was measured", "dfm", stl_set, "same files")
    m.check("REQ-06", "solid", "Watertight single bodies that fit the 256 mm plate", "dfm", lambda d: (all(q["watertight"] and q["bodies"] == 1 and q["bed_fit"]["height_ok"] and q["bed_fit"]["fit"] in ("square", "rotated", "diagonal")
            for q in d["parts"]), f"{sum(q['watertight'] and q['bodies'] == 1 for q in d['parts'])}/{len(d['parts'])} watertight, fits: {', '.join(sorted({str(q['bed_fit']['fit']) for q in d['parts']}))}"), "all")
    m.check("REQ-06", "reviews", "Manual load reviews match the current geometry", "dfm", stale_reviews, "0 out of date")
    m.check("REQ-06", "lint", "Second method: linter printability rules", "lint", lint("LINT-DFM-"), "all P0 pass")

    # ---- 07 strength
    CREEP_PARTS = ("ab_mount", "ab_mount_left", "ab_mount_right", "idler_mount", "idler_ear", "xy_joint", "tensioner_block")
    PEAK_PARTS = ("ab_mount_left", "ab_mount_right", "idler_ear", "tensioner_block", "bed_yoke_cap", "bed_yoke_front")

    def creep(d):
        v = {k: d["safety"][k]["fos_creep"] for k in CREEP_PARTS}
        low = min(v, key=v.get)
        return v[low] >= FOS_CREEP, f"lowest {v[low]:.2f} ({low}) of {len(v)} parts"

    def peak(d):
        v = {k: min(d["safety"][k]["fos_peak_in_layer"], d["safety"][k]["fos_peak_across_layers"]) for k in PEAK_PARTS}
        low = min(v, key=v.get)
        return v[low] >= FOS_PEAK, f"lowest {v[low]:.2f} ({low}) of {len(v)} parts, along and across layers"

    def as_printed(d):
        """The factors above assume solid plastic. Judge the parts at the infill the manual tells the builder to use."""
        text = L.project.text("docs/ASSEMBLY_MANUAL.md")
        infill = float(re.search(r"^\|\s*Infill\s*\|\s*(\d+)\s*%", text, re.M).group(1))
        out = {}
        for part, stl in (("tensioner_block", "front_tensioner_block"), ("idler_ear", "front_idler_mount")):
            solid = infill >= 100 or any(stl in ln and re.search(r"100 ?%|\bsolid\b", ln) for ln in text.splitlines())
            out[part] = (d["safety"][part if solid else f"{part}_40pct_infill"]["fos_creep"], "solid" if solid else f"{infill:g}% infill")
        if infill < 40 and any(w != "solid" for _, w in out.values()):
            return False, f"manual asks for {infill:g}% infill, never analysed"
        return all(f >= FOS_CREEP for f, _ in out.values()), ", ".join(f"{k} {f:.2f} ({w})" for k, (f, w) in out.items())

    def yoke(d):
        j, c = d["printed_solids"]["yoke_joint"], d["safety"]["bed_yoke_cap"]["fos_peak_across_layers"]
        v = {"bolt": j["fos_bolt"], "insert": j["fos_insert_preload"], "clamp, half relaxed": j["fos_clamp_half_relaxed"], "cap across layers": c}
        return min(v.values()) >= FOS_PEAK, ", ".join(f"{k} {f:.1f}" for k, f in v.items())

    m.check("REQ-07", "creep", "Sustained belt load, creep factor", "fea", creep, f">= {FOS_CREEP}")
    m.check("REQ-07", "as_printed", "Creep factor at the infill the assembly manual specifies", "fea", as_printed, f">= {FOS_CREEP}")
    m.check("REQ-07", "peak", "Peak load, 3D solid models", "fea", peak, f">= {FOS_PEAK:g}")
    m.check("REQ-07", "yoke", "Bolted bearing cap of the bed yoke, 3D solid model", "fea", yoke, f">= {FOS_PEAK:g}")
    m.check("REQ-07", "fea_all", "All structural checks, recomputed from value and limit", "fea", met(), "all")
    m.check("REQ-07", "fits", "Tolerance stack-ups", "tolerance", met(), "all")
    m.check("REQ-07", "ortho", "Linter: load direction against the real print direction", "lint", lint("LINT-FEA-ORTHO", "LINT-DFM-LAYERS"), "all P0 pass")
    m.check("REQ-07", "sensitive", "Cases below the creep limit that the gates do not use", "fea", lambda d: (False, "; ".join(
        f"{t} {d['safety'][k]['fos_creep']:.2f}" for k, t in (("tensioner_block_loose_shaft", "tensioner with a loose shaft nut"), ("bed_yoke_cap", "yoke cap at full bolt preload, which relaxes")))),
        f">= {FOS_CREEP}", note=True)

    # ---- 08 fasteners
    m.check("REQ-08", "depth", "Screw depth in PSU, carriages and motors", "lint", lint("LINT-FAST-DEPTH"), "PSU 3.0, MGN12H 3.5, NEMA 17 4.5 mm")
    m.check("REQ-08", "slots", "T-slot screws do not reach the slot floor", "lint", lint("LINT-FAST-SLOT", "LINT-FAST-GRIP", severity=("P0", "P1")), "<= 5.8 mm in, >= 3.5 mm held")
    m.check("REQ-08", "heads", "Real head, nut and pocket sizes in the model", "lint", lint("LINT-FAST-HEAD", "LINT-FAST-NUT", "LINT-FAST-TRAVEL"), "all P0 pass")
    m.check("REQ-08", "parity", "Every modelled screw length and count is on the BOM", "lint", lint("LINT-FAST-BOM", "LINT-FAST-LENGTH"), "all P0 pass")
    m.check("REQ-08", "bom", "BOM self-check (verify_bom.py)", "bom", suite, "exit 0")

    # ---- 09 kinematics
    m.check("REQ-09", "belts", "Length change of belts A and B over the bed", "kinematic", lambda d: (gates("belt_*")(d)[0], f"{max(d['belts'][k]['max_deviation_mm'] for k in 'AB'):.1e} mm"), "< 1e-4 mm")
    m.check("REQ-09", "motors", "Klipper steppers, wiring and belts agree", "kinematic", lambda d: (gates("motor_map")(d)[0], next(r["detail"] if not r["pass"] else r["measured"] for r in d["gates"] if r["id"] == "motor_map")), "X+Y and X-Y on the right motors")
    m.check("REQ-09", "tube", "Tightest bend of the PTFE tube, CAD curve and elastic rod", "kinematic", lambda d: (gates("ptfe_*")(d)[0], f"{min(d['ptfe'][k]['min_radius_mm'] for k in ('cad_spline', 'elastica')):.1f} mm at X, Y {d['ptfe']['elastica']['worst_at_xy']}"), ">= 40 mm")
    m.check("REQ-09", "all", "Whole kinematic report", "kinematic", lambda d: (d["verdict"] == "PASS" and d["passed"] == d["total"] == len(d["gates"]) > 0, f"{d['passed']}/{d['total']} gates pass"), "all")

    # ---- 10 software
    m.check("REQ-10", "pytest", "Test suite with warnings as errors", "pytest", lambda r: (r["exit_code"] == 0 and r["tests"]["passed"] == r["tests"]["collected"] > 0, r["summary"]), "every collected test passes")
    m.check("REQ-10", "cube", "Sliced cube replayed against motors, hotend and board", "kinematic", gates("cube_*"), "all gates")
    m.check("REQ-10", "stress", "8-corner stress run", "kinematic", gates("stress_*", "z_torque"), "all gates")
    m.check("REQ-10", "firmware", "Firmware, slicer and CAD use the same numbers", "lint", lint("LINT-ELEC-FW"), "all P0 pass")

    # ---- 11 budget
    def eco():
        import csv
        with (ROOT / "bom/BOM_BUDGET_300.csv").open(encoding="utf-8-sig", newline="") as f:
            t = sum(Decimal(r["Extended_Price_USD"] or 0) for r in csv.DictReader(f))
        return 0 < t <= 300, f"${t} without shipping and tax"

    def grades():
        items = L.project.specs["pricing"]["items"]
        est = sorted(k for k, v in items.items() if v["grade"] not in ("A", "B"))
        return bool(items) and not est, f"{len(est)} of {len(items)} prices are estimates" + (f": {', '.join(est)}" if est else "")

    m.check("REQ-11", "eco", "P300-Eco total, added up here", "", eco, "<= $300")
    m.check("REQ-11", "eco_check", "P300-Eco self-check (verify_budget_300.py)", "budget", suite, "exit 0")
    m.check("REQ-11", "pro", "P300-Pro price evidence", "", grades, "0 estimates")
    m.check("REQ-11", "pro_check", "P300-Pro self-check (verify_bom.py)", "bom", suite, "exit 0")

    # ---- 12 deliverables
    def parts_exist(*names, small=1_000_000):
        def fn(*_):
            miss = [n for n in names if not (ROOT / n).is_file() or (ROOT / n).stat().st_size < small]
            return not miss, f"{len(names) - len(miss)}/{len(names)} files" + (f", missing or tiny: {', '.join(miss)}" if miss else "")
        return fn

    def video(name):
        def fn(_):
            p = ROOT / name
            with p.open("rb") as f:
                head = f.read(12)
            return head[4:8] == b"ftyp" and p.stat().st_size > 1e6, f"{p.stat().st_size / 1e6:.0f} MB MP4"
        return fn

    m.check("REQ-12", "reimport", "STEP re-import: solids, validity, volume", "assembly", assembly_check(r"re-?import"), "all valid, volume within 0.01 %")
    m.check("REQ-12", "integrity", "STEP and STL files describe the same machine", "lint", lint("LINT-CAD-STEP", "LINT-CAD-STL"), "all P0 pass")
    m.check("REQ-12", "subsystems", "STEP files are exports of the current CAD source", "step",
            parts_exist(ev.FULL_STEP, *(f"cad/exports/P300_CoreXY_{s}.step" for s in ("Frame", "Z_Stage", "XY_Gantry", "Toolhead"))), "5 files")
    m.check("REQ-12", "web", "Web viewer built from the current STEP", "web", lambda _: parts_exist("web/index.html", "web/app.js", "web/viewer.js", *(f"web/assets/models/{s}.glb" for s in ("frame", "spool", "toolhead", "xy_gantry", "z_stage")), small=1000)(), "files present, newer than the STEP")
    for k in ("en", "fa"):
        m.check("REQ-12", f"video_{k}", f"Demo video, {k.upper()}", f"video_{k}", video(ev.SOURCES[f"video_{k}"].path), "valid file, newer than the STEP")


# --- output -----------------------------------------------------------------------------------------------------
def dashboard(m: Matrix) -> dict:
    reqs = {r: {"title": t, "status": m.status(r), "checks": [{k: v for k, v in c.items() if k != "req"} for c in m.rows if c["req"] == r]} for r, t in TITLES.items()}
    n = {s: sum(r["status"] == s for r in reqs.values()) for s in ("PASS", "PENDING", "FAIL")}
    return {"generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "verdict": "PASS" if n["PASS"] == len(reqs) else "FAIL" if n["FAIL"] else "PENDING",
            "requirements": reqs, "requirement_counts": n, "check_counts": {s: sum(c["status"] == s for c in m.rows) for s in ("PASS", "PENDING", "FAIL", "NOTE")},
            "evidence": {k: {"path": g.path, "fresh": g.fresh, "proved_by": g.how, "reason": g.reason, "rerun": g.rerun} for k, g in sorted(m.cache.items())}}


def cell(v) -> str:
    return str(v if v is not None else "-").replace("|", "\\|").replace("\n", " ")


def shorten(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n - 1].rsplit(" ", 1)[0] + " …"


def markdown(d: dict) -> str:
    n, c = d["requirement_counts"], d["check_counts"]
    o = ["# P300 CoreXY requirements traceability matrix", "",
         f"**{n['PASS']} of {len(d['requirements'])} requirements pass, {n['FAIL']} fail, {n['PENDING']} pending.** Checks: {c['PASS']} pass, {c['FAIL']} fail, {c['PENDING']} pending.", "",
         f"Generated {d['generated_utc']} by `verify/traceability_matrix.py`. Do not edit. Run `python verify/verify_all.py` to refresh it.", "",
         "PENDING means the evidence is missing or older than the files it describes. Its last value is shown but not trusted.", "",
         "| Requirement | Status | Pass | Fail | Pending |", "|---|---|---:|---:|---:|"]
    for r, q in d["requirements"].items():
        k = [x["status"] for x in q["checks"]]
        o.append(f"| **{r}** {cell(q['title'])} | **{q['status']}** | {k.count('PASS')} | {k.count('FAIL')} | {k.count('PENDING')} |")
    open_ = [x for q in d["requirements"].values() for x in q["checks"] if x["status"] == "FAIL"]
    if open_:
        o += ["", "## Failing now", ""] + [f"- **{x['id']}** {x['what']}: {x['measured']} (need {x['limit']})" for x in open_]
    rerun: dict[str, list[str]] = {}
    for x in (x for q in d["requirements"].values() for x in q["checks"] if x["status"] == "PENDING"):
        for cmd in x["rerun"]:
            rerun.setdefault(cmd, []).append(x["id"])
    if rerun:
        o += ["", "## Evidence to refresh", "", "`python verify/verify_all.py --full` runs all of these except the export, web and media builds.", "", "| Run | Unblocks |", "|---|---|"]
        o += [f"| `{k}` | {', '.join(v)} |" for k, v in sorted(rerun.items())]
    o += ["", "## Checks", ""]
    for r, q in d["requirements"].items():
        o += [f"### {r}: {q['title']}", "", "| Check | Status | Measured | Limit | Evidence |", "|---|---|---|---|---|"]
        for x in q["checks"]:
            v = cell(shorten(str(x["measured"]), 420)) if x["measured"] is not None else "-"
            if x["status"] == "PENDING":
                v = "; ".join(cell(w) for w in x["why_pending"]) + (f". Last value: {v}" if x["measured"] is not None else "")
            o.append(f"| {cell(x['what'])} | {x['status']} | {v} | {cell(x['limit'])} | {', '.join(f'`{e}`' if '/' in e else e for e in x['evidence'])} |")
        o.append("")
    return "\n".join(o)


# --- proof that the matrix can say no -----------------------------------------------------------------------------
def selftest() -> int:
    """Judge good evidence, then spoil one thing at a time. Each spoiled check must stop passing, and nothing may
    pass on stale or missing evidence. Works on copies in memory."""
    live = Live()
    base = {k: ev.load(k) for k in ev.SOURCES}
    results = []

    def run(change=None, fresh=True, drop=()):
        def loader(name):
            g = copy.copy(base[name])
            g.data = copy.deepcopy(g.data)
            if name in drop:
                return ev.Loaded(name, g.path, False, "missing", "removed by selftest", g.rerun)
            if g.how != "missing":
                g.fresh, g.reason = fresh, "" if fresh else "marked stale by selftest"
            if change and change[0] == name:
                change[1](g.data)
            return g
        m = Matrix(loader, live)
        build(m)
        return {r["id"]: r["status"] for r in m.rows}

    def expect(name, ok, detail=""):
        results.append(ok)
        print(f"  {'ok  ' if ok else 'BAD '} {name}" + (f": {detail}" if detail else ""))

    good = run()
    design_only = {k for k, v in run(fresh=False).items() if v == "PASS"}
    expect("stale evidence never passes", all(k in design_only for k in design_only & set(good)) and all(
        r["evidence"] == ["design files"] for r in _rows(live, base, False) if r["status"] == "PASS"), f"{len(design_only)} passes left, all read from design files")
    gone = run(drop=tuple(ev.SOURCES))
    expect("missing evidence never passes", {k for k, v in gone.items() if v == "PASS"} == design_only)

    def fail_lint(id_prefix):
        def f(d):
            next(c for c in d["checks"] if c["id"].startswith(id_prefix) and c["severity"] == "P0")["status"] = "FAIL"
        return f

    def set_gate(i):
        def f(d):
            next(r for r in d["gates"] if r["id"] == i)["pass"] = False
        return f

    def first_pose(d):
        next(iter(d["poses"].values()))["clashes"].append(["a", "b", 1.0])

    def put(*path, value):
        def f(d):
            for k in path[:-1]:
                d = d[k]
            d[path[-1]] = value
        return f
    cases = [
        ("REQ-01.poses", "assembly", first_pose, "one clash"), ("REQ-01.poses", "assembly", lambda d: d["poses"].popitem(), "a pose removed"),
        ("REQ-01.assembly", "assembly", lambda d: d["checks"][0].update({"pass": False}), "a failed check under a passing total"),
        ("REQ-01.xy_toolhead", "xy_toolhead", put("passed", value=0), "no check passed"),
        ("REQ-02.mode", "fea", put("modal", "spool_full", "freq_hz", 0, value=14.5), "14.5 Hz (Rev 2)"),
        ("REQ-03.backdrive", "motion", put("z_axis", "fitted_screw", "hold_torque_poweroff_mu010_nmm", value=5.0), "screw driven back"),
        ("REQ-04.touch", "lint", fail_lint("LINT-ELEC-TOUCH"), "open mains terminal"), ("REQ-04.earth", "lint", fail_lint("LINT-ELEC-EARTH"), "painted earth point"),
        ("REQ-04.touch", "lint", lambda d: d.update(checks=[c for c in d["checks"] if "TOUCH" not in c["id"]]), "rule deleted from the linter"),
        ("REQ-05.beam", "lint", fail_lint("LINT-CAD-XBEAM"), "wrong beam length"),
        ("REQ-06.strict", "dfm", lambda d: d["parts"][0].update(verdict="FAIL", fail=["island"]), "one bad part under a clean summary"),
        ("REQ-06.complete", "dfm", lambda d: d["parts"].pop(), "a part not measured"),
        ("REQ-07.creep", "fea", put("safety", "tensioner_block", "fos_creep", value=1.34), "creep factor 1.34"),
        ("REQ-07.yoke", "fea", put("printed_solids", "yoke_joint", "fos_bolt", value=2.9), "weak bolt"),
        ("REQ-07.fea_all", "fea", lambda d: d["checks"][0].update(rev3=0.0, rev3_pass=True), "bad value with a pass flag left on"),
        ("REQ-08.depth", "lint", fail_lint("LINT-FAST-DEPTH"), "screw too long"), ("REQ-08.bom", "bom", put("exit_code", value=1), "verify_bom.py failed"),
        ("REQ-09.belts", "kinematic", set_gate("belt_a_invariant"), "belt length varies"), ("REQ-09.tube", "kinematic", set_gate("ptfe_elastica"), "tube kinks"),
        ("REQ-10.cube", "kinematic", set_gate("cube_torque"), "motor stalls"), ("REQ-10.pytest", "pytest", lambda d: d["tests"].update(passed=d["tests"]["passed"] - 1), "a test skipped"),
        ("REQ-11.eco_check", "budget", put("exit_code", value=1), "verify_budget_300.py failed"),
        ("REQ-12.reimport", "assembly", lambda d: next(c for c in d["checks"] if "re-import" in c["name"]).update({"pass": False}), "invalid solid"),
    ]
    skipped = []
    for cid, src, change, label in cases:
        if good.get(cid) != "PASS":
            skipped.append(f"{cid} ({good.get(cid)})")
            continue
        after = run((src, change))[cid]
        expect(f"{cid} with {label}", after == "FAIL", f"PASS -> {after}")
    if skipped:
        print(f"  not testable, already not passing on the real evidence: {', '.join(skipped)}")
    print(f"{sum(results)}/{len(results)} self-tests pass, {len(skipped)} skipped")
    return int(not all(results))


def _rows(live, base, fresh):
    def loader(name):
        g = copy.copy(base[name])
        g.fresh = fresh and g.how != "missing"
        return g
    m = Matrix(loader, live)
    build(m)
    return m.rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true", help="prove that spoiled evidence is caught")
    a = ap.parse_args()
    ev.utf8_stdout()
    if a.selftest:
        return selftest()
    m = Matrix()
    build(m)
    d = dashboard(m)
    ev.write_atomic(ev.RESULTS / "verification_dashboard.json", json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    ev.write_atomic(ev.VERIFY / "TRACEABILITY_MATRIX.md", markdown(d) + "\n")
    for r, q in d["requirements"].items():
        print(f"{q['status']:7} {r}  {q['title']}")
        for x in q["checks"]:
            if x["status"] in ("FAIL", "PENDING"):
                print(f"          {x['status'].lower()}: {x['what']}: " + shorten("; ".join(x["why_pending"]) if x["status"] == "PENDING" else str(x["measured"]), 200))
    n = d["requirement_counts"]
    print(f"\n{d['verdict']}: {n['PASS']}/{len(TITLES)} requirements pass, {n['FAIL']} fail, {n['PENDING']} pending")
    return int(d["verdict"] != "PASS")


if __name__ == "__main__":
    sys.exit(main())
