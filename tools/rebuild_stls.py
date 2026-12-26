"""Rebuild every printed part from Python and compare it with the STL files in this repository.

    python tools/rebuild_stls.py             74 parts, a few minutes. Exit code 1 if one differs
    python tools/rebuild_stls.py --render    also draw four of the rebuilt parts, as they lie on the print bed

The parts are built in an empty temporary folder. The script also fails if a CAD module that defines parts reads a STEP,
STL, DXF, BREP or 3MF file. The assembly and verify scripts do read files: the ones this project exported itself.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAD = {"p300-corexy": ROOT / "p300-corexy" / "cad", "p180-mini": ROOT / "p180-mini" / "cad"}
PART_MODULES = {"p300-corexy": ("params", "hw_lib", "frame", "z_stage", "xy_gantry", "toolhead", "jigs"),
                "p180-mini": ("params", "p180_hw", "frame_base", "y_bed", "xz_arm", "toolhead")}
READS_GEOMETRY = re.compile(r"importers|importStep|importDXF|importBrep|importBin|STLReader|STEPControl_Reader|STEPCAFControl_Reader|trimesh\.load(?!\(path\))")
SHOW = (("toolhead_backplate", (0.9, -1.4, 0.75)), ("toolhead_extruder_body", (-1.0, -1.2, 0.9)),
        ("bed_yoke_cap", (1.0, -1.3, 0.9)), ("front_tensioner_block", (1.0, -1.3, 1.0)))


def build(printer: str, out: str) -> None:
    sys.path[:0] = [str(CAD[printer]), str(ROOT)]
    folder = Path(out)
    if printer == "p180-mini":
        import assembly as A
        A.EXPORTS = folder.parent
        A.export_stls()
        return
    import export_xy_toolhead as X
    import frame as F
    import jigs
    import toolhead as T
    import xy_gantry as G
    import z_stage as Z
    F.STL_DIR = X.STL = folder
    F.export_stls(F.frame_printables())
    F.export_stls(Z.z_stage_printables())
    X.export_stls(G.build_xy_gantry())
    X.export_stls(T.build_toolhead())
    jigs.export(folder)


def compare(printer: str, folder: Path) -> int:
    import trimesh
    kept = {f.stem: f for f in (CAD[printer] / "exports" / "stl").glob("*.stl")}
    new = {f.stem: f for f in folder.glob("*.stl")}
    bad = sorted(set(kept) ^ set(new))
    worst = 0.0
    for name in sorted(set(kept) & set(new)):
        a, b = trimesh.load(kept[name]), trimesh.load(new[name])
        dv = abs(a.volume - b.volume) / a.volume
        worst = max(worst, dv)
        if dv > 1e-4 or abs(a.extents - b.extents).max() > 0.01 or not b.is_watertight:
            bad.append(name)
    print(f"{printer}: {len(new)} parts built from Python, {len(kept)} STL files in the repository, "
          f"largest volume difference {worst:.6%}, {len(bad)} mismatches{': ' + ', '.join(bad) if bad else ''}")
    return len(bad)


def scan() -> int:
    hits = []
    for printer, names in PART_MODULES.items():
        for n in names:
            for i, line in enumerate((CAD[printer] / f"{n}.py").read_text(encoding="utf-8").splitlines(), 1):
                if READS_GEOMETRY.search(line):
                    hits.append(f"{printer}/cad/{n}.py:{i}: {line.strip()}")
    print(f"Part modules that read a geometry file: {len(hits)}", *hits, sep="\n  " if hits else "")
    return len(hits)


def render(folder: Path) -> None:
    sys.path.insert(0, str(CAD["p300-corexy"]))
    from PIL import Image
    from render_utils import PALETTE, render_parts, stl_to_vtk_polydata
    tiles = []
    for name, view in SHOW:
        png = folder / f"{name}.png"
        render_parts([(stl_to_vtk_polydata(folder / f"{name}.stl"), PALETTE["printed_accent"], 1.0)], png, camera_dir=view,
                     resolution=(900, 750), show_axes=False, fit_margin=0.14, supersample=2, head_light=0.35)
        tiles.append(Image.open(png).convert("RGB"))
    sheet = Image.new("RGB", (1800, 1500))
    for i, im in enumerate(tiles):
        sheet.paste(im, (i % 2 * 900, i // 2 * 750))
    out = ROOT / "docs" / "media" / "printed-parts-from-python.webp"
    sheet.save(out, quality=90, method=6)
    print(out.relative_to(ROOT).as_posix())


def main() -> int:
    bad = scan()
    with tempfile.TemporaryDirectory() as tmp:
        for printer in CAD:
            folder = Path(tmp) / printer / "stl"
            folder.mkdir(parents=True)
            subprocess.run([sys.executable, __file__, "--build", printer, str(folder)], check=True, stdout=subprocess.DEVNULL)
            bad += compare(printer, folder)
        if "--render" in sys.argv:
            render(Path(tmp) / "p300-corexy" / "stl")
    print("FAIL" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--build" in sys.argv:
        build(*sys.argv[2:4])
    else:
        sys.exit(main())
