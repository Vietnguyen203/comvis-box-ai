"""
src/services/logger.py  — [Thành viên C]
Ghi lịch sử quét sản phẩm vào file CSV và lưu ảnh lỗi.
"""
import csv
import os
import shutil
from datetime import datetime


class Logger:
    COLUMNS = ["timestamp", "product_id", "result", "confidence", "image_path"]

    def __init__(self, config: dict):
        self.log_file = config["system"]["log_file"]
        self.defect_dir = config["system"]["defect_dir"]
        self._product_counter = 0
        self._ensure_files()

    def _ensure_files(self):
        """Tạo file CSV và thư mục lưu ảnh lỗi nếu chưa tồn tại."""
        os.makedirs(self.defect_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
        if not os.path.exists(self.log_file):
            with open(self.log_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.COLUMNS)
                writer.writeheader()

    def log(self, result: dict, frame=None) -> str:
        """
        Ghi một bản ghi vào CSV.
        Args:
            result: dict từ InferenceEngine.predict()
            frame: numpy array ảnh hiện tại (để lưu nếu là FAIL)
        Returns:
            product_id (string)
        """
        self._product_counter += 1
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        product_id = f"P{self._product_counter:05d}"
        image_path = ""

        # Lưu ảnh nếu là hàng FAIL
        if result["status"] == "FAIL" and frame is not None:
            import cv2
            img_name = f"{product_id}_{datetime.now().strftime('%H%M%S')}.jpg"
            image_path = os.path.join(self.defect_dir, img_name)
            cv2.imwrite(image_path, frame)

        row = {
            "timestamp": ts,
            "product_id": product_id,
            "result": result["status"],
            "confidence": result["confidence"],
            "image_path": image_path,
        }
        with open(self.log_file, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.COLUMNS)
            writer.writerow(row)

        return product_id
