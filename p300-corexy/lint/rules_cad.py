"""LINT-CAD: the verification report must agree with the STEP and STL files that are really on disk."""

from __future__ import annotations

import math
import re

import numpy as np
import trimesh

from .core import STEP, rule
from .geometry import solid_spans

V = "cad/exports/full_assembly_verification.json"
N_POSES = 12
FILAMENT = 1.75
# Moving parts of the gearbox. Parts listed together leave the housing as one unit: the 37T spur is pegged to its hob.
GEARBOX = {"drive gear": ("gear_drive_hob", "gear_drive_37t"), "idler gear": ("gear_idler_hob", "gear_idler_37t"), "compound gear": ("gear_compound",),
           "drive pin": ("drive_shaft",), "idler pin": ("idler_pin",), "lever pin": ("lever_pivot_pin",),
           "front bearing": ("bearing_mr63_0",), "rear bearing": ("bearing_mr63_1",)}
HOUSINGS = ("toolhead_extruder_body", "toolhead_motor_plate", "toolhead_tension_lever")
COSMETIC = {"corner_fascia_accent"}          # carries no load and is printed at an angle register() cannot match


def workshop_aids(p) -> set[str]:
    """STLs from cad/jigs.py: gauges and jigs that are printed but, by design, never part of the assembly."""
    if not p.path("cad/jigs.py").exists():
        return set()
    table = re.search(r"^JIGS\s*=\s*\{(.*?)^\}", p.text("cad/jigs.py"), re.M | re.S)
    return set(re.findall(r'^\s*"(\w+)"\s*:', table.group(1), re.M)) if table else set()


def outline(solids) -> np.ndarray:
    """Points on the ends of round parts: exact vertices, every circle at 16 angles, and the same drawn in by 20 % to see walls in between."""
    out = []
    for s in solids:
        pts = [s.verts]
        for c, a, r in s.circles:
            k = int(np.argmax(np.abs(a)))
            i, j = [q for q in range(3) if q != k]
            ring = np.repeat(np.asarray(c, float)[None], 16, 0)
            t = np.radians(np.arange(0, 360, 22.5))
            ring[:, i] += r * np.cos(t)
            ring[:, j] += r * np.sin(t)
            pts.append(ring)
        p, mid = np.vstack(pts), (s.lo + s.hi) / 2
        ax = max(range(3), key=lambda q: sum(abs(a[q]) for _, a, _ in s.circles)) if s.circles else 1
        o = [q for q in range(3) if q != ax]
        rad = np.linalg.norm((p - mid)[:, o], axis=1)
        p = p[rad > 0.6 * rad.max()]
        for f in (1 - 0.15 / rad.max(), 0.8):                   # 0.15 mm in from the rim: press fits and mesh facets are not walls
            q = p.copy()
            q[:, o] = mid[o] + (p - mid)[:, o] * f
            out.append(q[np.unique(np.linspace(0, len(q) - 1, 160).astype(int))])
    return np.vstack(out)


def ways_out(points: np.ndarray, mesh) -> list[str]:
    """Straight directions in which a part can leave a printed body: no material ahead of any of its points."""
    def clear(pts, body, ax):
        ok = {1: True, -1: True}
        for q in pts:
            if not any(ok.values()):
                break
            for a, b in solid_spans(body, q, ax):
                if b > q[ax] + 0.2:
                    ok[1] = False
                if a < q[ax] - 0.2:
                    ok[-1] = False
        return ok

    free = [("+" if sg > 0 else "-") + "XYZ"[ax] for ax in range(3) for sg, ok in clear(points, mesh, ax).items() if ok]
    if free:
        return free
    for deg in (d for d in range(2, 180, 2) if d != 90):        # slantwise out of a fork: shafts lie along Y, so only turn about Y
        t = math.radians(deg)
        r = np.array([[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]])
        for sg, ok in clear(points @ r.T, trimesh.Trimesh(mesh.vertices @ r.T, mesh.faces, process=False), 0).items():
            if ok:
                free.append(f"{deg if sg > 0 else deg - 180} deg from +X to +Z")
    return free[:1]


def trapped(p) -> tuple[list[str], list[str]]:
    """Gearbox parts with no straight way out of a housing, and the way each of the others takes."""
    bad, good = [], []
    for what, names in GEARBOX.items():
        solids = [p.step.one(n) for n in names]
        pts = outline(solids)
        lo, hi = pts.min(0), pts.max(0)
        for h in HOUSINGS:
            m = p.placed[h].mesh
            if (m.bounds[0] > hi).any() or (m.bounds[1] < lo).any():
                continue
            w = ways_out(pts, m)
            (good if w else bad).append(f"{what} {'/'.join(w)}" if w else f"{what} in {h}")
    return bad, good


@rule("LINT-CAD")
def verification(L, p):
    v = p.verification
    bad = [c["name"] for c in v["checks"] if c["pass"] is not True]
    L.add("LINT-CAD-VERIFY:all", "P0", not bad and v["passed"] == v["total"] == len(v["checks"]) > 0, "all assembly checks pass", V,
          f"{v['passed']}/{v['total']}" + (f", failing: {bad}" if bad else ""), "all", "Run cad/assembly.py --verify and fix what it reports.", "ME F-8")
    L.add("LINT-CAD-CLASH:poses", "P0", len(v["poses"]) >= N_POSES, "all machine poses were checked", V, f"{len(v['poses'])} poses", f">= {N_POSES}",
          "Restore the missing poses.")
    for n, q in v["poses"].items():
        L.add(f"LINT-CAD-CLASH:{re.sub(r'[^A-Za-z0-9]+', '_', n)}", "P0", not q["clashes"] and q["pairs"] == math.comb(q["parts"], 2),
              f"no clash at {n}", V, f"{len(q['clashes'])} clashes, {q['pairs']} pairs of {q['parts']} parts", "0 clashes, every pair tested",
              "Move the parts named in the report.")


@rule("LINT-CAD")
def step_integrity(L, p):
    s, v = p.step, p.verification
    counts = {q["parts"] for q in v["poses"].values()}
    L.add("LINT-CAD-STEP:solids", "P0", counts == {s.n_brep} and len(s.solids) == s.n_brep, "STEP solids equal the verified part count", STEP,
          f"{s.n_brep} solids, report {sorted(counts)}", "equal", "The report describes another export. Rerun --export and --verify together.")
    L.add("LINT-CAD-STEP:names", "P0", not s.duplicate_names, "every solid has its own name", STEP, str(s.duplicate_names or "unique"), "unique", "Rename duplicates.")
    L.add("LINT-CAD-STEP:placement", "P0", s.moved == 0, "solids are stored in machine coordinates", STEP, f"{s.moved} moved", "0",
          "The linter reads world coordinates. Export with identity placements.")
    r = next((c for c in v["checks"] if re.search(r"re-?import", c["name"], re.I)), None)
    m = re.search(r"(\d+) solids \(expected (\d+)\)", r["detail"]) if r else None
    L.add("LINT-CAD-STEP:reimport", "P0", bool(m) and r["pass"] is True and int(m.group(1)) == int(m.group(2)) == s.n_brep, "STEP re-import count matches", V,
          m.group(0) if m else "no re-import check", f"{s.n_brep}", "Rerun cad/assembly.py --verify.")
    aids = workshop_aids(p) & set(p.stls)
    orphan = sorted(set(p.stls) - set(p.placed) - aids)
    L.add("LINT-CAD-STL:match", "P0" if set(orphan) - COSMETIC else "P1", not orphan, "every machine STL is the same shape as a solid in the STEP", "cad/exports/stl",
          ", ".join(orphan) or f"{len(p.placed)} matched, {len(aids)} workshop aids are not in the assembly",
          "all", "The STL is stale, never assembled, or printed at an angle the linter cannot match. Its print direction is unchecked.")
    d = next((c["detail"] for c in v["checks"] if "STL" in c["name"] and re.match(r"\d+ files", c["detail"])), "")
    n = int(d.split()[0]) if d else 0
    L.add("LINT-CAD-STL:count", "P0", n in (len(p.stls) - len(aids), len(p.stls)), "STL count matches the report", "cad/exports/stl",
          f"{len(p.stls) - len(aids)} machine parts + {len(aids)} workshop aids, report {n}", "equal, with or without the workshop aids",
          "Rerun the export and the verification.")


@rule("LINT-CAD")
def extruder(L, p):
    s = p.step
    rd = float(p.cfg["extruder"]["rotation_distance"])
    a, b = ((g.lo + g.hi) / 2 for g in (s.one("gear_drive_hob"), s.one("gear_idler_hob")))
    grip = math.dist(a[[0, 2]], b[[0, 2]]) - FILAMENT           # the filament runs in a groove, so the outside diameter says nothing
    L.add("LINT-CAD-EXTRUDER:hob", "P0", abs(math.pi * grip / rd - 1) < 0.05, "drive gears in the CAD are the gears that are bought", STEP,
          f"{grip:.1f} mm where they grip, {math.pi * grip:.1f} mm/turn, kit {rd:g}", f"{rd / math.pi:.1f} mm +/- 5%",
          "Measure the HGX-Lite kit and redraw the gearbox. Do not print the extruder body, motor plate or lever yet.", "ME P0-1; WAVE2 MECH P0-2")
    bad, good = trapped(p)
    L.add("LINT-CAD-EXTRUDER:assembly", "P0", not bad, "every gear, pin and bearing can be put into the printed gearbox", STEP,
          "no way in: " + "; ".join(bad) if bad else "; ".join(good), "a straight way out of each printed body, alone or with the parts it is pegged to",
          "Open the bay on one side, up to the largest diameter that has to pass. An interference check cannot see this.", "WAVE2 MECH P0-1; WAVE2 MECH P1-4")
    fl, gear = s.one("nema14_flange"), s.one("gear_compound")
    r, c = float(max(gear.size)) / 2, (gear.lo + gear.hi) / 2
    ears = {tuple(np.round(np.asarray(q)[[0, 2]], 2)) for q, _, rad in fl.circles if abs(rad - 1.6) < 0.05}
    d = min((math.dist(e, c[[0, 2]]) for e in ears), default=0.0)
    L.add("LINT-CAD-EXTRUDER:ear", "P0", len(ears) >= 2 and d >= r + 3.8, "NEMA 14 ears have solid plastic behind them", STEP,
          f"nearest of {len(ears)} ears is {d:.1f} mm from the gear centre", f">= {r + 3.8:.1f} mm (gear, insert, 1.6 mm wall)",
          "Turn the motor so its ears lie at 64 degrees.", "ME P0-7")


@rule("LINT-CAD")
def frame_and_z(L, p):
    s, sp = p.step, p.specs
    for m in "ab":
        n = len(s.match(rf"^m3_motor_{m}_\d"))
        L.add(f"LINT-CAD-MOTOR:{m}_screws", "P0", n >= 4, f"motor {m.upper()} is held by four screws", STEP, f"{n}", ">= 4",
              "Run a tongue under the X beam and add two M3x8 button heads at the front.", "ME P0-4")
    bar = next(c for c in sp["frame"]["cuts"] if c["name"] == "x_beam")
    x, want = s.one("x_beam_2020"), bar.get("finish_length", bar["length"])
    L.add("LINT-CAD-XBEAM:length", "P0", abs(x.size[0] - want) < 0.05, "X beam is drawn at its cut length", STEP, f"{x.size[0]:.1f} mm", f"{want} mm",
          "Set X_BEAM_LEN in cad/params.py to the finish length.", "ME P0-6")
    inner = int(((x.verts[:, 0] > x.lo[0] + 0.5) & (x.verts[:, 0] < x.hi[0] - 0.5)).sum())
    L.add("LINT-CAD-XBEAM:square", "P1", inner == 0, "X beam needs only square cuts", STEP, "notched ends" if inner else "square", "no milling",
          "Use a square-cut beam (docs/DFM_AUDIT.md section 6).", "DFM blocker 5")
    rail = float(s.one("x_rail").size[0])
    sold = sorted({float(v) for row in p.bom_match("MGN12") for v in re.findall(r"(\d{3})\s*mm", row.text)})
    L.add("LINT-CAD-XRAIL:length", "P1", any(abs(rail - v) < 1 for v in sold), "X rail is bought at its fitted length", "bom/BOM.csv",
          f"fitted {rail:.0f} mm, bought {sold}", "same", "Buy one 350 mm rail instead of grinding a hardened 400 mm one.", "DFM blocker 6")
    n = len(s.match(r"^bearing_608"))
    L.add("LINT-CAD-BEARING:608", "P0", n >= 6, "each lead screw runs in two 608 bearings", STEP, f"{n} for 3 screws", ">= 6",
          "Stack two 608ZZ per screw. One bearing cannot resist the tilt from the Z belt.", "ME P0-11")
