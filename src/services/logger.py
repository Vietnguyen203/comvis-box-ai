"""
src/services/logger.py  — [Thành viên C]
Ghi lịch sử quét sản phẩm vào file CSV và lưu ảnh lỗi.
Hỗ trợ lưu trữ thêm trường thông tin defect_type phục vụ phân loại đa lớp.
"""
import csv
import os
from datetime import datetime


class Logger:
    COLUMNS = ["timestamp", "product_id", "result", "confidence", "image_path", "defect_type"]

    def __init__(self, config: dict):
        self.log_file = config["system"]["log_file"]
        # Chuẩn hóa đường dẫn để loại bỏ dấu gạch chéo cuối dòng (trailing slash) tránh lỗi lồng thư mục
        normalized_defect_dir = os.path.normpath(config["system"]["defect_dir"])
        self.defect_dir = normalized_defect_dir
        self.ok_dir = os.path.join(os.path.dirname(normalized_defect_dir), "ok_images")
        self._product_counter = 0
        self._ensure_files()
        self._product_counter = self._load_last_product_counter()

    def _ensure_files(self):
        """Tạo file CSV và các thư mục lưu ảnh nếu chưa tồn tại."""
        os.makedirs(self.defect_dir, exist_ok=True)
        os.makedirs(self.ok_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
        if not os.path.exists(self.log_file):
            with open(self.log_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.COLUMNS)
                writer.writeheader()

    def _load_last_product_counter(self) -> int:
        """Khôi phục mã sản phẩm lớn nhất đã ghi để tránh trùng ID giữa các phiên chạy app."""
        max_counter = 0
        try:
            with open(self.log_file, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    product_id = (row.get("product_id") or "").strip()
                    if len(product_id) < 2 or product_id[0].upper() != "P":
                        continue
                    try:
                        max_counter = max(max_counter, int(product_id[1:]))
                    except ValueError:
                        continue
        except FileNotFoundError:
            return 0
        return max_counter

    def log(self, result: dict, frame=None) -> str:
        """
        Ghi một bản ghi vào CSV và lưu ảnh sản phẩm.
        Args:
            result: dict từ InferenceEngine.predict()
            frame: numpy array ảnh hiện tại (để lưu làm minh chứng)
        Returns:
            product_id (string)
        """
        self._product_counter += 1
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        product_id = f"P{self._product_counter:05d}"
        image_path = ""

        # Lưu ảnh sản phẩm thực tế vào thư mục tương ứng
        if frame is not None:
            import cv2
            img_name = f"{product_id}_{datetime.now().strftime('%H%M%S')}.jpg"
            if result["status"] == "FAIL":
                image_path = os.path.join(self.defect_dir, img_name)
            else:
                image_path = os.path.join(self.ok_dir, img_name)
            cv2.imwrite(image_path, frame)

        row = {
            "timestamp": ts,
            "product_id": product_id,
            "result": result["status"],
            "confidence": result["confidence"],
            "image_path": image_path,
            "defect_type": result.get("defect_type", "None"),
        }
        with open(self.log_file, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.COLUMNS)
            writer.writerow(row)

        return product_id
