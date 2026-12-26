"""Small 3D frame FEM core for the P180 Mini: Timoshenko beams, point springs, lumped masses, belts.

Units: N, mm, tonne, s. E is then in MPa and eigenvalues come out in (rad/s)^2.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve, eigh


@dataclass(frozen=True)
class Sec:
    """Beam section. Local x runs along the member; local z is given by the element's `up`."""
    kind: str
    EA: float
    EIy: float          # bending in the local x-z plane
    EIz: float          # bending in the local x-y plane
    GJ: float
    GAs: float
    mu: float           # t/mm
    rJ: float           # rotary inertia, t.mm
    E: float            # modulus of the member whose stress is recovered
    A: float
    cy: float           # half depth along local y
    cz: float           # half depth along local z
    tw: float           # wall for torsion, tau = T tw / J
    J: float


def beam_local(s: Sec, L: float):
    """12x12 stiffness and consistent mass, local axes."""
    k, m = np.zeros((12, 12)), np.zeros((12, 12))

    def put(M, idx, sub):
        M[np.ix_(idx, idx)] += sub

    bar = np.array([[1, -1], [-1, 1]])
    put(k, [0, 6], s.EA / L * bar)
    put(k, [3, 9], s.GJ / L * bar)
    put(m, [0, 6], s.mu * L / 6 * np.array([[2, 1], [1, 2]]))
    put(m, [3, 9], s.rJ * L / 6 * np.array([[2, 1], [1, 2]]))
    mb = s.mu * L / 420 * np.array([[156, 22 * L, 54, -13 * L], [22 * L, 4 * L * L, 13 * L, -3 * L * L],
                                    [54, 13 * L, 156, -22 * L], [-13 * L, -3 * L * L, -22 * L, 4 * L * L]])
    flip = np.diag([1, -1, 1, -1])            # rotation sign in the x-z plane
    for EI, idx, S in ((s.EIz, [1, 5, 7, 11], np.eye(4)), (s.EIy, [2, 4, 8, 10], flip)):
        phi = 12 * EI / (s.GAs * L * L)
        kb = EI / (L ** 3 * (1 + phi)) * np.array(
            [[12, 6 * L, -12, 6 * L], [6 * L, (4 + phi) * L * L, -6 * L, (2 - phi) * L * L],
             [-12, -6 * L, 12, -6 * L], [6 * L, (2 - phi) * L * L, -6 * L, (4 + phi) * L * L]])
        put(k, idx, S @ kb @ S)
        put(m, idx, S @ mb @ S)
    return k, m


def offset(r) -> np.ndarray:
    """6x6: node motion -> motion of a point rigidly offset by r."""
    x, y, z = r
    T = np.eye(6)
    T[:3, 3:] = [[0, z, -y], [-z, 0, x], [y, -x, 0]]
    return T


class Frame:
    def __init__(self):
        self.xyz, self.beams, self.links, self.masses, self.rank1, self.scalars = [], [], [], [], [], []
        self.ground = None

    # -- building
    def node(self, p) -> int:
        self.xyz.append(np.asarray(p, float))
        return len(self.xyz) - 1

    def line(self, p0, p1, sec, breaks=(), h=20.0, up=(0, 0, 1)):
        """Straight member with nodes at `breaks` (positions along the member, mm). Returns f(distance) -> node."""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        L = float(np.linalg.norm(p1 - p0))
        e = (p1 - p0) / L
        stops = sorted({0.0, L, *(round(float(b), 6) for b in breaks)})
        ts = [0.0]
        for a, b in zip(stops, stops[1:]):
            n = max(1, math.ceil((b - a) / h - 1e-9))
            ts += [a + (b - a) * (i + 1) / n for i in range(n)]
        ids = [self.node(p0 + e * t) for t in ts]
        for i, j, a, b in zip(ids, ids[1:], ts, ts[1:]):
            self.beams.append((i, j, sec((a + b) / 2) if callable(sec) else sec, np.asarray(up, float)))

        def at(t):
            k = int(np.argmin([abs(t - u) for u in ts]))
            assert abs(ts[k] - t) < 1e-6, f"no node at {t}"
            return ids[k]
        return at

    def link(self, i, j, p, k6):
        """Six global springs at point p. Both nodes reach p through rigid arms. j=None means the ground."""
        self.links.append((i, j, np.asarray(p, float), np.asarray(k6, float)))
        return len(self.links) - 1

    def mass(self, i, kg, p, size=(30, 30, 30)):
        """Lumped box of the given size with its centre at p."""
        self.masses.append((i, kg * 1e-3, np.asarray(p, float), size))

    def scalar(self, mass_kg) -> int:
        self.scalars.append(mass_kg * 1e-3)
        return len(self.scalars) - 1

    def tie(self, terms, k, scalar_terms=()):
        """Energy k/2 (sum of g.u + sum of c.s)^2 with g given as (node, point, direction)."""
        self.rank1.append((list(terms), k, list(scalar_terms)))

    # -- solving
    def row(self, terms, scalar_terms=()):
        g = np.zeros(self.n)
        for i, p, d in terms:
            g[6 * i:6 * i + 6] += np.asarray(d, float) @ offset(np.asarray(p, float) - self.xyz[i])[:3]
        for s, c in scalar_terms:
            g[6 * len(self.xyz) + s] += c
        return g

    def assemble(self):
        nn = len(self.xyz)
        self.n = n = 6 * nn + len(self.scalars)
        K, M = np.zeros((n, n)), np.zeros((n, n))
        self.el = []
        for i, j, sec, up in self.beams:
            d = self.xyz[j] - self.xyz[i]
            L = float(np.linalg.norm(d))
            ex = d / L
            if abs(ex @ up) > 0.99:
                up = np.array([1.0, 0, 0])
            ey = np.cross(up, ex)
            ey /= np.linalg.norm(ey)
            T = np.kron(np.eye(4), np.array([ex, ey, np.cross(ex, ey)]))
            k, m = beam_local(sec, L)
            ix = np.r_[6 * i:6 * i + 6, 6 * j:6 * j + 6]
            K[np.ix_(ix, ix)] += T.T @ k @ T
            M[np.ix_(ix, ix)] += T.T @ m @ T
            self.el.append((ix, T, k))
        self.link_B = []
        for i, j, p, k6 in self.links:
            B = np.zeros((6, n))
            B[:, 6 * i:6 * i + 6] = -offset(p - self.xyz[i])
            if j is not None:
                B[:, 6 * j:6 * j + 6] = offset(p - self.xyz[j])
            nz = np.flatnonzero(np.any(B != 0, axis=0))
            K[np.ix_(nz, nz)] += B[:, nz].T @ (k6[:, None] * B[:, nz])
            self.link_B.append((B, k6))
        for i, m, p, (a, b, c) in self.masses:
            I = m / 12 * np.array([b * b + c * c, a * a + c * c, a * a + b * b])
            T = offset(p - self.xyz[i])
            ix = np.arange(6 * i, 6 * i + 6)
            M[np.ix_(ix, ix)] += T.T @ np.diag([m, m, m, *I]) @ T
        for terms, k, st in self.rank1:
            g = self.row(terms, st)
            K += k * np.outer(g, g)
        for s, m in enumerate(self.scalars):
            M[6 * nn + s, 6 * nn + s] += m
        for i in range(nn):                    # connection nodes without a part: 1 g
            if M[6 * i, 6 * i] < 1e-9:
                M[range(6 * i, 6 * i + 6), range(6 * i, 6 * i + 6)] += [1e-6] * 3 + [6e-5] * 3
        self.K, self.M = K, M
        self.cho = cho_factor(K)
        return self

    def solve(self, f):
        return cho_solve(self.cho, f)

    def modes(self, count):
        w2, V = eigh(self.K, self.M, subset_by_index=[0, count - 1])
        return np.sqrt(np.maximum(w2, 0)) / (2 * math.pi), V

    # -- loads and results
    def gravity(self, g=9810.0):
        r = np.zeros(self.n)
        r[2:6 * len(self.xyz):6] = -g
        return self.M @ r

    def inertia(self, a, nodes):
        """d'Alembert load -m a of the lumped masses on the given nodes (mm/s^2)."""
        f = np.zeros(self.n)
        for i, m, p, _ in self.masses:
            if i in nodes:
                f += self.row([(i, p, -m * np.asarray(a, float))])
        return f

    def force(self, i, p, F):
        return self.row([(i, p, F)])

    def disp(self, u, i, p=None):
        q = u[6 * i:6 * i + 6]
        return (offset(np.asarray(p, float) - self.xyz[i]) @ q)[:3] if p is not None else q[:3]

    def link_force(self, u, k):
        B, k6 = self.link_B[k]
        return k6 * (B @ u)

    def von_mises(self, u, kind):
        """Highest von Mises stress in members of one kind: axial + biaxial bending + shear + torsion."""
        best = 0.0
        for (i, j, s, _), (ix, T, k) in zip(self.beams, self.el):
            if s.kind != kind:
                continue
            q = k @ T @ u[ix]
            for e in (0, 6):
                N, Vy, Vz, Tq, My, Mz = q[e:e + 6]
                sig = s.E * (abs(N) / s.EA + abs(My) * s.cz / s.EIy + abs(Mz) * s.cy / s.EIz)
                tau = 2 * math.hypot(Vy, Vz) / s.A + abs(Tq) * s.tw / s.J
                best = max(best, math.sqrt(sig ** 2 + 3 * tau ** 2))
        return best
