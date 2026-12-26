"""Checks the measuring code itself on shapes with known answers. Run: python lint_hardware.py --selftest"""

from __future__ import annotations

import numpy as np
import trimesh

from .core import BomRow, Lint, rule
from .geometry import BRIDGE_MAX, blocked, box_overlap, overhangs, solid_spans
from .rules_cad import ways_out
from .rules_elec import FUSED_L, PSU_L, PSU_N, SW1, SW2, barrier_fault, switch_faults, terminal_y
from .rules_fast import thread_fit


def ears(p: np.ndarray) -> list[tuple[int, int, int]]:
    """Triangulate a simple counter-clockwise outline by clipping ears."""
    def turn(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    left, out = list(range(len(p))), []
    while len(left) > 2:
        for i in range(len(left)):
            t = left[i - 1], left[i], left[(i + 1) % len(left)]
            a, b, c = p[list(t)]
            if turn(a, b, c) > 0 and not any(min(turn(a, b, q), turn(b, c, q), turn(c, a, q)) >= 0 for q in p[[k for k in left if k not in t]]):
                out.append(t)
                left.pop(i)
                break
        else:
            raise ValueError("outline is not simple and counter-clockwise")
    return out


def prism(points, depth: float) -> trimesh.Trimesh:
    """Counter-clockwise outline in X-Z, extruded along Y, standing on the bed."""
    p, n, tri = np.array(points, float), len(points), ears(np.array(points, float))
    v = np.vstack([np.insert(p, 1, y, axis=1) for y in (0.0, depth)])
    f = list(tri) + [(a + n, c + n, b + n) for a, b, c in tri]
    for i in range(n):
        j = (i + 1) % n
        f += [(i, i + n, j), (j, i + n, j + n)]
    m = trimesh.Trimesh(v, f, process=False)
    if not m.is_watertight or not m.is_winding_consistent:
        raise ValueError("bad test shape")
    if m.volume < 0:
        m.invert()
    return m


def cube(size, at) -> trimesh.Trimesh:
    m = trimesh.creation.box(size)
    m.apply_translation(np.array(at) + np.array(size) / 2)
    return m


def row(name: str, spec: str, qty: int) -> BomRow:
    return BomRow("T", "T", name, spec, qty, "", "")


@rule("LINT-DFM")
def _crash(L, p):
    raise KeyError("missing input")


@rule("LINT-DFM")
def _empty(L, p):
    pass


def main() -> int:
    bad = []

    def t(name, ok):
        print(("ok    " if ok else "FAIL  ") + name)
        if not ok:
            bad.append(name)

    box = cube((20, 20, 20), (0, 0, 0))
    o = overhangs(box)
    t("cube has no overhang", o["cantilever"][0] == 0 and o["island"][0] == 0 and o["bridge"][0] == 0)

    o = overhangs(prism([(0, 0), (10, 0), (10, 20), (22, 20), (22, 25), (0, 25)], 20))
    t(f"12 mm ledge is a cantilever, reach {o['cantilever'][0]:.2f}", abs(o["cantilever"][0] - 12) < 0.6)

    def arch(span):
        return overhangs(prism([(0, 0), (8, 0), (8, 15), (8 + span, 15), (8 + span, 0), (16 + span, 0), (16 + span, 20), (0, 20)], 60))
    o = arch(20)
    t(f"20 mm arch is a bridge, span {o['bridge'][0]:.2f}", abs(o["bridge"][0] - 20) < 0.8 and o["cantilever"][0] == 0)
    o = arch(BRIDGE_MAX + 8)
    t(f"{BRIDGE_MAX + 8:.0f} mm arch is too long to bridge", o["cantilever"][0] > 3)

    o = overhangs(prism([(0, 0), (10, 0), (25, 15), (25, 20), (0, 20)], 20))
    t("45 degree wall needs no support", o["cantilever"][0] == 0 and o["island"][0] == 0)

    hook = prism([(0, 0), (10, 0), (10, 25), (20, 25), (20, 10), (25, 10), (25, 30), (0, 30)], 20)
    o = overhangs(hook)
    t(f"hook tip starting in mid-air is an island, {o['island'][0]:.0f} mm2", abs(o["island"][0] - 100) < 10)

    s = solid_spans(hook, (22.5, 10, 0), 2)
    t("ray finds the hook tip", len(s) == 1 and np.allclose(s[0], (10, 30), atol=1e-6))
    s = solid_spans(hook, (15, 10, 0), 2)
    t("ray sees only the top bar between the legs", len(s) == 1 and np.allclose(s[0], (25, 30), atol=1e-6))
    t("ray outside the part finds nothing", not solid_spans(hook, (40, 10, 0), 2))
    t("blocked() respects direction and reach", blocked(hook, (22.5, 10, 0), 2, 1, 15) and not blocked(hook, (22.5, 10, 0), 2, 1, 5)
      and not blocked(hook, (22.5, 10, 0), 2, -1, 50))
    v = box_overlap(box, np.array([15.0, 15, 15]), np.array([25.0, 25, 25]))
    t(f"box overlap 125 mm3, measured {v:.0f}", abs(v - 125) < 8)
    t("no box overlap when apart", box_overlap(box, np.array([30.0, 0, 0]), np.array([40.0, 10, 10])) == 0)

    t("BOM: pack count times quantity", row("M5x10 screw (50-pack)", "", 2).screw_lengths() == {(5.0, 10.0): 100})
    t("BOM: several lengths share one line", row("M3 screws", "M3x20, M3x25", 40).screw_lengths() == {(3.0, 20.0): 20, (3.0, 25.0): 20})
    t("BOM: 5x8x10 spacer is not a screw", row("Spacer 5x8x10", "M5 bore, 5x8x10 mm", 4).screw_lengths() == {})

    # Mains barrier: the LRS-350 at Y 27.5..142.5. The Rev 3.1 wall at Y 68.8 stood on screw 4, not in front of it.
    ys = terminal_y({"center_xy": [-85, 85], "size": [215, 115, 30], "terminals": {"pitch": 9.5, "first_from_edge": 10.6, "count": 9, "order": ["L", "N", "FG", "-V"]}})
    t(f"PSU screws 3 and 4 at Y {ys[2]:.1f} and {ys[3]:.1f}", np.allclose(ys[2:4], (57.1, 66.6)))

    def walled(y):
        return barrier_fault(cube((20, 3, 30), (0, y - 1.5, 0)), 10.0, ys, 10.0)
    t("a wall midway between screws 3 and 4 passes", walled(61.85) == "")
    t("the old wall position is caught", walled(68.8) != "" and "covers screw [4]" in walled(68.8))
    t("a wall between screws 2 and 3 is caught", walled(52.35) != "" and barrier_fault(cube((20, 3, 5), (0, 60.35, 0)), 10.0, ys, 10.0) != "")

    def loom(*pairs):
        return [{"From": a, "To": b} for a, b in ((FUSED_L, SW1), (SW2, PSU_L), ("IEC inlet, N tab", PSU_N)) + pairs]
    t("switch in series with Live passes", switch_faults(loom()) == [])
    t("Rev 3.1 wiring, straight from the inlet to the PSU, is caught", len(switch_faults([{"From": FUSED_L, "To": PSU_L}])) >= 3)
    t("a bypass beside a wired switch is caught", any("bypasses" in f for f in switch_faults(loom((FUSED_L, PSU_L)))))
    t("a bypass by way of a joint is caught", any("bypasses" in f for f in switch_faults(loom((FUSED_L, "splice"), ("splice", PSU_L)))))
    t("a missing link wire is caught", switch_faults(loom()[1:]) != [])

    t("M2.5x6 in the M2.5 hotend thread passes", thread_fit(2.5, 3.2, "M2.5", 3.5) == "")
    t("M3x8 in the M2.5 hotend thread is caught", "does not fit" in thread_fit(3.0, 5.4, "M2.5", 3.5))
    t("a screw that bottoms out or barely enters is caught", thread_fit(2.5, 3.5, "M2.5", 3.5) != "" and thread_fit(2.5, 1.5, "M2.5", 3.5) != "")

    # A gear in a bay: the outline is a U along Y, so the bay is open to +Z and to both ends. End walls shut the ends, a lid shuts the top.
    bay = prism([(0, 0), (30, 0), (30, 20), (25, 20), (25, 5), (5, 5), (5, 20), (0, 20)], 10)
    walls = trimesh.util.concatenate([bay, cube((30, 5, 20), (0, -5, 0)), cube((30, 5, 20), (0, 10, 0))])
    shut = trimesh.util.concatenate([walls, cube((30, 20, 5), (0, -5, 20))])
    gear = np.array([(15 + 8 * np.cos(t), y, 14 + 8 * np.sin(t)) for y in (1.0, 9.0) for t in np.radians(range(0, 360, 20))])
    t("a gear leaves an open bay by its open sides", set(ways_out(gear, bay)) == {"+Z", "+Y", "-Y"})
    t("end walls leave one way out", ways_out(gear, walls) == ["+Z"])
    fork = trimesh.util.concatenate([prism([(0, 0), (20, 0), (0, 20)], 10).apply_translation((-1, 0, -1)), cube((10, 10, 3), (16, 0, 2)), cube((3, 10, 10), (2, 0, 16))])
    slant = np.array([(14 + 5 * np.cos(t), y, 14 + 5 * np.sin(t)) for y in (1.0, 9.0) for t in np.radians(range(0, 360, 20))])
    t("a gear that only leaves a fork slantwise passes", ways_out(slant, fork) != [])
    t("a gear shut in by a lid is caught", ways_out(gear, shut) == [])

    L = Lint()
    L.run(_crash, None)
    L.run(_empty, None)
    t("a crashing rule and an empty rule are P0 failures", len(L.checks) == 2 and all(not c.ok and c.severity == "P0" for c in L.checks))
    print(f"\n{'SELFTEST FAILED: ' + ', '.join(bad) if bad else 'selftest passed'}")
    return int(bool(bad))
