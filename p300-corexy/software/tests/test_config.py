import math
from pathlib import Path

import pytest

from p300_studio.machine_config import ConfigError, P300Config


def test_derived_values(config):
    m = config.machine
    assert m.xy_rotation_distance == 40
    assert m.xy_steps_per_mm == 80
    assert m.z_steps_per_mm == 1600
    assert m.filament_area == pytest.approx(math.pi * 0.875 ** 2)


def test_yaml_round_trip(tmp_path, config):
    config.machine.z_gear_ratio = 2.0
    config.slicing.infill_pattern = "grid"
    config.save(tmp_path / "p300.yaml")
    loaded = P300Config.load(tmp_path / "p300.yaml")
    assert loaded == config
    assert loaded.machine.z_steps_per_mm == 3200  # 2:1 reduction halves the travel per turn


def test_shipped_yaml_equals_defaults():
    path = Path(__file__).resolve().parents[1] / "p300.yaml"
    assert P300Config.load(path) == P300Config()


@pytest.mark.parametrize("data", [
    {"machine": {"bed_w": 1}},
    {"printer": {}},
    {"machine": {"bed_x": "wide"}},
    {"machine": {"max_accel": 0}},
    {"slicing": {"layer_height": 0.39}},
    {"slicing": {"wall_count": 2.5}},
    {"slicing": {"infill_pattern": "cubic"}},
    {"slicing": {"nozzle_temp": 320}},
    {"slicing": {"bed_temp": 130}},
    {"slicing": {"max_volumetric_speed": 40}},
])
def test_bad_configuration_is_rejected(data):
    with pytest.raises(ConfigError):
        P300Config.from_dict(data)
