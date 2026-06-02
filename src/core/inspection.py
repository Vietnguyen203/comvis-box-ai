"""
src/core/inspection.py  — [Core AI]
Lõi điều phối kiểm định HEADLESS (không phụ thuộc tkinter / FastAPI).

Gói toàn bộ chuỗi quyết định của Kiến trúc Kép vào một nơi duy nhất:
    crop ROI → presence sensor → BoxGate → Tier-1 binary → Multi-frame Voting (3/5)
             → (FAIL) trigger reject + async Tier-2 multiclass audit + log

Cả Desktop GUI (`src/ui/main_app.py`) lẫn Web Dashboard (`src/web/pipeline.py`)
gọi chung `InspectionPipeline.process(frame)` rồi chỉ lo phần hiển thị của riêng mình,
nhờ vậy hành vi AI của hai mặt tiền là tuyệt đối khớp nhau.

Side-effect (Arduino reject, ghi log CSV/ảnh) được tiêm vào qua `gpio`/`logger`,
nên có thể chạy lõi này hoàn toàn không cần phần cứng để kiểm thử tự động.
"""
import collections
import csv
import os
import threading
import time

import cv2

from src.core.vision import VisionProcessor


class InspectionPipeline:
    # Số khung hình bầu chọn & ngưỡng FAIL (Multi-frame Voting 3/5)
    VOTE_WINDOW = 5
    VOTE_FAIL_THRESHOLD = 3

    def __init__(self, config: dict, engine, logger=None, gpio=None, event_callback=None):
        """
        Args:
            config: dict cấu hình (settings.yaml đã parse).
            engine: InferenceEngine — cần predict() và predict_multiclass(..., defect_only=True).
            logger: services.logger.Logger | None — None thì bỏ qua ghi log (vd. khi test).
            gpio: drivers.gpio.GPIOHandler | None — None thì bỏ qua kích piston.
            event_callback: callable(event:str, data:dict) | None — phát sự kiện cho lớp UI.
                Có thể bị gọi từ luồng nền (audit), nên handler phía GUI cần tự marshal về main thread.
        """
        self.config = config
        self.engine = engine
        self.logger = logger
        self.gpio = gpio
        self.event_callback = event_callback

        self.vision = VisionProcessor(config)

        self.threshold = config.get("model", {}).get("confidence_threshold", 0.75)

        # Bộ đệm bầu chọn đa khung hình
        self.voting_buffer = collections.deque(maxlen=self.VOTE_WINDOW)

        # Cooldown tránh kích/log liên tục cho cùng một hộp
        self.reject_cooldown = 2.0
        self.ok_cooldown = 3.0
        self.last_reject_time = 0.0
        self.last_ok_time = 0.0

        # Lịch sử độ trễ suy luận (ms) để tính trung bình / FPS
        self.inference_times = []

        # Loại lỗi gần nhất từ audit Tier-2 (để HUD tô màu trong cửa sổ 2.5s)
        self.active_defect_display = None

        # Bộ đếm thống kê — bị truy cập từ cả main thread lẫn luồng audit, nên cần khóa.
        self._stats_lock = threading.Lock()
        self.total_count = 0
        self.ok_count = 0
        self.fail_count = 0
        self.crushed_count = 0
        self.torn_count = 0
        self.dirty_count = 0

        self._restore_stats_from_csv()

    # ------------------------------------------------------------------ #
    # Khôi phục / quản lý thống kê
    # ------------------------------------------------------------------ #
    def _restore_stats_from_csv(self):
        """Khôi phục số đếm OK/FAIL và phân bổ loại lỗi từ file log CSV (nếu có)."""
        if self.logger is None or not os.path.exists(self.logger.log_file):
            return
        try:
            with open(self.logger.log_file, "r", newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    self.total_count += 1
                    res = row.get("result", "")
                    if res == "OK":
                        self.ok_count += 1
                    elif res == "FAIL":
                        self.fail_count += 1
                        dtype = row.get("defect_type", "")
                        if dtype == "Crushed":
                            self.crushed_count += 1
                        elif dtype == "Torn":
                            self.torn_count += 1
                        elif dtype == "Dirty":
                            self.dirty_count += 1
        except Exception as e:
            print(f"[WARNING] Khong the khoi phuc thong ke tu CSV: {e}")

    def stats(self) -> dict:
        """Ảnh chụp thống kê an toàn-luồng (kèm độ trễ/FPS trung bình)."""
        with self._stats_lock:
            avg_latency = (sum(self.inference_times) / len(self.inference_times)) if self.inference_times else 0.0
            fps = (1000.0 / avg_latency) if avg_latency > 0 else 0.0
            return {
                "total": self.total_count,
                "ok": self.ok_count,
                "fail": self.fail_count,
                "crushed": self.crushed_count,
                "torn": self.torn_count,
                "dirty": self.dirty_count,
                "avg_latency_ms": avg_latency,
                "fps": fps,
            }

    # ------------------------------------------------------------------ #
    # Điều khiển vòng đời quét
    # ------------------------------------------------------------------ #
    def reset_runtime(self):
        """Xóa trạng thái runtime (nền động, voting, độ trễ, cooldown) — gọi khi start/stop quét."""
        self.vision.reset_background()
        self.voting_buffer.clear()
        self.inference_times.clear()
        self.active_defect_display = None
        self.last_reject_time = 0.0
        self.last_ok_time = 0.0

    def reset_counts(self):
        """Đưa toàn bộ bộ đếm thống kê về 0 (dùng cho nút Reset hệ thống)."""
        with self._stats_lock:
            self.total_count = 0
            self.ok_count = 0
            self.fail_count = 0
            self.crushed_count = 0
            self.torn_count = 0
            self.dirty_count = 0

    def inject_failure_votes(self):
        """Bơm sẵn 3 phiếu FAIL vào buffer để frame kế tiếp kích hoạt reject tự nhiên (nút giả lập)."""
        self.voting_buffer.clear()
        self.voting_buffer.extend([0, 0, 0])

    def register_manual_fail(self) -> int:
        """Cộng trực tiếp một sản phẩm FAIL vào thống kê (nút giả lập khi camera CHƯA chạy).

        Không ghi log/ảnh, chỉ tăng bộ đếm trong bộ nhớ để demo UI. Trả về total hiện tại.
        """
        with self._stats_lock:
            self.total_count += 1
            self.fail_count += 1
            return self.total_count

    def _emit(self, event: str, data: dict):
        if self.event_callback is not None:
            self.event_callback(event, data)

    # ------------------------------------------------------------------ #
    # Chuỗi xử lý chính
    # ------------------------------------------------------------------ #
    def process(self, frame) -> dict:
        """Xử lý một khung hình camera đầy đủ; trả về dict mô tả kết quả để UI hiển thị.

        Result schema:
            state: "WAITING" | "OBJECT_TOO_SMALL" | "GATED" | "OK" | "FAIL"
            roi_rect: (x1, y1, x2, y2)
            presence_area: float
            gate: dict | None
            bbox: (bx, by, bw, bh) toạ độ trong ROI | None
            confidence: float | None        (xác suất OK của Tier-1)
            display_defect: str | None       (loại lỗi đang còn 'tươi' để tô màu HUD)
            latency_ms / avg_latency_ms / fps
            committed: "OK" | "FAIL" | None   (frame này có chốt & ghi nhận sản phẩm không)
            product_id: str | None
        """
        roi_frame, roi_rect = self.vision.crop_center_roi(frame)
        result = {
            "state": "WAITING",
            "roi_rect": roi_rect,
            "presence_area": 0.0,
            "gate": None,
            "bbox": None,
            "confidence": None,
            "display_defect": None,
            "latency_ms": None,
            "committed": None,
            "product_id": None,
        }

        # 1) Cảm biến hiện diện phần mềm
        presence_status, presence_area = self.vision.detect_presence(roi_frame)
        result["presence_area"] = presence_area
        if presence_status != "INSPECTING":
            self.voting_buffer.clear()
            result["state"] = presence_status  # WAITING | OBJECT_TOO_SMALL
            self._finalize_metrics(result)
            return result

        # 2) Bộ lọc hình học BoxGate
        gate = self.vision.classify_box_gate(roi_frame)
        result["gate"] = gate
        result["bbox"] = self.vision.last_detected_bbox
        if gate["status"] != "VALID_BOX":
            self.voting_buffer.clear()
            result["state"] = "GATED"
            self._finalize_metrics(result)
            return result

        # 3) Tier-1 — suy luận nhị phân OK/FAIL
        start = time.time()
        predict_result = self.engine.predict(roi_frame)
        latency = (time.time() - start) * 1000.0
        result["latency_ms"] = latency
        result["confidence"] = predict_result.get("confidence")
        with self._stats_lock:
            self.inference_times.append(latency)
            if len(self.inference_times) > 50:
                self.inference_times.pop(0)

        # 4) Multi-frame Voting (3/5)
        self.voting_buffer.append(1 if predict_result["status"] == "OK" else 0)
        fail_votes = self.voting_buffer.count(0)
        voting_full = len(self.voting_buffer) == self.VOTE_WINDOW
        final_status = "FAIL" if (voting_full and fail_votes >= self.VOTE_FAIL_THRESHOLD) else "OK"
        result["state"] = final_status

        # Loại lỗi còn 'tươi' (trong 2.5s) để HUD tô màu
        if final_status == "FAIL" and self.active_defect_display is not None:
            if time.time() - self.active_defect_display["timestamp"] < 2.5:
                result["display_defect"] = self.active_defect_display["type"]

        # 5) Side-effect: CHỈ chốt khi đã đủ 5 phiếu voting (tránh ghi nhận lúc còn lưỡng lự).
        #    Lưu ý: code cũ commit OK ngay từ frame đầu khi buffer chưa đầy, khiến một hộp lỗi
        #    bị log cả OK lẫn FAIL — bản tách lõi này sửa lại cho khớp ý đồ "3/5".
        now = time.time()
        if voting_full and final_status == "FAIL" and (now - self.last_reject_time) > self.reject_cooldown:
            self.last_reject_time = now
            if self.gpio is not None:
                self.gpio.trigger_reject()
            with self._stats_lock:
                self.total_count += 1
                self.fail_count += 1
            result["committed"] = "FAIL"
            self._spawn_audit(roi_frame.copy(), frame.copy(), predict_result.get("confidence"))

        elif voting_full and final_status == "OK" and (now - self.last_ok_time) > self.ok_cooldown:
            self.last_ok_time = now
            with self._stats_lock:
                self.total_count += 1
                self.ok_count += 1
            product_id = None
            if self.logger is not None:
                rec = dict(predict_result)
                rec["defect_type"] = "None"
                product_id = self.logger.log(rec, frame)
            result["committed"] = "OK"
            result["product_id"] = product_id
            self._emit("product_logged", {
                "product_id": product_id,
                "status": "OK",
                "confidence": predict_result.get("confidence"),
                "defect_type": "None",
            })

        self._finalize_metrics(result)
        return result

    def _finalize_metrics(self, result: dict):
        snap = self.stats()
        result["avg_latency_ms"] = snap["avg_latency_ms"]
        result["fps"] = snap["fps"]

    # ------------------------------------------------------------------ #
    # Tier-2 — Audit đa lớp bất đồng bộ
    # ------------------------------------------------------------------ #
    def _spawn_audit(self, roi_img, frame_img, binary_conf):
        """Khởi chạy luồng nền phân loại loại lỗi (không làm nghẽn luồng camera chính)."""
        def _run():
            audit = self.engine.predict_multiclass(roi_img, defect_only=True)
            dtype = audit["defect_type"]

            self.active_defect_display = {"type": dtype, "timestamp": time.time()}

            with self._stats_lock:
                if dtype == "Crushed":
                    self.crushed_count += 1
                elif dtype == "Torn":
                    self.torn_count += 1
                elif dtype == "Dirty":
                    self.dirty_count += 1

            product_id = None
            if self.logger is not None:
                product_id = self.logger.log(
                    {"status": "FAIL", "confidence": binary_conf, "defect_type": dtype},
                    frame_img,
                )

            self._emit("audit_complete", {
                "product_id": product_id,
                "status": "FAIL",
                "confidence": binary_conf,
                "defect_type": dtype,
            })

        t = threading.Thread(target=_run, daemon=True)
        t.start()
        return t


# ---------------------------------------------------------------------- #
# Helper vẽ HUD dùng chung (cv2) — Desktop và Web cùng dùng để overlay giống hệt nhau.
# Phần widget riêng của từng nền tảng (badge tkinter, state web...) do mỗi mặt tiền tự lo.
# ---------------------------------------------------------------------- #
def _defect_color(defect: str):
    """Màu BGR theo loại lỗi cho HUD."""
    return {
        "Crushed": (0, 165, 255),   # cam
        "Torn": (0, 0, 255),        # đỏ
        "Dirty": (0, 215, 255),     # vàng-cam
    }.get(defect, (0, 0, 255))


def draw_hud(frame, result: dict):
    """Vẽ overlay HUD lên `frame` (ảnh gốc BGR) dựa trên dict trả về từ `process()`."""
    x1, y1, x2, y2 = result["roi_rect"]
    state = result["state"]
    h, w = frame.shape[:2]

    if state in ("WAITING", "OBJECT_TOO_SMALL"):
        color = (128, 128, 128) if state == "WAITING" else (0, 165, 255)
        label = "AI STATUS: WAITING FOR PRODUCT" if state == "WAITING" else "AI STATUS: OBJECT TOO SMALL"
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        cv2.putText(frame, f"ROI motion area: {result['presence_area']:.0f}", (x1, y2 + 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        return frame

    gate = result.get("gate") or {}
    if state == "GATED":
        color = (0, 165, 255)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, f"AI STATUS: {gate.get('status', 'UNKNOWN')} ({gate.get('reason', '')})",
                    (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        cv2.putText(
            frame,
            f"Gate: cov {gate.get('coverage', 0):.2f} | ar {gate.get('aspect_ratio', 0):.2f} | rect {gate.get('rectangularity', 0):.2f}",
            (x1, y2 + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2,
        )
        return frame

    # INSPECTING → OK / FAIL
    final_status = state
    conf = result.get("confidence") or 0.0
    defect = result.get("display_defect")

    hud_color = (0, 255, 0) if final_status == "OK" else (0, 0, 255)
    hud_label = f"AI STATUS: {final_status} ({conf * 100:.1f}%)"
    if final_status == "FAIL" and defect:
        hud_color = _defect_color(defect)
        hud_label = f"AI STATUS: FAIL - {defect.upper()} ({conf * 100:.1f}%)"

    # Viền ROI tĩnh mảnh làm quy chiếu
    cv2.rectangle(frame, (x1, y1), (x2, y2), (80, 80, 80), 1)

    bbox = result.get("bbox")
    if bbox is not None:
        bx, by, bw, bh = bbox
        bx_cam, by_cam = x1 + bx, y1 + by
        cv2.rectangle(frame, (bx_cam, by_cam), (bx_cam + bw, by_cam + bh), hud_color, 2)
        metrics_label = f"Cov: {gate.get('coverage', 0):.2f} | AR: {gate.get('aspect_ratio', 0):.2f} | Rect: {gate.get('rectangularity', 0):.2f}"
        cv2.putText(frame, metrics_label, (bx_cam, by_cam + bh + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, hud_color, 1)
    else:
        cv2.rectangle(frame, (x1, y1), (x2, y2), hud_color, 2)

    cv2.putText(frame, hud_label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, hud_color, 2)

    if final_status == "FAIL":
        border_color = _defect_color(defect) if defect else (0, 0, 255)
        dtype_str = f"🚨 FAIL - {defect.upper()} DETECTED 🚨" if defect else "🚨 PRODUCT DEFECT DETECTED 🚨"
        cv2.rectangle(frame, (0, 0), (w, h), border_color, 10)
        cv2.putText(frame, dtype_str, (w // 2 - 220, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, border_color, 3)

    return frame
