"""numba kernels for the exact checks: solids as intervals along parallel rays, and a box test between two meshes."""

from __future__ import annotations

import numpy as np
from numba import njit


@njit(cache=True)
def ray_hits(tri, x0, y0, px, nx, ny):
    """Rays along +Z on a grid against one closed mesh. Returns (start, z): sorted crossings of ray i are z[start[i]:start[i+1]].

    A ray with an odd number of crossings slipped through a seam and is dropped; its neighbours still see the surface.
    """
    count = np.zeros(nx * ny + 1, np.int64)
    start = count
    z = np.empty(0)
    for fill in (False, True):
        if fill:
            start = np.zeros(nx * ny + 1, np.int64)
            for i in range(nx * ny):
                start[i + 1] = start[i] + count[i]
            z = np.empty(start[-1])
            count[:] = 0
        for n in range(tri.shape[0]):
            ax, ay, az = tri[n, 0]
            bx, by, bz = tri[n, 1]
            cx, cy, cz = tri[n, 2]
            area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(area) < 1e-12:
                continue
            i0, i1 = max(int(np.ceil((min(ay, by, cy) - y0) / px)), 0), min(int((max(ay, by, cy) - y0) / px), ny - 1)
            j0, j1 = max(int(np.ceil((min(ax, bx, cx) - x0) / px)), 0), min(int((max(ax, bx, cx) - x0) / px), nx - 1)
            for i in range(i0, i1 + 1):
                y = y0 + i * px
                for j in range(j0, j1 + 1):
                    x = x0 + j * px
                    u = ((bx - x) * (cy - y) - (by - y) * (cx - x)) / area
                    v = ((cx - x) * (ay - y) - (cy - y) * (ax - x)) / area
                    w = 1.0 - u - v
                    if u >= 0 and v >= 0 and w >= 0:
                        r = i * nx + j
                        if fill:
                            z[start[r] + count[r]] = u * az + v * bz + w * cz
                        count[r] += 1
    for r in range(nx * ny):
        a, b = start[r], start[r + 1]
        z[a:b] = np.sort(z[a:b])
    return start, z


@njit(cache=True)
def conflicts(ps, pz, hs, hz, travel, eps):
    """Rows (ray, enter, leave): the range of travel along +Z in which a part interval overlaps a housing interval."""
    out = []
    for r in range(len(ps) - 1):
        np_, nh = ps[r + 1] - ps[r], hs[r + 1] - hs[r]
        if np_ == 0 or nh == 0 or np_ % 2 or nh % 2:
            continue
        for i in range(ps[r], ps[r + 1], 2):
            for j in range(hs[r], hs[r + 1], 2):
                t0, t1 = hz[j] - pz[i + 1] + eps, hz[j + 1] - pz[i] - eps
                if t1 > t0 and t1 > 0 and t0 < travel:
                    out.append((float(r), max(t0, 0.0), min(t1, travel)))
    res = np.empty((len(out), 3))
    for k in range(len(out)):
        res[k, 0], res[k, 1], res[k, 2] = out[k]
    return res


@njit(cache=True)
def boxes_touch(alo, ahi, blo, bhi, gap):
    """Does any box of a come within `gap` of any box of b, measured per axis? Sorted along x, so most pairs are never looked at."""
    order = np.argsort(blo[:, 0])
    blo, bhi = blo[order], bhi[order]
    widest = (bhi[:, 0] - blo[:, 0]).max()
    for i in range(len(alo)):
        j = np.searchsorted(blo[:, 0], alo[i, 0] - gap - widest)
        while j < len(blo) and blo[j, 0] <= ahi[i, 0] + gap:
            if (bhi[j, 0] >= alo[i, 0] - gap and blo[j, 1] <= ahi[i, 1] + gap and bhi[j, 1] >= alo[i, 1] - gap
                    and blo[j, 2] <= ahi[i, 2] + gap and bhi[j, 2] >= alo[i, 2] - gap):
                return True
            j += 1
    return False
