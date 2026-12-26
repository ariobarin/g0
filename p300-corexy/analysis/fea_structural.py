"""3D space-frame FEA of the P300 CoreXY (Rev 3.0): statics, modal analysis, stress and safety factors.

12-DOF Timoshenko beams with consistent mass, semi-rigid corner joints, linear-guide and
bearing springs, and CoreXY belts modelled as cables running over the real pulley positions.
Units: N, mm, tonne, s (so E is in MPa and frequency comes out in rad/s).
The belt-loaded printed parts are solved separately as 3D solids, layer by layer, in printed_parts.py.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from mpl_toolkits.mplot3d.art3d import Line3DCollection
from matplotlib.colors import LinearSegmentedColormap
from scipy.linalg import cho_factor, cho_solve, eigh

import printed_parts
from _common import *  # noqa: F403
from _common import P, S, G

KG = 1e-3                      # kg -> tonne
BIG, BIGR = 1e6, 1e9           # near-rigid link stiffness (N/mm, N.mm/rad)
ZETA = 0.05                    # modal damping used for frequency response

# Hiwin MGN catalogue 2023, table 3.77: MGN12H radial rigidity at Z0 preload = 63 N/um
K_MGN = 63e3                                   # N/mm
KR_MGN_PITCH = K_MGN * 32.4 ** 2 / 12          # N.mm/rad, load spread over the 32.4 mm block
KR_MGN_ROLL = K_MGN * 9.0 ** 2 / 4
K_BRG, KR_BRG = 1.0e4, 2.0e6                   # LM8LUU radial and tilt stiffness (assumed)
K_BOLT = 15e3                                  # N/mm, M5 + T-nut in a 6 mm slot (assumed)

A_RAIL = MU_RAIL * 1e-3 / (RHO_ST * 1e-9) / 1.0            # mm^2 from 650 g/m
_f = A_RAIL / (P.RAIL_W * P.RAIL_H)                        # grooves/holes reduction
I_RAIL_FLAT = _f * P.RAIL_W * P.RAIL_H ** 3 / 12           # bending across the 8 mm height
I_RAIL_EDGE = _f * P.RAIL_H * P.RAIL_W ** 3 / 12           # bending across the 12 mm width
J_RAIL = _f * 0.196 * P.RAIL_W * P.RAIL_H ** 3             # b/t = 1.5 rectangle
K_SLIP = 20e3                                              # N/mm per M3 rail screw (assumed)
RAIL_SCREW_S = 2 * P.RAIL_HOLE_PITCH                       # a screw in every second hole
X_RAIL_L = X_RAIL_LEN                                      # stock 350 mm rail, screws at a 50 mm pitch


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Sec:
    """Beam section. Local x runs along the beam, local z is given by the element's `up`."""
    kind: str
    EA: float
    EIy: float        # bending in the local x-z plane
    EIz: float        # bending in the local x-y plane
    GJ: float
    GAs: float
    mu: float         # t/mm
    rJ: float         # rotary inertia per length, t.mm
    E: float          # modulus of the member whose stress is recovered
    A: float
    c: tuple          # (half-depth y, half-depth z), mm
    t_tors: float     # wall for torsional shear tau = T t / J
    J: float


EXT_S = Sec("extrusion", E_AL * A_EXT, E_AL * I_EXT, E_AL * I_EXT, G_AL * J_EXT,
            G_AL * A_EXT * 0.4, MU_EXT * 1e-6, 2 * I_EXT * RHO_AL * 1e-12, E_AL, A_EXT,
            (10.0, 10.0), 1.8, J_EXT)


def composite_ei(k_slip: float, L: float = P.RAIL_LEN) -> tuple[float, float]:
    """Moehler gamma-method EI (N.mm^2) of extrusion + bolted rail, rail offset in bending."""
    e = P.EXT / 2 + P.RAIL_H / 2
    ea1, ea2 = E_ST * A_RAIL, E_AL * A_EXT
    g = 1 / (1 + math.pi ** 2 * ea1 * RAIL_SCREW_S / (k_slip * L ** 2)) if k_slip else 0.0
    a2 = g * ea1 * e / (g * ea1 + ea2)
    a1 = e - a2
    return E_AL * I_EXT + E_ST * I_RAIL_FLAT + g * ea1 * a1 ** 2 + ea2 * a2 ** 2, g


EI_COMP, GAMMA = composite_ei(K_SLIP)
_rail = dict(EA=EXT_S.EA + GAMMA * E_ST * A_RAIL, GJ=EXT_S.GJ + G_ST * J_RAIL,
             mu=EXT_S.mu + MU_RAIL * 1e-6)
Y_RAILED = replace(EXT_S, EIy=EI_COMP, EIz=E_AL * I_EXT + E_ST * I_RAIL_EDGE, **_rail)
X_RAILED = replace(EXT_S, EIz=composite_ei(K_SLIP, X_RAIL_L)[0], EIy=E_AL * I_EXT + E_ST * I_RAIL_EDGE, **_rail)


def rect(b: float, h: float, E: float, Gm: float, rho: float, kind: str) -> Sec:
    """Solid rectangle, b along local y and h along local z."""
    lo, hi = min(b, h), max(b, h)
    J = hi * lo ** 3 * (1 / 3 - 0.21 * lo / hi * (1 - (lo / hi) ** 4 / 12))
    return Sec(kind, E * b * h, E * b * h ** 3 / 12, E * h * b ** 3 / 12, Gm * J,
               Gm * b * h * 5 / 6, rho * 1e-12 * b * h, rho * 1e-12 * (b * h ** 3 + h * b ** 3) / 12,
               E, b * h, (b / 2, h / 2), lo, J)


def rod(d: float) -> Sec:
    A, I = math.pi * d ** 2 / 4, math.pi * d ** 4 / 64
    return Sec("rod", E_ST * A, E_ST * I, E_ST * I, G_ST * 2 * I, G_ST * A * 0.9,
               RHO_ST * 1e-12 * A, RHO_ST * 1e-12 * 2 * I, E_ST, A, (d / 2, d / 2), d / 2, 2 * I)


def printed(b, h, kind="printed"):
    return rect(b, h, E_PR, G_PR, RHO_PR, kind)


def built_up(kind, rects) -> Sec:
    """Printed section from (width, height, z_centre) rectangles, bending in the x-z plane."""
    A = sum(b * h for b, h, _ in rects)
    zc = sum(b * h * z for b, h, z in rects) / A
    Iy = sum(b * h ** 3 / 12 + b * h * (z - zc) ** 2 for b, h, z in rects)
    Iz = sum(h * b ** 3 / 12 for b, h, _ in rects)
    J = sum(max(b, h) * min(b, h) ** 3 / 3 for b, h, _ in rects)
    cz = max(abs(z + s * h / 2 - zc) for _, h, z in rects for s in (-1, 1))
    return Sec(kind, E_PR * A, E_PR * Iy, E_PR * Iz, G_PR * J, G_PR * A * 0.4, RHO_PR * 1e-12 * A,
               RHO_PR * 1e-12 * (Iy + Iz), E_PR, A, (max(b for b, _, _ in rects) / 2, cz),
               min(min(b, h) for b, h, _ in rects), J)


# Printed sections measured from cad/xy_gantry.py and cad/z_stage.py.
# A/B motor mounts: plate only. The cradle wall has a 45 deg lower edge that runs out at the rear beam,
# so it gets no credit here (Rev 1: plate + 4.8 mm wall).
# The plate is modelled at 8.5 mm (the CAD has 8.6). The right plate top stays at Z 442.4, 0.6 mm
# under the lower belt, so that motor sits lower; the left plate grows upwards from Z 438.
MOUNT_T = 8.5
MOUNT_T_A = 12.7                                          # left plate: same underside (Z 433.8) as the right one
MOUNTS = {
    "rev1": {s: (built_up("ab_mount", [(47, 4.4, 440.2), (4.8, 35, 421.5)]), printed(22, 4.4, "ab_mount"), 438.0)
             for s in (-1, 1)},
    "rev3": {-1: (built_up("ab_mount", [(47, MOUNT_T_A, 433.8 + MOUNT_T_A / 2)]),
                  printed(22, MOUNT_T_A, "ab_mount"), 433.8),
             1: (built_up("ab_mount", [(47, MOUNT_T, 442.4 - MOUNT_T / 2)]),
                 printed(22, MOUNT_T, "ab_mount"), 442.4 - MOUNT_T)}}
IDLER_EAR = printed(12, 45, "idler_mount")                # upright ear behind the tensioner block
JOINT_BODY = built_up("xy_joint", [(50, 10, 436), (50, 7, 464.5), (8.4, 23, 449)])
JOINT_PAD = printed(44, 15, "xy_joint")                   # 15 mm pad over the Y carriage
X_GRIP = 160.0                                            # joint grips the beam at its M5 pair


# ---------------------------------------------------------------------------
# Finite element core
# ---------------------------------------------------------------------------
def beam_local(sec: Sec, L: float) -> tuple[np.ndarray, np.ndarray]:
    """12x12 Timoshenko stiffness and consistent mass in local axes."""
    k, m = np.zeros((12, 12)), np.zeros((12, 12))

    def put(M, idx, sub):
        M[np.ix_(idx, idx)] += sub

    put(k, [0, 6], sec.EA / L * np.array([[1, -1], [-1, 1]]))
    put(k, [3, 9], sec.GJ / L * np.array([[1, -1], [-1, 1]]))
    put(m, [0, 6], sec.mu * L / 6 * np.array([[2, 1], [1, 2]]))
    put(m, [3, 9], sec.rJ * L / 6 * np.array([[2, 1], [1, 2]]))
    sgn = np.diag([1, -1, 1, -1])           # rotation sign flips for the x-z plane
    mb = sec.mu * L / 420 * np.array([[156, 22 * L, 54, -13 * L],
                                      [22 * L, 4 * L * L, 13 * L, -3 * L * L],
                                      [54, 13 * L, 156, -22 * L],
                                      [-13 * L, -3 * L * L, -22 * L, 4 * L * L]])
    for EI, idx, flip in ((sec.EIz, [1, 5, 7, 11], False), (sec.EIy, [2, 4, 8, 10], True)):
        phi = 12 * EI / (sec.GAs * L * L)
        kb = EI / (L ** 3 * (1 + phi)) * np.array(
            [[12, 6 * L, -12, 6 * L],
             [6 * L, (4 + phi) * L * L, -6 * L, (2 - phi) * L * L],
             [-12, -6 * L, 12, -6 * L],
             [6 * L, (2 - phi) * L * L, -6 * L, (4 + phi) * L * L]])
        put(k, idx, sgn @ kb @ sgn if flip else kb)
        put(m, idx, sgn @ mb @ sgn if flip else mb)
    return k, m


def offset_matrix(r) -> np.ndarray:
    """6x6 map from node DOFs to the motion of a point rigidly offset by r."""
    x, y, z = r
    T = np.eye(6)
    T[:3, 3:] = [[0, z, -y], [-z, 0, x], [y, -x, 0]]
    return T


class Model:
    def __init__(self):
        self.xyz, self.beams, self.springs, self.masses, self.rank1 = [], [], [], [], []
        self.fixed, self.group, self.names = set(), [], {}

    def node(self, p, group="frame", name=None) -> int:
        self.xyz.append(np.asarray(p, float))
        self.group.append(group)
        if name:
            self.names[name] = len(self.xyz) - 1
        return len(self.xyz) - 1

    def beam(self, i, j, sec, up=(0, 0, 1)):
        self.beams.append((i, j, sec, np.asarray(up, float)))

    def line(self, p0, p1, sec, breaks=(), h=40.0, group="frame", up=(0, 0, 1)):
        """Straight member split at `breaks` (points) and to elements no longer than h.

        `sec` may be a function of the element midpoint. Returns lookup(point) -> node id.
        """
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        d = p1 - p0
        t = sorted({0.0, 1.0, *(round(float(np.dot(np.asarray(b) - p0, d) / np.dot(d, d)), 9)
                                for b in breaks)})
        ts = [0.0]
        for a, b in zip(t, t[1:]):
            n = max(1, math.ceil((b - a) * np.linalg.norm(d) / h - 1e-9))
            ts += [a + (b - a) * (i + 1) / n for i in range(n)]
        ids = [self.node(p0 + d * s, group) for s in ts]
        for a, b, sa, sb in zip(ids, ids[1:], ts, ts[1:]):
            self.beam(a, b, sec(p0 + d * (sa + sb) / 2) if callable(sec) else sec, up)

        def at(p):
            n = min(ids, key=lambda i: np.linalg.norm(self.xyz[i] - p))
            assert np.linalg.norm(self.xyz[n] - p) < 1e-3, f"no node at {p}"
            return n
        return at

    def link(self, i, j, k6):
        """Six global-axis springs acting at node j, with node i rigidly offset to j."""
        self.springs.append((i, j, np.asarray(k6, float)))

    def mass(self, i, kg, offset=(0, 0, 0), group=None, size=20.0):
        self.masses.append((i, kg * KG, np.asarray(offset, float), group, size))

    def belt(self, pts, L, k, rotor, sign):
        """Cable through (node, offset) points; rotor DOF feeds belt in or out."""
        row = {}
        pos = [self.xyz[n] + np.asarray(o, float) for n, o in pts]
        for (a, oa), (b, ob), pa, pb in zip(pts, pts[1:], pos, pos[1:]):
            u = (pb - pa) / np.linalg.norm(pb - pa)
            for n, o, s in ((a, oa, -1), (b, ob, 1)):
                row[n] = row.get(n, 0) + s * u @ offset_matrix(o)[:3]
        row[rotor] = sign * np.eye(6)[0]
        self.rank1.append((row, k / L))
        return len(self.rank1) - 1

    # -- assembly -----------------------------------------------------------
    def assemble(self):
        n = 6 * len(self.xyz)
        K = np.zeros((n, n))
        self.M_group = {}
        M = np.zeros((n, n))
        dof = lambda i: np.arange(6 * i, 6 * i + 6)
        self.el = []
        for i, j, sec, up in self.beams:
            d = self.xyz[j] - self.xyz[i]
            L = np.linalg.norm(d)
            ex = d / L
            if abs(ex @ up) > 0.99:
                up = np.array([1.0, 0, 0])
            ey = np.cross(up, ex)
            ey /= np.linalg.norm(ey)
            R = np.array([ex, ey, np.cross(ex, ey)])
            T = np.kron(np.eye(4), R)
            k, m = beam_local(sec, L)
            ix = np.r_[dof(i), dof(j)]
            K[np.ix_(ix, ix)] += T.T @ k @ T
            self._addm(M, ix, T.T @ m @ T, self.group[i])
            self.el.append((ix, T, k))
        for i, j, k6 in self.springs:
            B = np.hstack([-offset_matrix(self.xyz[j] - self.xyz[i]), np.eye(6)])
            ix = np.r_[dof(i), dof(j)]
            K[np.ix_(ix, ix)] += B.T @ (k6[:, None] * B)
        for i, m, r, grp, size in self.masses:
            T = offset_matrix(r)
            I = m * size ** 2 / 6
            self._addm(M, dof(i), T.T @ np.diag([m, m, m, I, I, I]) @ T, grp or self.group[i])
        for row, k in self.rank1:
            ix = np.concatenate([dof(i) for i in row])
            g = np.concatenate(list(row.values()))
            K[np.ix_(ix, ix)] += k * np.outer(g, g)
        for i in range(len(self.xyz)):          # connection nodes carry no part: give them 1 g
            if M[6 * i, 6 * i] < 1e-9:
                self._addm(M, dof(i), 1e-6 * np.diag([1, 1, 1, 60.0, 60.0, 60.0]), self.group[i])
        free = np.setdiff1d(np.arange(n), sorted(self.fixed))
        self.K, self.M, self.free, self.n = K, M, free, n
        self.cho = cho_factor(K[np.ix_(free, free)])
        return self

    def _addm(self, M, ix, m, grp):
        M[np.ix_(ix, ix)] += m
        G_ = self.M_group.setdefault(grp, np.zeros_like(M))
        G_[np.ix_(ix, ix)] += m

    @staticmethod
    def gvec(row, n):
        g = np.zeros(n)
        for node, v in row.items():
            g[6 * node:6 * node + 6] += v
        return g

    def solve(self, f):
        u = np.zeros(self.n)
        u[self.free] = cho_solve(self.cho, f[self.free])
        return u

    def modes(self, nev):
        ff = np.ix_(self.free, self.free)
        w2, v = eigh(self.K[ff], self.M[ff], subset_by_index=[0, nev - 1])
        V = np.zeros((self.n, nev))
        V[self.free] = v
        return np.sqrt(np.maximum(w2, 0)) / (2 * math.pi), V

    def inertia(self, a, groups=None):
        """d'Alembert load for a uniform acceleration a (mm/s^2) of the given mass groups."""
        r = np.zeros(self.n)
        for k in range(3):
            r[k::6] = a[k]
        return -sum(Mg for g, Mg in self.M_group.items() if groups is None or g in groups) @ r

    def force(self, node, F, offset=(0, 0, 0)):
        f = np.zeros(self.n)
        f[6 * node:6 * node + 6] = offset_matrix(offset)[:3].T @ np.asarray(F, float)
        return f

    def point(self, u, node, offset=(0, 0, 0)):
        return (offset_matrix(offset) @ u[6 * node:6 * node + 6])[:3]

    def disp(self, u):
        return u.reshape(-1, 6)[:, :3]

    def stresses(self, u, kind):
        """Peak von Mises (MPa) over all elements of one kind: axial + biaxial bending + shear."""
        best = (0.0, None)
        for (i, j, sec, _), (ix, T, k) in zip(self.beams, self.el):
            if sec.kind != kind:
                continue
            q = k @ T @ u[ix]
            for e, s in ((0, -1), (6, 1)):
                N, Vy, Vz, Tq, My, Mz = s * q[e:e + 6]
                # EA/EI ratios put composite members back onto the extrusion's own stress
                sig = sec.E * (abs(N) / sec.EA + abs(My) * sec.c[1] / sec.EIy
                               + abs(Mz) * sec.c[0] / sec.EIz)
                Jshare = Tq * (sec.J * (G_AL if kind == "extrusion" else sec.GJ / sec.J)) / sec.GJ
                tau = abs(Jshare) * sec.t_tors / sec.J + 1.5 * math.hypot(Vy, Vz) / (0.4 * sec.A
                      if kind == "extrusion" else sec.A)
                vm = math.sqrt(sig ** 2 + 3 * tau ** 2)
                if vm > best[0]:
                    best = (vm, self.xyz[i if e == 0 else j])
        return best


def verify_element() -> dict:
    """Closed-form checks: cantilever tip deflection and first simply supported mode."""
    L, Fz = 440.0, 10.0
    m = Model()
    at = m.line((0, 0, 0), (L, 0, 0), EXT_S)
    m.fixed |= set(range(6))
    m.assemble()
    tip = at((L, 0, 0))
    d = m.point(m.solve(m.force(tip, (0, 0, Fz))), tip)[2]
    ref = Fz * L ** 3 / (3 * EXT_S.EIy) + Fz * L / EXT_S.GAs
    m = Model()
    at = m.line((0, 0, 0), (L, 0, 0), EXT_S)
    e = at((L, 0, 0))
    m.fixed |= {0, 1, 2, 3, 6 * e + 1, 6 * e + 2}
    f = m.assemble().modes(1)[0][0]
    q2 = (math.pi / L) ** 2                       # Timoshenko: shear and rotary inertia lower it
    fref = q2 * math.sqrt(EXT_S.EIy / EXT_S.mu / (1 + q2 * EXT_S.EIy / EXT_S.GAs)) / (2 * math.pi)
    return {"cantilever_error_pct": 100 * (d / ref - 1), "ss_mode_error_pct": 100 * (f / fref - 1)}


# ---------------------------------------------------------------------------
# Corner joints
# ---------------------------------------------------------------------------
def joint_stiffness() -> dict:
    """Rotational stiffness (N.mm/rad) of the two corner options, from their load paths."""
    # Bare 20x20 die-cast angle: one M5 per leg, 3 mm leg bending over 10 mm, 17 mm wide.
    k_leg = 3 * 70e3 * (17 * 3 ** 3 / 12) / 10 ** 3
    k1 = 1 / (1 / k_leg + 1 / K_BOLT)
    bare = 0.5 * k1 * 30 ** 2 / 2          # 30 mm lever, two legs in series, 50 % one-sided
    # Printed gusset: 60 mm legs, two M5 per leg (20 and 50 mm out), two 5 mm ribs.
    strut = E_PR * (2 * 5 * 0.35 * 60) / 84.9 * (60 / math.sqrt(2)) ** 2
    k_b = 1 / (1 / K_BOLT + 1 / (E_PR * 60 / 6))
    bolts = k_b * (40 ** 2 + 70 ** 2) / 2
    return {"bare": bare, "gusset": 1 / (1 / strut + 1 / bolts)}


KTH = joint_stiffness()


# ---------------------------------------------------------------------------
# Full machine
# ---------------------------------------------------------------------------
def build(joint="gusset", panels=False, feet="fixed", x_head=0.0, z_print=60.0, h=40.0,
          kth_scale=1.0, belt_ea=BELT_EA, x_rail=True, y_beam=P.NOMINAL_X_BEAM_Y, mount="rev3",
          spool=False) -> Model:
    m = Model()
    kth = KTH[joint] * kth_scale
    X0, X1, Y0, Y1 = P.X_LEFT_COL, P.X_RIGHT_COL, P.Y_FRONT_COL, P.Y_REAR_COL
    zb, zt = P.Z_BOT_BEAM, P.Z_TOP_BEAM
    yb = y_beam
    mount_y, mount_x = P.AB_MOTOR_B_XY[1], P.AB_MOTOR_B_XY[0]
    idl_y = P.FRONT_IDLER_R_XY[1]
    rf, rr = P.Z_ROD_XY["front_right"], P.Z_ROD_XY["rear"]

    # Columns
    col = {}
    for x in (X0, X1):
        for y in (Y0, Y1):
            col[x, y] = m.line((x, y, 0), (x, y, P.FRAME_Z), EXT_S,
                               [(x, y, zb), (x, y, zt), *((x, y, z) for z in SP_COL_Z)], h)
            base = col[x, y]((x, y, 0))
            if feet == "fixed":
                m.fixed |= {6 * base + d for d in range(6)}
            elif feet == "pinned":
                m.fixed |= {6 * base + d for d in range(3)}
            else:                                  # soft rubber feet, 12 mm tall, 20 mm dia, 5 MPa
                g = m.node((x, y, 0))
                m.fixed |= {6 * g + d for d in range(6)}
                kz = 5.0 * math.pi * 100 / P.FOOT_H
                m.link(g, base, [kz / 3, kz / 3, kz, kz * 25, kz * 25, kz * 25])
            for z in (zb, zt):
                m.mass(col[x, y]((x, y, z)), 0.12)       # bracket (85-96 cm^3) + fasteners

    def join(beam_end, col_node, axis):
        k = [K_BOLT * 4] * 3 + [kth] * 3
        k[3 + axis] = kth * 0.5                    # torsion of the beam in its joint
        m.link(beam_end, col_node, k)

    # Horizontals (cut lengths run between column faces)
    beam = {}
    for z in (zb, zt):
        for x in (X0, X1):
            s = 1 if x > 0 else -1
            br = [(x, rf[1], z), (x, P.BASE_CROSS_Y, z), (x, mount_y, z), (x, idl_y, z),
                  (x, yb, z), (x, -200, z), (x, 200, z), *((x, y, z) for y in SP_FOOT_Y)]
            sec = (lambda q: Y_RAILED if abs(q[1]) < 200 else EXT_S) if z == zt else EXT_S
            at = m.line((x, -P.INNER_Y / 2, z), (x, P.INNER_Y / 2, z), sec, br, h)
            beam["y", s, z] = at
            for y, yy in ((-P.INNER_Y / 2, Y0), (P.INNER_Y / 2, Y1)):
                join(at((x, y, z)), col[x, yy]((x, yy, z)), 1)
        for y in (Y0, Y1):
            br = [(mount_x, y, z), (-mount_x, y, z), (rr[0], y, z), (0, y, z)]
            at = m.line((-P.INNER_X / 2, y, z), (P.INNER_X / 2, y, z), EXT_S, br, h)
            beam["x", 1 if y > 0 else -1, z] = at
            for x, xx in ((-P.INNER_X / 2, X0), (P.INNER_X / 2, X1)):
                join(at((x, y, z)), col[xx, y]((xx, y, z)), 0)
    # Spool bracket: printed legs from the right-rear column and the right bottom Y beam to the hub
    m.spool_node = m.node((X1, P.SPOOL_MOUNT_Y, P.SPOOL_MOUNT_Z + 8.5))
    leg, bolt = printed(18, SP_LEG_W, "spool_bracket"), [K_BOLT * 2] * 3 + [K_BOLT * 2 * 9 ** 2] * 3
    for n, p in [(beam["y", 1, zb]((X1, y, zb)), (X1, y, 24.0)) for y in SP_FOOT_Y] + \
                [(col[X1, Y1]((X1, Y1, z)), (X1, Y1 - 12.0, z)) for z in SP_COL_Z]:
        q = m.node(p)
        m.link(n, q, bolt)
        m.beam(q, m.spool_node, leg)
    if spool:
        m.mass(m.spool_node, P.SPOOL_MASS_LOADED_G / 1e3 + 0.1, SPOOL_OFFSET, size=100.0)
    cz, cy = P.BASE_CROSS_Z, P.BASE_CROSS_Y
    cross = m.line((X0, cy, cz), (X1, cy, cz), EXT_S, [(-85, cy, cz), (85, cy, cz)], h)
    for x, s in ((X0, -1), (X1, 1)):
        m.link(beam["y", s, zb]((x, cy, zb)), cross((x, cy, cz)),
               [K_BOLT * 2] * 3 + [KTH["bare"]] * 3)
    m.mass(cross((-85, cy, cz)), S["psu"]["mass"] / 1e3, (0, 25, 25))
    m.mass(cross((85, cy, cz)), S["mainboard"]["mass"] / 1e3 + 0.1, (0, 25, 20))
    m.mass(beam["x", 1, zb]((mount_x, Y1, zb)), S["nema17"]["mass"] / 1e3 + 0.05, (0, -41, 36))

    if panels:       # 3 mm polycarbonate on left, right and rear, edges bolted (30 % efficient)
        sides = [((X0, Y0), (X0, Y1)), ((X1, Y0), (X1, Y1)), ((X0, Y1), (X1, Y1))]
        for a, b in sides:
            w, hh = math.dist(a, b), zt - zb
            k_p = 0.30 * 850.0 * 3.0 * w / hh
            Ld = math.hypot(w, hh)
            for lo, hi in ((a, b), (b, a)):
                n1, n2 = col[lo]((*lo, zb)), col[hi]((*hi, zt))
                u = (m.xyz[n2] - m.xyz[n1]) / Ld
                m.rank1.append(({n1: np.r_[-u, 0, 0, 0], n2: np.r_[u, 0, 0, 0]},
                                k_p / 2 * (Ld / w) ** 2))
            for q in (a, b):
                for z in (zb, zt):
                    m.mass(col[q]((*q, z)), 0.45 * 0.44 * 3e-3 * 1200 / 4)

    # Printed corner mounts: rear motor plate, front upright ear carrying the tensioner block
    zp = 442.0
    mounts = {}
    kb = [K_BOLT * 2] * 3 + [K_BOLT * 2 * 15 ** 2] * 3
    rigid = [BIG] * 3 + [BIGR] * 3
    for s in (-1, 1):
        c = m.node((s * mount_x, mount_y, zp))
        r1 = m.node((s * P.INNER_X / 2, mount_y + 8, zp))
        r2 = m.node((s * mount_x, P.INNER_Y / 2, zp))
        m.link(beam["y", s, zt]((s * X1, mount_y, zt)), r1, kb)
        m.link(beam["x", 1, zt]((s * mount_x, Y1, zt)), r2, kb)
        rear, side, seat = MOUNTS[mount][s]
        m.beam(r1, c, side)
        m.beam(r2, c, rear)
        m.mass(c, 0.045 + S["nema17"]["mass"] / 1e3, (0, 0, seat - 20 - zp))
        mounts["rear", s] = c
        root = m.node((s * mount_x, Y0 - 4, 447))            # ear foot, on both front beams
        top = m.node((s * mount_x, Y0 - 4, 466))             # tension-screw height
        c = m.node((s * mount_x, idl_y, 451))
        m.link(beam["x", -1, zt]((s * mount_x, Y0, zt)), root, kb)
        m.link(beam["y", s, zt]((s * X1, idl_y, zt)), root, kb)
        m.beam(root, top, IDLER_EAR)
        m.link(top, c, rigid)
        m.mass(c, 0.045 + 2 * S["idler_20t"]["mass"] / 1e3)
        mounts["front", s] = c

    # Gantry
    xs = X_RAILED if x_rail else EXT_S
    zx = P.X_BEAM_CENTER_Z
    # The square-cut 359 mm beam reaches |X| = 179.5 inside the printed joints; it is free between the grip screws
    xb = m.line((-X_GRIP, yb, zx), (X_GRIP, yb, zx), xs, [(x_head, yb, zx), (0, yb, zx)], h, "gantry")
    joints = {}
    for s in (-1, 1):
        c = m.node((s * X1, yb, zx), "gantry", f"carr{s}")
        edge = m.node((s * (X1 - P.CARR_W / 2), yb, zx), "gantry")
        inner = m.node((s * 200, yb, zx), "gantry", f"joint{s}")
        m.link(c, edge, rigid)
        m.beam(edge, inner, JOINT_PAD)
        m.beam(inner, xb((s * X_GRIP, yb, zx)), JOINT_BODY)
        m.link(beam["y", s, zt]((s * X1, yb, zt)), c,
               [K_MGN, 0, K_MGN, KR_MGN_PITCH, KR_MGN_ROLL, KR_MGN_PITCH])
        m.mass(c, M_CARR)
        # joint, idlers and the clamped beam end; the printed beams above already carry some mass
        own = JOINT_BODY.mu * 40 / KG + JOINT_PAD.mu * 6.5 / KG
        m.mass(inner, M_XY_JOINT - own + 2 * S["idler_20t"]["mass"] / 1e3
               + MU_EXT * (X_BEAM_LEN / 2 - X_GRIP) / 1e3, (0, -15, 0))
        joints[s] = inner

    # Toolhead: rigid body on the X carriage
    th = m.node((x_head, yb - 16.5, zx), "tool", "tool")
    m.link(xb((x_head, yb, zx)), th, [0, K_MGN, K_MGN, KR_MGN_ROLL, KR_MGN_PITCH, KR_MGN_PITCH])
    # centre of mass from the CAD part positions: 30 mm in front of and 39 mm above beam centre
    m.mass(th, M_TOOL, (0, -13.5, 39), size=45.0)
    m.nozzle = (0, P.NOZZLE_OFFSET_Y_FROM_BEAM + 16.5, P.NOZZLE_Z - zx)
    m.xb, m.zx, m.yb = xb, zx, yb

    # Belts, routed as in cad/xy_gantry.py: clamp, joint idler, rear motor (180 deg), front idler on
    # the same side, front idler on the far side, joint idler, clamp. A is the upper belt.
    ybelt = yb + BELT_Y
    m.rotors, m.belts = [], []
    for s, z in ((-1, P.BELT_UPPER_Z), (1, P.BELT_LOWER_Z)):       # A = rear-left, B = rear-right
        rot = m.node((s * mount_x, mount_y, 420), "rotor")
        m.fixed |= {6 * rot + d for d in range(1, 6)}
        m.mass(rot, M_ROTOR_EQ, size=0.0)
        k_mag = 50 * T_PEAK * 1e3 / PULLEY_R ** 2                  # rotor field stiffness, N/mm
        rowm = {rot: np.eye(6)[0], mounts["rear", s]: -PULLEY_R * np.eye(6)[5]}
        m.rank1.append((rowm, k_mag))
        at_mount = lambda k, q: (mounts[k, q], np.array([q * mount_x, m.xyz[mounts[k, q]][1], z])
                                 - m.xyz[mounts[k, q]])
        J = lambda q: (joints[q], np.array([q * mount_x, ybelt, z]) - m.xyz[joints[q]])
        H = lambda q: (th, np.array([x_head + q * BELT_CLAMP_U, ybelt, z]) - m.xyz[th])
        seg1 = [H(s), J(s), at_mount("rear", s)]
        seg2 = [at_mount("rear", s), at_mount("front", s), at_mount("front", -s), J(-s), H(-s)]
        for seg, sg in ((seg1, 1), (seg2, -1)):
            pts = [m.xyz[n] + np.asarray(o) for n, o in seg]
            L = sum(np.linalg.norm(b - a) for a, b in zip(pts, pts[1:]))
            m.belts.append(m.belt(seg, L, belt_ea, rot, sg))
        m.rotors.append((rot, k_mag))
    m.belt_len = [belt_ea / m.rank1[b][1] for b in m.belts]

    build_bed(m, beam, z_print, h)
    return m.assemble()


def build_bed(m: Model, beam, z_print, h):
    zf = P.NOZZLE_Z - z_print - P.BED_PEI_THK - P.BED_PLATE_THK - P.BED_SPACER_H - P.EXT / 2
    zbrg = zf - P.EXT / 2 - S["z_stage"]["linear_bearing_center_below_bar_bottom"]
    yf, yr = P.BED_CENTER_Y - 120, P.BED_CENTER_Y + 120
    # The 350 mm front bar ends 8 mm short of the leadscrews, so each front station hangs from its
    # yoke, bolted to the bar 21 mm inboard of the screw (FY_M5 in cad/z_stage.py).
    fx = P.Z_LEADSCREW_XY["front_right"][0] - 21.0
    lf, lr = P.BED_FRONT_BAR_LEN / 2, P.BED_REAR_BAR_LEN / 2
    g = "bed"
    front = m.line((-lf, yf, zf), (lf, yf, zf), EXT_S,
                   [(x, yf, zf) for x in (-fx, -120, 0, 120, fx)], h, g)
    rear = m.line((-lr, yr, zf), (lr, yr, zf), EXT_S,
                  [(x, yr, zf) for x in (-120, 0, 120)], h, g)
    spine = m.line((0, yf + 10, zf), (0, yf + 10 + P.BED_SPINE_LEN, zf), EXT_S, (), h, g)
    kj = [K_BOLT * 2] * 3 + [KTH["gusset"]] * 3
    m.link(spine((0, yf + 10, zf)), front((0, yf, zf)), kj)
    m.link(spine((0, yf + 10 + P.BED_SPINE_LEN, zf)), rear((0, yr, zf)), kj)

    # Z stations: nut and bearing nodes on printed carriers
    arm, yoke = printed(40, 20, "bed_bracket"), printed(60, 20, "bed_bracket")
    stations = {}
    for name, root, off in (("front_left", front((-fx, yf, zf)), None),
                            ("front_right", front((fx, yf, zf)), None),
                            ("rear", rear((0, yr, zf)), (0, yr + 10, zf))):
        sx, sy = P.Z_LEADSCREW_XY[name]
        rx, ry_ = P.Z_ROD_XY[name]
        if off:                                    # rear yoke bolts to the rear bar face
            r = m.node(off, g)
            m.link(root, r, kj)
            root = r
        nut, brg = m.node((sx, sy, zbrg), g), m.node((rx, ry_, zbrg), g)
        if off:
            m.beam(root, nut, yoke)
            m.beam(nut, brg, yoke, up=(0, 0, 1))
        else:
            m.beam(root, nut, arm)
            m.beam(root, brg, arm)
        stations[name] = (nut, brg)

    # Bed mass budget: whatever the BOM parts do not explain goes on the three stations
    ext = MU_EXT * (P.BED_FRONT_BAR_LEN + P.BED_REAR_BAR_LEN + P.BED_SPINE_LEN) / 1e3
    plate_kg = S["heated_bed"]["mass"] / 1e3
    top_kg = (S["bed_stack"]["sheet_mass"] + S["bed_stack"]["magnet_mass"]) / 1e3
    arms_kg = sum(sec.mu * np.linalg.norm(m.xyz[i] - m.xyz[j]) for i, j, sec, _ in m.beams
                  if sec.kind == "bed_bracket") / KG
    rest = M_BED - ext - plate_kg - top_kg - 1.0 - arms_kg
    for nut, _ in stations.values():
        m.mass(nut, rest / 3)

    # Rods, clamps, bearings, screws
    z_lo, z_hi = P.Z_LOWER_CLAMP_TOP_Z, P.Z_UPPER_CLAMP_Z[0]
    for name, (nut, brg) in stations.items():
        rx, ry_ = P.Z_ROD_XY[name]
        r = m.line((rx, ry_, z_lo), (rx, ry_, z_hi), rod(P.Z_ROD_D), [(rx, ry_, zbrg)], h, "rods")
        for z_end, zc in ((z_lo, P.Z_BOT_BEAM), (z_hi, P.Z_TOP_BEAM)):
            if name == "rear":
                fn, face = beam["x", 1, zc]((rx, P.Y_REAR_COL, zc)), (rx, P.INNER_Y / 2, z_end)
            else:
                s = 1 if rx > 0 else -1
                fn = beam["y", s, zc]((s * P.X_RIGHT_COL, ry_, zc))
                face = (s * P.INNER_X / 2, ry_, z_end)
            f = m.node(face)
            m.link(fn, f, [K_BOLT * 2] * 3 + [K_BOLT * 2 * 15 ** 2] * 3)
            m.beam(f, r((rx, ry_, z_end)), printed(30 if name == "rear" else 40, 12, "z_clamp"))
            if zc == P.Z_BOT_BEAM:
                m.mass(f, S["leadscrew"]["mass"] / 1e3 + 0.04)
                k_screw = E_ST * math.pi * 5.5 ** 2 / 4 / (zbrg - 20)
                kz = 1 / (1 / k_screw + 1 / 5000.0)       # screw axial + printed thrust seat
                m.link(r((rx, ry_, z_end)), nut, [0, 0, kz, 0, 0, 0])
        m.link(r((rx, ry_, zbrg)), brg, [K_BRG, K_BRG, 0, KR_BRG, KR_BRG, 0])

    # Heated plate as an orthogonal grillage on four silicone spacers
    gx = np.array([-155, -120, -60, 0, 60, 120, 155.0])
    trib = np.r_[(gx[1] - gx[0]) / 2, (gx[2:] - gx[:-2]) / 2, (gx[-1] - gx[-2]) / 2]
    zp = zf + P.EXT / 2 + P.BED_SPACER_H + P.BED_PLATE_THK / 2
    ids = {(i, j): m.node((x, P.BED_CENTER_Y + y, zp), "bed", f"plate{i}{j}")
           for i, x in enumerate(gx) for j, y in enumerate(gx)}
    t = P.BED_PLATE_THK

    def strip(w):
        D = E_AL * t ** 3 / 12 / (1 - 0.33 ** 2)
        J = w * t ** 3 / 6
        return Sec("bed_plate", E_AL * w * t, D * w, E_AL * t * w ** 3 / 12, G_AL * J,
                   G_AL * w * t * 5 / 6, 0.0, 0.0, E_AL, w * t, (w / 2, t / 2), t, J)
    for i in range(7):
        for j in range(6):
            m.beam(ids[i, j], ids[i, j + 1], strip(trib[i]))
            m.beam(ids[j, i], ids[j + 1, i], strip(trib[i]))
    for (i, j), n in ids.items():
        share = trib[i] * trib[j] / 310.0 ** 2
        m.mass(n, (plate_kg + top_kg) * share)
        inner = 1 <= i <= 5 and 1 <= j <= 5
        if inner:
            m.mass(n, 1.0 / 25, (0, 0, 20))
    A_sp = math.pi / 4 * (16 ** 2 - 4 ** 2)
    k_ax, k_sh = 4.0 * A_sp / 16, 4.0 / 3 * A_sp / 16              # silicone, E = 4 MPa (assumed)
    m.k_spacer = k_ax
    for i, j, bar, y in ((1, 1, front, yf), (5, 1, front, yf), (1, 5, rear, yr), (5, 5, rear, yr)):
        # spacer shear plus the M3 screw as a guided cantilever through it
        k_m3 = 12 * E_ST * math.pi * 2.5 ** 4 / 64 / 16 ** 3
        m.link(bar((gx[i], y, zf)), ids[i, j], [k_sh + k_m3, k_sh + k_m3, k_ax, 1e4, 1e4, 1e4])
    m.stations, m.front, m.rear, m.zf, m.yf, m.yr = stations, front, rear, zf, yf, yr


# ---------------------------------------------------------------------------
# Spool holder (cad/frame.py: spool_holder)
# ---------------------------------------------------------------------------
SP = S["spool_holder"]
SP_ID, SP_WAIST = 26.0, 46.0                       # through bore and standoff waist, mm
SP_ROOT_X = P.FRAME_X / 2 + 7.0 + 12.5              # mandrel shoulder
SP_LOAD_X = SP_ROOT_X + P.SPOOL_MANDREL_LEN / 2     # spool centre
SP_LEG_W = 45.0                                     # mean leg width in the side-frame plane; 18 mm thick in X
SP_FOOT_Y = (4.0, 60.0)                             # cad/frame.py: two M5 into the right bottom Y beam
SP_COL_Z = (P.SPOOL_MOUNT_Z - 50.0, P.SPOOL_MOUNT_Z + 58.0)      # two M5 into the right-rear column
SPOOL_OFFSET = (SP_LOAD_X - P.X_RIGHT_COL, 0.0, -8.5)


def spool_check(m: Model) -> dict:
    """Printed spool arm as a cantilever: 1.25 kg static, 25 N (twice the weight) as design load."""
    F, a = float(SP["design_pull_n"]), float(SP["design_arm_mm"])
    static = SP["loaded_mass_g"] / 1e3 * G
    od = P.SPOOL_MANDREL_OD
    I = math.pi * (od ** 4 - SP_ID ** 4) / 64
    A = math.pi * (od ** 2 - SP_ID ** 2) / 4
    sig = F * a * od / 2 / I
    # worst case: the front leg alone takes the whole overhang moment about its 18 mm thickness
    rib = F * SPOOL_OFFSET[0] / (SP_LEG_W * 18.0 ** 2 / 6)
    KT = KT_PR
    u = m.solve(m.force(m.spool_node, (0, 0, -F), SPOOL_OFFSET))
    drop = -m.point(u, m.spool_node, SPOOL_OFFSET)[2]
    tip = F * a ** 3 / (3 * E_PR * I) + F * a / (G_PR * A * 0.5)
    return {
        "design_load_n": F, "static_load_n": static, "arm_mm": a, "cad_arm_mm": SP_LOAD_X - P.X_RIGHT_COL - 9.0,
        "section_od_id_mm": [od, SP_ID], "bending_moment_nmm": F * a, "bending_stress_mpa": sig,
        "arm_deflection_mm": tip, "Kt": KT,
        # printed with the mandrel upright, so bending pulls across the layers
        "fos_across_layers": STRENGTH_Z_PR / (KT * sig), "fos_creep_static": CREEP_PR / (KT * sig * static / F),
        "fos_creep_static_across_layers": CREEP_Z_PR / (KT * sig * static / F),
        "gusset_rib_stress_mpa": rib, "gusset_rib_fos_in_layer": STRENGTH_XY_PR / (KT * rib),
        "gusset_rib_fos_creep_static": CREEP_PR / (KT * rib * static / F),
        "bolt_tension_n": F * SPOOL_OFFSET[0] / 9.0 / 2,     # foot pair alone, 9 mm lever to the foot edge
        "bolt_shear_n": 0.0,                        # the weight presses the foot onto the beam
        "frame_drop_at_spool_mm": drop, "column_top_sway_mm": corners(m, u),
        "extrusion_vm_mpa": m.stresses(u, "extrusion")[0]}


REV2_EAR = (10.5, 10.8)          # MPa, sustained and peak: 8.25 mm Rev 2 ear, hand calculation in the DFM audit, 4.3
REV2_SPOOL_HZ = 14.5             # Rev 2 cantilever holder, re-solved in docs/PRINCIPAL_ME_AUDIT.md


# ---------------------------------------------------------------------------
# Load cases
# ---------------------------------------------------------------------------
def pretension(m: Model) -> np.ndarray:
    """Load vector giving 45 N in every belt segment after the frame has settled."""
    g = np.array([m.gvec(m.rank1[b][0], m.n) for b in m.belts])
    k = np.array([m.rank1[b][1] for b in m.belts])
    T0 = np.full(4, BELT_PRETENSION)
    for _ in range(60):
        T = T0 + k * (g @ m.solve(-T0 @ g))
        T0 += BELT_PRETENSION - T
    assert np.allclose(T, BELT_PRETENSION, atol=0.05)
    return -T0 @ g


def corners(m, u):
    return max(np.linalg.norm(m.disp(u)[i][:2]) for i, x in enumerate(m.xyz)
               if x[2] == P.FRAME_Z and m.group[i] == "frame" and abs(x[0]) == P.X_RIGHT_COL
               and abs(x[1]) == P.Y_REAR_COL)


DRAG_N, CRASH_N = 2.0, 15.0        # nozzle force while printing (plastic drag and back-pressure) and in a nozzle crash
PRINTED = ("ab_mount", "idler_mount", "xy_joint", "z_clamp", "bed_bracket")


def lc1(m):
    a = 10_000.0
    ax = ay = a / math.sqrt(2)
    pre = pretension(m)
    acc = m.inertia((ax, 0, 0), {"tool"}) + m.inertia((0, ay, 0), {"tool", "gantry"})
    rows = {}
    for name, f in (("preload", pre), ("accel", acc), ("combined", pre + acc),
                    ("combined_daf2", pre + 2 * acc)):
        u = m.solve(f)
        th = m.names["tool"]
        rows[name] = {"max_frame_disp_mm": max(np.linalg.norm(d) for d, g in zip(m.disp(u), m.group)
                                               if g == "frame"),
                      "corner_sway_mm": corners(m, u),
                      "tool_disp_mm": float(np.linalg.norm(m.point(u, th, m.nozzle))),
                      "extrusion_vm_mpa": m.stresses(u, "extrusion")[0],
                      **{f"{k}_vm_mpa": m.stresses(u, k)[0] for k in PRINTED}}
        rows[name + "_u"] = u
    rows["tool_force_n"] = [M_TOOL * ax / 1e3, M_Y * ay / 1e3]
    return rows


def lc2(rail=True):
    """Gantry sag. Returned values are relative to the unloaded machine; down is negative."""
    out = {}
    for x in (-150.0, 0.0, 150.0):
        m = build(x_head=x, x_rail=rail)
        grav = m.inertia((0, 0, G * 1e3), {"tool", "gantry"})
        push = m.force(m.names["tool"], (0, 0, -CRASH_N), m.nozzle)
        bow = lambda u: (m.point(u, m.xb((0, m.yb, m.zx)))[2]
                         - (m.point(u, m.names["carr-1"])[2] + m.point(u, m.names["carr1"])[2]) / 2)
        ug, up = m.solve(grav), m.solve(push)
        out[x] = {"beam_gravity": bow(ug), "beam_15N": bow(up), "beam_total": bow(ug + up),
                  "beam_total_abs": m.point(ug + up, m.xb((0, m.yb, m.zx)))[2],
                  "nozzle_gravity": m.point(ug, m.names["tool"], m.nozzle)[2],
                  "nozzle_15N": m.point(up, m.names["tool"], m.nozzle)[2],
                  "extrusion_vm_mpa": m.stresses(ug + up, "extrusion")[0],
                  "xy_joint_vm_mpa": m.stresses(ug + up, "xy_joint")[0], "u": ug + up}
    mid, end = out[0.0], out[150.0]
    out["traverse_sag_gravity"] = mid["nozzle_gravity"] - end["nozzle_gravity"]
    out["traverse_sag_total"] = (mid["nozzle_gravity"] + mid["nozzle_15N"]
                                 - end["nozzle_gravity"] - end["nozzle_15N"])
    return out


def lc3():
    out = {}
    for name, kw in (("bare angle brackets", dict(joint="bare")),
                     ("printed gussets", dict(joint="gusset")),
                     ("gussets + 3 panels", dict(joint="gusset", panels=True))):
        m = build(**kw)
        r = {}
        for ax, F in (("x", (50.0, 0, 0)), ("y", (0, 50.0, 0))):
            f = m.force(m.names["tool"], F)          # tool node sits at Z = 450
            u = m.solve(f)
            r[f"sway_{ax}_mm"] = corners(m, u)
            r[f"stiffness_{ax}_n_per_mm"] = 50.0 / r[f"sway_{ax}_mm"]
            r[f"vm_{ax}_mpa"] = m.stresses(u, "extrusion")[0]
        out[name] = r
    return out


def lc4():
    m = build(z_print=0.0)
    grav = m.inertia((0, 0, G * 1e3), {"bed"})
    u = m.solve(grav)
    bars = [(x, m.yf, m.front) for x in (-120, 0, 120)] + [(x, m.yr, m.rear) for x in (-120, 0, 120)]
    zb = lambda u: np.array([m.point(u, f((x, y, m.zf)))[2] for x, y, f in bars])
    st = lambda u: np.array([m.point(u, m.stations[s][0])[2] for s in P.Z_LEADSCREW_XY])
    plate = lambda u: np.array([[m.point(u, m.names[f"plate{i}{j}"])[2] for j in range(7)]
                                for i in range(7)])
    gx = np.array([-155, -120, -60, 0, 60, 120, 155.0])
    X, Y = np.meshgrid(gx, gx, indexing="ij")

    def shape(w):
        A = np.c_[np.ones(49), X.ravel(), Y.ravel()]
        c, *_ = np.linalg.lstsq(A, w.ravel(), rcond=None)
        return w - (A @ c).reshape(7, 7), c
    res, c = shape(plate(u))
    out = {"frame_sag_mm": float(zb(u).min()), "station_settle_mm": float(st(u).min()),
           "hframe_relative_sag_mm": float(zb(u).min() - st(u).mean()),
           "plate_centre_mm": float(plate(u)[3, 3]),
           "plate_flatness_pv_mm": float(np.ptp(res)),
           "gravity_tilt_mm_per_m": 1e3 * math.hypot(c[1], c[2]),
           "extrusion_vm_mpa": m.stresses(u, "extrusion")[0],
           "bed_bracket_vm_mpa": m.stresses(u, "bed_bracket")[0]}
    for name, key in (("centre", "plate33"), ("corner", "plate66")):
        up = m.solve(m.force(m.names[key], (0, 0, -10.0)))
        _, cp = shape(plate(up))
        out[f"probe_{name}_deflection_mm"] = -m.point(up, m.names[key])[2]
        out[f"probe_{name}_tilt_mm_per_m"] = 1e3 * math.hypot(cp[1], cp[2])
        out[f"probe_{name}_hframe_mm"] = float(-zb(up).min())
    out["spacer_axial_stiffness_n_per_mm"] = m.k_spacer
    out["m"], out["u"] = m, u
    return out


# ---------------------------------------------------------------------------
# Modal
# ---------------------------------------------------------------------------
def describe(m, V, i):
    """Kinetic-energy share per mass group plus dominant direction of the biggest one."""
    v = V[:, i]
    tot = v @ m.M @ v
    share = {g: float(v @ Mg @ v / tot) for g, Mg in m.M_group.items()}
    g = max(share, key=share.get)
    if g == "rotor":
        return share, "rotor"
    axes = []
    for a in range(3):
        r = np.zeros(m.n)
        r[a::6] = 1
        axes.append(abs(r @ m.M_group[g] @ v))
    names = {"frame": "Frame", "bed": "Bed", "gantry": "Gantry", "tool": "Toolhead", "rods": "Rods"}
    axis = "XYZ"[int(np.argmax(axes))]
    if share[g] >= 0.6:
        word = {"bed": "Bed bounce" if axis == "Z" else "Bed on rods",
                "gantry": "Gantry on belts" if axis == "Y" else "Gantry",
                "tool": "Toolhead on belts", "frame": "Frame sway"}.get(g, names.get(g, g))
        return share, f"{word}, {axis}"
    top = sorted((k for k in share if k in names), key=share.get, reverse=True)[:2]
    return share, f"{names[top[0]]} + {names[top[1]].lower()} sway, {axis}"


def shaper_response(m, freqs):
    """|toolhead accel / commanded accel| for X and Y moves commanded at the motor fields."""
    f, V = m.modes(60)
    w = 2 * math.pi * f
    th = 6 * m.names["tool"]
    (ra, ka), (rb, kb) = m.rotors
    T = offset_matrix(m.nozzle)
    out = {}
    # +X lengthens the motor-side run of A and shortens that of B; +Y shortens both
    for ax, sb in (("x", -1), ("y", 1)):
        F = np.zeros(m.n)
        F[6 * ra], F[6 * rb] = ka, sb * kb
        F *= -1
        d = (T @ V[th:th + 6])[0 if ax == "x" else 1]
        q = V.T @ F
        O = 2 * math.pi * freqs[:, None]
        out[ax] = np.abs(((d * q) / (w ** 2 - O ** 2 + 2j * ZETA * w * O)).sum(1))
    return out


def shaper_table(f):
    """Klipper's own shaper definitions and smoothing rule (shaper_defs.py / shaper_calibrate.py)."""
    z = 0.1
    df = math.sqrt(1 - z * z)
    td = 1 / (f * df)
    K = math.exp(-z * math.pi / df)
    Kz = math.exp(-0.75 * z * math.pi / df)
    a1 = 1 - 1 / math.sqrt(2)
    v = 0.05
    a_1 = 0.24968 + 0.24961 * v + ((0.80008 + 1.23328 * v) + (0.49599 + 3.17316 * v) * z) * z
    a_3 = 0.25149 + 0.21474 * v + ((-0.83249 + 1.41498 * v) + (0.85181 - 4.90094 * v) * z) * z
    t_2 = 0.4999 + (((0.46159 + 8.57843 * v) * v) + (((4.26169 - 108.644 * v) * v)
                    + ((1.75601 + 336.989 * v) * v) * z) * z) * z
    defs = {"zv": ([1, K], [0, 0.5 * td]),
            "mzv": ([a1, (math.sqrt(2) - 1) * Kz, a1 * Kz ** 2], [0, 0.375 * td, 0.75 * td]),
            "ei": ([a_1, 1 - a_1 - a_3, a_3], [0, t_2 * td, td])}

    def smoothing(A, T, accel, scv=5.0):
        ts = sum(a * t for a, t in zip(A, T)) / sum(A)
        o90 = sum(a * (scv + accel / 2 * (t - ts)) * (t - ts) for a, t in zip(A, T) if t >= ts)
        o180 = sum(a * accel / 2 * (t - ts) ** 2 for a, t in zip(A, T))
        return max(o90 * math.sqrt(2), o180) / sum(A)
    out = {}
    for n, (A, T) in defs.items():
        lo, hi = 1.0, 1e6
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if smoothing(A, T, mid) < 0.12 else (lo, mid)
        out[n] = lo
    return out




# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------
SEQ = LinearSegmentedColormap.from_list("seq", ["#b6d5f8", "#6aabf1", "#257de0", "#1757ac", "#0e3d7e"])


def plot_deflection(m, u):
    fig = plt.figure(figsize=(13, 6.6))
    d = m.disp(u)
    mag = np.linalg.norm(d, axis=1)
    structural = ("extrusion", "ab_mount", "idler_mount", "xy_joint", "z_clamp", "bed_bracket", "rod")
    segs = [(i, j, 1.4 if s.kind == "rod" else 3.2) for i, j, s, _ in m.beams if s.kind in structural]
    drawn = {n for i, j, _ in segs for n in (i, j)}
    segs += [(i, j, 3.2) for i, j, _ in m.springs                 # joints between member ends
             if i in drawn and j in drawn and np.linalg.norm(m.xyz[i] - m.xyz[j]) < 45]
    vmax = max(max(mag[i], mag[j]) for i, j, _ in segs)
    scale = 45.0 / vmax
    xyz = np.array(m.xyz)
    for k, (title, view) in enumerate((("Isometric", (22, -58)), ("Top view (belt plane)", (90, -90)))):
        ax = fig.add_subplot(1, 2, k + 1, projection="3d")
        ax.set_proj_type("ortho")
        und = [xyz[[i, j]] for i, j, _ in segs]
        ax.add_collection3d(Line3DCollection(und, colors="#c2c2c2", linewidths=1.2))
        dfm = [(xyz + d * scale)[[i, j]] for i, j, _ in segs]
        lc = Line3DCollection(dfm, cmap=SEQ, linewidths=[w for _, _, w in segs])
        lc.set_array(np.array([(mag[i] + mag[j]) / 2 for i, j, _ in segs]))
        lc.set_clim(0, vmax)
        ax.add_collection3d(lc)
        ax.set(xlim=(-240, 240), ylim=(-250, 250), zlim=(0, 460))
        ax.set_box_aspect((480, 500, 460), zoom=1.12)
        ax.view_init(*view)
        ax.set_title(title, fontsize=11, loc="center")
        ax.set_xlabel("X (mm)")
        ax.set_ylabel("Y (mm)", labelpad=8)
        if k:
            ax.set_zticks([])
        else:
            ax.set_zlabel("Z (mm)")
        for a in (ax.xaxis, ax.yaxis, ax.zaxis):
            a.set_pane_color((1, 1, 1, 0))
            a._axinfo["grid"]["color"] = GRID
        ax.locator_params(nbins=5)
    fig.subplots_adjust(left=0.02, right=0.9, top=0.84, bottom=0.09, wspace=0.05)
    cax = fig.add_axes([0.925, 0.2, 0.013, 0.55])
    cb = fig.colorbar(lc, cax=cax)
    cb.outline.set_visible(False)
    cb.set_label("Displacement (mm)", color=INK2)
    fig.text(0.03, 0.95, f"Belt tension plus a 10,000 mm/s² diagonal move shifts the frame and gantry "
             f"by up to {vmax:.2f} mm", fontsize=14, weight="semibold")
    fig.text(0.03, 0.91, f"Rev 3.0, LC1: printed gussets, no panels, feet clamped. Deformation drawn {scale:.0f}x.",
             color=INK2)
    fig.legend(handles=[plt.Line2D([], [], color="#c2c2c2", lw=1.5, label="Undeformed"),
                        plt.Line2D([], [], color="#257de0", lw=3.2, label="Deformed (colour = displacement)")],
               loc="lower center", ncol=2)
    fig.savefig(RESULTS / "fea_frame_deflection.png")
    plt.close(fig)


def plot_modes(base, freqs, rb, rp, peaks):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13.5, 5.6), gridspec_kw={"width_ratios": [1, 1.15]})
    y = np.arange(6)
    f, names = base
    for lo, hi, c, t in ((0, 30, "#efefef", "Too low to\nshape well"), (30, 60, "#f7f7f7", "Shapeable,\nlow accel"),
                         (60, 130, "#ffffff", "Shapeable")):
        for ax in (a1, a2):
            ax.axvspan(lo, hi, color=c, zorder=0, lw=0)
        a1.text((lo + min(hi, 100)) / 2, -0.85, t, ha="center", va="center", color=INK2, fontsize=8.5)
    a1.barh(y, f, height=0.5, color=BLUE, zorder=3)
    for i in range(6):
        a1.text(f[i] + 1.2, i, f"{f[i]:.1f} Hz", va="center")
    a1.set_yticks(y, [f"{i + 1}. {n}" for i, n in enumerate(names)])
    a1.set(ylim=(5.6, -1.3), xlim=(0, 100), xlabel="Natural frequency (Hz)")
    a1.set_title("First six modes, unpanelled frame")
    a1.grid(axis="y", visible=False)
    a1.tick_params(axis="y", length=0, labelcolor=INK)
    a2.plot(freqs, rb["x"], color=BLUE, label="X move, no panels")
    a2.plot(freqs, rb["y"], color=ORANGE, label="Y move, no panels")
    a2.plot(freqs, rp["x"], color=BLUE, lw=1.4, ls=(0, (4, 2)), label="X move, with panels")
    a2.plot(freqs, rp["y"], color=ORANGE, lw=1.4, ls=(0, (4, 2)), label="Y move, with panels")
    for ax_, c, r in (("x", BLUE, rb), ("y", ORANGE, rb)):
        p = peaks["base"][ax_]
        v = r[ax_][np.argmin(abs(freqs - p))]
        a2.plot(p, v, "o", ms=8, color=c, mec="white", mew=2, zorder=5)
        a2.annotate(f"{ax_.upper()} {p:.0f} Hz", (p, v), xytext=(0, 9), textcoords="offset points",
                    ha="center", weight="semibold", bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
    a2.set(xlim=(0, 100), ylim=(0, None), xlabel="Frequency (Hz)",
           ylabel="Nozzle motion / commanded motion")
    a2.margins(y=0.15)
    a2.set_ylim(0, 1.15 * max(max(r[k]) for r in (rb, rp) for k in r))
    a2.set_title("Predicted response an accelerometer would see (5 % damping)")
    a2.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(RESULTS / "fea_modal_frequencies.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    out = {}
    heading("Element verification")
    out["verification"] = verify_element()
    print({k: f"{v:+.3f} %" for k, v in out["verification"].items()})
    out["joint_stiffness_nmm_per_rad"] = KTH
    out["x_beam"] = {"EI_vertical_nmm2": X_RAILED.EIy, "EI_lateral_nmm2": X_RAILED.EIz,
                     "rail_slip_gamma": GAMMA, "GJ_nmm2": X_RAILED.GJ, "GJ_extrusion_only": EXT_S.GJ}
    print(f"Joint stiffness bare/gusset: {KTH['bare']:.3g} / {KTH['gusset']:.3g} N.mm/rad; gamma={GAMMA:.3f}")

    m = build()
    out["mesh"] = {"nodes": len(m.xyz), "beam_elements": len(m.beams), "free_dof": len(m.free),
                   "belt_segment_lengths_mm": m.belt_len,
                   "model_mass_kg": float(sum((np.eye(m.n)[2::6].sum(0) @ Mg @ np.eye(m.n)[2::6].sum(0))
                                              for g, Mg in m.M_group.items() if g != "rotor") / KG)}
    print(out["mesh"])

    heading("LC1: 10,000 mm/s^2 diagonal + 45 N belts")
    r1 = lc1(m)
    out["lc1"] = {k: v for k, v in r1.items() if not k.endswith("_u")}
    for k, v in out["lc1"].items():
        print(k, v if isinstance(v, list) else {a: round(b, 4) for a, b in v.items()})

    heading("LC2: gantry sag")
    r2, r2n = lc2(True), lc2(False)
    mid = {k: v for k, v in r2[0.0].items() if k != "u"}
    out["lc2"] = {**mid, "traverse_sag_gravity": r2["traverse_sag_gravity"],
                  "traverse_sag_total": r2["traverse_sag_total"],
                  "no_rail_beam_total": r2n[0.0]["beam_total"],
                  "no_rail_nozzle_total": r2n[0.0]["nozzle_gravity"] + r2n[0.0]["nozzle_15N"],
                  # extrusion pushes the nozzle UP, against gravity; the sum above is the envelope
                  "beam_net_print": mid["beam_gravity"] - mid["beam_15N"],
                  "nozzle_net_print": mid["nozzle_gravity"] - mid["nozzle_15N"], "limit_mm": 0.05}
    k2 = DRAG_N / CRASH_N
    # LC2a, normal print: full gravity sag plus the give under the drag, both downwards. The part of it that is constant
    # along X never reaches the print, so nozzle_height_change_over_x_mm is what bed meshing has to remove
    out["lc2a_print"] = {"nozzle_force_n": DRAG_N, "beam_sag_mm": mid["beam_gravity"] + k2 * mid["beam_15N"],
                         "nozzle_give_mm": k2 * mid["nozzle_15N"], "nozzle_height_change_over_x_mm": r2["traverse_sag_gravity"],
                         "nozzle_movement_mm": mid["nozzle_gravity"] + k2 * mid["nozzle_15N"], "limit_mm": 0.05}
    # LC2b, 15 N crash: the machine must survive. The deflection is reported, it is not a print-quality limit
    worst = {k: max(r2[x][k] for x in (-150.0, 0.0, 150.0)) for k in ("extrusion_vm_mpa", "xy_joint_vm_mpa")}
    pre_joint = out["lc1"]["preload"]["xy_joint_vm_mpa"]
    out["lc2b_crash"] = {"nozzle_force_n": CRASH_N, "beam_sag_mm": mid["beam_total"], "nozzle_movement_mm": mid["nozzle_gravity"] + mid["nozzle_15N"],
                         **worst, "extrusion_fos_yield": YIELD_AL / worst["extrusion_vm_mpa"],
                         "xy_joint_fos_across_layers": STRENGTH_Z_PR / (KT_PR * (worst["xy_joint_vm_mpa"] + pre_joint))}
    for sec in ("lc2", "lc2a_print", "lc2b_crash"):
        print(" ", sec, {k: round(v, 4) if isinstance(v, float) else v for k, v in out[sec].items()})

    heading("LC3: racking, 50 N at Z = 450")
    out["lc3"] = lc3()
    for k, v in out["lc3"].items():
        print(k, {a: round(b, 4) for a, b in v.items()})

    heading("LC4: bed")
    r4 = lc4()
    out["lc4"] = {k: v for k, v in r4.items() if k not in ("m", "u")}
    for k, v in out["lc4"].items():
        print(f"  {k}: {v:.4f}")

    heading("Modal")
    freqs = np.linspace(5, 130, 1251)
    modal, resp, peaks = {}, {}, {}
    variants = {"base": {}, "panels": dict(panels=True), "bare": dict(joint="bare"),
                "pinned_feet": dict(feet="pinned"), "rubber_feet": dict(feet="rubber"),
                "joint_x0.5": dict(kth_scale=0.5), "joint_x2": dict(kth_scale=2.0),
                "belt_low": dict(belt_ea=BELT_EA_RANGE[0]), "belt_high": dict(belt_ea=BELT_EA_RANGE[1]),
                "fine_mesh": dict(h=20.0),
                "nozzle_front": dict(y_beam=P.NOMINAL_X_BEAM_Y - 140),
                "nozzle_rear": dict(y_beam=P.NOMINAL_X_BEAM_Y + 150),
                "spool_full": dict(spool=True), "rev1_mounts": dict(mount="rev1")}
    for name, kw in variants.items():
        mm = m if name == "base" else build(**kw)
        f, V = mm.modes(8)
        desc = [describe(mm, V, i) for i in range(8)]
        resp[name] = shaper_response(mm, freqs)
        peaks[name] = {a: float(freqs[np.argmax(resp[name][a])]) for a in "xy"}
        modal[name] = {"beam_elements": len(mm.beams), "freq_hz": list(f[:6]), "mode": [d for _, d in desc[:6]],
                       "ke_share": [{k: round(x, 2) for k, x in s.items() if x > 0.05} for s, _ in desc[:6]],
                       "shaper_peak_hz": peaks[name],
                       "peak_gain": {a: float(max(resp[name][a])) for a in "xy"}}
        print(f"{name:12s}", len(mm.beams), "elements", np.round(f[:6], 1), "peaks", peaks[name],
              {a: round(float(max(resp[name][a])), 1) for a in "xy"})
        if name in ("base", "panels"):
            for i in range(6):
                print("    ", modal[name]["mode"][i], modal[name]["ke_share"][i])
    out["modal"] = modal
    out["shaper_max_accel_mm_s2"] = {n: {a: shaper_table(peaks[n][a]) for a in "xy"}
                                      for n in ("base", "panels", "nozzle_front", "nozzle_rear", "belt_low", "spool_full")}
    print(out["shaper_max_accel_mm_s2"])

    heading("Stress summary")
    u1 = r1["combined_daf2_u"]
    fos = {"extrusion_peak_vm_mpa": max(*(v["extrusion_vm_mpa"] for v in out["lc1"].values() if isinstance(v, dict)),
                                        out["lc2"]["extrusion_vm_mpa"], out["lc4"]["extrusion_vm_mpa"],
                                        *(v[k] for v in out["lc3"].values() for k in ("vm_x_mpa", "vm_y_mpa")))}
    fos["extrusion_fos_yield"] = YIELD_AL / fos["extrusion_peak_vm_mpa"]
    KT = KT_PR                                      # hole / re-entrant corner concentration
    for part in ("ab_mount", "xy_joint", "idler_mount"):
        sus = out["lc1"]["preload"][f"{part}_vm_mpa"]
        pk = out["lc1"]["combined_daf2"][f"{part}_vm_mpa"]
        if part == "xy_joint":
            pk += abs(out["lc2"]["xy_joint_vm_mpa"])
        fos[part] = {"sustained_vm_mpa": sus, "peak_vm_mpa": pk, "Kt": KT,
                     "fos_creep": CREEP_PR / (KT * sus), "fos_peak_in_layer": STRENGTH_XY_PR / (KT * pk),
                     "fos_peak_across_layers": STRENGTH_Z_PR / (KT * pk)}
    mt = build(mount="rev1")                       # same model with the old 4.4 mm plate
    sus = mt.stresses(mt.solve(pretension(mt)), "ab_mount")[0]
    fos["ab_mount_rev1_4p4mm_plate"] = {"sustained_vm_mpa": sus, "fos_creep": CREEP_PR / (KT * sus)}
    fos["ab_mount"]["plate_mm"] = MOUNT_T
    heading("Belt-loaded printed parts as 3D solids")
    solids = printed_parts.evaluate()
    printed_parts.show(solids)
    fos |= {k: v for k, v in solids.items() if isinstance(v, dict) and "fos_creep" in v}
    out["printed_solids"] = {k: v for k, v in solids.items() if k not in fos}
    heading("Spool holder")
    out["spool_holder"] = sp = spool_check(m)
    for k, v in sp.items():
        print(f"  {k}: {v}")
    heading("Safety factors")
    out["safety"] = fos
    for k, v in fos.items():
        print(k, v)

    plot_deflection(m, r1["combined_u"])
    plot_modes((modal["base"]["freq_hz"], modal["base"]["mode"]), freqs, resp["base"],
               resp["panels"], peaks)
    o1 = REV1["fea_structural"]
    mzv = lambda n, a: out["shaper_max_accel_mm_s2"][n][a]["mzv"]
    out["configured_accel_mm_s2"] = ACCEL
    out["configured_shaper_hz"] = {a: FW.getfloat("input_shaper", f"shaper_freq_{a}") for a in "xy"}
    check("Extrusion yield safety factor", o1["safety"]["extrusion_fos_yield"], fos["extrusion_fos_yield"], ">=", 2)
    check("A/B motor mount creep factor, beam model", o1["safety"]["ab_mount"]["fos_creep"], fos["ab_mount"]["fos_creep"], ">=", 1.38, was="A/B motor mount creep factor")
    check("Front idler mount creep factor, foot", o1["safety"]["idler_mount"]["fos_creep"], fos["idler_mount"]["fos_creep"], ">=", 1.38, was="Front idler mount creep factor")
    ab, ear, ten = {k: min(fos["ab_mount_left"][k], fos["ab_mount_right"][k]) for k in ("fos_creep", "fos_peak")}, fos["idler_ear"], fos["tensioner_block"]
    # Rev 2 parts were printed with these loads ACROSS the layers: docs/PRINCIPAL_ME_AUDIT.md and docs/DFM report, allowables / (Kt x stress)
    r2ab = REV2["fea_structural"]["safety"]["ab_mount"]
    check("A/B motor mount, layers, creep", None, ab["fos_creep"], ">=", 1.85, rev2=CREEP_Z_PR / (KT * r2ab["sustained_vm_mpa"]))
    check("A/B motor mount, layers, peak", None, ab["fos_peak"], ">=", 3, rev2=STRENGTH_Z_PR / (KT * r2ab["peak_vm_mpa"]))
    check("Idler ear, layers, creep", None, ear["fos_creep"], ">=", 1.5, rev2=CREEP_Z_PR / (KT * REV2_EAR[0]))
    check("Idler ear, layers, peak", None, ear["fos_peak"], ">=", 3, rev2=STRENGTH_Z_PR / (KT * REV2_EAR[1]))
    check("Tensioner clevis, shaft nut tight, creep", None, ten["fos_creep"], ">=", 1.38)
    check("Tensioner clevis, shaft nut tight, peak", None, ten["fos_peak"], ">=", 3)
    check("Plastic in front of tension nut, creep", None, solids["tensioner_nut_wall"]["fos_creep"], ">=", 1.5)
    yj, jaw = solids["yoke_joint"], STRENGTH_Z_PR / (KT_PR * 11.0)          # Rev 2: 11 MPa across the layers of the printed jaw
    check("Bed yoke cap, layers, tightening load", None, fos["bed_yoke_cap"]["fos_peak"], ">=", 3, rev2=jaw)
    check("Bed yoke seat, layers, tightening load", None, fos["bed_yoke_front"]["fos_peak"], ">=", 3, rev2=jaw)
    check("Yoke cap bolt, M3 at 0.2 N.m", None, yj["fos_bolt"], ">=", 3)
    check("Yoke cap insert, tightening load", None, yj["fos_insert_preload"], ">=", 3)
    check("Yoke cap clamp / lifting load, half relaxed", None, yj["fos_clamp_half_relaxed"], ">=", 3)
    a, b, z1, z2 = out["lc2a_print"], out["lc2b_crash"], o1["lc2"], REV2["fea_structural"]["lc2"]
    lc2a = lambda o: (abs(o["beam_gravity"] + k2 * o["beam_15N"]), abs(o["nozzle_gravity"] + k2 * o["nozzle_15N"]))
    check("LC2a print: X beam sag, gravity + 2 N", lc2a(z1)[0], abs(a["beam_sag_mm"]), "<=", 0.05, "mm", rev2=lc2a(z2)[0])
    check("LC2a print: nozzle movement, gravity + 2 N", lc2a(z1)[1], abs(a["nozzle_movement_mm"]), "<=", 0.05, "mm", rev2=lc2a(z2)[1])
    check("LC2b 15 N crash: extrusion yield factor", YIELD_AL / z1["extrusion_vm_mpa"], b["extrusion_fos_yield"], ">=", 5, rev2=YIELD_AL / z2["extrusion_vm_mpa"])
    check("LC2b 15 N crash: XY joint factor across layers", None, b["xy_joint_fos_across_layers"], ">=", 3)
    ratio1 = 8000.0 / o1["shaper_max_accel_mm_s2"]["base"]["y"]["mzv"]
    check("max_accel / MZV limit in X", 8000.0 / o1["shaper_max_accel_mm_s2"]["base"]["x"]["mzv"], ACCEL / mzv("base", "x"), "<=", 1)
    check("max_accel / MZV limit in Y, bed centre", ratio1, ACCEL / mzv("base", "y"), "<=", 1)
    check("max_accel / MZV limit in Y, nozzle at front", None, ACCEL / mzv("nozzle_front", "y"), "<=", 1)
    check("Spool arm factor across layers, 25 N", None, sp["fos_across_layers"], ">=", 3)
    check("Spool leg creep factor, 1.25 kg", None, sp["gusset_rib_fos_creep_static"], ">=", 11, was="Spool gusset creep factor, 1.25 kg")
    check("Spool arm creep factor across layers, 1.25 kg", None, sp["fos_creep_static_across_layers"], ">=", 1.38)
    check("First frame mode with a full spool", None, modal["spool_full"]["freq_hz"][0], ">=", 24, "Hz", rev2=REV2_SPOOL_HZ)
    check("Spool arm deflection, 25 N", None, sp["arm_deflection_mm"], "<=", 0.5, "mm")
    out["cad_parity"] = CAD_PARITY
    print("CAD parity (specs, cad/params.py):", CAD_PARITY)
    out["checks"] = show_checks()
    out["masses_kg"] = {"toolhead": M_TOOL, "gantry_excl_toolhead": M_GANTRY, "moving_y": M_Y}
    save_metrics("fea_structural", out)
    print("\nSaved plots and metrics.")


if __name__ == "__main__":
    main()
