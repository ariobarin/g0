#!/usr/bin/env python3
"""P300 CoreXY - continuous kinematic, reverse-Bowden and drive-envelope verifier.

    python verify/kinematic_envelope_sim.py            # run everything, exit 1 if any gate fails
    python verify/kinematic_envelope_sim.py --no-plot  # numbers only

1. BELTS   Length of belts A and B over a 25 x 25 XY grid and 20,000 random positions, from an oriented
           tangent/wrap solver written for this file. It takes pulley positions and radii from the CAD but never the CAD's own path length, which only
           serves as a second opinion. The solver is then given wrong idler positions to prove the check can fail.
2. MOTORS  Direction of each belt's motor against the socket it is wired to and the Klipper corexy equations.
3. PTFE    Tightest bend of the reverse-Bowden tube over X, Y, Z, as drawn in the CAD, cross-checked with the
           bending equation of an elastic tube clamped at both ends (elastica).
4. DRIVE   Every move of the sliced cube, plus a stress program over all 8 corners of the print volume: step rate,
           motor speed, torque margin, melt flow and Y acceleration.

Reads cad/, bom/, analysis/, electronics/ and software/. Writes only verify/results/.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import re
import sys
import time

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

import _evidence as ev  # noqa: E402

ROOT = ev.ROOT
for d in ("cad", "analysis", "software"):
    sys.path.insert(0, str(ROOT / d))

import assembly as A  # noqa: E402
import motion_dynamics as M  # noqa: E402
import params as P  # noqa: E402
import xy_gantry as G  # noqa: E402
from p300_studio.gcode_engine import GCodeAnalyzer  # noqa: E402
from p300_studio.machine_config import P300Config  # noqa: E402

CUBE = ROOT / "software/demo_output/calibration_cube.gcode"
STRESS = ev.RESULTS / "stress_envelope.gcode"

# --- limits -----------------------------------------------------------------------------------------------------
BELT_TOL = 1e-4                              # mm, change of belt length over the travel
BEND_MIN = 40.0                              # mm, 4 x 2 mm PTFE tube
TORQUE_FOS = M.SF                            # 1.5, the same factor the acceleration analysis uses
# Klipper docs/Benchmarks.md, rp2040: three steppers stepping at once take 14 ticks of the 12 MHz timer.
# Half of that is kept back for everything else the board does.
RP2040_STEPS_S = 3 * 12e6 / 14
STEP_LIMIT = 0.5 * RP2040_STEPS_S
Y_ACCEL_LIMIT = 4300.0                       # mm/s2, Y resonance with an MZV shaper (analysis/fea_structural.py)

# Rows of klippy/kinematics/corexy.py: stepper_x = X + Y, stepper_y = X - Y
KLIPPER = {"X": (1.0, 1.0), "Y": (1.0, -1.0)}


class Gates:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, id: str, name: str, ok, measured, limit: str, detail: str = "") -> None:
        self.rows.append({"id": id, "name": name, "pass": bool(ok), "measured": measured, "limit": limit, "detail": detail})
        print(f"  {'PASS' if ok else 'FAIL'}  {name}: {measured} (need {limit})" + (f"\n        {detail}" if detail else ""), flush=True)


# =================================================================================================================
# 1. Belts
# =================================================================================================================
def tangent_chain(centres, radii, turns):
    """Length of an open belt that starts at the first centre, wraps each pulley and ends at the last centre.

    centres: [(x, y)], each a number or an array over poses. turns: +1 the belt turns left round it, -1 right,
    0 for the two end points. For a directed tangent with left normal n, a left-turning pulley lies r to its left,
    so n.(c2 - c1) = t2 r2 - t1 r1, which fixes the direction. Returns (length, [spans], [wrap angles]).
    """
    rho = [r * t for r, t in zip(radii, turns)]
    spans, heads = [], []
    for (x1, y1), (x2, y2), p1, p2 in zip(centres, centres[1:], rho, rho[1:]):
        dx, dy, dr = np.asarray(x2) - x1, np.asarray(y2) - y1, p2 - p1
        dist2 = dx ** 2 + dy ** 2
        if np.any(dist2 <= dr ** 2):
            raise ValueError("pulleys overlap: no tangent exists")
        spans.append(np.sqrt(dist2 - dr ** 2))
        heads.append(np.arctan2(dy, dx) - np.arcsin(dr / np.sqrt(dist2)))
    wraps = [np.mod(t * (h2 - h1), 2 * math.pi) for t, h1, h2 in zip(turns[1:-1], heads, heads[1:])]
    return sum(spans) + sum(r * w for r, w in zip(radii[1:-1], wraps)), spans, wraps


# the pulleys along a belt, from its motor-side clamp
STATIONS = ("clamp tail", "clamp nose", "joint idler, motor side", "motor", "front idler, motor side", "front idler, far side",
            "joint idler, far side", "clamp nose, far side", "clamp tail, far side")


def belt(which: str, nx, ny, shift: dict | None = None):
    """Belt A or B at nozzle position (nx, ny). `shift` moves stations by (dx, dy): used to test the test."""
    s = -1.0 if which == "A" else 1.0        # belt A runs round the left motor, B is its mirror image
    motor = P.AB_MOTOR_A_XY if which == "A" else P.AB_MOTOR_B_XY
    near, far = (P.FRONT_IDLER_L_XY, P.FRONT_IDLER_R_XY) if which == "A" else (P.FRONT_IDLER_R_XY, P.FRONT_IDLER_L_XY)
    xb = ny - P.NOZZLE_OFFSET_Y_FROM_BEAM
    yb, t = xb + G.BELT_Y_FROM_BEAM, G.CLAMP_TURN_R
    tail, nose = ny + G.CLAMP_V, G.CLAMP_U + t
    c = [(nx + s * G.CLAMP_U, tail), (nx + s * nose, yb - t), (s * G.S1[0], xb + G.S1[1]), motor, near, far,
         (-s * G.S2[0], xb + G.S2[1]), (nx - s * nose, yb - t), (nx - s * G.CLAMP_U, tail)]
    for name, (dx, dy) in (shift or {}).items():
        i = STATIONS.index(name)
        c[i] = (c[i][0] + dx, c[i][1] + dy)
    r = [0, t, G.R_BACK, G.R_PITCH, G.R_PITCH, G.R_PITCH, G.R_PITCH, t, 0]
    turn = [0, 1, -1, 1, 1, 1, 1, 1, 0]      # the belt back rides only on the motor-side joint idler
    return tangent_chain(c, r, [k * -s for k in turn])


def envelope_grid(nx: int, ny: int):
    x = np.linspace(P.BED_CENTER_X - P.BUILD_X / 2, P.BED_CENTER_X + P.BUILD_X / 2, nx)
    y = np.linspace(P.BED_CENTER_Y - P.BUILD_Y / 2, P.BED_CENTER_Y + P.BUILD_Y / 2, ny)
    return np.meshgrid(x, y)


def check_belts(g: Gates) -> tuple[dict, dict]:
    print("\nBELTS")
    X, Y = envelope_grid(25, 25)
    rng = np.random.default_rng(300)         # grid points are round numbers and can hide rounding; random ones cannot
    Xr, Yr = rng.uniform(X.min(), X.max(), 20000), rng.uniform(Y.min(), Y.max(), 20000)
    plane = np.c_[X.ravel(), Y.ravel(), np.ones(X.size)]
    out = {"grid": [25, 25], "random_positions": Xr.size, "x_mm": [float(X.min()), float(X.max())], "y_mm": [float(Y.min()), float(Y.max())]}
    motor_row = {}
    for w, z in (("A", P.BELT_UPPER_Z), ("B", P.BELT_LOWER_Z)):
        ref = float(belt(w, P.NOMINAL_NOZZLE_X, P.NOMINAL_NOZZLE_Y)[0])
        L, spans, wraps = belt(w, X, Y)
        dev = np.r_[np.abs(L - ref).ravel(), np.abs(belt(w, Xr, Yr)[0] - ref)]
        px, py = np.r_[X.ravel(), Xr], np.r_[Y.ravel(), Yr]
        # belt between clamp nose and motor: what the motor must feed for a move, as a row (per mm X, per mm Y)
        run = (spans[1] + spans[2]).ravel()
        coef = np.linalg.lstsq(plane, run, rcond=None)[0]
        motor_row[w] = tuple(float(round(v, 6)) + 0.0 for v in coef[:2])
        side = 1 if w == "A" else -1
        cad = [G._path_len(G._belt_path(side * float(x), float(y) - P.NOZZLE_OFFSET_Y_FROM_BEAM, G.CLAMP_U, G.CLAMP_V, G.CLAMP_TURN_R))
               for x, y in zip(X.ravel(), Y.ravel())]
        diff = float(np.abs(np.array(cad) - L.ravel()).max())
        i = int(dev.argmax())
        out[w] = {"z_mm": z, "length_mm": ref, "max_deviation_mm": float(dev.max()), "worst_at_xy": [float(px[i]), float(py[i])],
                  "wrap_deg": {n: [round(float(np.degrees(v.min())), 6), round(float(np.degrees(v.max())), 6)] for n, v in zip(STATIONS[1:-1], map(np.asarray, wraps))},
                  "motor_teeth_engaged": float(np.degrees(np.min(wraps[2])) / 360 * P.SPECS["pulley_20t"]["teeth"]),
                  "motor_run_per_mm_xy": motor_row[w], "motor_run_nonlinearity_mm": float(np.abs(run - plane @ coef).max()), "cad_path_difference_mm": diff}
        g.add(f"belt_{w.lower()}_invariant", f"Belt {w} (Z {z:g}) length change over {dev.size:,} positions", dev.max() < BELT_TOL,
              f"{dev.max():.1e} mm", f"< {BELT_TOL:g} mm", f"{ref:.3f} mm long, {out[w]['motor_teeth_engaged']:.1f} teeth on the motor pulley")
        g.add(f"belt_{w.lower()}_cad_parity", f"Belt {w} length, this solver against the CAD path", diff < 1e-6, f"{diff:.1e} mm", "< 1e-6 mm")
    gap = P.BELT_UPPER_Z - P.BELT_LOWER_Z
    g.add("belt_planes", "Belts A and B run in separate planes", gap > P.BELT_W + 1, f"{gap:g} mm apart", f"> {P.BELT_W + 1:g} mm")

    # what a real build error does, and proof that the invariant check can fail
    e, mut = 0.2, {}
    for name in ("joint idler, motor side", "joint idler, far side", "motor", "front idler, far side"):
        ref = float(belt("A", P.NOMINAL_NOZZLE_X, P.NOMINAL_NOZZLE_Y, {name: (e, 0)})[0])
        dl = float(np.abs(belt("A", X, Y, {name: (e, 0)})[0] - ref).max())
        mut[name] = {"offset_x_mm": e, "length_change_mm": dl, "tension_change_n": M.BELT_EA * dl / ref}
    out["placement_errors"] = mut
    worst, least = max(mut, key=lambda k: mut[k]["length_change_mm"]), min(v["length_change_mm"] for v in mut.values())
    g.add("belt_check_can_fail", f"The length check notices a pulley {e} mm out of line", least > BELT_TOL, f"at least {least:.1e} mm", f"> {BELT_TOL:g} mm",
          f"worst is the {worst}: {mut[worst]['length_change_mm']:.4f} mm, {mut[worst]['tension_change_n']:.2f} N on {M.BELT_PRETENSION:g} N of tension")
    return out, motor_row


# =================================================================================================================
# 2. Motor directions
# =================================================================================================================
def check_motor_map(g: Gates, row: dict) -> dict:
    """Does each motor turn the belt that Klipper thinks it turns?

    A dir_pin flips the sign of a row. It cannot turn X+Y into X-Y, so a swapped pair cannot be cured with '!':
    the machine either mirrors one axis or exchanges X and Y.
    """
    print("\nMOTOR DIRECTIONS")
    with (ROOT / ev.WIRES).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    motors, matrix = {}, []
    for sock in ("X", "Y"):
        to = next(r["To"] for r in rows if r["From"] == sock)
        side = re.search(r"rear.?(left|right)", to, re.I).group(1).lower()
        w = "A" if (P.AB_MOTOR_A_XY[0] < 0) == (side == "left") else "B"
        ok = abs(row[w][0] * KLIPPER[sock][1] - row[w][1] * KLIPPER[sock][0]) < 1e-6      # same row up to sign
        motors[sock] = {"wired_to": to, "belt": w, "belt_needs": row[w], "klipper_sends": KLIPPER[sock], "match": ok}
        matrix.append(row[w])
    moves = {}
    for sx, sy in itertools.product((1, -1), repeat=2):          # every setting of the two dir_pins
        actual = np.linalg.solve(np.array(matrix), np.diag([sx, sy]) @ np.array([KLIPPER["X"], KLIPPER["Y"]]))
        moves[f"dir_x {sx:+d}, dir_y {sy:+d}"] = (np.round(actual, 6) + 0.0).tolist()
    good = [k for k, m in moves.items() if np.allclose(m, np.eye(2))]
    ok = all(m["match"] for m in motors.values()) and bool(good)

    def name(v):
        return "X+Y" if v[0] * v[1] > 0 else "X-Y"
    text = "; ".join(f"socket {s} sends {name(KLIPPER[s])} to {m['wired_to']}, whose belt needs {name(m['belt_needs'])}" for s, m in motors.items())
    g.add("motor_map", "Each Klipper stepper drives the belt it is meant to", ok, "matched" if ok else "motors swapped", "X+Y and X-Y on the right motors",
          text if ok else text + ". No '!' on a dir_pin cures this: one axis runs mirrored, or X and Y trade places. "
          "Swap the two motor plugs (W11, W12), or exchange the pins of [stepper_x] and [stepper_y] with their tmc2209 sections")
    return {"motors": motors, "commanded_to_actual_xy": moves, "working_dir_settings": good}


# =================================================================================================================
# 3. PTFE tube
# =================================================================================================================
def _shoot(p, n=120):
    """Integrate the elastica theta'' = a sin(theta) - b cos(theta) over unit length, starting straight up."""
    k0, a, b = p
    th, k, h = np.full(k0.size, math.pi / 2), k0.copy(), 1 / n
    x, z, km = np.zeros(k0.size), np.zeros(k0.size), np.abs(k0)

    def f(t):
        return a * np.sin(t) - b * np.cos(t)
    for _ in range(n):                       # Runge-Kutta 4
        l1 = f(th)
        t2, k2 = th + h / 2 * k, k + h / 2 * l1
        l2 = f(t2)
        t3, k3 = th + h / 2 * k2, k + h / 2 * l2
        l3 = f(t3)
        t4, k4 = th + h * k3, k + h * l3
        l4 = f(t4)
        x = x + h / 6 * (np.cos(th) + 2 * np.cos(t2) + 2 * np.cos(t3) + np.cos(t4))
        z = z + h / 6 * (np.sin(th) + 2 * np.sin(t2) + 2 * np.sin(t3) + np.sin(t4))
        th, k = th + h / 6 * (k + 2 * k2 + 2 * k3 + k4), k + h / 6 * (l1 + 2 * l2 + 2 * l3 + l4)
        km = np.maximum(km, np.abs(k))
    return np.array([th, x, z]), km


def _elastica(p, tx, tz):
    """Damped Newton on (start curvature, force x, force z) so that the tube ends pointing down at (tx, tz)."""
    want = np.array([-math.pi / 2, tx, tz])
    for _ in range(30):
        r, km = _shoot(p[:, None] + np.hstack([np.zeros((3, 1)), 1e-6 * np.eye(3)]))
        r = r - want[:, None]
        n = np.abs(r[:, 0]).max()
        if n < 1e-9:
            return p, float(km[0])
        step, lam = np.linalg.solve((r[:, 1:] - r[:, :1]) / 1e-6, r[:, 0]), 1.0
        while lam > 1 / 64 and np.abs(_shoot((p - lam * step)[:, None])[0][:, 0] - want).max() >= n:
            lam /= 2
        p = p - lam * step
    raise ArithmeticError("elastica did not converge")


def elastica_family(spans, dz: float, length: float) -> dict:
    """{horizontal span: (tightest radius, solution)}. Follows the solution outwards from a half circle."""
    p, d0 = np.array([-math.pi, 0.0, 0.0]), 2 / math.pi * length
    for s in np.linspace(0, 1, 8)[1:]:
        p, km = _elastica(p, 2 / math.pi, s * dz / length)
    pts = {d0: (length / km, p)}
    for end, h0 in ((max(spans) + 1, 12.0), (min(spans) - 1, -20.0)):
        d, cur, prev, h = d0, p, None, abs(h0)
        while (end - d) * h0 > 1e-9:
            step = math.copysign(min(h, abs(end - d)), h0)
            guess = cur if prev is None else cur + (cur - prev[1]) * step / (d - prev[0])
            try:
                q, km = _elastica(guess, (d + step) / length, dz / length)
            except (ArithmeticError, np.linalg.LinAlgError):
                h /= 2
                if h < 0.05:
                    raise
                continue
            prev, d, cur = (d, cur), d + step, q
            pts[d] = (length / km, q)
            h = min(h * 1.25, abs(h0))
    return dict(sorted(pts.items()))


def cad_curve(x: float, y: float):
    """(horizontal, height) of the tube the CAD draws, in its own vertical plane."""
    p0, p1 = (np.array(v.toTuple()) for v in A._tube_ends(x, y))
    d = math.hypot(*(p1 - p0)[:2])
    shape, k, _ = A.tube_shape(x, y)
    if shape == "bezier":
        t = np.linspace(0, 1, 200)
        w = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        return d * (w[2] + w[3]), sum(c * v for c, v in zip(w, (p0[2], p0[2] + k, p1[2] + k, p1[2])))
    top, a = max(p0[2], p1[2]) + k, np.linspace(math.pi, 0, 100)
    return np.r_[0, d / 2 + d / 2 * np.cos(a), d], np.r_[p0[2], top + d / 2 * np.sin(a), p1[2]]


def elastica_curve(p, length: float, z0: float, n=400):
    k0, a, b = p
    th, k, h, x, z = math.pi / 2, k0, 1 / n, [0.0], [0.0]
    for _ in range(n):                       # the midpoint rule is plenty for a drawing
        tm, km = th + h / 2 * k, k + h / 2 * (a * math.sin(th) - b * math.cos(th))
        x.append(x[-1] + h * math.cos(tm))
        z.append(z[-1] + h * math.sin(tm))
        th, k = th + h * km, k + h * (a * math.sin(tm) - b * math.cos(tm))
    return length * np.array(x), z0 + length * np.array(z)


def check_tube(g: Gates) -> tuple[dict, dict]:
    print("\nPTFE TUBE")
    X, Y = envelope_grid(15, 15)
    Zp = np.linspace(0, P.BUILD_Z, 5)
    # The bed moves in Z and the head does not, so nothing in the tube depends on Z. The grid still carries Z because
    # the requirement does; the five layers are equal by construction and the report says so.
    R = np.broadcast_to(np.array([A.tube_min_radius(float(x), float(y)) for x, y in zip(X.ravel(), Y.ravel())]).reshape(X.shape), (Zp.size, *X.shape))
    p0, p1 = A._tube_ends(0.0, 0.0)
    _k, j, i = np.unravel_index(int(R.argmin()), R.shape)
    wx, wy = float(X[j, i]), float(Y[j, i])

    extra = {"Y home, X min": (-P.BUILD_X / 2, A.Y_MAX), "Y home, X max": (P.BUILD_X / 2, A.Y_MAX), "X stop left, front": (-G.X_STOP, float(Y.min())), "probe dock": A.DOCK}
    span = np.hypot(X - p0.x, Y - p0.y)
    ex_span = {n: math.hypot(x - p0.x, y - p0.y) for n, (x, y) in extra.items()}
    fam = elastica_family([*span.ravel(), *ex_span.values()], p1.z - p0.z, A.TUBE_FREE_LEN)
    ds, rs = np.array(list(fam)), np.array([v[0] for v in fam.values()])
    E = np.interp(span, ds, rs)
    ej, ei = np.unravel_index(int(E.argmin()), E.shape)
    out = {"grid": [15, 15, 5], "free_length_mm": A.TUBE_FREE_LEN, "guide_end_mm": [p0.x, p0.y, p0.z], "collet_z_mm": p1.z,
           "z_effect": "none: the bed moves in Z, the head does not, so the five Z layers are identical",
           "cad_spline": {"min_radius_mm": float(R.min()), "worst_at_xy": [wx, wy], "worst_at_z": "any", "max_radius_mm": float(R.max())},
           "elastica": {"min_radius_mm": float(E.min()), "worst_at_xy": [float(X[ej, ei]), float(Y[ej, ei])], "max_radius_mm": float(E.max()),
                        "assumes": "naturally straight tube, both ends vertical, no weight, not tied to the umbilical"},
           "outside_print_area": {n: {"cad_mm": float(A.tube_min_radius(*map(float, extra[n]))), "elastica_mm": float(np.interp(ex_span[n], ds, rs))} for n in extra}}
    worst_all = min(min(v.values()) for v in out["outside_print_area"].values())

    keep, tol = A.TUBE_FREE_LEN, {}
    try:                                     # what if the tube is cut or seated short? changed in memory only
        for dl in range(-40, 41, 10):
            A.TUBE_FREE_LEN = keep + dl
            tol[dl] = min(A.tube_shape.__wrapped__(x, y)[2] for x, y in ((wx, wy), (P.BUILD_X / 2, float(Y.max()))))
    finally:
        A.TUBE_FREE_LEN = keep
    out["min_radius_mm_by_length_error_mm"] = tol
    short = next((-d for d in sorted(tol) if all(tol[q] >= BEND_MIN for q in tol if q >= d)), None)
    out["length_error_tolerated_mm"] = short

    g.add("ptfe_cad", f"Tube as drawn, tightest bend over {R.size} positions", R.min() >= BEND_MIN, f"{R.min():.1f} mm at X {wx:g}, Y {wy:g}, any Z", f">= {BEND_MIN:g} mm",
          f"still passes if the tube is {short} mm short, in steps of 10 mm" if short and short > 0 else "")
    g.add("ptfe_elastica", "Tube as an elastic rod, tightest bend", E.min() >= BEND_MIN, f"{E.min():.1f} mm at X {X[ej, ei]:g}, Y {Y[ej, ei]:g}", f">= {BEND_MIN:g} mm")
    g.add("ptfe_travel_limits", "Tightest bend at the home, stop and dock positions", worst_all >= BEND_MIN, f"{worst_all:.1f} mm", f">= {BEND_MIN:g} mm")
    near = min(fam, key=lambda d: abs(d - math.hypot(wx - p0.x, wy - p0.y)))
    order = np.argsort(span, axis=None)      # both curves depend only on the distance from the guide
    by_span = span.ravel()[order], np.minimum(R[0], E).ravel()[order]
    return out, {"R": np.minimum(R[0], E), "by_span": by_span, "guide": (p0.x, p0.y), "worst": (wx, wy), "cad": cad_curve(wx, wy), "ela": elastica_curve(fam[near][1], A.TUBE_FREE_LEN, p0.z)}


# =================================================================================================================
# 4. Drive envelope
# =================================================================================================================
def stress_program(cfg: P300Config) -> str:
    """G-code that joins all 8 corners of the print volume by all 28 straight lines, then prints the bed diagonals
    at the hotend's flow limit and reverses hard in the directions where one motor does all the work."""
    m = cfg.machine
    corners = list(itertools.product((0.0, m.bed_x), (0.0, m.bed_y), (0.0, m.bed_z)))
    f, fz = m.max_velocity * 60, m.max_z_velocity * 60
    o = ["; generated by verify/kinematic_envelope_sim.py for the simulator. Do not print: it drags the nozzle over the bed at Z0", "PRINT_START BED=60 EXTRUDER=220",
         "G90", "M83", f"M204 S{m.max_accel:g}", ";TYPE:Corners"]
    for a, b in itertools.combinations(corners, 2):
        o += [f"G0 X{p[0]:.3f} Y{p[1]:.3f} Z{p[2]:.3f} F{f:g}" for p in (a, b)]
    o += [";TYPE:Full-flow diagonals", f"G0 Z0.3 F{fz:g}"]
    e = 0.999 * m.max_volumetric_flow / m.filament_area / m.max_velocity
    for a, b in (((0, 0), (m.bed_x, m.bed_y)), ((0, m.bed_y), (m.bed_x, 0)), ((0, 0), (m.bed_x, 0)), ((0, 0), (0, m.bed_y))):
        o += [f"G0 X{a[0]:.3f} Y{a[1]:.3f} F{f:g}", f"G1 X{b[0]:.3f} Y{b[1]:.3f} E{e * math.dist(a, b):.5f} F{f:g}"]
    o += [";TYPE:Reversals"]
    for dx, dy in ((40, 40), (40, -40), (40, 0), (0, 40)):       # long enough to reach full speed between reversals
        for cx, cy in ((50, 50), (250, 250), (50, 250), (250, 50)):
            o.append(f"G0 X{cx} Y{cy} F{f:g}")
            o += [f"G0 X{cx + s * dx} Y{cy + s * dy} F{f:g}" for s in (1, -1) * 6]
    return "\n".join([*o, "PRINT_END", ""])


def replay(cfg: P300Config, source: str) -> tuple[dict, dict]:
    """Run a program through the interpreter and planner of p300_studio, then judge every move against the hardware."""
    m = cfg.machine
    an = GCodeAnalyzer(cfg).analyze(source.splitlines())
    mv = an.moves

    def col(k):
        return np.array([getattr(q, k) for q in mv], float)
    rx, ry, rz, re_ = np.array([q.ratios for q in mv]).T
    v, a, dist, kin = col("v_cruise"), col("a_limit"), col("distance"), col("kinematic")
    ramps = kin * ((v > col("v_start") + 1e-9) | (v > col("v_end") + 1e-9))      # moves that speed up or brake
    ax, ay = ramps * a * rx / 1e3, ramps * a * ry / 1e3                          # m/s2

    r = M.PULLEY_R * 1e-3
    vs = np.linspace(0, 700, 351)
    curve = np.array([M.pullout_torque(x * 1e-3 / r) for x in vs])               # N.m against belt speed
    drives = {}
    for name, s in (("stepper_x", 1), ("stepper_y", -1)):                         # X + Y and X - Y
        speed = kin * np.abs(rx + s * ry) * v
        # judged at the top speed of the move, where the motor is weakest, with friction against it
        force = np.abs((M.M_TOOL * ax + s * M.M_Y * ay) / 2 + M.M_ROTOR_EQ * (ax + s * ay)) + kin * M.F_FRICTION * np.abs(rx + s * ry) / 2
        need, have = force * r, np.interp(speed, vs, curve)
        drives[name] = {"speed": speed, "need": need, "have": have, "fos": np.where(need > 1e-6, have / np.maximum(need, 1e-9), np.inf)}
    rate = {n: d["speed"] * m.xy_steps_per_mm for n, d in drives.items()}
    rate["stepper_z"], rate["extruder"] = kin * np.abs(rz) * v * m.z_steps_per_mm, np.abs(re_) * v * m.e_steps_per_mm
    flow = kin * np.maximum(re_, 0) * v * m.filament_area
    worst = min(drives, key=lambda n: drives[n]["fos"].min())
    i = int(drives[worst]["fos"].argmin())
    ends = np.array([q.end for q in mv])
    pts = np.vstack([ends, [q.start for q in mv]])[np.r_[kin, kin] > 0]
    # follow the program in whole motor steps and convert back: catches a wrong or lossy transform
    spm = m.xy_steps_per_mm
    steps = np.round(np.cumsum(np.c_[rx + ry, rx - ry] * (dist * kin)[:, None], axis=0) * spm) / spm
    back = np.c_[steps.sum(1), steps[:, 0] - steps[:, 1]] / 2 + np.array(mv[0].start[:2])
    peak_xy = {n: float(d["speed"].max() / m.xy_rotation_distance * 60) for n, d in drives.items()}
    out = {
        "moves": len(mv), "motion_time_s": an.motion_time, "gcode_errors": [str(q) for q in an.errors],
        "xyz_min": pts.min(0).tolist(), "xyz_max": pts.max(0).tolist(),
        "peak_path_speed_mm_s": float((v * kin).max()), "peak_path_accel_mm_s2": float((a * ramps).max()),
        "peak_ax_mm_s2": float(np.abs(ax).max() * 1e3), "peak_ay_mm_s2": float(np.abs(ay).max() * 1e3),
        "peak_step_rate_hz": {n: float(q.max()) for n, q in rate.items()}, "peak_total_step_rate_hz": float(sum(rate.values()).max()),
        "peak_motor_rpm": {**peak_xy, "stepper_z": float((kin * np.abs(rz) * v).max() / m.z_travel_per_motor_rev * 60)},
        "peak_torque_needed_nm": float(max(d["need"].max() for d in drives.values())),
        "min_torque_factor": {"value": float(drives[worst]["fos"][i]), "motor": worst, "needed_nm": float(drives[worst]["need"][i]),
                              "available_nm": float(drives[worst]["have"][i]), "belt_speed_mm_s": float(drives[worst]["speed"][i]), "gcode_line": mv[i].line_number},
        "peak_flow_mm3_s": float(flow.max()), "extruded_mm3": an.extruded_volume,
        "motor_roundtrip_error_mm": float(np.abs(back - ends[:, :2])[kin > 0].max()),
    }
    return out, {"drives": drives, "vs": vs, "curve": curve, "flow": flow, "layer": np.array([q.layer for q in mv])}


def check_drive(g: Gates) -> tuple[dict, dict]:
    print("\nDRIVE ENVELOPE")
    cfg = P300Config.load(ROOT / "software/p300.yaml")
    m = cfg.machine
    text = stress_program(cfg)
    ev.write_atomic(STRESS, text)
    # the analysis can only tighten this limit
    mzv = {k: v["y"]["mzv"] for k, v in ev.load_json(ROOT / ev.METRICS)["fea_structural"]["shaper_max_accel_mm_s2"].items()}
    ay_lim = min(Y_ACCEL_LIMIT, mzv["base"], mzv["nozzle_front"])
    below = {k: v for k, v in mzv.items() if v < Y_ACCEL_LIMIT}
    out = {"limits": {"step_rate_hz": STEP_LIMIT, "rp2040_benchmark_hz": RP2040_STEPS_S, "torque_factor": TORQUE_FOS, "flow_mm3_s": m.max_volumetric_flow, "ay_mm_s2": ay_lim},
           "moving_mass_kg": {"x": M.M_TOOL, "y": M.M_Y}, "fea_variants_below_the_y_limit_mm_s2": below,
           "not_modelled": "input-shaper overshoot, pressure advance, mid-band motor resonance"}
    plots = {}
    for key, label, src in (("cube", "Sliced cube", CUBE.read_text(encoding="utf-8")), ("stress", "8-corner stress run", text)):
        r, plots[key] = replay(cfg, src)
        out[key] = r
        tf, hz, rpm = r["min_torque_factor"], r["peak_step_rate_hz"], r["peak_motor_rpm"]
        g.add(f"{key}_gcode", f"{label}: G-code errors in {r['moves']} moves", not r["gcode_errors"], len(r["gcode_errors"]), "0", "; ".join(r["gcode_errors"][:3]))
        g.add(f"{key}_steps", f"{label}: peak step rate, all motors together", r["peak_total_step_rate_hz"] <= STEP_LIMIT, f"{r['peak_total_step_rate_hz'] / 1e3:.1f} kHz",
              f"<= {STEP_LIMIT / 1e3:.0f} kHz", f"fastest A/B motor {max(hz['stepper_x'], hz['stepper_y']) / 1e3:.1f} kHz at {m.microsteps}x and "
              f"{max(rpm['stepper_x'], rpm['stepper_y']):.0f} rpm, Z {rpm['stepper_z']:.0f} rpm")
        g.add(f"{key}_torque", f"{label}: smallest A/B torque factor", tf["value"] >= TORQUE_FOS, f"{tf['value']:.2f}", f">= {TORQUE_FOS:g}",
              f"{tf['motor']} needs {tf['needed_nm']:.3f} of {tf['available_nm']:.3f} N.m at {tf['belt_speed_mm_s']:.0f} mm/s belt speed, line {tf['gcode_line']}")
        g.add(f"{key}_flow", f"{label}: peak melt flow", r["peak_flow_mm3_s"] <= m.max_volumetric_flow, f"{r['peak_flow_mm3_s']:.2f} mm3/s", f"<= {m.max_volumetric_flow:g} mm3/s")
        g.add(f"{key}_ay", f"{label}: peak Y acceleration", r["peak_ay_mm_s2"] <= ay_lim * (1 + 1e-9), f"{r['peak_ay_mm_s2']:.0f} mm/s2", f"<= {ay_lim:.0f} mm/s2")
        g.add(f"{key}_roundtrip", f"{label}: XY recovered from whole motor steps", r["motor_roundtrip_error_mm"] <= 1 / m.xy_steps_per_mm, f"{r['motor_roundtrip_error_mm']:.4f} mm",
              f"<= {1 / m.xy_steps_per_mm:g} mm (1 step)")
    s, box = out["stress"], [m.bed_x, m.bed_y, m.bed_z]
    g.add("stress_corners", "Stress run reaches all 8 corners of the CAD volume", np.allclose(s["xyz_min"], 0) and np.allclose(s["xyz_max"][0::2], box[0::2]) and s["xyz_max"][1] >= m.bed_y
          and box == [P.BUILD_X, P.BUILD_Y, P.BUILD_Z], f"{' x '.join(f'{q:g}' for q in s['xyz_max'])} mm", f"{P.BUILD_X:g} x {P.BUILD_Y:g} x {P.BUILD_Z:g} mm")
    fos = out["z_torque_factor"] = float(M.z_axis()["z_belt"]["motor_fos_eta30"])
    g.add("z_torque", "Z motor torque factor, lifting the full bed at top speed", fos >= TORQUE_FOS, f"{fos:.2f}", f">= {TORQUE_FOS:g}")
    return out, plots


# =================================================================================================================
# Plot
# =================================================================================================================
def plot(res: dict, tube: dict, runs: dict) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    blue, orange, ink, ink2 = "#257de0", "#f47230", "#191919", "#666666"
    ref = {"color": ink2, "lw": 1.5, "ls": (0, (6, 4))}
    fig, ax = plt.subplots(2, 3, figsize=(17, 9.8))
    fig.subplots_adjust(left=0.095, right=0.98, top=0.85, bottom=0.07, wspace=0.27, hspace=0.36)
    b, t, dr = res["belts"], res["ptfe"], res["drive"]
    bad = [r for r in res["gates"] if not r["pass"]]
    fig.text(0.02, 0.955, f"P300 kinematic envelope: {len(res['gates']) - len(bad)} of {len(res['gates'])} gates pass", fontsize=17, weight="semibold", color=ink)
    fig.text(0.02, 0.92, "Failing: " + "; ".join(f"{r['name'][0].lower()}{r['name'][1:]} ({r['measured']})" for r in bad) if bad else
             "Belts, filament tube and motors stay inside their limits over the whole print volume", fontsize=11.5, color=ink2)

    a = ax[0, 0]                             # belt length change
    rows = [("Belt A, as drawn", b["A"]["max_deviation_mm"], blue), ("Belt B, as drawn", b["B"]["max_deviation_mm"], blue)]
    rows += [(f"{k[0].upper()}{k[1:]}\n{v['offset_x_mm']} mm off", v["length_change_mm"], orange) for k, v in b["placement_errors"].items()]
    y = np.arange(len(rows))[::-1]
    a.scatter([v for _, v, _ in rows], y, s=90, color=[c for *_, c in rows], edgecolor="white", linewidth=1.5, zorder=4)
    a.set(xscale="log", xlim=(1e-14, 10), ylim=(-0.6, len(rows) - 0.05), xlabel="Largest length change over the bed (mm, log scale)")
    a.set_yticks(y, [k for k, *_ in rows])
    a.set_xticks([1e-12, 1e-9, 1e-6, 1e-3, 1])
    a.minorticks_off()
    a.axvline(BELT_TOL, **ref)
    a.text(BELT_TOL * 0.5, len(rows) - 0.42, f"Limit {BELT_TOL:g} mm", ha="right", color=ink2, fontsize=9)
    for yy, (_, v, _c) in zip(y, rows):
        a.text(v * 4, yy, f"{v:.0e}" if v < 1e-3 else f"{v:.3f}", va="center", fontsize=9, color=ink)
    a.grid(axis="y", visible=False)
    a.set_title("Belt length does not depend on position")

    a = ax[0, 1]                             # bend radius map
    gx, gy = envelope_grid(181, 181)
    gr = np.interp(np.hypot(gx - tube["guide"][0], gy - tube["guide"][1]), *tube["by_span"])
    pc = a.pcolormesh(gx, gy, gr, cmap=LinearSegmentedColormap.from_list("b", ["#0e3d7e", "#257de0", "#84b9f3", "#cce3fd"]), shading="gouraud", vmin=BEND_MIN)
    cs = a.contour(gx, gy, gr, levels=[60, 80, 100, 120, 140], colors="white", linewidths=1)
    a.clabel(cs, fontsize=8, fmt="%g")
    wx, wy = tube["worst"]
    a.plot(wx, wy, "o", ms=11, color=orange, mec="white", mew=2, clip_on=False, zorder=5)
    a.annotate(f"Tightest: {tube['R'].min():.0f} mm\nX {wx:g}, Y {wy:g}", (wx, wy), xytext=(60, 8), textcoords="offset points", color=ink, weight="semibold",
               bbox={"fc": "white", "ec": "none", "pad": 4})
    a.set(aspect="equal", xlabel="Nozzle X (mm)", ylabel="Nozzle Y (mm)")
    a.grid(visible=False)
    a.set_title(f"Filament tube bend radius, limit {BEND_MIN:g} mm")
    fig.colorbar(pc, ax=a, label="Smallest radius along the tube (mm)", fraction=0.046, pad=0.03)

    a = ax[0, 2]                             # tube at the worst position
    a.plot(*tube["cad"], color=blue, label=f"CAD curve, {t['cad_spline']['min_radius_mm']:.0f} mm")
    a.plot(*tube["ela"], color=orange, label=f"Elastic rod, {t['elastica']['min_radius_mm']:.0f} mm")
    x, z = tube["cad"]
    a.plot([x[0], x[-1]], [z[0], z[-1]], "o", ms=9, color=ink, mec="white", mew=2, zorder=5)
    a.annotate("Guide", (x[0], z[0]), xytext=(10, -4), textcoords="offset points")
    a.annotate("Extruder", (x[-1], z[-1]), xytext=(-10, -14), textcoords="offset points", ha="right")
    a.set(aspect="equal", xlabel="Distance from guide (mm)", ylabel="Height Z (mm)", xlim=(-30, x[-1] + 40), ylim=(330, None))
    a.legend(loc="lower center", title="Tightest bend")
    a.set_title("Tube shape at that position")

    a = ax[1, 0]                             # torque against speed
    vs, curve = runs["cube"]["vs"], runs["cube"]["curve"]
    a.plot(vs, curve, color=ink)
    a.plot(vs, curve / TORQUE_FOS, **ref)
    a.text(15, curve[0] + 0.007, "Motor pull-out torque at 24 V", fontsize=9)
    a.text(15, curve[0] / TORQUE_FOS + 0.007, f"Limit: pull-out / {TORQUE_FOS:g}", color=ink2, fontsize=9)
    for key, c, lab, zo in (("stress", orange, "8-corner stress run", 4), ("cube", blue, "Sliced cube", 3)):
        pts = np.vstack([np.c_[q["speed"], q["need"]] for q in runs[key]["drives"].values()])
        pts = np.unique(np.round(pts / [2, 1e-3]) * [2, 1e-3], axis=0)           # one dot per 2 mm/s and 1 mN.m
        a.scatter(*pts.T, s=30 if key == "stress" else 16, color=c, edgecolor="white", linewidth=0.5, label=lab, zorder=zo)
    a.set(xlim=(0, 600), ylim=(0, curve[0] * 1.2), xlabel="Belt speed (mm/s)", ylabel="Torque per motor (N·m)")
    a.legend(loc="upper right")
    a.set_title("Every move against the motor curve")

    a = ax[1, 1]                             # flow per layer
    lay, fl = runs["cube"]["layer"], runs["cube"]["flow"]
    ids = np.unique(lay[lay >= 0])
    a.plot(ids + 1, [fl[lay == k].max() for k in ids], color=blue, drawstyle="steps-mid")
    q = dr["limits"]["flow_mm3_s"]
    a.axhline(q, **ref)
    a.text(1, q + 0.5, f"Hotend limit {q:g} mm³/s", color=ink2, fontsize=9)
    a.set(xlabel="Layer", ylabel="Peak flow (mm³/s)", ylim=(0, q * 1.2), xlim=(0, len(ids) + 1))
    a.set_title("Melt flow while printing the cube")

    a = ax[1, 2]                             # share of each limit
    lim, names = dr["limits"], ["Step rate", "Torque", "Melt flow", "Y acceleration"]
    y = np.arange(len(names))[::-1]
    for off, key, c, lab in ((0.18, "cube", blue, "Sliced cube"), (-0.18, "stress", orange, "8-corner stress run")):
        r = dr[key]
        v = 100 * np.array([r["peak_total_step_rate_hz"] / lim["step_rate_hz"], lim["torque_factor"] / r["min_torque_factor"]["value"],
                            r["peak_flow_mm3_s"] / lim["flow_mm3_s"], r["peak_ay_mm_s2"] / lim["ay_mm_s2"]])
        a.barh(y + off, v, height=0.32, color=c, label=lab)
        for yy, w in zip(y + off, v):
            a.text(w + 1.5, yy, f"{w:.0f}%", va="center", fontsize=9, zorder=6, bbox={"fc": "white", "ec": "none", "pad": 1})
    a.axvline(100, **ref)
    a.set(xlim=(0, 119), ylim=(-0.5, 4.1), xlabel="Share of the limit used (%)")
    a.set_yticks(y, names)
    a.grid(axis="y", visible=False)
    a.legend(loc="upper left", ncol=2, borderaxespad=0.1)
    a.set_title("How much of each limit is used")
    tmp = ev.RESULTS / ".kinematic_envelope_audit.tmp.png"
    fig.savefig(tmp, dpi=140)
    plt.close(fig)
    tmp.replace(ev.RESULTS / "kinematic_envelope_audit.png")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-plot", action="store_true")
    a = ap.parse_args()
    ev.utf8_stdout()
    ev.RESULTS.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    inputs = ev.SOURCES["kinematic"].inputs
    before = ev.fingerprint(inputs)
    g, res = Gates(), {}
    res["belts"], row = check_belts(g)
    res["motor_map"] = check_motor_map(g, row)
    res["ptfe"], tube = check_tube(g)
    res["drive"], runs = check_drive(g)
    if ev.fingerprint(inputs) != before:
        g.add("inputs_stable", "Input files did not change during the run", False, "changed", "unchanged", "Somebody saved a CAD, firmware or G-code file meanwhile. Run again")
    bad = [r["id"] for r in g.rows if not r["pass"]]
    res = {"verdict": "FAIL" if bad else "PASS", "passed": len(g.rows) - len(bad), "total": len(g.rows), "failing": bad, "inputs_sha256": before, "gates": g.rows, **res}
    ev.write_atomic(ev.RESULTS / "kinematic_sim.json", json.dumps(res, indent=1) + "\n")
    if not a.no_plot:
        plot(res, tube, runs)
    print(f"\n{res['verdict']}: {res['passed']}/{res['total']} gates pass" + (f", failing: {', '.join(bad)}" if bad else "") + f"  ({time.perf_counter() - t0:.1f} s)")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
