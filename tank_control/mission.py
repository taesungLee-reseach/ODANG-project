from enum import StrEnum

from .aiming import TurretAimer, stop_command
from .domain import Position, angle_difference, direction_angle, horizontal_distance


class MissionPhase(StrEnum):
    TO_WAYPOINT = "TO_WAYPOINT"
    FIRING = "FIRING"
    TO_DESTINATION = "TO_DESTINATION"
    COMPLETED = "COMPLETED"


class MissionController:
    def __init__(self, config, ballistics, waypoints):
        self.config = config
        self.ballistics = ballistics
        self.waypoints = list(waypoints)
        self.destination = config.destination
        self.image_width = config.detection.initial_width
        self.image_height = config.detection.initial_height
        self.target = None
        self.aimer = TurretAimer(config.aiming, config.detection)
        self.reset()

    def reset(self):
        self.phase = MissionPhase.TO_WAYPOINT
        self.position = Position()
        self.waypoint_index = 0
        self.fired_waypoints = set()
        self.firing_started = False
        self.retry_count = 0
        self.retry_offset = 0.0
        self.target = None
        self.aimer.reset()

    def observe(self, detections, width, height):
        self.image_width, self.image_height = width, height
        enemies = [item for item in detections if item.class_id == self.config.detection.class_id]
        self.target = max(enemies, key=lambda item: item.area, default=None)
        return [item.as_simulator_box(self.config.detection.class_name) for item in enemies]

    def next_action(self, observation):
        self.position = observation.position
        move, turn = "STOP", ""
        if self.phase == MissionPhase.TO_WAYPOINT:
            if self.waypoint_index >= len(self.waypoints):
                self.phase = MissionPhase.TO_DESTINATION
            else:
                waypoint = self.waypoints[self.waypoint_index]
                if self._has_arrived(waypoint.position):
                    if (
                        waypoint.fire
                        and waypoint.target is not None
                        and self.waypoint_index not in self.fired_waypoints
                    ):
                        self.phase = MissionPhase.FIRING
                    else:
                        self.waypoint_index += 1
                else:
                    move, turn = self._navigate(waypoint.position, observation.yaw)
        elif self.phase == MissionPhase.FIRING:
            if not self.firing_started:
                self.firing_started = True
                return stop_command()
            return self.aimer.next_action(
                self.target,
                observation.yaw,
                observation.pitch,
                self.image_width,
                self.ballistics,
                self.retry_offset,
            )
        elif self.phase == MissionPhase.TO_DESTINATION:
            if self._has_arrived(self.destination):
                self.phase = MissionPhase.COMPLETED
            else:
                move, turn = self._navigate(self.destination, observation.yaw)
        return self._navigation_response(move, turn, observation.yaw)

    def _has_arrived(self, target):
        return horizontal_distance(self.position, target) < self.config.navigation.arrival_distance

    def _navigate(self, target, yaw):
        difference = angle_difference(direction_angle(self.position, target), yaw)
        if abs(difference) > self.config.navigation.heading_tolerance:
            return "STOP", "D" if difference > 0 else "A"
        return "W", ""

    def _navigation_response(self, move, turn, yaw):
        current_target = Position()
        current_target_data = current_target.as_dict()
        if self.phase == MissionPhase.TO_WAYPOINT and self.waypoint_index < len(self.waypoints):
            current_target = self.waypoints[self.waypoint_index].position
            current_target_data = self.waypoints[self.waypoint_index].as_dict()
        elif self.phase == MissionPhase.TO_DESTINATION:
            current_target = self.destination
            current_target_data = current_target.as_dict()
        debug = {
            "mission_state": self.phase.value,
            "current_waypoint_index": self.waypoint_index,
            "total_waypoints": len(self.waypoints),
            "current_position": self.position.as_dict(),
            "fired_waypoints": sorted(self.fired_waypoints),
            "distance_to_target_2d": horizontal_distance(self.position, current_target),
            "current_target": current_target_data,
            "firing_waypoints": [i for i, wp in enumerate(self.waypoints) if wp.fire],
        }
        if self.phase == MissionPhase.FIRING and self.waypoint_index < len(self.waypoints):
            target = self.waypoints[self.waypoint_index].target
            if target is not None:
                debug["turret_angle_diff"] = angle_difference(
                    direction_angle(self.position, target), yaw
                )
        navigation = self.config.navigation
        return {
            "moveWS": {
                "command": move,
                "weight": navigation.forward_weight if move == "W" else 0.0,
            },
            "moveAD": {"command": turn, "weight": navigation.turn_weight if turn else 0.0},
            "turretQE": {"command": "", "weight": 0.0},
            "turretRF": {"command": "", "weight": 0.0},
            "fire": False,
            "debug": debug,
        }

    def receive_impact(self, hit):
        success = (isinstance(hit, str) and ("Tank" in hit or "enemy" in hit)) or hit is True
        if success:
            self.retry_count = 0
            self.retry_offset = 0.0
            self.fired_waypoints.add(self.waypoint_index)
            self.phase = MissionPhase.TO_WAYPOINT
        elif self.retry_count < self.config.aiming.maximum_retries:
            self.retry_count += 1
            self.retry_offset += self.config.aiming.retry_pitch_step
        else:
            self.fired_waypoints.add(self.waypoint_index)
            self.phase = MissionPhase.TO_WAYPOINT
        self.firing_started = False

    def replace_route(self, waypoints, destination):
        self.waypoints = list(waypoints)
        self.destination = destination
        self.reset()

    def status(self):
        return {
            "mission_state": self.phase.value,
            "current_waypoint_index": self.waypoint_index,
            "total_waypoints": len(self.waypoints),
            "current_position": self.position.as_dict(),
            "waypoints": [wp.as_dict() for wp in self.waypoints],
            "final_destination": self.destination.as_dict(),
            "fired_waypoints": sorted(self.fired_waypoints),
            "firing_waypoints_count": sum(wp.fire for wp in self.waypoints),
            "completed": self.phase == MissionPhase.COMPLETED,
        }
