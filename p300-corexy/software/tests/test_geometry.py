import math

import numpy as np
import pytest

from p300_studio import geometry as geo


def square(x, y, size):
    return np.array([[x, y], [x + size, y], [x + size, y + size], [x, y + size]], float)


def boundary_distance(region, points):
    a, b = geo.region_edges(region)
    best = np.full(len(points), np.inf)
    for p, q in zip(a, b):
        e = q - p
        t = np.clip(((points - p) @ e) / (e @ e), 0, 1)
        best = np.minimum(best, np.hypot(*(points - p - t[:, None] * e).T))
    return best


def test_square_offsets_are_exact():
    region = [square(0, 0, 20)]
    assert geo.region_area(geo.offset(region, -1)) == pytest.approx(18 ** 2)
    assert geo.region_area(geo.offset(region, 2)) == pytest.approx(24 ** 2)
    assert geo.offset(region, -10.01) == []


def test_offset_handles_holes_and_splitting():
    ring = [square(0, 0, 20), square(5, 5, 10)[::-1]]
    assert geo.region_area(ring) == pytest.approx(300)
    assert geo.region_area(geo.offset(ring, -1)) == pytest.approx(18 ** 2 - 12 ** 2)
    # Two rooms joined by a 1 mm corridor fall apart when shrunk by 0.6 mm
    dumbbell = geo.union(geo.union([square(0, 0, 10)], [square(20, 0, 10)]),
                         [np.array([[9, 4], [21, 4], [21, 5], [9, 5]], float)])
    assert len(dumbbell) == 1
    assert len(geo.offset(dumbbell, -0.6)) == 2


def test_booleans_on_touching_and_equal_shapes():
    a, b = [square(0, 0, 10)], [square(10, 0, 10)]
    assert geo.region_area(geo.union(a, b)) == pytest.approx(200)
    assert len(geo.union(a, b)) == 1
    assert geo.intersection(a, b) == []
    assert geo.difference(a, [square(0, 0, 10)]) == []


@pytest.mark.parametrize("seed", range(25))
def test_random_polygons_against_point_sampling(seed):
    """Booleans and offsets agree with brute-force membership of random points."""
    rng = np.random.default_rng(seed)
    a = geo.normalize([rng.uniform(0, 20, (rng.integers(5, 30), 2))])
    b = geo.normalize([rng.uniform(0, 20, (rng.integers(5, 30), 2))])
    points = rng.uniform(-3, 23, (1000, 2))
    in_a, in_b = geo.points_inside(a, points), geo.points_inside(b, points)
    da, db = boundary_distance(a, points), boundary_distance(b, points)
    clear = (da > 1e-3) & (db > 1e-3)
    for operation, expected in ((geo.union, in_a | in_b), (geo.intersection, in_a & in_b),
                                (geo.difference, in_a & ~in_b)):
        result = geo.points_inside(operation(a, b), points)
        assert np.array_equal(result[clear], expected[clear]), operation.__name__
    signed = np.where(in_a, -da, da)
    for d in (-0.9, -0.2, 0.3, 1.5):
        result = geo.points_inside(geo.offset(a, d, miter_limit=1.0, arc_tolerance=1e-3), points)
        clear = np.abs(signed - d) > 3e-3
        assert np.array_equal(result[clear], (signed < d)[clear]), d


def test_clip_polyline_keeps_only_the_inside():
    ring = [square(0, 0, 20), square(5, 5, 10)[::-1]]
    pieces = geo.clip_polyline(ring, np.array([[-5.0, 10.0], [8.0, 10.0], [25.0, 10.0]]))
    assert [geo.polyline_length(p) for p in pieces] == pytest.approx([5, 5])
    # Starting exactly on the boundary must not invert the result
    on_edge = geo.clip_polyline([square(0, 0, 20)], np.array([[0.0, 10.0], [30.0, 10.0]]))
    assert [geo.polyline_length(p) for p in on_edge] == pytest.approx([20])


def test_simplify_respects_tolerance():
    t = np.linspace(0, 2 * math.pi, 2000, endpoint=False)
    circle = np.column_stack([np.cos(t), np.sin(t)]) * 20
    reduced = geo.simplify(circle, 0.01)
    assert len(reduced) < 200
    assert boundary_distance([reduced], circle).max() <= 0.01 + 1e-9
