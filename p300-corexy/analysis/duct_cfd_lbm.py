"""G0-300 part-cooling duct: 2D incompressible Navier-Stokes by lattice Boltzmann, on the real CAD cross-section.

Scheme     D2Q9, central-moment (cascaded) collision, Smagorinsky sub-grid viscosity, half-way bounce-back walls.
Geometry   duct_section.json: the CAD solids cut by the vertical plane through the nozzle axis along the right-hand jet
           (extract_section.py). s = distance from the nozzle axis, z = height above the nozzle tip, mm.
Lip angle  theta = 0 keeps the CAD passage. theta > 0 bends the last part down: the roof gets a wedge of slope theta that ends
           at the CAD mouth plane, and the floor is cut back so that the opening stays 4.05 mm normal to the jet.

Run:  python duct_cfd_lbm.py            full study
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import pickle
import time
from pathlib import Path

import llvmlite.binding as llvm
import numpy as np
from matplotlib.path import Path as Poly
from numba import njit

llvm.set_option("lbm", "--runtime-memory-check-threshold=512")      # let LLVM vectorise a loop over many arrays
HERE = Path(__file__).resolve().parent
RES = HERE / "results"
SEC = json.loads((HERE / "duct_section.json").read_text())
SEC_P = json.loads((HERE / "duct_section_p1_patch.json").read_text())      # a proposed redesign, not in this CAD: comparison case

U_JET, NU_AIR = 10.0, 1.53e-5            # m/s (assumed operating point), m2/s at 22 C
H_MOUTH = 4.05                           # mm, normal height of the CAD mouth
RE = U_JET * H_MOUTH * 1e-3 / NU_AIR
U_LB = 0.036                             # mean mouth velocity in lattice units
CS = 0.12                                # Smagorinsky constant
S_MOUTH, Z_FLOOR = 12.23, 2.95           # CAD mouth plane and floor lip in this section
S_IN = 20.5                              # inlet plane inside the passage
CAD_ROOF, CAD_FLOOR = ((12.23, 7.00), (21.87, 7.757)), ((12.23, 2.95), (21.87, 3.187))
CAD_ANGLE = 0.5 * sum(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) for a, b in (CAD_ROOF, CAD_FLOOR))   # mean slope of roof and floor
PATCH_ROOF, PATCH_FLOOR = [(18.80, 6.33), (22.80, 8.08), (30, 8.08)], [(18.80, 2.95), (21.516, 3.65), (21.517, 3.20), (30, 3.20)]
S_IN_P = 24.5
PATCH_ANGLE = 0.5 * (math.degrees(math.atan2(8.08 - 6.33, 4.0)) + math.degrees(math.atan2(0.70, 2.716)))
H_PATCH = 3.38 * math.cos(math.radians(PATCH_ANGLE))                        # same 46 mm2 per side through a wider, lower mouth
ZONE = (-2.0, 2.0, -2.0, -1.0)           # print zone: 4 mm wide, centred 1.5 mm below the tip

FLUID, WALL, INLET, OPEN, NOZZLE, SOCK = 0, 1, 2, 3, 4, 5
CX = np.array([0, 1, 0, -1, 0, 1, -1, -1, 1])
CY = np.array([0, 0, 1, 0, -1, 1, 1, -1, -1])
W = np.array([4 / 9] + [1 / 9] * 4 + [1 / 36] * 4)
OPP = np.array([0, 3, 4, 1, 2, 7, 8, 5, 6])


# ------------------------------------------------------------------------------------------------ geometry
def section_of(theta):
    """CAD section of a case, checked against the passage constants above."""
    sec, pts = (SEC_P, (*PATCH_ROOF[:2], *PATCH_FLOOR[:2])) if theta == "patch" else (SEC, (*CAD_ROOF, *CAD_FLOOR))
    duct = np.concatenate([np.array(p[0]) for p in sec["parts"]["duct"]])
    for x, z in pts:
        d = np.hypot(duct[:, 0] - x, duct[:, 1] - z).min()
        assert d < 0.06, f"CAD section moved: no duct corner near {(x, z)} (off by {d:.3f})"
    return sec


def angle(theta):
    return PATCH_ANGLE if theta == "patch" else CAD_ANGLE if theta == 0 else float(theta)


def passage(theta):
    return (PATCH_ROOF, PATCH_FLOOR) if theta == "patch" else lip(theta)


def lip(theta):
    """Roof and floor polylines of the passage, mouth to plenum."""
    if theta <= 0:
        return list(CAD_ROOF), list(CAD_FLOOR)
    t = math.radians(theta)
    zr = Z_FLOOR + H_MOUTH * math.cos(t)
    line = lambda c, s: c[0][1] + (c[1][1] - c[0][1]) * (s - c[0][0]) / (c[1][0] - c[0][0])  # noqa: E731
    slope = lambda c: (c[1][1] - c[0][1]) / (c[1][0] - c[0][0])  # noqa: E731
    sr = S_MOUTH + (line(CAD_ROOF, S_MOUTH) - zr) / (math.tan(t) - slope(CAD_ROOF))
    sf = S_MOUTH + H_MOUTH * math.sin(t)
    s2 = sf + max(line(CAD_FLOOR, sf) - Z_FLOOR, 0) / (math.tan(t) - slope(CAD_FLOOR))
    return [(S_MOUTH, zr), (sr, line(CAD_ROOF, sr)), CAD_ROOF[1]], [(sf, Z_FLOOR), (s2, line(CAD_FLOOR, s2)), CAD_FLOOR[1]]


def duct_polygon(theta):
    """Outer duct shape in the window, with the passage taken out."""
    roof, floor = passage(theta)
    ext = lambda c: [*c[:-1], c[-1], (31, c[-1][1])]  # noqa: E731
    return [(roof[0][0], 9.05), *ext(roof), *ext(floor)[::-1], (floor[0][0], 2.0), (32, 2.0), (32, 9.05)]


def build(theta, gap, dx, mirror=False, s0=-32.0, s1=26.0, z1=20.0):
    """Flag field with a one-cell rim, plus cell centres."""
    if mirror:
        s0, s1 = -30.0, 30.0                                            # same window on both sides
    nx, ny = int(round((s1 - s0) / dx)), int(round((z1 + gap) / dx))
    s = s0 + (np.arange(-1, nx + 1) + 0.5) * dx
    z = -gap + (np.arange(-1, ny + 1) + 0.5) * dx
    S, Z = np.meshgrid(s, z)
    fl = np.zeros(S.shape, np.int8)

    def stamp(ring, tag, a=None):
        p = np.c_[(S if a is None else a).ravel(), Z.ravel()]
        fl[Poly(np.array(ring)).contains_points(p).reshape(S.shape)] = tag

    parts = section_of(theta)["parts"]
    s_in = S_IN_P if theta == "patch" else S_IN
    for rings in [*parts["backplate"], *parts["klicky_mount"]]:
        if min(q[1] for q in rings[0]) < z1:
            if not (mirror and min(q[0] for q in rings[0]) < 0):
                stamp(rings[0], WALL)
    fl[(S > (22.3 if theta != "patch" else 17.2)) & (Z > 8.5)] = WALL                       # behind the backplate section: no flow path in this plane
    for n in ("heatbreak", "ceramic_heater"):
        for rings in parts[n]:
            stamp(rings[0], NOZZLE)
    for rings in parts["silicone_sock"]:
        stamp(rings[0], SOCK)
    for rings in parts["nozzle"]:
        stamp(rings[0], NOZZLE)
    fl[(abs(S) < 1.0) & (Z > 2.0) | (abs(S) < 0.25) & (Z > 0)] = NOZZLE     # filament path
    for a in ([S, -S] if mirror else [S]):
        stamp(duct_polygon(theta), WALL, a)
        roof, floor = passage(theta)
        ins = (a > s_in) & (Z < np.interp(a, *zip(*roof))) & (Z > np.interp(a, *zip(*floor)))
        fl[ins] = INLET
        if mirror:
            fl[(a > 11.7) & (Z > 8.9)] = WALL
    fl[:, 0] = np.where(fl[:, 0] == FLUID, OPEN, fl[:, 0])
    fl[:, -1] = np.where(fl[:, -1] == FLUID, OPEN, fl[:, -1])
    fl[-1] = np.where(fl[-1] == FLUID, OPEN, fl[-1])
    fl[0] = WALL
    return fl, s, z


# ------------------------------------------------------------------------------------------------ solver
def links(fl):
    """Every (wall cell, direction) pair that feeds a fluid cell. Each one gets the bounced value written into it before
    streaming, so the main loop needs no branches."""
    out = []
    for q in range(1, 9):
        j, i = np.where(fl[1:-1, 1:-1] == FLUID)
        j, i = j + 1, i + 1
        jj, ii = j - CY[q], i - CX[q]
        t = fl[jj, ii]
        m = t != FLUID
        out.append(np.c_[np.full(m.sum(), q), np.full(m.sum(), OPP[q]), j[m], i[m], jj[m], ii[m], t[m]])
    return np.concatenate(out).astype(np.int64)


@njit(cache=True)
def boundary(f, lk, ub, F):
    """Half-way bounce-back; ub = 6 w (c . u_wall) for inlet and lid links; pressure anti-bounce-back on open sides.
    F collects the force of the fluid on the sock (x, z) and on the nozzle (x, z)."""
    F[:] = 0.0
    for n in range(lk.shape[0]):
        q, o, j, i, jj, ii, t = lk[n]
        if t == 3:
            r, mx, my = 1.0, 0.0, 0.0
            for k in range(9):
                r += f[k, j, i]
                mx += CX[k] * f[k, j, i]
                my += CY[k] * f[k, j, i]
            u, v = mx / r, my / r
            c = min(1.0, 0.06 / (math.sqrt(u * u + v * v) + 1e-12))         # open sides only: a vortex core may not drive the edge
            u, v = u * c, v * c
            cu = CX[q] * u + CY[q] * v
            f[q, jj, ii] = -f[o, j, i] + 2 * W[q] * (4.5 * cu * cu - 1.5 * (u * u + v * v))
        else:
            f[q, jj, ii] = f[o, j, i] + ub[n]
            if t >= 4:
                k = 0 if t == 5 else 2
                m = f[o, j, i] + f[q, jj, ii]
                F[k] += m * CX[o]
                F[k + 1] += m * CY[o]


@njit(cache=True, fastmath={"contract", "arcp", "nsz", "reassoc"}, error_model="numpy")
def collide(f, g, mask, nu, cs2, U, V, R):
    """Pull-stream and central-moment collision. f, g hold f_i - w_i. Works on row views so that LLVM can vectorise it."""
    ny, nx = mask.shape
    n = nx - 2
    for j in range(1, ny - 1):
        a0, a1, a2, a3, a4 = f[0, j, 1:-1], f[1, j, :-2], f[2, j - 1, 1:-1], f[3, j, 2:], f[4, j + 1, 1:-1]
        a5, a6, a7, a8 = f[5, j - 1, :-2], f[6, j - 1, 2:], f[7, j + 1, 2:], f[8, j + 1, :-2]
        b0, b1, b2, b3, b4 = g[0, j, 1:-1], g[1, j, 1:-1], g[2, j, 1:-1], g[3, j, 1:-1], g[4, j, 1:-1]
        b5, b6, b7, b8 = g[5, j, 1:-1], g[6, j, 1:-1], g[7, j, 1:-1], g[8, j, 1:-1]
        mk, nn, uo, vo, ro = mask[j, 1:-1], nu[j, 1:-1], U[j, 1:-1], V[j, 1:-1], R[j, 1:-1]
        for i in range(n):
            h1, h2, h3, h4, h5, h6, h7, h8 = a1[i], a2[i], a3[i], a4[i], a5[i], a6[i], a7[i], a8[i]
            s5 = h5 + h6 + h7 + h8
            r = 1.0 + a0[i] + h1 + h2 + h3 + h4 + s5
            ir = 1.0 / r
            mx = h1 - h3 + h5 - h6 - h7 + h8
            my = h2 - h4 + h5 + h6 - h7 - h8
            u, v = mx * ir, my * ir
            u2, v2 = u * u, v * v
            c20 = h1 + h3 + s5 + 1 / 3 - r * u2
            c02 = h2 + h4 + s5 + 1 / 3 - r * v2
            c11 = h5 - h6 + h7 - h8 - mx * v
            a, b = c20 - r / 3, c02 - r / 3
            t0 = 3 * nn[i] + 0.5
            Q = math.sqrt(2 * (a * a + b * b + 2 * c11 * c11))
            om = 2 / (t0 + math.sqrt(t0 * t0 + 18 * cs2 * Q * ir))          # Smagorinsky relaxation rate
            N = (1 - om) * (c20 - c02) * 0.5
            c11 = c11 * (1 - om)
            c20, c02 = r / 3 + N, r / 3 - N                                 # third and higher central moments go to equilibrium
            m20, m02, m11 = c20 + r * u2, c02 + r * v2, c11 + mx * v
            m21 = 2 * u * c11 + v * c20 + mx * u * v
            m12 = 2 * v * c11 + u * c02 + my * u * v
            m22 = r / 9 + u2 * c02 + v2 * c20 + 4 * u * v * c11 + r * u2 * v2
            k = mk[i]
            b0[i] = k * (r - m20 - m02 + m22 - 4 / 9)
            b1[i] = k * (0.5 * (mx + m20 - m12 - m22) - 1 / 9)
            b3[i] = k * (0.5 * (-mx + m20 + m12 - m22) - 1 / 9)
            b2[i] = k * (0.5 * (my + m02 - m21 - m22) - 1 / 9)
            b4[i] = k * (0.5 * (-my + m02 + m21 - m22) - 1 / 9)
            b5[i] = k * (0.25 * (m11 + m21 + m12 + m22) - 1 / 36)
            b6[i] = k * (0.25 * (-m11 + m21 - m12 + m22) - 1 / 36)
            b7[i] = k * (0.25 * (m11 - m21 - m12 + m22) - 1 / 36)
            b8[i] = k * (0.25 * (-m11 - m21 + m12 + m22) - 1 / 36)
            uo[i], vo[i], ro[i] = k * u, k * v, r


@njit(cache=True)
def peak(U, V):
    m = 0.0
    for j in range(U.shape[0]):
        for i in range(U.shape[1]):
            m = max(m, U[j, i] ** 2 + V[j, i] ** 2)
    return m


@njit(cache=True)
def accumulate(U, V, rho, A):
    for j in range(U.shape[0]):
        for i in range(U.shape[1]):
            u, v = U[j, i], V[j, i]
            A[0, j, i] += u
            A[1, j, i] += v
            A[2, j, i] += math.sqrt(u * u + v * v)
            A[3, j, i] += rho[j, i]


def simulate(theta, gap=3.0, dx=0.15, re=RE, steps=200000, warm=20000, mirror=False, inflow=U_LB, cs=CS):
    """theta: 0 = CAD, > 0 = bent lip, "patch" = the proposed redesign. Velocities are returned in units of the mean mouth velocity."""
    fl, s, z = build(theta, gap, dx, mirror)
    ny, nx = fl.shape
    roof, floor = passage(theta)
    s_in, h_m = (S_IN, H_MOUTH) if theta != "patch" else (S_IN_P, H_PATCH)
    H = H_MOUTH / dx
    S, Z = np.meshgrid(s, z)
    d = np.minimum(np.minimum((S - s[0]) / 8, (s[-1] - S) / (8 if mirror else 4)), (z[-1] - Z) / 4)
    nu = inflow * H / re + 0.20 * np.clip(1 - d, 0, 1) ** 2      # sponge: last 8 mm downstream, 4 mm elsewhere. Swallows leaving vortices
    # inlet: flat, turbulent-like profile. Flux = normal mouth height x mean mouth velocity
    lk = links(fl)
    a = np.abs(S) if mirror else S
    lo, hi = np.interp(a, *zip(*floor)), np.interp(a, *zip(*roof))
    prof = 1 - np.abs(2 * np.clip((Z - lo) / (hi - lo), 0, 1) - 1) ** 8
    c = np.argmin(abs(s - (s_in + dx)))
    m = fl[:, c] == INLET
    uw = -np.where(S > 0, 1, -1) * prof * inflow * (h_m / dx) / prof[m, c].sum()
    ub0 = 6 * W[lk[:, 0]] * CX[lk[:, 0]] * uw[lk[:, 4], lk[:, 5]] * (lk[:, 6] == INLET)
    f = np.zeros((9, ny, nx), np.float32)                                   # f_i - w_i in single precision, arithmetic in double
    g = f.copy()
    U, V, R = np.zeros((ny, nx)), np.zeros((ny, nx)), np.ones((ny, nx))
    mask, A, F = (fl == FLUID) * 1.0, np.zeros((4, ny, nx)), np.zeros(4)
    hist, um2, n, ramp = np.zeros((steps, 4)), 0.0, 0, 3000
    zb = np.where((s > ZONE[0]) & (s < ZONE[1]))[0], np.where((z > ZONE[2]) & (z < ZONE[3]))[0]
    zs = (slice(zb[1][0], zb[1][-1] + 1), slice(zb[0][0], zb[0][-1] + 1)) if len(zb[1]) and gap > 2 else None
    zu, fast = [], None
    for k in range(steps):
        boundary(f, lk, ub0 * (0.5 - 0.5 * math.cos(math.pi * k / ramp)) if k < ramp else ub0, F)
        collide(f, g, mask, nu, cs * cs, U, V, R)
        f, g = g, f
        hist[k] = F
        if k % 20 == 0:
            now = peak(U, V)
            if fast is None and not now < 0.2 ** 2 / 3:
                w = np.where(np.isfinite(U), U * U + V * V, 9.0) * mask
                j, i = np.unravel_index(w.argmax(), w.shape)
                fast = f"first above Mach 0.2 at step {k}, s = {s[i]:.1f}, z = {z[j]:.1f}"
            um2 = max(um2, now)
            if not np.isfinite(R[mask > 0]).all():
                raise FloatingPointError(f"diverged at step {k}; {fast}")
        if k >= warm and k % 10 == 0:
            accumulate(U, V, R, A)
            n += 1
            if zs:
                zu.append(-U[zs].mean() / inflow)
    A /= n
    fluid = fl == FLUID
    A[:, ~fluid] = np.nan
    um, vm, sp = A[0] / inflow, A[1] / inflow, A[2] / inflow
    box = lambda b: fluid & (S > b[0]) & (S < b[1]) & (Z > b[2]) & (Z < b[3])  # noqa: E731
    col = lambda x: int(np.argmin(abs(s - x)))  # noqa: E731
    q = 0.5 * inflow ** 2 * H                                               # jet dynamic pressure x 4.05 mm
    fm = hist[warm:].mean(0) / q
    sem = lambda x: float(np.std([b.mean() for b in np.array_split(np.asarray(x), 6)], ddof=1) / math.sqrt(6))  # noqa: E731   6 time blocks
    zone, c = box(ZONE), col(10.0)
    jet = fluid[:, c] & (z < 8.9) & (um[:, c] < -0.25)                      # jet core, half way from the CAD mouth to the sock
    ang = math.degrees(math.atan2(np.sum(um[jet, c] * vm[jet, c]), np.sum(um[jet, c] ** 2))) if jet.any() else None
    under = fluid[:, col(8.3)] & (z < 3.6)
    ip = col(s_in - 1.0)
    row = fluid[:, ip] & (z > 3.0) & (z < 8.1)
    res = {"case": "cad" if theta == 0 else "patch" if theta == "patch" else f"lip {theta:g}", "lip_angle_deg": angle(theta), "surface_gap_mm": gap, "dx_mm": dx,
           "reynolds": re, "two_opposed_jets": mirror, "smagorinsky": cs, "lattice_velocity": inflow,
           "zone_mean_velocity": float(np.hypot(np.nanmean(um[zone]), np.nanmean(vm[zone]))) if zone.any() else None,
           "zone_mean_speed": float(np.nanmean(sp[zone])) if zone.any() else None,
           "zone_velocity_std_error": sem(zu) if zs else None, "sock_force_std_error": sem(hist[warm:, 0] / q),
           "surface_speed_duct_side": float(np.nanmean(sp[box((1.0, 6.0, -gap, -gap + 1.0))])),
           "sock_force_toward_nozzle": float(-fm[0]), "sock_force_total": float(np.hypot(fm[0], fm[1])), "nozzle_force_toward_far_side": float(-fm[2]),
           "flow_under_sock_edge": float(-np.nansum(um[under, col(8.3)]) / H), "jet_angle_down_at_s10_deg": ang,
           "supply_static_pressure": float(np.nanmean((A[3][row, ip] - 1) / 3) / (0.5 * inflow ** 2)),
           "max_mach": float(math.sqrt(3 * um2)), "fast_cell": fast, "nan_cells": int(np.isnan(U[fluid]).sum()), "steps": steps}
    return res, dict(s=s, z=z, u=um.astype(np.float32), v=vm.astype(np.float32), sp=sp.astype(np.float32), p=((A[3] - 1) / 3 / (0.5 * inflow ** 2)).astype(np.float32), fl=fl)


# ------------------------------------------------------------------------------------------------ verification
GHIA_Y = np.array([.9766, .9688, .9609, .9531, .8516, .7344, .6172, .5, .4531, .2813, .1719, .1016, .0703, .0625, .0547])
GHIA_U = np.array([.65928, .57492, .51117, .46604, .33304, .18719, .05702, -.06080, -.10648, -.27805, -.38289, -.29730, -.22220, -.20196, -.18109])


def cavity(n=128, re=1000.0, u=0.08, turnovers=100):
    """Lid-driven cavity against Ghia, Ghia and Shin (1982), Re 1000. Same kernel, sub-grid model off."""
    fl = np.zeros((n + 2, n + 2), np.int8)
    fl[0] = fl[:, 0] = fl[:, -1] = WALL
    fl[-1] = INLET
    lk = links(fl)
    ub = 6 * W[lk[:, 0]] * CX[lk[:, 0]] * u * (lk[:, 6] == INLET)
    f = np.zeros((9, n + 2, n + 2), np.float32)
    g, F = f.copy(), np.zeros(4)
    U, V, R = np.zeros(fl.shape), np.zeros(fl.shape), np.ones(fl.shape)
    mask, nu = (fl == 0) * 1.0, np.full(fl.shape, u * n / re)
    for _ in range(int(turnovers * n / u)):
        boundary(f, lk, ub, F)
        collide(f, g, mask, nu, 0.0, U, V, R)
        f, g = g, f
    y = (np.arange(n) + 0.5) / n
    e = np.interp(GHIA_Y, y, 0.5 * (U[1:-1, n // 2] + U[1:-1, n // 2 + 1]) / u) - GHIA_U
    return {"case": f"lid-driven cavity, Re 1000, {n} x {n}, against Ghia et al. 1982 (15 points)", "rms_error_of_lid_speed": float(np.sqrt(np.mean(e ** 2))),
            "max_error_of_lid_speed": float(np.abs(e).max())}


def rays(theta, n=200):
    """Straight-ray check in this section, for comparison with docs/AUDIT_WAVE3_TOOLHEAD.md (3D: sock 78 %, nozzle 13 %)."""
    roof, floor = passage(theta)
    a, b = np.array(roof[0]), np.array(floor[0])
    ta, tb = [math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]) for c in (roof, floor)]
    hits = {"sock": 0, "nozzle": 0, "surface or passes under": 0}
    parts = section_of(theta)["parts"]
    shapes = {"sock": [Poly(np.array(r[0])) for r in parts["silicone_sock"]], "nozzle": [Poly(np.array(r[0])) for r in parts["nozzle"]]}
    for k in range(n):
        w = (k + 0.5) / n
        p, t = a + (b - a) * w, math.tan(ta + (tb - ta) * w)
        x = np.linspace(p[0], -9, 2500)
        pts = np.c_[x, p[1] - (p[0] - x) * t]
        first = {m: min((int(np.argmax(i)) for i in (q.contains_points(pts) for q in v) if i.any()), default=10 ** 9) for m, v in shapes.items()}
        m = min(first, key=first.get)
        hits[m if first[m] < 10 ** 9 else "surface or passes under"] += 1
    return {k: v / n for k, v in hits.items()}


# ------------------------------------------------------------------------------------------------ study
ANGLES = [0, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70]
FINE, HALF = (("dx", 0.10), ("steps", 150000), ("warm", 30000)), (("steps", 100000),)
CLEAN = 0.05                             # a lip counts as clear of the heater when under 5 % of the jet turns up along the sock
CACHE = RES / "_runs2.pkl"


def run_all(jobs, done, workers):
    """Run the missing jobs in parallel and keep every result on disk."""
    todo = [j for j in jobs if j not in done]
    t0 = time.time()
    with mp.Pool(workers) as pool:
        for j, r, F in pool.imap_unordered(job, todo):
            done[j] = (r, F)
            print(f"[{time.time() - t0:5.0f}s] {j}: " + " ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in r.items()), flush=True)
            with open(CACHE, "wb") as fh:
                pickle.dump(done, fh)


def job(j):
    t = time.time()
    if isinstance(j, str):
        r, F = cavity(), None
    else:
        th, gap, kw = j
        kw, q = {"steps": 200000, "warm": 20000, **dict(kw)}, 0.78 if th != "patch" and th >= 30 else 1.0
        while True:                                                           # slower lattice, same physical time, until every eddy stays below Mach 0.148
            r, F = simulate(th, gap, **{**kw, "inflow": U_LB * q, "steps": int(kw["steps"] / q), "warm": int(kw["warm"] / q)})
            if r["max_mach"] <= 0.148:
                break
            print(j, f"Mach {r['max_mach']:.3f}, repeated slower", flush=True)
            q *= 0.93 * 0.148 / r["max_mach"]
    r["wall_time_s"] = round(time.time() - t, 1)
    return j, r, F


def derive(r, F):
    """From the averaged field. What the heater sees of the jet: flow turned up between sock and duct (through z = 8.5, share of the jet) and
    mean speed in the 1 mm layer on the duct-facing side of the sock. Net force is no measure of this: suction from fast air under the
    sock adds to it. Then the total pressure the passage needs, 1 mm inside the inlet plane, in units of the jet dynamic pressure."""
    s, z, dx = F["s"], F["z"], r["dx_mm"]
    j = int(np.argmin(abs(z - 8.5)))
    up = (s > 8.3) & (s < 12.3)
    S, Z = np.meshgrid(s, z)
    r["flow_turned_up_along_sock"] = float(np.nansum(F["v"][j, up]) * dx / H_MOUTH)
    r["speed_on_sock_face"] = float(np.nanmean(F["sp"][(S > 8.35) & (S < 9.3) & (Z > 4.6) & (Z < 8.9)]))
    i = int(np.argmin(abs(s - ((S_IN_P if r["case"] == "patch" else S_IN) - 1.0))))
    m = (z > 2.9) & (z < 8.2) & np.isfinite(F["u"][:, i])
    u, v = F["u"][m, i].astype(float), F["v"][m, i].astype(float)
    r["supply_total_pressure"] = r["supply_static_pressure"] + float(np.sum(u * (u * u + v * v)) / np.sum(u))


def equal_supply(r, ref):
    """Print-zone velocity if the blower holds the supply pressure of the reference run instead of its flow."""
    return r["zone_mean_velocity"] * math.sqrt(ref["supply_total_pressure"] / r["supply_total_pressure"])


def pick(done):
    """Among lips clear of the heater: highest print-zone velocity at equal supply pressure. Ties (two standard errors) go to the smallest bend."""
    for r, F in done.values():
        if F is not None:
            derive(r, F)
    ref = done[(0, 3.0, ())][0]
    for a in [*ANGLES, "patch"]:
        r = done[(a, 3.0, ())][0]
        r["zone_velocity_equal_supply"] = equal_supply(r, ref)
        r["zone_velocity_equal_supply_std_error"] = r["zone_velocity_std_error"] * r["zone_velocity_equal_supply"] / r["zone_mean_velocity"]
    c = [done[(a, 3.0, ())][0] for a in ANGLES if a and done[(a, 3.0, ())][0]["flow_turned_up_along_sock"] < CLEAN]
    v, e = "zone_velocity_equal_supply", "zone_velocity_equal_supply_std_error"
    top = max(c, key=lambda r: r[v])
    tie = [r for r in c if top[v] - r[v] <= 2 * math.hypot(r[e], top[e])]
    return min(tie, key=lambda r: r["lip_angle_deg"]), [r["lip_angle_deg"] for r in tie], top["lip_angle_deg"]


def report(done):
    """duct_cfd_metrics.json and the averaged fields for the figure."""
    best, tie, top = pick(done)
    b, fine, half = int(best["lip_angle_deg"]), FINE, HALF
    runs = [r for k, (r, _) in done.items() if not isinstance(k, str)]
    cad, new, pat = (done[(k, 3.0, fine)][0] for k in (0, b, "patch"))
    ch = lambda k: 100 * (new[k] / cad[k] - 1)  # noqa: E731
    pair = lambda kw: (done[(0, 3.0, kw)][0], done[(b, 3.0, kw)][0])  # noqa: E731
    match = []
    for name, kw in (("grid 0.10 mm", fine), ("grid 0.15 mm", ()), ("Re 1300", (("re", 1300.0), *half)), ("Re 5300", (("re", 5300.0), *half)), ("two opposed jets", (("mirror", True), *half))):
        o, n = pair(kw)
        row = {"setting": name, "flow_turned_up_along_sock": [o["flow_turned_up_along_sock"], n["flow_turned_up_along_sock"]], "speed_on_sock_face": [o["speed_on_sock_face"], n["speed_on_sock_face"]]}
        if name != "two opposed jets":                                        # there the jets cancel in the middle: mean velocity is zero by symmetry
            row |= {"print_zone_velocity_change_pct": 100 * (n["zone_mean_velocity"] / o["zone_mean_velocity"] - 1),
                    "print_zone_velocity_equal_supply_change_pct": 100 * (equal_supply(n, o) / o["zone_mean_velocity"] - 1)}
        match.append(row)
    F = done[(b, 3.0, fine)][1]
    S, Z = np.meshgrid(F["s"], F["z"])
    tot = F["p"] + F["u"] ** 2 + F["v"] ** 2
    zone = (S > ZONE[0]) & (S < ZONE[1]) & (Z > ZONE[2]) & (Z < ZONE[3])
    bern = {"case": f"lip {b}, dx 0.10", "print_zone_static_pressure": float(np.nanmean(F["p"][zone])), "highest_total_pressure_in_supply": float(np.nanmax(tot[(abs(S - S_IN + 1) < 0.1) & (Z > 2.9) & (Z < 8.2)])),
            "highest_total_pressure_downstream": float(np.nanmax(tot[(S < 12) & (S > -15)]))}
    M = {"geometry": {"source": "p300-corexy/cad/toolhead.py, cut by extract_section.py", "cad_exit_angle_deg": CAD_ANGLE, "mouth_height_mm": H_MOUTH,
                      "mouth_z_above_tip_mm": [Z_FLOOR, 7.0], "sock_bottom_z_above_tip_mm": 3.6, "sock_radius_mm": 8.3, "print_zone_s_z_mm": ZONE, "surface_below_tip_mm": 3.0},
         "flow": {"jet_speed_m_s": U_JET, "jet_speed_basis": "assumed, 0.93 l/s through 92.6 mm2. Results are ratios to this speed", "reynolds_mouth_height": RE,
                  "method": "D2Q9 central-moment lattice Boltzmann, Smagorinsky 0.12, half-way bounce-back"},
         "recommendation": {"lip_angle_deg": b, "delta_theta_deg": b - CAD_ANGLE, "statistically_tied_angles_deg": tie, "highest_mean_angle_deg": top,
                            "rule": "lips with under 5 % of the jet turned up along the sock; of those, highest print-zone velocity at equal supply pressure; ties within two standard errors go to the smallest bend",
                            "print_zone_velocity_equal_supply_m_s": equal_supply(new, cad) * U_JET, "print_zone_velocity_equal_supply_change_pct": 100 * (equal_supply(new, cad) / cad["zone_mean_velocity"] - 1),
                            "supply_total_pressure_change_pct": ch("supply_total_pressure"),
                            "flow_turned_up_along_sock": [cad["flow_turned_up_along_sock"], new["flow_turned_up_along_sock"]],
                            "print_zone_velocity_m_s": [cad["zone_mean_velocity"] * U_JET, new["zone_mean_velocity"] * U_JET], "print_zone_velocity_change_pct": ch("zone_mean_velocity"),
                            "print_zone_velocity_std_error_m_s": [cad["zone_velocity_std_error"] * U_JET, new["zone_velocity_std_error"] * U_JET],
                            "flow_turned_up_along_sock_change_pct": ch("flow_turned_up_along_sock"), "speed_on_sock_face_change_pct": ch("speed_on_sock_face"), "sock_net_force_change_pct": ch("sock_force_total"), "surface_speed_duct_side_change_pct": ch("surface_speed_duct_side"),
                            "flow_under_sock_change_pct": ch("flow_under_sock_edge"), "jet_angle_down_at_s10_deg": [cad["jet_angle_down_at_s10_deg"], new["jet_angle_down_at_s10_deg"]]},
         "cad": cad, "recommended": new, "proposed_patch_p1_cad_fixes": pat,
         "straight_rays": {"cad": rays(0), "recommended": rays(b), "proposed_patch": rays("patch"), "audit_wave3_3d_cad": {"sock": 0.78, "nozzle": 0.13}},
         "sweep": [done[(a, 3.0, ())][0] for a in ANGLES],
         "robustness": {"cad_against_recommended_at_matched_settings": match, "same_case_at_two_lattice_velocities": json.loads((HERE / "duct_lattice_velocity_repeat.json").read_text()), "grid": [done[(k, 3.0, kw)][0] for k in (0, b) for kw in ((), fine)],
                        "reynolds": [done[(k, 3.0, kw)][0] for k in (0, b) for kw in ((("re", 1300.0), *half), (), (("re", 5300.0), *half))],
                        "two_opposed_jets": [done[(k, 3.0, (("mirror", True), *half))][0] for k in (0, b, "patch")]},
         "verification": {"cavity": done["cavity"][0], "total_pressure_check": bern, "max_mach_any_run": max(r["max_mach"] for r in runs),
                          "nan_cells_any_run": sum(r["nan_cells"] for r in runs), "runs": len(runs), "lattice_updates": float(sum(r["steps"] * ((60 if r["two_opposed_jets"] else 58) / r["dx_mm"]) * (23 / r["dx_mm"]) for r in runs))},
         "limits": ["If the two jets meet head-on (two_opposed_jets) the steep lip puts more air on the sock than the CAD duct does: the relief depends on air leaving sideways. Test in 3D or on a printed duct before release",
                    "Standard errors cover one run. The same case repeated at another lattice velocity moved by up to 6 %, and 45 deg flipped between clear of the sock and partly attached to it",
                    "2D slice: air cannot go round the sock or the nozzle sideways. This flatters the CAD duct most and exaggerates the size of the large eddies",
                    "The two jets really meet at 65 deg in plan; the slice sees one of them. two_opposed_jets is the other extreme",
                    "Mouth speed is assumed, not measured. No blower curve: sweep values are at equal flow, and the equal-supply values assume the blower holds pressure at the duct inlet. The truth lies between the two",
                    "The surface is 3 mm below the tip, so that a zone 1.5 mm below it is open air (bridges, thin parts). With the nozzle on the surface the slice is sealed and 2D says nothing"]}
    (RES / "duct_cfd_metrics.json").write_text(json.dumps(M, indent=2))
    out = {}
    for tag, k in (("cad", 0), ("new", b), ("patch", "patch")):
        F = done[(k, 3.0, fine)][1]
        out |= {f"{tag}_{n}": F[n] for n in ("s", "z", "u", "v", "sp")}
        out[f"{tag}_duct"] = np.array(duct_polygon(k))
    np.savez_compressed(RES / "duct_fields.npz", **out)
    print(json.dumps({k: M[k] for k in ("recommendation", "straight_rays", "verification")}, indent=1))


def main(workers=7):
    done = pickle.loads(CACHE.read_bytes()) if CACHE.exists() else {}
    done = {k: v for k, v in done.items() if v[0].get("max_mach", 0) <= 0.148}
    second = lambda th: [(th, 3.0, FINE), (th, 3.0, (("mirror", True), *HALF))] + [(th, 3.0, (("re", re), *HALF)) for re in (1300.0, 5300.0) if th != "patch"]  # noqa: E731
    run_all(["cavity"] + [(a, 3.0, ()) for a in [*ANGLES[::-1], "patch"]] + second(0) + second("patch"), done, workers)
    best, tie, top = pick(done)
    b = int(best["lip_angle_deg"])
    print("best lip", b, "statistically tied", tie, "highest mean", top, flush=True)
    run_all(second(b), done, workers)                                          # grid check and figure fields, two jets, other Reynolds numbers
    report(done)


if __name__ == "__main__":
    main()
