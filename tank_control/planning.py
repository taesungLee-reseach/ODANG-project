import csv
import heapq

from .domain import Position, Waypoint, finite_number


def load_terrain(path):
    terrain = {}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream)
        if not {"x", "y", "z"} <= set(rows.fieldnames or []):
            raise ValueError("Terrain CSV must contain x, y and z")
        for row in rows:
            x, y, z = (finite_number(float(row[axis]), axis) for axis in ("x", "y", "z"))
            terrain[(round(x), round(z))] = y
    if not terrain:
        raise ValueError("Terrain CSV is empty")
    return terrain


def find_low_elevation_change_path(terrain, start, goal, maximum_elevation):
    walkable = {point for point, height in terrain.items() if height <= maximum_elevation}
    if start not in walkable or goal not in walkable:
        raise ValueError("Route start and goal must be present and walkable")
    frontier = [(0, start)]
    came_from = {}
    costs = {start: 0}
    while frontier:
        _, current = heapq.heappop(frontier)
        if current == goal:
            route = [current]
            while current in came_from:
                current = came_from[current]
                route.append(current)
            return route[::-1]
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            neighbor = current[0] + dx, current[1] + dz
            if neighbor not in walkable:
                continue
            cost = costs[current] + abs(terrain[neighbor] - terrain[current])
            if cost < costs.get(neighbor, float("inf")):
                costs[neighbor] = cost
                came_from[neighbor] = current
                priority = cost + abs(terrain[goal] - terrain[neighbor])
                heapq.heappush(frontier, (priority, neighbor))
    raise ValueError("No route connects the configured start and goal")


def build_waypoints(config):
    terrain = load_terrain(config.terrain_path)
    route = find_low_elevation_change_path(
        terrain, config.start, config.route_goal, config.maximum_elevation
    )
    if any(index >= len(route) for index in config.firing_targets):
        raise ValueError("A firing waypoint lies outside the generated route")
    return [
        Waypoint(
            Position(float(x), terrain[(x, z)], float(z)),
            index in config.firing_targets,
            config.firing_targets.get(index),
        )
        for index, (x, z) in enumerate(route)
    ]
