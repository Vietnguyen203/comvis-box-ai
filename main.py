# Comvis Box AI — Entry Point
# ============================================================
# Chạy file này để khởi động toàn bộ hệ thống:
#   python main.py
# ============================================================

import yaml
from src.drivers.camera import CameraDriver
from src.core.inference import InferenceEngine
from src.ui.main_app import App


def load_config(path: str = "configs/settings.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    config = load_config()
    print(f"🚀 Khởi động {config['system']['name']} v{config['system']['version']}")

    camera = CameraDriver(config["camera"])
    engine = InferenceEngine(config["model"])
    app = App(camera=camera, engine=engine, config=config)
    app.run()


if __name__ == "__main__":
    main()
