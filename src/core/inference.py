"""
src/core/inference.py  — [Thành viên A & B]
Quản lý việc nạp model (Keras .h5 hoặc TFLite) và thực hiện dự đoán thời gian thực.
"""
import numpy as np


class InferenceEngine:
    def __init__(self, config: dict):
        self.model_path = config["path"]
        self.input_size = tuple(config["input_size"])
        self.threshold = config.get("confidence_threshold", 0.5)
        self.is_tflite = self.model_path.endswith(".tflite")
        
        self.model = None
        self.interpreter = None
        self.input_details = None
        self.output_details = None
        
        self._load_model()

    def _load_model(self):
        """Load AI model from .h5 or .tflite file"""
        try:
            import tensorflow as tf
            if self.is_tflite:
                # Nạp mô hình nén TFLite (Tối ưu hóa sản xuất)
                self.interpreter = tf.lite.Interpreter(model_path=self.model_path)
                self.interpreter.allocate_tensors()
                self.input_details = self.interpreter.get_input_details()
                self.output_details = self.interpreter.get_output_details()
                print(f"✅ TFLite Model loaded successfully: {self.model_path}")
            else:
                # Nạp mô hình Keras gốc .h5
                self.model = tf.keras.models.load_model(self.model_path)
                print(f"✅ Keras Model loaded successfully: {self.model_path}")
        except Exception as e:
            print(f"⚠️  Model not found or error loading. Running in DEMO mode: {e}")
            self.model = None
            self.interpreter = None

    def predict(self, frame: np.ndarray) -> dict:
        """
        Dự đoán trạng thái lỗi của vỏ hộp cho một khung hình từ Camera.

        Args:
            frame: Ảnh numpy hệ màu BGR từ OpenCV (HxWx3)
        Returns:
            dict: {status: "OK"|"FAIL", confidence: float, bbox: list|None}
        """
        # Chế độ DEMO: tự động sinh kết quả ngẫu nhiên nếu không nạp được model
        if self.model is None and self.interpreter is None:
            import random
            status = random.choice(["OK", "FAIL"])
            conf = round(random.uniform(0.70, 0.99), 2)
            defect_type = "N/A"
            if status == "FAIL":
                defect_type = random.choice(["Móp", "Méo", "Rách"])
            return {"status": status, "confidence": conf, "bbox": None, "defect_type": defect_type}

        try:
            import cv2
            from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

            # Bước 1: Resize ảnh về kích thước đầu vào của mô hình (224x224)
            resized = cv2.resize(frame, self.input_size)

            # Bước 2: Chuyển đổi BGR (OpenCV) ➔ RGB (Mô hình AI)
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

            # Bước 3: Tiền xử lý chuẩn MobileNetV2 (chia tỷ lệ pixel về dải [-1, 1])
            batch = np.expand_dims(rgb.astype(np.float32), axis=0)
            batch = preprocess_input(batch)

            # Bước 4: Chạy suy luận (Inference)
            if self.is_tflite:
                # Chạy trên mô hình nén TFLite
                self.interpreter.set_tensor(self.input_details[0]['index'], batch)
                self.interpreter.invoke()
                prediction = self.interpreter.get_tensor(self.output_details[0]['index'])[0][0]
            else:
                # Chạy trên mô hình Keras gốc
                prediction = self.model.predict(batch, verbose=0)[0][0]

            # Phân loại nhãn dựa trên ngưỡng xác suất OK (FAIL=0, OK=1)
            status = "OK" if prediction >= self.threshold else "FAIL"

            return {
                "status": status,
                "confidence": round(float(prediction), 4),
                "bbox": None,  # TODO: Thành viên A bổ sung XAI Grad-CAM
                "defect_type": "N/A"
            }

        except Exception as e:
            print(f"⚠️ Inference error: {e}")
            return {"status": "ERROR", "confidence": 0.0, "bbox": None}
