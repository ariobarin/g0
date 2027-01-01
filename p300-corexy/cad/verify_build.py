"""Joint travel regressions, in mm. Run from any directory with CadQuery installed."""
import math

import cadquery as cq

import toolhead as T
import xy_gantry as G
import z_stage as Z


def check_joints():
    failures = []

    def check(name, observed, limit):
        print(f"{name}: {observed:.6f} <= {limit}")
        if not math.isfinite(observed) or observed > limit:
            failures.append(name)

    # Heads seat against the flange. Travel must be available to the screw
    # pattern as a unit, without assuming that the shanks can lag the hub.
    check("nut full-follow hole deficit mm", 3 + 2 * Z.NUT_FLOAT - Z.NUT_HOLE_D, 0)
    for name, yoke, origin, seat, bottom in [
        ("front", Z.bed_yoke_front(), (Z.FLX, Z.FLY), Z.FY_NUT_Z, -Z.FY_T - Z.NUT_BOSS),
        ("rear", Z.bed_yoke_rear(), (Z.RSX, Z.RSY), 0, -Z.RY_T - Z.NUT_BOSS),
    ]:
        stack = [Z.brass_nut().translate((0, 0, seat)), Z.nut_float_ring().translate((0, 0, bottom))]
        screw = Z.nut_float_screw(seat - bottom)
        stack += [screw.translate((*Z._nut_hole(i), seat + Z.NUT_FL)) for i in range(4)]
        whole = cq.Compound.makeCompound([part.val() for part in stack])
        check(name+" nut stack overlap mm3", max(
            whole.translate((origin[0]+Z.NUT_FLOAT*math.cos(a), origin[1]+Z.NUT_FLOAT*math.sin(a), 0))
            .intersect(yoke.val()).Volume() for a in (math.pi*k/4 for k in range(8))
        ), 1e-4)
    # Reserve a full M5 pitch beyond the back of the pocket, even with
    # the nut seated against its rear wall at the slack stop.
    check("tensioner thread protrusion deficit mm", G.NUT_Y[1] + max(G.TENSION_RANGE) + .8 - (-237 + 18), 0)
    check("drive to side rail clearance deficit mm", G.MX + G.P.NEMA17_FACE / 2 + .2 - G.P.INNER_X / 2, 1e-6)
    check("drive to rear rail clearance deficit mm", G.MY + G.P.NEMA17_FACE / 2 + .2 - G.P.INNER_Y / 2, 1e-6)
    nut = G.m5_nut_z(0, 0, 0).rotate((0, 0, 0), (0, 0, 1), 30).rotate((0, 0, 0), (1, 0, 0), -90)
    nut = nut.translate((-G.FX, G.NUT_Y[0], G.TS_Z)).val()
    screw = G.bhcs("+Y", -G.FX, -237, G.TS_Z, 5, 18).val()
    block = G.front_tensioner_block().val()
    nuts = {name: shape.val() for name, shape, *_ in G.build_xy_gantry() if name.startswith("front_shaft_nut_")}
    for side in ("left", "right"):
        name = f"front_shaft_nut_{side}"
        check(name+" seating error mm", abs(nuts[name].BoundingBox().zmax - G.TB_SEAT), 1e-5)
    check("tensioner locknut insertion mm3", max(
        block.intersect(nut.translate((0, 0, i / 2))).Volume() for i in range(21)), 1e-4)
    check("tensioner screw overlap mm3", max(screw.intersect(block.translate((0, y, 0))).Volume()
          for y in [*G.TENSION_RANGE,0]), 1e-4)
    lever = T.tension_lever().val()
    # Nominal shank radius, including the washer under the head.
    shank = T.CX(*T.TS, 1.5, -21.9, -5.9).val()
    p, z = T.PIVOT
    check("tension lever vs fixed shank mm3", max(
        lever.rotate((p,0,z),(p,1,z), -k/2).intersect(shank).Volume() for k in range(17)), 1e-4)
    # Include the PCB leads, not just the bounding box of the switch.
    probe = {n: w.val() for n, w, *_ in T.klicky_probe()}
    body = probe["klicky_probe_body"]
    switch = probe["klicky_d2f_switch"]
    fork = T.klicky_dock().translate((-T.DOCK_X, -T.DOCK_Y, -T.KL_Z)).val()
    check("D2F seated including leads mm3", switch.intersect(body).Volume(), 1e-5)
    check("D2F lead to middle magnet gap deficit mm",
          .5 - switch.distance(probe["klicky_probe_magnet_1"]), 1e-5)
    for i in range(2):
        fastener = probe[f"klicky_probe_screw_{i}"]
        check(f"probe screw {i} to switch mm3", fastener.intersect(switch).Volume(), 1e-5)
        check(f"probe screw {i} to body mm3", fastener.intersect(body).Volume(), 1e-5)
        check(f"probe screw {i} to fork gap deficit mm", .4 - min(
            fastener.translate((0, 0, -T.DOCK_DROP * j / 12)).distance(fork) for j in range(13)
        ), 1e-5)
    if failures:
        raise RuntimeError(f"Joint geometry failed: {failures}")


if __name__ == "__main__":
    check_joints()
