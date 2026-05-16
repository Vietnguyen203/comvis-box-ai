"""
src/drivers/camera.py  — [Thành viên B]
Quản lý kết nối Camera: Webcam USB, IP Cam (điện thoại), Industrial Cam.
"""
import cv2


class CameraDriver:
    def __init__(self, config: dict):
        self.source = config["source"]          # 0 hoặc URL
        self.width = config.get("width", 1280)
        self.height = config.get("height", 720)
        self.fps = config.get("fps", 30)
        self.cap = None

    def open(self) -> bool:
        """Mở kết nối camera."""
        self.cap = cv2.VideoCapture(self.source)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.cap.set(cv2.CAP_PROP_FPS, self.fps)

        if not self.cap.isOpened():
            print(f"❌ Không mở được camera: {self.source}")
            return False
        print(f"✅ Camera kết nối thành công: {self.source}")
        return True

    def read_frame(self):
        """Đọc một frame từ camera. Trả về (success, frame)."""
        if self.cap is None or not self.cap.isOpened():
            return False, None
        return self.cap.read()

    def close(self):
        """Đóng kết nối camera."""
        if self.cap:
            self.cap.release()
            print("📷 Camera đã đóng.")

    def snapshot(self, save_path: str):
        """Chụp và lưu một ảnh tĩnh."""
        ok, frame = self.read_frame()
        if ok:
            cv2.imwrite(save_path, frame)
            print(f"📸 Ảnh đã lưu: {save_path}")
        return ok, frame
