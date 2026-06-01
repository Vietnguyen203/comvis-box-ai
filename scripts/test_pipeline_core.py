"""
Kiểm thử HEADLESS cho lõi InspectionPipeline (src/core/inspection.py).

Không nạp TensorFlow: tiêm engine/gpio/logger giả lập để chạy tức thì và tất định.
Mục tiêu: chốt hành vi chuỗi quyết định (voting → reject → audit → log, cooldown, thống kê)
để mọi refactor / retrain về sau không âm thầm làm hỏng nó.

Chạy:  python scripts/test_pipeline_core.py
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.core.inspection import InspectionPipeline
from scripts.test_image_pipeline import letterbox_to_frame, center_roi


# --------------------------- Test doubles --------------------------- #
class FakeEngine:
    """Engine giả: ép kết quả nhị phân & loại lỗi cố định để test tất định."""
    def __init__(self, binary_status, defect="Crushed"):
        self.binary_status = binary_status
        self.defect = defect

    def predict(self, frame):
        return {"status": self.binary_status, "confidence": 0.9 if self.binary_status == "OK" else 0.1, "bbox": None}

    def predict_multiclass(self, frame, defect_only=False):
        return {"defect_type": self.defect, "confidence": 0.88, "candidates": []}


class FakeGPIO:
    def __init__(self):
        self.reject_calls = 0

    def trigger_reject(self):
        self.reject_calls += 1


class FakeLogger:
    """Logger giả: không đụng đĩa, chỉ ghi nhận bản ghi trong bộ nhớ."""
    def __init__(self):
        self.log_file = str(ROOT_DIR / "logs" / "__nonexistent_test__.csv")
        self._product_counter = 0
        self.records = []

    def log(self, result, frame=None):
        self._product_counter += 1
        pid = f"P{self._product_counter:05d}"
        self.records.append({**result, "product_id": pid})
        return pid


# --------------------------- Helpers --------------------------- #
def load_config():
    with (ROOT_DIR / "configs" / "settings.yaml").open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def make_inspecting_pipeline(config, engine, gpio, logger):
    """Tạo pipeline và mồi nền ROI trống để frame thật rơi vào trạng thái INSPECTING."""
    pipe = InspectionPipeline(config, engine, logger=logger, gpio=gpio)
    vc = config.get("vision", {})
    roi_w, roi_h = vc.get("roi_width", 500), vc.get("roi_height", 500)
    blank = cv2.GaussianBlur(np.zeros((roi_h, roi_w), dtype=np.uint8), (21, 21), 0)
    pipe.vision.bg_frame_roi = blank.astype("float")
    return pipe


def load_box_frame(config):
    """Letterbox một ảnh hộp thật (2.png) thành frame cỡ camera — đã biết vượt được BoxGate."""
    img = cv2.imread(str(ROOT_DIR / "test_images" / "2.png"))
    cc = config["camera"]
    return letterbox_to_frame(img, cc.get("width", 1280), cc.get("height", 720))


def wait_until(predicate, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


# --------------------------- Test cases --------------------------- #
def test_fail_path_triggers_reject_and_audit(config):
    gpio, logger = FakeGPIO(), FakeLogger()
    pipe = make_inspecting_pipeline(config, FakeEngine("FAIL", defect="Crushed"), gpio, logger)
    frame = load_box_frame(config)

    states = [pipe.process(frame)["state"] for _ in range(5)]

    assert states[-1] == "FAIL", f"Frame thứ 5 phải là FAIL sau voting, lại nhận {states}"
    assert "FAIL" not in states[:2], f"Chưa đủ 5 phiếu mà đã FAIL sớm: {states}"
    assert gpio.reject_calls == 1, f"Reject phải kích đúng 1 lần (cooldown), thực tế {gpio.reject_calls}"

    ok_audit = wait_until(lambda: pipe.stats()["crushed"] == 1)
    s = pipe.stats()
    assert ok_audit and s["crushed"] == 1, f"Audit Tier-2 phải đếm 1 Crushed, stats={s}"
    assert s["total"] == 1 and s["fail"] == 1, f"Thống kê FAIL sai: {s}"
    assert any(r["defect_type"] == "Crushed" for r in logger.records), "Bản ghi FAIL phải có defect_type=Crushed"
    return "FAIL path → reject 1 lần + audit Crushed + log đúng"


def test_ok_path_logs_once(config):
    gpio, logger = FakeGPIO(), FakeLogger()
    pipe = make_inspecting_pipeline(config, FakeEngine("OK"), gpio, logger)
    frame = load_box_frame(config)

    # Cần đủ 5 frame để voting window đầy rồi mới chốt verdict OK.
    states = [pipe.process(frame)["state"] for _ in range(6)]

    assert all(st == "OK" for st in states), f"Engine OK thì mọi frame phải OK: {states}"
    assert gpio.reject_calls == 0, "Đường OK không được kích piston"
    s = pipe.stats()
    assert s["total"] == 1 and s["ok"] == 1, f"OK chỉ được ghi 1 lần do cooldown, stats={s}"
    assert logger.records and logger.records[0]["status"] == "OK", "Phải có đúng 1 bản ghi OK"
    return "OK path → 0 reject + log đúng 1 lần khi đủ voting (cooldown 3s)"


def test_waiting_when_no_presence(config):
    gpio, logger = FakeGPIO(), FakeLogger()
    # Không mồi nền → frame đầu tiên chỉ thiết lập nền và trả WAITING.
    pipe = InspectionPipeline(config, FakeEngine("FAIL"), logger=logger, gpio=gpio)
    res = pipe.process(load_box_frame(config))
    assert res["state"] == "WAITING", f"Frame đầu (chưa có nền) phải là WAITING, nhận {res['state']}"
    assert gpio.reject_calls == 0 and pipe.stats()["total"] == 0
    return "Chưa có nền → WAITING, không suy luận / không side-effect"


def main():
    config = load_config()
    tests = [
        test_waiting_when_no_presence,
        test_ok_path_logs_once,
        test_fail_path_triggers_reject_and_audit,
    ]
    passed = 0
    print("=" * 70)
    print("HEADLESS PIPELINE TEST — src/core/inspection.py")
    print("=" * 70)
    for t in tests:
        try:
            msg = t(config)
            print(f"[PASS] {t.__name__}: {msg}")
            passed += 1
        except AssertionError as e:
            print(f"[FAIL] {t.__name__}: {e}")
        except Exception as e:
            print(f"[ERROR] {t.__name__}: {type(e).__name__}: {e}")
    print("-" * 70)
    print(f"Result: {passed}/{len(tests)} PASS")
    sys.exit(0 if passed == len(tests) else 1)


if __name__ == "__main__":
    main()
