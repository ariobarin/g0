"""Additional cable checks across the print and Y homing ranges, docked probe.

Same-motion pairs are checked in the nominal assembly. For independent translations,
subtract the range of the other part. Intervals with enough separation are discarded
using the distance bound. The flex sections use separate envelopes and travel.mjs.
"""

import json
import math
import re
from itertools import combinations


def motion_group(n, sub, bed, dock):
    if (
        n in bed
        or re.search(r"_(bed_bridge|bed_red|bed_black|bed_ntc|thermal_disc)$", n)
        or n.startswith("carrier_bed_")
    ):
        return "bed"
    if (
        (sub == "Toolhead" and n not in dock)
        or n in ("x_carriage", "boot_head")
        or re.search(r"^W.*_(tie|extruder|heater|thermistor|blower|heatsink|probe)$", n)
    ):
        return "head"
    if re.match(r"x_beam_|x_rail|y_carriage_|xy_|dowel_|m[35]_(joint|y_carriage)", n):
        return "beam"
    return "fixed"


def bounds(s):
    b = s.BoundingBox()
    return ((b.xmin, b.xmax), (b.ymin, b.ymax), (b.zmin, b.zmax))


def candidates(machine, groups, bed, dock):
    entries = []
    axes = {"fixed": set(), "head": {0, 1}, "beam": {1}, "bed": {2}}
    for sub, parts in {**machine, **groups}.items():
        for n, w, _, _ in parts:
            if n.startswith(("carrier_link_", "belt_a_", "belt_b_", "ptfe_tube_")) or n.endswith(
                ("_service_loop", "_free_umbilical")
            ):
                continue
            g = motion_group(n, sub, bed, dock)
            entries.append((n, w.val(), g, bounds(w.val()), sub.startswith("08")))
    for (n, a, g, bb, wire), (m, b, h, cc, wire2) in combinations(entries, 2):
        if (not wire and not wire2) or g == h:
            continue
        window = []
        for i, ((l, r), (u, v)) in enumerate(zip(bb, cc)):
            lo, hi = [(-150.2, 150.2), (-150, 161), (-240, 60)][i]
            if i not in axes[g] ^ axes[h]:
                lo = hi = 0
            elif i in axes[h]:
                lo, hi = -hi, -lo
            window.append((max(lo, u - r), min(hi, v - l)))
        if all(y >= x for x, y in window):
            yield n, a, m, b, window


def sweep(a, b, window):
    """Distance is 1-Lipschitz in relative translation. Split unresolved ranges on the 1 mm command grid."""
    limits = [(math.ceil(l - 1e-6), math.floor(h + 1e-6)) for l, h in window]
    todo = [limits]
    while todo:
        box = todo.pop()
        if any(y < x for x, y in box):
            continue
        mid = [(x + y) // 2 for x, y in box]
        radii = [y - m for (_, y), m in zip(box, mid)]
        s = a.translate(tuple(mid))
        d = s.distance(b)
        if d > math.hypot(*radii) + 1e-5:
            continue
        if d < 1e-5 and s.intersect(b).Volume() > 0.02:
            return mid
        if not any(radii):
            continue
        j = radii.index(max(radii))
        for t in ((box[j][0], mid[j]), (mid[j] + 1, box[j][1])):
            todo.append(box[:j] + [t] + box[j + 1 :])
    return None


def carrier_sweep(machine, groups, bed, dock):
    # Union bound for all the rotating link corners plus cable, from max drop through max lift.
    hazards = []
    import cadquery as cq

    def check(box, n, w):
        a, b = bounds(box), bounds(w)
        if all(v > x and y > u for (x, y), (u, v) in zip(a, b)) and box.distance(w) < 1e-5:
            common = box.intersect(w)
            if common.Volume() > 0.02:
                hazards.append((n, round(common.Volume(), 2), common.Center().toTuple()))

    def rect(left, right, z1, z2):
        return cq.Workplane().box(right - left, 14.9, z2 - z1).translate(((left + right) / 2, 200, (z1 + z2) / 2)).val()

    boxes = [rect(47.5, 134.5, 18, 227), rect(47.5, 64.5, 227, 382.2)]
    for sub, ps in {**machine, **groups}.items():
        for n, w, _, _ in ps:
            if n.startswith("carrier_link_") or n.endswith("_service_loop"):
                continue
            g = motion_group(n, sub, bed, dock)
            if g == "bed":
                check(rect(47.5, 134.5, 0, 322.2), n, w.val())
            else:
                for box in boxes:
                    check(box, n, w.val())
    return hazards


def other_sweeps(machine, groups, bed, dock):
    """Bounds for changing spans. Constant cross sections at the head move as a unit."""
    import cadquery as cq

    import params as P
    import xy_gantry as G

    def box(x0, x1, y0, y1, z0, z1):
        return (
            cq.Workplane().box(x1 - x0, y1 - y0, z1 - z0).translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)).val()
        )

    # Below Z=551.5, the moving elbow + upright translate with the head. The
    # opposite upright is fixed. The crown and flare stay above this plane.
    elbow = box(-175.7, 135.6, -150.5, 201.4, 475.5, 551.5)
    mast = cq.Solid.makeCylinder(3.5, 6.5, cq.Vector(-8, 223, 545), cq.Vector(0, 0, 1))
    # The moving front/rear length changes only inside this Y band. Remaining
    # runs and drive arcs are covered by the nominal test.
    belt_band = box(-198, 198, -198, 161, 443, 459)
    problems = []

    def check(label, shape, name, other):
        possible = all(v > x and y > u for (x, y), (u, v) in zip(bounds(shape), bounds(other)))
        if possible and shape.distance(other) < 1e-5 and shape.intersect(other).Volume() > 0.02:
            problems.append([label, name])

    for sub, ps in {**machine, **groups}.items():
        for name, w, _, _ in ps:
            if name.endswith("_free_umbilical") or name.startswith("ptfe_tube_"):
                continue
            g = motion_group(name, sub, bed, dock)
            part = w.val()
            (x, X), (_y, Y), (z, Z) = bounds(part)
            peak = Z + (60 if g == "bed" else 0)
            if peak >= 551.5:
                problems.append(["crown height", name])
            if g == "head":
                if Y + 161 >= 219.5 and peak >= 545:
                    problems.append(["mast approach", name])
            elif g == "fixed":
                check("moving elbow", elbow, name, part)
                check("mast end", mast, name, part)
            elif peak >= 475.5:
                problems.append(["elbow height", name])
            if not sub.startswith("08") or peak < 443 or z > 459:
                continue
            if g == "head":
                # The two straight runs to the clamps lie on Y=nozzle+2. As
                # long as a lead stays inboard of both joint turns, that local
                # geometry is invariant in XY and was tested at nominal.
                if max(abs(x), abs(X)) + 150.2 >= G.S1[0] - G.BELT_TEETH:
                    problems.append(["joint turn", name])
                # Also test both longest spans with the actual clamp arcs.
                for dx in (-150.2, 150.2):
                    for which in ("A", "B"):
                        beam = P.NOMINAL_NOZZLE_Y - P.NOZZLE_OFFSET_Y_FROM_BEAM
                        belt = G.belt_solid(dx, beam, which).val()
                        check(f"belt {which} at X={dx + 150}", belt, name, part.translate((dx, 0, 0)))
            else:
                check("changing belt spans", belt_band, name, part)
    return problems


def verify(machine, groups, bed, dock, out):
    report = {"relative_pairs": 0, "overlaps": [], "carrier_envelope": carrier_sweep(machine, groups, bed, dock)}
    report["belt_and_loom_envelopes"] = other_sweeps(machine, groups, bed, dock)
    for n, a, m, b, window in candidates(machine, groups, bed, dock):
        report["relative_pairs"] += 1
        hit = sweep(a, b, window)
        if hit is not None:
            report["overlaps"].append({"parts": [n, m], "relative_translation": hit})
    (out / "rigid_travel.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report, flush=True)
    if any(report[key] for key in ("overlaps", "carrier_envelope", "belt_and_loom_envelopes")):
        raise RuntimeError("Wiring travel interference")
