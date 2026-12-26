import math
import re

import numpy as np
import pytest
import trimesh

from p300_studio import geometry as geo
from p300_studio.gcode_engine import GCodeAnalyzer
from p300_studio.sample_models import calibration_cube, hollow_cylinder
from p300_studio.slicer import (BOTTOM, BRIM, INNER, OUTER, SKIRT, SOLID, SPARSE, TOP, Slicer,
                                SlicingError, gyroid_paths, layer_planes, load_mesh,
                                rectilinear_paths, slice_mesh)

SQUARE = [np.array([[0, 0], [100, 0], [100, 100], [0, 100]], float)]


def roles(layer):
    return {p.role for p in layer.paths}


def shift(x, y, z):
    return trimesh.transformations.translation_matrix((x, y, z))


# ------------------------------------------------------------------ contours

def test_layer_planes():
    assert len(layer_planes(20.0, 0.2, 0.2)) == 100
    planes = layer_planes(10.0, 0.3, 0.2)
    assert planes[0] == (0.3, 0.3)
    assert planes[1] == (pytest.approx(0.5), 0.2)
    assert abs(planes[-1][0] - 10.0) <= 0.1 + 1e-9


def test_cube_contours(cube):
    assert len(cube.layers) == 100
    for layer in cube.layers:
        assert len(layer.region) == 1
        assert geo.region_area(layer.region) == pytest.approx(400, abs=1e-3)
    assert cube.layers[-1].z == pytest.approx(20)


def test_ring_contours_have_one_hole(ring):
    assert len(ring.layers) == 75
    for layer in ring.layers:
        areas = sorted(geo.loop_area(loop) for loop in layer.region)
        assert len(areas) == 2 and areas[0] < 0 < areas[1]
        assert sum(areas) == pytest.approx(hollow_cylinder().volume / 15, rel=2e-3)


def test_planes_through_vertices_are_not_degenerate():
    mesh = trimesh.creation.icosphere(3, 10)
    heights = sorted(set(np.round(mesh.vertices[:, 2], 9)))[1:-1]
    # The area is continuous in z, so it must match planes just beside the vertices
    exact, below, above = (slice_mesh(mesh, [float(h) + d for h in heights])
                           for d in (0.0, -1e-3, 1e-3))
    assert exact[1] == 0
    for region, lower, upper in zip(exact[0], below[0], above[0]):
        assert len(region) == 1
        assert geo.region_area(region) == pytest.approx(
            (geo.region_area(lower) + geo.region_area(upper)) / 2, abs=0.02)


def test_nested_islands():
    """A cylinder standing inside a ring: an island within a hole."""
    mesh = trimesh.util.concatenate([hollow_cylinder(40, 30, 4),
                                     trimesh.creation.cylinder(8, 4)])
    result = Slicer().slice(mesh)
    islands = geo.split_islands(result.layers[5].region)
    assert sorted(len(i) for i in islands) == [1, 2]
    assert result.analysis.ok


def test_overlapping_bodies_are_merged():
    mesh = trimesh.util.concatenate([trimesh.creation.box((10, 10, 4)),
                                     trimesh.creation.box((10, 10, 4), shift(5, 5, 0))])
    region = Slicer().slice(mesh).layers[3].region
    assert len(region) == 1
    assert geo.region_area(region) == pytest.approx(175, abs=1e-3)


# ------------------------------------------------------------------ toolpaths

def test_wall_positions(cube):
    """Wall centre lines sit 0.5, 1.5 and 2.5 line widths below the surface."""
    layer = cube.layers[50]
    sizes = [np.ptp(p.points, axis=0)[0] for p in layer.paths if p.role in (OUTER, INNER)]
    assert sorted(sizes, reverse=True) == pytest.approx([20 - 0.45, 20 - 1.35, 20 - 2.25], abs=1e-3)
    assert [p.role for p in layer.paths[:3]] == [INNER, INNER, OUTER]


def test_ring_has_walls_on_both_sides(ring):
    layer = ring.layers[30]
    assert sum(p.role == OUTER for p in layer.paths) == 2
    assert sum(p.role == INNER for p in layer.paths) == 4


def test_solid_shells_and_sparse_core(cube, config):
    s = config.slicing
    for layer in cube.layers:
        shell = layer.index < s.bottom_layers or layer.index >= 100 - s.top_layers
        assert (SPARSE in roles(layer)) != shell
        assert bool(roles(layer) & {SOLID, TOP, BOTTOM}) == shell
    assert BOTTOM in roles(cube.layers[0]) and TOP in roles(cube.layers[-1])


def test_step_gets_a_top_skin():
    """The tread of a two-step block is closed although material continues beside it."""
    mesh = trimesh.util.concatenate([trimesh.creation.box((40, 20, 10)),
                                     trimesh.creation.box((20, 20, 20), shift(10, 0, 5))])
    result = Slicer().slice(mesh)
    tread = result.layers[49]  # last layer below z = 10
    assert TOP in roles(tread) and SPARSE in roles(tread)
    assert SPARSE in roles(result.layers[30]) and TOP not in roles(result.layers[30])


@pytest.mark.parametrize("mesh", [calibration_cube(), hollow_cylinder(),
                                  trimesh.creation.icosphere(4, 12)])
def test_solid_print_conserves_volume(mesh, config):
    """At 100 % infill the plastic equals the model volume, plus the wall/infill overlap."""
    config.slicing.infill_density = 1.0
    result = Slicer(config).slice(mesh)
    deposited = sum(p.length() * layer.height * 0.45 for layer in result.layers
                    for p in layer.paths if p.role != SKIRT)
    assert deposited == pytest.approx(mesh.volume, rel=0.02)


@pytest.mark.parametrize("pattern", ["rectilinear", "grid", "gyroid"])
def test_paths_stay_inside_the_model(pattern, config):
    config.slicing.infill_pattern = pattern
    result = Slicer(config).slice(hollow_cylinder(40, 12, 3))
    for layer in result.layers:
        allowed = geo.offset(layer.region, 0.01)
        for path in layer.paths:
            if path.role != SKIRT:
                assert geo.points_inside(allowed, path.points).all()
    assert any(p.role == SPARSE for p in result.layers[7].paths)


@pytest.mark.parametrize("density", [0.1, 0.15, 0.3, 0.5])
def test_gyroid_density(density):
    lengths = [sum(geo.polyline_length(p) for p in gyroid_paths(SQUARE, z, density, 0.45))
               for z in np.arange(0, 12, 0.13)]
    assert np.mean(lengths) * 0.45 / 1e4 == pytest.approx(density, rel=0.03)


@pytest.mark.parametrize("z", [0.0, 0.7, 1.9, 3.3, 5.1])
def test_gyroid_lines_lie_on_the_surface(z):
    density, width = 0.2, 0.45
    k = 2 * math.pi / (math.pi / 4 * 3.0919 * width / density)
    paths = gyroid_paths(SQUARE, z, density, width)
    assert len(paths) > 20
    for path in paths:
        x, y = path[1:-1].T * k
        value = np.sin(x) * np.cos(y) + np.sin(y) * math.cos(z * k) + math.sin(z * k) * np.cos(x)
        assert np.abs(value).max(initial=0) < 1e-6


@pytest.mark.parametrize("angle", [0.0, math.pi / 4, 3 * math.pi / 4])
def test_rectilinear_density_and_monotonic_order(angle):
    normal = np.array([-math.sin(angle), math.cos(angle)])
    heights, length = [], 0.0
    for path in rectilinear_paths(SQUARE, angle, 0.45):
        for a, b in zip(path[::2], path[1::2]):
            assert a @ normal == pytest.approx(b @ normal, abs=1e-6)
            heights.append(a @ normal)
            length += np.hypot(*(b - a))
    assert np.all(np.diff(heights) > 0)  # every line is printed next to the previous one
    assert length * 0.45 == pytest.approx(1e4, rel=0.01)


def test_monotonic_around_a_hole():
    region = [SQUARE[0], np.array([[40, 40], [40, 60], [60, 60], [60, 40]], float)]
    last_seen = {20: -1.0, 80: -1.0}
    for path in rectilinear_paths(region, 0.0, 1.0):
        for a, b in zip(path[::2], path[1::2]):
            low, high = sorted((a[0], b[0]))
            for x in last_seen:
                if low <= x <= high:
                    assert a[1] > last_seen[x]
                    last_seen[x] = a[1]
            assert not (low < 50 < high and 40 < a[1] < 60)


# ------------------------------------------------------------------ G-code

def test_extrusion_amounts_follow_the_formula(cube):
    """Each E equals h * w * L / filament area, within the 5 decimals of the file."""
    x = y = None
    height = total_e = total_expected = 0.0
    checked = 0
    area = math.pi * 0.875 ** 2
    for line in cube.gcode.splitlines():
        if line.startswith(";HEIGHT:"):
            height = float(line[8:])
        match = re.match(r"G[01] X([\d.]+) Y([\d.]+)(?: E([\d.]+))?", line)
        if match:
            nx, ny = float(match[1]), float(match[2])
            if match[3]:
                expected = height * 0.45 * math.hypot(nx - x, ny - y) / area
                assert float(match[3]) == pytest.approx(expected, abs=1.1e-5)
                total_e += float(match[3])
                total_expected += expected
                checked += 1
            x, y = nx, ny
    assert checked > 5000
    assert total_e == pytest.approx(total_expected, abs=1e-3)  # rounding does not accumulate


def test_extrusion_multiplier_scales_e(config):
    base = Slicer(config).slice(calibration_cube(10))
    config.slicing.extrusion_multiplier = 0.9
    less = Slicer(config).slice(calibration_cube(10))
    purge = 24.0 * math.pi * 0.875 ** 2  # not affected
    end = -2.8 * math.pi * 0.875 ** 2  # final retractions
    assert (less.analysis.extruded_volume - purge - end) == pytest.approx(
        0.9 * (base.analysis.extruded_volume - purge - end), rel=1e-4)


def test_gcode_structure(cube):
    lines = cube.gcode.splitlines()
    assert lines.index("PRINT_START BED=60 EXTRUDER=220") < lines.index("M83")
    assert lines[-1] == "PRINT_END"
    assert lines.count(";LAYER_CHANGE") == 100
    assert "@" not in cube.gcode
    retracts = sum(line.startswith("G1 E-0.8") for line in lines)
    primes = sum(line.startswith("G1 E0.8") for line in lines)
    assert retracts == primes + 1 > 50  # the job ends retracted
    assert [int(line[6:]) for line in lines if line.startswith("M106 S")] == [85, 170, 255]


def test_first_layer_is_slow(cube):
    first = [m for m in cube.analysis.moves if m.layer == 0 and m.de > 0 and m.kinematic
             and m.role != "Purge"]
    assert first and max(m.feedrate for m in first) <= 40 + 1e-9


def test_minimum_layer_time(cube):
    assert min(layer.time for layer in cube.analysis.layers) >= 6.0


def test_print_is_centred_and_in_bounds(cube):
    outer = [m for m in cube.analysis.moves if m.role == OUTER]
    for axis in (0, 1):
        values = [m.end[axis] for m in outer]
        assert (min(values), max(values)) == pytest.approx((140.225, 159.775), abs=1e-3)
    assert cube.analysis.ok and not cube.analysis.issues


def test_reprap_flavour_is_plain_gcode(config):
    config.slicing.gcode_flavor = "reprap"
    result = Slicer(config).slice(calibration_cube(10))
    code = [line for line in result.gcode.splitlines() if line and not line.startswith(";")]
    assert all(re.match(r"[GM]\d", line) for line in code)
    assert result.analysis.ok


def test_brim_is_attached_to_the_part(config):
    config.slicing.adhesion = "brim"
    layer = Slicer(config).slice(calibration_cube(10)).layers[0]
    sizes = sorted(np.ptp(p.points, axis=0)[0] for p in layer.paths if p.role == BRIM)
    assert len(sizes) == round(5 / 0.45)
    assert sizes[0] == pytest.approx(10.45, abs=1e-3)


def test_first_layer_height(config):
    config.slicing.first_layer_height = 0.28
    result = Slicer(config).slice(calibration_cube(10))
    assert result.layers[0].height == 0.28
    assert result.layers[1].z == pytest.approx(0.48)


# ------------------------------------------------------------------ input handling

@pytest.mark.parametrize("file_type", ["stl_ascii", "stl"])
def test_stl_files(tmp_path, file_type):
    path = tmp_path / "part.stl"
    data = calibration_cube(10).export(file_type=file_type)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    result = Slicer().slice_file(path)
    assert len(result.layers) == 50
    saved = result.save(tmp_path / "out" / "part.gcode")
    again = GCodeAnalyzer().analyze_file(saved)
    assert again.filament_mm == pytest.approx(result.analysis.filament_mm)


def test_unusable_models_are_refused(tmp_path):
    with pytest.raises(SlicingError, match="build volume"):
        Slicer().slice(trimesh.creation.box((301, 10, 10)))
    with pytest.raises(SlicingError, match="outside the bed"):
        Slicer().slice(calibration_cube(), center=(5, 150))
    with pytest.raises(SlicingError, match="narrower"):
        Slicer().slice(trimesh.creation.box((20, 0.3, 5)))
    (tmp_path / "bad.stl").write_bytes(b"not a mesh")
    with pytest.raises(SlicingError):
        load_mesh(tmp_path / "bad.stl")


def test_full_bed_part_fits():
    result = Slicer().slice(trimesh.creation.box((300, 300, 0.6)))
    assert result.analysis.ok
    assert any("Skirt" in w for w in result.warnings)
    assert any("purge line" in w for w in result.warnings)


def test_mesh_with_holes_is_closed():
    keep = np.ones(12, bool)
    keep[[0, 3, 7]] = False
    mesh = calibration_cube()
    mesh.update_faces(keep)
    result = Slicer().slice(mesh)
    assert any("watertight" in w for w in result.warnings)
    assert geo.region_area(result.layers[50].region) > 200


def test_wrong_normals_are_repaired():
    faces = np.array(calibration_cube().faces)
    faces[::3] = faces[::3][:, ::-1]
    twisted = trimesh.Trimesh(calibration_cube().vertices, faces, process=False)
    inverted = calibration_cube()
    inverted.invert()
    for mesh in (twisted, inverted):
        region = Slicer().slice(mesh).layers[50].region
        assert geo.region_area(region) == pytest.approx(400, abs=1e-3)


def test_overhangs_are_reported():
    table = trimesh.util.concatenate([trimesh.creation.box((5, 5, 12)),
                                      trimesh.creation.box((30, 30, 2), shift(0, 0, 7))])
    assert any("overhang" in w for w in Slicer().slice(table).warnings)
