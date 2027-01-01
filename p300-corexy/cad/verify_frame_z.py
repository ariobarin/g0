"""Verification for frame.py + z_stage.py. Exits non-zero if anything fails.

1. Every part is one valid closed BREP solid.
2. Exact boolean interference between every pair of parts at several bed heights.
3. Full-travel sweep of every carriage part against every static part (boxes, then exact distance).
4. Named clearances (true minimum solid-to-solid distance).
   Also: bumper stops, nut float, clamp slots, bed holes and the spool holder.
5. STEP files re-import with the right solid count; STLs are watertight and fit a print bed.

Results are printed and written to exports/frame_z_verification.txt.
"""

from __future__ import annotations

import math
import re
import sys

import cadquery as cq
import trimesh

import params as P
from clash import INTENDED
from hw_lib import B as box
from frame import (
    EARTH_POINTS, EARTH_RING, EARTH_WASHER, EXPORT_DIR, PC_GLAND, PC_X, PC_Y, PSU_M4_WASHER, SHELL_T, SP_AXIS_Z, SP_LIP_R, SP_X0, SP_XC, SP_Z, STL_DIR, build_frame, frame_printables,
)
from z_stage import (
    CAP_BOLTS, CAP_SEAT, RFX, RFY, bed_yoke_cap, bed_yoke_front, BED_HEAD_H, BED_HOLE_D, BUMP_Z, COLLAR_H, MAGNET_T, NUT_FLOAT, NUT_HOLE_D, SLOT_UPPER, STATIONS, Z_STOP_PRINT, bed_frame_z, build_z_stage,
    carriage_names, z_belt_pitch_length, z_stage_printables,
)

HEIGHTS = (0.0, P.NOMINAL_Z_PRINT, 150.0, P.BUILD_Z, Z_STOP_PRINT)
VOL_TOL = 0.02                      # mm3
BED_LIMIT = (256.0, 256.0, 256.0)   # typical bed used to print the parts

LOG: list[str] = []
FAILS: list[str] = []


def say(text: str) -> None:
    print(text, flush=True)
    LOG.append(text)


def check(ok: bool, text: str) -> None:
    say(f"  [{'PASS' if ok else 'FAIL'}] {text}")
    if not ok:
        FAILS.append(text)


def overlap(a: cq.BoundBox, b: cq.BoundBox, tol=1e-3) -> bool:
    return (min(a.xmax, b.xmax) - max(a.xmin, b.xmin) > tol
            and min(a.ymax, b.ymax) - max(a.ymin, b.ymin) > tol
            and min(a.zmax, b.zmax) - max(a.zmin, b.zmin) > tol)


def shapes(parts):
    return {n: (wp.val(), wp.val().BoundingBox()) for n, wp, _k, _p in parts}


def interference(sh, only_with=None):
    names = list(sh)
    hits, tested = [], 0
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if only_with is not None and a not in only_with and b not in only_with:
                continue
            if not overlap(sh[a][1], sh[b][1]):
                continue
            tested += 1
            v = sh[a][0].intersect(sh[b][0]).Volume()
            if v > VOL_TOL and not any(re.search(p, x) and re.search(q, y) for p, q in INTENDED for x, y in ((a, b), (b, a))):
                hits.append((a, b, v))
    return tested, hits


def dist(sh, a, b) -> float:
    return sh[a][0].distance(sh[b][0])


def main() -> int:
    frame = build_frame()
    say("1. BREP validity")
    allp = frame + build_z_stage()
    names = [p[0] for p in allp]
    bad = [n for n, wp, _k, _p in allp if not wp.val().isValid() or len(wp.solids().vals()) != 1 or wp.val().Volume() <= 0]
    check(not bad, f"{len(allp)} parts are each one valid solid {bad or ''}")
    check(len(set(names)) == len(names), "part names are unique")
    m5 = sum(n.startswith("M5_") for n in names)
    say(f"  M5 screws modelled: {m5}")

    say("2. Pairwise boolean interference")
    moving = carriage_names()
    by_h = {}
    for i, h in enumerate(HEIGHTS):
        sh = shapes(frame + build_z_stage(h))
        by_h[h] = sh
        # static-vs-static pairs do not change with height, so test them once
        tested, hits = interference(sh, None if i == 0 else moving)
        check(not hits, f"Z={h:.0f}: {tested} candidate pairs, {len(hits)} interfering")
        for a, b, v in hits:
            say(f"         {a} x {b}: {v:.2f} mm3")

    say("3. Full-travel sweep (bounding boxes, moving part swept Z=0..300, vs static)")
    lo, hi = by_h[P.BUILD_Z], by_h[0.0]
    # rods and screws are the guides the carriage rides on; they are constant along Z, so the
    # boolean tests in step 2 already cover them
    static = [n for n in lo if n not in moving and not n.startswith(("smooth_rod", "leadscrew"))]
    swept_hits = []
    for m in moving:
        a, b = lo[m][1], hi[m][1]
        for s in static:
            q = lo[s][1]
            if (min(a.xmax, q.xmax) - max(a.xmin, q.xmin) > 1e-3 and min(a.ymax, q.ymax) - max(a.ymin, q.ymin) > 1e-3
                    and min(b.zmax, q.zmax) - max(a.zmin, q.zmin) > 1e-3):
                swept_hits.append((m, s))
    say(f"  {len(moving)} moving x {len(static)} static boxes: {len(swept_hits)} box overlaps need an exact check")
    # A 1 mm Z move changes a solid-to-solid distance by at most 1 mm, so sampling every STEP mm
    # with every sample above STEP/2 proves the pair never touches in between.
    step = 5.0
    n = int(P.BUILD_Z / step)
    for m, s in swept_hits:
        base, ref = hi[m][0], lo[s][0]
        d = min(base.translate(cq.Vector(0, 0, -i * step)).distance(ref) for i in range(n + 1))
        check(d > step / 2, f"{m} x {s}: closest approach over full travel {d:.2f} (need > {step / 2:g})")

    say("4. Named clearances (minimum solid-to-solid distance, mm)")
    top, bot = by_h[0.0], by_h[P.BUILD_Z]

    def clear(label, sh, a, b, need):
        d = min(dist(sh, a, x) for x in ([b] if isinstance(b, str) else b))
        check(d >= need, f"{label}: {d:.2f} (need {need:g})")

    belt = "z_belt_gt2_1310"
    clear("Z belt to base crossmember", bot, belt, "extrusion_base_crossmember", 3)
    clear("Z belt to PSU", bot, belt, "psu_lrs350_24", 10)
    clear("Z belt to bottom beams", bot, belt, [n for n in bot if n.startswith("extrusion_") and "bottom" in n], 5)
    clear("Z belt to corner brackets", bot, belt, [n for n in bot if n.startswith("corner_bracket_lower")], 3)
    clear("Z belt to lower Z mounts", bot, belt, [n for n in bot if n.startswith("z_lower_mount")], 3)
    clear("Z belt to motor mount", bot, belt, "z_motor_mount", 3)
    clear("Z belt to electronics trays", bot, belt, ["electronics_tray", "electronics_tray_mcu"], 3)
    clear("Z belt to rods", bot, belt, [n for n in bot if n.startswith("smooth_rod")], 3)
    clear("PSU to rear rod", bot, "psu_lrs350_24", "smooth_rod_8mm_rear", 5)
    clear("PSU to rear leadscrew", bot, "psu_lrs350_24", "leadscrew_tr8x2_rear", 5)
    clear("PSU to rear yoke, Z=300", bot, "psu_lrs350_24", "bed_yoke_rear", 4)
    clear("PSU to rear LM8LUU, Z=300", bot, "psu_lrs350_24", "lm8luu_rear", 4)
    clear("PSU to bed H-frame, Z=300", bot, "psu_lrs350_24", ["bed_frame_rear_bar", "bed_frame_spine"], 10)
    clear("SKR Pico fans to rear bar, Z=300", bot, "bed_frame_rear_bar", ["skr_pico_fan_3010_1", "skr_pico_fan_3010_2"], 10)
    clear("Z motor to carriage, Z=300", bot, "z_motor_rear_cap", ["bed_yoke_rear", "bed_frame_rear_bar", "heated_bed_plate"], 10)
    clear("Front leadscrew to front bar end", bot, "leadscrew_tr8x2_front_left", "bed_frame_front_bar", 3.99)
    for s, y in (("front_left", "bed_yoke_front_left"), ("front_right", "bed_yoke_front_right"), ("rear", "bed_yoke_rear")):
        zmin = min(bot[y][1].zmin, bot[f"brass_nut_{s}"][1].zmin, bot[f"lm8luu_{s}"][1].zmin)
        ref = bot[f"z_lower_mount_{s}"][1].zmax
        check(abs(ref - BUMP_Z) < 1e-3 and abs(zmin - ref - (Z_STOP_PRINT - P.BUILD_Z)) < 1e-3,
              f"{s} carriage bottom (Z={zmin:.2f}) to bumper top (Z={ref:.2f}) at Z=300: {zmin - ref:.3f} (bumper is the highest point of the mount)")
        zmax = max(top[y][1].zmax if s != "rear" else 0, top[f"lm8luu_{s}"][1].zmax)
        check(P.Z_UPPER_CLAMP_Z[0] - zmax >= 5, f"{s} bearing top (Z={zmax:.1f}) below upper clamp (Z={P.Z_UPPER_CLAMP_Z[0]:.0f}) at Z=0: {P.Z_UPPER_CLAMP_Z[0] - zmax:.2f} (need 5)")
        d = P.Z_LEADSCREW_Z_RANGE[1] - top[f"brass_nut_{s}"][1].zmax
        check(d >= 5, f"{s} nut top to screw end at Z=0: {d:.2f} (need 5)")
    clear("Yokes to upper clamps, Z=0", top, "bed_yoke_rear", "z_upper_clamp_rear", 5)
    zc = max(top[n][1].zmax for n in top if n.startswith(("z_upper", "smooth_rod")))
    check(P.NOZZLE_Z - zc >= 7 - 1e-6, f"Upper clamps and rods to nozzle plane: {P.NOZZLE_Z - zc:.2f} (need 7)")
    zt = max(top[n][1].zmax for n in top if n.startswith(("corner", "fascia", "front", "extrusion", "M5_bracket")))
    check(zt <= P.FRAME_Z + 1e-6, f"Frame, brackets, fascia and bezel top Z={zt:.3f}, nothing above Y-rail base Z={P.FRAME_Z:.0f}")

    say("4b. Lower bumper stops, nut float, clamp slots, bed holes")
    stop = by_h[Z_STOP_PRINT]
    yoke = {"front_left": "bed_yoke_front_left", "front_right": "bed_yoke_front_right", "rear": "bed_yoke_rear"}
    for s in STATIONS:
        mount, y = stop[f"z_lower_mount_{s}"][0], stop[yoke[s]][0]
        d = mount.distance(y)
        bite = mount.intersect(y.translate(cq.Vector(0, 0, -0.5))).Volume()
        check(d < 1e-3 and bite > 20, f"{s} bumper: gap {d:.4f} at Z={Z_STOP_PRINT:.0f}; contact area {bite / 0.5:.0f} mm2")
    first = min((stop[m][0].distance(stop[q][0]), m, q) for m in moving for q in stop
                if q not in moving and not q.startswith(("z_lower_mount", "smooth_rod", "leadscrew")) and overlap(
                    stop[m][1], stop[q][1], -8))
    check(first[0] >= 3.5, f"nearest other obstacle when the bed is on the bumpers: {first[1]} x {first[2]} = {first[0]:.2f} (need 3.5)")
    clear("PSU to anything on the carriage, bed on bumpers", stop, "psu_lrs350_24", sorted(moving), 4)
    for s in STATIONS:
        y, nut = top[yoke[s]][0], top[f"brass_nut_{s}"][0]
        v = max(nut.translate(cq.Vector(NUT_FLOAT * math.cos(a), NUT_FLOAT * math.sin(a), 0)).intersect(y).Volume()
                for a in (k * math.pi / 8 for k in range(16)))
        slack = NUT_FLOAT
        check((NUT_HOLE_D - 3.0) / 2 >= slack, f"{s} screw pattern follows entire nut translation")
        w = max(top[f"M3_nut_float_{s}_{i}"][0].translate(cq.Vector(slack * math.cos(a), slack * math.sin(a), 0)).intersect(y).Volume()
                for i in range(1, 5) for a in (k * math.pi / 4 for k in range(8)))
        check(v < VOL_TOL and w < VOL_TOL, f"{s} nut floats +/-{NUT_FLOAT} in 16 directions, its screws +/-{slack:.1f} in 8: overlap {max(v, w):.4f} mm3")
        b, c = top[f"shim_8x12x05_{s}_2"][1], top[f"lock_collar_t8_8x14x7_{s}"][1]
        check(abs(b.zmax - c.zmin) < 1e-3 and abs(b.zmin - top[f"bearing_608zz_{s}_2"][1].zmax) < 1e-3 and abs(c.zlen - COLLAR_H) < 1e-3 and abs(c.xlen - 14) < 1e-3,
              f"{s} T8 lock collar 8x14x7 sits on the shim over the 608ZZ pair: Z={c.zmin:.1f}..{c.zmax:.1f}")
    for s, ax in (("front_left", (1, 0, 0)), ("front_right", (1, 0, 0)), ("rear", (0, 1, 0))):
        c = top[f"z_upper_clamp_{s}"][0]
        bolts = [n for n in top if n.startswith("M5_z_upper_" + {"front_left": "FL", "front_right": "FR", "rear": "rear"}[s])]
        v = max(c.translate(cq.Vector(*ax) * d).intersect(top[n][0]).Volume() for n in bolts for d in (-SLOT_UPPER, SLOT_UPPER))
        check(len(bolts) == 2 and v < VOL_TOL, f"{s} upper clamp slides +/-{SLOT_UPPER} across its beam past both M5 bolts")
    plate = top["heated_bed_plate"][0]
    cones = [f for f in plate.Faces() if f.geomType() == "CONE" and any(
        math.hypot(f.Center().x - x, f.Center().y - y) < 6 for x, y in ((P.BED_CENTER_X + a, P.BED_CENTER_Y + b) for a, b in P.BED_HOLES_REL))]
    holes_ok = sum(abs(f.BoundingBox().xlen - BED_HOLE_D) < 1e-3 and abs(f.BoundingBox().zlen - P.BED_PLATE_THK) < 1e-3
                   for f in plate.Faces() if f.geomType() == "CYLINDER")
    check(holes_ok == 4 and not cones, f"heated plate: {holes_ok} straight {BED_HOLE_D} mm through-holes, {len(cones)} countersinks")
    grow = 23.5e-6 * 85 * 120                   # 15 -> 100 C at a hole 120 mm from the centre, per axis
    check(math.hypot(grow, grow) < (BED_HOLE_D - 3.0) / 2, f"plate growth at a hole, 15 to 100 C: {math.hypot(grow, grow):.2f} mm (hole allows {(BED_HOLE_D - 3.0) / 2:.2f})")
    zh = max(top[f"M3_bed_screw_{i}"][1].zmax for i in range(1, 5))
    magnet_top = plate.BoundingBox().zmax + MAGNET_T
    check(BED_HEAD_H <= 0.9 and zh <= magnet_top - 0.05, f"bed screw heads top at Z={zh:.2f}, {magnet_top - zh:.2f} mm below the steel sheet (head {BED_HEAD_H} mm, no spot-face)")

    say("4b2. Bearing caps, earth points, PSU screws")
    for s in STATIONS:
        cap, y, lm = top[f"bed_yoke_cap_{s}"][0], top[yoke[s]][0], top[f"lm8luu_{s}"][0]
        gap = cap.distance(y)
        check(gap >= 0.3 and cap.distance(lm) < 1e-2, f"{s} cap touches the LM8LUU ({cap.distance(lm):.3f}) with the split still open {gap:.2f} (need 0.3)")
    bars = [q for n, q in top.items() if n.startswith("extrusion_")]
    into = []
    for i, (_bar, p, nrm) in enumerate(EARTH_POINTS, 1):
        scr = top[f"earth_screw_m5x6_{i:02d}"][0]
        tip = min(v.Center().sub(cq.Vector(*p)).dot(cq.Vector(*nrm)) for v in scr.Vertices())
        on_bar = min(q[0].distance(cq.Vertex.makeVertex(*p)) for q in bars) < 3.2      # the point is over the 6 mm slot
        into.append(-tip if on_bar else 99.0)
    check(len(into) == 22 and max(into) <= 5.8 and min(into) >= 3.5,
          f"{len(into)} earth points: M5x6 - {EARTH_RING} ring - {EARTH_WASHER} washer = {min(into):.2f}..{max(into):.2f} mm into the 6 mm slot")
    pen = max(top[f"psu_screw_m4x8_{i}"][1].zmax for i in (1, 2)) - top["psu_lrs350_24"][1].zmin
    check(pen <= 2.8, f"PSU M4x8 with {PSU_M4_WASHER} mm washers enter the case {pen:.2f} mm (Mean Well limit 3.0)")

    say("4b3. PSU terminal barrier, inlet cover, bed relay")
    cover, psu = top["psu_terminal_cover"][0], top["psu_lrs350_24"][1]
    ty = [P.psu_terminal_y(i) for i in range(1, P.PSU_TERM_N + 1)]
    check(abs(ty[1] - ty[0] - 9.5) < 1e-9 and P.PSU_TERM_N == 9, f"PSU terminals: {P.PSU_TERM_N} screws, pitch {ty[1] - ty[0]:.2f} mm, screw 1 at Y {ty[0]:.1f}, screw 9 at Y {ty[-1]:.1f}")
    zs = [cover.intersect(box(psu.xmin + 5, psu.xmin + 5.2, ty[2], ty[3], z, z + .2).val()).BoundingBox() for z in (61.0, 64.0, 67.0, 69.5)]
    w0, w1 = min(b.ymin for b in zs), max(b.ymax for b in zs)
    mid = (ty[2] + ty[3]) / 2
    check(abs((w0 + w1) / 2 - mid) < 0.05 and w0 > ty[2] + 2.5 and w1 < ty[3] - 2.5,
          f"mains barrier wall Y {w0:.2f}..{w1:.2f}, centred between FG (Y {ty[2]:.1f}) and -V (Y {ty[3]:.1f}), {(w0 + w1) / 2 - mid:+.3f} mm off")
    probe = [cq.Solid.makeCylinder(d / 2, 12, cq.Vector(PC_X[0] + 2.6 + d / 2, PC_Y[1] + 5, z), cq.Vector(0, -1, 0)) for d, z in ((7.0, 65.25), (12.0, 65.25))]
    earth = cq.Solid.makeCylinder(1.4, 12, cq.Vector(PC_X[0] + 2.6 + 7.0 + 1.4, PC_Y[1] + 5, 65.25), cq.Vector(0, -1, 0))
    over = [q.intersect(cover).Volume() for q in (probe[0], earth, probe[1])]
    check(max(over[:2]) < VOL_TOL and over[2] > 50 and PC_GLAND[0] <= 9.0,
          f"PSU cover rear slot {PC_GLAND[0]} x {PC_GLAND[1]} mm: 7 mm sleeve and 2.8 mm earth wire pass together ({max(over[:2]):.3f} mm3), a 12 mm finger does not ({over[2]:.0f} mm3)")
    iec, shell = top["iec_c14_inlet"][0], top["iec_inlet_cover"][0]
    tabs = [f for f in iec.Faces() if f.geomType() == "PLANE" and abs(f.Center().y - iec.BoundingBox().ymin) < 1e-3]
    room = min(f.distance(shell) for f in tabs)
    shut = all(shell.intersect(cq.Workplane("XY").box(.2, 40, .2).translate((f.Center().x, f.Center().y - 21, f.Center().z)).val()).Volume() > 0.01 for f in tabs)
    check(len(tabs) == 5 and room >= 8 and shut, f"IEC inlet: {len(tabs)} tabs (L, N, PE, 2 x switch), {room:.1f} mm to the closed cover behind them (need 8)")
    relay = ["bed_relay_40a", "bed_relay_socket", "bed_relay_mount", "bed_relay_nut_m5"]
    for r in relay[:3]:
        clear(f"{r} to the Z belt", bot, r, belt, 5)
        near = min((stop[r][0].distance(stop[m][0]), m) for m in moving)
        check(near[0] >= 10, f"{r} to the bed on its bumpers: {near[0]:.1f} ({near[1]}, need 10)")
    clear("Bed relay to MOSFET module and mount", top, "bed_relay_socket", [n for n in top if n.startswith("mosfet")], 2)
    clear("Bed relay to spool holder", top, "bed_relay_40a", "spool_holder_bambu", 1.5)
    r, m, t = (top[n][0] for n in ("bed_relay_40a", "bed_relay_mount", "M5_bed_relay_tab"))
    turn = [max(r.rotate(cq.Vector(P0.x, 0, P0.z), cq.Vector(P0.x, 1, P0.z), a).intersect(m).Volume() for a in (s * 3,)) for P0 in [t.BoundingBox().center] for s in (-1, 1)]
    check(r.distance(m) < 1e-3 and min(turn) > 1, f"bed relay lies on its plate ({r.distance(m):.3f}) and its rails stop it from turning on the tab screw (3 deg bites {min(turn):.0f} mm3)")

    say("4b4. Yoke cap screws (M3x20 into M3x5x4 inserts)")
    c0, c1, seat = [], [], []
    for u, z in CAP_BOLTS:                      # measured on the solids, in the cap frame
        core = cq.Solid.makeCylinder(2.35, 30, cq.Vector(-1, u, z), cq.Vector(1, 0, 0)).cut(cq.Solid.makeCylinder(P.M3_INSERT_D / 2 - .1, 40, cq.Vector(-5, u, z), cq.Vector(1, 0, 0)))
        ring = core.intersect(bed_yoke_cap().val())
        c1.append(ring.BoundingBox().xmax)      # floor of the counterbore = face of a flush insert
        step = cq.Solid.makeCylinder(P.M3_INSERT_D / 2 - .1, 30, cq.Vector(-1, u, z), cq.Vector(1, 0, 0)).intersect(bed_yoke_cap().val())
        c0.append(step.BoundingBox().xmax)      # shoulder below the insert
    y = bed_yoke_front().val()
    for u, z in CAP_BOLTS:
        t = cq.Solid.makeCylinder(2.7, 60, cq.Vector(RFX - 40, RFY + u, z), cq.Vector(1, 0, 0)).cut(cq.Solid.makeCylinder(1.75, 60, cq.Vector(RFX - 40, RFY + u, z), cq.Vector(1, 0, 0)))
        g = t.intersect(y)
        seat.append((g.BoundingBox().xmin - RFX, g.Volume() / (math.pi * (2.7 ** 2 - 1.75 ** 2))))
    tips = [top[f"M3_yoke_cap_front_left_{i}"][1].xmax - RFX for i in range(1, 5)]
    for i in range(4):
        eng = min(tips[i], c1[i]) - max(c0[i], c1[i] - 4.0)
        check(eng >= 4.0 - 1e-3 and tips[i] >= c1[i] - 1e-3, f"cap screw {i + 1}: insert at c {c1[i] - 4:.2f}..{c1[i]:.2f} (shoulder {c0[i]:.2f}), M3x20 tip at {tips[i]:.2f}: {eng:.2f} mm engaged of 4.0")
        check(seat[i][1] >= 4.0 and abs(seat[i][0] + CAP_SEAT) < 1e-2, f"cap screw {i + 1}: {seat[i][1]:.1f} mm of solid plastic under the head (need 4.0), head seat at c {seat[i][0]:.2f}")

    say("4c. Spool holder")
    outer = [n for n in top if n.startswith(("corner_", "fascia", "extrusion", "M5_bracket", "iec", "z_motor", "front_"))]
    slide = SP_XC - P.SPOOL_WIDTH / 2 - SP_X0   # spool can drift inward until it meets the shoulder
    inner = top["bambu_spool_half_inner"][0].translate(cq.Vector(-slide, 0, 0))
    d = min(inner.distance(top[n][0]) for n in outer)
    face = inner.BoundingBox().xmin - (P.FRAME_X / 2 + SHELL_T)
    check(face >= 12 and d >= 12, f"spool pushed against the shoulder: {face:.2f} from the fascia plane, {d:.2f} to the nearest frame part (need 12)")
    lip = SP_LIP_R - P.SPOOL_MANDREL_OD / 2
    check(2 * SP_LIP_R + 4 <= P.SPOOL_BORE_ID and lip >= 5, f"end lip {2 * SP_LIP_R:.0f} mm passes the {P.SPOOL_BORE_ID:.0f} mm bore and stands {lip:.0f} mm above the mandrel")
    # dropping the spool on: lifted to the mandrel axis, it slides off along +X without touching anything
    halves = [top[f"bambu_spool_half_{h}"][0].translate(cq.Vector(0, 0, SP_AXIS_Z - SP_Z)) for h in ("inner", "outer")]
    near = [top[n][0] for n in top if n not in moving and top[n][1].xmax > 225 and not n.startswith(("bambu", "filament"))]
    v = max(h.translate(cq.Vector(dx, 0, 0)).intersect(q).Volume() for h in halves for dx in range(0, 91, 10) for q in near)
    check(v < VOL_TOL, f"lifted {SP_AXIS_Z - SP_Z:.1f} mm, the spool slides off over the lip: worst overlap {v:.4f} mm3")
    clear("Spool to PTFE guide", top, "bambu_spool_half_outer", "ptfe_guide_bracket", 20)

    say("5. Alignment with params")
    check(abs(z_belt_pitch_length() - P.Z_BELT_LEN) < 0.1, f"Belt pitch length {z_belt_pitch_length():.3f} vs {P.Z_BELT_LEN:.0f}")
    holes = sorted((P.BED_CENTER_X + a, P.BED_CENTER_Y + b) for a, b in P.BED_HOLES_REL)
    for tag in ("M3_bed_screw_", "bed_corner_tab_", "bed_spacer_silicone_"):
        got = sorted((c.x, c.y) for n, (s, _b) in top.items() if n.startswith(tag) for c in [s.BoundingBox().center])
        err = max(abs(g[0] - h[0]) + abs(g[1] - h[1]) for g, h in zip(got, holes))
        check(len(got) == 4 and err < 0.01, f"{tag}* on BED_HOLES_REL, max error {err:.4f}")
    for h, sh in by_h.items():
        z = sh["pei_spring_steel_sheet"][1].zmax
        check(abs(z - (P.NOZZLE_Z - h)) < 1e-3, f"Bed surface at Z={z:.3f} for z_print={h:.0f}; H-frame underside {bed_frame_z(h):.1f}")

    say("6. Exports")
    for f, n in (("P300_CoreXY_Frame.step", len(frame)), ("P300_CoreXY_Z_Stage.step", len(build_z_stage()))):
        got = cq.importers.importStep(str(EXPORT_DIR / f)).solids().size()
        check(got == n, f"{f}: {got} solids re-imported, {n} expected")
    for name, (_wp, _rot, qty) in {**frame_printables(), **z_stage_printables()}.items():
        m = trimesh.load(STL_DIR / f"{name}.stl")
        e = m.extents
        fits = all(a <= b for a, b in zip(sorted(e[:2]), sorted(BED_LIMIT[:2]))) and e[2] <= BED_LIMIT[2]
        diag = not fits and (e[0] + e[1]) / 2 ** 0.5 <= BED_LIMIT[0] and e[2] <= BED_LIMIT[2]
        note = "" if fits else " (diagonal on a 256 mm bed)" if diag else " (does NOT fit a 256 mm bed)"
        check(m.is_watertight and m.volume > 0 and (fits or diag),
              f"{name}.stl x{qty}: watertight={m.is_watertight}, {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm, {m.volume / 1000:.1f} cm3{note}")

    say(f"\nRESULT: {'ALL CHECKS PASSED' if not FAILS else str(len(FAILS)) + ' FAILED'}")
    (EXPORT_DIR / "frame_z_verification.txt").write_text("\n".join(LOG) + "\n", encoding="utf-8")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
