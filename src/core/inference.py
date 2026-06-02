"""
src/core/inference.py  — [Thành viên A & B]
Quản lý việc nạp model (Keras .h5 hoặc TFLite) và thực hiện dự đoán thời gian thực.
Hỗ trợ cả chế độ Nhị Phân (Binary OK/FAIL) và Đa Lớp (Multiclass OK/Crushed/Torn/Dirty)
để phục vụ Kiến trúc Kép tối ưu biên (Dual-Tier Hybrid).
"""
import os
import numpy as np


class InferenceEngine:
    # Thứ tự nhãn sắp xếp theo Alphabet trùng khớp hoàn toàn với Python sorted() khi train
    MULTICLASS_LABELS = ["Crushed", "Dirty", "OK", "Torn"]

    def __init__(self, config: dict):
        self.model_path = config["path"]
        self.multiclass_path = config.get("multiclass_path", None)
        self.input_size = tuple(config["input_size"])
        self.threshold = config.get("confidence_threshold", 0.5)
        
        # Trạng thái mô hình Nhị Phân (Binary)
        self.is_tflite = self.model_path.endswith(".tflite")
        self.model = None
        self.interpreter = None
        self.input_details = None
        self.output_details = None
        
        # Trạng thái mô hình Đa Lớp (Multiclass)
        self.is_multiclass_tflite = self.multiclass_path.endswith(".tflite") if self.multiclass_path else False
        self.multiclass_model = None
        self.multiclass_interpreter = None
        self.mc_input_details = None
        self.mc_output_details = None
        
        self._load_model()
        self._load_multiclass_model()

    def _preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Tiền xử lý chung cho cả model nhị phân lẫn đa lớp.

        BGR (OpenCV) -> resize -> RGB -> float32 batch -> preprocess_input (MobileNetV2).
        """
        import cv2
        from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

        resized = cv2.resize(frame, self.input_size)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        batch = np.expand_dims(rgb.astype(np.float32), axis=0)
        return preprocess_input(batch)

    def _load_model(self):
        """Nạp mô hình nhị phân chính (Binary model)"""
        try:
            import tensorflow as tf
            if self.is_tflite:
                self.interpreter = tf.lite.Interpreter(model_path=self.model_path)
                self.interpreter.allocate_tensors()
                self.input_details = self.interpreter.get_input_details()
                self.output_details = self.interpreter.get_output_details()
                print(f"✅ Binary TFLite Model loaded: {self.model_path}")
            else:
                self.model = tf.keras.models.load_model(self.model_path)
                print(f"✅ Binary Keras Model loaded: {self.model_path}")
        except Exception as e:
            print(f"⚠️ Binary Model not found or error loading. Running in DEMO mode: {e}")
            self.model = None
            self.interpreter = None

    def _load_multiclass_model(self):
        """Nạp mô hình đa lớp phụ trợ (Multiclass model) cho Kiến trúc Kép"""
        if not self.multiclass_path:
            print("ℹ️ Multiclass path not provided. Multiclass features will run in fallback/DEMO mode.")
            return

        try:
            import tensorflow as tf
            if self.is_multiclass_tflite:
                self.multiclass_interpreter = tf.lite.Interpreter(model_path=self.multiclass_path)
                self.multiclass_interpreter.allocate_tensors()
                self.mc_input_details = self.multiclass_interpreter.get_input_details()
                self.mc_output_details = self.multiclass_interpreter.get_output_details()
                print(f"✅ Multiclass TFLite Model loaded: {self.multiclass_path}")
            else:
                self.multiclass_model = tf.keras.models.load_model(self.multiclass_path)
                print(f"✅ Multiclass Keras Model loaded: {self.multiclass_path}")
        except Exception as e:
            print(f"⚠️ Multiclass Model error loading. Running in DEMO mode: {e}")
            self.multiclass_model = None
            self.multiclass_interpreter = None

    def predict(self, frame: np.ndarray) -> dict:
        """
        Dự đoán trạng thái nhị phân OK/FAIL (Chạy cực nhanh tại live camera).

        Args:
            frame: Ảnh numpy hệ màu BGR từ OpenCV (HxWx3)
        Returns:
            dict: {status: "OK"|"FAIL", confidence: float, bbox: None}
        """
        if self.model is None and self.interpreter is None:
            # DEMO Mode
            import random
            status = random.choice(["OK", "FAIL"])
            conf = round(random.uniform(0.75, 0.99), 2)
            return {"status": status, "confidence": conf, "bbox": None}

        try:
            # Tiền xử lý dùng chung (BGR -> resize -> RGB -> MobileNetV2 preprocess_input)
            batch = self._preprocess(frame)

            # Chạy suy luận
            if self.is_tflite:
                self.interpreter.set_tensor(self.input_details[0]['index'], batch)
                self.interpreter.invoke()
                prediction = self.interpreter.get_tensor(self.output_details[0]['index'])[0][0]
            else:
                prediction = self.model.predict(batch, verbose=0)[0][0]

            # Phân loại nhãn dựa trên ngưỡng xác suất OK (FAIL=0, OK=1)
            status = "OK" if prediction >= self.threshold else "FAIL"

            return {
                "status": status,
                "confidence": round(float(prediction), 4),
                "bbox": None
            }

        except Exception as e:
            print(f"⚠️ Binary Inference error: {e}")
            return {"status": "ERROR", "confidence": 0.0, "bbox": None}

    def predict_multiclass(self, frame: np.ndarray, defect_only: bool = False) -> dict:
        """
        Dự đoán chi tiết dạng khuyết tật (Chạy bất đồng bộ/ngầm cho sản phẩm FAIL).

        Args:
            frame: Ảnh numpy hệ màu BGR từ OpenCV (HxWx3)
            defect_only: Nếu True (chế độ Tier-2 trong Kiến trúc Kép), bỏ qua lớp "OK"
                khi chọn nhãn — vì Tier-1 đã chốt FAIL trước khi gọi tới đây, nên Tier-2
                chỉ cần trả lời "lỗi LOẠI gì", luôn cho ra một dạng khuyết tật cụ thể.
        Returns:
            dict: {
                defect_type: "Crushed"|"Torn"|"Dirty"|"None",
                confidence: float,
                candidates: [{"label": str, "confidence": float}, ...]
            }
        """
        if self.multiclass_model is None and self.multiclass_interpreter is None:
            # DEMO Mode
            import random
            defect_type = random.choice(["Crushed", "Torn", "Dirty"])
            conf = round(random.uniform(0.70, 0.98), 2)
            candidates = [
                {"label": defect_type, "confidence": conf},
                {"label": "OK", "confidence": round(1.0 - conf, 2)}
            ]
            return {
                "defect_type": defect_type,
                "confidence": conf,
                "candidates": candidates
            }

        try:
            # Tiền xử lý dùng chung (BGR -> resize -> RGB -> MobileNetV2 preprocess_input)
            batch = self._preprocess(frame)

            # Chạy suy luận đa lớp
            if self.is_multiclass_tflite:
                self.multiclass_interpreter.set_tensor(self.mc_input_details[0]['index'], batch)
                self.multiclass_interpreter.invoke()
                probabilities = self.multiclass_interpreter.get_tensor(self.mc_output_details[0]['index'])[0]
            else:
                probabilities = self.multiclass_model.predict(batch, verbose=0)[0]

            # Tìm nhãn có xác suất cao nhất.
            # Ở chế độ defect_only (Tier-2), che lớp "OK" để chỉ chọn trong các dạng lỗi thật.
            if defect_only:
                ok_idx = self.MULTICLASS_LABELS.index("OK")
                masked = probabilities.copy()
                masked[ok_idx] = -1.0
                max_idx = int(np.argmax(masked))
            else:
                max_idx = int(np.argmax(probabilities))
            defect_type = self.MULTICLASS_LABELS[max_idx]
            confidence = float(probabilities[max_idx])

            # Tạo danh sách ứng cử viên candidates được sắp xếp giảm dần theo độ tin cậy
            candidates = []
            for idx, prob in enumerate(probabilities):
                candidates.append({
                    "label": self.MULTICLASS_LABELS[idx],
                    "confidence": round(float(prob), 4)
                })
            candidates = sorted(candidates, key=lambda x: x["confidence"], reverse=True)

            # Nếu nhãn cao nhất là OK, nghĩa là không có lỗi
            final_defect = defect_type if defect_type != "OK" else "None"

            return {
                "defect_type": final_defect,
                "confidence": round(confidence, 4),
                "candidates": candidates
            }

        except Exception as e:
            print(f"⚠️ Multiclass Inference error: {e}")
            return {
                "defect_type": "ERROR",
                "confidence": 0.0,
                "candidates": []
            }
