"""Studio-grade offscreen VTK CAD renderer for P300 CoreXY inspection.

Renders CadQuery solids / assemblies or STL files from multiple orthographic
and isometric views with realistic color coding, lighting, and edge outlines
so every mechanical joint, belt path, and clearance can be visually audited.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

import cadquery as cq
import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont


# Palette (RGB 0..1) inspired by Bambu Lab P1P/X1C dark slate + anodized aluminum + matte accent
PALETTE: Dict[str, Tuple[float, float, float]] = {
    "extrusion": (0.20, 0.22, 0.25),       # Dark anodized aluminum 2020
    "extrusion_silver": (0.72, 0.75, 0.79),# Silver anodized aluminum
    "printed_dark": (0.14, 0.16, 0.19),    # Matte charcoal PETG/ASA
    "printed_accent": (0.12, 0.62, 0.56),  # Teal/emerald Bambu-inspired accent
    "printed_light": (0.82, 0.84, 0.86),   # Light cool gray trim/fascia
    "steel": (0.76, 0.78, 0.82),           # Chrome rods, rails, leadscrews
    "rail_block": (0.15, 0.35, 0.22),      # MGN12H dark green/black carriage
    "brass": (0.82, 0.66, 0.25),           # Brass leadscrew nuts, nozzle, heat-set inserts
    "motor": (0.12, 0.12, 0.14),           # NEMA stepper body
    "motor_silver": (0.68, 0.70, 0.73),    # Stepper endbells
    "belt": (0.08, 0.08, 0.09),            # GT2 belt
    "bed_plate": (0.78, 0.80, 0.83),       # Aluminum heated bed
    "pei_sheet": (0.24, 0.21, 0.16),       # Textured golden-dark PEI build plate
    "pcb": (0.09, 0.28, 0.15),             # Control board PCB
    "psu": (0.74, 0.76, 0.78),             # Mean Well aluminum PSU cage
    "copper": (0.80, 0.42, 0.22),          # Ceramic heater / copper heatbreak
    "fan": (0.16, 0.16, 0.18),             # 5015 / 3010 fans
    "red_accent": (0.78, 0.20, 0.20),      # Silicone sock / emergency / tension highlight
}


def shape_to_vtk_polydata(shape: cq.Shape, tolerance: float = 0.25, angular_tolerance: float = 0.3) -> vtk.vtkPolyData:
    """Tessellate a CadQuery Shape into vtkPolyData."""
    verts, triangles = shape.tessellate(tolerance, angular_tolerance)
    points = vtk.vtkPoints()
    for v in verts:
        points.InsertNextPoint(v.x, v.y, v.z)

    cells = vtk.vtkCellArray()
    for tri in triangles:
        cells.InsertNextCell(3)
        cells.InsertCellPoint(tri[0])
        cells.InsertCellPoint(tri[1])
        cells.InsertCellPoint(tri[2])

    poly = vtk.vtkPolyData()
    poly.SetPoints(points)
    poly.SetPolys(cells)

    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(poly)
    normals.SetFeatureAngle(35.0)
    normals.SplittingOn()
    normals.ConsistencyOn()
    normals.Update()
    return normals.GetOutput()


def stl_to_vtk_polydata(stl_path: str | Path) -> vtk.vtkPolyData:
    reader = vtk.vtkSTLReader()
    reader.SetFileName(str(stl_path))
    reader.Update()
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(reader.GetOutput())
    normals.SetFeatureAngle(35.0)
    normals.SplittingOn()
    normals.Update()
    return normals.GetOutput()


def _make_actor(poly: vtk.vtkPolyData, color: Tuple[float, float, float], opacity: float = 1.0, show_edges: bool = False) -> vtk.vtkActor:
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(poly)
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    prop = actor.GetProperty()
    prop.SetColor(*color)
    prop.SetOpacity(opacity)
    prop.SetAmbient(0.22)
    prop.SetDiffuse(0.72)
    prop.SetSpecular(0.28)
    prop.SetSpecularPower(32.0)
    if show_edges:
        prop.EdgeVisibilityOn()
        prop.SetEdgeColor(0.08, 0.08, 0.10)
        prop.SetLineWidth(0.6)
    return actor


def _edge_actor(poly: vtk.vtkPolyData, color: Tuple[float, float, float], width: float) -> vtk.vtkActor:
    """CAD-style outline of every BREP face; dark parts get lighter lines so they stay readable."""
    fe = vtk.vtkFeatureEdges()
    fe.SetInputData(poly)
    fe.BoundaryEdgesOn()
    fe.FeatureEdgesOff()
    fe.ManifoldEdgesOff()
    fe.NonManifoldEdgesOff()
    fe.ColoringOff()
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(fe.GetOutputPort())
    mapper.SetResolveCoincidentTopologyToPolygonOffset()
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    dark = sum(color) / 3 < 0.3
    prop = actor.GetProperty()
    prop.SetColor(*[min(1.0, c + 0.17) if dark else c * 0.5 for c in color])
    prop.SetLineWidth(width)
    prop.LightingOff()
    return actor


def _fit_camera(renderer: vtk.vtkRenderer, corners: np.ndarray, cam_dir: np.ndarray, aspect: float, margin: float) -> None:
    """Frame the given points tightly for the current view direction (parallel or perspective)."""
    cam = renderer.GetActiveCamera()
    up0 = np.array(cam.GetViewUp(), dtype=float)
    right = np.cross(up0, cam_dir)
    right /= np.linalg.norm(right)
    up = np.cross(cam_dir, right)
    r, u, d = corners @ right, corners @ up, corners @ cam_dir
    half = 1.0 - margin
    if cam.GetParallelProjection():
        cr, cu = (r.max() + r.min()) / 2, (u.max() + u.min()) / 2
        cam.SetParallelScale(max((u.max() - u.min()) / 2, (r.max() - r.min()) / 2 / aspect) / half)
        depth = d.max() + 500.0
    else:
        tv = np.tan(np.radians(cam.GetViewAngle() / 2)) * half
        th = tv * aspect
        # each point p must satisfy |r - cr| <= th * (depth - d); solve the two pairs of planes exactly
        depth = max(((r + th * d).max() - (r - th * d).min()) / (2 * th), ((u + tv * d).max() - (u - tv * d).min()) / (2 * tv))
        cr = ((r + th * d).max() + (r - th * d).min()) / 2
        cu = ((u + tv * d).max() + (u - tv * d).min()) / 2
    pos = right * cr + up * cu + cam_dir * depth
    cam.SetPosition(*pos)
    cam.SetFocalPoint(*(pos - cam_dir * (depth - (d.max() + d.min()) / 2)))
    cam.SetViewUp(*up)
    renderer.ResetCameraClippingRange()


def render_parts(
    parts: Sequence[Tuple[Union[cq.Shape, cq.Workplane, vtk.vtkPolyData], Tuple[float, float, float], float]],
    output_path: str | Path,
    camera_dir: Tuple[float, float, float] = (1.15, -1.35, 0.85),
    up_vec: Tuple[float, float, float] = (0.0, 0.0, 1.0),
    resolution: Tuple[int, int] = (1280, 960),
    title: Optional[str] = None,
    parallel_projection: bool = False,
    tess_tol: float = 0.25,
    show_axes: bool = True,
    fit_margin: Optional[float] = None,
    edge_width: float = 0.0,
    supersample: int = 1,
    head_light: float = 0.0,
    project: Optional[Dict[str, Tuple[float, float, float]]] = None,
) -> Path:
    """Render a list of (shape / workplane / vtkPolyData, rgb_color, opacity) to a PNG file.

    fit_margin   frame the visible parts tightly, leaving this fraction of the half-frame free
    edge_width   draw BREP face outlines with this line width (0 = off)
    supersample  render at N times the resolution and downsample
    head_light   intensity of an extra light at the camera, for faces the key light misses
    project      {key: (x, y, z)}; every value is replaced in place by its (px, py) in the image
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    renderer = vtk.vtkRenderer()
    renderer.SetBackground(0.95, 0.96, 0.97)
    renderer.SetBackground2(0.86, 0.89, 0.92)
    renderer.GradientBackgroundOn()

    # 3-point studio lighting
    for pos, intensity, color in [
        ((1500, -1500, 2000), 0.85, (1.0, 0.99, 0.97)),
        ((-1500, -800, 1000), 0.45, (0.92, 0.96, 1.0)),
        ((400, 1800, 900), 0.35, (0.95, 0.97, 1.0)),
    ]:
        light = vtk.vtkLight()
        light.SetPosition(*pos)
        light.SetIntensity(intensity)
        light.SetColor(*color)
        renderer.AddLight(light)

    if head_light > 0:
        light = vtk.vtkLight()
        light.SetLightTypeToHeadlight()
        light.SetIntensity(head_light)
        renderer.AddLight(light)

    corners = []
    bounds = [1e9, -1e9, 1e9, -1e9, 1e9, -1e9]
    for item, color, opacity in parts:
        shape = item.val() if isinstance(item, cq.Workplane) else item
        poly = shape if isinstance(shape, vtk.vtkPolyData) else shape_to_vtk_polydata(shape, tolerance=tess_tol)
        b = poly.GetBounds()
        if b[1] >= b[0]:
            bounds[0] = min(bounds[0], b[0])
            bounds[1] = max(bounds[1], b[1])
            bounds[2] = min(bounds[2], b[2])
            bounds[3] = max(bounds[3], b[3])
            bounds[4] = min(bounds[4], b[4])
            bounds[5] = max(bounds[5], b[5])
            corners += [(x, y, z) for x in b[0:2] for y in b[2:4] for z in b[4:6]]
        renderer.AddActor(_make_actor(poly, color, opacity=opacity))
        if edge_width > 0 and opacity > 0.5:
            renderer.AddActor(_edge_actor(poly, color, edge_width * supersample))

    cx = 0.5 * (bounds[0] + bounds[1])
    cy = 0.5 * (bounds[2] + bounds[3])
    cz = 0.5 * (bounds[4] + bounds[5])
    diag = float(np.linalg.norm([bounds[1] - bounds[0], bounds[3] - bounds[2], bounds[5] - bounds[4]]))
    if diag < 1.0:
        diag = 100.0

    cam_dir = np.array(camera_dir, dtype=float)
    cam_dir /= np.linalg.norm(cam_dir)
    dist = diag * 1.45

    camera = renderer.GetActiveCamera()
    camera.SetFocalPoint(cx, cy, cz)
    camera.SetPosition(cx + cam_dir[0] * dist, cy + cam_dir[1] * dist, cz + cam_dir[2] * dist)
    camera.SetViewUp(*up_vec)
    if parallel_projection:
        camera.ParallelProjectionOn()
        camera.SetParallelScale(diag * 0.42)
    else:
        camera.SetViewAngle(32.0)
    renderer.ResetCameraClippingRange()
    if fit_margin is not None:
        _fit_camera(renderer, np.array(corners), cam_dir, resolution[0] / resolution[1], fit_margin)

    if show_axes:
        axes = vtk.vtkAxesActor()
        axes.SetTotalLength(diag * 0.12, diag * 0.12, diag * 0.12)
        axes.SetPosition(bounds[0] - diag * 0.05, bounds[2] - diag * 0.05, bounds[4])
        axes.AxisLabelsOff()
        renderer.AddActor(axes)

    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetSize(resolution[0] * supersample, resolution[1] * supersample)
    win.SetMultiSamples(4)
    win.AddRenderer(renderer)
    win.Render()

    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.SetInputBufferTypeToRGB()
    w2i.ReadFrontBufferOff()
    w2i.Update()

    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(output_path))
    writer.SetInputConnection(w2i.GetOutputPort())
    writer.Write()
    if supersample > 1:
        Image.open(output_path).convert("RGB").resize(resolution, Image.LANCZOS).save(output_path)
    if project:
        for key, (x, y, z) in list(project.items()):
            renderer.SetWorldPoint(x, y, z, 1.0)
            renderer.WorldToDisplay()
            px, py, _ = renderer.GetDisplayPoint()
            project[key] = (px / supersample, resolution[1] - py / supersample)

    if title:
        img = Image.open(output_path)
        draw = ImageDraw.Draw(img)
        dims_text = (
            f"{title}  |  BBox: {bounds[1]-bounds[0]:.1f} x "
            f"{bounds[3]-bounds[2]:.1f} x {bounds[5]-bounds[4]:.1f} mm"
        )
        draw.rectangle([(12, 12), (min(resolution[0] - 12, 18 + len(dims_text) * 8), 44)], fill=(24, 28, 34))
        draw.text((20, 21), dims_text, fill=(240, 244, 248))
        img.save(output_path)

    return output_path


def make_contact_sheet(image_paths: Sequence[Path], output_path: Path, cols: int = 2) -> Path:
    """Combine multiple rendered views into a clean 2x2 or 2x3 inspection contact sheet."""
    imgs = [Image.open(p) for p in image_paths if Path(p).exists()]
    if not imgs:
        raise ValueError("No images to tile")
    w, h = imgs[0].size
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), (242, 245, 248))
    for idx, im in enumerate(imgs):
        r, c = divmod(idx, cols)
        sheet.paste(im.resize((w, h)), (c * w, r * h))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path)
    return output_path
