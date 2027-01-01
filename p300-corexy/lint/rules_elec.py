"""LINT-ELEC: touch safety, cable retention, over-temperature protection, and firmware against CAD and analysis."""

from __future__ import annotations

import json
import re

import numpy as np

from .core import STEP, rule
from .geometry import blocked, box_overlap, solid_spans

CFG, WIRES, BOM = "software/firmware/printer.cfg", "electronics/WIRE_SCHEDULE.csv", "bom/BOM.csv"

# BTT SKR Pico V1.0, as in Klipper config/generic-bigtreetech-skr-pico-v1.0.cfg. "!" is part of the enable signal;
# direction inversion depends on the motor wiring, so it is not checked.
MOTION_PINS = {
    ("stepper_x", "step_pin"): "gpio11", ("stepper_x", "dir_pin"): "gpio10", ("stepper_x", "enable_pin"): "!gpio12",
    ("stepper_y", "step_pin"): "gpio6", ("stepper_y", "dir_pin"): "gpio5", ("stepper_y", "enable_pin"): "!gpio7",
    ("stepper_z", "step_pin"): "gpio19", ("stepper_z", "dir_pin"): "gpio28", ("stepper_z", "enable_pin"): "!gpio2",
    ("extruder", "step_pin"): "gpio14", ("extruder", "dir_pin"): "gpio13", ("extruder", "enable_pin"): "!gpio15",
    ("tmc2209 stepper_x", "uart_pin"): "gpio9", ("tmc2209 stepper_x", "tx_pin"): "gpio8",
}
IO_PINS = {
    ("extruder", "heater_pin"): "gpio23", ("extruder", "sensor_pin"): "gpio27", ("heater_bed", "heater_pin"): "gpio21",
    ("heater_bed", "sensor_pin"): "gpio26", ("fan", "pin"): "gpio17", ("heater_fan hotend_fan", "pin"): "gpio18",
    ("controller_fan electronics_fan", "pin"): "gpio20", ("probe", "pin"): "gpio22",
    ("tmc2209 stepper_x", "diag_pin"): "gpio4", ("tmc2209 stepper_y", "diag_pin"): "gpio3",
    ("tmc2209 stepper_x", "uart_address"): "0", ("tmc2209 stepper_y", "uart_address"): "2",
    ("tmc2209 stepper_z", "uart_address"): "1", ("tmc2209 extruder", "uart_address"): "3",
}
SCREW_R = 3.0                                        # mm, half of the fork terminal on an M3.5 screw of the PSU
# Real motor sockets E, X, Y, Z1, from BTT's STEP model (ELECTRICAL_SAFETY_AUDIT P0-9): board x, board y, height above the PCB
SOCKETS = ((6.5, 58.4), (52.2, 59.9), (0.0, 12.0))
DRIVERS = [(x, 39.8) for x in (12.8, 25.9, 39.0, 52.1)]


def named(p, pattern: str) -> list[str]:
    """Names of matching parts that exist in the assembly STEP. An STL that was never assembled does not count."""
    return [s.name for s in p.step.match(pattern)]


def meshes(p, names):
    return [pl.mesh for pl in p.placed.values() if pl.solid in names]


def terminal_y(psu: dict) -> list[float]:
    """Y of every PSU screw, screw 1 first, from the maker's pitch. Dividing the width of the case evenly gives the wrong places."""
    t = psu["terminals"]
    if t["pitch"] != 9.5 or t["count"] != 9 or t["order"][2:4] != ["FG", "-V"]:
        raise ValueError("psu.terminals is not the Mean Well LRS-350 terminal block (9 screws, 9.5 mm pitch, FG on 3, -V on 4)")
    return [psu["center_xy"][1] - psu["size"][1] / 2 + t["first_from_edge"] + n * t["pitch"] for n in range(t["count"])]


def iec_tabs(iec) -> list[np.ndarray]:
    """One point just behind the tip of every rear tab of the inlet, read from the drawn solid."""
    tips, out = iec.verts[iec.verts[:, 1] < iec.lo[1] + 0.2], []
    while len(tips):
        near = np.linalg.norm((tips - tips[0])[:, [0, 2]], axis=1) < 7.0          # a 6.3 mm tab; the next one is 10 mm away
        x, _, z = tips[near].mean(0)
        out.append(np.array([x, iec.lo[1] - 0.2, z]))
        tips = tips[~near]
    return out


def barrier_fault(mesh, x: float, ys: list[float], z: float) -> str:
    """'' if a wall stands strictly between screw 3 (earth) and screw 4 (-V) and none stands on a screw, else what is wrong."""
    lo, hi = ys[2] + SCREW_R, ys[3] - SCREW_R
    for dz in (0.0, 4.0, 8.0):
        spans = solid_spans(mesh, (x, 0, z + dz), 1)
        hit = [n + 1 for n, y in enumerate(ys) if any(a < y + SCREW_R and b > y - SCREW_R for a, b in spans)]
        wall = [(a, b) for a, b in spans if a >= lo and b <= hi]
        near = [f"{a:.1f}..{b:.1f}" for a, b in spans if a < ys[3] + 9 and b > ys[2]]
        if hit or not wall:
            return (f"wall at Y {', '.join(near) or 'none'}" + (f" covers screw {hit}" if hit else "") + f", free strip is Y {lo:.1f}..{hi:.1f}")
    return ""


FUSED_L, PSU_L, PSU_N, SW1, SW2 = "IEC inlet, fused L tab", "PSU 1 (L)", "PSU 2 (N)", "IEC inlet, switch tab 1", "IEC inlet, switch tab 2"


def joined(wires, a: str, b: str, switch_on: bool) -> bool:
    """Is there a path of wires from a to b? The two switch tabs only connect while the rocker is on."""
    edges = [(w["From"], w["To"]) for w in wires] + ([(SW1, SW2)] if switch_on else [])
    seen, todo = {a}, [a]
    while todo:
        n = todo.pop()
        for u, v in edges:
            for here, there in ((u, v), (v, u)):
                if here == n and there not in seen:
                    seen.add(there)
                    todo.append(there)
    return b in seen


def switch_faults(wires) -> list[str]:
    """The rocker of a five-tab inlet is a loose part: it only disconnects Live if every path from the fuse runs through it."""
    wires = list(wires)
    ends = {e for w in wires for e in (w["From"], w["To"])}
    out = [f"no wire on '{t}'" for t in (FUSED_L, SW1, SW2, PSU_L) if t not in ends]
    if not joined(wires, FUSED_L, PSU_L, True):
        out.append("Live does not reach PSU 1 with the switch on")
    if joined(wires, FUSED_L, PSU_L, False):
        out.append("a wire bypasses the switch: PSU 1 stays live with it off")
    if any(joined(wires, t, PSU_N, on) for t in (FUSED_L, SW2) for on in (True, False)):
        out.append("Live and Neutral are joined")
    return out


def mains_wiring(L, p):
    bad = switch_faults(p.wires.values())
    L.add("LINT-ELEC-TOUCH:mains_switch", "P0", not bad, "the rocker switch is in series with Live", WIRES,
          "; ".join(bad) or "fused L tab, link, switch, PSU 1", "every path from the fused L tab to PSU 1 runs through both switch tabs",
          "Wire W01a from the fused L tab to switch tab 1, and W01b from switch tab 2 to PSU 1. Remove any wire straight from the fused L tab to the PSU.", "WAVE2 ELEC P0-1")
    texts = {f: p.text(f) for f in ("electronics/WIRING_AND_ELECTRONICS.md", "docs/ASSEMBLY_MANUAL.md", "electronics/generate_wiring_diagram.py")}
    miss = [f for f, t in texts.items() if "W01a" not in t or "W01b" not in t]
    L.add("LINT-ELEC-TOUCH:mains_switch_docs", "P0", not miss, "guide, manual and diagram show the link wire to the switch", ", ".join(texts),
          f"not in: {', '.join(miss)}" if miss else "all three", "W01a and W01b named in each", "Describe the link W01a wherever the inlet is wired.", "WAVE2 ELEC P0-1")

    sl = p.specs["mains_sleeve"]
    route = [w for w in sl["over"] if "sleeve" not in p.wires.get(w, {"Route": ""})["Route"]]
    room = (sl["length_mm"] - sl["open_run_mm"]) / 2
    ok = {"W01b", "W02"} <= set(sl["over"]) and not route and room >= sl["min_inside_each_cover_mm"] and sl["rating_v"] >= 300
    L.add("LINT-ELEC-TOUCH:mains_sleeve", "P1", ok, "L and N have a second layer of insulation between the two covers", f"{WIRES}, bom/component_specs.json",
          f"{sl['length_mm']} mm over a {sl['open_run_mm']} mm run, {sl['rating_v']} V" + (f"; not in the route of {', '.join(route)}" if route else ""),
          f">= {sl['min_inside_each_cover_mm']} mm inside each cover, 300 V", "Run W01b and W02 in one solid PVC or silicone sleeve that ends inside both covers.", "WAVE2 ELEC P1-5")

    feeds = [w for w in p.wires.values() if re.match(r"PSU \d \(\+V", w["From"])]
    grey = [w["Wire_ID"] for w in feeds if not re.search(r"red \+24 V, black 0 V", w["Color"])]
    L.add("LINT-ELEC-WIRE:dc_colour", "P1", len(feeds) >= 2 and not grey, "24 V feeds are red and black, never mains colours", WIRES,
          f"wrong: {', '.join(grey)}" if grey else f"{len(feeds)} feeds", "red +24 V, black 0 V", "Cut the 24 V feeds from the red and black silicone wire, not from the mains lead.",
          "WAVE2 ELEC P1-4")
    amps = p.specs["fuses"]["mains_a"]
    fuse = [r.id for r in p.bom_match(rf"\bT{amps:g}A") if re.search(r"5\s*x\s*20", r.text) and re.search(r"slow|time-?lag", r.text, re.I) and "250" in r.text]
    L.add("LINT-ELEC-WIRE:mains_fuse", "P1", bool(fuse), "mains fuse is bought with a known rating and speed", BOM, ", ".join(fuse) or "no such line",
          f"T{amps:g}A 250 V slow-blow, 5x20 mm", "Add the fuse as its own BOM line. The one supplied with the inlet has no stated rating.", "WAVE2 ELEC P1-6")


@rule("LINT-ELEC")
def touch_safety(L, p):
    psu = p.specs["psu"]
    (lx, _, _), (cx, _) = psu["size"], psu["center_xy"]
    z = p.step.one("psu_lrs350_24").lo[2] + 18.0
    ys = terminal_y(psu)
    pins = [np.array([cx - lx / 2 + 8, y, z]) for y in ys]

    cover = named(p, r"psu.*(cover|shroud|guard)|terminal_(cover|shroud|guard)")
    m = meshes(p, cover)
    open_ = [n + 1 for n in range(3) if not (any(blocked(k, pins[n], 2, 1, 60) for k in m) and any(blocked(k, pins[n], 0, -1, 60) for k in m))]
    L.add("LINT-ELEC-TOUCH:psu_cover", "P0", bool(m) and not open_, "PSU mains terminals 1 to 3 are covered above and at the side", STEP,
          f"{', '.join(cover) or 'no cover part'}; open terminals: {open_ or 'none'}", "a cover solid over all three",
          "Add psu_terminal_cover in a UL 94 V-0 material (envelope X -209..-174, Y 26..144, Z 41..78).", "ELEC P0-1")
    top = p.step.one("psu_terminal_block").hi[2] + 1.0
    fault = [barrier_fault(k, pins[0][0], ys, top) for k in m]
    L.add("LINT-ELEC-TOUCH:mains_barrier", "P0", bool(m) and "" in fault, "wall strictly between PSU screw 3 (earth) and screw 4 (-V)", STEP,
          "no cover part" if not m else "in the free strip" if "" in fault else fault[0], f"a wall inside Y {ys[2] + SCREW_R:.1f}..{ys[3] - SCREW_R:.1f}, no wall on a screw",
          f"Centre the 3 mm wall at Y {(ys[2] + ys[3]) / 2:.2f}. The screws are 9.5 mm apart (Mean Well drawing), not (width - 18) / 9.", "WAVE2 ELEC P0-2; ELEC P0-3")
    drawn = sorted({round(float(c[1]), 2) for c, a, _ in p.step.one("psu_terminal_block").circles if abs(a[2]) > 0.99})
    off = max((abs(a - b) for a, b in zip(drawn, ys)), default=99.0) if len(drawn) == len(ys) else 99.0
    L.add("LINT-ELEC-TOUCH:psu_terminals", "P0", off <= 0.6, "PSU screws are drawn where Mean Well puts them", STEP,
          f"{len(drawn)} screws, worst {off:.2f} mm out" if off < 99 else f"{len(drawn)} screw positions drawn", f"{len(ys)} screws, 9.5 mm pitch, first at Y {ys[0]:.1f}, +/- 0.6 mm",
          "Draw psu_terminal_block from psu.terminals in component_specs.json.", "WAVE2 ELEC P0-2")
    mains_wiring(L, p)

    iec = p.step.one("iec_c14_inlet")
    tabs = iec_tabs(iec)
    shroud = named(p, r"iec.*(cover|shroud|guard|cap)|(cover|shroud|guard).*iec")
    m = meshes(p, shroud)
    n_open = sum(not any(blocked(k, t, 1, -1, 40) for k in m) for t in tabs)
    want = len(p.specs["iec_inlet"]["rear_tabs"])
    L.add("LINT-ELEC-TOUCH:iec_shroud", "P0", bool(m) and not n_open and len(tabs) == want, "IEC inlet tabs are closed off from inside the machine", STEP,
          f"{', '.join(shroud) or 'no cover part'}; {len(tabs)} tabs drawn, open: {n_open}", f"{want} tabs drawn, a solid in front of each",
          "Add iec_inlet_cover (X -152..-78, Y 188..204, Z 40..97) with grommeted exits. iec_inlet_mount alone is open at Y = 204.", "ELEC P0-2")

    route = " ".join(p.wires["W05"].values())
    manual = p.text("electronics/WIRING_AND_ELECTRONICS.md")
    bad = [n for n, t in ((WIRES + " W05", route), ("WIRING_AND_ELECTRONICS.md", manual))
           if re.search(r"under (?:the|a) bracket screw", t, re.I)]
    L.add("LINT-ELEC-EARTH:route", "P0", not bad, "earth rings are bonded to bare metal, not under bracket screws",
          f"{WIRES}, electronics/WIRING_AND_ELECTRONICS.md", f"bracket screws named in: {', '.join(bad) or 'none'}", "bare aluminium, own screw",
          "Route W05 to 'inner bar faces, 40-50 mm from the corner', in both files.", "ELEC P0-4")


@rule("LINT-ELEC")
def retention(L, p):
    for key, what, pats, hint, ref in (
            ("bed_mosfet_mount", "mount for the 25 A bed MOSFET", [r"mosfet.*(mount|bracket|tray)|(mount|bracket).*mosfet"],
             "Add mosfet_mount on the base crossmember.", "ELEC P0-5; ME P0-12"),
            ("umbilical", "toolhead umbilical held at both ends",
             [r"umbilical.*(mast|anchor|bracket|mount)", r"toolhead.*(cable|umbilical|strain)|umbilical.*(clamp|relief)"],
             "Add umbilical_mast on the rear top beam and toolhead_cable_clamp on the backplate.", "ELEC P0-6"),
            ("bed_cable", "moving bed cable held at both ends", [r"bed_cable.*(anchor|mast|chain|bracket)", r"bed_cable.*(clamp|relief|saddle)"],
             "Add bed_cable_anchor on the rear-right column and bed_cable_clamp on the bed frame.", "ELEC P0-7")):
        got = [named(p, r) for r in pats]
        names = sorted({n for g in got for n in g})
        L.add(f"LINT-ELEC-RETAIN:{key}", "P0", all(got) and len(names) >= len(pats), what, STEP, ", ".join(names) or "no such part",
              f"{len(pats)} named solid(s)", hint, ref)

    # Holds the relay whose contact is the last thing that can open the bed supply, so it may not hang on its wires.
    mount, relay = p.step.solids.get("bed_relay_mount"), p.step.match(r"^bed_relay(?!_mount)|^bed_cutoff_relay")
    printed = p.placed.get("bed_relay_mount")
    held = [n for n in named(p, r"^m[35](x\d+)?_.*relay") ]
    gap = min((float(np.linalg.norm(np.maximum(np.maximum(s.lo - mount.hi, mount.lo - s.hi), 0))) for s in relay), default=None) if mount is not None else None
    fault = [t for t, no in (("no bed_relay_mount solid in the STEP", mount is None), ("no bed_relay_mount.stl", "bed_relay_mount" not in p.stls),
                             ("the STL is not the shape in the STEP", "bed_relay_mount" in p.stls and mount is not None and (printed is None or printed.solid != "bed_relay_mount")),
                             ("no relay solid", not relay), (f"relay is {gap or 0:.1f} mm from its mount", gap is not None and gap > 0.5),
                             ("no screw holds the mount", not held)) if no]
    L.add("LINT-ELEC-RETAIN:bed_relay_mount", "P0", not fault, "mount for the 40 A bed cut-off relay", f"{STEP}, cad/exports/stl",
          "; ".join(fault) or f"bed_relay_mount, {len(relay)} relay solid(s), {len(held)} screw(s)", "a printed mount, the relay on it and its screws, in STEP and STL",
          "Export bed_relay_mount from the CAD, next to mosfet_mount, with the relay and its screws modelled.", "WAVE2 ELEC P1-7; WAVE2 MECH P1-7")

    clamp = named(p, r"cut_?off.*(clamp|strap)|thermostat.*(clamp|strap)")
    bought = [r.id for r in p.bom_match(r"(cut-?off|thermostat|alumini?um).{0,20}(strap|clamp)|(strap|clamp).{0,30}(cut-?off|thermostat)")]
    L.add("LINT-ELEC-RETAIN:cutoff_clamp", "P0", bool(clamp or bought), "metal clamp for the bed cut-off", f"{STEP}, {BOM}",
          ", ".join(clamp + bought) or "none", "a CAD solid or a BOM line",
          "Add an aluminium strap and thermal pad under the foam. Without firm contact the cut-off never sees plate temperature.", "ELEC P0-8")

    h = p.text("electronics/harness.py")
    for var, pat in (("MOS", r"mosfet"), ("RELAY", r"^bed_relay"), ("ANCHOR", r"umbilical"), ("BED_ANCHOR", r"bed_cable.*(anchor|mast|chain)")):
        q = np.array([float(x) for x in re.search(rf"^{var}\s*=\s*\(([^)]*)\)", h, re.M).group(1).split(",")])
        near = p.step.match(pat)
        d = min((float(np.linalg.norm(np.maximum(np.maximum(s.lo - q, q - s.hi), 0))) for s in near), default=None)
        L.add(f"LINT-ELEC-HARNESS:{var}", "P1", d is not None and d <= 5.0, "wire lengths start from a real part", "electronics/harness.py",
              f"{var} = {tuple(q.tolist())}, " + (f"{d:.0f} mm from the part" if d is not None else "no such part"), "<= 5 mm",
              "Take the coordinate from the CAD part, then regenerate the wire schedule.", "ELEC P1-17")


@rule("LINT-ELEC")
def pico_keepout(L, p):
    pcb, usb = p.step.one("skr_pico_pcb"), p.step.one("skr_pico_usb_c")
    size = p.specs["mainboard"]["size"]
    if not np.allclose(pcb.size[:2], sorted(size[:2], reverse=True), atol=0.3) or usb.hi[0] < pcb.hi[0] - 9:
        raise ValueError("SKR Pico moved to an orientation this rule does not know; update the socket keep-out")
    base = np.array([pcb.lo[0], pcb.lo[1], pcb.hi[2]])
    lo, hi = base + [s[0] for s in SOCKETS], base + [s[1] for s in SOCKETS]
    hits = {pl.solid: v for pl in p.placed.values() if (v := box_overlap(pl.mesh, lo, hi)) > 0.5}
    placed = {pl.solid for pl in p.placed.values()}
    blind = [n for n, s in p.step.solids.items() if n not in placed and not n.startswith("skr_pico_") and (s.lo < hi).all() and (s.hi > lo).all()]
    L.add("LINT-ELEC-KEEPOUT:pico_sockets", "P0", not hits and not blind, "motor sockets and plugs are clear of printed parts", STEP,
          "; ".join([f"{n} {v:.0f} mm3" for n, v in hits.items()] + [f"{n} reaches the zone but has no matching STL" for n in blind]) or "clear", "0 mm3 in the real socket zone",
          "Carry the fan on a bridge from the tray side rails, outside board x 0..85.", "ELEC P0-9")

    fans = p.step.match(r"^skr_pico_fan|^mcu_fan(?!_bracket)")
    miss = [i + 1 for i, (x, y) in enumerate(DRIVERS)
            if not any(f.lo[0] <= pcb.lo[0] + x <= f.hi[0] and f.lo[1] <= pcb.lo[1] + y <= f.hi[1] for f in fans)]
    L.add("LINT-ELEC-KEEPOUT:driver_cooling", "P1", not miss, "board fans cover all four TMC2209 drivers", STEP,
          f"{len(fans)} fan solids, drivers not covered: {miss or 'none'}", "none", "Use two 3010 fans centred at board (17.5, 34) and (47.5, 34).", "ELEC P0-9")
    jst = p.step.match(r"^skr_pico_jst")
    wrong = [j.name for j in jst if (j.lo[1] + j.hi[1]) / 2 - pcb.lo[1] < 28]
    L.add("LINT-ELEC-KEEPOUT:board_model", "P1", bool(jst) and not wrong, "board mock-up has its sockets on the real edge", STEP,
          f"{len(wrong)} of {len(jst)} on the wrong edge", "0", "Replace the mock-up with BTT's STEP model. The clash check is only as good as it.", "ELEC P0-9")


@rule("LINT-ELEC")
def bed_cutoff(L, p):
    rows = p.bom_match(r"cut-?off|thermal (fuse|switch|protector)|thermostat|bimetal")
    trips = {float(t) for r in rows for t in re.findall(r"(?<![\d.])(\d{2,3})\s*°?\s*C\b", r.text)}
    low = min(trips, default=None)
    model = p.metrics["thermal_power"]["bed_heating"]
    eq = {k: model[k]["max_plate_c"] for k in ("foam", "foam_copper_ptc")}
    cutoff = p.specs["bed_thermal_cutoff"]
    spec, tol = cutoff["trip_c"], cutoff["tolerance_c"]
    hottest_trip = spec + tol
    L.add("LINT-ELEC-CUTOFF:trip", "P0", min(eq.values()) > hottest_trip,
          "both insulated fault models can reach the upper trip tolerance", BOM,
          f"constant {eq['foam']:.2f} C, copper PTC {eq['foam_copper_ptc']:.2f} C",
          f"both above {hottest_trip:g} C at plate before sensor lag",
          "Validate independent interruption using measured cap, plate and hotspot temperatures.", "ELEC P0-8")
    L.add("LINT-ELEC-CUTOFF:spec", "P0", low == spec and spec - tol > 100,
          "disc marking matches spec and clears the print target", "bom/component_specs.json",
          f"trip {spec} +/- {tol} C", "lower limit above 100 C, BOM agrees",
          "Reconcile disc markings with the purchased part and its tolerance.", "ELEC P0-8")
    disc = [w for w in p.wires.values() if re.search(r"cut-?off|disc", w["From"] + " " + w["To"], re.I)]
    amps = max((float(w["Current_A"]) for w in disc), default=None)
    rating = cutoff.get("coil_break_24vdc_a")
    L.add("LINT-ELEC-CUTOFF:dc_rating", "P0",
          amps is not None and rating is not None and rating >= amps and bool(cutoff.get("dc_rating_source")),
          "disc has documented DC breaking capacity for the coil", WIRES,
          f"loop {amps} A, verified coil rating {rating}", "24 V DC inductive rating and source",
          "Obtain the actual DC coil rating with suppression or redesign the protection.", "ELEC P0-8")
    supply = p.metrics["thermal_power"]["electrical"]
    cold = supply.get("cold_all_on_if_hot_rating_w")
    L.add("LINT-ELEC-CUTOFF:cold_load", "P0", cold is not None and cold <= supply["psu_w"],
          "cold all-on sensitivity fits PSU rating", "analysis/results/metrics.json",
          f"{cold} W if rated hot", f"<= {supply['psu_w']} W before derating",
          "Measure cold resistance and simultaneous loads. Qualify the supply and protection against the actual worst case.",
          "Cold-start sensitivity")
    heater = p.specs.get("independent_hotend_disconnect", {})
    L.add("LINT-ELEC-CUTOFF:hotend", "P0",
          bool(heater.get("test_record") and heater.get("part_id") in {r.id for r in p.bom_match(r".")}),
          "independent hotend disconnection evidenced", WIRES,
          str(heater.get("test_record", "no independent interruption demonstrated")),
          "part in BOM and validated fault test", "Protect against a stuck-on HE output.", "ELEC P0-8")
    # A shorted MOSFET ignores its input and draws the normal current, so neither the disc in the control wire nor the fuse can stop it.
    # Something that the disc releases has to open the supply of the module.
    bed_a = p.specs["heated_bed"]["power_w"] / p.specs["heated_bed"]["voltage"]
    relays = [r for r in p.bom_match(r"\brelay\b") if re.search(r"24\s*V", r.text) and re.search(r"normally open|\bNO\b", r.text)]
    cap = max((float(a) for r in relays for a in re.findall(r"(\d+)\s*A\b", r.text)), default=0.0)
    w = {k: (p.wires[k]["From"], p.wires[k]["To"]) if k in p.wires else ("", "") for k in ("W07", "W22", "W23", "W24")}
    path = {"fused supply to relay 30": "fuse" in w["W07"][0] and "relay 30" in w["W07"][1], "relay 87 to MOSFET V+": w["W24"] == ("relay 87", "MOSFET V+"),
            "disc between HB +24 V and IN+": "HB" in w["W22"][0] and "MOSFET IN+" in w["W22"][0] and "disc" in w["W22"][1],
            "coil fed from the disc": "MOSFET IN+" in w["W23"][0] and "relay 86" in w["W23"][1]}
    miss = [k for k, ok in path.items() if not ok] + ([] if cap >= 1.5 * bed_a else [f"24 V relay in the BOM with a contact of {1.5 * bed_a:.0f} A or more"])
    L.add("LINT-ELEC-CUTOFF:stuck_mosfet", "P0", not miss, "relay contact present in series with bed supply", f"{WIRES}, {BOM}",
          "missing: " + "; ".join(miss) if miss else f"{cap:.0f} A relay contact in the {bed_a:.1f} A supply, coil released by the disc", "relay contact in series with MOSFET V+",
          "Let the disc feed the coil of a 24 V relay whose normally open contact carries the module supply.", "ELEC P0-8")


@rule("LINT-ELEC")
def firmware(L, p):
    c, sp = p.cfg, p.specs

    def chk(key, sev, ok, title, val, lim, hint, ref=""):
        L.add(f"LINT-ELEC-FW:{key}", sev, bool(ok), title, CFG, val, lim, hint, ref)

    lead, rd, g = sp["leadscrew"]["lead"], float(c["stepper_z"]["rotation_distance"]), c["stepper_z"].get("gear_ratio", "1:1")
    cad = float(re.search(r"^Z_LEADSCREW_LEAD\s*(?::\s*\w+\s*)?=\s*([\d.]+)", p.text("cad/params.py"), re.M).group(1))
    chk("z_rotation_distance", "P0", rd == lead == cad and g.replace(" ", "") == "1:1", "Z rotation_distance equals the screw lead",
        f"{rd:g} at {g}, lead {lead}, CAD {cad:g}", "all equal", "Set rotation_distance to the lead of the screws you bought.", "ELEC verified")
    t = c.get("screws_tilt_adjust", {}).get("screw_thread", "missing")
    chk("screw_thread", "P0", t == "CCW-M3", "bed screw direction", t, "CCW-M3", "Set screw_thread: CCW-M3. The bed screw enters from above, so clockwise lowers the bed.",
        "ELEC P0-10")
    lim = p.metrics["fea_structural"]["shaper_max_accel_mm_s2"]["nozzle_front"]["y"]["mzv"]
    a = float(c["printer"]["max_accel"])
    chk("max_accel", "P0", a <= lim, "max_accel is within the Y shaper limit, nozzle at the front", f"{a:.0f}", f"<= {lim:.0f} mm/s2",
        "Set 4300 here and in every profile.", "ME P0-13; ELEC P1-2")
    gain = float(c.get("verify_heater heater_bed", {}).get("check_gain_time", 60))
    chk("verify_heater", "P0", gain >= 120, "bed check_gain_time", f"{gain:g} s", ">= 120 s", "Set check_gain_time: 120. At 60 s a cold-rated bed trips a false fault.",
        "ELEC P1-1")
    for w, s, sev in (("W13", "z", "P0"), ("W12", "x", "P1"), ("W11", "y", "P1")):
        i, k = float(c[f"tmc2209 stepper_{s}"]["run_current"]), float(p.wires[w]["Current_A"])
        chk(f"{s}_current", sev, abs(i - k) < 1e-6, f"{s.upper()} motor run_current matches the wire schedule", f"{i:.2f} A, {w} {k:.2f} A", "equal",
            f"Make printer.cfg and {w} agree.")

    def wrong(table):
        for (s, k), want in table.items():
            got = c.get(s, {}).get(k, "missing").replace(" ", "")
            if (got.lstrip("^~") if want.startswith("!") else got.lstrip("^~!")) != want:
                yield f"[{s}] {k} = {got}, board has {want}"
    for key, what, table in (("motion_pins", "step, direction, enable and UART", MOTION_PINS), ("io_pins", "heater, sensor, fan, probe and driver", IO_PINS)):
        bad = list(wrong(table))
        chk(key, "P0", not bad, f"{len(table)} {what} pins match the SKR Pico V1.0", "; ".join(bad) or "all match", "BTT pin map",
            "Restore the pins from Klipper's generic SKR Pico config.", "ELEC verified")
    uart = sorted({str(c[s].get(k)) for s in c if s.startswith("tmc2209 ") for k in ("uart_pin", "tx_pin")})
    chk("uart_shared", "P0", uart == ["gpio8", "gpio9"], "all drivers share one UART", ", ".join(uart), "gpio8, gpio9", "All four TMC2209 use gpio9 and gpio8.")

    over = []
    for f, pat in (("software/p300.yaml", r"^\s*(?:max|travel)_accel:\s*([\d.]+)"),
                   ("software/p300_studio/machine_config.py", r"(?:max|travel)_accel\b[^\n\d]*?(\d[\d.]*)"),
                   ("software/firmware/orca_p300_profile.json", None),
                   ("software/firmware/prusa_p300_profile.ini", r"^machine_max_acceleration_(?:x|y|extruding|travel)\s*=\s*([\d.]+)")):
        if pat:
            v = [float(x) for x in re.findall(pat, p.text(f), re.M)]
        else:
            o = json.loads(p.text(f))
            v = [float(x) for k in ("x", "y", "extruding", "travel") for x in o[f"machine_max_acceleration_{k}"]]
        if not v:
            raise LookupError(f"no acceleration limits found in {f}")
        if max(v) > lim:
            over.append(f"{f.rsplit('/', 1)[-1]} {max(v):.0f}")
    L.add("LINT-ELEC-FW:slicer_accel", "P1", not over, "slicer profiles respect the same acceleration limit", "software/", "; ".join(over) or "all within",
          f"<= {lim:.0f}", "Change every profile together with printer.cfg.", "ME P0-13; ELEC P1-2")
    bt = float(re.search(r"^\s*bed_temp_max:\s*([\d.]+)", p.text("software/p300.yaml"), re.M).group(1))
    mx = float(c["heater_bed"]["max_temp"])
    L.add("LINT-ELEC-FW:bed_target", "P1", bt <= mx - 10, "highest bed target stays below the firmware shutdown", "software/p300.yaml",
          f"target {bt:.0f}, shutdown {mx:.0f}", f"<= {mx - 10:.0f} C", "Cap bed_temp_max at 100 and PRINT_START likewise.", "ELEC P1-3")


@rule("LINT-ELEC")
def bed_wire(L, p):
    need = max(sum(int(w["Cut_Length_mm"]) for w in p.wires.values() if w["Gauge"] == "14 AWG" and c in w["Color"]) for c in ("red", "black"))
    want, have = 1.05 * need, 0.0                    # 5% for stripping, routing and the service loop
    for r in p.bom_match(r"14\s*AWG"):
        if m := re.search(r"([\d.]+)\s*(ft|feet|m)\b", r.text):
            have += float(m.group(1)) * (1000 if m.group(2) == "m" else 304.8) * r.qty
    L.add("LINT-ELEC-WIRE:14awg", "P0", have >= want, "14 AWG wire for the bed and board feeds is long enough, per colour", f"{BOM}, {WIRES}",
          f"{have:.0f} mm bought, {need} mm in the schedule", f">= {want:.0f} mm (schedule + 5%)", "Buy a second kit. The run grows again once the bed cable gets a real anchor.", "ELEC P0-7")
