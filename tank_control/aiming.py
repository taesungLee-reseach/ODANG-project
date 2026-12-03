from dataclasses import dataclass

from .config import AimingSettings, DetectionSettings


def stop_command():
    return {"moveWS": {"command": "STOP", "weight": 0.0}}


@dataclass
class TurretAimer:
    settings: AimingSettings
    camera: DetectionSettings
    previous_yaw_offset: float = 0.0
    previous_pitch_error: float = 0.0
    stable_count: int = 0

    def reset(self):
        self.previous_yaw_offset = 0.0
        self.previous_pitch_error = 0.0
        self.stable_count = 0

    def _smooth(self, value, previous):
        if abs(value - previous) < self.settings.minimum_change:
            return previous
        return previous * self.settings.smoothing + value * (1 - self.settings.smoothing)

    def next_action(self, target, yaw, pitch, image_width, ballistics, retry_offset):
        settings = self.settings
        if target is None:
            return {
                "turretQE": {"command": settings.search_command, "weight": settings.search_weight}
            }
        left, top, right, bottom = target.bbox
        center_x = (left + right) / 2
        screen_center = image_width / 2
        raw_offset = ((center_x - screen_center) / screen_center) * (self.camera.horizontal_fov / 2)
        self.previous_yaw_offset = self._smooth(raw_offset, self.previous_yaw_offset)
        turret_yaw = yaw % 360
        desired_yaw = (turret_yaw + self.previous_yaw_offset) % 360
        yaw_error = (desired_yaw - turret_yaw + 540) % 360 - 180
        if abs(yaw_error) >= settings.yaw_deadzone:
            self.stable_count = 0
            weight = min(1.0, abs(yaw_error) / settings.yaw_scale) * settings.yaw_max_weight
            return {
                "turretQE": {
                    "command": "E" if yaw_error > 0 else "Q",
                    "weight": max(settings.yaw_min_weight, weight),
                }
            }
        bbox_height = bottom - top
        distance = (
            settings.target_height * settings.focal_length / bbox_height
            if bbox_height
            else settings.fallback_distance
        )
        base_pitch = ballistics.elevation_for_distance(distance + settings.distance_offset)
        required_pitch = base_pitch + retry_offset + settings.pitch_offset
        self.previous_pitch_error = self._smooth(required_pitch - pitch, self.previous_pitch_error)
        pitch_error = self.previous_pitch_error
        if abs(pitch_error) < settings.pitch_deadzone:
            self.stable_count += 1
            if self.stable_count >= settings.stable_observations:
                self.stable_count = 0
                return {"fire": True}
            return stop_command()
        self.stable_count = 0
        weight = min(settings.pitch_max_weight, abs(pitch_error) / settings.pitch_scale)
        return {
            "turretRF": {
                "command": "R" if pitch_error > 0 else "F",
                "weight": max(settings.pitch_min_weight, weight),
            }
        }
