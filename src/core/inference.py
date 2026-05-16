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
        """Load AI model from .h5 file"""
        try:
            import tensorflow as tf
            self.model = tf.keras.models.load_model(self.model_path)
            print(f"✅ Model loaded: {self.model_path}")
        except Exception as e:
            print(f"⚠️  Model not found. Running in DEMO mode: {e}")
            self.model = None

    def predict(self, frame: np.ndarray) -> dict:
        """
        Predict defect status for a single camera frame.

        Args:
            frame: BGR numpy array from OpenCV (HxWx3)
        Returns:
            dict: {status: "OK"|"FAIL", confidence: float, bbox: list|None}
        """
        if self.model is None:
            # DEMO mode: random output for UI development
            import random
            status = random.choice(["OK", "FAIL"])
            conf = round(random.uniform(0.70, 0.99), 2)
            return {"status": status, "confidence": conf, "bbox": None}

        try:
            import cv2
            from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

            # FIX #3: Correct preprocessing pipeline for MobileNetV2
            # Step 1: Resize to model input size
            resized = cv2.resize(frame, self.input_size)

            # Step 2: Convert BGR → RGB (OpenCV uses BGR, model expects RGB)
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

            # Step 3: Apply MobileNetV2-specific preprocessing (scales to [-1, 1])
            batch = np.expand_dims(rgb.astype(np.float32), axis=0)
            batch = preprocess_input(batch)

            # Predict
            prediction = self.model.predict(batch, verbose=0)[0][0]
            status = "OK" if prediction >= self.threshold else "FAIL"

            return {
                "status": status,
                "confidence": round(float(prediction), 4),
                "bbox": None  # TODO: Thành viên A bổ sung XAI Grad-CAM
            }

        except Exception as e:
            # FIX #8: Graceful error handling — don't crash the app
            print(f"⚠️ Inference error: {e}")
            return {"status": "ERROR", "confidence": 0.0, "bbox": None}
