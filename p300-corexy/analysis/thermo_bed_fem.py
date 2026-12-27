"""G0-300 heated bed: 3D transient conduction coupled to thermo-elastic plate bending and buckling.

Heat      3D finite volumes, quarter symmetry, layered through the thickness. BDF2 in time (implicit Euler start).
          Crank-Nicolson is avoided on purpose: the 3 mm thickness relaxes in 0.13 s, far below the time step, and CN rings there.
Plate     Kirchhoff bending D lap^2 w = -lap M_T in weak form, on C1 bicubic Hermite (Bogner-Fox-Schmit) elements.
          Constrained cases add the von Karman membrane terms: linear Kirchhoff theory cannot give a post-buckling height.

Units: heat part SI, plate part N-mm-MPa.   Run:  python thermo_bed_fem.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.integrate import solve_ivp
from scipy.interpolate import RegularGridInterpolator

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
SIG = 5.670374e-8
K0 = 273.15

# ---- inputs ------------------------------------------------------------------------------------------------------
L, THK = 0.310, 3.0e-3                       # plate (cad/params.py)
HOLE, HOLE_D = 0.120, 4.0e-3                 # +-120 mm, dia 4.0
PAD = 0.280                                  # heater footprint
P_MAX, T_SET = 220.0, 100.0
REACHED = 99.5                               # 'at 100 C' means the plate centre within 0.5 K of the set point
H_CONV = 10.0
EPS_TOP, EPS_BOT = 0.85, 0.25
AL = dict(k=167.0, rho=2700.0, cp=896.0)
E, NU, ALPHA = 68.9e3, 0.33, 23.6e-6         # MPa, -, 1/K
T_ASM = 22.0                                 # temperature at which the bed was bolted down
# as-built stack, from bom/component_specs.json and analysis/thermal_power.py
A_PL = L * L
MAGNET = dict(k=0.3, rho=0.200 / (A_PL * 1.0e-3), cp=900.0)
STEEL = dict(k=45.0, rho=0.380 / (A_PL * 0.8e-3), cp=490.0)
FOAM = dict(k=0.06, rho=250.0, cp=1300.0)

def solve_sym(A, b):
    """Sparse LU tuned for structurally symmetric matrices."""
    return lu_sym(A).solve(b)


def lu_sym(A, piv=0.01):
    return spla.splu(A.tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=piv, options=dict(SymmetricMode=True))


BARE = dict(layers=[(AL, THK, 6)], al=(0, 6), eps_top=EPS_TOP, eps_bot=EPS_BOT)
BUILT = dict(layers=[(FOAM, 4e-3, 4), (AL, THK, 6), (MAGNET, 1e-3, 2), (STEEL, 0.8e-3, 1)], al=(4, 10), eps_top=EPS_TOP, eps_bot=0.85)


# ================================================================================================== heat
class Bed:
    """Quarter plate x, y in 0..155 mm. Cell-centred finite volumes."""

    def __init__(self, stack, Ta, n=31):
        self.Ta, self.n = Ta, n
        self.dx = dx = L / 2 / n
        self.x = (np.arange(n) + 0.5) * dx
        k, c, dz, eps = [], [], [], []
        for m, t, nl in stack["layers"]:
            k += [m["k"]] * nl
            c += [m["rho"] * m["cp"]] * nl
            dz += [t / nl] * nl
            eps += [EPS_BOT if m is AL else 0.85] * nl
        self.k, self.dz, self.eps_edge = np.array(k), np.array(dz), np.array(eps)
        self.nz = nz = len(k)
        self.a0, self.a1 = stack["al"]
        self.eps_top, self.eps_bot = stack["eps_top"], stack["eps_bot"]
        # solid fraction of each column around the 4 mm hole (sub-sampled)
        s = (np.arange(n * 40) + 0.5) * dx / 40
        inside = ((s[:, None] - HOLE) ** 2 + (s[None, :] - HOLE) ** 2) < (HOLE_D / 2) ** 2
        self.phi = 1 - inside.reshape(n, 40, n, 40).mean((1, 3))
        al = np.zeros(nz, bool)
        al[self.a0:self.a1] = True
        phi3 = np.where(al[None, None, :], self.phi[:, :, None], 1.0)
        kk = self.k[None, None, :] * phi3
        self.idx = idx = np.arange(n * n * nz).reshape(n, n, nz)
        self.N = idx.size
        self.C = (np.array(c)[None, None, :] * phi3 * dx * dx * self.dz[None, None, :]).ravel()
        r, q, g = [], [], []

        def link(a, b, G):
            r.append(a.ravel()), q.append(b.ravel()), g.append(G.ravel())

        hm = lambda a, b: 2 * a * b / (a + b)  # noqa: E731
        link(idx[1:], idx[:-1], hm(kk[1:], kk[:-1]) * self.dz)
        link(idx[:, 1:], idx[:, :-1], hm(kk[:, 1:], kk[:, :-1]) * self.dz)
        link(idx[:, :, 1:], idx[:, :, :-1], dx * dx / (self.dz[1:] / 2 / kk[:, :, 1:] + self.dz[:-1] / 2 / kk[:, :, :-1]))
        r, q, g = map(np.concatenate, (r, q, g))
        K = sp.coo_matrix((np.concatenate([g, g, -g, -g]), (np.concatenate([r, q, r, q]), np.concatenate([r, q, q, r]))), shape=(self.N,) * 2)
        self.K = K.tocsc()
        # heater: flux into the lowest aluminium layer under the pad, normalised to 1 W for the whole bed
        cov = np.clip((PAD / 2 - (self.x - dx / 2)) / dx, 0, 1)
        w = np.outer(cov, cov)
        self.src = np.zeros(self.N)
        self.src[idx[:, :, self.a0].ravel()] = (w / w.sum() / 4).ravel()
        # exposed faces: (cells, area, half-cell resistance, emissivity)
        self.faces = [(idx[:, :, -1].ravel(), np.full(n * n, dx * dx), self.dz[-1] / 2 / self.k[-1], self.eps_top),
                      (idx[:, :, 0].ravel(), np.full(n * n, dx * dx), self.dz[0] / 2 / self.k[0], self.eps_bot)]
        for f in (idx[-1], idx[:, -1]):
            for j in range(nz):
                self.faces.append((f[:, j], np.full(n, dx * self.dz[j]), dx / 2 / self.k[j], self.eps_edge[j]))
        self.sensor = idx[0, 0, self.a0]

    def robin(self, T):
        """Linearised loss conductance per cell, plus convective and radiative watts (whole bed) at field T."""
        U = np.zeros(self.N)
        qc = qr = 0.0
        ta = self.Ta + K0
        for c, A, R, eps in self.faces:
            ts = T[c].copy()
            for _ in range(8):                                   # surface temperature behind the half cell
                hr = eps * SIG * ((ts + K0) ** 2 + ta ** 2) * (ts + K0 + ta)
                ts = self.Ta + (T[c] - self.Ta) / (1 + R * (H_CONV + hr))
            np.add.at(U, c, A * (H_CONV + hr) / (1 + R * (H_CONV + hr)))
            qc += 4 * np.sum(A * H_CONV * (ts - self.Ta))
            qr += 4 * np.sum(A * hr * (ts - self.Ta))
        return U, qc, qr

    def march(self, t_end=600.0, dt=2.0, T0=None):
        """Closed-loop heat-up: PI control with anti-windup, output limited to 0..220 W."""
        T = np.full(self.N, self.Ta if T0 is None else float(T0))
        Tm = T.copy()
        I, Kp, Ki = 0.0, 150.0, 2.5
        n = int(round(t_end / dt))
        out = {k: np.zeros(n + 1) for k in ("t", "P", "Tc", "Tk", "Ttop", "qc", "qr", "E")}
        E0 = self.C @ T * 4
        out["Tc"][0] = out["Tk"][0] = out["Ttop"][0] = T[0]
        q_in = q_out = 0.0
        best = (0.0, None)
        for s in range(1, n + 1):
            e = T_SET - T[self.sensor]
            u = Kp * e + I
            P = float(np.clip(u, 0, P_MAX))
            if u == P or (u > P) != (e > 0):
                I += Ki * e * dt
            Tx = T if s == 1 else 2 * T - Tm
            U, _, _ = self.robin(Tx)
            a, b0, b1 = (1.0, 1.0, 0.0) if s == 1 else (1.5, 2.0, -0.5)
            rhs = self.C / dt * (b0 * T + b1 * Tm) + U * self.Ta + P * self.src
            Tn = solve_sym(self.K + sp.diags(a * self.C / dt + U), rhs)
            Tm, T = T, Tn
            _, qc, qr = self.robin(T)
            q_in += P * dt
            q_out += (qc + qr) * dt
            f = T.reshape(self.idx.shape)
            for k, v in dict(t=s * dt, P=P, Tc=f[0, 0, self.a1 - 1], Tk=f[-1, -1, self.a1 - 1], Ttop=f[0, 0, -1], qc=qc, qr=qr,
                             E=self.C @ T * 4 - E0).items():
                out[k][s] = v
            g = self.moment(T)[0, 0]
            if abs(g) > abs(best[0]):
                best = (g, T.copy())
        out["T"], out["T_peak_gradient"] = T, best[1]
        out["balance_err"] = (q_in - q_out - out["E"][-1]) / q_in
        return out

    def hold(self, T_set=T_SET, P=None):
        """Steady state with the sensor at T_set (P free), or at given power P."""
        T = np.full(self.N, T_set)
        for _ in range(40):
            U, _, _ = self.robin(T)
            lu = spla.splu((self.K + sp.diags(U)).tocsc(), permc_spec="MMD_AT_PLUS_A")
            Ta, Ts = lu.solve(U * self.Ta), lu.solve(self.src)
            p = (T_set - Ta[self.sensor]) / Ts[self.sensor] if P is None else P
            Tn = Ta + p * Ts
            d, T = np.abs(Tn - T).max(), Tn
            if d < 1e-9:
                break
        _, qc, qr = self.robin(T)
        return T, p, qc, qr

    # fields handed to the plate model
    def al(self, T):
        return T.reshape(self.idx.shape)[:, :, self.a0:self.a1]

    def mean(self, T):
        return self.al(T).mean(2)

    def moment(self, T):
        """Equivalent linear through-thickness slope dT/dz [K/m], from the first moment of T."""
        n = self.a1 - self.a0
        z = (np.arange(n) + 0.5) * THK / n - THK / 2
        return (self.al(T) @ z) * (THK / n) * 12 / THK ** 3 / (1 - 1 / n ** 2)   # exact for a linear profile


# ================================================================================================== plate
def herm(x, h):
    """1D cubic Hermite values and first two derivatives. Order: f0, f0', f1, f1'."""
    s = x / h
    return (np.stack([1 - 3 * s ** 2 + 2 * s ** 3, h * (s - 2 * s ** 2 + s ** 3), 3 * s ** 2 - 2 * s ** 3, h * (s ** 3 - s ** 2)], -1),
            np.stack([(6 * s ** 2 - 6 * s) / h, 1 - 4 * s + 3 * s ** 2, (6 * s - 6 * s ** 2) / h, 3 * s ** 2 - 2 * s], -1),
            np.stack([(12 * s - 6) / h ** 2, (6 * s - 4) / h, (6 - 12 * s) / h ** 2, (6 * s - 2) / h], -1))


GP, GW = np.polynomial.legendre.leggauss(4)
GP, GW = (GP + 1) / 2, GW / 2


class Plate:
    """Full 310 x 310 plate [mm]. Unknown fields u, v, w, each with (f, f_x, f_y, f_xy) at every node."""

    def __init__(self, n_mid=16, size=310.0, hole=120.0, head=5.32, t=3.0):
        self.t = t
        if hole:
            p = head / 2                                          # square with the area of the 6 mm head
            half = np.concatenate([np.linspace(0, 1, n_mid // 2 + 1)[:-1] ** 0.8 * (hole - p), [hole - p, hole, hole + p],
                                   hole + p + (size / 2 - hole - p) * np.linspace(0, 1, max(n_mid // 5, 2) + 1)[1:] ** 1.2])
            half = np.unique(np.round(np.concatenate([half, [hole - 3 * p, hole + 3 * p]]), 6))
        else:
            half = np.linspace(0, size / 2, n_mid // 2 + 1)
        self.X = X = np.concatenate([-half[:0:-1], half])
        self.nn = nn = len(X)
        ne = nn - 1
        i, j = [a.ravel() for a in np.meshgrid(np.arange(ne), np.arange(ne), indexing="ij")]
        h = np.diff(X)
        H = [herm(GP[None] * h[:, None], h[:, None]) for _ in (0,)][0]    # (ne, 4 gp, 4)
        gx, gy = [a.ravel() for a in np.meshgrid(np.arange(4), np.arange(4), indexing="ij")]

        def ten(a, b):                                              # (elements, 16 gp, 16 shape functions)
            return np.einsum("egp,egq->egpq", H[a][i][:, gx], H[b][j][:, gy]).reshape(len(i), 16, 16)

        self.N0, self.Nx, self.Ny = ten(0, 0), ten(1, 0), ten(0, 1)
        self.Nxx, self.Nyy, self.Nxy = ten(2, 0), ten(0, 2), ten(1, 1)
        self.dA = (h[i] * h[j])[:, None] * (GW[gx] * GW[gy])[None]
        self.gxy = X[i][:, None] + GP[gx] * h[i][:, None], X[j][:, None] + GP[gy] * h[j][:, None]
        # local (p, q): p = x-node*2 + x-derivative, q the same in y
        p, q = [a.ravel() for a in np.meshgrid(np.arange(4), np.arange(4), indexing="ij")]
        node = (i[:, None] + p // 2) * nn + (j[:, None] + q // 2)
        self.ed = np.concatenate([12 * node + 4 * f + (p % 2) + 2 * (q % 2) for f in range(3)], 1)
        self.nd = 12 * nn * nn
        self.C = E * t / (1 - NU ** 2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
        self.D = E * t ** 3 / 12 / (1 - NU ** 2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
        kap = np.stack([self.Nxx, self.Nyy, 2 * self.Nxy], 2)
        self.Kb = np.einsum("egap,ab,egbq,eg->epq", kap, self.D, kap, self.dA, optimize=True)
        self.I = np.repeat(self.ed, 48, 1).ravel()
        self.J = np.tile(self.ed, (1, 48)).ravel()
        self.springs = []                                           # (dof vector, stiffness)
        self.fixed = np.zeros(self.nd, bool)

    def dof(self, ix, iy, field, d=0):
        return 12 * (ix * self.nn + iy) + 4 * "uvw".index(field) + d

    def at(self, x, y):
        return int(np.argmin(abs(self.X - x))), int(np.argmin(abs(self.X - y)))

    def corners(self, h=120.0):
        return [(sx * h, sy * h) for sx in (-1, 1) for sy in (-1, 1)]

    def support(self, mode):
        """'free' slides, 'rigid' locks the head area in plane, ('spring', k, z) ties the point at height z to ground."""
        self.fixed[:] = False
        self.springs = []
        for x, y in self.corners():
            a, b = self.at(x, y)
            self.fixed[self.dof(a, b, "w")] = True
            if mode == "rigid":
                for i in (a - 1, a, a + 1):
                    for j in (b - 1, b, b + 1):
                        for f in "uv":
                            self.fixed[[self.dof(i, j, f, d) for d in range(4)]] = True
            elif mode != "free":
                _, k, z = mode
                for f, d in (("u", 1), ("v", 2)):
                    g = np.zeros(self.nd)
                    g[self.dof(a, b, f)], g[self.dof(a, b, "w", d)] = 1.0, -z
                    self.springs.append((g, k))
        if mode == "free":                                          # remove the rigid in-plane motion only
            c = self.nn // 2
            self.fixed[[self.dof(c, c, "u"), self.dof(c, c, "v"), self.dof(c, c, "u", 2)]] = True
        return self

    def load(self, e0, slope, q=0.0):
        """Thermal strain at mid-plane, thermal curvature alpha*dT/dz [1/mm] at the Gauss points, pressure q [MPa]."""
        g = lambda a: a if np.ndim(a) else np.full(self.dA.shape, float(a))  # noqa: E731
        self.e0, self.kT, self.q = g(e0), g(slope), q

    def assemble(self, U, lam, linear=False, geo_only=False):
        ue = U[self.ed]
        u, v, w = ue[:, :16], ue[:, 16:32], ue[:, 32:]
        ev = lambda N, a: np.einsum("egp,ep->eg", N, a)  # noqa: E731
        wx, wy = (np.zeros(self.dA.shape),) * 2 if linear else (ev(self.Nx, w), ev(self.Ny, w))
        e0 = lam * self.e0
        eps = np.stack([ev(self.Nx, u) + wx ** 2 / 2 - e0, ev(self.Ny, v) + wy ** 2 / 2 - e0, ev(self.Ny, u) + ev(self.Nx, v) + wx * wy], -1)
        S = eps @ self.C
        Z = np.zeros_like(self.Nx)
        B = np.stack([np.concatenate([self.Nx, Z, wx[..., None] * self.Nx], -1),
                      np.concatenate([Z, self.Ny, wy[..., None] * self.Ny], -1),
                      np.concatenate([self.Ny, self.Nx, wx[..., None] * self.Ny + wy[..., None] * self.Nx], -1)], 2)
        Kg = np.einsum("egp,egq,eg->epq", self.Nx, self.Nx, S[..., 0] * self.dA, optimize=True) \
            + np.einsum("egp,egq,eg->epq", self.Ny, self.Ny, S[..., 1] * self.dA, optimize=True)
        s = np.einsum("egp,egq,eg->epq", self.Nx, self.Ny, S[..., 2] * self.dA, optimize=True)
        Kg = Kg + s + s.transpose(0, 2, 1)
        if geo_only:
            return Kg
        BC = np.einsum("egap,ab,eg->egbp", B, self.C, self.dA, optimize=True)
        n = len(ue)
        Ke = np.matmul(BC.reshape(n, -1, 48).transpose(0, 2, 1), B.reshape(n, -1, 48))
        Re = np.einsum("egap,ega,eg->ep", B, S, self.dA, optimize=True)
        Ke[:, 32:, 32:] += self.Kb + (0 if linear else Kg)
        mT = self.D[0, 0] * (1 + NU) * lam * self.kT
        Re[:, 32:] += np.einsum("epq,eq->ep", self.Kb, w) + np.einsum("egp,eg->ep", self.Nxx + self.Nyy, mT * self.dA) \
            - np.einsum("egp,eg->ep", self.N0, self.q * self.dA)
        K = sp.coo_matrix((Ke.ravel(), (self.I, self.J)), shape=(self.nd,) * 2).tocsc()
        R = np.bincount(self.ed.ravel(), Re.ravel(), self.nd)
        for g, k in self.springs:
            G = sp.csc_matrix(g[:, None])
            K = K + k * (G @ G.T)
            R += k * g * (g @ U)
        return K, R

    def solve(self, U=None, lam=1.0, linear=False, tol=1e-9, itmax=25):
        U = np.zeros(self.nd) if U is None else U.copy()
        f = ~self.fixed
        ref = None
        for it in range(itmax):
            K, R = self.assemble(U, lam, linear)
            r = np.linalg.norm(R[f])
            d = np.zeros(self.nd)
            d[f] = solve_sym(K[f][:, f], -R[f])
            U += d
            step = np.abs(d.reshape(-1, 4)[:, 0]).max()
            ref = ref or max(r, 1e-12)
            if not np.isfinite(step) or step > 60:
                return None
            if linear or step < tol * max(1.0, np.abs(U.reshape(-1, 4)[:, 0]).max()):
                self.R = self.assemble(U, lam, linear)[1]
                return U
        return None

    def path(self, U=None, lam0=0.0, start=0.03):
        """Heat from lam0 to full temperature with adaptive steps; returns the end state and the history of centre height."""
        U = np.zeros(self.nd) if U is None else U
        lam, dl, hist = lam0, start, [(lam0, self.centre(U))]
        while lam < 1 - 1e-12:
            l1 = min(lam + dl, 1.0)
            Un = self.solve(U, l1, itmax=14, tol=1e-9 if l1 == 1.0 else 1e-4)
            if Un is None:
                dl /= 2
                assert dl > 1e-5, "path lost"
                continue
            U, lam, dl = Un, l1, dl * 1.6
            hist.append((lam, self.centre(U)))
        return U, np.array(hist)

    def stable_branch(self, sign, push=0.02):
        """Heat up while a small pressure pushes the centre to one side, then release the pressure completely.
        Without the push Newton can step over the buckling point and stay on the flat, unstable solution."""
        q = self.q
        self.q = q + sign * push
        U, _ = self.path()
        for k in (0.3, 0.05, 0.0):
            self.q = q + sign * push * k
            U = self.solve(U)
        assert U is not None and sign * self.centre(U) > 0, "branch does not survive release"
        return U, self.unstable(U)

    def unstable(self, U):
        """Negative directions of the tangent stiffness (0 = stable), from the signs of the LU pivots (Sylvester)."""
        f = ~self.fixed
        K = self.assemble(U, 1.0)[0][f][:, f]
        d = sp.diags(1 / np.sqrt(np.abs(K.diagonal())))
        lu = lu_sym(d @ K @ d, 0.0)
        assert np.array_equal(lu.perm_r, lu.perm_c)
        return int((lu.U.diagonal() < 0).sum())

    def surface_stress(self, U, clear=12.0):
        """Largest von Mises stress on the plate faces, leaving out the point supports (radius clear) [MPa]."""
        ue = U[self.ed]
        u, v, w = ue[:, :16], ue[:, 16:32], ue[:, 32:]
        ev = lambda N, a: np.einsum("egp,ep->eg", N, a)  # noqa: E731
        wx, wy = ev(self.Nx, w), ev(self.Ny, w)
        m = np.stack([ev(self.Nx, u) + wx ** 2 / 2 - self.e0, ev(self.Ny, v) + wy ** 2 / 2 - self.e0, ev(self.Ny, u) + ev(self.Nx, v) + wx * wy], -1)
        k = np.stack([ev(self.Nxx, w) + self.kT, ev(self.Nyy, w) + self.kT, 2 * ev(self.Nxy, w)], -1)
        far = np.hypot(np.abs(self.gxy[0]) - 120, np.abs(self.gxy[1]) - 120) > clear
        vm = []
        for z in (-self.t / 2, self.t / 2):
            sx, sy, t = np.moveaxis((m - z * k) @ self.C / self.t, -1, 0)
            vm.append(np.sqrt(sx ** 2 - sx * sy + sy ** 2 + 3 * t ** 2)[far].max())
        return float(max(vm))

    def centre(self, U):
        c = self.nn // 2
        return U[self.dof(c, c, "w")]

    def buckling(self, k=3):
        """Lowest load factors at which the locked, flat plate buckles."""
        kT = self.kT
        self.kT = 0 * kT
        U = self.solve(lam=1.0, linear=True)
        Kg = self.assemble(U, 1.0, linear=True, geo_only=True)
        self.kT = kT
        ew = self.ed[:, 32:]
        i, j = np.repeat(ew, 16, 1).ravel(), np.tile(ew, (1, 16)).ravel()
        f = np.zeros(self.nd, bool)
        f[ew.ravel()] = True
        f &= ~self.fixed
        m = lambda A: sp.coo_matrix((A.ravel(), (i, j)), shape=(self.nd,) * 2).tocsc()[f][:, f]  # noqa: E731
        KB, KG = m(self.Kb), m(Kg)
        mu = spla.eigsh(-KG, k=k, M=KB, which="LA", return_eigenvectors=False)      # -Kg x = (1/lam) Kb x
        return np.sort(1 / mu[mu > 0])

    def field(self, U, n=125, name="w", size=310.0):
        """Sample a field on a uniform grid."""
        g = np.linspace(-size / 2, size / 2, n)
        e = np.clip(np.searchsorted(self.X, g, "right") - 1, 0, self.nn - 2)
        h = np.diff(self.X)[e]
        H = herm(g - self.X[e], h)[0]
        d = U.reshape(self.nn, self.nn, 3, 4)[:, :, "uvw".index(name)]
        out = np.zeros((n, n))
        for a in range(2):
            for b in range(2):
                q = d[np.ix_(e + a, e + b)]
                for dx in range(2):
                    for dy in range(2):
                        out += H[:, None, 2 * a + dx] * H[None, :, 2 * b + dy] * q[..., dx + 2 * dy]
        return g, out


def couple(plate, bed, T, frame_dT=0.0):
    """Put the solved temperature field on the Gauss points of the plate."""
    c = np.concatenate([[0], bed.x, [L / 2]]) * 1e3
    pad = lambda a: np.pad(a, 1, mode="edge")  # noqa: E731
    X, Y = np.abs(plate.gxy[0]), np.abs(plate.gxy[1])
    f = lambda a: RegularGridInterpolator((c, c), pad(a))((X, Y))  # noqa: E731
    plate.load(ALPHA * (f(bed.mean(T)) - T_ASM - frame_dT), ALPHA * f(bed.moment(T)) * 1e-3)


def span(w):
    return float(w.max() - w.min())


# ================================================================================================== checks
def verify():
    out = {}
    # 1 free plate, uniform slope: w = kappa r^2 / 2 exactly
    p = Plate(12)
    k = -1e-6
    p.load(0.0, k)
    U = p.support("free").solve(linear=True)
    _, w = p.field(U, 63)
    g = np.linspace(-155, 155, 63)
    ex = -k * (g[:, None] ** 2 + g[None] ** 2 - 2 * 120 ** 2) / 2
    out["free_plate_uniform_gradient_max_rel_error"] = float(np.abs(w - ex).max() / span(ex))
    # 2 simply supported square, uniform pressure: 0.0040624 q a^4 / D (nu-independent)
    a = 240.0
    s = Plate(16, size=a, hole=None)
    s.load(0.0, 0.0, 1e-3)
    e = np.zeros((s.nn, s.nn), bool)
    e[[0, -1]] = e[:, [0, -1]] = True

    def edges():
        for i, j in zip(*np.where(e)):
            s.fixed[[s.dof(i, j, f) for f in "uvw"]] = True
            tang = [2] * (i in (0, s.nn - 1)) + [1] * (j in (0, s.nn - 1))
            for t in tang:
                s.fixed[[s.dof(i, j, f, t) for f in "uvw"]] = True
    edges()
    w0 = s.centre(s.solve(linear=True))
    out["navier_plate_rel_error"] = float(w0 / (0.00406235 * 1e-3 * a ** 4 / s.D[0, 0]) - 1)
    # 3 same plate with immovable edges: dT_cr = pi^2 t^2 / (6 (1+nu) alpha a^2)
    s.load(ALPHA * 1.0, 0.0)
    ex = np.pi ** 2 * 9 / (6 * (1 + NU) * ALPHA * a * a)
    out["thermal_buckling_dT_exact_k"] = float(ex)
    out["thermal_buckling_rel_error"] = float(s.buckling(1)[0] / ex - 1)
    return out


def lumped(Ta, T0, t_eval):
    """Independent check: the bare plate as one mass, same losses."""
    C = AL["rho"] * AL["cp"] * THK * A_PL
    Ae = 4 * L * THK

    def f(_, y):
        q = lambda A, e: A * (H_CONV * (y[0] - Ta) + e * SIG * ((y[0] + K0) ** 4 - (Ta + K0) ** 4))  # noqa: E731
        return [(P_MAX - q(A_PL, EPS_TOP) - q(A_PL + Ae, EPS_BOT)) / C]
    return solve_ivp(f, (0, t_eval[-1]), [T0], t_eval=t_eval, rtol=1e-8).y[0]


def cross(t, T, level):
    i = np.argmax(T >= level)
    return None if T.max() < level else float(t[i - 1] + (level - T[i - 1]) / (T[i] - T[i - 1]) * (t[i] - t[i - 1])) if i else 0.0


# ================================================================================================== main
def run():
    t0 = time.time()
    M: dict = {"verification": verify()}
    print("verify", M["verification"])
    scen = {"bare_open_22C": (BARE, 22.0), "bare_enclosed_45C": (BARE, 45.0), "as_built_open_22C": (BUILT, 22.0), "as_built_enclosed_45C": (BUILT, 45.0)}
    M["thermal"], beds, runs = {}, {}, {}
    for name, (st, Ta) in scen.items():
        b = Bed(st, Ta)
        r = b.march()
        T, p, qc, qr = b.hold()
        _, _, qmc, qmr = b.hold(P=P_MAX)
        Tmax = b.hold(P=P_MAX)[0]
        F = b.al(T)[:, :, -1]
        i300 = np.searchsorted(b.x, 0.150)
        cold = b.march(T0=T_ASM) if Ta != T_ASM else r
        end = b.robin(r["T"])
        beds[name], runs[name] = b, dict(r=r, T=T)
        M["thermal"][name] = {
            "ambient_c": Ta, "time_to_100C_s": cross(r["t"], r["Tc"], REACHED), "time_to_100C_from_22C_start_s": cross(cold["t"], cold["Tc"], REACHED),
            "time_to_95C_s": cross(r["t"], r["Tc"], 95.0), "T_center_600s_c": r["Tc"][-1], "T_corner_600s_c": r["Tk"][-1],
            "center_to_corner_dT_600s_k": r["Tc"][-1] - r["Tk"][-1], "overshoot_k": max(0.0, r["Tc"].max() - T_SET),
            "power_at_600s_w": r["P"][-1], "loss_at_600s_w": end[1] + end[2],
            "hold_100C_power_w": p, "hold_convection_w": qc, "hold_radiation_w": qr, "hold_balance_error_pct": 100 * (p - qc - qr) / p,
            "hold_center_to_corner_dT_k": F[0, 0] - F[-1, -1], "hold_center_to_edge_mid_dT_k": F[0, 0] - F[-1, 0],
            "hold_print_area_300mm_dT_k": F[0, 0] - F[i300 - 1, i300 - 1], "hold_top_surface_center_c": float(T.reshape(b.idx.shape)[0, 0, -1]),
            "reaches_100C_with_220W": bool(p <= P_MAX), "max_center_temp_at_220W_c": float(b.al(Tmax)[0, 0, -1]),
            "transient_energy_balance_error_pct": 100 * r["balance_err"],
            "through_thickness_dT_hold_k": float(-b.moment(T)[0, 0] * THK), "through_thickness_dT_peak_k": float(-b.moment(r["T_peak_gradient"])[0, 0] * THK)}
        print(f"[{time.time() - t0:5.0f}s] {name}: " + ", ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in M["thermal"][name].items()))
    # marched steady state, independent of the direct steady solver
    b = beds["bare_enclosed_45C"]
    r = b.march(3600.0, 6.0)
    M["steady_energy_balance"] = {"scenario": "bare_enclosed_45C marched to 3600 s", "P_in_w": r["P"][-1], "P_conv_w": r["qc"][-1], "P_rad_w": r["qr"][-1],
                                  "error_pct": 100 * (r["P"][-1] - r["qc"][-1] - r["qr"][-1]) / r["P"][-1]}
    print("steady", M["steady_energy_balance"])
    # lumped check, grid and step studies
    r = Bed(BARE, 22.0).march()
    M["verification"]["lumped_model_max_difference_from_fvm_mean_k"] = float(abs(lumped(22.0, 22.0, r["t"])[-1] - (r["E"][-1] / (AL["rho"] * AL["cp"] * THK * A_PL) + 22.0)))
    gs = []
    for n in (16, 31, 62):
        g = Bed(BARE, 45.0, n)
        T, p, *_ = g.hold()
        F = g.al(T)[:, :, -1]
        corner = RegularGridInterpolator((g.x, g.x), F, bounds_error=False, fill_value=None)([[0.1525, 0.1525]])[0]
        gs.append({"cells_quarter": n, "cell_mm": g.dx * 1e3, "hold_power_w": p, "dT_center_to_152p5mm_corner_k": F[0, 0] - corner})
    ts = [{"dt_s": d, "time_to_100C_s": cross(*(lambda q: (q["t"], q["Tc"]))(Bed(BARE, 45.0).march(400, d)), REACHED)} for d in (4.0, 2.0, 1.0)]
    M["verification"]["thermal_grid_study"], M["verification"]["time_step_study"] = gs, ts
    print("grid", gs, ts)

    # ---- plate. Temperature field: the real stack, 22 C room, plate held at 100 C
    ref = "as_built_open_22C"
    b, T = beds[ref], runs[ref]["T"]
    Tpk = runs[ref]["r"]["T_peak_gradient"]
    P = Plate(20)
    M["mechanics"] = mech = {"temperature_field": ref + ", 100 C hold", "assembly_temperature_c": T_ASM,
                             "sign": "w > 0 is up. Heater below: the free plate cups, centre low"}
    couple(P, b, T)
    dTm = float(b.mean(T).mean() - T_ASM)
    P.support("rigid")
    lam = P.buckling(4)
    mech["A_rigid_buckling_dT_k"] = (lam * dTm).tolist()
    Uf = P.solve(lam=1.0, linear=False)                      # flat state, kept only to show that it is unstable
    flat = None if Uf is None else {"center_um": P.centre(Uf) * 1e3, "unstable_directions": P.unstable(Uf)}
    g = np.linspace(-155, 155, 125)
    ins = np.abs(g) <= 150
    a, c = P.at(120, 120)

    def locked():
        out = {}
        for tag, sg in (("down", -1), ("up", 1)):
            U, neg = P.stable_branch(sg)
            R = P.R.reshape(P.nn, P.nn, 3, 4)[a - 1:a + 2, c - 1:c + 2, :2, 0].sum((0, 1))
            w = P.field(U)[1]
            out[tag] = (w, {"center_vs_holes_um": P.centre(U) * 1e3, "peak_to_valley_plate_um": span(w) * 1e3, "peak_to_valley_300mm_um": span(w[np.ix_(ins, ins)]) * 1e3,
                            "in_plane_force_per_corner_n": float(np.hypot(*R)), "max_surface_stress_mpa": P.surface_stress(U), "unstable_directions": neg})
        return out
    lk = locked()
    wA, wAu = lk["down"][0], lk["up"][0]
    mech["A_rigid"] = lk["down"][1]                          # the side the thermal gradient and the weight favour
    mech["A_rigid_other_side"], mech["A_rigid_flat_state"] = lk["up"][1], flat
    e = ALPHA * (dTm - lam[0] * dTm)
    mech["A_rigid_hand_estimate_um"] = {"side_240mm": 2 * 240 / np.pi * np.sqrt(e) * 1e3, "diagonal_339mm": 2 * 240 * np.sqrt(2) / np.pi * np.sqrt(e) * 1e3}
    print(f"[{time.time() - t0:5.0f}s]", mech["A_rigid"], mech["A_rigid_other_side"], flat, mech["A_rigid_hand_estimate_um"], mech["A_rigid_buckling_dT_k"])
    # frame at 45 C (enclosed): the anchors move outwards with it
    couple(P, b, T, frame_dT=23.0)
    mech["A_rigid_frame_at_45C"] = {"center_vs_holes_um": P.centre(P.stable_branch(-1)[0]) * 1e3}
    # real countersunk M3: 16 mm free length, 2.5 mm core, cantilever; pulls at the top face
    k_scr = 3 * 200e3 * (np.pi * 2.5 ** 4 / 64) / 16 ** 3
    couple(P, b, T)
    P.support(("spring", k_scr, 1.5))
    UM, _ = P.path(start=0.25)
    wM = P.field(UM)[1]
    mech_neg = P.unstable(UM)
    dx = np.hypot(*[UM[P.dof(a, c, f)] - 1.5 * UM[P.dof(a, c, "w", d)] for f, d in (("u", 1), ("v", 2))])
    mech["A_real_M3_screws"] = {"screw_side_stiffness_n_per_mm": k_scr, "center_vs_holes_um": P.centre(UM) * 1e3, "peak_to_valley_300mm_um": span(wM[np.ix_(ins, ins)]) * 1e3,
                                "side_force_per_screw_n": float(k_scr * dx), "elastic_bending_stress_mpa": float(k_scr * dx * 16 / (np.pi * 2.5 ** 3 / 32)),
                                "class_8p8_yield_mpa": 640.0, "unstable_directions": mech_neg}
    # case B: 4.0 mm holes, only the silicone spacer resists (G = 4/3 MPa, at the underside)
    k_sil = 4 / 3 * np.pi / 4 * (16 ** 2 - 4 ** 2) / 16
    res = {}
    for tag, TT, k_sp in (("hold", T, k_sil), ("heat_up_peak", Tpk, k_sil), ("hold_gradient_only", T, 0.0), ("heat_up_peak_gradient_only", Tpk, 0.0)):
        couple(P, b, TT)
        P.support(("spring", k_sp, -1.5) if k_sp else "free")
        U, _ = P.path(start=1.0)
        w = P.field(U)[1]
        lin = P.solve(linear=True)
        disp = float(np.hypot(U[P.dof(a, c, "u")], U[P.dof(a, c, "v")]))
        gE = P.field(U, name="u")[1]
        res[tag] = (U, w, {"unstable_directions": P.unstable(U), "center_vs_holes_um": P.centre(U) * 1e3, "peak_to_valley_plate_um": span(w) * 1e3, "peak_to_valley_300mm_um": span(w[np.ix_(ins, ins)]) * 1e3,
                           "linear_kirchhoff_center_um": P.centre(lin) * 1e3, "hole_radial_slide_mm": disp, "hole_clearance_mm": (4.0 - 3.0) / 2,
                           "clearance_left_mm": 0.5 - disp, "growth_across_310mm_mm": float((gE[-1] - gE[0]).mean()), "spacer_force_n": float(k_sp * disp)})
    for k in res:
        mech["B_sliding_" + k] = res[k][2]
    wB = max((r for r in res.values()), key=lambda r: abs(r[2]["center_vs_holes_um"]))[1]      # the worst sliding case is the one drawn
    # weight, for scale
    P.load(0.0, 0.0, -(0.7784 + 0.58) * 9.81 / 310 ** 2)
    P.support(("spring", k_sil, -1.5))
    mech["gravity_sag_center_vs_holes_um"] = P.centre(P.solve(linear=True)) * 1e3
    A0, Bw = abs(mech["A_rigid"]["center_vs_holes_um"]), max(abs(mech[k]["center_vs_holes_um"]) for k in mech if k.startswith("B_"))
    mech["reduction"] = {"rigid_um": A0, "sliding_worst_um": Bw, "removed_um": A0 - Bw, "factor": A0 / Bw}
    print(f"[{time.time() - t0:5.0f}s]", json.dumps({k: mech[k] for k in mech if k not in ("A_rigid",)}, indent=1))
    ms = []
    for n in (10, 14, 20, 28):
        q = Plate(n)
        couple(q, b, T)
        q.support("rigid")
        u = q.stable_branch(-1)[0]
        q2 = q.support(("spring", k_sil, -1.5)).solve(linear=True)
        ms.append({"elements": (q.nn - 1) ** 2, "A_rigid_center_um": q.centre(u) * 1e3, "B_center_um": q.centre(q2) * 1e3})
    M["verification"]["plate_mesh_study"] = ms
    print("mesh", ms)
    M["verification"]["worst_energy_error_pct"] = max([abs(v[k]) for v in M["thermal"].values() for k in ("hold_balance_error_pct", "transient_energy_balance_error_pct")]
                                                      + [abs(M["steady_energy_balance"]["error_pct"])])
    M["runtime_s"] = time.time() - t0
    M["inputs"] = {"plate_mm": [310, 310, 3.0], "holes_mm": 240, "hole_d_mm": 4.0, "heater_w": P_MAX, "heater_footprint_mm": 280, "k": 167, "rho": 2700, "cp": 896,
                   "alpha": ALPHA, "E_mpa": E, "nu": NU, "h_w_m2k": H_CONV, "eps_top": EPS_TOP, "eps_bottom_bare": EPS_BOT, "eps_bottom_foam": 0.85,
                   "as_built_stack": "4 mm foam 0.06 W/mK, 3 mm Al, 1 mm magnet 0.3 W/mK, 0.8 mm PEI steel (bom/component_specs.json, analysis/thermal_power.py)"}
    clean = json.loads(json.dumps(M, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    (RES / "bed_thermo_metrics.json").write_text(json.dumps(clean, indent=2))
    F = b.al(T)[:, :, -1]
    np.savez_compressed(RES / "bed_fields.npz", x=b.x * 1e3, F=F, g=g, wA=wA, wB=wB, wM=wM, wAu=wAu, dTm=dTm,
                        **{f"{n}_{k}": runs[n]["r"][k] for n in runs for k in ("t", "Tc", "Tk", "P")})


if __name__ == "__main__":
    run()
