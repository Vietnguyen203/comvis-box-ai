import time
import threading
import cv2
import collections
from datetime import datetime

from src.drivers.camera import CameraDriver
from src.core.inference import InferenceEngine
from src.services.logger import Logger
from src.drivers.gpio import GPIOHandler
from src.web.state import state

class WebPipeline:
    def __init__(self, config):
        self.config = config
        self.camera = CameraDriver(config["camera"])
        self.engine = InferenceEngine(config["model"])
        self.logger = Logger(config)
        self.gpio = GPIOHandler(config)
        
        self.thread = None
        self.stop_event = threading.Event()
        
        self.voting_buffer = collections.deque(maxlen=5)
        self.bg_frame_roi = None
        
        vision_cfg = config.get("vision", {})
        self.roi_width = vision_cfg.get("roi_width", 300)
        self.roi_height = vision_cfg.get("roi_height", 300)
        self.presence_min_area = vision_cfg.get("presence_min_area", 12000)
        self.presence_small_area = vision_cfg.get("presence_small_area", 1000)
        self.presence_diff_threshold = vision_cfg.get("presence_diff_threshold", 25)
        
        self.last_reject_time = 0
        self.reject_cooldown = 2.0
        self.last_ok_time = 0
        self.ok_cooldown = 3.0

    def start(self):
        if not state.is_scanning:
            if self.camera.open():
                state.is_scanning = True
                state.pipeline_state = "INSPECTING"
                state.message = "started"
                self.stop_event.clear()
                self.bg_frame_roi = None
                self.voting_buffer.clear()
                self.thread = threading.Thread(target=self._loop, daemon=True)
                self.thread.start()
                return True
        return False

    def stop(self):
        if state.is_scanning:
            self.stop_event.set()
            if self.thread:
                self.thread.join(timeout=2.0)
            self.camera.close()
            state.is_scanning = False
            state.pipeline_state = "STOPPED"
            state.status = "STOPPED"
            state.message = "stopped"
            return True
        return False
        
    def _detect_roi_presence(self, roi_frame):
        gray = cv2.cvtColor(roi_frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if self.bg_frame_roi is None:
            self.bg_frame_roi = gray.copy().astype("float")
            return "WAITING", 0

        bg_uint8 = cv2.convertScaleAbs(self.bg_frame_roi)
        diff = cv2.absdiff(bg_uint8, gray)
        _, thresh = cv2.threshold(diff, self.presence_diff_threshold, 255, cv2.THRESH_BINARY)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, None, iterations=2)
        thresh = cv2.dilate(thresh, None, iterations=2)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        largest_area = max((cv2.contourArea(c) for c in contours), default=0)

        if largest_area >= self.presence_min_area:
            return "INSPECTING", largest_area

        cv2.accumulateWeighted(gray, self.bg_frame_roi, 0.05)
        if largest_area >= self.presence_small_area:
            return "OBJECT_TOO_SMALL", largest_area
        return "WAITING", 0

    def _loop(self):
        while not self.stop_event.is_set():
            success, frame = self.camera.read_frame()
            if not success or frame is None:
                time.sleep(0.01)
                continue
                
            h, w, _ = frame.shape
            box_w, box_h = min(self.roi_width, w), min(self.roi_height, h)
            x1, y1 = (w - box_w) // 2, (h - box_h) // 2
            x2, y2 = x1 + box_w, y1 + box_h
            
            roi_frame = frame[y1:y2, x1:x2]
            
            presence_status, presence_area = self._detect_roi_presence(roi_frame)
            state.pipeline_state = presence_status
            
            if presence_status != "INSPECTING":
                self.voting_buffer.clear()
                hud_color = (128, 128, 128) if presence_status == "WAITING" else (0, 165, 255)
                hud_label = "WAITING FOR PRODUCT" if presence_status == "WAITING" else "OBJECT TOO SMALL"
                cv2.rectangle(frame, (x1, y1), (x2, y2), hud_color, 2)
                cv2.putText(frame, hud_label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, hud_color, 2)
                
                state.gate_status = "None"
                state.ai_status = "None"
                state.status = "WAITING" if presence_status == "WAITING" else "OBJECT_TOO_SMALL"
                
                self._update_frame(frame)
                time.sleep(0.03)
                continue

            state.status = "INSPECTING"
            
            start_time = time.time()
            predict_result = self.engine.predict(roi_frame)
            latency = (time.time() - start_time) * 1000
            
            state.inference_times.append(latency)
            if len(state.inference_times) > 50:
                state.inference_times.pop(0)
            avg_latency = sum(state.inference_times) / len(state.inference_times)
            state.avg_latency_ms = avg_latency
            state.fps = 1000 / avg_latency if avg_latency > 0 else 0
            
            self.voting_buffer.append(1 if predict_result["status"] == "OK" else 0)
            fail_votes = self.voting_buffer.count(0)
            
            final_status = "OK"
            if len(self.voting_buffer) == 5 and fail_votes >= 3:
                final_status = "FAIL"
                
            state.ai_status = final_status
            state.confidence = predict_result['confidence']
            state.gate_status = "VALID_BOX"
            state.status = final_status

            hud_color = (0, 255, 0) if final_status == "OK" else (0, 0, 255)
            cv2.rectangle(frame, (x1, y1), (x2, y2), hud_color, 2)
            cv2.putText(frame, f"{final_status} ({predict_result['confidence']*100:.1f}%)", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, hud_color, 2)
            
            if final_status == "FAIL":
                cv2.rectangle(frame, (0, 0), (w, h), (0, 0, 255), 10)
                cv2.putText(frame, "PRODUCT DEFECT DETECTED", (w//2 - 200, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 3)

            current_time = time.time()
            if final_status == "FAIL" and (current_time - self.last_reject_time) > self.reject_cooldown:
                self.logger.log(predict_result, frame)
                self.gpio.trigger_reject()
                self.last_reject_time = current_time
                state.total_count += 1
                state.fail_count += 1
            elif final_status == "OK" and (current_time - self.last_ok_time) > self.ok_cooldown:
                self.logger.log(predict_result, frame)
                self.last_ok_time = current_time
                state.total_count += 1
                state.ok_count += 1
                
            self._update_frame(frame)
            time.sleep(0.03)
            
    def _update_frame(self, frame):
        ret, buffer = cv2.imencode('.jpg', frame)
        if ret:
            state.latest_frame_jpg = buffer.tobytes()
