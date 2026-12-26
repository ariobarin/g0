"""STEP / STL export and PNG renders for xy_gantry.py and toolhead.py."""

from __future__ import annotations

from pathlib import Path

import cadquery as cq
from PIL import Image, ImageDraw, ImageFont

import toolhead as T
import xy_gantry as G
from clash import frame_context
from hw_lib import B, P, solid_check
from render_utils import PALETTE, render_parts, shape_to_vtk_polydata

OUT = Path(__file__).resolve().parent / "exports"
STL, REN = OUT / "stl", OUT / "renders"

# part name -> (stl file stem, face put on the print bed in assembly axes)
PRINT = {
    "ab_motor_mount_left": ("ab_motor_mount_left", "+Z"), "ab_motor_mount_right": ("ab_motor_mount_right", "+Z"),
    "front_idler_mount_left": ("front_idler_mount_left", "+Z"), "front_idler_mount_right": ("front_idler_mount_right", "+Z"),
    "front_tensioner_block_left": ("front_tensioner_block", "-X"),
    "front_tensioner_block_right": ("front_tensioner_block_right", "+X"),
    "xy_joint_left": ("xy_joint_left", "+Z"), "xy_joint_right": ("xy_joint_right", "+Z"),
    "xy_joint_plate_left": ("xy_joint_plate_left", "-Z"), "xy_joint_plate_right": ("xy_joint_plate_right", "-Z"),
    "toolhead_backplate": ("toolhead_backplate", "+Z"), "toolhead_extruder_body": ("toolhead_extruder_body", "+X"),
    "toolhead_motor_plate": ("toolhead_motor_plate", "+Y"), "toolhead_tension_lever": ("toolhead_tension_lever", "-X"),
    "toolhead_part_duct": ("toolhead_part_duct", "-Z"), "toolhead_front_cowl": ("toolhead_front_cowl", "-Y"),
    "toolhead_cowl_inlay": ("toolhead_cowl_inlay", "-Y"), "klicky_toolhead_mount": ("klicky_toolhead_mount", "-Z"),
    "klicky_probe_body": ("klicky_probe_body", "+Z"), "klicky_dock": ("klicky_dock", "+Y"),
}
_ROT = {"-Z": ((1, 0, 0), 0), "+Z": ((1, 0, 0), 180), "-Y": ((1, 0, 0), 90), "+Y": ((1, 0, 0), -90), "-X": ((0, 1, 0), -90), "+X": ((0, 1, 0), 90)}


def export_step(parts, name: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    asm = cq.Assembly(name=name)
    for n, w, c, _ in parts:
        asm.add(solid_check(n, w), name=n, color=cq.Color(*PALETTE[c]))
    path = OUT / f"{name}.step"
    asm.export(str(path))
    return path


def export_stls(parts) -> list[Path]:
    STL.mkdir(parents=True, exist_ok=True)
    out = []
    for n, w, _, printable in parts:
        if not printable:
            continue
        stem, face = PRINT[n]                                          # KeyError = new part without an orientation
        s = solid_check(n, w).rotate(cq.Vector(0, 0, 0), cq.Vector(*_ROT[face][0]), _ROT[face][1])
        bb = s.BoundingBox()
        s = s.translate(cq.Vector(-bb.center.x, -bb.center.y, -bb.zmin))
        path = STL / f"{stem}.stl"
        cq.exporters.export(cq.Workplane(obj=s), str(path), tolerance=0.02, angularTolerance=0.15)
        out.append(path)
    return out


def _font(size):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _col(parts, override=None, opacity=None):
    override, opacity = override or {}, opacity or {}
    return [(w, override.get(n, PALETTE[c]), next((o for k, o in opacity.items() if n.startswith(k)), 1.0)) for n, w, c, _ in parts]


def _label(path, items, size=30):
    im = Image.open(path)
    d = ImageDraw.Draw(im)
    for (x, y), text, color in items:
        d.text((x, y), text, fill=color, font=_font(size))
    im.save(path)


def render_gantry(parts):
    ctx = [(w, PALETTE["extrusion_silver"], 0.30) for _, w in frame_context()]
    render_parts(_col(parts) + ctx, REN / "xy_gantry_iso.png", camera_dir=(0.9, -1.25, 1.0), resolution=(2000, 1500), show_axes=False)
    # top view: joints ghosted, belts colour coded; one panel per belt because both share the same plan path
    teal, red = (0.05, 0.62, 0.55), (0.85, 0.22, 0.16)
    ov = {"belt_a_upper": teal, "belt_b_lower": red}
    ghost = {"xy_joint": 0.30, "front_tensioner": 0.35, "front_idler_mount": 0.45}
    kw = dict(camera_dir=(0, 0, 1), up_vec=(0, 1, 0), parallel_projection=True, show_axes=False)
    main = render_parts(_col(parts, ov, ghost) + ctx, REN / "xy_gantry_top.png", resolution=(1800, 1600), **kw)
    keep = ("belt_", "drive_pulley", "front_idler_left", "front_idler_right", "xy_idler", "x_beam", "x_carriage")
    tiles = []
    for tag, drop, plane in (("a", "belt_b", "_upper"), ("b", "belt_a", "_lower")):
        sub = [p for p in parts if p[0].startswith(keep) and not p[0].startswith(drop)]
        sub = [p for p in sub if p[0].startswith(("belt", "x_")) or p[0].endswith(plane) or p[0] == f"drive_pulley_{tag}"]
        t = render_parts(_col(sub, ov, {"x_": 0.35}) + ctx, REN / f"_belt_{tag}.png", resolution=(900, 800), **kw)
        tiles.append(t)
    im = Image.new("RGB", (2700, 1600), (242, 245, 248))
    im.paste(Image.open(main), (0, 0))
    for i, t in enumerate(tiles):
        im.paste(Image.open(t), (1800, 800 * i))
        t.unlink()
    im.save(main)
    _label(main, [((30, 24), "P300 CoreXY gantry - top view (front at bottom)", (24, 28, 34)),
                  ((1830, 20), f"Belt A - upper plane, Z = {P.BELT_UPPER_Z:.0f}, motor A rear left", (10, 120, 105)),
                  ((1830, 820), f"Belt B - lower plane, Z = {P.BELT_LOWER_Z:.0f}, motor B rear right", (190, 40, 30))])


def render_toolhead(parts):
    mv = [p for p in parts if p[0] not in T.STATIC_PARTS]
    lift = {n: (0.23, 0.26, 0.30) for n, _, c, _ in mv if c == "printed_dark"}      # charcoal, lifted so edges read
    pad = [(B(nx - 46, nx + 46, ny - 40, ny + 60, 415, 552), (1, 1, 1), 0.0)       # invisible: widens the auto framing
           for nx, ny in [(P.NOMINAL_NOZZLE_X, P.NOMINAL_NOZZLE_Y)]]
    render_parts(_col(mv, lift) + pad, REN / "toolhead_iso.png", camera_dir=(-0.95, -1.6, 0.55), resolution=(1500, 1700), show_axes=False)
    # section on the nozzle X plane: printed parts and hollow hardware lose their -X half
    nx = P.NOMINAL_NOZZLE_X
    knife = B(nx - 100, nx, -400, 400, 300, 700)
    cut = []
    for n, w, c, p in mv:
        if "cowl" in n:
            continue
        if n.startswith(("toolhead_backplate", "toolhead_extruder", "toolhead_part_duct", "klicky_toolhead", "hotend", "fan_3010_frame", "ptfe")):
            w = w.cut(knife)
        cut.append((n, w, c, p))
    light = {n: (0.36, 0.41, 0.47) for n, *_ in cut if n.startswith(("toolhead_backplate", "toolhead_extruder", "toolhead_motor", "klicky_tool"))}
    light["toolhead_part_duct"] = (0.24, 0.45, 0.62)
    light["blower_5015_housing"] = (0.27, 0.27, 0.31)
    for k in ("fan_3010_frame", "fan_3010_rotor"):
        light[k] = (0.30, 0.26, 0.38)
    res = (1700, 1700)
    path = render_parts(_col(cut, light), REN / "toolhead_cutaway_side.png", camera_dir=(-1, 0, 0), resolution=res,
                        parallel_projection=True, show_axes=False)
    # overlay: render_parts uses parallel scale = 0.42 * bbox diagonal about the bbox centre
    bbs = [shape_to_vtk_polydata(w.val()).GetBounds() for _, w, *_ in cut]
    lo = [min(b[i] for b in bbs) for i in (0, 2, 4)]
    hi = [max(b[i] for b in bbs) for i in (1, 3, 5)]
    diag = sum((h - l) ** 2 for l, h in zip(lo, hi)) ** 0.5
    k = res[1] / 2 / (0.42 * diag)
    cy, cz = (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2
    ny = P.NOMINAL_NOZZLE_Y
    px = lambda w, z: (res[0] / 2 - (ny + w - cy) * k, res[1] / 2 - (z - cz) * k)  # noqa: E731  viewed from -X: +Y is left
    im = Image.open(path)
    d = ImageDraw.Draw(im)
    f = _font(26)
    for z, txt, col in ((P.NOZZLE_Z, "nozzle tip Z=427.0", (190, 40, 30)), (T.DUCT_BOT, "duct bottom Z=429.0", (30, 90, 150)),
                        (T.HE_TOP, "hotend top Z=489.3", (70, 74, 82)), (P.BELT_LOWER_Z, "belt B Z=446", (70, 74, 82)),
                        (P.BELT_UPPER_Z, "belt A Z=456", (70, 74, 82))):
        x, y = px(-26, z)
        d.line([(x, y), (res[0] - 330, y)], fill=col, width=2)
        d.text((res[0] - 320, y - (2 if z == P.NOZZLE_Z else 28 if z == T.DUCT_BOT else 15)), txt, fill=col, font=f)
    for w, txt in ((-25, "front limit -25"), (51, "rear limit +51")):
        (x, y0), (_, y1) = px(w, 424), px(w, 546)
        d.line([(x, y0), (x, y1)], fill=(150, 154, 162), width=2)
        d.text((x - 85, y1 - 34), txt, fill=(90, 94, 102), font=f)
    im.save(path)


def export_gantry():
    parts = G.build_xy_gantry()
    print(export_step(parts, "P300_CoreXY_XY_Gantry"))
    for p in export_stls(parts):
        print(p)
    render_gantry(parts)


def export_toolhead():
    parts = T.build_toolhead()
    print(export_step(parts, "P300_CoreXY_Toolhead"))
    for p in export_stls(parts):
        print(p)
    render_toolhead(parts)


if __name__ == "__main__":
    export_gantry()
    export_toolhead()
