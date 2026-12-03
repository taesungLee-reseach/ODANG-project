import argparse

from tank_control.config import DEFAULT_CONFIG
from tank_control.server import create_app


def main():
    parser = argparse.ArgumentParser(description="Tank Challenge 2.0 controller")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="Path to a JSON configuration")
    parser.add_argument("--check", action="store_true", help="Load inputs and model, then exit")
    arguments = parser.parse_args()
    app = create_app(arguments.config)
    controller = app.extensions["mission"]
    config = app.extensions["runtime_config"]
    print(
        f"Ready: {len(controller.waypoints)} waypoints, "
        f"{len(controller.ballistics.distances)} ballistics samples, "
        f"weights={config.model_path}"
    )
    if not arguments.check:
        app.run(host=config.host, port=config.port, use_reloader=False)


if __name__ == "__main__":
    main()
