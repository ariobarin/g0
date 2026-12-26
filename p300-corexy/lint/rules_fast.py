"""LINT-FAST: screws measured in the STEP file, against real thread depths, real heads and the BOM."""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

from .core import STEP, rule
from .geometry import SCREWS, as_screw, solid_spans

SLOT, SLOT_LIMIT, SLOT_MIN = 6.0, 5.8, 3.5           # mm past the plastic into a 2020 slot
RING, SERRATED, M4_WASHER = 0.8, 0.6, 0.8            # mm, stack thicknesses used by FASTENER_AND_ASSEMBLY_AUDIT.md
EARTH_POINTS = 22                                    # FASTENER audit section 1: 12 jumpers and the star
SHCS_HEAD = {2.5: 2.5, 3.0: 3.0, 5.0: 5.0}           # ISO 4762
BHCS_HEAD = {2.5: 1.5, 3.0: 1.65, 5.0: 2.75}         # ISO 7380-1
HEAD_D = {2.5: 4.7, 3.0: 5.7, 5.0: 9.5}              # ISO 7380-1, the wider of the two heads
PITCH = {2.0: 0.4, 2.5: 0.45, 3.0: 0.5, 4.0: 0.7}    # ISO 261 coarse
HOTEND = re.compile(r"^m\d(p\d)?_hotend_", re.I)
STOCK = {2.0: {4, 6, 8, 10, 12, 16}, 2.5: {4, 5, 6, 8, 10, 12, 16, 20},
         3.0: {4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 25, 30, 35, 40, 45, 50}, 4.0: {6, 8, 10, 12, 16, 20, 25, 30},
         5.0: {6, 8, 10, 12, 14, 16, 18, 20, 25, 30, 35, 40, 45, 50}}
BED_SCREW = re.compile(r"M3_bed_screw_[1-4]", re.I)      # the only names excused from the ISO 7380 head height
RAIL_SCREWS = 24                                     # M3x8, one per second rail hole; not drawn in the CAD
MANUAL = "docs/ASSEMBLY_MANUAL.md"
SERR = r"serrated|external[- ]tooth|star washer|tooth(ed)? lock"


def screws(p):
    return {s.name: as_screw(s) for s in p.step.match(SCREWS)}


def buttons(p, d: str, length: int):
    """BOM rows that supply button heads of one size."""
    return [r for r in p.bom_match(rf"M{d}\s*x\s*{length}\b") if re.search(r"button|BHCS|7380", r.text, re.I)]


def thread_fit(screw_d: float, penetration: float, thread: str, depth: float) -> str:
    """'' if a screw holds in a blind thread, else why not. Engagement is judged after 0.2 mm of play at the bottom."""
    want = float(re.fullmatch(r"M(\d+(?:\.\d+)?)(?:x[\d.]+)?", thread.replace("×", "x")).group(1))
    if abs(screw_d - want) > 0.01:
        return f"M{screw_d:g} screw does not fit an M{want:g} thread"
    if penetration > depth - 0.2 + 1e-6:
        return f"goes {penetration:.2f} mm into a {depth:g} mm thread and bottoms out before it clamps"
    if penetration < max(2.0, 4 * PITCH[want]) - 1e-6:
        return f"only {penetration:.2f} mm of thread"
    return ""


def hotend_screws(L, p, S):
    """Thread, depth, free path through the printed deck and a seat under the head, all measured on the exported shapes."""
    sp = p.specs["hotend"]
    thread, depth = sp["mount_thread"], sp["mount_thread_depth"]
    g = {n: s for n, s in S.items() if HOTEND.match(n)}
    if len(g) < 2:
        raise LookupError("fewer than two hotend screws in the STEP file")
    sink, bad, deep = p.step.one("hotend_heatsink"), [], []
    printed = [pl.mesh for pl in p.placed.values()]
    for n, s in g.items():
        face = (sink.hi if s.sign < 0 else sink.lo)[s.axis]
        pen = (s.tip - face) * s.sign
        deep.append(pen)
        if why := thread_fit(s.d, pen, thread, depth):
            bad.append(f"{n}: {why}")
        o = [k for k in range(3) if k != s.axis]
        lo, hi = sorted((face, s.seat))
        rub, held = 0, 0
        for a in np.radians(range(0, 360, 45)):
            ring = {}
            for r in (s.d / 2 + 0.1, HEAD_D[s.d] / 2 - 0.35):
                q = s.centre.copy()
                q[o] += r * np.array([math.cos(a), math.sin(a)])
                ring[r] = [c for m in printed if (m.bounds[0] < q + 5).all() and (m.bounds[1] > q - 5).all() for c in solid_spans(m, q, s.axis)]
            inner, outer = ring.values()
            rub += any(b > lo + 0.05 and c < hi - 0.05 for c, b in inner)
            held += any(abs((b if s.sign < 0 else c) - s.seat) < 0.55 for c, b in outer)      # 0.5 mm: a washer may lie between
        if rub:
            bad.append(f"{n}: the hole in the deck is too tight for the shank")
        if held < 6:
            bad.append(f"{n}: the head has a seat on only {held} of 8 sides")
        bores = [r for c, a, r in sink.circles if abs(a[s.axis]) > 0.99 and np.hypot(*(np.asarray(c) - s.centre)[o]) < 0.05 and r < 3]
        if bores and not s.d / 2 - 0.35 <= min(bores) <= s.d / 2 + 0.01:
            bad.append(f"{n}: the thread is drawn {2 * min(bores):.2f} mm wide for an M{s.d:g} screw")
    kinds = ", ".join(sorted({f"M{s.d:g}x{s.length:g}" for s in g.values()}))
    L.add("LINT-FAST-DEPTH:hotend", "P0", not bad, f"hotend screws fit the {thread} thread of the TZ-V6, {depth} mm deep", f"{STEP}, bom/component_specs.json",
          f"{len(g)} x {kinds}, {min(deep):.2f}..{max(deep):.2f} mm in" + (f"; {'; '.join(bad)}" if bad else ""),
          f"{thread}, {max(2.0, 4 * PITCH[float(thread[1:])]):.1f} to {depth - 0.2:.1f} mm of thread, free hole, full seat under the head",
          "Draw and buy the screw that the hotend is tapped for: M2.5x5 or M2.5x6, not M3.", "WAVE2 MECH P1-1; WAVE2 MECH P1-3; FAST P1-7")


@rule("LINT-FAST")
def blind_threads(L, p):
    S, sp = screws(p), p.specs
    car = float(re.search(r"x\s*([\d.]+)", sp["linear_rail"]["carriage"]["bolt"]).group(1))
    nema = float(re.search(r"x\s*([\d.]+)", sp["nema17"]["hole"]).group(1))
    pilot = sp["nema17"]["pilot_height"]
    # screws, receiving solid, side of it that the screw enters, register height to subtract, hard limit, working limit
    joints = [("Y carriage left", r"^m3_y_carriage_left_", "y_carriage_left", 0, car, car - 0.2, 4),
              ("Y carriage right", r"^m3_y_carriage_right_", "y_carriage_right", 0, car, car - 0.2, 4),
              ("X carriage", r"^m3_carriage_", "x_carriage", 0, car, car - 0.2, 4),
              ("motor A", r"^m3_motor_a_", "motor_a_front_bell", pilot, nema, nema - 0.2, 2),
              ("motor B", r"^m3_motor_b_", "motor_b_front_bell", pilot, nema, nema - 0.2, 2),
              ("Z motor", r"^m3_z_motor_\d", "z_motor_front_cap", pilot, nema, nema - 0.2, 4)]
    for name, pat, part, reg, hard, soft, least in joints:
        g, q = [s for n, s in S.items() if re.search(pat, n, re.I)], p.step.one(part)
        cid = f"LINT-FAST-DEPTH:{name.replace(' ', '_')}"
        if len(g) < least:
            L.add(cid, "P0", False, f"{name}: screws not found", STEP, len(g), f">= {least}", "Keep the screws in the CAD so depth can be checked.")
            continue
        deep = []
        for s in g:
            face = (q.hi if s.sign < 0 else q.lo)[s.axis] + s.sign * reg
            deep.append((s.tip - face) * s.sign)
        L.add(cid, "P0", 2.0 <= min(deep) and max(deep) <= soft + 1e-6, f"{name}: thread penetration", STEP, f"{min(deep):.2f}..{max(deep):.2f} mm" if
              max(deep) - min(deep) > 0.01 else f"{max(deep):.2f} mm", f"2.0 to {soft:.1f} mm (thread ends at {hard:.1f})",
              "Use the next shorter screw or thicker seat. Too deep hits the ball path or the windings.", "FAST section 2; ME section 6")

    hotend_screws(L, p, S)


@rule("LINT-FAST")
def psu_screws(L, p):
    psu, man = p.specs["psu"], p.text(MANUAL)
    hard = psu["mount_bottom"]["max_depth"]
    m = re.search(r"M4\s*[×x]\s*(\d+)[^\n]{0,60}(?:PSU|from below)|(?:PSU|LRS-350)[^\n]{0,80}?M4\s*[×x]\s*(\d+)", man)
    lens = {int(l) for r in p.bom for (d, l), _ in r.screw_lengths().items() if d == 4.0}
    length = max(lens) if lens else int(m.group(1) or m.group(2))
    washer = M4_WASHER if p.bom_match(r"M4\b.*washer|washer.*\bM4\b") else 0.0
    tray = p.placed["electronics_tray"].mesh
    cx, cy = psu["center_xy"]
    sx, sy = psu["mount_bottom"]["spacing"]
    seat = p.step.one("psu_lrs350_24").lo[2]
    thick = []
    for x in (cx - sx / 2, cx + sx / 2):              # deck beside the slot: under the head, clear of the hole
        spans = [solid_spans(tray, (x + dx, cy + sy / 2 + dy, 0), 2) for dx, dy in ((0, 3.2), (0, -3.2), (4.2, 0), (-4.2, 0))]
        thick += [b - a for sp in spans for a, b in sp if abs(b - seat) < 0.05]
    if not thick:
        raise LookupError("no tray deck found under the PSU screw holes")
    pen = length - washer - min(thick)
    L.add("LINT-FAST-DEPTH:psu", "P0", pen <= hard - 0.2 + 1e-6, "PSU bottom screw penetration towards live parts",
          "bom/BOM.csv + cad/exports/stl/electronics_tray.stl",
          f"M4x{length} - washer {washer} - deck {min(thick):.2f} = {pen:.2f} mm", f"<= {hard - 0.2:.1f} mm (Mean Well limit {hard})",
          "Put one 0.8 mm M4 washer under each M4x8 head and add both to the BOM.", "FAST P0-1; ELEC P1-7")


@rule("LINT-FAST")
def t_slots(L, p):
    bars = p.step.match(r"^(extrusion_|x_beam_2020$|bed_frame_.*(bar|spine)$)")
    deep: dict[str, list] = {}
    for n, s in screws(p).items():
        if s.d != 5.0:
            continue
        for b in bars:
            o = [k for k in range(3) if k != s.axis]
            if all(b.lo[k] - 0.01 < s.centre[k] < b.hi[k] + 0.01 for k in o) and b.lo[s.axis] < s.tip < b.hi[s.axis]:
                deep.setdefault(re.sub(r"(_(FL|FR|RL|RR|L|R|left|right|a|b|front|rear))?(_\d+)?$", "", n), []).append(
                    (s.tip - (b.lo if s.sign > 0 else b.hi)[s.axis]) * s.sign)
    for g, d in sorted(deep.items()):
        L.add(f"LINT-FAST-SLOT:{g}", "P0", max(d) <= SLOT_LIMIT + 1e-6, f"{len(d)} x M5 into the T-slot", STEP, f"{max(d):.2f} mm",
              f"<= {SLOT_LIMIT} mm (floor at {SLOT:.0f})", "Use the next shorter M5. This one meets the slot floor before it clamps.",
              "FAST P1-2; FAST section 2")
        if max(d) <= SLOT_LIMIT:
            L.add(f"LINT-FAST-GRIP:{g}", "P1", min(d) >= SLOT_MIN - 1e-6, f"{len(d)} x M5 T-slot engagement", STEP, f"{min(d):.2f} mm",
                  f">= {SLOT_MIN} mm", "Use the next longer M5, if it stays under the slot limit.", "FAST P1-4")

    m = re.search(r"Stack an M5\s*[×x]\s*(\d+)", p.text(MANUAL))
    if not m:
        raise LookupError("the earth-bond screw length is no longer stated in the manual ('Stack an M5xNN screw')")
    n = int(m.group(1))
    past = n - RING - SERRATED
    L.add("LINT-FAST-SLOT:earth_bond", "P0", SLOT_MIN - 0.5 <= past <= SLOT_LIMIT, "earth-bond screw into the T-slot", MANUAL,
          f"M5x{n} - ring {RING} - washer {SERRATED} = {past:.1f} mm", f"{SLOT_MIN - 0.5} to {SLOT_LIMIT} mm",
          "Use M5x6 at every earth point. A bottomed screw feels tight and leaves the frame unearthed.", "FAST P0-2")


@rule("LINT-FAST")
def heads_and_pockets(L, p):
    S = screws(p)
    socket = [r for r in p.bom_match(r"\bM5\b") if re.search(r"socket|SHCS", r.text, re.I)]
    for d, need, why in ((5.0, SHCS_HEAD[5.0] if socket else BHCS_HEAD[5.0], "M5 socket head as bought"), (3.0, BHCS_HEAD[3.0], "M3 button head")):
        low = Counter((s.head_h, re.sub(r"(_(FL|FR|RL|RR|left|right|a|b))?(_\d+)*$", "", n)) for n, s in S.items()
                      if s.d == d and s.head_h < need - 0.05 and not BED_SCREW.fullmatch(n))
        L.add(f"LINT-FAST-HEAD:M{d:.0f}", "P0", not low, f"modelled heads as tall as a real {why}", STEP,
              f"{sum(low.values())} screws too low, lowest {min(low)[0]:.2f} mm ({min(low)[1]})" if low else "all real size", f">= {need} mm",
              "Draw true ISO heads (cad/hw_lib.py, cad/frame.py), then rerun the clash check. It is blind to real heads.", "ME P0-9; ME P0-14")

    # The four bed screws are the one deliberate exception (Rev 3.0): a 0.9 mm wafer head that hides in the magnetic sheet.
    # They are held to their own limit, and the BOM has to buy that head. Every other M3 stays under the 1.65 mm rule above.
    bed, top = {n: s for n, s in S.items() if BED_SCREW.fullmatch(n)}, p.specs["heated_bed"]["mount_screw_head"]["max_height"]
    bought = [r.id for r in p.bom_match(r"M3\s*x\s*25\b") if re.search(r"wafer|ultra-?thin", r.text, re.I) and f"{top:g} mm high" in r.text]
    drawn = sorted({(s.length, s.head_h) for s in bed.values()})
    L.add("LINT-FAST-HEAD:M3_bed_screw", "P0", len(bed) == 4 and drawn == [(25.0, top)] and top <= 0.9 and bool(bought),
          "bed screws are drawn and bought with the ultra-low head", f"{STEP}, bom/BOM.csv",
          f"{len(bed)} screws, length and head {drawn}, bought as {', '.join(bought) or 'nothing suitable'}", f"4 x M3x25, head {top:g} mm, limit 0.9 mm",
          "Buy M3x25 wafer-head screws and draw their real head. A 1.65 mm button head stands in the print area.", "Rev 3.0 ECO")

    body, h = p.placed["toolhead_extruder_body"].mesh, [s for n, s in S.items() if HOTEND.match(n)]
    gaps = []
    for s in h:
        for a in np.radians(range(0, 360, 45)):
            q = s.centre + HEAD_D[s.d] / 2 * np.array([math.cos(a), math.sin(a), 0])
            above = [lo for lo, hi in solid_spans(body, q, 2) if hi > s.seat + 0.05]
            gaps.append(max(0.0, min(above) - s.seat) if above else 99.0)
    if not gaps:
        raise LookupError("no hotend screws in the STEP file")
    d, long = h[0].d, h[0].length
    head = BHCS_HEAD[d] if buttons(p, f"{d:g}", f"{long:g}") else SHCS_HEAD[d]
    L.add("LINT-FAST-HEAD:hotend", "P0", min(gaps) >= head + 0.1, "room above the hotend screw heads", STEP,
          f"{min(gaps):.2f} mm for a {head} mm head", f">= {head + 0.1:.2f} mm",
          "Buy button heads for the hotend screws, or deepen the extruder recess.", "FAST P0-4; ME P0-14")

    for side, stem in (("left", "front_tensioner_block"), ("right", "front_tensioner_block_right")):
        block, t = p.placed[stem].mesh, S[f"tension_screw_{side}"]
        o = [k for k in range(3) if k != t.axis]
        pocket = []
        for a in np.radians(range(0, 360, 30)):
            q = t.centre.copy()
            q[o] += 3.6 * np.array([math.cos(a), math.sin(a)])
            sp = solid_spans(block, q, t.axis)
            pocket += [b[0] - a_[1] for a_, b in zip(sp, sp[1:]) if 3.0 < b[0] - a_[1] < 8.0 and min(t.seat, t.tip) < b[0] < max(t.seat, t.tip) + 3]
        w = min(pocket) if pocket else None
        thin = p.bom_match(r"DIN\s*934") or p.bom_match(r"M5.*(plain|hex).*nut|(plain|hex).*M5.*nut", "nyloc|lock")
        nut, kind = (4.0, "DIN 934") if thin else (5.0, "DIN 985 nyloc")
        L.add(f"LINT-FAST-NUT:tensioner_{side}", "P0", w is not None and nut + 0.15 <= w, f"{kind} M5 nut fits the tensioner pocket",
              f"cad/exports/stl/{stem}.stl", f"pocket {w:.2f} mm, nut {nut} mm" if w else "no nut pocket found", f">= {nut + 0.15} mm",
              "Buy 2 x DIN 934 M5 nuts (4.0 mm), or open the pocket to 5.2 mm for the nyloc.", "FAST P0-3; ME P0-3")

        shaft = p.step.one(f"front_shaft_{side}")
        c = as_screw(shaft)
        room = abs(float(c.centre[t.axis]) - t.tip) - c.d / 2
        m = re.search(r"^TENSION_RANGE\s*=\s*\(\s*(-?[\d.]+)", p.text("cad/xy_gantry.py"), re.M)
        travel = abs(float(m.group(1)))
        L.add(f"LINT-FAST-TRAVEL:tension_screw_{side}", "P0", room >= travel + 0.3, "tension screw clears the idler shaft at full travel",
              STEP, f"{room:.2f} mm gap, {travel} mm travel", ">= travel + 0.3 mm",
              "Move the head seat and nut trap forward 1 mm, or shorten the screw to 17.3 mm.", "ME P0-3; FAST P1-3")


@rule("LINT-FAST")
def bom_parity(L, p):
    f = "bom/BOM.csv"

    def need(key, qty, rows, title, hint, ref, sev="P0"):
        have = sum(r.total for r in rows)
        L.add(f"LINT-FAST-BOM:{key}", sev, have >= qty, title, f, f"{have} bought" + (f" ({', '.join(r.id for r in rows)})" if rows else ""),
              f">= {qty}", hint, ref)

    S = screws(p)
    spacers = len(p.step.match(r"^(front|xy)_spacer_")) or 6
    need("idler_spacers", spacers, p.bom_match(r"spacer.*(idler|5\s*x\s*8)|(idler|5\s*x\s*8).*spacer", "silicone|bed"),
         "idler spacers", "Add 4 x 5x8x10 mm and 2 x 5x8x1.5 mm. Measure the real idler height first.", "FAST P0-5")
    need("m4_washer", 2, p.bom_match(r"M4\b.*washer|washer.*\bM4\b"), "M4 x 0.8 mm washers for the PSU", "Add 2 (buy 10).", "FAST P0-1")
    need("m5_serrated", EARTH_POINTS, p.bom_match(SERR), "M5 serrated washers for earth points", "Add 25.", "FAST P1-1; ELEC P0-4")
    pocket_takes_nyloc = all(c.ok for c in L.checks if c.id.startswith("LINT-FAST-NUT:"))
    if pocket_takes_nyloc:
        need("tensioner_nut", 8, p.bom_match(r"M5.*nut", "T-nut|T nut|hammer"), "M5 nuts for idler shafts and tensioners", "Add M5 nuts.", "FAST section 1")
    else:
        need("tensioner_nut", 2, p.bom_match(r"DIN\s*934"), "DIN 934 M5 nuts for the tensioners", "Add 2 (buy 10), unless the pocket is opened to 5.2 mm.",
             "FAST P0-3")
    hot = Counter((s.d, s.length) for n, s in S.items() if HOTEND.match(n))
    need("hotend_screw", sum(hot.values()) or 2, [r for d, l in hot for r in p.bom_match(rf"M{d:g}\s*x\s*{l:g}\b") if "tapping" not in r.text],
         "screws for the hotend, " + ", ".join(f"M{d:g}x{l:g}" for d, l in hot), "Add the size drawn in the CAD.", "WAVE2 MECH P1-1; FAST P0-4")
    need("m3x8_button", 12, buttons(p, "3", 8), "M3x8 button heads for the A/B motors and the board fan bracket", "Add a 20-pack.", "FAST P0-4; ME P0-14")
    need("t8_collar", 3, p.bom_match(r"T8.*collar|collar.*T8"), "T8 lock collars", "One per lead screw.", "FAST section 3")
    need("m3_tnut", RAIL_SCREWS, p.bom_match(r"M3 T-?nut"), "M3 T-nuts for the rails", "Add a pack.", "FAST section 1")
    need("m3_insert", 29, p.bom_match(r"heat-?set insert"), "M3 heat-set inserts", "Add a pack.", "FAST section 1")
    slot = sum(1 for n, s in S.items() if s.d == 5.0 and s.length <= 12)
    need("m5_tnut", slot + EARTH_POINTS, p.bom_match(r"M5 .*T-?nut"), f"M5 T-nuts: {slot} structural and {EARTH_POINTS} earth", "Buy 3 more packs.",
         "FAST P1-1; ELEC P0-4")
    a = [float(m.group(1)) for r in p.bom_match("MOSFET") if (m := re.search(r"(\d+)\s*A\b", r.name))]
    L.add("LINT-FAST-BOM:bed_mosfet", "P0", bool(a) and max(a) >= 25, "external bed MOSFET module", f, f"{max(a):.0f} A" if a else "none", ">= 25 A",
          "Add a 25 A module.", "ME P0-12")

    demand = Counter({(5.0, 6.0): EARTH_POINTS, (4.0, 8.0): 2, (3.0, 8.0): RAIL_SCREWS})
    odd = Counter()
    for s in S.values():
        (demand if s.length in STOCK.get(s.d, ()) else odd)[(s.d, s.length)] += 1
    supply, kits = Counter(), []
    for r in p.bom:
        if re.search(r"T-?nut|insert|nyloc|\bnuts?\b", r.name, re.I) and not re.search("screw", r.name, re.I):
            continue
        supply.update(r.screw_lengths())
        if r.assortment and (m := re.search(r"\bM(\d(?:\.\d)?)\b.*(screw|socket)", r.text)):
            kits.append((float(m.group(1)), r.id))
    for (d, l), n in sorted(demand.items()):
        key, have = f"M{d:g}x{l:g}", supply[d, l]
        kit = [i for kd, i in kits if kd == d and l <= 30]
        if have < n and kit:                          # the kit may hold them, but nothing says so
            L.add(f"LINT-FAST-LENGTH:{key}", "P1", False, f"{key} screws rely on an assortment with unknown contents", f,
                  f"{have} confirmed, rest assumed in {', '.join(kit)}", f">= {n}", "Buy this length by itself, or list the kit's real contents in Spec_Dimensions.",
                  "FAST P1-1")
        else:
            L.add(f"LINT-FAST-LENGTH:{key}", "P0", have >= n, f"{key} screws", f, f"{have} bought", f">= {n}", f"Add {key} to the BOM.",
                  "FAST section 1; FAST section 6; ME P0-16")
    for (d, l), n in sorted(odd.items()):
        L.add(f"LINT-FAST-STOCK:M{d:g}x{l:g}", "P1", False, f"{n} modelled screws are not a stock length", STEP, f"M{d:g}x{l:g}", "a stock length",
              "Model the length that will really be fitted, so depth is checked on the right screw.", "FAST P1-5; ME P0-14")
