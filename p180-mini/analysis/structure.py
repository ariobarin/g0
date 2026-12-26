"""3D beam FEM of the P180 Mini: static sag, stress, modes and the resonance the input shaper has to cancel.

CAD axes: X=0, Y=0 is the centre of the print volume, Z=0 the underside of the base. Klipper X = CAD X + 90.
"""
from __future__ import annotations

import math

import numpy as np

from _inputs import *  # noqa: F403
from _inputs import P, S
from frame_fem import Frame, Sec

A_RAIL = MU_RAIL * 1e-3 / (RHO_ST * 1e-9)
F_RAIL = A_RAIL / 96.0                                   # share of the full 12 x 8 mm section
I_RAIL_FLAT, I_RAIL_EDGE = F_RAIL * 12 * 8 ** 3 / 12, F_RAIL * 8 * 12 ** 3 / 12
J_RAIL = F_RAIL * 0.196 * 12 * 8 ** 3
EXT = S["extrusion_2040"]
A_2040 = EXT["kg_per_m"] * 1e-3 / (RHO_AL * 1e-9)
MU_2040 = EXT["kg_per_m"] * 1e-6                          # t/mm


# The feet of the PSU cradles sit on a 5 mm ear beside the PSU
K_EAR = 3 * 2000.0 * (20 * 5 ** 3 / 12) / 14 ** 3                            # N/mm, ear bending
RIB_W = 6.0                                                                  # mm, each of the two webs under the nut lobe: a rib and the corner gusset
# Optional upgrade, not in the CAD, BOM or part count: a printed bar across the spine with two more feet. mm
TOWER_FOOT = {"reach": 70.0, "w": 64.0, "h": 38.0}


def foot_k(e: float) -> float:
    """N/mm of the CAD foot in compression: slices of its real ring section in series."""
    h = np.linspace(0, P.FOOT_H, 1201)[:-1] + P.FOOT_H / 2400               # height above the table
    od = FOOT_D - 2 * np.maximum(FOOT_CH - h, 0)
    bore = np.where(h < P.FOOT_H - P.FOOT_WEB, FOOT_CB, FOOT_HOLE)
    return e / float(np.sum(P.FOOT_H / 1200 / (math.pi / 4 * (od ** 2 - bore ** 2))))


def composite(e: float, length: float) -> tuple[float, float]:
    """Extra EI (N.mm2) of a bolted steel rail at eccentricity e, gamma method for a flexible bolt line."""
    ea_r, ea_e = E_ST * A_RAIL, E_AL * A_2040
    g = 1 / (1 + math.pi ** 2 * ea_r * RAIL_PITCH / (K_SLIP * length ** 2))
    a_e = g * ea_r * e / (g * ea_r + ea_e)
    return g * ea_r * (e - a_e) ** 2 + ea_e * a_e ** 2, g


def ext(rail: str | None = None, length: float = 250.0, strong="z", rail_dir="y", lateral=0.0) -> Sec:
    """2040, optionally with its rail. strong: local axis of the 40 mm side. rail_dir: local axis of the rail offset."""
    Is, Iw = E_AL * EXT["ix_strong_mm4"], E_AL * EXT["iy_weak_mm4"]
    EIy, EIz = (Is, Iw) if strong == "z" else (Iw, Is)    # EIy bends towards local z
    cy, cz = (10, 20) if strong == "z" else (20, 10)
    EA, GJ, mu = E_AL * A_2040, G_AL * J_2040, MU_2040
    if rail:
        half = cy if rail_dir == "y" else cz
        up, g = composite(half + 4.0, length)
        side = composite(lateral, length)[0] if lateral else 0.0
        if rail_dir == "y":
            EIz, EIy = EIz + E_ST * I_RAIL_FLAT + up, EIy + E_ST * I_RAIL_EDGE + side
        else:
            EIy, EIz = EIy + E_ST * I_RAIL_FLAT + up, EIz + E_ST * I_RAIL_EDGE + side
        EA, GJ, mu = EA + g * E_ST * A_RAIL, GJ + G_ST * J_RAIL, mu + MU_RAIL * 1e-6
    return Sec("extrusion", EA, EIy, EIz, GJ, G_AL * A_2040 * 0.4, mu, mu * 170.0, E_AL, A_2040, cy, cz, 1.8, J_2040)


def block(b, h, E, rho, kind) -> Sec:
    """Solid rectangle, b along local y, h along local z."""
    lo, hi = min(b, h), max(b, h)
    J = hi * lo ** 3 * (1 / 3 - 0.21 * lo / hi * (1 - (lo / hi) ** 4 / 12))
    Gm = E / (2 * (1 + NU))
    return Sec(kind, E * b * h, E * b * h ** 3 / 12, E * h * b ** 3 / 12, Gm * J, Gm * b * h * 5 / 6,
               rho * 1e-12 * b * h, rho * 1e-12 * b * h * (b * b + h * h) / 12, E, b * h, b / 2, h / 2, lo, J)


def carriage_k(slide: str, height: str, scale=1.0):
    """MGN12H stiffness in global axes. slide: free axis. height: axis normal to the rail's base."""
    k = np.full(6, K_MGN * scale)
    s, h = "xyz".index(slide), "xyz".index(height)
    k[s] = 0.0
    k[3:] = K_MGN * scale * 32.4 ** 2 / 12                # pitch and yaw over the 32.4 mm loaded length
    k[3 + s] = K_MGN * scale * 9.0 ** 2 / 4               # roll about the rail
    return k


def build(x=0.0, z=90.0, y=0.0, spool=True, joints=1.0, feet="tpu", carriages=1.0, tension=0.0, arm_rail=True, printed=1.0, tower_foot=False):
    """Machine with the nozzle at (x, z) and the bed displaced by y. Returns the frame and its named nodes.

    The default is the released CAD: cad/params.py with the parts of cad/xz_arm.py and cad/frame_base.py. tower_foot=True adds the
    optional printed bar TOWER_FOOT.
    """
    f, n = Frame(), {}
    kb = K_BOLT * joints
    zn = P.BED_TOP + z                                    # nozzle height
    yc = P.TOWER_YC
    zc = zn + P.ARM_C                                     # arm centre height

    # Base: Y beam (along +y) and spine (along -x)
    y0 = -P.BELT_END
    beam = f.line((0, y0, 20), (0, -P.MOTOR_END, 20), lambda t: ext("Y", 250, "z", "z") if t < 250 else ext(None, strong="z"),
                  [v - y0 for v in (-115, -60, y, 100, yc, P.DRIVE_MOTOR_AT, 165)])
    spine = f.line((P.SPINE_X1, yc, 20), (P.SPINE_X0, yc, 20), ext(None, strong="z"), [128, 108, 172, 190, 200])
    for py in (P.TOWER_Y0 - 10, P.TOWER_Y1 + 10):         # four cast corner brackets, two bolts in series each
        for pz in (10, 30):
            f.link(beam(yc - y0), spine(0), (-15, py, pz), [kb / 2] * 3 + [0] * 3)

    # Tower with the Z rail on its front face
    tz = lambda v: v - P.TOWER_Z0
    tower = f.line((P.TOWER_X1 - 20, yc, P.TOWER_Z0), (P.TOWER_X1 - 20, yc, P.TOWER_Z1),
                   ext("Z", 300, "y", "z", lateral=10.0), [tz(zc - 35), tz(zc + 35), 20], up=(0, 1, 0))
    tx = P.TOWER_X1 - 20
    sp = spine(-10 - tx)
    plate = f.line((tx, P.TOWER_Y1 + 2, 20), (tx, P.TOWER_Y1 + 2, 60), block(38, 4, E_AL, RHO_AL, "plate"), up=(0, 1, 0))
    n["joint"] = []
    for dx in (-10, 10):
        for pz, a, b in ((10, sp, plate(0)), (30, sp, plate(0)), (50, plate(40), tower(20)), (70, plate(40), tower(20))):
            n["joint"].append(f.link(a, b, (tx + dx, P.TOWER_Y1, pz), [kb] * 3 + [0] * 3))
    f.link(sp, tower(0), (P.TOWER_X1 + 5, yc, 45), [kb / 2] * 3 + [0] * 3)                       # cast corner bracket
    n["tie"] = f.link(sp, tower(20), (P.TOWER_X0 - 3, yc, 57), [K_PRINT_TIE * joints * printed] * 3 + [0] * 3)
    n["contact"] = [f.link(sp, tower(0), (tx + dx, P.TOWER_Y0 + 2, 40), [0, 0, K_CONTACT * joints, 0, 0, 0]) for dx in (-16, 16)]

    # z_bracket: a plate that joins two Z carriages, the arm and the Z nut
    yb, xr = P.ARM_BACK_Y + P.Z_BRACKET_T / 2, P.Z_RAIL_X
    h = P.PAIR_L / 2
    low = -P.SHEET["x"] / 2 - P.ZB_BED_GAP - (xr - P.ZB_PLATE_W / 2)                                # narrower below the arm, beside the bed

    def stem(t):                                                                                   # t runs up from the lower end of the plate
        if abs(t - h) < P.E_H / 2:                                                                 # arm seat: 8.5 mm behind the arm, over the full flange
            return block(95, P.Z_BRACKET_T, E_XY * printed, RHO_PR, "z_bracket")
        return block(low if t < h else P.ZB_PLATE_W, P.ZB_PLATE_T * (1.6 if abs(t - h) > 25 else 1.0), E_XY * printed, RHO_PR, "z_bracket")   # 1.6: steel carriage bolted on
    brk = f.line((xr, yb, zc - h), (xr, yb, zc + h), stem, [h - 35, h - 25, h - 20, h, h + 20, h + 25, h + 35], up=(0, 1, 0))
    kc = carriage_k("z", "y", carriages)
    n["zcar"] = [f.link(tower(tz(zc + s * 35)), brk(h + s * 35), (xr, P.TOWER_Y0 - 6.5, zc + s * 35), kc) for s in (-1, 1)]
    lobe = 3 * E_XY * printed * (2 * RIB_W * P.ZB_RIB ** 3 / 12) / (P.TOWER_YC - P.Z_CARR_TOP_Y) ** 3
    screw = E_ST * 28.3 / max(zn + P.NUT_OFF - P.SCREW_Z0, 10.0)
    n["nut"] = f.link(sp, brk(h), (P.ZM_X, yc, zn + P.NUT_OFF), [0, 0, 1 / (1 / lobe + 1 / screw + 1 / 5e3), 0, 0, 0])

    # X arm with the rail on its front face
    ax0, ya = P.MOTOR_END, P.ARM_FRONT_Y + 10
    arm = f.line((ax0, ya, zc), (P.BELT_END, ya, zc),
                 lambda t: ext("X" if arm_rail and t > 55 else None, 250, "z", "y", lateral=10.0),
                 [v - ax0 for v in (*sorted({s[0] for s in P.ARM_SCREWS}), -P.DRIVE_MOTOR_AT, xr, x, P.HX)])
    k_arm = 1 / (1 / kb + P.Z_BRACKET_T / (E_XY * printed * 200))
    for px, pz in P.ARM_SCREWS:
        f.link(brk(h), arm(px - ax0), (px, P.ARM_BACK_Y, zn + pz), [k_arm] * 3 + [0] * 3)

    # Toolhead: plate on the X carriage, hotend and extruder above the clamp
    zr = zn + P.X_RAIL_C
    head = f.line((x, P.PLATE_FRONT_Y + 2.5, zr), (x, P.PLATE_FRONT_Y + 2.5, zn + 56),
                  block(44, PLATE_EFF, E_XY * printed, RHO_PR, "toolhead"), up=(0, 1, 0))
    n["xcar"] = f.link(arm(x - ax0), head(0), (x, P.ARM_FRONT_Y - 6.5, zr), carriage_k("x", "y", carriages))
    H, h1 = P.M_HEAD, head(14)
    f.mass(h1, H["hotend"], (x, 0, zn + 40), (22, 22, 50))
    f.mass(h1, H["extruder"], (x, 5, zn + P.HOT["l"] + 24), (50, 40, 49))
    f.mass(h1, H["fans"], (x, -12, zn + 40), (60, 20, 45))
    f.mass(h1, H["probe"], (x - 22, 0, zn + 18), (17, 17, 32))
    f.mass(head(0), H["plastic, screws, wire"], (x, 15, zn + 40), (44, 20, 50))

    # Bed on one carriage, displaced by y
    bed = f.node((0, y, 60))
    n["ycar"] = f.link(beam(y - y0), bed, (0, y, P.E_H + 6.5), carriage_k("y", "z", carriages))
    m = P.M_BED
    f.mass(bed, m["bed"] + m["sheet"], (0, y, P.BED_Z + 2.5), (186, 186, 5))
    f.mass(bed, m["tray"], (0, y, P.TRAY_Z + 2), (187, 187, 4))
    f.mass(bed, m["carriage, spacer, screws"], (0, y, 52), (30, 45, 10))
    f.mass(bed, m["print"], (0, y, P.BED_TOP + 20), (80, 80, 40))

    # Belts: two spans per axis; the scalar is belt fed by the motor, held by the magnetic stiffness of the stepper
    for ax, moving, pt, fr, u, start, sgn in (
            ("x", head(0), (x, P.ARM_FRONT_Y - 6.5, zn + P.X_DRIVE_Z), arm, np.array([1.0, 0, 0]), ax0, 1),
            ("y", bed, (13 + P.BELT_FROM_FACE, y, 33), beam, np.array([0, -1.0, 0]), y0, -1)):
        pos = pt[0] if ax == "x" else -pt[1]
        lug = P.LUG_HALF
        if ax == "x":
            mot, idl = arm(-P.DRIVE_MOTOR_AT - ax0), arm(P.BELT_END - ax0)
            pm, pi = (-P.DRIVE_MOTOR_AT, pt[1], pt[2]), (P.DRIVE_IDLER_AT, pt[1], pt[2])
        else:
            mot, idl = beam(P.DRIVE_MOTOR_AT - y0), beam(0)
            pm, pi = (pt[0], P.DRIVE_MOTOR_AT, pt[2]), (pt[0], -P.DRIVE_IDLER_AT, pt[2])
        La = pos + P.DRIVE_MOTOR_AT - lug
        Lb = (P.DRIVE_IDLER_AT - pos - lug) + P.DRIVE_IDLER_AT + P.DRIVE_MOTOR_AT
        s = f.scalar(J_ROTOR / (R_PULLEY * 1e-3) ** 2 + 0.01)
        f.tie([(moving, pt, u), (mot, pm, -u)], BELT_EA / La, [(s, -1.0)])
        f.tie([(idl, pi, 2 * u), (moving, pt, -u), (mot, pm, -u)], BELT_EA / Lb, [(s, 1.0)])
        km = magnetic_k(I_RMS[ax])
        f.tie([], km, [(s, 1.0)])
        n[f"motor_{ax}"], n[f"k_{ax}"] = s, km
        if tension:                                       # stored for the static load case
            n.setdefault("belt", []).append((moving, mot, idl, pt, pm, pi, u))

    # Fixed masses
    mot = S["nema17_34"]["mass_g"] / 1000
    f.mass(arm(-P.DRIVE_MOTOR_AT - ax0), mot + 0.03, (-P.DRIVE_MOTOR_AT, 0, zn + P.X_DRIVE_Z), (42, 34, 42))
    f.mass(arm(P.BELT_END - ax0), 0.03, (P.DRIVE_IDLER_AT, P.ARM_FRONT_Y, zn + P.X_DRIVE_Z), (25, 30, 25))
    f.mass(brk(h), 0.10 + 2 * 0.054, (xr, yb, zc), (60, 15, 115))
    f.mass(beam(P.DRIVE_MOTOR_AT - y0), mot + 0.03, (48, P.DRIVE_MOTOR_AT, 33), (34, 42, 42))
    f.mass(sp, mot + 0.10, (P.ZM_X, yc, 57), (42, 42, 50))
    f.mass(beam(100 - y0), 0.10, (-45, -22, 20), (56, 85, 20))
    psu = P.PSU_POS
    f.mass(beam(-60 - y0), S["psu_lrs_200_24"]["mass_g"] / 1000 + 0.25, (psu[0] + 57, psu[1] + 107, 19), (115, 215, 30))
    if spool:
        f.mass(spine(200), S["spool"]["mass_g"] / 1000 + 0.12, P.SPOOL_C, (68, 180, 180))

    # Feet, two of them on the PSU cradle
    kz, kh = foot_k(E_TPU), foot_k(E_TPU / 3)
    if feet == "rigid":
        kz = kh = 1e6
    cr = {}
    for name, cy in (("cradle front", -60), ("cradle rear", 100)):
        c = f.line((10, cy, 10), (P.OUTRIGGER_X, cy, 10), block(20, 20, E_XY * printed, RHO_PR, "cradle"), h=30)
        f.link(beam(cy - y0), c(0), (10, cy, 20), [kb] * 3 + [kb * 100] * 3)
        cr[name] = c(P.OUTRIGGER_X - 10)
    if tower_foot:                                        # a printed bar across the spine, one foot at each end
        w, hh, reach = TOWER_FOOT["w"], TOWER_FOOT["h"], TOWER_FOOT["reach"]
        for s_ in (-1, 1):
            face = yc + s_ * 10
            t = f.line((tx, face, hh / 2), (tx, face + s_ * reach, hh / 2), block(w - 24, hh, E_XY * printed, RHO_PR, "tower_foot"))   # recess over the joint plate
            for dx in (-w / 2 + 7, w / 2 - 7):
                for pz in (10, 30):
                    f.link(sp, t(0), (tx + dx, face, pz), [kb] * 3 + [0] * 3)
            f.link(t(reach), None, (tx, face + s_ * reach, 0), [kh, kh, kz, 0, 0, 0])
    f.link(cr["cradle front"], cr["cradle rear"], (P.PSU_POS[0] + 57, 20, 19), [2e3] * 3 + [2e7] * 3)          # PSU case ties the cradles
    for name, (fx, fy) in P.FEET.items():
        node = cr.get(name) or (spine(-10 - fx) if "spine" in name else beam(fy - y0))
        x_, k_ = (P.OUTRIGGER_X, 1 / (1 / kz + 1 / K_EAR)) if name in cr else (fx, kz)
        f.link(node, None, (x_, fy, 0), [kh, kh, k_, 0, 0, 0])
    n.update(arm=arm, ax0=ax0, head=head, h1=h1, bed=bed, brk=brk(h), nozzle=(x, 0, zn), bed_pt=(x, 0, P.BED_TOP),
             tower_top=tower(P.TOWER_L), zc=zc, ya=ya, beam=beam, spine=spine)
    f.assemble()
    return f, n


def magnetic_k(i_rms):
    """N/mm at the belt: 50 rotor teeth x torque at the run current."""
    t = S["nema17_34"]["holding_nm"] * 1000 * i_rms / S["nema17_34"]["rated_a"]
    return 50 * t / R_PULLEY ** 2


def belt_load(f, n, T):
    """Self-equilibrated pull of both belts at T newton per span."""
    F = np.zeros(f.n)
    for moving, mot, idl, pt, pm, pi, u in n["belt"]:
        F += f.force(mot, pm, 2 * T * u) + f.force(idl, pi, -2 * T * u)
    return F


def nozzle(f, n, u):
    """Nozzle movement relative to the bed under it."""
    return f.disp(u, n["h1"], n["nozzle"]) - f.disp(u, n["bed"], n["bed_pt"])


def sag_study():
    """Sag under gravity and belt tension over the X travel, at three heights."""
    out = {}
    for z in (0.0, 90.0, 180.0):
        xs = np.linspace(-90, 90, 13)
        rows = []
        for x in xs:
            f, n = build(x=x, z=z, tension=1)
            g, b = f.gravity(), belt_load(f, n, BELT_T_HIGH)
            u = f.solve(g + b)
            root = f.disp(u, n["brk"])[2] - f.disp(u, n["bed"], (0, 0, P.BED_TOP))[2]
            rows.append((nozzle(f, n, u)[2], f.disp(u, n["arm"](90 - n["ax0"]))[2], root))
            if x == xs[-1]:
                ext_vm = f.von_mises(u, "extrusion")
                contact = [f.link_force(u, k)[2] for k in n["contact"]]
                weight = -f.link_force(u, n["nut"])[2]
        r = np.array(rows)
        out[z] = {"x": xs, "nozzle": r[:, 0], "tip": -(r[-1, 0] - r[-1, 2]), "total": -r[-1, 0],
                  "over_travel": float(np.ptp(r[:, 0])), "von_mises": ext_vm, "contact": contact, "nut": weight}
    return out


def print_load(accel, x=90.0, z=180.0):
    """Static equivalent of printing: gravity, 45 N belts, X and Y inertia at once, 2 N at the nozzle."""
    f, n = build(x=x, z=z, tension=1)
    base = f.gravity() + belt_load(f, n, BELT_T_HIGH)
    dyn = f.inertia((accel, 0, 0), {n["h1"], n["head"](0)}) + f.inertia((0, accel, 0), {n["bed"]})
    dyn += f.force(n["h1"], n["nozzle"], (0, 0, 2.0)) + f.force(n["bed"], n["bed_pt"], (0, 0, -2.0))
    u, ud = f.solve(base + dyn), f.solve(dyn)
    return {"von_mises": f.von_mises(u, "extrusion"), "nozzle_dyn": nozzle(f, n, ud), "f": f, "n": n, "u": u, "base": f.solve(base)}


def modes(count=6, **kw):
    """Lowest modes with the part that carries most of the kinetic energy."""
    f, n = build(**kw)
    freq, V = f.modes(count)
    rows = []
    for k in range(count):
        v = V[:, k]
        head, bed, spine = f.disp(v, n["h1"], n["nozzle"]), f.disp(v, n["bed"], (0, kw.get("y", 0), P.BED_TOP)), f.disp(v, n["tower_top"])
        edge = f.disp(v, n["bed"], (93, 93, P.BED_TOP)) - bed
        sp = f.disp(v, n["spine"](200), P.SPOOL_C)
        cand = {"toolhead": head, "bed": bed, "tower top": spine, "spool end": sp}
        who = max(cand, key=lambda q: np.abs(cand[q]).max())
        if abs(edge[2]) > 1.2 * np.abs(cand[who]).max():
            who, ax = "bed tilt", 2
        else:
            ax = int(np.abs(cand[who]).argmax())
        rows.append({"hz": float(freq[k]), "shape": f"{who}, {'XYZ'[ax]}"})
    return rows


def shaper(axis, **kw):
    """Peak of nozzle-to-bed vibration for a commanded move of one motor. This is what the input shaper must cancel."""
    f, n = build(**kw)
    freq, V = f.modes(60)
    w = 2 * math.pi * freq
    F = np.zeros(f.n)
    s = 6 * len(f.xyz) + n[f"motor_{axis}"]
    F[s] = n[f"k_{axis}"]
    a = "xy".index(axis)
    head = f.row([(n["h1"], n["nozzle"], np.eye(3)[a])])
    bed = f.row([(n["bed"], n["bed_pt"], np.eye(3)[a])])
    c = (V.T @ F) * (V.T @ (head - bed))
    hz = np.linspace(10, 200, 1901)
    W = 2 * math.pi * hz
    H = np.abs((c[None, :] / (w ** 2 - W[:, None] ** 2 + 2j * ZETA * w * W[:, None])).sum(1))
    return hz, H, float(hz[H.argmax()])


def shaper_accel(f_hz):
    """Highest acceleration an MZV shaper supports without visible smoothing. Klipper's guide: 3500 mm/s2 at 34.6 Hz."""
    return 3500.0 * (f_hz / 34.6) ** 2


def verify_solver():
    """FEM against closed-form beam results: worst relative error."""
    s = ext(None, strong="z")
    f = Frame()
    m = f.line((0, 0, 0), (300, 0, 0), s, h=30)
    f.link(m(0), None, (0, 0, 0), [1e9] * 3 + [1e13] * 3)
    f.assemble()
    u = f.solve(f.force(m(300), (300, 0, 0), (0, 0, -10)))
    exact = 10 * 300 ** 3 / (3 * s.EIy) + 10 * 300 / s.GAs
    e1 = abs(-f.disp(u, m(300))[2] / exact - 1)
    f2, L = Frame(), 1500.0                               # slender, so that shear and rotary inertia vanish
    m2 = f2.line((0, 0, 0), (L, 0, 0), s, h=50)
    f2.link(m2(0), None, (0, 0, 0), [1e9] * 3 + [1e13] * 3)
    f2.assemble()
    e2 = abs(f2.modes(1)[0][0] / (1.8751 ** 2 / (2 * math.pi) * math.sqrt(s.EIz / (s.mu * L ** 4))) - 1)
    return max(e1, e2)


if __name__ == "__main__":
    print("solver error", verify_solver())
    for z, r in sag_study().items():
        print(z, {k: np.round(v, 4) for k, v in r.items() if k not in ("x",)})
    pl = print_load(5000)
    print("print", pl["von_mises"], pl["nozzle_dyn"])
    for z in (0, 90, 180):
        for sp_ in (True, False):
            print(z, sp_, [(round(m["hz"], 1), m["shape"]) for m in modes(z=z, spool=sp_)])
        print("  shaper", {(x, y): (shaper("x", x=x, z=z, y=y)[2], shaper("y", x=x, z=z, y=y)[2]) for x, y in ((-90, -90), (0, 0), (90, 90))})
    for j in (0.25, 0.5, 2, 4):
        print("joints", j, [round(m["hz"], 1) for m in modes(z=90, joints=j)], shaper("x", z=90, joints=j)[2], shaper("y", z=90, joints=j)[2])
    print("rigid feet", [round(m["hz"], 1) for m in modes(z=90, feet="rigid")], shaper("x", z=90, feet="rigid")[2], shaper("y", z=90, feet="rigid")[2])
