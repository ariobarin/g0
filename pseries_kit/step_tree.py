"""Nested STEP AP214 assemblies: real subassemblies, part names, colors, and a mate catalog next to the file.

    groups = {"01_Arm": {"01a_Links": [("link_1", shape, (0.2, 0.2, 0.25), {"source": "MAKE", "process": "CNC"}), ...],
                         "01b_Joints": [...]},
              "02_Base": [...]}
    export_hierarchical_step("Robot", groups, "out/robot.step", mates=[
        {"type": "concentric", "parts": ["shaft_1", "bearing_1"]},
        {"type": "revolute", "parts": ["link_1", "link_2"], "axis": [0, 0, 1], "limits_deg": [-90, 90]}])

STEP AP214 stores product structure, placement and color, but CAD programs do not read mates from it. The mates go into
mates_and_joints.json. Where geometry can prove a mate (coincident, concentric, revolute, distance) it is measured.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Iterator

import cadquery as cq
import numpy as np

from .fast_verify import as_shape

# mate type -> fields it needs besides "type" and "parts"
MATE_FIELDS = {"coincident": (), "concentric": (), "distance": ("value_mm",), "slider": ("axis",), "revolute": ("axis",),
               "gear_ratio": ("ratio",), "belt_tangent": ()}
_MATE_TOL = 0.01                    # mm


# =============================================================================
# Input tree
# =============================================================================
def _leaves(groups: dict, path: tuple[str, ...] = ()) -> Iterator[tuple[tuple[str, ...], tuple]]:
    for name, sub in groups.items():
        if not sub:
            raise ValueError(f"group {'/'.join((*path, name))} is empty")
        if isinstance(sub, dict):
            yield from _leaves(sub, (*path, name))
        else:
            for leaf in sub:
                if len(leaf) not in (3, 4):
                    raise ValueError(f"a part in {'/'.join((*path, name))} is not (name, shape, rgb[, metadata])")
                yield (*path, name), leaf


def _group_names(groups: dict) -> list[str]:
    return [n for k, v in groups.items() for n in [k, *(_group_names(v) if isinstance(v, dict) else [])]]


def _collect(root: str, groups: dict) -> dict[str, dict]:
    """{part name: {path, shape, rgb, metadata, solids, volume, center}} with every rule a CAD tree needs checked."""
    parts: dict[str, dict] = {}
    names = [root, *_group_names(groups)]
    for path, leaf in _leaves(groups):
        name, shape = leaf[0], as_shape(leaf[1])
        names.append(name)
        rgb = tuple(float(c) for c in leaf[2])
        if len(rgb) != 3 or not all(0 <= c <= 1 for c in rgb):
            raise ValueError(f"{name}: color must be three values from 0 to 1, got {leaf[2]}")
        solids = shape.Solids()
        vol = sum(s.Volume() for s in solids)
        if not solids or vol <= 0:
            raise ValueError(f"{name}: no solid with a positive volume")
        parts[name] = {"path": path, "shape": shape, "rgb": rgb, "metadata": dict(leaf[3] or {}) if len(leaf) > 3 else {},
                       "solids": len(solids), "volume": vol, "center": _center(solids)}
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ValueError(f"names must be unique in the whole tree, repeated: {dup[:10]}")
    bad = [n for n in names if not n or "/" in n or n != n.strip()]
    if bad:
        raise ValueError(f"names must not be empty, contain '/' or start or end with a space: {bad[:10]}")
    return parts


def _center(solids) -> np.ndarray:
    v = np.array([s.Volume() for s in solids])
    return (np.array([cq.Shape.centerOfMass(s).toTuple() for s in solids]) * v[:, None]).sum(0) / v.sum()


# =============================================================================
# Reading a STEP file back, independent of cq.Assembly
# =============================================================================
def read_step_tree(step_path: str | Path) -> dict:
    """Product structure of a STEP file through STEPCAFControl_Reader.

    Node: {"name", "product", "children": [...]} for an assembly, {"name", "product", "rgb_linear", "solids", "volume",
    "center"} for a part. name is the instance in the tree, product the item it refers to.
    """
    from OCP.IFSelect import IFSelect_ReturnStatus
    from OCP.Quantity import Quantity_Color
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDF import TDF_Label, TDF_LabelSequence
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopLoc import TopLoc_Location
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool, XCAFDoc_ShapeTool

    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    app.InitDocument(doc)
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    reader.SetColorMode(True)
    if reader.ReadFile(str(step_path)) != IFSelect_ReturnStatus.IFSelect_RetDone or not reader.Transfer(doc):
        raise RuntimeError(f"OpenCASCADE cannot read {step_path}")
    shapes, colors = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    kinds = (XCAFDoc_ColorType.XCAFDoc_ColorGen, XCAFDoc_ColorType.XCAFDoc_ColorSurf)

    def name(label) -> str:
        a = TDataStd_Name()
        return a.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), a) else ""

    def color(*labels):
        c = Quantity_Color()
        for lab in labels:
            for k in kinds:
                if colors.GetColor_s(lab, k, c):
                    return c.Red(), c.Green(), c.Blue()
        sub = TDF_LabelSequence()                                   # some writers color the solids or faces only
        XCAFDoc_ShapeTool.GetSubShapes_s(labels[-1], sub)
        for i in range(1, sub.Length() + 1):
            for k in kinds:
                if colors.GetColor_s(sub.Value(i), k, c):
                    return c.Red(), c.Green(), c.Blue()
        return None

    def walk(label, loc: TopLoc_Location) -> dict:
        ref = label
        if XCAFDoc_ShapeTool.IsReference_s(label):
            ref = TDF_Label()
            XCAFDoc_ShapeTool.GetReferredShape_s(label, ref)
            loc = loc.Multiplied(XCAFDoc_ShapeTool.GetLocation_s(label))
        node: dict[str, Any] = {"name": name(label) or name(ref), "product": name(ref)}
        if XCAFDoc_ShapeTool.IsAssembly_s(ref):
            seq = TDF_LabelSequence()
            XCAFDoc_ShapeTool.GetComponents_s(ref, seq)
            node["children"] = [walk(seq.Value(i), loc) for i in range(1, seq.Length() + 1)]
        else:
            solids = cq.Shape.cast(XCAFDoc_ShapeTool.GetShape_s(ref).Moved(loc)).Solids()
            node |= {"rgb_linear": color(label, ref), "solids": len(solids), "volume": sum(s.Volume() for s in solids),
                     "valid": all(s.isValid() for s in solids), "center": _center(solids).tolist() if solids else None}
        return node

    free = TDF_LabelSequence()
    shapes.GetFreeShapes(free)
    roots = [walk(free.Value(i), TopLoc_Location()) for i in range(1, free.Length() + 1)]
    return roots[0] if len(roots) == 1 else {"name": "", "children": roots}


def verify_step_tree(step_path: str | Path, root_name: str, groups: dict, _parts: dict | None = None) -> dict:
    """Compare the file on disk with the tree it should hold: every label, color, solid count, volume and position."""
    parts = _parts or _collect(root_name, groups)
    problems: list[str] = []
    seen: list[tuple[tuple[str, ...], dict]] = []

    def order(tree, path=()):
        """[(path of names, is part)] in tree order."""
        out = []
        for k, v in tree.items():
            out.append(((*path, k), False))
            out += order(v, (*path, k)) if isinstance(v, dict) else [((*path, k, leaf[0]), True) for leaf in v]
        return out

    def walk(node, path=()):
        here = (*path, node["name"])
        seen.append((here, node))
        for c in node.get("children", ()):
            walk(c, here)

    got = read_step_tree(step_path)
    walk(got)
    want = [((root_name,), False)] + [((root_name, *p), leaf) for p, leaf in order(groups)]
    have = [(p, "children" not in n) for p, n in seen]
    if want != have:
        lost, extra = [p for p in want if p not in have], [p for p in have if p not in want]
        problems += [f"missing in file: {'/'.join(p)}" for p, _ in lost[:10]] + [f"unexpected in file: {'/'.join(p)}" for p, _ in extra[:10]]
        if not problems:
            problems.append("tree order differs")
    solids = volume = 0.0
    for path, node in seen:
        if "children" in node:
            if node["product"] != node["name"]:
                problems.append(f"{path[-1]}: product is called {node['product']!r}")
            continue
        solids, volume = solids + node["solids"], volume + node["volume"]
        p = parts.get(path[-1])
        if p is None:
            continue
        if node["solids"] != p["solids"] or not node["valid"]:
            problems.append(f"{path[-1]}: {node['solids']} solids, expected {p['solids']}, valid {node['valid']}")
            continue
        if abs(node["volume"] - p["volume"]) > 1e-4 * p["volume"]:
            problems.append(f"{path[-1]}: volume {node['volume']:.3f} mm3, expected {p['volume']:.3f}")
        if np.linalg.norm(np.array(node["center"]) - p["center"]) > 1e-2:
            problems.append(f"{path[-1]}: center {node['center']}, expected {p['center'].tolist()}")
        c = cq.Color(*p["rgb"]).wrapped.GetRGB()
        if node["rgb_linear"] is None or max(abs(a - b) for a, b in zip(node["rgb_linear"], (c.Red(), c.Green(), c.Blue()))) > 5e-3:
            problems.append(f"{path[-1]}: color {node['rgb_linear']}, expected {(c.Red(), c.Green(), c.Blue())}")
    n, v = sum(p["solids"] for p in parts.values()), sum(p["volume"] for p in parts.values())
    if solids != n or abs(volume - v) > 1e-4 * v:
        problems.append(f"totals: {solids:.0f} solids and {volume:.2f} mm3, expected {n} and {v:.2f}")
    with open(step_path, encoding="utf-8", errors="replace") as f:
        head = f.read(4000)
    schema = "AP214" if "AUTOMOTIVE_DESIGN" in head else "other"
    if not head.startswith("ISO-10303-21") or schema != "AP214":
        problems.append("file is not ISO 10303-21 AP214")
    return {"ok": not problems, "problems": problems, "schema": schema, "subassemblies": sum(not leaf for _, leaf in have) - 1,
            "parts": sum(leaf for _, leaf in have), "solids": int(solids), "volume_mm3": round(volume, 3), "expected_volume_mm3": round(v, 3)}


# =============================================================================
# Mates
# =============================================================================
def _surfaces(shape) -> tuple[list, list]:
    """Planar faces as (normal, offset, box) and cylinder / cone axes as (point, direction)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    planes, axes = [], []
    for f in shape.Faces():
        kind = f.geomType()
        if kind == "PLANE":
            n = np.array(f.normalAt().toTuple())
            b = f.BoundingBox()
            planes.append((n, float(n @ np.array(f.Center().toTuple())), np.array([[b.xmin, b.ymin, b.zmin], [b.xmax, b.ymax, b.zmax]])))
        elif kind in ("CYLINDER", "CONE"):
            g = BRepAdaptor_Surface(f.wrapped)                      # also reads trimmed surfaces
            ax = (g.Cylinder() if kind == "CYLINDER" else g.Cone()).Axis()
            p, d = ax.Location(), ax.Direction()
            axes.append((np.array([p.X(), p.Y(), p.Z()]), np.array([d.X(), d.Y(), d.Z()])))
    return planes, axes


def _mate_holds(mate: dict, sa, sb) -> bool | None:
    """True / False if geometry can tell, None if this type cannot be measured."""
    kind = mate["type"]
    if kind in ("coincident", "distance"):
        gap = float(mate.get("value_mm", 0.0))
        for n, d, a in sa[0]:
            for m, e, b in sb[0]:
                c = float(n @ m)
                if abs(abs(c) - 1) < 1e-5 and abs(abs(d - math.copysign(e, c * e)) - gap) < _MATE_TOL:
                    reach = np.minimum(a[1], b[1]) - np.maximum(a[0], b[0])
                    if (reach + np.abs(n) * (gap + 1) > 0).all():                 # the faces must lie over each other
                        return True
        return False
    if kind in ("concentric", "revolute"):
        want = mate.get("axis")
        w = None if want is None else np.asarray(want, float) / np.linalg.norm(want)
        for p, u in sa[1]:
            if w is not None and np.linalg.norm(np.cross(u, w)) > 1e-3:
                continue
            for q, v in sb[1]:
                if np.linalg.norm(np.cross(u, v)) < 1e-4 and np.linalg.norm(np.cross(q - p, u)) < _MATE_TOL:
                    return True
        return False
    return None


def _check_mates(mates: list[dict], parts: dict) -> list[dict]:
    out, cache = [], {}
    for i, m in enumerate(mates):
        where = f"mate {i} ({m.get('name') or m.get('type')})"
        if m.get("type") not in MATE_FIELDS:
            raise ValueError(f"{where}: type must be one of {sorted(MATE_FIELDS)}")
        names = list(m.get("parts", ()))
        if len(names) < 2 or (len(names) > 2 and m["type"] != "belt_tangent"):
            raise ValueError(f"{where}: needs two parts (belt_tangent: two or more)")
        unknown = [n for n in names if n not in parts]
        if unknown:
            raise ValueError(f"{where}: no such part {unknown}")
        lost = [f for f in MATE_FIELDS[m["type"]] if f not in m]
        if lost:
            raise ValueError(f"{where}: {m['type']} needs {lost}")
        for n in names[:2]:
            if n not in cache and m["type"] in ("coincident", "distance", "concentric", "revolute"):
                cache[n] = _surfaces(parts[n]["shape"])
        ok = _mate_holds(m, *(cache.get(n) for n in names[:2]))
        out.append({"id": f"M{i + 1:03d}", **m, "parts": names,
                    "geometry": "confirmed" if ok else "not measurable" if ok is None else "NOT FOUND"})
    return out


# =============================================================================
# Sidecar files
# =============================================================================
def _describe(meta: dict) -> str:
    keys = ("source", "process", "material", "vendor", "sku", "price")
    return " · ".join([str(meta[k]) for k in keys if meta.get(k) not in (None, "")] + [f"{k}: {v}" for k, v in meta.items() if k not in keys])


def _tree_md(root: str, groups: dict, parts: dict, mates: list[dict], step_name: str) -> str:
    lines = [root]

    def count(t):
        return sum(count(v) if isinstance(v, dict) else len(v) for v in t.values())

    def draw(tree, pad):
        items = list(tree.items())
        for i, (k, v) in enumerate(items):
            last = i == len(items) - 1
            n = count(v) if isinstance(v, dict) else len(v)
            lines.append(f"{pad}{'└─ ' if last else '├─ '}{k}/  ({n} part{'s' * (n != 1)})")
            sub = pad + ("   " if last else "│  ")
            if isinstance(v, dict):
                draw(v, sub)
            else:
                for j, leaf in enumerate(v):
                    d = _describe(parts[leaf[0]]["metadata"])
                    lines.append(f"{sub}{'└─ ' if j == len(v) - 1 else '├─ '}{leaf[0]}" + (f"  [{d}]" if d else ""))

    draw(groups, "")
    vol = sum(p["volume"] for p in parts.values()) / 1000
    md = [f"# {root}: assembly tree", "", f"`{step_name}`: {len(_group_names(groups))} subassemblies, {len(parts)} parts, "
          f"{sum(p['solids'] for p in parts.values())} solids, {vol:.1f} cm³.", "", "```text", *lines, "```", "", "## Mates and joints", ""]
    if not mates:
        return "\n".join([*md, "None were given.", ""])
    md += ["| ID | Type | Parts | Values | Geometry |", "|---|---|---|---|---|"]
    for m in mates:
        rest = ", ".join(f"{k} = {v}" for k, v in m.items() if k not in ("id", "type", "parts", "geometry"))
        md.append(f"| {m['id']} | {m['type']} | {' ↔ '.join(f'`{n}`' for n in m['parts'])} | {rest.replace('|', '/')} | {m['geometry']} |")
    return "\n".join([*md, "", "*confirmed*: matching faces or axes were measured on the solids. *not measurable*: motion or ratio, taken as given.", ""])


# =============================================================================
# Export
# =============================================================================
def _write_step(asm: cq.Assembly, path: Path) -> None:
    """Assembly.export(exportType="STEP") with one repair: it leaves the instances of subassemblies unnamed, and OpenCASCADE
    then writes a running number ("10") where many CAD trees expect "01_Frame"."""
    from cadquery.occ_impl.assembly import toCAF
    from OCP.IFSelect import IFSelect_ReturnStatus
    from OCP.Interface import Interface_Static
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_StepModelType
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDF import TDF_Label, TDF_LabelSequence
    from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool
    from OCP.XSControl import XSControl_WorkSession

    _, doc = toCAF(asm, True)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    everything = TDF_LabelSequence()
    tool.GetShapes(everything)
    for i in range(1, everything.Length() + 1):
        if not XCAFDoc_ShapeTool.IsAssembly_s(everything.Value(i)):
            continue
        seq = TDF_LabelSequence()
        XCAFDoc_ShapeTool.GetComponents_s(everything.Value(i), seq)
        for j in range(1, seq.Length() + 1):
            ref, a = TDF_Label(), TDataStd_Name()
            XCAFDoc_ShapeTool.GetReferredShape_s(seq.Value(j), ref)
            if XCAFDoc_ShapeTool.IsAssembly_s(ref) and ref.FindAttribute(TDataStd_Name.GetID_s(), a):
                TDataStd_Name.Set_s(seq.Value(j), a.Get())
    writer = STEPCAFControl_Writer(XSControl_WorkSession(), False)
    writer.SetColorMode(True)
    writer.SetNameMode(True)
    for key, val in (("write.step.schema", "AP214IS"), ("xstep.cascade.unit", "MM"), ("write.step.unit", "MM")):
        Interface_Static.SetCVal_s(key, val)
    writer.Transfer(doc, STEPControl_StepModelType.STEPControl_AsIs)
    if writer.Write(str(path)) != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise RuntimeError(f"OpenCASCADE could not write {path}")


def export_hierarchical_step(root_name: str, groups: dict, output_step_path: str | Path, mates: list[dict] | None = None, *,
                             sidecar_dir: str | Path | None = None, verify: bool = True) -> dict:
    """Write a nested, colored STEP AP214 assembly, read it back, and write mates_and_joints.json and ASSEMBLY_TREE.md.

    groups  nested dicts of subassemblies; each innermost value is a list of (name, shape or Workplane, (r, g, b), metadata).
            Shapes are in assembly coordinates. Names must be unique in the whole tree, because mates refer to them.
    mates   [{"type", "parts": [a, b], ...}], types and required fields in MATE_FIELDS; any other key is kept as given
    sidecar_dir  folder for the two extra files, default next to the STEP file

    Raises if the input is malformed or if the file on disk does not match the input.
    """
    t0 = time.perf_counter()
    parts = _collect(root_name, groups)
    checked = _check_mates(list(mates or ()), parts)                # bad mates fail before the slow export

    def build(name: str, tree) -> cq.Assembly:
        node = cq.Assembly(name=name)
        if isinstance(tree, dict):
            for k, v in tree.items():
                node.add(build(k, v), name=k)
        else:
            for leaf in tree:
                node.add(parts[leaf[0]]["shape"], name=leaf[0], color=cq.Color(*parts[leaf[0]]["rgb"]))
        return node

    out = Path(output_step_path)
    side = Path(sidecar_dir) if sidecar_dir else out.parent
    for d in (out.parent, side):
        d.mkdir(parents=True, exist_ok=True)
    _write_step(build(root_name, groups), out)
    t_export = time.perf_counter() - t0

    check = verify_step_tree(out, root_name, groups, parts) if verify else None
    if check and not check["ok"]:
        raise RuntimeError(f"{out.name} does not match the model: " + "; ".join(check["problems"][:10]))

    def tree(t):
        return {k: tree(v) if isinstance(v, dict) else [leaf[0] for leaf in v] for k, v in t.items()}

    def info(p):
        b = p["shape"].BoundingBox()
        return {"path": "/".join((root_name, *p["path"])), "rgb": list(p["rgb"]), "solids": p["solids"], "volume_mm3": round(p["volume"], 3),
                "bbox_mm": [[round(v, 3) for v in (b.xmin, b.ymin, b.zmin)], [round(v, 3) for v in (b.xmax, b.ymax, b.zmax)]], "metadata": p["metadata"]}

    lost = [m["id"] for m in checked if m["geometry"] == "NOT FOUND"]
    fj, fm = side / "mates_and_joints.json", side / "ASSEMBLY_TREE.md"
    fj.write_text(json.dumps({"assembly": root_name, "step_file": out.name, "units": "mm", "tree": {root_name: tree(groups)},
                              "parts": {n: info(p) for n, p in parts.items()}, "mates": checked,
                              "mate_types": sorted({m["type"] for m in checked}), "mates_not_found_in_geometry": lost}, indent=1, default=str), encoding="utf-8")
    fm.write_text(_tree_md(root_name, groups, parts, checked, out.name), encoding="utf-8")
    return {"ok": True, "step": str(out), "mates_json": str(fj), "tree_md": str(fm), "size_mb": round(out.stat().st_size / 1e6, 3),
            "verification": check, "mates": len(checked), "mates_not_found_in_geometry": lost,
            "export_s": round(t_export, 2), "elapsed_s": round(time.perf_counter() - t0, 2)}
