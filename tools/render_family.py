"""Both printers in one scene, at the same scale. Writes the images used by the root README.

    python tools/render_family.py

Each machine is built in its own process, because both CAD folders have modules called params, assembly and toolhead.
"""
import importlib.util
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "media" / "p-series-same-scale.webp"
P300, P180 = ROOT / "p300-corexy" / "cad", ROOT / "p180-mini" / "cad"
GAP_MM = 170
VIEW = (0.62, -1.55, 0.55)


def dump(which: str, out: str) -> None:
    """Tessellate one machine and pickle [(points, triangles, rgb), ...]."""
    sys.path[:0] = [str(P300 if which == "p300" else P180), str(ROOT)]
    import assembly as A
    if which == "p300":
        parts = [(w.val(), A.PALETTE[c]) for group in A.build_printer().values() for _name, w, c, _printed in group]
    else:
        import cadquery as cq
        pose = {"x": 0, "y": 0, "z": 0}
        parts = [(p.shape.val().moved(cq.Location(cq.Vector(*A.offset(p, **pose)))), A.PALETTE[p.mat]) for p in A.all_parts()]
    meshes = []
    for shape, rgb in parts:
        points, triangles = shape.tessellate(0.08, 0.2)
        meshes.append(([p.toTuple() for p in points], triangles, rgb))
    Path(out).write_bytes(pickle.dumps(meshes))


def polydata(points, triangles, shift):
    import vtk
    pts, cells = vtk.vtkPoints(), vtk.vtkCellArray()
    for p in points:
        pts.InsertNextPoint(*(a + b for a, b in zip(p, shift)))
    for tri in triangles:
        cells.InsertNextCell(3, tri)
    poly = vtk.vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(cells)
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(poly)
    normals.SetFeatureAngle(35)
    normals.Update()
    return normals.GetOutput()


def bounds(meshes):
    xyz = list(zip(*(p for points, _t, _c in meshes for p in points)))
    return [min(v) for v in xyz], [max(v) for v in xyz]


def main() -> None:
    from PIL import Image
    spec = importlib.util.spec_from_file_location("render_utils", P300 / "render_utils.py")
    ru = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ru)

    with tempfile.TemporaryDirectory() as tmp:
        scene, x = [], 0.0
        for which in ("p300", "p180"):
            f = Path(tmp) / f"{which}.bin"
            subprocess.run([sys.executable, __file__, which, str(f)], check=True)
            meshes = pickle.loads(f.read_bytes())
            lo, hi = bounds(meshes)
            shift = (x - lo[0], -lo[1], -lo[2])         # same floor, same front line
            scene += [(polydata(p, t, shift), rgb, 1.0) for p, t, rgb in meshes]
            x += hi[0] - lo[0] + GAP_MM
        png = Path(tmp) / "family.png"
        # parallel projection: no perspective, so sizes compare one to one
        ru.render_parts(scene, png, camera_dir=VIEW, parallel_projection=True, resolution=(2200, 1300), show_axes=False,
                        fit_margin=0.06, edge_width=0.9, supersample=2, head_light=0.4)
        Image.open(png).convert("RGB").save(OUT, quality=90, method=6)
    print(OUT)


if __name__ == "__main__":
    dump(*sys.argv[1:]) if len(sys.argv) == 3 else main()
