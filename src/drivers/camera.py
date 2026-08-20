"""
src/drivers/camera.py  — [Thành viên B]
Quản lý kết nối Camera: Webcam USB, IP Cam (điện thoại), Industrial Cam,
hoặc giả lập quét ảnh tĩnh từ thư mục test_images để chạy demo khi không có camera phần cứng.
"""
import os
import cv2
import numpy as np


class CameraDriver:
    def __init__(self, config: dict):
        self.source = config["source"]          # 0 hoặc URL hoặc "simulation"
        self.width = config.get("width", 1280)
        self.height = config.get("height", 720)
        self.fps = config.get("fps", 30)
        self.cap = None
        self.is_simulation = False
        self.sim_images = []
        self.sim_index = 0

    def open(self) -> bool:
        """Mở kết nối camera hoặc kích hoạt chế độ giả lập."""
        if str(self.source).lower() == "simulation":
            self.is_simulation = True
            # Tìm nạp ảnh từ thư mục test_images
            sim_dir = "test_images"
            if not os.path.exists(sim_dir):
                # Fallback nếu chạy ở thư mục khác
                sim_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "test_images")
            
            if os.path.exists(sim_dir):
                files = sorted([f for f in os.listdir(sim_dir) if f.endswith((".png", ".jpg", ".jpeg"))])
                self.sim_images = []
                for f in files:
                    img_path = os.path.join(sim_dir, f)
                    img = cv2.imread(img_path)
                    if img is not None:
                        self.sim_images.append(img)
            
            if not self.sim_images:
                print("❌ Không tìm thấy ảnh giả lập trong thư mục test_images/")
                return False
            
            print(f"🎬 Chế độ giả lập Camera được kích hoạt với {len(self.sim_images)} ảnh mẫu.")
            self.sim_index = 0
            return True

        self.is_simulation = False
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
        """Đọc một frame từ camera hoặc trả về ảnh giả lập kế tiếp."""
        if self.is_simulation:
            if not self.sim_images:
                return False, None
            # Đọc ảnh hiện tại trong chuỗi giả lập
            raw_img = self.sim_images[self.sim_index]
            
            # Tạo nền xám tối (giả lập mặt băng chuyền) có kích thước của camera
            background = np.zeros((self.height, self.width, 3), dtype=np.uint8)
            background[:] = 30  # Màu xám tối của băng chuyền
            
            # Thay vì kéo giãn cả bức ảnh hộp đã crop, ta đặt ảnh chiếc hộp kích thước 500x500
            # ở chính giữa tâm của nền băng chuyền để khi crop ROI (500x500) sẽ thu hồi chính xác ảnh gốc.
            box_size = 500
            box_resized = cv2.resize(raw_img, (box_size, box_size))
            
            y1 = (self.height - box_size) // 2
            x1 = (self.width - box_size) // 2
            background[y1:y1+box_size, x1:x1+box_size] = box_resized
            
            # Mỗi ảnh giả lập sẽ được hiển thị lặp lại một số frame để mô phỏng băng chuyền trôi chậm
            # Giả sử mỗi hộp chạy qua trong vòng 1.5 giây (khoảng 45 frames ở 30 FPS)
            # Ta chuyển ảnh kế tiếp sau mỗi 45 frames
            if not hasattr(self, "_sim_frame_count"):
                self._sim_frame_count = 0
            self._sim_frame_count += 1
            if self._sim_frame_count >= 45:
                self._sim_frame_count = 0
                self.sim_index = (self.sim_index + 1) % len(self.sim_images)
                
            return True, background

        if self.cap is None or not self.cap.isOpened():
            return False, None
        return self.cap.read()

    def close(self):
        """Đóng kết nối camera."""
        if self.cap:
            self.cap.release()
            self.cap = None
            print("📷 Camera đã đóng.")
        if self.is_simulation:
            print("🎬 Đã tắt chế độ giả lập Camera.")

    def snapshot(self, save_path: str):
        """Chụp và lưu một ảnh tĩnh."""
        ok, frame = self.read_frame()
        if ok:
            cv2.imwrite(save_path, frame)
            print(f"📸 Ảnh đã lưu: {save_path}")
        return ok, frame

