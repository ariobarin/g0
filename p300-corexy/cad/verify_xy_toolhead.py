"""Automated envelope, clearance, interference and export checks for the gantry and toolhead.

Exit code 0 only if every check passes. Writes exports/xy_toolhead_verification.json.
"""

from __future__ import annotations

import json
import math
import sys

import cadquery as cq
import trimesh

import toolhead as T
import xy_gantry as G
from clash import _vol, clashes, frame_context
from export_xy_toolhead import OUT, PRINT, STL
from hw_lib import B, CY, CZ, P, bhcs, mirror_x, solid_check

RES: dict = {"checks": []}


def check(name, ok, detail):
    RES["checks"].append({"name": name, "pass": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + ": " + str(detail))


def min_dist(parts, keys_a, keys_b):
    a = [(n, w.val()) for n, w, *_ in parts if n.startswith(keys_a)]
    b = [(n, w.val()) for n, w, *_ in parts if n.startswith(keys_b)]
    assert a and b, (keys_a, keys_b)
    def gap(p, q):                                                    # bbox lower bound, to prune exact distance calls
        d = [max(getattr(p, k + "min") - getattr(q, k + "max"), getattr(q, k + "min") - getattr(p, k + "max"), 0) for k in "xyz"]
        return sum(v * v for v in d) ** 0.5

    ba, bb = [(n, s, s.BoundingBox()) for n, s in a], [(n, s, s.BoundingBox()) for n, s in b]
    best = (1e9, "", "")
    for lower, nx, x, ny, y in sorted(((gap(p, q), nx, x, ny, y) for nx, x, p in ba for ny, y, q in bb), key=lambda r: r[0]):
        if lower >= best[0]:
            break
        best = min(best, (round(x.distance(y), 3), nx, ny))
    return best


def envelope(nx, ny):
    parts = [p for p in T.build_toolhead(nx, ny) if p[0] not in T.STATIC_PARTS]
    bbs = {n: w.val().BoundingBox(1e-3) for n, w, *_ in parts}
    beam = ny - P.NOZZLE_OFFSET_Y_FROM_BEAM
    e = 2e-3
    wide = lambda bs: (nx - min(b.xmin for b in bs), max(b.xmax for b in bs) - nx)  # noqa: E731
    slab = B(nx - 100, nx + 100, ny - 200, ny + 200, 300, P.TH_HIGH_Z)       # cut every part at the height of the XY joints
    low_box = [q.val().BoundingBox(1e-3) for n, w, *_ in parts if bbs[n].zmin < P.TH_HIGH_Z - e for q in [w.intersect(slab)] if q.solids().size()]
    left, right = wide(low_box)
    hl, hr = wide(bbs.values())
    front, rear = ny - min(b.ymin for b in bbs.values()), max(b.ymax for b in bbs.values()) - beam
    low = min((b.zmin, n) for n, b in bbs.items() if n != "hotend_nozzle")
    noz = bbs["hotend_nozzle"]
    tip = ((noz.xmin + noz.xmax) / 2, (noz.ymin + noz.ymax) / 2, noz.zmin)
    tag = f"@({nx:g},{ny:g})"
    check(f"half-width {tag}", left <= P.TH_HALF_W_X + e and right <= P.TH_HALF_W_X + e, f"-X {left:.3f}, +X {right:.3f} (max {P.TH_HALF_W_X})")
    check(f"half-width above Z {P.TH_HIGH_Z:g} {tag}", hl <= P.TH_HALF_W_X_HIGH + e and hr <= P.TH_HALF_W_X_HIGH + e,
          f"-X {hl:.3f}, +X {hr:.3f} (max {P.TH_HALF_W_X_HIGH})")
    check(f"front extent {tag}", front <= P.TH_FRONT_FROM_NOZZLE + e, f"{front:.3f} (max {P.TH_FRONT_FROM_NOZZLE})")
    check(f"rear extent {tag}", rear <= P.TH_REAR_FROM_BEAM + e, f"{rear:+.3f} from beam centre (max +{P.TH_REAR_FROM_BEAM})")
    check(f"lowest non-nozzle part {tag}", low[0] >= P.NOZZLE_Z + 1.5 - e, f"{low[1]} at Z={low[0]:.3f} (min {P.NOZZLE_Z + 1.5})")
    check(f"nozzle tip {tag}", max(abs(tip[0] - nx), abs(tip[1] - ny), abs(tip[2] - P.NOZZLE_Z)) < 5e-3, tuple(round(v, 3) for v in tip))
    top = max(b.zmax for b in bbs.values())
    RES["toolhead_top_z"] = round(top, 2)


# --------------------------------------------------------------------------- gearbox assembly paths
def _hits(a, b) -> float:
    """Common volume of two shapes, skipped when their boxes are apart."""
    p, q = a.BoundingBox(), b.BoundingBox()
    if any(getattr(p, k + "min") >= getattr(q, k + "max") or getattr(q, k + "min") >= getattr(p, k + "max") for k in "xyz"):
        return 0.0
    return _vol(a, b)


def path_overlap(moving, fixed, legs, step=0.25) -> tuple[float, int]:
    """Largest common volume of `moving` with `fixed` while it travels along `legs` = [((x, y, z) unit vector, mm), ...]."""
    worst, n, at = 0.0, 0, cq.Vector(0, 0, 0)
    for d, dist in legs:
        d = cq.Vector(*d)
        for i in range(int(round(dist / step)) + 1):
            off = at + d * (i * step)
            worst = max([worst] + [_hits(m.translate(off), f) for m in moving for f in fixed])
            n += 1
        at = at + d * dist
    return worst, n


def swept_rear(pieces, travel):
    """Exact envelope of turned parts pulled out along +Y: every cylinder (u, z, r, w0, w1) grown by the travel."""
    return [CY(u, z, r, w0, w1 + travel).val() for u, z, r, w0, w1 in pieces]


def gearbox_paths(th):
    """Every gear, bearing and pin must leave toolhead_extruder_body on a straight line once the motor plate is off."""
    s = {n: w.val() for n, w, *_ in th}
    body, plate = s["toolhead_extruder_body"], s["toolhead_motor_plate"]
    rear, left, D = (0, 1, 0), (-1, 0, 0), 36.0
    c0, c1, c2 = T.CMP_W
    r17, r44 = T._STAGES[1][1] * T.MOD / 2 + T.MOD, T._STAGES[0][0] * T.MOD / 2 + T.MOD
    pin = lambda c, a, n: (*c, T.SHAFT_D / 2, a, a + n)  # noqa: E731
    unit = lambda c: [(*c, T.HOB_OD / 2, *T.HOB_W), (*c, T.SPUR_OD / 2, *T.SPUR_W)]  # noqa: E731
    mr = T.MR63
    single = {                                                        # part(s), direction, turned envelope
        "gear_drive_hob + gear_drive_37t": (("gear_drive_hob", "gear_drive_37t"), rear, unit(T.DRV)),
        "bearing_needle_0": (("bearing_needle_0",), rear, [(*T.DRV, T.NEEDLE[1] / 2, s["bearing_needle_0"].BoundingBox().ymin, s["bearing_needle_0"].BoundingBox().ymax)]),
        "drive_shaft 3x16": (("drive_shaft",), rear, [pin(T.DRV, T.PIN_W0, T.PIN_L)]),
        "gear_compound": (("gear_compound",), rear, [(*T.CMP, r17, c0, c1), (*T.CMP, r44, c1, c2), (*T.CMP, T.SHAFT_D / 2, c0 - 2.5, c2 + 2.5)]),
        "bearing_mr63_0": (("bearing_mr63_0",), rear, [(*T.CMP, mr[1] / 2, c0 - .05 - mr[2], c0 - .05)]),
        "bearing_mr63_1": (("bearing_mr63_1",), rear, [(*T.CMP, mr[1] / 2, c2 + .05, c2 + .05 + mr[2])]),
        "gear_motor_pinion": (("gear_motor_pinion",), rear, [(*T.MOT, T._STAGES[0][1] * T.MOD / 2 + T.MOD, c1 - .1, c2 - .1)]),
        "lever_pivot_pin 3x24": (("lever_pivot_pin",), rear, [pin(T.PIVOT, T.PIVOT_W0, T.PIVOT_L)]),
    }
    RES["insertion_paths"] = out = {}
    for name, (parts, d, env) in single.items():
        v, n = path_overlap([s[p] for p in parts], [body], [(d, D)])
        e = max(_hits(q, body) for q in swept_rear(env, D))
        out[name] = {"max_overlap_mm3": v, "positions": n, "swept_envelope_mm3": e}
        check(f"insertion path {name}", v < 1e-4 and e < 1e-4, f"{D:g} mm to the rear, {n} positions: {v:.4f} mm3 with the body, continuous envelope {e:.4f} mm3")

    idler = [s[k] for k in ("toolhead_tension_lever", "gear_idler_hob", "gear_idler_37t", "bearing_needle_1", "idler_pin")]
    v, n = path_overlap(idler, [body, s["m3_extruder_3"], s["m3_extruder_2"]], [(left, 24.0)])
    slot = max(_hits(B(c[0] - 40, c[0], w0, w1, c[1] - r, c[1] + r).val(), body) for *c, r, w0, w1 in [*unit(T.IDL), pin(T.IDL, T.PIN_W0, T.PIN_L)])
    out["lever + idler gear"] = {"max_overlap_mm3": v, "positions": n, "swept_envelope_mm3": slot}
    check("insertion path tension lever with idler gear, bearing and pin", v < 1e-4 and slot < 1e-4,
          f"24 mm to the left, {n} positions: {v:.4f} mm3 with body and rear screws, continuous gear envelope {slot:.4f} mm3")

    # the whole job in the order of the manual, taken apart: everything still in the box counts as an obstacle, except mating teeth
    motor = ("nema14_can", "nema14_flange", "nema14_axle", "gear_motor_pinion")
    steps = [("motor plate with motor and pinion", ("toolhead_motor_plate", *motor), rear, D),
             ("compound gear with both MR63ZZ", ("gear_compound", "bearing_mr63_0", "bearing_mr63_1"), rear, D),
             ("lever pivot pin", ("lever_pivot_pin",), rear, D),
             ("lever with idler gear", ("toolhead_tension_lever", "gear_idler_hob", "gear_idler_37t", "bearing_needle_1", "idler_pin"), left, 24.0),
             ("drive gear", ("gear_drive_hob", "gear_drive_37t", "bearing_needle_0"), rear, D), ("drive pin", ("drive_shaft",), rear, D)]
    box = ["toolhead_extruder_body", "toolhead_backplate", "m3_extruder_0", "m3_extruder_1", "m3_extruder_2", "m3_extruder_3"] + [p for _n, ps, *_ in steps for p in ps]
    for name, ps, d, dist in steps:
        box = [b for b in box if b not in ps]
        worst, n = 0.0, 0
        for p in ps:
            v, n = path_overlap([s[p]], [s[b] for b in box if not (b.startswith("gear_") and p.startswith("gear_"))], [(d, dist)], 0.5)
            worst = max(worst, v)
        out["disassembly: " + name] = {"max_overlap_mm3": worst, "positions": n}
        check(f"disassembly step: {name}", worst < 1e-4, f"{n} positions against {len(box)} parts still in place: {worst:.4f} mm3")

    a = T.IDLER_EXIT
    v, n = path_overlap([s["gear_idler_hob"], s["gear_idler_37t"]], [s["toolhead_tension_lever"]], [((math.cos(a), 0, math.sin(a)), 24.0)])
    p, _ = path_overlap([s["idler_pin"]], [s["toolhead_tension_lever"]], [(rear, 20.0)])
    out["idler gear out of the lever"] = {"max_overlap_mm3": max(v, p), "positions": n}
    check("idler gear and pin into the tension lever", max(v, p) < 1e-4, f"gear at {math.degrees(a):.0f} deg toward the filament side {v:.4f} mm3, pin {p:.4f} mm3")
    v = max(_hits(s[k].rotate(cq.Vector(T.PIVOT[0], 0, T.PIVOT[1]), cq.Vector(T.PIVOT[0], 1, T.PIVOT[1]), -g), q)
            for k in ("toolhead_tension_lever", "gear_idler_37t", "gear_idler_hob") for g in (2, 4, 6, 8) for q in (body, s["m3_extruder_3"], s["tension_thumbscrew"]))
    check("tension lever opens to load filament", v < 1e-4, f"0..8 deg = {math.sin(math.radians(8)) * (T.IDL[1] - T.PIVOT[1]):.1f} mm at the idler gear: {v:.4f} mm3")

    # rear M3x8 screws: down from the bays, then a straight 2 mm hex key from the top
    up, (ru, rw), (lu, lw) = (0, 0, 1), *T.EXTR_REAR
    v0, _ = path_overlap([s["m3_extruder_2"]], [body], [(up, 17.5), (rear, 30)], 0.25)
    v1, _ = path_overlap([s["m3_extruder_3"]], [body], [(up, 60)], 0.5)
    k = max(_hits(CZ(u, w, 1.16, T.REAR_SEAT + 1.0, 570).val(), body) for u, w in ((ru, rw), (lu, lw)))
    check("rear body screws and their hex key", max(v0, v1, k) < 1e-4, f"M3x8 right {v0:.4f}, left {v1:.4f}, straight 2 mm key from the top {k:.4f} mm3")

    # the test must be able to fail: put back a 1.5 mm rear wall like the one of Rev 3.1, with only a shaft hole
    walled = body.fuse(CY(*T.DRV, T.SPUR_OD / 2 + 0.6, 8.5, 10.0).cut(CY(*T.DRV, 1.8, 0, 20)).val())
    v, _ = path_overlap([s["gear_drive_37t"]], [walled], [(rear, 4.0)], 0.5)
    check("insertion-path self-test (body with a rear wall must be caught)", v > 100, f"{v:.0f} mm3 found")

    # the plate closes every bay and holds pin and bearing
    grip = lambda q, c, r, a, b: _vol(CY(*c, r + .35, a, b).cut(CY(*c, r + .06, a - 1, b + 1)).val(), q) / (math.pi * ((r + .35) ** 2 - (r + .06) ** 2))  # noqa: E731
    f, g = grip(body, T.DRV, 1.5, T.PIN_W0, 0), grip(plate, T.DRV, 1.5, 0, T.PIN_W0 + T.PIN_L)
    h, j = grip(body, T.CMP, 3.0, c0 - .05 - mr[2], c0 - .05), grip(plate, T.CMP, 3.0, c2 + .05, c2 + .05 + mr[2])
    check("drive pin and compound bearings held at both ends", min(f, g, h, j) >= 1.6, f"pin {f:.1f} mm in the body, {g:.1f} mm in the plate post; MR63ZZ {h:.1f} and {j:.1f} mm of 2.5")


def hotend_and_duct(th):
    s = {n: w.val() for n, w, *_ in th}
    body, seat = s["toolhead_extruder_body"], T.HE_TOP + T.HE_DECK
    m3 = [bhcs("-Z", u, w, seat, 3, 8).val() for u, w in T.HE_SCREWS]
    at = cq.Vector(P.NOMINAL_NOZZLE_X, P.NOMINAL_NOZZLE_Y, 0)
    for lab, heads in (("M3x8 button heads", m3), ("M2.5x6 button heads on washers", [s[f"m2p5_hotend_{i}"].translate(at * -1) for i in (0, 1)])):
        b0 = body.translate(at * -1)
        lift = max(k / 20 for k in range(0, 60) if max(_vol(q.translate(cq.Vector(0, 0, k / 20)), b0) for q in heads) < 1e-5)
        side = min(q.translate(cq.Vector(0, 0, .5)).distance(b0) for q in heads)
        check(f"head room over the hotend: {lab}", lift >= 1.0 and side >= 0.3, f"{lift:.2f} mm above the heads (need 1.0), {side:.2f} mm all round")
    tip = min(s[f"m2p5_hotend_{i}"].BoundingBox().zmin for i in (0, 1))
    check("hotend screw engagement", 2.0 <= T.HE_TOP - tip <= T.HE_THREAD - 0.2, f"{T.HE_TOP - tip:.2f} mm in a {T.HE_THREAD} mm deep M2.5 thread")

    # open area of each duct mouth, measured on the solid just inside the mouth plane and projected onto the jet direction
    here = {n: q.translate(at * -1) for n, q in s.items() if n not in T.STATIC_PARTS}
    duct = here["toolhead_part_duct"]
    aim = math.atan2(sum(T.JET_Z) / 2 - T.JET_AIM, T.JET_S)
    area = []
    for k in (-1, 1):
        m = B(-T.JET_W - .3, T.JET_W + .3, -T.JET_S - .04, -T.JET_S - .02, T.DUCT_BOT, T.JET_Z[1] + .5).rotate((0, 0, 0), (0, 0, 1), T.JET_A)
        m = (m if k > 0 else mirror_x(m)).val()
        area.append((m.Volume() - _vol(m, duct)) / .02 * math.cos(aim))
    RES["duct_outlet_mm2"] = [round(a, 1) for a in area]
    check("5015 duct outlet area", all(42 <= a <= 48 for a in area) and 85 <= sum(area) <= 95,
          f"{area[0]:.1f} + {area[1]:.1f} = {sum(area):.1f} mm2 normal to the jets (target 85..95, was 50)")
    # straight jets, from the mouths down to the print: nothing in the way, sock well clear
    drop = P.NOZZLE_Z - T.JET_AIM
    jets = [T.jet(1.0, T.JET_S - .01, k).intersect(B(-40, 40, -40, 40, P.NOZZLE_Z, 450)).val() for k in (-1, 1)]
    sock = min(j.distance(here["hotend_silicone_sock"]) for j in jets)
    hit = max(_hits(j, q) for j in jets for q in here.values())
    RES["duct_jet_sock_mm"] = round(sock, 2)
    check("5015 duct jets reach the print", 1.5 <= drop <= 2.0 and sock >= 2.0 and hit < 1e-3,
          f"both meet {drop:.1f} mm below the nozzle tip (1.5..2.0), {sock:.2f} mm clear of the silicone sock (need 2.0), {hit:.4f} mm3 blocked")


def dock_strip(gap=2.0):
    """Parked probe and dock against the moving toolhead over the whole 300 x 300 field."""
    x0, y0 = P.BED_CENTER_X - P.BUILD_X / 2, P.BED_CENTER_Y - P.BUILD_Y / 2
    th = T.build_toolhead(0, 0)
    dock = [(n, w.val()) for n, w, *_ in th if n in T.STATIC_PARTS]
    mv = [(n, w.val(), w.val().BoundingBox()) for n, w, *_ in th if n not in T.STATIC_PARTS]
    box = cq.Compound.makeCompound([q for _, q in dock]).BoundingBox()
    best = (1e9, "", "", 0, 0)
    grid = {(float(x), y) for x in range(0, 301, 10) for y in (0.0, 150.0, 280.0, 290.0, 297.0, 298.5, 300.0)} | {(float(x), y) for x in range(2, 63, 3) for y in (297.0, 298.0, 299.0, 300.0)}
    for fx, fy in sorted(grid):
        off = cq.Vector(x0 + fx, y0 + fy, 0)
        for n, q, b in mv:
            g = [max(getattr(b, k + "min") + getattr(off, k) - getattr(box, k + "max"), getattr(box, k + "min") - getattr(b, k + "max") - getattr(off, k), 0) for k in "xyz"]
            if math.hypot(*g) >= min(best[0], 12):
                continue
            t = q.translate(off)
            for m, d in dock:
                v = t.distance(d)
                if v < best[0]:
                    best = (v, n, m, fx, fy)
    RES["dock_clearance_mm"] = round(best[0], 3)
    check("parked probe and dock to the moving toolhead, whole 300 x 300 field", best[0] >= gap,
          f"{best[0]:.2f} mm: {best[1]} x {best[2]} at X{best[3]:g} Y{best[4]:g} ({len(grid)} positions, incl. X 2..62 in the last 3 mm of Y; need {gap:g})")
    # the probe can only leave its dock forward: sideways it meets the fork while the magnets shear, upward the lips
    pr = cq.Compound.makeCompound([q for n, q in dock if n.startswith("klicky_probe") or n.startswith("klicky_d2f")])
    fork = dict(dock)["klicky_dock"]
    att = pr.translate(cq.Vector(0, 0, T.DOCK_DROP))
    hold = [min(k / 10 for k in range(1, 40) if _vol(att.translate(cq.Vector(d[0] * k / 10, 0, d[1] * k / 10)), fork) > 0.5) for d in ((-1, 0), (1, 0), (0, 1))]
    check("dock holds the probe while the toolhead shears off", _vol(att, fork) < 1e-4 and max(hold) <= 1.0,
          f"play at carriage height: {hold[0]:.1f} mm left, {hold[1]:.1f} mm right, {hold[2]:.1f} mm up; it then drops {T.DOCK_DROP} mm onto the deck")


def main():
    y_max = G.X_BEAM_Y_MAX + P.NOZZLE_OFFSET_Y_FROM_BEAM              # 133
    y0, y1 = P.BED_CENTER_Y - P.BUILD_Y / 2, P.BED_CENTER_Y + P.BUILD_Y / 2
    xh = P.BUILD_X / 2
    dock = (T.DOCK_X, T.DOCK_Y - T.KLICKY_W)

    envelope(P.NOMINAL_NOZZLE_X, P.NOMINAL_NOZZLE_Y)
    envelope(-xh, y_max)

    # --- every part is one valid closed solid
    gp, tp = G.build_xy_gantry(), T.build_toolhead()
    for n, w, *_ in gp + tp:
        solid_check(n, w)
    names = [p[0] for p in gp + tp]
    check("part names unique", len(names) == len(set(names)), f"{len(gp)} gantry + {len(tp)} toolhead parts, all single valid solids")

    at0 = T.build_toolhead(0, 0)
    gearbox_paths(at0)
    hotend_and_duct(tp)
    dock_strip()

    # --- the clash checker must be able to fail
    a, b = B(0, 10, 0, 10, 0, 10), B(9, 19, 0, 10, 0, 10)
    h, _ = clashes([("ctl_a", a), ("ctl_b", b)])
    check("clash checker self-test", h and abs(h[0][2] - 100) < 1e-6, h)

    # --- interference over the motion envelope
    fc = frame_context()
    poses = [("nominal", P.NOMINAL_NOZZLE_X, P.NOMINAL_NOZZLE_Y, "docked")]
    poses += [(f"corner {x:+.0f},{y:+.0f}", x, y, "docked") for x in (-xh, xh) for y in (y0, y1, y_max)]
    poses += [("centre, Y max", 0.0, y_max, "docked"), ("probing, bed corner", -120.0, y0, "attached"),
              ("probe at dock", *dock, "attached"), ("dock approach 5 mm", dock[0], dock[1] - 5, "attached"),
              ("dock approach 20 mm", dock[0], dock[1] - 20, "attached"),
              ("shear off +8 mm", dock[0] + 8, dock[1], "docked"), ("shear off +35 mm", dock[0] + 35, dock[1], "docked")]
    # Retain the 174 mm beam clearance checks. Also test the extra
    # millimetre to the firmware sensorless endstop at Y311.
    poses += [(f"Y311 home at X{x:+g}", x, y0 + 311, "docked") for x in (-G.X_STOP, G.X_STOP)]
    for tag, x, y, probe in poses:
        items = [(n, w) for n, w, *_ in G.build_xy_gantry(x, y) + T.build_toolhead(x, y, probe)] + fc
        hits, n = clashes(items)
        check(f"interference [{tag}]", not hits, f"{n} overlapping-bbox pairs tested, clashes: {hits}")

    # --- against the real frame and Z stage (bed raised to the nozzle)
    import frame
    import z_stage
    fr = {f"F:{n}": w for n, w, *_ in frame.build_frame()}
    for tag, x, y, probe, zp in (("nominal", 0, P.NOMINAL_NOZZLE_Y, "docked", P.NOMINAL_Z_PRINT), ("front left, Z=0", -xh, y0, "docked", 0),
                                 ("front right, Z=0", xh, y0, "docked", 0), ("rear left Y max, Z=0", -xh, y_max, "docked", 0),
                                 ("rear right Y max, Z=0", xh, y_max, "docked", 0), ("probe pick-up, Z=5", *dock, "attached", 5)):
        ext = dict(fr) | {f"F:{n}": w for n, w, *_ in z_stage.build_z_stage(zp)}
        mine = [(f"M:{n}", w) for n, w, *_ in G.build_xy_gantry(x, y) + T.build_toolhead(x, y, probe)]
        hits, n = clashes(mine + list(ext.items()), skip_same=lambda a, b: a[0] == b[0])
        check(f"vs frame + Z stage [{tag}]", not hits, f"{n} pairs, clashes: {hits}")

    # --- belts sit in the clamp slots: only the printed ridges may bite into the tooth envelope
    bp = dict((n, w) for n, w, *_ in tp)["toolhead_backplate"].val()
    for n, w, *_ in gp:
        if n.startswith("belt_"):
            v = _vol(w.val(), bp)
            check(f"{n} in toolhead clamp", 0.5 < v < 60, f"ridge/tooth engagement {v:.1f} mm3")

    # --- front tensioner over its slide range, with the toolhead parked at the front corners
    for dy in G.TENSION_RANGE:
        for x in (-xh, xh):
            slide = ("front_tensioner_", "front_idler_left", "front_idler_right", "front_shaft", "front_spacer")
            pose = [p for p in G.build_xy_gantry(x, y0) if not p[0].startswith("belt")] + T.build_toolhead(x, y0)
            items = [(n, w.translate((0, dy, 0)) if n.startswith(slide) else w) for n, w, *_ in pose]
            hits, n = clashes(items + fc)
            check(f"tensioner slide {dy:+g} mm, toolhead front {x:+.0f}", not hits, f"{n} pairs, clashes: {hits}")

    # --- clearances at Y max
    ga = G.build_xy_gantry(-xh, y_max)
    mv = ("xy_joint", "x_beam", "xy_idler", "xy_shaft", "y_carriage", "x_rail", "m5_joint", "m3_y_carriage")
    for t in ("a", "b"):
        s = "left" if t == "a" else "right"
        d = min_dist(ga, mv, (f"drive_pulley_{t}", f"motor_{t}_shaft"))
        check(f"Y max pulley {t.upper()} clearance", d[0] >= 1.0, d)
        d = min_dist(ga, mv, (f"motor_{t}_front", f"motor_{t}_lam", f"ab_motor_mount_{s}", f"m3_motor_{t}", f"m5_motor_mount_{t}"))
        check(f"Y max motor/mount {t.upper()} clearance", d[0] >= 0.4, d)
    th = [p for p in T.build_toolhead(-xh, y_max) if p[0] not in T.STATIC_PARTS]
    tr = [p for p in T.build_toolhead(xh, y_max) if p[0] not in T.STATIC_PARTS]
    pulls = [p for p in ga if p[0].startswith(("drive_pulley", "motor_"))]
    names_t = tuple(p[0] for p in th)
    check("toolhead to pulleys/motors at Y max, X min", (d := min_dist(th + pulls, names_t, ("drive_pulley_", "motor_a_", "motor_b_")))[0] > 1, d)
    check("toolhead to pulleys/motors at Y max, X max", (d := min_dist(tr + pulls, names_t, ("drive_pulley_", "motor_a_", "motor_b_")))[0] > 1, d)
    # toolhead against joints at the X limits
    joints = ("xy_joint", "xy_idler", "xy_shaft", "xy_spacer", "m5_joint")
    for lab, x, t in (("X min", -xh, th), ("X max", xh, tr)):
        gx = [p for p in G.build_xy_gantry(x, y_max) if p[0].startswith(joints)]
        d = min_dist(t + gx, names_t, joints)
        check(f"toolhead to XY joint at {lab}", d[0] >= 0.3, d)
        d = min_dist([p for p in G.build_xy_gantry(x, y_max)], ("x_carriage",), joints)
        check(f"X carriage to homing bumper at {lab}", 0.15 <= d[0] <= 0.25, d)

    # --- X homing: the printed bumper, and nothing else, stops the carriage at |X| = X_STOP
    for lab, s in (("X min", -1), ("X max", 1)):
        side = "left" if s < 0 else "right"
        gs = G.build_xy_gantry(s * G.X_STOP, 0.0)
        ts = [p for p in T.build_toolhead(s * G.X_STOP, 0.0) if p[0] not in T.STATIC_PARTS]
        byn = {n: w.val() for n, w, *_ in gs}
        car, jnt = byn["x_carriage"], byn[f"xy_joint_{side}"]
        area = _vol(car.translate(cq.Vector(s * 0.5, 0, 0)), jnt) / 0.5
        check(f"{lab} bumper contact at {s * G.X_STOP}", car.distance(jnt) < 1e-3 and _vol(car, jnt) < 0.01 and area > 80,
              f"gap {car.distance(jnt):.4f} mm, contact area {area:.0f} mm2")
        flanges = ("xy_idler", "xy_shaft", "xy_spacer", "xy_shaft_nut")
        d = min_dist(gs + ts, names_t + ("x_carriage",), flanges)
        check(f"{lab} idler clearance while on the bumper", d[0] >= 0.4, d)
        d = min_dist(gs + ts, names_t, ("xy_joint", "m5_joint"))
        check(f"{lab} toolhead to joint while on the bumper", d[0] >= 0.3, d)

    # --- A/B motor plates
    for t, mz in (("left", G.MOTOR_A_Z), ("right", G.MOTOR_B_Z)):
        m = dict((n, w) for n, w, *_ in gp)[f"ab_motor_mount_{t}"].val()
        sx = -1 if t == "left" else 1
        core = B(*sorted((sx * 178, sx * 176.6)), 200, 201, mz[1] - 20, mz[1] + 30)      # probe through the plate beside the pilot bore
        bb = m.intersect(core.val()).BoundingBox()
        check(f"{t} motor plate thickness", bb.zlen >= 8.5, f"{bb.zlen:.2f} mm, Z={bb.zmin:.1f}..{bb.zmax:.1f} (min 8.5)")
        x0, x1 = sorted((sx * 182.0, sx * 196.0))                       # between the motor screws, behind the pulley
        root = min((_vol(m, B(x0, x1, y - .05, y + .05, 425, 470).val()) / 0.1 / 14, y) for y in (211, 213, 215, 217, 219, 219.85, 220.5, 222, 223.5))
        check(f"{t} motor plate section from pulley to beam", root[0] >= 8.5, f"thinnest {root[0]:.2f} mm at Y={root[1]} (min 8.5)")
    sb = {n: w.val().BoundingBox() for n, w, *_ in gp}
    check("motor B shaft through its pulley hub", sb["motor_b_shaft"].zmax >= sb["drive_pulley_b"].zmax - 1e-3,
          f"shaft end Z={sb['motor_b_shaft'].zmax:.2f}, hub top Z={sb['drive_pulley_b'].zmax:.2f}")

    # --- kinematics: a real CoreXY loop has constant belt length everywhere
    L = [G.belt_length(x, y - P.NOZZLE_OFFSET_Y_FROM_BEAM) for x in (-xh, 0, xh) for y in (y0, y1)]
    check("belt length constant over travel", max(L) - min(L) < 1e-6, f"{L[0]:.1f} mm per belt, {2 * L[0]:.0f} mm for both, spread {max(L) - min(L):.1e}")
    over = xh + P.CARR_LEN / 2
    check("X carriage stays on trimmed rail", over <= G.X_RAIL_LEN / 2, f"carriage reaches {over:.2f}, rail ends {G.X_RAIL_LEN / 2:.1f}")
    over = max(G.X_BEAM_Y_MAX, abs(y0 - P.NOZZLE_OFFSET_Y_FROM_BEAM)) + P.CARR_LEN / 2
    check("Y carriages stay on rail", over <= P.RAIL_LEN / 2, f"carriage reaches {over:.2f}, rail ends {P.RAIL_LEN / 2:.1f}")

    # --- exported files
    RES["stl"] = {}
    for stem, _ in PRINT.values():
        m = trimesh.load(STL / f"{stem}.stl")
        ok = m.is_watertight and m.is_winding_consistent and m.volume > 0 and m.body_count == 1 and abs(m.bounds[0][2]) < 1e-3
        RES["stl"][stem] = {"size_mm": [round(float(v), 1) for v in m.extents], "volume_cm3": round(m.volume / 1000, 2)}
        check(f"STL {stem}", ok, f"watertight={m.is_watertight}, bodies={m.body_count}, size={RES['stl'][stem]['size_mm']}")
    for f, n in (("P300_CoreXY_XY_Gantry", len(gp)), ("P300_CoreXY_Toolhead", len(tp))):
        s = cq.importers.importStep(str(OUT / f"{f}.step")).solids().vals()
        check(f"STEP {f}", len(s) == n and all(x.isValid() for x in s), f"re-imported {len(s)} solids (expected {n}), all valid={all(x.isValid() for x in s)}")

    bad = [c for c in RES["checks"] if not c["pass"]]
    RES["passed"], RES["total"] = len(RES["checks"]) - len(bad), len(RES["checks"])
    (OUT / "xy_toolhead_verification.json").write_text(json.dumps(RES, indent=1, default=str), encoding="utf-8")
    print(f"\n{RES['passed']}/{RES['total']} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
