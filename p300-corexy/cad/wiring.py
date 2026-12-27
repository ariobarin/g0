"""G0-300 wiring in the nominal print pose. Dimensions in mm, coordinates as in params.py.

One solid per visible lead or sleeve. The schedule IDs on each part describe the circuit(s)
inside it. Endpoints on simplified bought parts represent cable exits, not individual pins.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import cadquery as cq

import frame as F
import params as P
import toolhead as T
import z_stage as Z

SCHEDULE = Path(__file__).resolve().parents[1] / "electronics" / "WIRE_SCHEDULE.csv"
UMB_FREE, BED_FREE = 570.0, 185 + math.pi * 35
UMB_IDS = "W14 W15 W16 W17 W18 W19"
BED_IDS = "W09 W10 W22"
V = cq.Vector
# The sleeve colours distinguish bundles. They are not insulation colour codes.
RGB = {
    "loom": (0.96, 0.42, 0.08),
    "bed": (0.11, 0.53, 0.91),
    "motor": (0.48, 0.36, 0.86),
    "pe": (0.10, 0.70, 0.28),
    "sleeve": (0.19, 0.22, 0.27),
    "black": (0.08, 0.09, 0.12),
    "red": (0.87, 0.12, 0.12),
    "white": (0.93, 0.94, 0.95),
    "signal": (0.96, 0.74, 0.12),
    "fan": (0.06, 0.76, 0.79),
}


def rounded(points, radius):
    """Tangent lines and circular bends keep both STEP and the measured path length exact."""
    pts = [V(*p) for p in points]
    edges, start = [], pts[0]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = b - a, c - b
        angle = u.getAngle(v)
        if angle < 1e-6:
            continue
        t = math.tan(angle / 2)
        trim = min(radius * t, 0.48 * u.Length, 0.48 * v.Length)
        u, v = u.normalized(), v.normalized()
        p, q = b - u * trim, b + v * trim
        mid = b + (v - u).normalized() * (trim * math.tan(angle / 4))
        edges.extend([cq.Edge.makeLine(start, p), cq.Edge.makeThreePointArc(p, mid, q)])
        start = q
    edges.append(cq.Edge.makeLine(start, pts[-1]))
    return cq.Wire.assembleEdges(edges)


def umbilical():
    """Quarter turn clear of the X beam, two uprights and a rounded crown, from the tie to the mast."""
    r = 32.0
    tie = V(P.NOMINAL_NOZZLE_X + T.TIE_BAR[0] - 3.65, P.NOMINAL_NOZZLE_Y + T.TIE_W[1], 479)
    a = tie + V(0, r, r)
    mast = V(F.MAST_X[0] + 7, 223, F.MAST_TOP)
    u = V(mast.x - a.x, mast.y - a.y, 0)
    span, u = u.Length, u.normalized()
    bend = 48.0
    up = V(0, 0, 1)
    h = (UMB_FREE - math.pi * r / 2 - span - (math.pi - 2) * bend + a.z + mast.z) / 2
    p, q = V(a.x, a.y, h), V(mast.x, mast.y, h)
    b, c = p + (up + u) * bend, q + (up - u) * bend
    k = bend / math.sqrt(2)
    return cq.Wire.assembleEdges(
        [
            cq.Edge.makeThreePointArc(tie, tie + V(0, r / math.sqrt(2), r - r / math.sqrt(2)), a),
            cq.Edge.makeLine(a, p),
            cq.Edge.makeThreePointArc(p, p + u * (bend - k) + up * k, b),
            cq.Edge.makeLine(b, c),
            cq.Edge.makeThreePointArc(c, q - u * (bend - k) + up * k, q),
            cq.Edge.makeLine(q, mast),
        ]
    )


BED_Z = P.NOMINAL_BED_FRAME_BOT_Z + Z.BAR_H / 2
SPINE = (23.8, Z.SPINE_CLAMP_Y, BED_Z)
COLUMN = (Z.COL_ANCHOR[0], Z.COL_ANCHOR[1] - Z.BC_H - 0.5, Z.COL_ANCHOR[2] + Z.BC_L / 2)
BED_EXIT = (56, 200, BED_Z - 14)
BED_FIXED = (126, 200, COLUMN[2])


def bed_loop(z_print=P.NOMINAL_Z_PRINT):
    """Rolling U. One millimetre of carriage travel moves the bend by half a millimetre."""
    moving = V(*BED_EXIT) + V(0, 0, P.NOMINAL_Z_PRINT - z_print)
    fixed = V(*BED_FIXED)
    z = (moving.z + fixed.z - (BED_FREE - math.pi * 35)) / 2
    p, q = V(56, 200, z), V(126, 200, z)
    return cq.Wire.assembleEdges(
        [cq.Edge.makeLine(moving, p), cq.Edge.makeThreePointArc(p, V(91, 200, z - 35), q), cq.Edge.makeLine(q, fixed)]
    )


def fixed_return():
    p, q = V(*BED_FIXED), V(*COLUMN)
    return cq.Wire.assembleEdges([cq.Edge.makeThreePointArc(p, (p + q) * 0.5 + V(0, 0, (q - p).Length / 2), q)])


def bed_bridge():
    # Traverse above the rear H-frame bar, in the gap below the insulation.
    z = BED_Z
    route = rounded(
        [
            SPINE,
            (23.8, 77, z),
            (38, 77, z),
            (59, 77, z + 16),
            (75, 77, z + 16),
            (75, 106, z + 16),
            (56, 145, z + 16),
            (56, 170, z + 16),
        ],
        14,
    )
    turn = cq.Edge.makeThreePointArc(
        V(56, 170, z + 16), V(56, 170 + 30 / math.sqrt(2), z - 14 + 30 / math.sqrt(2)), V(*BED_EXIT)
    )
    return cq.Wire.assembleEdges([*route.Edges(), turn])


def build_wiring(preview: list | None = None) -> dict:
    """Same subassembly and leaf format as export_hierarchical_step.build_groups()."""
    groups = {}
    with SCHEDULE.open(encoding="utf-8-sig") as f:
        circuits = {row["Wire_ID"] for row in csv.DictReader(f)}
    covered = set()

    def add(ids, name, colour, diameter, *points, radius=10, path=None):
        tags = ids.split()
        covered.update(tags)
        path = path if path is not None else rounded(points, radius)
        plane = cq.Plane(origin=path.startPoint(), normal=path.tangentAt(0))
        wp = cq.Workplane(plane).circle(diameter / 2).sweep(path, isFrenet=True)
        meta = {"source": "WIRE", "circuits": tags, "od_mm": diameter, "path_mm": round(path.Length(), 2)}
        label = f"{'_'.join(tags)}_{name}"
        groups.setdefault(group, []).append(
            (label, wp, (0.095, 0.105, 0.12) if colour in ("loom", "bed", "sleeve", "motor") else RGB[colour], meta)
        )
        if preview is not None:
            pts, _ = path.sample(max(5, math.ceil(path.Length() / 2) + 1))
            preview.append(
                {
                    "name": label,
                    "rgb": RGB[colour],
                    "diameter": diameter,
                    "points": [[round(c, 3) for c in v.toTuple()] for v in pts],
                }
            )

    group = "08a_Inlet_And_PE"
    # L and N emerge from the gland together. Only the sleeve is visible between the covers.
    add("W01a", "switch_link", "black", 2.2, (-128, 207, 68), (-128, 190, 68), (-100, 190, 61), (-100, 207, 61))
    add("W01b", "switch_out", "black", 2.2, (-100, 206.3, 75), (-100, 200, 83.3), (-137, 200, 83.3))
    add("W02", "neutral", "white", 2.2, (-114, 206.3, 68), (-114, 200, 80.7), (-137, 200, 80.7))
    add(
        "W01b W02",
        "mains_sleeve",
        "sleeve",
        6.5,
        (-137, 200, 82),
        (-219.2, 200, 82),
        (-219.2, 161, 65.25),
        (-219.2, 129, 65.25),
        radius=23,
    )
    for i, (tag, col, x) in enumerate([("W01b", "black", -221), ("W02", "white", -218), ("W04", "pe", -214.5)], 1):
        y = P.psu_terminal_y(i)
        add(tag, "psu", col, 2.2, (x, 129, 65.25), (x, y, 65.25), (-184.5, y, 65.25), (-184.5, y, 57.5), radius=4)
    add(
        "W03",
        "inlet_earth",
        "pe",
        2.2,
        (-121, 205.8, 77),
        (-121, 202.4, 50),
        (-165, 202.4, 50),
        (-165, 211, 29),
        (-165, 225, 22),
    )
    add(
        "W04",
        "star",
        "pe",
        2.2,
        (-170.5, 230, 22),
        (-179, 213, 50),
        (-214.5, 193, 59),
        (-214.5, 160, 65.25),
        (-214.5, 133, 65.25),
    )
    # Indices into the 22 ring seats in frame.py. Shared seats take two jumpers.
    pairs = [(1, 3), (2, 4), (3, 5), (4, 6), (7, 9), (8, 10), (9, 11), (12, 13), (14, 15), (16, 17), (18, 19), (20, 21)]
    for j, (i1, i2) in enumerate(pairs, 1):
        (_, p, n), (_, q, m) = F.EARTH_POINTS[i1], F.EARTH_POINTS[i2]
        p, q, n, m = V(*p), V(*q), V(*n), V(*m)
        a, b = q - p, p - q
        start = p + n * 2 + (a - n * a.dot(n)).normalized() * 5.6
        if j == 2:
            start = V(159.4, 218, 10)
        if j == 4:
            start = V(208, 224.4, 65)
        end = q + m * 2 + (b - m * b.dot(m)).normalized() * 5.6
        # Two jumpers pass under the Z motor plate. Stay below the left XY motor at the top.
        bends = {
            2: [(146, 213, 12), (143, 201, 14), (143, 201, 33), (157, 215, 43), (197, 230, 52)],
            4: [(208, 212, 53), (208, 164, 48), (196, 142, 40), (196, 142, 12), (206, 174, 12)],
            10: [(-200, 206, 383), (-215, 185, 385)],
        }.get(j, [(start + n * 12 + a * 0.20).toTuple(), (end + m * 12 + b * 0.20).toTuple()])
        if j == 4:
            end = V(208, 194.4, 10)
        add("W05", f"bond_{j:02d}", "pe", 2.2, start.toTuple(), *bends, end.toTuple(), radius=19)

    group = "08b_Power_And_Control"
    # Four 14 AWG leads share the lower duct and pass across the front of the PSU.
    for i, (pin, tag, col, tail) in enumerate(
        [
            (
                5,
                "W06",
                "black",
                [(33, 15, 47), (33, 81, 63), (154, 81, 63), (154, 89.5, 63), (154, 89.5, 51), (127.5, 89.5, 51)],
            ),
            (
                7,
                "W06",
                "red",
                [
                    (28, 10, 59),
                    (28, 76.8, 69), (143, 76.8, 69), (143, 76.8, 51), (143, 84.5, 51), (127.5, 84.5, 51),
                ],
            ),
            (6, "W07", "black", [(60, 5, 51), (72, 18, 45), (72, 30.8, 45)]),
            (9, "W07", "red", [(137, 0, 51), (148, 40, 43), (148, 60, 47), (151, 60, 52)]),
        ]
    ):
        x, y, z = -217 - 3.8 * (i % 2), P.psu_terminal_y(pin), 47 + 4 * (i // 2)
        turn = (69, 80, 77, 86)[i]
        add(
            tag,
            col,
            col,
            3.2,
            (-191.1, y, 54),
            (-204 if i == 3 else -201, y, 54),
            (-207 if i == 3 else -204, turn, z),
            (x, turn, z),
            (x, tail[0][1], z),
            *tail,
            radius=8,
        )
    add("W08", "hb_return", "signal", 1.5, (111, 90, 46), (111, 84, 81), (134, 60, 81), (137, 59, 54), (130.6, 53, 54))
    # Separate runs to the two shared module terminals. Include socket pigtail spans.
    add("W23", "coil_86", "signal", 1.6, (103,30.8,60),(103,24,60),(140,24,60),(144,54,62),(152.5,54,62),radius=4)
    add("W23", "coil_85", "black", 1.6, (74.5,30.8,45),(74.5,24,45),(133,24,43),(133,49,43),(133,64,55),(142,64,57),(147,59,60),(152.5,59,60),radius=4)
    add("W24", "relay_output", "red", 3.7, (152.5, 49, 51), (146, 49, 51), (141, 37, 50), (130, 37, 50))
    for k, x in enumerate((45, 75), 1):
        add(
            "W20",
            f"fan_{k}",
            "fan",
            1.9,
            (x + 3, 101, 59),
            (x + 3, 96, 59),
            (48 + 6 * k, 93, 52 + 3 * k),
            (48 + 6 * k, 90, 46),
        )
    add(
        "W21",
        "usb_to_host_exit",
        "sleeve",
        4,
        (128.9, 110, 46.6),
        (161, 110, 50),
        (161, 139, 48),
        (140, 147, 52),
        (39, 147, 52),
        (39, 258, 52),
        radius=17,
    )

    group = "08c_Axis_Motors"
    for tag, x, y, h, rx, end in [
        ("W11", 81.5, 158, 75, 195, [(195, 214, 382), (-189, 214, 382), (-189, 214, 393.8)]),
        ("W12", 68.5, 163, 86, 201, [(201, 216, 393.8)]),
    ]:
        add(
            tag,
            "stepper",
            "motor",
            4.1,
            (x, 141.9, 48),
            (x, y, 48),
            (146, y, h),
            (rx, 216, h),
            (rx, 216, 319),
            *end,
            radius=16,
        )
    add(
        "W13",
        "stepper_z",
        "motor",
        4.1,
        (94.5, 141.9, 48),
        (94.5, 153, 48),
        (149, 153, 55),
        (149, 189, 61),
        (157.8, 189, 61),
    )

    group = "08d_Bed"
    add(BED_IDS, "bed_bridge", "bed", 7.4, path=bed_bridge())
    add(BED_IDS, "fixed_return", "bed", 7.4, path=fixed_return())
    add(BED_IDS, "service_loop", "bed", 7.4, path=bed_loop())
    add(
        BED_IDS,
        "riser",
        "bed",
        7.4,
        (122, 18, 68),
        (203, 18, 68),
        (203, 33, 86),
        (203, 125, 86),
        (205, 197, 110),
        (205, 200, 181),
        (220, 203.5, 201),
        (220, 210.5, 218),
        COLUMN,
        radius=23,
    )
    for i, col in enumerate(("red", "black")):
        x = 108 + 6 * i
        add("W09", "mosfet_" + col, col, 3.2, (x, 30.1, 66), (x, 16 + 4 * i, 67), (121.9, 16 + 4 * i, 67))
        add(
            "W09",
            "bed_" + col,
            col,
            3.2,
            (21.8 + 4 * i, 64, BED_Z),
            (21.8 + 4 * i, 19 + 6 * i, BED_Z),
            (35 + 6 * i, 4, BED_Z + 6),
            (35 + 6 * i, -12, BED_Z + 17),
            (35 + 6 * i, -12, BED_Z + 22),
        )
    add(
        "W10",
        "bed_ntc",
        "signal",
        2,
        (23.8, 64, BED_Z + 2.2),
        (23.8, 32, BED_Z + 2.2),
        (24, 7, BED_Z + 14),
        (24, -30, BED_Z + 20.9),
    )
    add("W22", "thermal_disc", "fan", 2, (23.8, 64, BED_Z - 2.2), (23.8, -39, BED_Z - 2.2), (22, -47, BED_Z + 19.65))
    add(
        "W10 W22",
        "sensors",
        "signal",
        2.7,
        (94, 90, 46),
        (94, 80, 82),
        (94, 18, 82),
        (114, 18, 82),
        (117, 18, 70),
        (122, 18, 70),
    )
    add("W22", "cutoff_return", "fan", 1.6, (101, 18, 80.35), (101, 23, 60), (101, 30.8, 60))

    group = "08e_Toolhead"
    add(UMB_IDS, "free_umbilical", "loom", 7, path=umbilical())
    add(
        UMB_IDS,
        "rear_riser",
        "loom",
        7,
        (133, 175, 92),
        (154, 175, 92),
        (188, 216, 100),
        (188, 216, 340),
        (122, 206, 372),
        (122, 215, 460),
        (-8, 214, 460),
        (-8, 223, 482),
        (-8, 223, F.MAST_TOP),
        radius=23,
    )
    # SKR Pico to the rear riser, kept clear of the board fans.
    add(
        "W14",
        "driver",
        "motor",
        3.0,
        (55.5, 141.9, 48),
        (55.5, 188, 48),
        (55.5, 188, 92),
        (108, 176.8, 92),
        (133, 176.8, 92),
    )
    for i, (tag, col, x) in enumerate(
        [("W15", "red", 115), ("W16", "signal", 102), ("W19", "white", 84), ("W18", "fan", 50), ("W17", "fan", 46)]
    ):
        y, z = [(172.6, 92), (173, 90.1), (173.2, 94), (175, 89.6), (175.5, 94.5)][i]
        add(
            tag,
            "board",
            col,
            1.8,
            (x, 88, 46),
            (x, 90, 72 + 2 * i),
            (x, 132, 72 + 2 * i),
            (x, 151, z),
            (x, 164 + 4 * i, z),
            (125, y, z),
            (133, y, z),
        )
    # Leads fan out in front of the tie. The backplate, fans and motor move together.
    add(UMB_IDS, "tie", "loom", 7, (-20.05, -2, 479), (-20.05, 3, 479))
    add(
        "W14",
        "extruder",
        "motor",
        2.4,
        (-20, -2, 479),
        (-20, -8, 479),
        (-20, -8, 486),
        (-20, -4, 493),
        (-20, -4, 500.5),
        (T.MOT[0] - 10.86, -4, T.MOT[1] - 14.48),
    )
    add("W15", "heater", "red", 2.2, *PASSAGES["W15"], radius=5)
    add("W16", "thermistor", "signal", 1.7, *PASSAGES["W16"], radius=5)
    add("W17", "blower", "fan", 1.7, (-17.85, -2, 480.1), (-17.85, -4, 480.1), (-17.85, -3, 497), (19.5, -3, 497))
    add(
        "W18",
        "heatsink",
        "fan",
        1.7,
        (-21.6, -2, 481.1),
        (-21.6, -4.8, 481.1),
        (-27, -9, 485),
        (-27, -42, 484),
        (-15, -42, 484),
    )
    add("W19", "probe", "white", 1.6, *PASSAGES["W19"], radius=5)
    if covered != circuits:
        raise ValueError(f"Wire schedule mismatch: {covered ^ circuits}")
    retainers(groups)
    return groups


# Passage routes are kept outside the belt grip. Recheck actual terminations before fabrication.
PASSAGES = {
    "W15": [
        (-22.4, -2, 479),
        (-22.4, -5, 479),
        (-23, -29, 472),
        (-14.35, -29, 472),
        (-14.35, -29, 434),
        (-8.3, -29, 434),
    ],
    "W16": [
        (-21, -2, 476.7),
        (-21, -5, 476.7),
        (-20, -23, 469),
        (-14.4, -23, 469),
        (-14.4, -23, 434.6),
        (-8.3, -23, 434.6),
    ],
    "W19": [(-18.2, -2, 477.5), (-18.2, -4, 477.5), (-18.2, -14, 470), (-14.3, -14, 470), (-14.3, -14, 436)],
}


def wired_plate(stock):
    for name, radius in (("W15", 1.5), ("W16", 1.25), ("W19", 1.2)):
        path = rounded(PASSAGES[name], 5)
        bore = (
            cq.Workplane(cq.Plane(origin=path.startPoint(), normal=path.tangentAt(0)))
            .circle(radius)
            .sweep(path, isFrenet=True)
        )
        stock = stock.cut(bore)
    return stock


LINKS = 24


def carrier_position(distance, z_print):
    """Pin centre and rotation about Y along the constant-length U path."""
    entry = BED_EXIT[2] + P.NOMINAL_Z_PRINT - z_print
    tangent = (entry + BED_FIXED[2] - 185) / 2
    d = distance - (entry - tangent)
    angle = max(0.0, min(math.pi, d / 35))
    return (
        91 - 35 * math.cos(angle),
        200,
        tangent - 35 * math.sin(angle) + max(0.0, d - 35 * math.pi) - min(0.0, d),
    ), -math.degrees(angle)


def retainers(groups):
    """Concept envelopes for the split saddles, raceways and articulated carrier."""
    out = groups["08f_Cable_Management"] = []
    ink, teal = (0.15, 0.19, 0.23), (0.10, 0.52, 0.49)

    def box(x0, x1, y0, y1, z0, z1):
        return cq.Workplane().box(x1 - x0, y1 - y0, z1 - z0).translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))

    def add(name, wp, colour=ink):
        out.append((name, wp, colour, {"source": "CONCEPT", "process": "Envelope only"}))

    def slot(p, axis, length, radius):
        return cq.Workplane(obj=cq.Solid.makeCylinder(radius, length, V(*p), V(*axis)))

    # Keep the feed off the heater and support the overhang from the H-frame.
    arm = box(66, 84, 88, 107, BED_Z + 10, BED_Z + 11.5).union(box(66, 84, 103, 107, BED_Z - 6, BED_Z + 10))
    arm = arm.union(box(47, 84, 107, 170, BED_Z + 5, BED_Z + 10))
    for y in (93, 155):
        x = 75 if y == 93 else 56
        cap = box(x - 7, x + 7, y - 3, y + 3, BED_Z + 10, BED_Z + 21.5)
        arm = arm.union(cap.cut(slot((x, y - 5, BED_Z + 16), (0, 1, 0), 10, 4.3)))
    add("carrier_bed_bridge", arm)
    # Rigid return and anchor on the column. The mounting tongue sits against the inner face.
    shelf = box(118, 209, 208, 211, 226, 241).union(box(205, 210, 206, 235, 226, 241))
    shelf = shelf.union(box(118, 134, 192, 209, 227, 238).cut(slot((126, 200, 226), (0, 0, 1), 14, 5.6)))
    add("carrier_fixed_bracket", shelf)
    # Vertical comb and lip lie on the rear-right column. Separate grooves retain A, B and the loom.
    rail = box(182, 206, 211, 221, 112, 304).union(box(205, 210, 210, 232, 112, 304))
    for x, r in ((188, 3.9), (195, 2.5), (201, 2.5)):
        rail = rail.cut(slot((x, 216, 110), (0, 0, 1), 196, r))
    add("carrier_column_lower", rail.intersect(box(180, 212, 205, 235, 126, 222)))
    add("carrier_column_upper", rail.intersect(box(180, 212, 205, 235, 282, 304)))
    # Rear cross-run and short hangers under the beam.
    channel = box(-147, 103, 210, 218, 378, 386).cut(slot((-150, 214, 382), (1, 0, 0), 260, 2.5))
    for x in (-81, 56):
        channel = channel.union(box(x - 5, x + 5, 214, 226, 386, 420))
    add("carrier_rear_channel", channel)
    # Top and front cross-runs are retained at intervals instead of spanning the machine in air.
    for i, x in enumerate((46, 85)):
        clip = box(x - 4, x + 4, 209, 227, 454, 466).union(box(x - 4, x + 4, 221, 227, 440, 455))
        add(f"carrier_mast_saddle_{i}", clip.cut(slot((x - 6, 214.5, 460), (1, 0, 0), 12, 4.35)), teal)
    for i, x in enumerate((-162, -86, -12)):
        saddle = box(x - 4, x + 4, -4, 27.5, 43, 55)
        for y, z in ((0, 51), (5, 51), (10, 47 + (x + 220.8) * 12 / 248.8), (15, 47)):
            saddle = saddle.cut(slot((x - 6, y, z), (1, 0, 0), 12, 2.15))
        add(f"carrier_power_comb_{i}", saddle)
    for i, y in enumerate((87,)):
        saddle = box(197, 209, y - 4, y + 4, 80, 92).union(box(206, 209, y - 4, y + 4, 40, 81))
        add(f"carrier_bedfeed_clip_{i}", saddle.cut(slot((203, y - 6, 86), (0, 1, 0), 12, 4.3)))
    # Link envelopes have a 10 mm passage around the 7.4 mm sleeve. The gaps allow articulation.
    link = box(-7, 7, -7, 7, -4.4, 4.4).edges("|Z").fillet(1.8).cut(box(-5, 5, -5, 5, -6, 6))
    for i in range(LINKS):
        p, a = carrier_position(BED_FREE * (i + 0.5) / LINKS, P.NOMINAL_Z_PRINT)
        add(
            f"carrier_link_{i:02d}",
            link.rotate((0, 0, 0), (0, 1, 0), a).translate(p),
            teal if i in (0, LINKS - 1) else ink,
        )

    # Two lift-off shells. Open backs let the harness leave without threading
    # connectors through the panel. The split keeps each half under 250 mm.
    black, charcoal = (0.075, 0.086, 0.102), (0.125, 0.145, 0.17)

    def boot(name, x, y, z, height, bore=3.6):
        # Stepped section, with the braid inside the bore.
        r = bore + 1.75
        outline = [(bore, 0), (r - 0.4, 0), (r, 0.4), (r, 2.4), (r - 0.65, 2.4)]
        for i in range(int((height - 3.5) / 2.2)):
            a = 2.9 + 2.2 * i
            outline.extend([(r - 0.65, a), (r - 0.15, a + 0.3), (r - 0.15, a + 1.2), (r - 0.65, a + 1.5)])
        outline.extend([(r - 0.65, height - 0.5), (bore + 0.45, height), (bore, height)])
        body = cq.Workplane("XZ").polyline(outline).close().revolve()
        if name == "boot_bed_feed":
            body = body.rotate((0, 0, 0), (1, 0, 0), -90)
        body = body.translate((x, y, z))
        add(name, body, black)

    boot("boot_head", -20.05, 35, 511.2, 16)
    boot("boot_mast", -8, 223, 545, 6.2)
    boot("boot_bed_feed", 203, 96, 86, 12, 3.8)  # bedfeed boot

    def shell(x0, x1, rear, port):
        top = 84.85
        # Round the outer corners and roll the front edge into the top skin.
        outer = box(x0, x1, -13, rear, 28, top).edges("|Z").fillet(6).faces(">Z").edges().fillet(4)
        inner = box(x0 + 1.6, x1 - 1.6, -11.4, rear + 2, 23, top - 1.4).edges("|Z").fillet(4.4)
        body = outer.cut(inner)
        # Open the inner ends for the common power run. The terminal shroud
        # and relay retain their own walls and the base extrusion supports the sides.
        if port == "supply":
            body = body.cut(box(x1 - 10, x1 + 2, -10.9, rear + 2, 20, 83.45))
            body = body.cut(box(x0 - 1, x0 + 12, 72, rear + 1, 20, 40))
        else:
            body = body.cut(box(x0 - 1, x0 + 10, -10.9, rear + 2, 20, 83.45))
            body = body.cut(box(x1 - 10, x1 + 2, 9, rear + 2, 20, 82.3))
        return body

    def slots(body, centres, length, width, angle=90, z=79):
        cutter = cq.Workplane("XY", origin=(0, 0, z)).pushPoints(centres).slot2D(length, width, angle).extrude(25)
        return body.cut(cutter)

    psu = shell(-228.4, 14, 142, "supply")
    relief = box(-62, 25, 52, 156, 26, 110).edges("|Z").fillet(6)
    psu = psu.cut(relief)
    psu = slots(psu, [(x, y) for x in range(-165, -71, 9) for y in (57, 107)], 42, 5, 79)
    control = shell(15.4, 178, 119, "control").cut(relief)
    # Over the fans the harness rises behind the H-frame. A stepped plenum
    # clears that breakout while staying below the moving bridge.
    hood = box(27, 148, 109, 185, 82.6, 99).edges("|Z").fillet(5).faces(">Z").edges().fillet(4)
    hood = hood.cut(box(28.6, 146.4, 110.6, 187, 70, 97.4))
    control = control.union(hood).cut(box(28.6, 146.4, 110.6, 121, 70, 97.4))
    control = control.cut(box(145, 152, 141, 187, 70, 97.4)).cut(box(25, 30, 141, 187, 70, 97.4))
    control = control.union(box(175, 177.5, 78, 93, 40, 83))
    control = slots(control, [(x, 52) for x in range(53, 142, 9)], 42, 5, 79)
    control = slots(control, [(x, 135) for x in range(43, 121, 7)], 38, 4.2, 79, 93)
    for panel, lo, hi in ((psu, -228, 14), (control, 15, 178)):
        openings = (
            cq.Workplane("XZ", origin=(0, -9, 0))
            .pushPoints([(x, 54) for x in range(lo + 19, hi - 14, 9) if not -85 < x < 6])
            .slot2D(26, 3.6, 67)
            .extrude(8)
        )
        panel = panel.cut(openings)
        add("cover_supply" if lo < 0 else "cover_controller", panel, charcoal)
    # Trim sits on the plain area of the front panel.
    trim = box(-81, -4, -13.8, -13, 54, 56.4).edges("|Y").fillet(1.1)
    add("cover_inlay", trim, teal)


def mesh_data(wp):
    vertices, faces = wp.val().tessellate(0.06, 0.22)
    return {"xyz": [round(x, 4) for v in vertices for x in v.toTuple()], "faces": [i for f in faces for i in f]}


def extras(groups, plate):
    meshes = []
    for n, w, c, _ in groups["08f_Cable_Management"]:
        if not n.startswith("carrier_link_"):
            meshes.append(dict(name=n, rgb=c, **mesh_data(w)))
    return {"plate": mesh_data(plate), "mounts": meshes, "links": LINKS}


def route_review(groups, output):
    """Variant estimates only. Aggregate shared sleeves once for each conductor path."""
    lengths = {n: m["path_mm"] for ps in groups.values() for n, _, _, m in ps if m["source"] == "WIRE"}

    def estimate(tag):
        items = {n: d for n, d in lengths.items() if tag in n.split("_")}
        if tag in ("W05", "W06", "W07", "W20", "W23"):
            return max(items.values())
        if tag == "W09":
            return max(sum(d for n,d in items.items() if not n.endswith("_"+other)) for other in ("red","black"))
        if tag == "W22":
            # One leg continues to HB, the other branches to the module.
            return max(sum(d for n,d in items.items() if not n.endswith(other))
                       for other in ("_cutoff_return","_sensors"))
        return sum(items.values())

    # Prototype blanks only. Each jumper has a different path. Catalog leads
    # and USB must be checked against the purchased parts before trimming.
    with SCHEDULE.open(encoding="utf-8-sig") as f, output.with_name("cut_plan.csv").open(
        "w", newline="", encoding="utf-8"
    ) as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["ID", "Gauge", "Conductors", "Path_mm", "Blank_each_mm", "Disposition"])
        for row in csv.DictReader(f):
            tag = row["Wire_ID"]
            paths = [(tag, estimate(tag))]
            if tag == "W05":
                paths = sorted((n, d) for n, d in lengths.items() if n.startswith("W05_"))
            for label, d in paths:
                blank = max(int(row["Cut_Length_mm"]), math.ceil((d + 60) / 10) * 10)
                note = "measure supplied lead" if tag in ("W20", "W21", "W24") else "dry fit before cutting"
                if tag == "W21":
                    note = "external USB tail omitted"
                writer.writerow([label, row["Gauge"], row["Conductors"], round(d, 2), blank, note])

    with SCHEDULE.open(encoding="utf-8-sig") as f, output.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["ID", "Circuit", "Original_cut_mm", "Model_longest_mm", "With_60mm_allowance_mm", "Review"])
        for row in csv.DictReader(f):
            tag = row["Wire_ID"]
            d = estimate(tag)
            cut = int(row["Cut_Length_mm"])
            review = math.ceil((d + 60) / 10) * 10
            writer.writerow(
                [
                    tag,
                    row["Circuit"],
                    cut,
                    round(d, 1),
                    review if tag != "W21" else "",
                    "external tail omitted" if tag == "W21" else "allow more" if review > cut else "check on build",
                ]
            )
