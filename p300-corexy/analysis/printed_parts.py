"""Orthotropic strength of the belt-loaded printed parts (Rev 3.0), solved as 3D solids in print orientation.

Shapes and print faces come from the CAD (cad/xy_gantry.py, cad/export_xy_toolhead.py), so this check follows the
part that is really printed. Loads are the 45 N belt pretension (sustained) and the highest pull the A/B motors
can add before they lose steps (peak).

Run alone:  .venv/Scripts/python.exe p300-corexy/analysis/printed_parts.py
"""

from __future__ import annotations

import contextlib
import io
import math

import numpy as np

from _common import (BELT_PRETENSION, COMPRESSION_FACTOR, CREEP_PR, CREEP_Z_PR, E_PR, E_Z_PR, INFILL_E_RATIO, KT_PR, M_BED, NU_PR,
                     P, PULLEY_R, SHEAR_FACTOR, STRENGTH_XY_PR, STRENGTH_Z_PR, T_PEAK, heading)
import voxel_fea as V

with contextlib.redirect_stdout(io.StringIO()):
    import export_xy_toolhead as X
    import xy_gantry as G
    import z_stage as Z
    from hw_lib import CZ

T = BELT_PRETENSION
T_MOTOR = T_PEAK * 1e3 / PULLEY_R                  # N of belt pull at the point where a motor loses steps
PEAK = (T + T_MOTOR) / T                           # peak / sustained belt pull
MOTOR_TOP = G.MOTOR_A_Z[1]
BLOCK = 2.25                                       # mm: stress is averaged over five 0.45 mm lines (a printed wall) at every notch
TIE_R, STACK_R = 2.65, 4.0                         # M5 shaft; idler races, pads and spacer clamped around it


def build_axis(name: str) -> str:
    """Layer normal of the exported part, taken from the exporter's own print-face table."""
    table = next(v for v in vars(X).values() if isinstance(v, dict) and name in v and isinstance(v[name], tuple))
    return table[name][1][-1]


def part(shape, h, build, core, steel=None):
    return V.Part(shape, h, build, E_PR, E_Z_PR, NU_PR, core, steel=steel)


def bolts(p, points, z, k=2e5, r0=9.0):
    """M5 + T-nut clamps on the top beams: the printed foot is held around each screw."""
    for x0, y0 in points:
        p.support(lambda x, y, q: (abs(q - z) < 0.6 * p.h) & (np.hypot(x - x0, y - y0) < r0), (k, k, k))


def tensioner_block(h, core, clamped=True):
    """Left clevis: two idlers pull 45 N each way, the M5 screw holds it in Y, ear, tongue and key hold X and Z.

    With the shaft nut tight, the shaft and the idler races clamp both arms together and close the C to a box.
    clamped=False leaves the shaft loose, so the belt load bends the open C."""
    fx, fy, build = -G.FX, G.FY, build_axis("front_tensioner_block_left")
    rad = lambda x, y: np.hypot(x - fx, y - fy)                                                          # noqa: E731
    sh, z0, z1 = G.front_tensioner_block(), G.IDL_LO - 0.75, G.IDL_HI + 0.75
    if clamped:
        # Ideal steel tie between the actual printed pad faces. Do not
        # extend it into the lower arm and label the extra annulus plastic.
        bottom, top = G.TB_LO_PAD, G.TB_HI_PAD
        sh = sh.union(CZ(fx, fy, TIE_R, G.TB_SEAT, G.TB_TOP)).union(CZ(fx, fy, STACK_R, bottom, top))
        p = part(sh.val(), h, build, core, lambda x, y, z: rad(x, y) <= np.where(
            (z >= bottom) & (z <= top), STACK_R, TIE_R))
        for zb in (P.BELT_LOWER_Z, P.BELT_UPPER_Z):
            p.load(lambda x, y, z: (abs(rad(x, y) - STACK_R) < .8 * h) & (abs(z - zb) < 3), (T, T, 0))
    else:
        p = part(sh.val(), h, build, core)
        lo, hi = (G.TB_BOT + z0) / 2, (z1 + G.TB_TOP) / 2
        low = T * (2 * hi - P.BELT_LOWER_Z - P.BELT_UPPER_Z) / (hi - lo)
        bore = lambda x, y: (rad(x, y) < P.M5_CLEAR_D / 2 + .8 * h) & ((x - fx) + (y - fy) > 0)          # noqa: E731
        p.load(lambda x, y, z: bore(x, y) & (z > G.TB_BOT + 5.3) & (z < z0), (low, low, 0))
        p.load(lambda x, y, z: bore(x, y) & (z > z1), (2 * T - low, 2 * T - low, 0))
    zt = G.TS_Z
    p.support(lambda x, y, z: (abs(y - G.NUT_Y[0]) < .7 * h) & (abs(x - fx) < 4) & (abs(z - zt) < 4) & (np.hypot(x - fx, z - zt) > 2.6), (0, 1e5, 0))
    p.support(lambda x, y, z: (abs(x + 179.5) < .6 * h) & (z > z1 - .3 * h) & (z < z1 + 3), (1e5, 0, 0))
    p.support(lambda x, y, z: (x > -179.0) & (abs(abs(z - zt) - 2) < .6 * h), (0, 0, 2e4))
    p.support(lambda x, y, z: (x < -205.3) & (abs(abs(z - zt) - 2.25) < .6 * h) & (y > G.TB_FRONT + 1), (0, 0, 2e4))
    return p


def idler_mount(h, core):
    """Left front bracket: 90 N sideways on the inboard ear, 90 N on the tension-screw head, held by three M5."""
    p = part(G.front_idler_mount().val(), h, build_axis("front_idler_mount_left"), core)
    x0, z1 = -179.5 + .25, G.IDL_HI + .75
    couple = 2 * T * (z1 + 1.5 - (P.BELT_LOWER_Z + P.BELT_UPPER_Z) / 2) / 28.0             # the block tilts between tongue and key
    p.load(lambda x, y, z: (abs(x - x0) < .6 * h) & (z < z1 + 3) & (z > z1 - 1) & (y > -226), (2 * T, 0, 0))
    p.load(lambda x, y, z: (abs(y + 237) < .6 * h) & (np.hypot(x + G.FX, z - G.TS_Z) < 4.6), (0, 2 * T, 0))
    p.load(lambda x, y, z: (x > x0) & (x < x0 + 2) & (abs(z - G.TS_Z - 2.25) < .6 * h) & (y > -222), (0, 0, couple))
    p.load(lambda x, y, z: (x < -205.2) & (x > -207.4) & (abs(z - G.TS_Z + 2) < .6 * h), (0, 0, -couple))
    bolts(p, G.FRONT_MOUNT_M5, P.FRAME_Z)
    return p


def motor_mount(h, core, right):
    """A (left) or B (right) mount: two 45 N spans pull the pulley forward; the motor tilts between its screw rows."""
    p = part(G.ab_motor_mount(right).val(), h, build_axis("ab_motor_mount_left"), core)
    zb, z0, q, mx, my = P.BELT_LOWER_Z if right else P.BELT_UPPER_Z, MOTOR_TOP, P.NEMA17_HOLES / 2, -G.MX, G.MY
    tilt = 2 * T * (zb - z0) / (my + q - G.FRONT_SCREW[0]) / 2
    for sx in (-q, q):
        p.load(lambda x, y, z: (np.hypot(x - mx - sx, y - G.FRONT_SCREW[0]) < 3.3) & (abs(z - z0 - G.FRONT_SCREW[1]) < .6 * h), (0, 0, -tilt))
        p.load(lambda x, y, z: (np.hypot(x - mx - sx, y - my - q) < 5) & (abs(z - z0) < .6 * h), (0, 0, tilt))
    p.load(lambda x, y, z: (abs(np.hypot(x - mx, y - my) - P.NEMA17_PILOT_D / 2 - .1) < .8 * h) & (y < my - 4) & (z < z0 + 2.5), (0, -2 * T, 0))
    bolts(p, G.MOTOR_MOUNT_M5, P.FRAME_Z)
    return p


def verdict(p, peak=PEAK, reach=1) -> dict:
    """Safety factors from the local stress, separately for the layers and for the bonds between them."""
    ok = p.clear_of_patches(2.0)
    top = {k: float(v[ok].max()) for k, v in V.layer_stresses(p.stress(reach), p.build).items()}
    use = {"in_layer_tension": 1, "in_layer_compression": COMPRESSION_FACTOR, "across_tension": 1, "across_compression": COMPRESSION_FACTOR,
           "layer_shear": SHEAR_FACTOR}
    fos = lambda xy, z, k: min((xy if n.startswith("in_") else z) * use[n] / max(k * top[n], 1e-9) for n in top)       # noqa: E731
    only = lambda pre, lim, k: min(lim * use[n] / max(k * top[n], 1e-9) for n in top if n.startswith(pre))           # noqa: E731
    out = {"build_axis": p.build, "elements": len(p.ijk), "element_mm": p.h, "averaging_mm": (2 * reach + 1) * p.h, "peak_factor": peak, "local_stress_mpa": top,
           "fos_creep_in_layer": only("in_", CREEP_PR, 1), "fos_creep_across_layers": min(only("across", CREEP_Z_PR, 1), only("layer_", CREEP_Z_PR, 1)),
           "fos_peak_in_layer": only("in_", STRENGTH_XY_PR, peak),
           "fos_peak_across_layers": min(only("across", STRENGTH_Z_PR, peak), only("layer_", STRENGTH_Z_PR, peak)),
           "fos_creep": fos(CREEP_PR, CREEP_Z_PR, 1), "fos_peak": fos(STRENGTH_XY_PR, STRENGTH_Z_PR, peak),
           "movement_mm": float(np.linalg.norm(p.u, axis=1).max())}
    # nominal stress that gives the same factors once a reader multiplies by the usual Kt, worst of both directions
    eq = max(top["in_layer_tension"], top["across_tension"] * CREEP_PR / CREEP_Z_PR)
    out |= {"Kt": KT_PR, "sustained_vm_mpa": eq / KT_PR, "peak_vm_mpa": peak * eq / KT_PR,
            "across_sustained_mpa": top["across_tension"] / KT_PR, "across_peak_mpa": peak * top["across_tension"] / KT_PR}
    return out


def nut_wall() -> dict:
    """Plastic in front of the tension nut: 90 N punches a hex plug out of the block nose."""
    t = G.NUT_Y[0] - G.TB_FRONT
    area = 3 * 8.2 / math.cos(math.pi / 6) * t * 0.75          # open slot above the nut: three quarters of the hex edge
    tau = 2 * T / area
    return {"wall_mm": t, "shear_mpa": tau, "fos_creep": CREEP_Z_PR * SHEAR_FACTOR / tau, "fos_peak": STRENGTH_Z_PR * SHEAR_FACTOR / (tau * PEAK)}


CAP_TORQUE = 0.2                                   # N.m per M3x20, cad/z_stage.py and the manual
CAP_F = CAP_TORQUE / (0.2 * 0.003)                 # N per screw, dry thread factor 0.2: an upper value


def yoke_cap(h, core):
    """V-block cap: four screws pull the inserts towards the yoke, the bearing pushes back at 45 deg on both V faces."""
    p = part(Z.bed_yoke_cap().val(), h, "X", core)
    q = P.LM8LUU_OD / 2 * math.sin(math.pi / 4)                       # tangent line of the bearing on the V
    for s in (-1, 1):
        p.load(lambda x, y, z: (abs(x - q) < 1.5) & (abs(y - s * q) < 1.5) & (abs(z - Z.LM_CZ) < 21), (2 * CAP_F, 2 * CAP_F * s, 0))
    for u, z0 in Z.CAP_BOLTS:                                        # insert shoulder and knurl
        p.support(lambda x, y, z: (np.hypot(y - u, z - z0) < P.M3_INSERT_D / 2 + .6 * h) & (x > Z.CAP_INSERT - .6 * h) & (x < Z.CAP_INSERT + 4), (1e5, 1e4, 1e4))
    return p


def yoke_body(h, core, rear):
    """The yoke itself: screw heads pull its back towards the cap, the bearing pushes the half-round seat away."""
    (x0, y0), n = Z.ROD["rear" if rear else "front_left"], (0, -1) if rear else (1, 0)       # n: towards the cap
    p = part((Z.bed_yoke_rear() if rear else Z.bed_yoke_front()).val(), h, "Y" if rear else "X", core)
    c = lambda x, y: (x - x0) * n[0] + (y - y0) * n[1]                                                       # noqa: E731
    u = lambda x, y: (x - x0) * n[1] + (y - y0) * n[0]                                                       # noqa: E731
    p.load(lambda x, y, z: (abs(np.hypot(x - x0, y - y0) - Z.LM_D / 2) < .8 * h) & (c(x, y) < -4) & (z > Z.LM_Z0) & (z < Z.LM_Z1),
           (-4 * CAP_F * n[0], -4 * CAP_F * n[1], 0))
    k = (1e5, 1e3, 1e3) if n[0] else (1e3, 1e5, 1e3)
    for a, z0 in Z.CAP_BOLTS:
        p.support(lambda x, y, z: (abs(c(x, y) + Z.CAP_SEAT) < .6 * h) & (np.hypot(abs(u(x, y)) - abs(a), z - z0) < P.M3_COUNTERBORE_D / 2 + .3) & (u(x, y) * a > 0), k)
    return p


def yoke_joint() -> dict:
    """Bolts, inserts and the load that could lift a cap. The preload relaxes, so the plastic is judged at its first, highest value."""
    a_s, proof = 5.03, 450.0                                         # M3 A2-70: stress area mm2, 0.2 % limit MPa
    plug = math.pi * 5.0 * (Z.CAP_INSERT + 4.0 - Z.CAP_GAP)           # insert pulls INTO its hole: a 5 mm plug must shear out through the cap
    weight = M_BED * 9.81
    arm = max(math.dist(Z.SCREW[k], Z.ROD[k]) for k in Z.SCREW)
    # worst case: half the carriage weight and a 15 N crash hang on one nut and are held upright by its bearing alone
    lift = (weight / 2 + 15.0) * arm / 30.0
    per = lift / 2
    return {"torque_nm": CAP_TORQUE, "preload_per_screw_n": CAP_F, "clamp_per_cap_n": 4 * CAP_F, "bolt_mpa": CAP_F / a_s, "fos_bolt": proof * a_s / CAP_F,
            "insert_plug_mpa": CAP_F / plug, "fos_insert_preload": STRENGTH_Z_PR * SHEAR_FACTOR * plug / CAP_F,
            "moving_mass_kg": weight / 9.81, "nut_to_rod_mm": arm, "separating_load_n": lift,
            "fos_clamp_new": 2 * CAP_F / lift, "fos_clamp_half_relaxed": CAP_F / lift,
            "fos_insert_creep_service": CREEP_Z_PR * SHEAR_FACTOR * plug / per}


def evaluate(h=BLOCK / 3) -> dict:
    c = INFILL_E_RATIO
    out = {"tensioner_block": verdict(tensioner_block(h, 1.0).solve()),
           "tensioner_block_loose_shaft": verdict(tensioner_block(h, 1.0, False).solve()),
           "tensioner_block_40pct_infill": verdict(tensioner_block(h, c).solve()),
           "idler_ear": verdict(idler_mount(h, 1.0).solve()), "idler_ear_40pct_infill": verdict(idler_mount(h, c).solve()),
           "ab_mount_left": verdict(motor_mount(h, c, False).solve()), "ab_mount_right": verdict(motor_mount(h, c, True).solve())}
    # rear yoke: same seat, 294 000 elements, factors 3 % better than the front one (yoke_body(h, c, True))
    out["bed_yoke_cap"], out["bed_yoke_front"] = verdict(yoke_cap(h, 1.0).solve(), 1.0), verdict(yoke_body(h, c, False).solve(), 1.0)
    out["yoke_joint"] = yoke_joint()
    # the factor hangs on the averaging length more than on the mesh: give both
    solved = tensioner_block(0.5, 1.0).solve()
    tight, wide = verdict(solved, reach=1), verdict(solved, reach=2)
    out["tensioner_nut_wall"] = nut_wall()
    out["mesh_check"] = {"tensioner_block_fos_creep": out["tensioner_block"]["fos_creep"], "same_0p5mm_mesh_2p5mm_average": wide["fos_creep"],
                         "same_0p5mm_mesh_1p5mm_average": tight["fos_creep"], "same_1p5mm_average_fos_peak": tight["fos_peak"],
                         **V.verify_solver()}
    out["peak_belt_pull_n"] = T + T_MOTOR
    return out


def show(res):
    for k, v in res.items():
        if isinstance(v, dict) and "fos_creep_in_layer" in v:
            print(f"  {k:30s} layers {v['build_axis']}  creep in/across {v['fos_creep_in_layer']:.2f} / {v['fos_creep_across_layers']:.2f}"
                  f"   peak in/across {v['fos_peak_in_layer']:.2f} / {v['fos_peak_across_layers']:.2f}   moves {v['movement_mm']:.2f} mm")
        else:
            print(f"  {k}: {v}")


if __name__ == "__main__":
    heading("Printed parts, orthotropic solids")
    show(evaluate())
