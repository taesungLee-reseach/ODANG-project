from dataclasses import replace
from io import BytesIO
from threading import RLock

from flask import Flask, jsonify, request
from PIL import Image, UnidentifiedImageError

from .ballistics import BallisticsTable
from .config import DEFAULT_CONFIG, load_config
from .domain import Observation, Position, Waypoint
from .mission import MissionController
from .perception import YoloDetector
from .planning import build_waypoints


def _json_object():
    value = request.get_json(force=True)
    if not isinstance(value, dict):
        raise ValueError("Request body must be a JSON object")
    return value


def _waypoint_index(value, length):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < length:
        raise ValueError("Invalid waypoint index")
    return value


def create_app(config_path=DEFAULT_CONFIG, *, detector=None):
    config = load_config(config_path)
    waypoints = build_waypoints(config)
    ballistics = BallisticsTable.from_csv(config.ballistics_path)
    controller = MissionController(config, ballistics, waypoints)
    if detector is None:
        detector = YoloDetector(config.model_path, config.detection.confidence)
    app = Flask(__name__)
    app.extensions["mission"] = controller
    app.extensions["runtime_config"] = config
    lock = RLock()

    @app.errorhandler(ValueError)
    def invalid_input(error):
        return jsonify({"status": "error", "message": str(error)}), 400

    @app.post("/detect")
    def detect():
        upload = request.files.get("image")
        if upload is None:
            return jsonify({"error": "No image received"}), 400
        try:
            with Image.open(BytesIO(upload.read())) as source:
                image = source.convert("RGB")
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
            raise ValueError("image must contain a decodable image") from error
        with lock:
            detections = detector.detect(image)
            return jsonify(controller.observe(detections, image.width, image.height))

    @app.post("/get_action")
    def get_action():
        observation = Observation.from_dict(_json_object())
        with lock:
            return jsonify(controller.next_action(observation))

    @app.post("/update_bullet")
    def update_bullet():
        data = _json_object()
        with lock:
            controller.receive_impact(data.get("hit"))
        return jsonify({"status": "OK"})

    @app.post("/reset_mission")
    def reset_mission():
        with lock:
            controller.reset()
        return jsonify({"status": "success", "message": "Mission reset"})

    @app.get("/status")
    def status():
        with lock:
            return jsonify(controller.status())

    @app.post("/set_waypoints")
    def set_waypoints():
        data = _json_object()
        with lock:
            updated_waypoints = controller.waypoints
            updated_destination = controller.destination
            if "waypoints" in data:
                if not isinstance(data["waypoints"], list):
                    raise ValueError("waypoints must be a list")
                updated_waypoints = [Waypoint.from_dict(item) for item in data["waypoints"]]
            if "final_destination" in data:
                updated_destination = Position.from_dict(data["final_destination"])
            controller.replace_route(updated_waypoints, updated_destination)
            return jsonify(
                {
                    "status": "success",
                    "waypoints": [wp.as_dict() for wp in updated_waypoints],
                    "final_destination": updated_destination.as_dict(),
                }
            )

    @app.post("/add_waypoint")
    def add_waypoint():
        waypoint = Waypoint.from_dict(_json_object().get("waypoint"))
        with lock:
            controller.waypoints.append(waypoint)
            return jsonify(
                {
                    "status": "success",
                    "message": f"Waypoint added at index {len(controller.waypoints) - 1}",
                    "waypoints": [wp.as_dict() for wp in controller.waypoints],
                }
            )

    @app.post("/set_waypoint_firing")
    def set_waypoint_firing():
        data = _json_object()
        fire = data.get("fire", False)
        if not isinstance(fire, bool):
            raise ValueError("fire must be true or false")
        target = data.get("target")
        target = None if target is None else Position.from_dict(target)
        with lock:
            index = _waypoint_index(data.get("index", -1), len(controller.waypoints))
            waypoint = replace(controller.waypoints[index], fire=fire, target=target)
            controller.waypoints[index] = waypoint
            return jsonify(
                {
                    "status": "success",
                    "message": f"Waypoint {index} firing settings updated",
                    "waypoint": waypoint.as_dict(),
                }
            )

    @app.post("/remove_waypoint")
    def remove_waypoint():
        data = _json_object()
        with lock:
            index = _waypoint_index(data.get("index", -1), len(controller.waypoints))
            waypoints = list(controller.waypoints)
            removed = waypoints.pop(index)
            controller.replace_route(waypoints, controller.destination)
            return jsonify(
                {
                    "status": "success",
                    "message": f"Waypoint {index} removed",
                    "removed_waypoint": removed.as_dict(),
                    "waypoints": [wp.as_dict() for wp in waypoints],
                }
            )

    return app
