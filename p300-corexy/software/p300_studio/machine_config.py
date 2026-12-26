"""P300 CoreXY machine + slicing configuration (dataclasses with YAML load/save)."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml

INFILL_PATTERNS = ("rectilinear", "grid", "gyroid")
ADHESION_TYPES = ("skirt", "brim", "none")
GCODE_FLAVORS = ("klipper", "reprap")


class ConfigError(ValueError):
    """Raised for unknown keys or physically meaningless values."""


@dataclass
class MachineConfig:
    """Hardware description. Must agree with firmware/printer.cfg (tests check this)."""

    name: str = "P300 CoreXY"

    # Build volume (mm)
    bed_x: float = 300.0
    bed_y: float = 300.0
    bed_z: float = 300.0

    # Tool
    nozzle_diameter: float = 0.4
    filament_diameter: float = 1.75

    # CoreXY drive: A = dX + dY, B = dX - dY
    belt_pitch: float = 2.0
    pulley_teeth: int = 20
    motor_full_steps: int = 200
    microsteps: int = 16

    # Z drive: 3 leadscrews synchronised by one closed belt
    z_lead: float = 2.0  # TR8x2 (single start) travel per screw revolution
    z_gear_ratio: float = 1.0  # motor revolutions per leadscrew revolution

    # Extruder (HGX-Lite, 44:10 and 37:17; must be calibrated on the real machine)
    e_rotation_distance: float = 53.5
    e_gear_ratio: float = 9.576471

    # Motion limits
    max_velocity: float = 300.0
    max_accel: float = 4300.0  # Y resonance with an MZV shaper, analysis/fea_structural.py
    square_corner_velocity: float = 5.0
    max_z_velocity: float = 10.0
    max_z_accel: float = 100.0
    max_e_velocity: float = 60.0
    max_e_accel: float = 5000.0
    e_instant_corner_velocity: float = 1.0

    # Where G28 X / G28 Y leave the toolhead (see _HOME_SENSORLESS in macros.cfg)
    home_x: float = 290.0
    home_y: float = 290.0
    home_z_hop: float = 10.0

    # Thermal and flow limits
    nozzle_temp_max: float = 300.0
    bed_temp_max: float = 100.0  # highest target: 10 C under max_temp in printer.cfg
    min_extrude_temp: float = 170.0
    max_volumetric_flow: float = 24.0  # mm^3/s

    @property
    def xy_rotation_distance(self) -> float:
        return self.belt_pitch * self.pulley_teeth

    @property
    def z_travel_per_motor_rev(self) -> float:
        return self.z_lead / self.z_gear_ratio

    @property
    def xy_steps_per_mm(self) -> float:
        return self.motor_full_steps * self.microsteps / self.xy_rotation_distance

    @property
    def z_steps_per_mm(self) -> float:
        return self.motor_full_steps * self.microsteps / self.z_travel_per_motor_rev

    @property
    def e_steps_per_mm(self) -> float:
        return (self.motor_full_steps * self.microsteps * self.e_gear_ratio
                / self.e_rotation_distance)

    @property
    def filament_area(self) -> float:
        return math.pi * (self.filament_diameter / 2.0) ** 2

    @property
    def junction_deviation(self) -> float:
        """Junction deviation giving square_corner_velocity at 90 deg and max_accel."""
        return self.square_corner_velocity ** 2 * (math.sqrt(2.0) - 1.0) / self.max_accel

    def validate(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if f.name in ("name", "home_x", "home_y", "home_z_hop"):
                continue
            if not math.isfinite(value) or value <= 0:
                raise ConfigError(f"machine.{f.name} must be positive, got {value!r}")
        if not (0 <= self.home_x <= self.bed_x and 0 <= self.home_y <= self.bed_y):
            raise ConfigError("machine.home_x/home_y must lie inside the build area")
        if self.min_extrude_temp >= self.nozzle_temp_max:
            raise ConfigError("machine.min_extrude_temp must be below nozzle_temp_max")


@dataclass
class SliceSettings:
    """Process + filament settings."""

    layer_height: float = 0.2
    first_layer_height: float = 0.2
    line_width: float = 0.45
    wall_count: int = 3
    top_layers: int = 4
    bottom_layers: int = 4
    infill_density: float = 0.15  # 0..1
    infill_pattern: str = "gyroid"
    infill_overlap: float = 0.15  # fraction of line width
    extrusion_multiplier: float = 1.0

    # Speeds (mm/s)
    outer_wall_speed: float = 120.0
    inner_wall_speed: float = 200.0
    solid_infill_speed: float = 180.0
    top_surface_speed: float = 120.0
    sparse_infill_speed: float = 220.0
    first_layer_speed: float = 40.0
    travel_speed: float = 300.0
    min_print_speed: float = 20.0
    min_layer_time: float = 6.0

    # Accelerations (mm/s^2)
    outer_wall_accel: float = 3000.0
    print_accel: float = 4000.0  # until the input shaper has been measured
    first_layer_accel: float = 1000.0
    travel_accel: float = 4300.0

    # Flow ceiling the slicer plans to; keep below machine.max_volumetric_flow
    max_volumetric_speed: float = 20.0

    # Direct-drive retraction
    retraction_length: float = 0.8
    retraction_speed: float = 45.0
    retraction_min_travel: float = 1.5
    z_hop: float = 0.2

    # Bed adhesion
    adhesion: str = "skirt"
    skirt_loops: int = 2
    skirt_gap: float = 4.0
    brim_width: float = 5.0

    # Filament (PLA defaults)
    nozzle_temp: float = 215.0
    nozzle_temp_first_layer: float = 220.0
    bed_temp: float = 60.0
    fan_speed: float = 1.0
    fan_full_layer: int = 4  # fan ramps linearly from off on layer 1 to full here
    filament_density: float = 1.24  # g/cm^3
    filament_cost_per_kg: float = 20.0

    gcode_flavor: str = "klipper"

    def validate(self, machine: MachineConfig) -> None:
        nozzle = machine.nozzle_diameter
        for name in ("layer_height", "first_layer_height"):
            h = getattr(self, name)
            if not 0.04 <= h <= 0.8 * nozzle + 1e-9:
                raise ConfigError(
                    f"slicing.{name}={h} must be between 0.04 and {0.8 * nozzle:.2f} mm "
                    f"(80% of the {nozzle} mm nozzle)")
        if not nozzle * 0.8 <= self.line_width <= nozzle * 2.0:
            raise ConfigError("slicing.line_width must be 0.8x-2x the nozzle diameter")
        if self.wall_count < 1:
            raise ConfigError("slicing.wall_count must be at least 1")
        if min(self.top_layers, self.bottom_layers, self.skirt_loops) < 0:
            raise ConfigError("slicing layer/loop counts cannot be negative")
        if not 0.0 <= self.infill_density <= 1.0:
            raise ConfigError("slicing.infill_density is a fraction from 0 to 1")
        if not 0.0 <= self.infill_overlap <= 0.5:
            raise ConfigError("slicing.infill_overlap must be 0-0.5")
        for name, allowed in (("infill_pattern", INFILL_PATTERNS),
                              ("adhesion", ADHESION_TYPES),
                              ("gcode_flavor", GCODE_FLAVORS)):
            if getattr(self, name) not in allowed:
                raise ConfigError(f"slicing.{name} must be one of {allowed}")
        for f in fields(self):
            positive = f.name.endswith(("_speed", "_accel")) and f.name != "fan_speed"
            if (positive or f.name == "extrusion_multiplier") and getattr(self, f.name) <= 0:
                raise ConfigError(f"slicing.{f.name} must be positive")
        if not 0.0 <= self.fan_speed <= 1.0:
            raise ConfigError("slicing.fan_speed is a fraction from 0 to 1")
        hottest = max(self.nozzle_temp, self.nozzle_temp_first_layer)
        coldest = min(self.nozzle_temp, self.nozzle_temp_first_layer)
        if hottest > machine.nozzle_temp_max:
            raise ConfigError(f"nozzle temperature {hottest} exceeds {machine.nozzle_temp_max} C")
        if coldest < machine.min_extrude_temp:
            raise ConfigError(f"nozzle temperature {coldest} is below the cold-extrusion limit")
        if not 0 <= self.bed_temp <= machine.bed_temp_max:
            raise ConfigError(f"bed temperature {self.bed_temp} exceeds {machine.bed_temp_max} C")
        if self.max_volumetric_speed > machine.max_volumetric_flow:
            raise ConfigError("slicing.max_volumetric_speed exceeds machine.max_volumetric_flow")


def _build(cls, data: dict[str, Any] | None, section: str):
    data = dict(data or {})
    known = {f.name: f for f in fields(cls)}
    unknown = sorted(set(data) - set(known))
    if unknown:
        raise ConfigError(f"unknown key(s) in '{section}': {', '.join(unknown)}")
    defaults = cls()
    for key, value in data.items():
        kind = type(getattr(defaults, key))
        try:
            if kind is int and float(value) != int(value):
                raise ValueError
            data[key] = kind(value)
        except (TypeError, ValueError):
            raise ConfigError(f"{section}.{key}: expected {kind.__name__}, got {value!r}") from None
    return cls(**data)


@dataclass
class P300Config:
    machine: MachineConfig = field(default_factory=MachineConfig)
    slicing: SliceSettings = field(default_factory=SliceSettings)

    def validate(self) -> "P300Config":
        self.machine.validate()
        self.slicing.validate(self.machine)
        return self

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "P300Config":
        data = data or {}
        if not isinstance(data, dict):
            raise ConfigError("configuration file must contain a mapping")
        unknown = sorted(set(data) - {"machine", "slicing"})
        if unknown:
            raise ConfigError(f"unknown top-level section(s): {', '.join(unknown)}")
        return cls(_build(MachineConfig, data.get("machine"), "machine"),
                   _build(SliceSettings, data.get("slicing"), "slicing")).validate()

    @classmethod
    def load(cls, path: str | Path) -> "P300Config":
        with open(path, encoding="utf-8") as fh:
            return cls.from_dict(yaml.safe_load(fh))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def save(self, path: str | Path) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# P300 CoreXY - p300_studio configuration\n")
            yaml.safe_dump(self.to_dict(), fh, sort_keys=False)
