"""P180 Mini: proof run. Every number in exports/verification_report.json comes from here.

    python cad/verify_p180.py             all checks on the current CAD, plus the exported STLs and STEP
    python cad/verify_p180.py clash dfm   only the named checks

Checks: params, stand, solids, screws, mains, terminals, zstop, duct, touch, clash, insertion, dfm, step.   Exit code 0 only if every check passes,
1 if one fails, 2 if the only thing missing is the STEP file, which is too large for git. Without it the report is not rewritten.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
for _p in (str(HERE), str(ROOT)):
    if _p not in sys.path:
        sys.path.append(_p)

import assembly as A  # noqa: E402
import frame_base as F  # noqa: E402
import toolhead as TH  # noqa: E402
from p180_hw import ARM, BED, HEAD, P, PALETTE, SCREW_HEAD, B  # noqa: E402

REPORT = A.EXPORTS / "verification_report.json"
NO_STEP = "STEP file missing: run python cad/assembly.py or download from https://github.com/ariobarin/g0/releases/tag/v1.0"
T = P.BED_TOP


def parts() -> dict:
    return {p.name: p for p in A.all_parts()}


# =============================================================================
# Simple checks
# =============================================================================
def check_params() -> dict:
    """The self-check of params.py, run on its own."""
    import subprocess
    r = subprocess.run([sys.executable, str(HERE / "params.py")], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    last = [ln for ln in r.stdout.splitlines() if ln.strip()][-1]
    return {"ok": r.returncode == 0, "summary": last.strip()}


def check_stand() -> dict:
    """Tipping margin of params.py and the real envelope. The feet of the CAD are the feet of params.py."""
    m = P.tip_margin()
    d = parts()
    for n, (x, y) in P.FEET.items():
        c = d[f"foot_{n.replace(' ', '_')}"].shape.val().BoundingBox()
        if math.dist(((c.xmin + c.xmax) / 2, (c.ymin + c.ymax) / 2), (x, y)) > .01:
            raise ValueError(f"foot {n} is not where params.py has it")
    b = [p.shape.val().BoundingBox() for p in A.rigid() if p.motion == "static"]
    lo, hi = [min(getattr(q, k) for q in b) for k in ("xmin", "ymin", "zmin")], [max(getattr(q, k) for q in b) for k in ("xmax", "ymax", "zmax")]
    return {"ok": m >= 25, "summary": f"centre of mass stays {m:.0f} mm inside the feet; frame with spool, without bed sweep: {' x '.join(f'{h - q:.0f}' for q, h in zip(lo, hi))} mm"}


def check_solids() -> dict:
    bad, n = [], 0
    for p in A.all_parts():
        s = p.shape.val().Solids() if len(p.shape.vals()) == 1 else [q for v in p.shape.vals() for q in v.Solids()]
        n += len(s)
        if not s or not all(q.isValid() and q.Volume() > 0 for q in s):
            bad.append(p.name)
        if p.printed and len(s) != 1:
            bad.append(f"{p.name}: {len(s)} solids")
    pr = sorted({p.printed for p in A.all_parts() if p.printed})
    return {"ok": not bad and len(pr) == 16, "summary": f"{len(A.all_parts())} parts, {n} solids, {len(pr)} unique printed parts, {sum(bool(p.printed) for p in A.all_parts())} printed pieces", "bad": bad}


SHORT = {j["id"]: j["min"] for j in P.S["screw_joints"] if "min" in j}             # J24: 25 g probe on two M3x20 through its 17 mm body, 3 of 4 mm of the insert, accepted


def check_screws() -> dict:
    """Thread length past the clamped stack against the limits in component_specs.json. Blind holes are drawn at their real depth, so check_clash proves the same thing on the solids."""
    lim, rows, bad = P.S["screw_targets"], {}, []
    for p in A.all_parts():
        m = p.meta
        if "past_mm" not in m:
            continue
        k = lim[m["into"]]
        bb = p.shape.val().BoundingBox()
        d, l = (int(m["size"][1]), float(re.search(r"x([\d.]+)", m["size"])[1]))
        long = max(bb.xlen, bb.ylen, bb.zlen)
        want = l if "countersunk" in m["size"] else l + SCREW_HEAD[d][1]
        if abs(long - want) > .05:
            bad.append(f"{p.name}: drawn {long:.2f} mm, should be {want:.2f}")
        k = {**k, "min": SHORT.get(m.get("joint"), k["min"])}
        if not k["min"] - 1e-6 <= m["past_mm"] <= k["max"] + 1e-6:
            bad.append(f"{p.name}: {m['past_mm']} mm into {m['into']}, allowed {k['min']} to {k['max']}")
        r = rows.setdefault(m["into"], {"count": 0, "min_mm": 99, "max_mm": 0, "limit_mm": k["max"]})
        r["count"] += 1
        r["min_mm"], r["max_mm"] = min(r["min_mm"], m["past_mm"]), max(r["max_mm"], m["past_mm"])
    psu = P.PSU["case_thread_depth"]
    return {"ok": not bad, "summary": f"{sum(r['count'] for r in rows.values())} screws in range; no screw enters the PSU case (0 of {psu:g} mm)", "by_target": rows, "accepted_short": SHORT, "bad": bad}


def _vol(a, b) -> float:
    return sum(s.Volume() for s in a.val().intersect(b.val()).Solids())


def check_mains() -> dict:
    """Barriers of the cover sit exactly in the middle between neighbouring terminals of the datasheet."""
    c, pitch, rows, bad = F.mains_cover(), P.PSU["terminal_pitch"], [], []
    if abs(pitch - 9.5) > 1e-9:
        bad.append("terminal pitch is not the 9.5 mm of the LRS-200 datasheet")
    zt, z1 = F.PSU_Z0 + 24.5, F.CV_Z1 - 3.2
    for n in range(1, 9):
        a, b = P.PIN_X[n], P.PIN_X[n + 1]
        s = c.val().intersect(B(b, a, F.PSU_Y0 + 5, F.PSU_Y0 + 13, zt, z1).val())
        bb = s.BoundingBox()
        mid, t = (bb.xmin + bb.xmax) / 2, bb.xlen
        full = abs(s.Volume() - t * 8 * (z1 - zt)) < .5
        rows.append({"between": f"{n}|{n + 1}", "centre_error_mm": round(mid - (a + b) / 2, 3), "thickness_mm": round(t, 2), "closed": full})
        if abs(mid - (a + b) / 2) > .05 or not full or abs(a - b - pitch) > 1e-9:
            bad.append(rows[-1])
    # the wall between pins 3 and 4 runs from the front wall to the PSU over the full inner height
    mx = P.MAINS_WALL_X
    y0, y1, z0, zz = F.CV_Y0 + 3, F.PSU_Y0 - .5, F.CV_Z0 + 3, F.CV_Z1 - 3
    whole = _vol(c, B(mx - 1.4, mx + 1.4, y0, y1, z0, zz)) / (2.8 * (y1 - y0) * (zz - z0))
    if whole < .999:
        bad.append(f"mains wall is only {whole:.1%} solid")
    blades = F.iec_inlet()["blades"].val().Solids()
    if len(blades) != 5 or min(s.BoundingBox().xmin for s in blades) < mx + 1.5:
        bad.append("inlet blades are not all on the mains side of the wall")
    return {"ok": not bad, "summary": f"8 barriers centred at {pitch} mm pitch, mains wall {whole:.0%} solid, {len(blades)} inlet blades on the mains side", "barriers": rows, "bad": bad}


SQ = math.sqrt(.5)


def _bend(at, turn: int) -> cq.Workplane:
    """Wire that leaves a receptacle toward -X and turns 90 deg toward +-Y at the listed bend radius."""
    q = P.S["mains_terminals"]
    r, R, (x, y, z) = q["wire_od"] / 2, q["wire_bend_r"], at
    path = cq.Workplane("XY", origin=(0, 0, z)).moveTo(x, y).lineTo(x - 1, y).threePointArc((x - 1 - R * SQ, y + turn * R * (1 - SQ)), (x - 1 - R, y + turn * R)).lineTo(x - 1 - R, y + turn * (R + 3))
    return cq.Workplane("YZ", origin=(x, y, z)).circle(r).sweep(path)


def _route(points, tangents) -> tuple[cq.Workplane, float]:
    """Smooth lead through the points, and its tightest centre-line radius."""
    path = cq.Workplane("XY").spline([cq.Vector(*q) for q in points], tangents=[cq.Vector(*q) for q in tangents])
    u = np.array([v.toTuple() for v in path.val().positions(np.linspace(0, 1, 401))])
    d1 = np.gradient(u, axis=0)
    d2 = np.gradient(d1, axis=0)
    k = (np.linalg.norm(np.cross(d1, d2), axis=1) / np.linalg.norm(d1, axis=1) ** 3)[3:-3]
    return cq.Workplane(cq.Plane(origin=points[0], normal=tangents[0])).circle(P.S["mains_terminals"]["wire_od"] / 2).sweep(path), float(1 / k.max())


def terminals(dx=0.0) -> tuple[dict, dict, float]:
    """Connectors that the assembly leaves out: a receptacle and a bent wire on each inlet blade, a fork and its lead on PSU pins 1 to 3.

    dx moves the inlet connectors in X: -15 is where they sat in the cover before ECO-9.
    """
    q, inlet, psu = P.S["mains_terminals"], {}, {}
    L, W, H = q["receptacle"]
    turns = {(-14, -7): 1, (-14, 7): 1, (-4, 0): 1, (10, -6): -1, (10, 6): -1}
    for i, s in enumerate(F.iec_inlet()["blades"].val().Solids()):
        b = s.BoundingBox()
        y, z = (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2
        x1 = b.xmax + dx                                                          # pushed home against the inlet body
        slot = B(b.xmin + dx - .5, x1 + 1, b.ymin - .1, b.ymax + .1, b.zmin - .1, b.zmax + .1)
        inlet[f"receptacle_{i + 1}"] = B(x1 - L, x1, y - W / 2, y + W / 2, z - H / 2, z + H / 2).cut(slot)
        inlet[f"wire_{i + 1}"] = _bend((x1 - L, y, z), turns[round(y - F.IEC_YC), round(z - F.IEC_ZC)])
    zt, ty, ys = F.PSU_Z0 + 21.0, F.PSU_Y0 + 9.3, F.PSU_Y0 + .4                    # terminal plate, screw line, front of the terminal block
    y0 = ty + 3.4 - q["fork_l"]
    zc = zt + .4
    r, R, tilt = q["wire_od"] / 2, q["lead_bend_r"], math.radians(50)
    tight = min(q["wire_bend_r"], R)
    for n in (1, 2, 3):
        x = P.PIN_X[n]
        psu[f"fork_{n}"] = B(x - 3.2, x + 3.2, ys, ty + 3.4, zt, zt + .8).cut(B(x - 1.9, x + 1.9, ty - 2, ty + 9, zt - 1, zt + 2)).union(B(x - 2, x + 2, ys - 1, ys + 1, zt, zt + .8)).union(F.CY(x, zc, q["fork_barrel_d"] / 2, y0, ys - .3))
    # Pin 1 passes between the two rows of receptacles, pin 2 turns down and left in front of them, pin 3 runs straight
    psu["lead_1"], bend = _route([(P.PIN_X[1], y0, zc), (136.0, y0 - 7.0, 21.5), (124.0, y0 - 10.5, 22.0)], [(0, -1, -.3), (-1, 0, 0)])
    down = cq.Plane(origin=(P.PIN_X[2], y0, zc), xDir=(-math.cos(tilt), 0, -math.sin(tilt)), normal=(-math.sin(tilt), 0, math.cos(tilt)))
    psu["lead_2"] = cq.Workplane("XZ", origin=(P.PIN_X[2], y0, zc)).circle(r).sweep(cq.Workplane(down).threePointArc((R * (1 - SQ), R * SQ), (R, R)).lineTo(R + 3, R))
    psu["lead_3"] = F.CY(P.PIN_X[3], zc, r, y0 - 6, y0)
    tight = min(tight, bend)
    return inlet, psu, tight


def check_terminals() -> dict:
    """P0-1 of the audit: real connector envelopes and wire bends inside the closed mains cover."""
    d, q, bad = parts(), P.S["mains_terminals"], []
    inlet, psu, tight = terminals()
    conn = {**inlet, **psu}
    lifted = d["psu_terminal_screws"].shape.translate((0, 0, .8))                 # the screws clamp the 0.8 mm tongues, so their heads sit that much higher
    skip = {"iec_inlet_blades", "psu_terminal_screws"}
    solid = {p.name: p.shape for p in A.rigid() if p.name not in skip and p.glb == "electronics"}

    def hits(a: dict, b: dict) -> list:
        out = []
        for n, s in a.items():
            p = s.val().BoundingBox()
            for m, o in b.items():
                k = o.val().BoundingBox()
                if n != m and min(p.xmax - k.xmin, k.xmax - p.xmin, p.ymax - k.ymin, k.ymax - p.ymin, p.zmax - k.zmin, k.zmax - p.zmin) > 1e-6:
                    v = _vol(s, o)
                    if v > 1e-3:
                        out.append((n, m, round(v, 2)))
        return out
    gap = min(conn[a].val().distance(conn[b].val()) for a in ("lead_1", "lead_2") for b in conn if b.startswith(("receptacle", "wire")))
    found = hits(conn, solid) + hits({"lifted_screws": lifted}, {"mains_cover": solid["mains_cover"]})
    pairs = [h for h in hits(conn, conn) if h[0] < h[1]]
    joined = [h for h in pairs if {h[0].split("_")[0], h[1].split("_")[0]} in ({"receptacle", "wire"}, {"fork", "lead"}) and h[0][-1] == h[1][-1]]
    found += [h for h in pairs if h not in joined]
    bad += found
    wall = P.MAINS_WALL_X + P.WALL / 2
    left = min(s.val().BoundingBox().xmin for s in inlet.values()) - wall
    if P.BLADE_ROOM < 24 or left < 0:
        bad.append(f"room behind the blades {P.BLADE_ROOM:.2f} mm, wires {left:.2f} mm from the wall")
    if tight - q["wire_od"] / 2 < 2 * q["wire_od"]:
        bad.append(f"a lead is bent to {tight:.1f} mm")
    old = terminals(-15.0)[0]                                                     # control: the cover of Rev 1.0 must fail this test
    ctl = sum(_vol(s, solid["mains_cover"]) > 1 for n, s in old.items() if n.startswith("receptacle"))
    if ctl != 5:
        bad.append(f"control finds {ctl} of 5")
    return {"ok": not bad, "summary": f"{len(found)} clashes for 5 receptacles, 3 forks and 8 wires; {P.BLADE_ROOM:.1f} mm behind the blades, bent wires stay {left:.1f} mm off the wall, PSU leads pass {gap:.1f} mm from the receptacles, tightest centre-line bend {tight:.1f} mm on {q['wire_od']} mm wire; control in the old position: {ctl} of 5 receptacles hit the wall",
            "blade_room_mm": round(P.BLADE_ROOM, 2), "wire_to_wall_mm": round(left, 2), "lead_gap_mm": round(gap, 2), "tightest_bend_mm": round(tight, 2), "sizes": q, "bad": bad}


def check_zstop() -> dict:
    """P0-2 of the audit: the upper Z carriage meets z_top_cap while its whole length is still on the rail."""
    d, bad = parts(), []
    cap, car, rail = d["z_top_cap"].shape.val(), d["carriage_Z_high"].shape.val(), d["rail_Z_mgn12_300"].shape.val().BoundingBox()
    at = lambda z: car.moved(cq.Location(cq.Vector(0, 0, z)))
    top = lambda z: at(z).BoundingBox().zmax
    free = at(P.HZ).distance(cap)
    touch, over = at(P.Z_STOP).distance(cap), sum(s.Volume() for s in at(P.Z_STOP).intersect(cap).Solids())
    past = sum(s.Volume() for s in at(P.Z_STOP + .5).intersect(cap).Solids())
    if free < 1 or touch > .01 or over > .01 or past < 10:
        bad.append(f"free {free:.2f}, touch {touch:.3f}, overlap {over:.3f}, half a millimetre further {past:.1f} mm3")
    if top(P.Z_STOP) > rail.zmax - .9:
        bad.append(f"carriage ends at {top(P.Z_STOP):.2f}, rail at {rail.zmax:.2f}")
    others = [p.name for p in A.rigid() if p.motion in ("arm", "head") and p.name != "carriage_Z_high" and p.shape.val().moved(cq.Location(cq.Vector(0, 0, P.Z_STOP))).distance(cap) < .5]
    if others:
        bad.append(f"also near the cap: {others}")
    return {"ok": not bad, "summary": f"free by {free:.1f} mm at Z {P.HZ:.0f}, contact at Z {P.Z_STOP:.1f} with {rail.zmax - top(P.Z_STOP):.1f} mm of rail left; 0.5 mm further it overlaps by {past:.0f} mm3", "bad": bad}


def check_duct() -> dict:
    """Free area of both outlets, measured on the printed solid."""
    d, w = TH.part_duct(), TH.OUT_W / 2 + 1
    z0, z1 = TH.PZ0 - 1, TH.PZ0 + TH.OUT_H + 1
    e = .05
    f = B(-w, w, TH.OUT_F - .5, TH.OUT_F - .5 + e, z0, z1)
    r = B(TH.OUT_R + .5, TH.OUT_R + .5 + e, -w, w, z0, z1)
    full = 2 * w * (z1 - z0)
    a = {k: round(full - _vol(d, s) / e, 1) for k, s in (("front", f), ("right", r))}
    tot = sum(a.values())
    return {"ok": 85 <= tot <= 95, "summary": f"outlets {a['front']} + {a['right']} = {tot:.1f} mm2 (target 85 to 95)", "areas_mm2": a}


def check_touch() -> dict:
    """Can a 12 mm test finger (IEC 60529 IP2X, taken as a 12 mm ball) reach a live mains part? Flood fill on a 0.5 mm grid."""
    import trimesh
    from scipy import ndimage as ndi
    sys.path.insert(0, str(ROOT / "p300-corexy" / "docs"))
    from dfm_check import Slicer
    px = 0.5
    lo, hi = np.array([5.0, -165.0, -14.0]), np.array([198.0, 145.0, 62.0])
    nx, ny, nz = ((hi - lo) / px).astype(int)
    solid, cover, live = (np.zeros((nz, ny, nx), bool) for _ in range(3))
    d = parts()
    names = ["mains_cover", "psu_lrs200_case", "psu_terminal_block", "psu_cradle_front", "iec_inlet_body", "iec_inlet_rocker"]
    screws = cq.Workplane(obj=cq.Compound.makeCompound([s for s in d["psu_terminal_screws"].shape.val().Solids() if s.BoundingBox().xmax > P.PIN_X[3] - 4]))
    for shape, grid in [(d[n].shape, cover if n == "mains_cover" else solid) for n in names] + [(screws, live), (d["iec_inlet_blades"].shape, live)]:
        for s in (q for v in shape.vals() for q in v.Solids()):
            v, f = s.tessellate(.05, .2)
            m = trimesh.Trimesh([p.toTuple() for p in v], f)
            sl = Slicer.__new__(Slicer)
            sl.px, sl.x0, sl.y0, sl.nx, sl.ny = px, lo[0] + 1.7e-4, lo[1] + 1.3e-4, nx, ny
            sl.t = m.triangles
            sl.tz0, sl.tz1 = sl.t[:, :, 2].min(1), sl.t[:, :, 2].max(1)
            for k in range(nz):
                z = lo[2] + (k + .5) * px
                if sl.tz0.min() < z < sl.tz1.max():
                    grid[k] |= sl.at(z)
    def nearest(block):
        free = ndi.distance_transform_edt(~block) * px > 6.0
        lab, _ = ndi.label(np.pad(free, 1, constant_values=True))
        ball = (lab == lab[0, 0, 0])[1:-1, 1:-1, 1:-1]
        return float(ndi.distance_transform_edt(~ball)[live].min() * px - 6.0)
    on, off = nearest(solid | cover), nearest(solid)                              # without the cover it must reach them, or the test proves nothing
    return {"ok": bool(live.any()) and on > 1.0 and off <= px, "summary": f"12 mm finger stays {on:.1f} mm away from live mains metal with the cover on (control without cover: {max(off, 0):.1f} mm)",
            "nearest_mm": round(on, 1), "control_mm": round(off, 1), "grid_mm": px}


# =============================================================================
# Clash and insertion
# =============================================================================
def check_clash() -> dict:
    from pseries_kit.fast_verify import parallel_pose_clash_check
    neg = [("control_nozzle_3mm_into_bed", dict(x=0, y=0, z=-3))]                 # must clash, or the check is blind
    r = parallel_pose_clash_check(A.__file__, A.POSES + neg, [], builder="build_pose", placer="place")
    ctl = r["poses"].pop(neg[0][0])
    rows = {t: {"clashes": len(p["clashes"]), "errors": len(p["errors"]), "pairs": p["candidates"]} for t, p in r["poses"].items()}
    tot = sum(v["clashes"] for v in rows.values())
    err = sum(v["errors"] for v in rows.values())
    n = next(iter(r["poses"].values()))["parts"]
    return {"ok": tot == 0 and err == 0 and bool(ctl["clashes"]),
            "summary": f"{tot} clashes, {err} errors in {len(rows)} poses ({n} rigid parts, {r['pairs_computed']} exact booleans); control pose finds {len(ctl['clashes'])}",
            "poses": rows, "found": {t: p["clashes"] for t, p in r["poses"].items() if p["clashes"]}, "excluded_flexible": [p.name for p in A.all_parts() if p.flexible],
            "intended_overlaps_allowed": 0}


COWL = r"part_duct|blower_5015|magnet_cowl|insert_m3_blower|M3x20_blower"
FAN = r"hotend_fan_4010|M3x16_hotend_fan"
CLAMP = r"hotend_clamp$|M3x20_hotend_clamp|insert_m3_hotend_fan"
IEC = r"iec_inlet"
COVER = rf"mains_cover|{IEC}"
HGX = r"hgx_"
LOCK = r"M3x8_cowl_lock"
BEDALL = "@bed"
ZCAP = r"z_top_cap"
UPPER = "@arm|@head"
# name, moving parts, parts not fitted yet, way out, travel, pose, shift before the move
PATHS = [
    ("HGX reduction gear out of the open bay, cover on", r"hgx_reduction_gear", "", (0, -1, 0), 40, {}, None),
    ("HGX front cover", r"hgx_front_cover", r"hgx_reduction_gear", (0, -1, 0), 40, {}, None),
    ("HGX drive gear", r"hgx_drive_gear", r"hgx_reduction_gear|hgx_front_cover", (0, -1, 0), 40, {}, None),
    ("HGX idler gear", r"hgx_idler_gear", r"hgx_reduction_gear|hgx_front_cover", (0, -1, 0), 40, {}, None),
    ("HGX extruder onto the deck", HGX, r"M3x12_extruder", (0, 0, 1), 80, {}, None),
    ("extruder screws and hex key through the body", r"M3x12_extruder", "", (0, 0, 1), 80, {}, None),
    ("cowl lock screw", LOCK, "", (0, -1, 0), 60, {}, None),
    ("cowl with blower, one pull forward", COWL, LOCK, (0, -1, 0), 80, {}, None),
    ("blower from the cowl", r"blower_5015", r"M3x20_blower", (1, 0, 0), 60, {}, None),
    ("blower screws", r"M3x20_blower", "", (1, 0, 0), 60, {}, None),
    ("hotend fan", r"hotend_fan_4010", rf"{COWL}|{LOCK}|M3x16_hotend_fan", (0, -1, 0), 60, {}, None),
    ("hotend clamp", CLAMP.replace("|M3x20_hotend_clamp", ""), rf"{COWL}|{LOCK}|{FAN}|M3x20_hotend_clamp", (0, -1, 0), 60, {}, None),
    ("hotend, extruder fitted", r"hotend_(nozzle|heater|heatbreak|heatsink)", rf"{COWL}|{LOCK}|{FAN}|{CLAMP}", (0, -1, 0), 60, {}, None),
    ("X carriage screws, hotend out", r"M3x8_x_carriage", rf"{COWL}|{LOCK}|{FAN}|{CLAMP}|hotend_", (0, -1, 0), 60, {}, None),
    ("probe, fan and clamp off", r"probe_TL", rf"{COWL}|{LOCK}|{FAN}|{CLAMP}|M3x20_probe", (0, -1, 0), 60, {}, None),
    ("probe screws, fan and clamp off", r"M3x20_probe", rf"{COWL}|{LOCK}|{FAN}|{CLAMP}", (0, -1, 0), 60, {}, None),
    ("PSU into both cradles", r"psu_(lrs200_case|terminal)", rf"{COVER}|cover_", (0, -1, 0), 260, {}, None),
    ("mains cover with inlet", COVER, r"M3x8_cover", (0, -1, 0), 50, {}, None),
    ("mains cover screws", r"M3x8_cover", "", (0, -1, 0), 50, {}, None),
    ("IEC inlet snaps in from outside", IEC, "", (1, 0, 0), 60, {}, None),
    ("Y motor with pulley through the mount", r"^motor_Y_|pulley_Y", r"M3x8_motor_Y|belt_Y", (1, 0, 0), 60, {}, None),
    ("X motor with pulley through the mount", r"^motor_X_|pulley_X", r"M3x8_motor_X|belt_X", (0, -1, 0), 60, {}, None),
    ("Z motor with coupler, from the front", r"^motor_Z_|coupler", r"M3x8_motor_Z|leadscrew", (0, -1, 0), 120, dict(z=180), None),
    ("Z motor screws and hex key", r"M3x8_motor_Z", "", (0, 0, 1), 90, dict(z=180), None),
    ("Z lead screw down through the nut", r"leadscrew", "", (0, 0, 1), 260, dict(z=90), None),
    ("Z end stop cap", r"z_top_cap$", r"M5x8_z_top_cap", (0, 0, 1), 60, dict(z=P.Z_STOP), None),
    ("Z end stop screw, front", r"M5x8_z_top_cap_1", "", (0, -1, 0), 40, dict(z=90), None),
    ("whole arm slides off the top of the Z rail, end stop off", UPPER, ZCAP, (0, 0, 1), 360, dict(z=0), None),
    ("arm screws on the bench: bracket and arm off the machine", r"M5x12_arm", r"@static|@bed|carriage_Z|z_carriage", (0, 1, 0), 60, {}, None),
    ("arm and bracket, bolted together, forward off the Z carriages", "@bench", r"@head|M3x8_z_carriage|leadscrew", (0, -1, 0), 120, dict(z=90), None),
    ("Z carriage screws and hex key, arm fitted, X motor still off", r"M3x8_z_carriage", r"motor_X|motor_mount_X|mount_X_|pulley_X|belt_X", (0, -1, 0), 100, dict(z=90), None),
    ("Z nut screws, arm fitted, lead screw in", r"M3x16_znut", "", (0, 0, 1), 40, dict(z=0), None),
    ("CONTROL, wrong order: arm screws with the bracket already on the tower", r"M5x12_arm", "", (0, 1, 0), 60, dict(z=90), None),
    ("Z bracket from the bare arm", r"z_bracket|nut_TR8|znut", r"carriage_Z|z_carriage|M5x12_arm|leadscrew|@static", (0, 1, 0), 60, {}, None),
    ("spool, step 1: lift 4.6 mm", r"bambu_spool|filament_wind", "", (0, 0, 1), 4.6, {}, None),
    ("spool, step 2: off the spindle", r"bambu_spool|filament_wind", "", (-1, 0, 0), 120, {}, (0, 0, 4.6)),
    ("control board", r"skr_pico", r"mcu_lid|mcu_fan|M3x8_mcu|@bed", (0, 0, 1), 60, dict(x=90, z=120), None),
    ("control board lid with fan", r"mcu_lid$|mcu_fan", r"M3x8_mcu_lid|@bed", (0, 0, 1), 60, dict(x=90, z=120), None),
    ("PEI sheet", r"pei_steel", "", (0, -1, 0), 230, dict(z=20), None),
]


def _pick(rx: str) -> set:
    out = set()
    for q in filter(None, re.split(r"\|(?![^(]*\))", rx)):
        if q == "@bench":                                                         # the arm as it leaves the bench: everything but the Z carriages
            out |= {p.name for p in A.rigid() if p.motion == ARM and not re.search(r"carriage_Z|z_carriage", p.name)}
            continue
        out |= {p.name for p in A.rigid() if (p.motion == {"@bed": BED, "@arm": ARM, "@head": HEAD, "@static": "static"}[q] if q[0] == "@" else re.search(q, p.name))}
    return out


def _path_job(mine: list, house: list, axis: list, travel: float) -> dict:
    """One path in a worker process, on the kit's public check_insertion_path."""
    from pseries_kit.fast_verify import _read_shape, check_insertion_path
    try:
        return check_insertion_path([_read_shape(f) for f in mine], [_read_shape(f) for f in house], axis, travel, 12, tol_mm3=.5)
    except Exception as e:
        return {"ok": False, "status": "error", "error": f"{type(e).__name__}: {e}"}


def check_insertion() -> dict:
    """Straight way in and out for everything that is fitted or serviced after its neighbours, against all other rigid parts of the machine."""
    from pseries_kit.fast_verify import _box, _boxes_meet, _write_shape
    rows, jobs = [], []
    with tempfile.TemporaryDirectory(prefix="p180_ins_", ignore_cleanup_errors=True) as tmp:
        cache: dict = {}
        for name, mv, gone, axis, travel, pose, shift in PATHS:
            pose = {**dict(x=0, y=0, z=0), **pose}
            mine, out = _pick(mv), _pick(gone) if gone else set()
            if not mine or (gone and not out):
                raise ValueError(f"{name}: no part matches")
            v = np.array(axis, float) * travel

            def file(p, extra=(0, 0, 0)):
                o = tuple(a + b for a, b in zip(A.offset(p, **pose), extra))
                if (p.name, o) not in cache:
                    s = p.shape.val().moved(cq.Location(cq.Vector(*o)))
                    f = Path(tmp) / f"{len(cache)}.bin"
                    _write_shape(s, f)
                    cache[p.name, o] = (str(f), _box(s))
                return cache[p.name, o]
            m = [file(p, shift or (0, 0, 0)) for p in A.rigid() if p.name in mine]
            sw = [np.array([b[0] + np.minimum(v, 0), b[1] + np.maximum(v, 0)]) for _, b in m]
            h = [f for f, b in (file(p) for p in A.rigid() if p.name not in mine and p.name not in out) if any(_boxes_meet(s, b) for s in sw)]
            rows.append({"path": name, "moving_parts": len(m), "against": len(h), "not_fitted": sorted(out - mine)[:12], "axis": axis, "travel_mm": travel})
            jobs.append(([f for f, _ in m], h, list(axis), travel))
        with ProcessPoolExecutor(min(len(jobs), max(1, (os.cpu_count() or 2) - 1))) as pool:
            fut = [pool.submit(_path_job, *j) if j[1] else None for j in jobs]
            for r, f in zip(rows, fut):
                q = f.result() if f else {"ok": True, "status": "clear", "max_overlap_mm3": 0.0}
                r |= {k: q.get(k) for k in ("ok", "status", "max_overlap_mm3", "first_contact_mm", "error") if q.get(k) is not None}
    ctl = [r for r in rows if r["path"].startswith("CONTROL")]
    rows = [r for r in rows if r not in ctl]
    bad = [r for r in rows if not r["ok"]]
    return {"ok": not bad and not any(r["ok"] for r in ctl), "controls": ctl, "summary": f"{len(rows) - len(bad)} of {len(rows)} paths clear; control, arm screws after the bracket is on the tower: {'NOT FOUND' if any(r['ok'] for r in ctl) else 'blocked, as it should be'}; HGX gear bay: {rows[0]['status']}", "paths": rows}


# =============================================================================
# DFM with load reviews
# =============================================================================
G = 9.81
# part: (judgement, why, [(case, force N, point, plane 1, plane 2, free side, sustained)]).  Machine axes at X0 Y0 Z0, planes along the print axis.
LOADS = {
    "motor_mount": ("OK", "Belt pull (45 N per strand) and motor torque act in the layer plane. Only motor weight and vibration act across layers",
                    [("motor 0.28 kg at 3 g, across layers", (0, 0, -8.3), (45, 156, 13), -9.0, -4.0, "above", False)]),
    "belt_end_cap": ("OK", "Belt pull loops round the axle inside the layers; the M5 axle clamps the layers together", []),
    "z_motor_mount": ("OK", "Thrust bends the fork. The tower flange and the rear wall share it; the case takes the section in front of the rear wall",
                      [("Z thrust 60 N at the front motor screws", (0, 0, -60), (-182, 74, 78), 92.0, 108.0, "below", True)]),
    "z_bracket": ("OK", "Prints on its left end: arm weight bends the plate and the nut bends the lobe inside the layers. Sideways transfer from nut to carriages crosses layers",
                  [("Z nut 60 N, arm jammed", (0, 0, 60), (-182, 89.5, 120), -172.0, -146.0, "below", False), ("nut carries arm weight 20 N", (0, 0, 20), (-182, 89.5, 120), -172.0, -146.0, "below", True),
                   ("arm weight 20 N at X 0", (0, 0, -20), (0, 48, 104), -150.0, -118.0, "above", True)]),
    "z_top_cap": ("OK", "Prints roof down. The carriage pushes the lip against the roof; the legs carry the push across layers to the three screws",
                  [("arm driven into the stop at full motor current, 220 N", (0, 0, 220), (-128, 72, 343.4), 341.0, 343.2, "above", False)]),
    "toolhead_plate": ("OK", "Weight and nozzle load lie in the layers. Belt pull along X crosses them on a wide section",
                       [("belt pull 45 N on the lug", (45, 0, 0), (0, 27, 85), -8.0, 8.0, "above", False)]),
    "hotend_clamp": ("OK", "Clamp screws press the layers together", []),
    "part_duct": ("OK", "Holds only the 40 g blower; magnets and the lock screw carry it near its own centre of mass", [("blower at 5 g", (2, 0, 0), (33, -10, 110), -34.0, -20.0, "above", False)]),
    "y_belt_spacer": ("OK", "Belt pull lies in the layers; bed weight presses on the full plate", []),
    "psu_cradle": ("OK", "Closed ring: weight runs round it inside the layers", [("PSU pushed 20 N along Y", (0, 20, 0), (93.5, 10, 36), 3.0, 17.0, "above", False)]),
    "mains_cover": ("OK", "Unloaded apart from pull on the mains lead", [("40 N pull on the plug", (40, 0, 0), (172, -113, 22), -100.0, -80.0, "below", False)]),
    "mcu_tray": ("OK", "Board weight only", []),
    "mcu_lid": ("OK", "Fan weight only", []),
    "spool_arm": ("OK", "Spool weight 12.5 N bends arm, wall and spindle inside the layers", []),
    "foot": ("OK", "Compression", []),
    "cable_clip": ("OK", "The spring legs flex inside the layers", []),
}


def load_reviews() -> dict:
    """LOADS in STL axes. The signature is taken from the exported STL, and check_dfm compares that STL with the current CAD first."""
    import trimesh
    out = {}
    for n, (status, why, cases) in LOADS.items():
        fn, turn, _ = A.PRINTED[n]
        w = fn()
        w = w.rotate((0, 0, 0), *turn) if turn else w
        b = w.val().BoundingBox()
        c = np.array([(b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, b.zmin])

        def turned(v):
            q = cq.Vertex.makeVertex(*map(float, v))
            return np.array((q.rotate(cq.Vector(0, 0, 0), cq.Vector(*turn[0]), turn[1]) if turn else q).toTuple())
        up = np.array([turned(e)[2] for e in np.eye(3)])                          # print axis in machine axes
        k = int(np.argmax(np.abs(up)))
        rows = []
        for name, f, p, a, z, free, sus in cases:
            lo, hi = sorted(float(up[k]) * v - c[2] for v in (a, z))
            if up[k] < 0:
                free = {"above": "below", "below": "above"}[free]
            rows.append({"name": name, "F": turned(f).tolist(), "P": (turned(p) - c).tolist(), "z": [round(lo, 2), round(hi, 2)], "free": free, "sustained": sus})
        m = trimesh.load(A.EXPORTS / "stl" / f"{n}.stl", force="mesh")
        sig = [round(m.volume / 1e3, 2), round(m.area / 100, 1)] + [round(float(x), 1) for x in m.extents]
        out[n] = {"sig": sig, "status": status, "reason": why, "cases": rows}
    return out


def check_dfm() -> dict:
    """Both checkers on the exported STLs: the P300 script as it is, and pseries_kit with the load reviews of this machine."""
    import subprocess
    import trimesh
    from pseries_kit.fast_verify import parallel_dfm_check
    d, bad = A.EXPORTS / "stl", []
    files = sorted(f.stem for f in d.glob("*.stl"))
    if files != sorted(A.PRINTED):
        bad.append(f"STL set differs: {sorted(set(files) ^ set(A.PRINTED))}")
    for n in A.PRINTED:
        m, s = trimesh.load(d / f"{n}.stl", force="mesh"), A.print_pose(n).val()
        if abs(m.volume - s.Volume()) > .004 * s.Volume() + 1:
            bad.append(f"{n}.stl is older than the CAD: run assembly.py --stl")
        if abs(m.bounds[0][2]) > 1e-3:
            bad.append(f"{n}.stl does not sit on Z = 0")
        if not m.is_watertight or m.body_count != 1 or (m.extents > 256).any():
            bad.append(f"{n}.stl: watertight {m.is_watertight}, bodies {m.body_count}, size {m.extents}")
    r = parallel_dfm_check(d, load_reviews=load_reviews(), out_json=A.EXPORTS / "dfm_report.json")
    subprocess.run([sys.executable, str(ROOT / "p300-corexy" / "docs" / "dfm_check.py"), "--stl-dir", str(d), "--out", str(A.EXPORTS / "dfm_metrics.json")], capture_output=True)
    q = json.loads((A.EXPORTS / "dfm_metrics.json").read_text(encoding="utf-8"))["summary"]
    s = r["summary"]
    return {"ok": not bad and s["FAIL"] == 0 and q["FAIL"] == 0 and q["count"] == 16,
            "summary": f"pseries_kit: {s['PASS']} PASS, {s['WARN']} WARN, {s['FAIL']} FAIL; p300 dfm_check.py: {q['PASS']} PASS, {q['WARN']} WARN, {q['FAIL']} FAIL", "bad": bad,
            "parts": [{"stl": p["stl"], "verdict": p["verdict"], "fail": p["fail"], "warn": p["warn"], "load_review": p.get("load_review")} for p in r["parts"]]}


# =============================================================================
# STEP
# =============================================================================
TREE = {"01_Base_And_Tower": ("01a_2040_Extrusions", "01b_Printed_Gussets_And_Feet", "01c_Bambu_Spool_Holder"), "02_Y_Bed_Assembly": ("02a_Y_Rail_And_Drive", "02b_Bed_Carriage_And_Heated_Bed"),
        "03_Z_Tower_And_X_Cantilever": ("03a_Z_Rail_And_TR8x2_Drive", "03b_X_Arm_And_Rail"), "04_Direct_Drive_Toolhead": ("04a_Carriage_And_Hotend", "04b_HGX_Lite_Extruder", "04c_Cooling_And_Probe"),
        "05_Electronics_And_Safety": ("05a_PSU_And_Mains_Guard", "05b_SKR_Pico_And_IEC_Box"), "06_Hardware_Fasteners": ("06a_M5_Screws", "06b_M3_Screws", "06c_TNuts_Nuts_Inserts")}


def check_step() -> dict:
    """Read the STEP file back with OpenCascade and compare names, tree, colours, solids and volume with the CAD."""
    from OCP.IFSelect import IFSelect_ReturnStatus
    from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDF import TDF_Label, TDF_LabelSequence
    from OCP.TDocStd import TDocStd_Document
    from OCP.XCAFDoc import XCAFDoc_ColorTool, XCAFDoc_ColorType, XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
    doc = TDocStd_Document(TCollection_ExtendedString("back"))
    rd = STEPCAFControl_Reader()
    rd.SetNameMode(True)
    rd.SetColorMode(True)
    if rd.ReadFile(str(A.STEP)) != IFSelect_ReturnStatus.IFSelect_RetDone or not rd.Transfer(doc):
        return {"ok": False, "summary": "STEP file cannot be read"}
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())

    def label(lb):
        n = TDataStd_Name()
        return n.Get().ToExtString() if lb.FindAttribute(TDataStd_Name.GetID_s(), n) else ""

    def ref(lb):
        r = TDF_Label()
        return r if XCAFDoc_ShapeTool.GetReferredShape_s(lb, r) else lb

    def colour(lb):
        c = Quantity_Color()
        for t in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
            if XCAFDoc_ColorTool.GetColor_s(lb, t, c):
                return c.Values(Quantity_TOC_sRGB)
        return None
    leaves, tree, colours = {}, {}, 0
    top = TDF_LabelSequence()
    st.GetFreeShapes(top)
    root = top.Value(1)

    def walk(lb, path):
        nonlocal colours
        kids = TDF_LabelSequence()
        XCAFDoc_ShapeTool.GetComponents_s(lb, kids)
        for i in range(1, kids.Length() + 1):
            k = kids.Value(i)
            r = ref(k)
            if XCAFDoc_ShapeTool.IsAssembly_s(r):
                n = label(r) or label(k)
                tree.setdefault("/".join(path), []).append(n)
                walk(r, [*path, n])
            else:
                n = label(k) or label(r)
                s = cq.Shape.cast(XCAFDoc_ShapeTool.GetShape_s(k))
                leaves[n] = ("/".join(path), len(s.Solids()), s.Volume())
                sub = TDF_LabelSequence()                                         # parts of several bodies carry the colour on every body
                XCAFDoc_ShapeTool.GetSubShapes_s(r, sub)
                seen = [colour(k) or colour(r)] if colour(k) or colour(r) else [colour(sub.Value(q)) for q in range(1, sub.Length() + 1)]
                if n in cad:
                    hit = bool(seen) and all(g and max(abs(a - b) for a, b in zip(g, PALETTE[cad[n].mat])) < .02 for g in seen)
                    colours += hit
                    if not hit:
                        bad.append(f"{n}: colour {seen}, CAD {PALETTE[cad[n].mat]}")
    cad, bad = parts(), []
    walk(root, [])
    if top.Length() != 1 or label(root) != "P180_Mini":
        bad.append(f"root is {label(root)!r}, {top.Length()} free shapes")
    got = {k: tuple(tree.get(k, [])) for k in tree.get("", [])}
    if {k: set(v) for k, v in got.items()} != {k: set(v) for k, v in TREE.items()}:
        bad.append(f"tree differs: {got}")
    miss = sorted(set(cad) ^ set(leaves))
    if miss:
        bad.append(f"part names differ: {miss[:8]}")
    for n in set(cad) & set(leaves):
        path, _, v = leaves[n]
        w = sum(q.Volume() for q in cad[n].shape.vals())
        if path != "/".join(cad[n].group):
            bad.append(f"{n} sits in {path}")
        if abs(v - w) > 1e-3 * w + .05:
            bad.append(f"{n}: volume {v:.1f}, CAD {w:.1f}")
    if colours != len(cad):
        bad.append(f"{colours} of {len(cad)} colours match")
    head = A.STEP.open(encoding="latin-1").read(4000)
    schema = re.search(r"FILE_SCHEMA\s*\(\(\s*'([^']+)", head)
    if not schema or "AUTOMOTIVE_DESIGN" not in schema[1]:
        bad.append(f"schema {schema and schema[1]}")
    mt = json.loads((A.EXPORTS / "mates_and_joints.json").read_text(encoding="utf-8"))
    kinds: dict = {}
    for m in mt["mates"]:
        kinds[m["type"]] = kinds.get(m["type"], 0) + 1
        bad += [f"mate names {p}, which is not in the STEP" for p in m["parts"] if p not in leaves]
    lack = {"coincident", "concentric", "slider", "revolute", "screw", "belt"} - set(kinds)
    if lack:
        bad.append(f"mate types missing: {sorted(lack)}")
    n = sum(v[1] for v in leaves.values())
    return {"ok": not bad, "summary": f"{A.STEP.stat().st_size / 1e6:.1f} MB AP214: {len(TREE)} subassemblies, {sum(len(v) for v in TREE.values())} groups, {len(leaves)} parts, {n} solids, {colours} colours; {len(mt['mates'])} mates",
            "solids": n, "mates": kinds, "bad": bad[:20]}


CHECKS = {"params": check_params, "stand": check_stand, "solids": check_solids, "screws": check_screws, "mains": check_mains, "terminals": check_terminals, "zstop": check_zstop, "duct": check_duct, "touch": check_touch, "clash": check_clash,
          "insertion": check_insertion, "dfm": check_dfm, "step": check_step}


def main() -> int:
    todo = sys.argv[1:] or list(CHECKS)
    out = {}
    skipped = "step" in todo and not A.STEP.is_file()
    for n in todo:
        if n == "step" and skipped:
            print(f"SKIP  step       {NO_STEP}\n                 Save it as {A.STEP.relative_to(HERE.parent).as_posix()} in {HERE.parent}", flush=True)
            continue
        t = time.perf_counter()
        try:
            r = CHECKS[n]()
        except Exception as e:
            if len(todo) == 1:
                raise
            r = {"ok": False, "summary": f"{type(e).__name__}: {e}"}
        out[n] = r | {"seconds": round(time.perf_counter() - t, 1)}
        print(f"{'PASS' if r['ok'] else 'FAIL'}  {n:10s} {r['summary']}  [{out[n]['seconds']} s]", flush=True)
        if not r["ok"]:
            print(json.dumps({k: v for k, v in r.items() if k in ("bad", "found")}, indent=1, default=str)[:3000])
            for q in r.get("paths", []):
                if not q["ok"]:
                    print("     ", q)
    ok = all(r["ok"] for r in out.values())
    if skipped:
        print(f"{sum(r['ok'] for r in out.values())}/{len(out)} checks pass, the STEP check did not run. {REPORT.name} is unchanged.")
        return 2 if ok else 1
    if len(todo) == len(CHECKS):
        REPORT.write_text(json.dumps({"ok": ok, "checks": out}, indent=1, default=str), encoding="utf-8")
        print(f"wrote {REPORT}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
