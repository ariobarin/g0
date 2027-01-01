"""Challenge the clamped front shaft assumption against the unloaded CAD and local FEA.

Run from p300-corexy with python analysis/check_idler_contact.py. A gap in
the simplified CAD means that preload/contact must be resolved separately.
A touching envelope by itself cannot prove contact with only the inner race.
"""

import math

import numpy as np

import printed_parts as parts
from printed_parts import G, V

# Numerical noise only. This is not a permitted installed gap or press fit.
EPS_MM = 1e-5
EPS_MM3 = 1e-5


def check_interfaces(gantry):
    unresolved = []
    for side in ("left", "right"):
        block = gantry[f"front_tensioner_block_{side}"]
        lower = gantry[f"front_idler_{side}_lower"]
        upper = gantry[f"front_idler_{side}_upper"]
        spacer = gantry[f"front_spacer_{side}"]
        nut = gantry[f"front_shaft_nut_{side}"]
        # Nut flats are near the pocket sides. A shortest distance alone
        # would understate a gap to the roof, so test axial seating too.
        axial = G.TB_SEAT - nut.BoundingBox().zmax
        print(f"{side} shaft nut to pocket roof: axial gap {axial:.5f} mm")
        if not abs(axial) <= EPS_MM:
            unresolved.append(f"{side} shaft nut axial position")
        # Area from a thin slice into the seat. This measures how much
        # roof is present under the nut, without assigning contact pressure.
        depth = .01
        area = nut.translate((0, 0, axial + depth)).intersect(block).Volume() / depth
        print(f"{side} projected shaft nut seat {area:.3f} mm^2")
        if not area > 0:
            unresolved.append(f"{side} no shaft nut seat")
        for label, a, b in (
            ("shaft nut to block", nut, block),
            ("shaft head to block", gantry[f"front_shaft_{side}"], block),
            ("bottom pad to lower wheel", block, lower),
            ("lower wheel to spacer", lower, spacer),
            ("spacer to upper wheel", spacer, upper),
            ("upper wheel to top pad", upper, block),
        ):
            gap, overlap = a.distance(b), a.intersect(b).Volume()
            print(f"{side} {label}: nearest gap {gap:.5f} mm, overlap {overlap:.6f} mm^3")
            if not (0 <= gap <= EPS_MM and 0 <= overlap <= EPS_MM3):
                unresolved.append(f"{side} {label}")
    return unresolved


def check_local_stress():
    model = parts.tensioner_block(0.5, 1.0).solve()
    if not np.allclose(model.reaction, [-2 * parts.T, -2 * parts.T, 0], atol=1e-3, rtol=0):
        raise RuntimeError(f"Unbalanced reaction {model.reaction}")
    # Regression for an overextended steel cylinder formerly classified
    # as printed plastic in the lower pad's unsupported outer annulus.
    x, y, z = model.cen.T
    annulus = (np.hypot(x + G.FX, y - G.FY) > 3.4) & (np.hypot(x + G.FX, y - G.FY) < parts.STACK_R)
    above_arm = (z > G.IDL_LO - .55) & (z < G.TB_LO_PAD)
    if np.any(annulus & above_arm & ~model.metal):
        raise RuntimeError("Extra printed material outside lower idler pad")
    valid = model.clear_of_patches(2.0)
    stress = V.layer_stresses(model.stress(reach=1), model.build)
    for mode, values in stress.items():
        index = np.argmax(np.where(valid, values, -np.inf))
        print(f"{mode}: {values[index]:.4f} MPa at XYZ {model.cen[index]} mm")
    result = parts.verdict(model, reach=1)
    creep, peak = result["fos_creep"], result["fos_peak"]
    print(f"Local creep {creep:.4f}, peak {peak:.4f} (0.5 mm elements, 1.5 mm averaging)")
    return math.isfinite(creep) and math.isfinite(peak) and creep >= 1.38 and peak >= 3.0


def main():
    gantry = {name: shape.val() for name, shape, *_ in G.build_xy_gantry() if name.startswith("front_")}
    unresolved = check_interfaces(gantry)
    margins = check_local_stress()
    if unresolved:
        print("Unresolved contact in unloaded CAD:", ", ".join(unresolved))
    if not margins:
        print("Local strength targets unmet.")
    print("Verify the actual race dimensions, preload, independent wheel rotation and hot retention on a fixture.")
    return int(bool(unresolved) or not margins)


if __name__ == "__main__":
    raise SystemExit(main())
