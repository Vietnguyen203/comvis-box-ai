"""
src/core/inference.py  — [Thành viên A & B]
Quản lý việc nạp model và thực hiện dự đoán.
"""
import numpy as np


class InferenceEngine:
    def __init__(self, config: dict):
        self.model_path = config["path"]
        self.input_size = tuple(config["input_size"])
        self.threshold = config["confidence_threshold"]
        self.model = None
        self._load_model()

    def _load_model(self):
        """Nạp model từ file .h5"""
        try:
            import tensorflow as tf
            self.model = tf.keras.models.load_model(self.model_path)
            print(f"✅ Model nạp thành công: {self.model_path}")
        except Exception as e:
            print(f"⚠️  Chưa có model. Chạy ở chế độ DEMO: {e}")
            self.model = None

    def predict(self, frame: np.ndarray) -> dict:
        """
        Nhận diện lỗi trên một frame ảnh.
        Returns:
            dict: {status: "OK"|"FAIL", confidence: float, bbox: list|None}
        """
        if self.model is None:
            # DEMO mode: trả về ngẫu nhiên để Thành viên C test UI
            import random
            status = random.choice(["OK", "FAIL"])
            conf = round(random.uniform(0.70, 0.99), 2)
            return {"status": status, "confidence": conf, "bbox": None}

        # Tiền xử lý ảnh
        import cv2
        resized = cv2.resize(frame, self.input_size)
        normalized = resized / 255.0
        batch = np.expand_dims(normalized, axis=0)

        # Dự đoán
        prediction = self.model.predict(batch, verbose=0)[0][0]
        status = "OK" if prediction >= self.threshold else "FAIL"
        return {
            "status": status,
            "confidence": round(float(prediction), 4),
            "bbox": None  # TODO: Thành viên A bổ sung XAI Bounding Box
        }
