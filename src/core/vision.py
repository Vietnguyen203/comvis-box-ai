"""
src/core/vision.py  — [Core AI]
Bộ xử lý thị giác máy tính thuần (Computer Vision) tách hoàn toàn khỏi giao diện.

Gồm 3 khối logic dùng chung cho cả Desktop GUI lẫn Web Dashboard:
  1. crop_center_roi  — Cắt vùng quét trung tâm (ROI) khỏi frame camera.
  2. detect_presence  — Cảm biến hiện diện phần mềm (Background Subtraction).
  3. classify_box_gate — Bộ lọc hình học chống nhiễu nền (Masked Canny BoxGate).

Lớp `VisionProcessor` giữ trạng thái nền động (bg_frame_roi) và mặt nạ chuyển động
(current_presence_mask) giữa các frame, nên mỗi luồng camera cần một instance riêng.
"""
import cv2
import numpy as np


class VisionProcessor:
    def __init__(self, config: dict):
        vision_cfg = config.get("vision", {})

        # Kích thước vùng quét trung tâm
        self.roi_width = vision_cfg.get("roi_width", 300)
        self.roi_height = vision_cfg.get("roi_height", 300)

        # Tham số cảm biến hiện diện
        self.presence_min_area = vision_cfg.get("presence_min_area", 12000)
        self.presence_small_area = vision_cfg.get("presence_small_area", 1000)
        self.presence_diff_threshold = vision_cfg.get("presence_diff_threshold", 25)

        # Tham số bộ lọc hình học BoxGate
        self.box_gate_enabled = vision_cfg.get("box_gate_enabled", True)
        self.box_min_coverage = vision_cfg.get("box_min_coverage", 0.07)
        self.box_max_coverage = vision_cfg.get("box_max_coverage", 1.00)
        self.box_min_aspect_ratio = vision_cfg.get("box_min_aspect_ratio", 0.45)
        self.box_max_aspect_ratio = vision_cfg.get("box_max_aspect_ratio", 2.20)
        self.box_min_rectangularity = vision_cfg.get("box_min_rectangularity", 0.04)
        self.box_gate_canny_th1 = vision_cfg.get("box_gate_canny_th1", 50)
        self.box_gate_canny_th2 = vision_cfg.get("box_gate_canny_th2", 150)
        self.box_gate_dilate_iter = vision_cfg.get("box_gate_dilate_iter", 2)
        self.box_gate_close_iter = vision_cfg.get("box_gate_close_iter", 2)

        # Trạng thái động giữ qua từng frame
        self.bg_frame_roi = None
        self.current_presence_mask = None
        self.last_detected_bbox = None

    def crop_center_roi(self, frame: np.ndarray):
        """Cắt vùng ROI trung tâm. Trả về (roi_frame, (x1, y1, x2, y2))."""
        h, w = frame.shape[:2]
        box_w, box_h = min(self.roi_width, w), min(self.roi_height, h)
        x1, y1 = (w - box_w) // 2, (h - box_h) // 2
        x2, y2 = x1 + box_w, y1 + box_h
        return frame[y1:y2, x1:x2], (x1, y1, x2, y2)

    def detect_presence(self, roi_frame: np.ndarray):
        """Phát hiện ROI có sản phẩm đủ lớn hay chỉ là nền trống/vật nhỏ.

        Trả về (status, area) với status ∈ {"WAITING", "OBJECT_TOO_SMALL", "INSPECTING"}.
        """
        gray = cv2.cvtColor(roi_frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if self.bg_frame_roi is None:
            self.bg_frame_roi = gray.copy().astype("float")
            self.current_presence_mask = None
            return "WAITING", 0

        bg_uint8 = cv2.convertScaleAbs(self.bg_frame_roi)
        diff = cv2.absdiff(bg_uint8, gray)
        _, thresh = cv2.threshold(diff, self.presence_diff_threshold, 255, cv2.THRESH_BINARY)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, None, iterations=2)
        thresh = cv2.dilate(thresh, None, iterations=2)

        # Lưu mặt nạ chuyển động nhị phân để phục vụ thuật toán Masked Canny của BoxGate
        self.current_presence_mask = thresh

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        largest_area = max((cv2.contourArea(c) for c in contours), default=0)

        if largest_area >= self.presence_min_area:
            return "INSPECTING", largest_area

        cv2.accumulateWeighted(gray, self.bg_frame_roi, 0.05)
        if largest_area >= self.presence_small_area:
            return "OBJECT_TOO_SMALL", largest_area

        # Dọn dẹp mask nếu không có chuyển động hợp lệ
        self.current_presence_mask = None
        return "WAITING", 0

    def classify_box_gate(self, roi_frame: np.ndarray) -> dict:
        """Lọc vật lạ bằng luật hình học trước khi đưa ROI vào model OK/FAIL.

        Trả về dict: {status, reason, coverage, aspect_ratio, rectangularity}.
        status ∈ {"VALID_BOX", "UNKNOWN"}. Đồng thời cập nhật self.last_detected_bbox.
        """
        default_metrics = {
            "status": "VALID_BOX",
            "reason": "gate_disabled",
            "coverage": 1.0,
            "aspect_ratio": 1.0,
            "rectangularity": 1.0,
        }
        self.last_detected_bbox = None

        if not self.box_gate_enabled:
            return default_metrics

        gray = cv2.cvtColor(roi_frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

        # --- CHẠY CANNY TRÊN ẢNH XÁM GỐC VÀ CHỈ CHE CÁC CẠNH ĐÃ PHÁT HIỆN ---
        # Tránh che ảnh xám trước Canny vì bitwise_and tạo ra cạnh giả cực mạnh tại đường biên mặt nạ (dẫn đến lệch bounding box).
        edges = cv2.Canny(gray, self.box_gate_canny_th1, self.box_gate_canny_th2)

        use_mask = self.current_presence_mask is not None
        if use_mask:
            # Chỉ giữ các cạnh thực tế nằm bên trong mặt nạ chuyển động nhị phân
            masked_edges = cv2.bitwise_and(edges, self.current_presence_mask)
            # Kiểm tra nhanh xem việc lọc bằng mặt nạ có giữ lại cạnh nào không
            temp_dilated = cv2.dilate(masked_edges, None, iterations=self.box_gate_dilate_iter)
            test_contours, _ = cv2.findContours(temp_dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if test_contours:
                edges = masked_edges
            # Nếu lọc xong bị trống (ví dụ mask lệch), ta tự phục hồi bằng cách dùng toàn bộ cạnh gốc.

        edges = cv2.dilate(edges, None, iterations=self.box_gate_dilate_iter)
        edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, None, iterations=self.box_gate_close_iter)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if not contours:
            return {
                **default_metrics,
                "status": "UNKNOWN",
                "reason": "no_contour",
                "coverage": 0.0,
                "rectangularity": 0.0,
            }

        largest = max(contours, key=cv2.contourArea)
        contour_area = cv2.contourArea(largest)
        x, y, width, height = cv2.boundingRect(largest)

        # Lưu lại bounding box của chiếc hộp tìm được để vẽ HUD động
        self.last_detected_bbox = (x, y, width, height)

        roi_area = max(1, roi_frame.shape[0] * roi_frame.shape[1])
        bbox_area = max(1, width * height)

        coverage = bbox_area / roi_area
        aspect_ratio = width / max(1, height)
        rectangularity = contour_area / bbox_area

        result = {
            "status": "VALID_BOX",
            "reason": "passed",
            "coverage": coverage,
            "aspect_ratio": aspect_ratio,
            "rectangularity": rectangularity,
        }

        if coverage < self.box_min_coverage:
            return {**result, "status": "UNKNOWN", "reason": "coverage_too_low"}
        if coverage > self.box_max_coverage:
            return {**result, "status": "UNKNOWN", "reason": "coverage_too_high"}
        if aspect_ratio < self.box_min_aspect_ratio or aspect_ratio > self.box_max_aspect_ratio:
            return {**result, "status": "UNKNOWN", "reason": "aspect_ratio_out_of_range"}
        if rectangularity < self.box_min_rectangularity:
            return {**result, "status": "UNKNOWN", "reason": "rectangularity_too_low"}

        return result

    def reset_background(self):
        """Xóa nền động & mặt nạ — buộc frame kế tiếp tái hiệu chuẩn nền ROI."""
        self.bg_frame_roi = None
        self.current_presence_mask = None
        self.last_detected_bbox = None
