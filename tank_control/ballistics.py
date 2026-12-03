from bisect import bisect_left
import csv
from dataclasses import dataclass

from .domain import finite_number


@dataclass(frozen=True)
class BallisticsTable:
    distances: tuple[float, ...]
    elevations: tuple[float, ...]

    @classmethod
    def from_csv(cls, path):
        with path.open(newline="", encoding="utf-8-sig") as stream:
            rows = csv.DictReader(stream)
            if not {"distance_xz", "turret_y"} <= set(rows.fieldnames or []):
                raise ValueError("Ballistics CSV must contain distance_xz and turret_y")
            pairs = sorted(
                (
                    finite_number(float(row["distance_xz"]), "distance_xz"),
                    finite_number(float(row["turret_y"]), "turret_y"),
                )
                for row in rows
            )
        if not pairs or any(distance < 0 for distance, _ in pairs):
            raise ValueError("Ballistics table must contain nonnegative distances")
        return cls(tuple(distance for distance, _ in pairs), tuple(angle for _, angle in pairs))

    def elevation_for_distance(self, distance):
        index = min(bisect_left(self.distances, distance), len(self.distances) - 1)
        return self.elevations[index]
