from dataclasses import dataclass
import math


def finite_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


@dataclass(frozen=True)
class Position:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict) or not {"x", "z"} <= value.keys():
            raise ValueError("Position must contain x and z")
        return cls(
            x=finite_number(value.get("x", 0.0), "x"),
            y=finite_number(value.get("y", 0.0), "y"),
            z=finite_number(value.get("z", 0.0), "z"),
        )

    def as_dict(self):
        return {"x": self.x, "y": self.y, "z": self.z}


@dataclass(frozen=True)
class Waypoint:
    position: Position
    fire: bool = False
    target: Position | None = None

    @classmethod
    def from_dict(cls, value):
        position = Position.from_dict(value)
        fire = value.get("fire", False)
        if not isinstance(fire, bool):
            raise ValueError("fire must be true or false")
        target_data = value.get("target")
        target = None if target_data is None else Position.from_dict(target_data)
        return cls(position=position, fire=fire, target=target)

    def as_dict(self):
        return {
            **self.position.as_dict(),
            "fire": self.fire,
            "target": None if self.target is None else self.target.as_dict(),
        }


@dataclass(frozen=True)
class Observation:
    position: Position
    yaw: float
    pitch: float

    @classmethod
    def from_dict(cls, data):
        position = Position.from_dict(data.get("position"))
        turret = data.get("turret")
        if not isinstance(turret, dict) or not {"x", "y"} <= turret.keys():
            raise ValueError("turret must contain x and y")
        return cls(
            position=position,
            yaw=finite_number(turret["x"], "turret.x"),
            pitch=finite_number(turret["y"], "turret.y"),
        )


def horizontal_distance(origin, target):
    return math.sqrt((origin.x - target.x) ** 2 + (origin.z - target.z) ** 2)


def direction_angle(origin, target):
    return math.degrees(math.atan2(target.x - origin.x, target.z - origin.z)) % 360


def angle_difference(target, current):
    return ((target - current + 180) % 360) - 180
