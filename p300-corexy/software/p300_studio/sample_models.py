"""Built-in watertight test models, so the tool chain can be tried without any STL at hand."""

from __future__ import annotations

from pathlib import Path

import trimesh


def calibration_cube(size: float = 20.0) -> trimesh.Trimesh:
    """Plain cube for checking dimensions, squareness and extrusion multiplier."""
    return trimesh.creation.box((size, size, size))


def hollow_cylinder(outer_diameter: float = 30.0, inner_diameter: float = 20.0,
                    height: float = 15.0, sections: int = 128) -> trimesh.Trimesh:
    """Ring with a through hole, for checking roundness and hole handling."""
    return trimesh.creation.annulus(inner_diameter / 2, outer_diameter / 2, height,
                                    sections=sections)


MODELS = {"calibration_cube": calibration_cube, "hollow_cylinder": hollow_cylinder}


def write_samples(directory: str | Path) -> dict[str, Path]:
    """Write every sample as a binary STL and return the file paths."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, build in MODELS.items():
        paths[name] = directory / f"{name}.stl"
        build().export(paths[name])
    return paths
