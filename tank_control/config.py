from dataclasses import dataclass, fields
import json
from pathlib import Path

from .domain import Position, finite_number

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config" / "demo.json"


@dataclass(frozen=True)
class NavigationSettings:
    arrival_distance: float
    heading_tolerance: float
    forward_weight: float
    turn_weight: float


@dataclass(frozen=True)
class DetectionSettings:
    confidence: float
    class_id: int
    class_name: str
    horizontal_fov: float
    initial_width: int
    initial_height: int


@dataclass(frozen=True)
class AimingSettings:
    yaw_deadzone: float
    pitch_deadzone: float
    smoothing: float
    minimum_change: float
    stable_observations: int
    search_command: str
    search_weight: float
    target_height: float
    focal_length: float
    fallback_distance: float
    distance_offset: float
    pitch_offset: float
    yaw_scale: float
    yaw_max_weight: float
    yaw_min_weight: float
    pitch_scale: float
    pitch_max_weight: float
    pitch_min_weight: float
    maximum_retries: int
    retry_pitch_step: float


@dataclass(frozen=True)
class RuntimeConfig:
    terrain_path: Path
    ballistics_path: Path
    model_path: Path
    host: str
    port: int
    start: tuple[int, int]
    route_goal: tuple[int, int]
    maximum_elevation: float
    destination: Position
    firing_targets: dict[int, Position]
    navigation: NavigationSettings
    detection: DetectionSettings
    aiming: AimingSettings


def _parse_settings(settings_type, values):
    if not isinstance(values, dict):
        raise ValueError(f"{settings_type.__name__} must be an object")
    expected_fields = {field.name for field in fields(settings_type)}
    provided_fields = set(values)
    missing = expected_fields - provided_fields
    unknown = provided_fields - expected_fields
    if missing or unknown:
        raise ValueError(f"{settings_type.__name__}: missing {missing}, unknown {unknown}")
    return settings_type(**values)


def _integer(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _grid_position(value, name):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{name} must be [x, z]")
    for coordinate in value:
        if isinstance(coordinate, bool) or not isinstance(coordinate, int):
            raise ValueError(f"{name} coordinates must be integers")
    return tuple(value)


def _validate_settings(navigation, detection, aiming):
    for group in (navigation, detection, aiming):
        for field in fields(group):
            value = getattr(group, field.name)
            if field.name not in {"class_name", "search_command"}:
                finite_number(value, field.name)
    for name in ("initial_width", "initial_height"):
        _integer(getattr(detection, name), name, 1)
    _integer(detection.class_id, "class_id")
    _integer(aiming.stable_observations, "stable_observations", 1)
    _integer(aiming.maximum_retries, "maximum_retries")
    if not 0 <= aiming.smoothing < 1 or not 0 <= detection.confidence <= 1:
        raise ValueError("Invalid smoothing or confidence")
    if (
        aiming.search_command not in {"Q", "E"}
        or not isinstance(detection.class_name, str)
        or not detection.class_name
    ):
        raise ValueError("Invalid search command or class name")
    positive = (
        navigation.arrival_distance,
        navigation.heading_tolerance,
        detection.horizontal_fov,
        aiming.yaw_deadzone,
        aiming.pitch_deadzone,
        aiming.target_height,
        aiming.focal_length,
        aiming.fallback_distance,
        aiming.yaw_scale,
        aiming.pitch_scale,
    )
    if any(value <= 0 for value in positive) or detection.horizontal_fov >= 180:
        raise ValueError("Distances, scales, deadzones and field of view must be positive")
    weights = (
        navigation.forward_weight,
        navigation.turn_weight,
        aiming.search_weight,
        aiming.yaw_min_weight,
        aiming.yaw_max_weight,
        aiming.pitch_min_weight,
        aiming.pitch_max_weight,
    )
    if any(not 0 <= value <= 1 for value in weights):
        raise ValueError("Command weights must lie between 0 and 1")
    if (
        aiming.yaw_min_weight > aiming.yaw_max_weight
        or aiming.pitch_min_weight > aiming.pitch_max_weight
    ):
        raise ValueError("Minimum command weight exceeds maximum")
    if aiming.minimum_change < 0 or aiming.retry_pitch_step < 0:
        raise ValueError("Change threshold and retry step must be nonnegative")


def load_config(path=DEFAULT_CONFIG):
    path = Path(path).resolve()
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    expected = {"files", "server", "mission", "navigation", "detection", "aiming"}
    if not isinstance(data, dict) or set(data) != expected:
        raise ValueError(f"Config must contain exactly {sorted(expected)}")
    navigation = _parse_settings(NavigationSettings, data["navigation"])
    detection = _parse_settings(DetectionSettings, data["detection"])
    aiming = _parse_settings(AimingSettings, data["aiming"])
    _validate_settings(navigation, detection, aiming)
    mission = data["mission"]
    server = data["server"]
    files = data["files"]
    targets = {}
    for event in mission["firing_waypoints"]:
        index = _integer(event["index"], "firing waypoint index")
        if index in targets:
            raise ValueError("Duplicate firing waypoint index")
        targets[index] = Position.from_dict(event["target"])
    port = _integer(server["port"], "port", 1)
    if port > 65535 or not isinstance(server["host"], str) or not server["host"]:
        raise ValueError("Invalid server address")
    return RuntimeConfig(
        terrain_path=(path.parent / files["terrain"]).resolve(),
        ballistics_path=(path.parent / files["ballistics"]).resolve(),
        model_path=(path.parent / files["model"]).resolve(),
        host=server["host"],
        port=port,
        start=_grid_position(mission["start"], "start"),
        route_goal=_grid_position(mission["route_goal"], "route_goal"),
        maximum_elevation=finite_number(mission["maximum_elevation"], "maximum_elevation"),
        destination=Position.from_dict(mission["destination"]),
        firing_targets=targets,
        navigation=navigation,
        detection=detection,
        aiming=aiming,
    )
