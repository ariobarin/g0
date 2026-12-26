"""3D solid FEA of single printed parts, with FDM layer direction (Rev 3.0).

The part comes straight from the CAD functions, so the stress is that of the real shape. It is cut into cubes
(8-node bricks on a regular grid) and solved with a matrix-free conjugate-gradient solver. The material is
transversely isotropic: stiff and strong in the layer plane, weaker along the build direction.

Units: N, mm, MPa. Reported stress is the mean over a 3 x 3 x 3 element block (about 1.5 to 3 mm), which stands for
the few filament beads that share a notch. Hole edges and corners are therefore part of the result and no extra
Kt is applied to it.
"""

from __future__ import annotations

import math

import numba as nb
import numpy as np
from scipy import ndimage

STEEL_RATIO = 60.0                             # stiffness of metal inserts over plastic; more changes nothing, less converges faster
AX = {"X": 0, "Y": 1, "Z": 2}
_CORNER = np.array([(i, j, k) for k in (0, 1) for j in (0, 1) for i in (0, 1)])       # local node order


def voxelize(shape, h: float, tol: float = 0.05) -> tuple[np.ndarray, np.ndarray]:
    """Boolean grid of element centres inside a CAD shape (parity count of the surface along Z)."""
    pts, tri = shape.tessellate(tol, 0.2)
    v = np.array([(p.x, p.y, p.z) for p in pts])
    lo = v.min(0) - h
    n = np.ceil((v.max(0) + h - lo) / h).astype(int)
    eps = np.array([1.3e-4, 2.1e-4])                                       # keeps rays off triangle edges
    solid = _fill(v[np.array(tri)], lo, n, h, eps)
    return solid, lo


@nb.njit(cache=True)
def _fill(tri, lo, n, h, eps):
    nx, ny, nz = n
    flips = np.zeros((nx, ny, nz + 1), np.int32)
    for t in range(tri.shape[0]):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-12:
            continue
        i0 = max(0, int((min(a[0], b[0], c[0]) - lo[0]) / h - 1))
        i1 = min(nx, int((max(a[0], b[0], c[0]) - lo[0]) / h + 2))
        j0 = max(0, int((min(a[1], b[1], c[1]) - lo[1]) / h - 1))
        j1 = min(ny, int((max(a[1], b[1], c[1]) - lo[1]) / h + 2))
        for i in range(i0, i1):
            x = lo[0] + (i + 0.5) * h + eps[0]
            for j in range(j0, j1):
                y = lo[1] + (j + 0.5) * h + eps[1]
                u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / det
                w = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / det
                if u >= 0 and w >= 0 and u + w <= 1:
                    z = a[2] + u * (b[2] - a[2]) + w * (c[2] - a[2])
                    k = min(max(int(math.ceil((z - lo[2]) / h - 0.5)), 0), nz)
                    flips[i, j, k] += 1
    out = np.zeros((nx, ny, nz), np.bool_)
    for i in range(nx):
        for j in range(ny):
            s = 0
            for k in range(nz):
                s += flips[i, j, k]
                out[i, j, k] = s % 2 == 1
    return out


def elasticity(E_p: float, E_n: float, nu: float, build: str) -> np.ndarray:
    """6x6 stiffness (xx, yy, zz, yz, zx, xy) with the layer normal along `build`."""
    a = AX[build]
    S = np.zeros((6, 6))
    for i in range(3):
        S[i, i] = 1 / (E_n if i == a else E_p)
        for j in range(3):
            if i != j:
                S[i, j] = -nu / E_p
    G_p, G_n = E_p / (2 * (1 + nu)), E_n / (2 * (1 + nu))
    for m, (i, j) in enumerate(((1, 2), (2, 0), (0, 1))):
        S[3 + m, 3 + m] = 1 / (G_n if a in (i, j) else G_p)
    return np.linalg.inv(S)


def _bmat(xi, h):
    s = 2 * _CORNER - 1
    d = np.empty((8, 3))
    for a in range(3):
        o = [q for q in range(3) if q != a]
        d[:, a] = s[:, a] * (1 + s[:, o[0]] * xi[o[0]]) * (1 + s[:, o[1]] * xi[o[1]]) / 8 * 2 / h
    B = np.zeros((6, 24))
    for n in range(8):
        x, y, z = d[n]
        B[:, 3 * n:3 * n + 3] = [[x, 0, 0], [0, y, 0], [0, 0, z], [0, z, y], [z, 0, x], [y, x, 0]]
    return B


def element(C, h):
    """Brick stiffness with incompatible bending modes condensed out (no shear locking in thin walls)."""
    g = 1 / math.sqrt(3)
    Kuu, Kua, Kaa = np.zeros((24, 24)), np.zeros((24, 9)), np.zeros((9, 9))
    for p in ((a, b, c) for a in (-g, g) for b in (-g, g) for c in (-g, g)):
        B = _bmat(p, h)
        G = np.zeros((6, 9))
        for m in range(3):                                                  # bubble modes 1 - xi_m^2
            d = [0.0, 0.0, 0.0]
            d[m] = -2 * p[m] * 2 / h
            x, y, z = d
            G[:, 3 * m:3 * m + 3] = [[x, 0, 0], [0, y, 0], [0, 0, z], [0, z, y], [z, 0, x], [y, x, 0]]
        w = (h / 2) ** 3
        Kuu += w * B.T @ C @ B
        Kua += w * B.T @ C @ G
        Kaa += w * G.T @ C @ G
    return Kuu - Kua @ np.linalg.solve(Kaa, Kua.T)


@nb.njit(parallel=True, cache=True)
def _matvec(K, conn, scale, start, x, y):
    """y += sum of element stiffness times x. Elements are sorted by colour, so no two threads share a node."""
    for c in range(8):
        for e in nb.prange(start[c], start[c + 1]):
            u = np.empty(24)
            for a in range(8):
                n = 3 * conn[e, a]
                u[3 * a], u[3 * a + 1], u[3 * a + 2] = x[n], x[n + 1], x[n + 2]
            s = scale[e]
            for a in range(8):
                n = 3 * conn[e, a]
                for d in range(3):
                    r = 0.0
                    for q in range(24):
                        r += K[3 * a + d, q] * u[q]
                    y[n + d] += s * r


class Part:
    """One printed part. `core` < 1 weakens everything deeper than `skin` mm to stand for sparse infill.

    `steel(x, y, z)` marks elements of metal parts that were joined to the shape, such as a clamped shaft."""

    def __init__(self, shape, h, build, E_p, E_n, nu, core=1.0, skin=1.7, steel=None):
        solid, lo = voxelize(shape, h)
        lab, n = ndimage.label(solid)
        if n > 1:                                                           # drop loose crumbs of the grid
            solid = lab == 1 + int(np.argmax(ndimage.sum(solid, lab, range(1, n + 1))))
        self.h, self.lo, self.solid, self.build = h, lo, solid, build
        ijk = np.argwhere(solid)
        depth = (ndimage.distance_transform_edt(solid) * h)[solid]
        colour = (ijk % 2) @ (1, 2, 4)
        order = np.argsort(colour, kind="stable")
        self.ijk = ijk[order]
        self.start = np.r_[0, np.cumsum(np.bincount(colour, minlength=8))]
        shape_n = np.array(solid.shape) + 1
        flat = lambda q: (q[..., 0] * shape_n[1] + q[..., 1]) * shape_n[2] + q[..., 2]  # noqa: E731
        ids = flat(self.ijk[:, None, :] + _CORNER[None])
        used, conn = np.unique(ids, return_inverse=True)
        self.conn = conn.reshape(ids.shape).astype(np.int64)
        g = np.stack(np.unravel_index(used, shape_n), 1)
        self.xyz = lo + g * h
        self.cen = lo + (self.ijk + 0.5) * h
        self.C = elasticity(E_p, E_n, nu, build)
        self.K = element(self.C, h)
        self.scale = np.where(depth[order] <= skin + 0.51 * h, 1.0, core)
        self.metal = np.zeros(len(self.ijk), bool) if steel is None else steel(*self.cen.T)
        self.scale[self.metal] = STEEL_RATIO
        self.nn = len(used)
        self.kdiag = np.zeros(3 * self.nn)                                  # supports as springs to ground
        self.f = np.zeros(3 * self.nn)
        self.near = np.zeros(self.nn, bool)                                 # load and support patches

    def nodes(self, where) -> np.ndarray:
        """Surface nodes selected by a function of the coordinate arrays x, y, z."""
        cnt = np.bincount(self.conn.ravel(), minlength=self.nn)
        n = np.flatnonzero((cnt < 8) & where(*self.xyz.T))
        assert len(n), "empty node patch"
        self.near[n] = True
        return n

    def load(self, where, F):
        n = self.nodes(where)
        for a in range(3):
            self.f[3 * n + a] += F[a] / len(n)

    def support(self, where, k=(1e5, 1e5, 1e5)):
        """Total spring stiffness k (N/mm) per direction, spread over the patch."""
        n = self.nodes(where)
        for a in range(3):
            self.kdiag[3 * n + a] += k[a] / len(n)

    def solve(self, tol=1e-6, itmax=20000):
        d = np.zeros(3 * self.nn)
        np.add.at(d, (3 * self.conn[:, :, None] + np.arange(3)).reshape(len(self.conn), 24), self.scale[:, None] * np.diag(self.K))
        M = 1 / (d + self.kdiag)

        def A(x):
            y = self.kdiag * x
            _matvec(self.K, self.conn, self.scale, self.start, x, y)
            return y
        x, r = np.zeros_like(self.f), self.f.copy()
        z = M * r
        p, rz, r0 = z.copy(), r @ z, np.linalg.norm(r)
        for it in range(itmax):
            q = A(p)
            a = rz / (p @ q)
            x += a * p
            r -= a * q
            if np.linalg.norm(r) < tol * r0:
                break
            z = M * r
            new = r @ z
            p = z + new / rz * p
            rz = new
        else:
            raise RuntimeError("solver did not converge")
        self.u, self.iterations = x.reshape(-1, 3), it + 1
        self.reaction = -(self.kdiag * x).reshape(-1, 3).sum(0)
        return self

    def stress(self, reach=1) -> np.ndarray:
        """Element stresses (n, 6), averaged over a (2 reach + 1)^3 block of solid neighbours."""
        B = _bmat((0, 0, 0), self.h)
        s = (self.u[self.conn].reshape(-1, 24) @ (self.C @ B).T) * self.scale[:, None]
        if not reach:
            return s
        grid, w = np.zeros(self.solid.shape), np.zeros(self.solid.shape)
        size = 2 * reach + 1
        ix = tuple(self.ijk.T)
        w[ix] = ~self.metal                                                 # plastic only
        wt = ndimage.uniform_filter(w, size, mode="constant")
        out = np.empty_like(s)
        for c in range(6):
            grid[ix] = np.where(self.metal, 0, s[:, c])
            out[:, c] = (ndimage.uniform_filter(grid, size, mode="constant") / np.maximum(wt, 1e-9))[ix]
        return out

    def clear_of_patches(self, dist) -> np.ndarray:
        """Elements farther than dist from any load or support patch: contact spots are not real stress."""
        from scipy.spatial import cKDTree
        d, _ = cKDTree(self.xyz[self.near]).query(self.cen, distance_upper_bound=dist)
        return ~np.isfinite(d) & ~self.metal


def layer_stresses(s: np.ndarray, build: str) -> dict:
    """Split a stress field into what the layers and the bonds between them feel."""
    a = AX[build]
    b, c = [q for q in range(3) if q != a]
    sh = {frozenset((1, 2)): 3, frozenset((2, 0)): 4, frozenset((0, 1)): 5}
    m, r = (s[:, b] + s[:, c]) / 2, np.hypot((s[:, b] - s[:, c]) / 2, s[:, sh[frozenset((b, c))]])
    return {"in_layer_tension": m + r, "in_layer_compression": -(m - r), "across_tension": s[:, a], "across_compression": -s[:, a],
            "layer_shear": np.hypot(s[:, sh[frozenset((a, b))]], s[:, sh[frozenset((a, c))]])}


def verify_solver() -> dict:
    """Cantilever 40 x 8 x 8 mm: tip deflection and root stress against beam theory."""
    import cadquery as cq
    L, b, F, E = 40.0, 8.0, 10.0, 2000.0
    p = Part(cq.Workplane("XY").box(L, b, b, centered=(False, True, True)).val(), 1.0, "Z", E, E, 0.0)
    p.support(lambda x, y, z: x < 0.3, (1e9, 1e9, 1e9))
    p.load(lambda x, y, z: x > L - 0.3, (0, 0, -F))
    p.solve(1e-8)
    I = b ** 4 / 12
    tip = -p.u[p.xyz[:, 0] > L - 0.3, 2].mean()
    ref = F * L ** 3 / (3 * E * I) + F * L / (E / 2 * b * b * 5 / 6)
    s = p.stress(0)
    at = (abs(p.cen[:, 0] - 10.5) < 0.6) & (p.cen[:, 2] > b / 2 - 0.6)
    x = p.cen[at, 0].mean()
    sref = F * (L - x) * p.cen[at, 2].mean() / I
    return {"tip_deflection_error_pct": 100 * (tip / ref - 1), "bending_stress_error_pct": 100 * (s[at, 0].mean() / sref - 1)}


if __name__ == "__main__":
    print(verify_solver())
