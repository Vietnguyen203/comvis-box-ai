"""
src/ui/main_app.py  — [Thành viên A & B]
Giao diện Dashboard chính (CustomTkinter) kết nối Camera thời gian thực,
chạy suy luận AI nén TFLite, ghi log và điều khiển thiết bị ngoại vi Arduino.
"""
import os
import time
import collections
from datetime import datetime
import tkinter as tk
from tkinter import messagebox
import cv2
import customtkinter as ctkinter
from PIL import Image, ImageTk

# Import các module lõi từ hệ thống
from src.services.logger import Logger
from src.services.exporter import ExcelExporter
from src.drivers.gpio import GPIOHandler


class App(ctkinter.CTk):
    def __init__(self, camera, engine, config):
        super().__init__()
        
        self.camera = camera
        self.engine = engine
        self.config = config
        
        # Khởi tạo các Service phụ trợ
        self.logger = Logger(config)
        self.exporter = ExcelExporter(config["system"]["log_file"])
        self.gpio = GPIOHandler(config)
        
        # Trạng thái vận hành hệ thống
        self.is_scanning = False
        self.total_count = 0
        self.ok_count = 0
        self.fail_count = 0
        self.crushed_count = 0
        self.torn_count = 0
        self.dirty_count = 0
        self.inference_times = []  # Lưu lịch sử độ trễ để tính trung bình
        
        # Buffer bầu chọn đa khung hình (Multi-frame Voting)
        self.voting_buffer = collections.deque(maxlen=5)

        # Cảm biến hiện diện phần mềm trong ROI: chỉ gọi AI khi có vật thể đủ lớn đi vào vùng quét
        self.bg_frame_roi = None
        self.roi_width = config.get("vision", {}).get("roi_width", 300)
        self.roi_height = config.get("vision", {}).get("roi_height", 300)
        self.presence_min_area = config.get("vision", {}).get("presence_min_area", 12000)
        self.presence_small_area = config.get("vision", {}).get("presence_small_area", 1000)
        self.presence_diff_threshold = config.get("vision", {}).get("presence_diff_threshold", 25)
        self.box_gate_enabled = config.get("vision", {}).get("box_gate_enabled", True)
        self.box_min_coverage = config.get("vision", {}).get("box_min_coverage", 0.07)
        self.box_max_coverage = config.get("vision", {}).get("box_max_coverage", 1.00)
        self.box_min_aspect_ratio = config.get("vision", {}).get("box_min_aspect_ratio", 0.45)
        self.box_max_aspect_ratio = config.get("vision", {}).get("box_max_aspect_ratio", 2.20)
        self.box_min_rectangularity = config.get("vision", {}).get("box_min_rectangularity", 0.04)
        
        # Các tham số lọc cạnh Canny và Morphology cấu hình động
        vision_cfg = config.get("vision", {})
        self.box_gate_canny_th1 = vision_cfg.get("box_gate_canny_th1", 50)
        self.box_gate_canny_th2 = vision_cfg.get("box_gate_canny_th2", 150)
        self.box_gate_dilate_iter = vision_cfg.get("box_gate_dilate_iter", 2)
        self.box_gate_close_iter = vision_cfg.get("box_gate_close_iter", 2)
        
        # Biến trung gian lưu mặt nạ hiện diện chuyển động và vết bounding box thực tế
        self.current_presence_mask = None
        self.last_detected_bbox = None
        self.active_defect_display = None
        
        # Cơ chế Cooldown tránh kích hoạt gạt liên tục cho cùng 1 hộp lỗi
        self.last_reject_time = 0
        self.reject_cooldown = 2.0  # Giây
        
        # Cơ chế Cooldown tránh ghi nhận liên tục cho cùng một hộp đạt chất lượng (OK)
        self.last_ok_time = 0
        self.ok_cooldown = 3.0  # Giây
        
        # Danh sách lịch sử hiển thị trên bảng UI (tối đa 5 dòng gần nhất)
        self.history_data = []
        
        # Thiết lập cấu hình Window chính
        self.title(f"🚀 {config['system']['name']} - Dashboard Điều Khiển v{config['system']['version']}")
        self.geometry("1280x820")
        ctkinter.set_appearance_mode("dark")
        ctkinter.set_default_color_theme("blue")
        
        # Khởi tạo toàn bộ giao diện UI
        self._build_ui()
        
        # Nạp các thông số AI từ file cấu hình JSON nếu có
        self._load_official_metrics()
        
        # Khôi phục thống kê số lượng từng dạng lỗi từ file log CSV
        self._load_defect_counts_from_csv()
        self._update_stats_ui()

    def _build_ui(self):
        """Khởi tạo layout Dashboard Dark Mode Premium."""
        # Chia layout lưới chính: 1 hàng duy nhất, 2 cột chính
        self.grid_columnconfigure(0, weight=3) # Cột trái: Live Video + Bảng Lịch sử (rộng hơn)
        self.grid_columnconfigure(1, weight=1) # Cột phải: Thống kê + Bảng điều khiển
        self.grid_rowconfigure(0, weight=1)
        
        # ==========================================
        # CỘT TRÁI (LEFT PANEL)
        # ==========================================
        left_panel = ctkinter.CTkFrame(self, corner_radius=15, fg_color="#1E1E24")
        left_panel.grid(row=0, column=0, padx=15, pady=15, sticky="nsew")
        left_panel.grid_columnconfigure(0, weight=1)
        left_panel.grid_rowconfigure(0, weight=0) # Header
        left_panel.grid_rowconfigure(1, weight=2) # Video
        left_panel.grid_rowconfigure(2, weight=1) # Lịch sử quét
        
        # Left Panel Header
        header_frame = ctkinter.CTkFrame(left_panel, height=50, fg_color="transparent")
        header_frame.grid(row=0, column=0, padx=15, pady=10, sticky="ew")
        
        self.lbl_title = ctkinter.CTkLabel(
            header_frame, 
            text="COMVIS BOX AI — GIÁM SÁT CHẤT LƯỢNG BĂNG TẢI", 
            font=ctkinter.CTkFont(size=18, weight="bold", family="Segoe UI")
        )
        self.lbl_title.pack(side="left", anchor="w")
        
        self.lbl_status_badge = ctkinter.CTkLabel(
            header_frame,
            text="⏸️ HỆ THỐNG ĐANG TẠM DỪNG",
            font=ctkinter.CTkFont(size=12, weight="bold"),
            text_color="#FFA000",
            fg_color="#332200",
            corner_radius=8,
            padx=10,
            pady=4
        )
        self.lbl_status_badge.pack(side="right", anchor="e")
        
        # Live Video Viewport Frame
        video_outer_frame = ctkinter.CTkFrame(left_panel, fg_color="#121214", corner_radius=10)
        video_outer_frame.grid(row=1, column=0, padx=15, pady=5, sticky="nsew")
        video_outer_frame.grid_columnconfigure(0, weight=1)
        video_outer_frame.grid_rowconfigure(0, weight=1)
        
        # Nhãn canvas chứa ảnh Camera
        self.lbl_video = ctkinter.CTkLabel(video_outer_frame, text="Nhấn [Khởi Động Quét] để bật Camera Live", text_color="#55555A")
        self.lbl_video.grid(row=0, column=0, sticky="nsew")
        
        # Table Frame: Bảng Lịch sử Quét Gần Nhất
        history_frame = ctkinter.CTkFrame(left_panel, fg_color="#121214", corner_radius=10)
        history_frame.grid(row=2, column=0, padx=15, pady=15, sticky="nsew")
        
        lbl_hist_title = ctkinter.CTkLabel(
            history_frame,
            text="📋 LỊCH SỬ QUÉT GẦN NHẤT",
            font=ctkinter.CTkFont(size=12, weight="bold")
        )
        lbl_hist_title.pack(anchor="w", padx=15, pady=8)
        
        # Bảng hiển thị giả lập bằng CTkTextbox để hiển thị log sạch sẽ
        self.txt_history = ctkinter.CTkTextbox(
            history_frame, 
            font=ctkinter.CTkFont(size=11, family="Consolas"), 
            fg_color="transparent", 
            activate_scrollbars=False
        )
        self.txt_history.pack(fill="both", expand=True, padx=15, pady=(0, 10))
        self._update_history_ui_table()

        # ==========================================
        # CỘT PHẢI (RIGHT PANEL)
        # ==========================================
        right_panel = ctkinter.CTkFrame(self, corner_radius=15, fg_color="#151518")
        right_panel.grid(row=0, column=1, padx=(0, 15), pady=15, sticky="nsew")
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(0, weight=0) # Thống kê (Cards) - Chiếm vừa đủ chỗ trống
        right_panel.grid_rowconfigure(1, weight=1) # Panel Điều khiển - Chiếm toàn bộ không gian còn lại
        
        # 1. Khối Thống kê (Cards) - Bố cục 2x2 cực kỳ khoa học để tiết kiệm 50% chiều cao!
        stats_frame = ctkinter.CTkFrame(right_panel, fg_color="transparent")
        stats_frame.grid(row=0, column=0, padx=15, pady=10, sticky="nsew")
        stats_frame.grid_columnconfigure(0, weight=1)
        stats_frame.grid_columnconfigure(1, weight=1)
        
        # Card 1: Tổng sản phẩm quét (Hàng 0, Cột 0)
        self.card_total = self._create_stat_card(stats_frame, "TỔNG SẢN PHẨM QUÉT", "0", "#2196F3", 0, 0)
        # Card 2: Đạt chuẩn (OK) (Hàng 0, Cột 1)
        self.card_ok = self._create_stat_card(stats_frame, "ĐẠT CHẤT LƯỢNG (OK)", "0 (100.0%)", "#4CAF50", 0, 1)
        # Card 3: Phát hiện lỗi (FAIL) (Hàng 1, Cột 0)
        self.card_fail = self._create_stat_card(stats_frame, "PHÁT HIỆN LỖI (FAIL)", "0 (0.0%)", "#F44336", 1, 0)
        # Card 4: Hiệu năng phần cứng (Hàng 1, Cột 1)
        self.card_perf = self._create_stat_card(stats_frame, "ĐỘ TRỄ SUY LUẬN AI", "0.00 ms (0 FPS)", "#9C27B0", 1, 1)
        
        # 2. Khối Điều khiển & Cấu hình Model Info
        controls_frame = ctkinter.CTkFrame(right_panel, fg_color="#1E1E24", corner_radius=12)
        controls_frame.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        controls_frame.grid_columnconfigure(0, weight=1)
        controls_frame.grid_columnconfigure(1, weight=1)
        
        lbl_ctrl_title = ctkinter.CTkLabel(
            controls_frame, 
            text="🎮 BẢNG ĐIỀU KHIỂN HỆ THỐNG", 
            font=ctkinter.CTkFont(size=12, weight="bold")
        )
        lbl_ctrl_title.grid(row=0, column=0, columnspan=2, padx=15, pady=10, sticky="w")
        
        # Các nút bấm
        self.btn_start = ctkinter.CTkButton(
            controls_frame, 
            text="▶️ KHỞI ĐỘNG QUÉT", 
            fg_color="#2E7D32", 
            hover_color="#1B5E20",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._start_scanning
        )
        self.btn_start.grid(row=1, column=0, padx=10, pady=8, sticky="ew")
        
        self.btn_stop = ctkinter.CTkButton(
            controls_frame, 
            text="⏸️ TẠM DỪNG QUÉT", 
            fg_color="#B71C1C", 
            hover_color="#7F0000",
            state="disabled",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._stop_scanning
        )
        self.btn_stop.grid(row=1, column=1, padx=10, pady=8, sticky="ew")
        
        self.btn_export = ctkinter.CTkButton(
            controls_frame, 
            text="📊 XUẤT BÁO CÁO EXCEL", 
            fg_color="#1565C0", 
            hover_color="#0D47A1",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._export_excel
        )
        self.btn_export.grid(row=2, column=0, padx=10, pady=8, sticky="ew")
        
        self.btn_inject_fail = ctkinter.CTkButton(
            controls_frame, 
            text="🚨 GIẢ LẬP LỖI", 
            fg_color="#E65100", 
            hover_color="#B33F00",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._inject_simulated_failure
        )
        self.btn_inject_fail.grid(row=2, column=1, padx=10, pady=8, sticky="ew")
        
        # Nút Reset Hệ Thống
        self.btn_reset = ctkinter.CTkButton(
            controls_frame, 
            text="🔄 RESET HỆ THỐNG", 
            fg_color="#37474F", 
            hover_color="#263238",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._reset_system
        )
        self.btn_reset.grid(row=3, column=0, columnspan=2, padx=10, pady=8, sticky="ew")
        
        # Model Info Label ở góc dưới điều khiển (đẩy xuống hàng 4)
        self.lbl_model_info = ctkinter.CTkLabel(
            controls_frame,
            text="Model: Nạp thông số...",
            font=ctkinter.CTkFont(size=10, slant="italic"),
            text_color="#888888"
        )
        self.lbl_model_info.grid(row=4, column=0, columnspan=2, padx=15, pady=10, sticky="w")

        # Phân bổ khuyết tật đa lớp (Phần mở rộng Giai đoạn 4)
        self.lbl_defect_dist_title = ctkinter.CTkLabel(
            controls_frame,
            text="📊 THỐNG KÊ PHÂN BỔ KHUYẾT TẬT",
            font=ctkinter.CTkFont(size=11, weight="bold")
        )
        self.lbl_defect_dist_title.grid(row=5, column=0, columnspan=2, padx=15, pady=(5, 2), sticky="w")

        self.lbl_defect_dist = ctkinter.CTkLabel(
            controls_frame,
            text="💥 Crushed: 0  |  ✂️ Torn: 0  |  🧹 Dirty: 0",
            font=ctkinter.CTkFont(size=10, weight="bold"),
            text_color="#FFA000"
        )
        self.lbl_defect_dist.grid(row=6, column=0, columnspan=2, padx=15, pady=(0, 10), sticky="ew")

    def _create_stat_card(self, parent, title, value, border_color, row, col):
        """Tạo một thẻ thống kê (Card) nổi bật."""
        card = ctkinter.CTkFrame(parent, height=75, fg_color="#1E1E24", corner_radius=10, border_width=1, border_color="#33333A")
        card.grid(row=row, column=col, padx=4, pady=4, sticky="ew")
        card.grid_columnconfigure(0, weight=1)
        
        # Đường sọc màu ở rìa trái của Card để nhận biết
        indicator = ctkinter.CTkFrame(card, width=4, fg_color=border_color)
        indicator.pack(side="left", fill="y", padx=(0, 10))
        
        info_frame = ctkinter.CTkFrame(card, fg_color="transparent")
        info_frame.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        
        lbl_title = ctkinter.CTkLabel(
            info_frame, 
            text=title, 
            font=ctkinter.CTkFont(size=10, weight="bold"),
            text_color="#AAAAAA"
        )
        lbl_title.pack(anchor="w")
        
        lbl_value = ctkinter.CTkLabel(
            info_frame, 
            text=value, 
            font=ctkinter.CTkFont(size=16, weight="bold", family="Segoe UI")
        )
        lbl_value.pack(anchor="w")
        
        return lbl_value

    def _load_official_metrics(self):
        """Tự động nạp file tflite_official_metrics.json để hiển thị thông số AI chính thức."""
        import json
        json_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(self.config["system"]["log_file"]))), "report", "tflite_official_metrics.json")
        try:
            if os.path.exists(json_path):
                with open(json_path, "r", encoding="utf-8") as f:
                    metrics = json.load(f)
                size_mb = metrics["model"]["model_size_mb"]
                acc = metrics.get("accuracy", 0.9597) * 100
                th = metrics["recommended_thresholds"]["safety_recall_at_least_95_percent"]["fail_threshold"]
                info_text = f"🤖 AI: TFLite FP16 ({size_mb:.2f}MB) | Test Acc: {acc:.1f}% | Safety TH: {th:.2f}"
                self.lbl_model_info.configure(text=info_text)
                print(f"✅ Nạp thông tin AI chính thức từ file tflite_official_metrics.json thành công!")
            else:
                self.lbl_model_info.configure(text="🤖 AI Model: TFLite Float16 | Cấu hình: configs/settings.yaml")
        except Exception as e:
            self.lbl_model_info.configure(text="🤖 AI Model: TFLite Float16 | Cấu hình: configs/settings.yaml")

    def _load_defect_counts_from_csv(self):
        """Khôi phục thống kê số lượng từng dạng lỗi từ file log CSV."""
        crushed = 0
        torn = 0
        dirty = 0
        total = 0
        ok = 0
        fail = 0
        try:
            if os.path.exists(self.logger.log_file):
                import csv
                with open(self.logger.log_file, "r", newline="", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        total += 1
                        res = row.get("result", "")
                        if res == "OK":
                            ok += 1
                        elif res == "FAIL":
                            fail += 1
                            dtype = row.get("defect_type", "")
                            if dtype == "Crushed":
                                crushed += 1
                            elif dtype == "Torn":
                                torn += 1
                            elif dtype == "Dirty":
                                dirty += 1
        except Exception as e:
            print(f"[WARNING] Khong the khoi phuc thong ke tu CSV: {e}")
        
        self.total_count = total
        self.ok_count = ok
        self.fail_count = fail
        self.crushed_count = crushed
        self.torn_count = torn
        self.dirty_count = dirty

    def _start_scanning(self):
        """Khởi động luồng đọc camera và quét sản phẩm."""
        if not self.is_scanning:
            if self.camera.open():
                self.is_scanning = True
                self.bg_frame_roi = None
                self.voting_buffer.clear()
                self.btn_start.configure(state="disabled")
                self.btn_stop.configure(state="normal")
                self.lbl_status_badge.configure(
                    text="🟢 BĂNG TẢI HOẠT ĐỘNG - ĐANG QUÉT",
                    text_color="#4CAF50",
                    fg_color="#0A2F0A"
                )
                # Kích hoạt vòng lặp cập nhật frame camera
                self._update_video_feed()
            else:
                messagebox.showerror("Lỗi Camera", "Không kết nối được Camera! Vui lòng kiểm tra lại kết nối thiết bị phần cứng hoặc nguồn Video (source) trong configs/settings.yaml.")

    def _stop_scanning(self):
        """Tạm dừng quét sản phẩm."""
        if self.is_scanning:
            self.is_scanning = False
            self.bg_frame_roi = None
            self.voting_buffer.clear()
            self.camera.close()
            self.btn_start.configure(state="normal")
            self.btn_stop.configure(state="disabled")
            self.lbl_status_badge.configure(
                text="⏸️ HỆ THỐNG ĐANG TẠM DỪNG",
                text_color="#FFA000",
                fg_color="#332200"
            )
            self.lbl_video.configure(image="", text="Nhấn [Khởi Động Quét] để bật Camera Live", text_color="#55555A")

    def _update_video_feed(self):
        """Vòng lặp đọc frame từ Camera, chạy AI và vẽ HUD."""
        if not self.is_scanning:
            return
            
        success, frame = self.camera.read_frame()
        if success and frame is not None:
            # Xác định tọa độ Vùng nhận diện trung tâm (ROI Box)
            h, w, _ = frame.shape
            box_w, box_h = min(self.roi_width, w), min(self.roi_height, h)
            x1, y1 = (w - box_w) // 2, (h - box_h) // 2
            x2, y2 = x1 + box_w, y1 + box_h
            
            # Cắt ảnh vùng nhận diện ROI (Crop to ROI) để triệt tiêu nhiễu nền (mặt người, tủ sách...)
            roi_frame = frame[y1:y2, x1:x2]

            presence_status, presence_area = self._detect_roi_presence(roi_frame)
            if presence_status != "INSPECTING":
                self.voting_buffer.clear()
                hud_color = (128, 128, 128) if presence_status == "WAITING" else (0, 165, 255)
                hud_label = "AI STATUS: WAITING FOR PRODUCT" if presence_status == "WAITING" else "AI STATUS: OBJECT TOO SMALL"
                cv2.rectangle(frame, (x1, y1), (x2, y2), hud_color, 2)
                cv2.putText(frame, hud_label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, hud_color, 2)
                cv2.putText(frame, f"ROI motion area: {presence_area:.0f}", (x1, y2 + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, hud_color, 2)
                self.card_perf.configure(text="AI idle (0 FPS)")
                self.lbl_status_badge.configure(
                    text="⏳ ĐANG CHỜ SẢN PHẨM",
                    text_color="#B0BEC5",
                    fg_color="#263238"
                )
                self._render_video_frame(frame)
                self.after(33, self._update_video_feed)
                return

            self.lbl_status_badge.configure(
                text="🟢 ĐANG KIỂM TRA SẢN PHẨM",
                text_color="#4CAF50",
                fg_color="#0A2F0A"
            )

            box_gate = self._classify_box_gate(roi_frame)
            if box_gate["status"] != "VALID_BOX":
                self.voting_buffer.clear()
                hud_color = (0, 165, 255)
                hud_label = f"AI STATUS: {box_gate['status']} ({box_gate['reason']})"
                cv2.rectangle(frame, (x1, y1), (x2, y2), hud_color, 2)
                cv2.putText(frame, hud_label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.55, hud_color, 2)
                cv2.putText(
                    frame,
                    f"Gate: cov {box_gate['coverage']:.2f} | ar {box_gate['aspect_ratio']:.2f} | rect {box_gate['rectangularity']:.2f}",
                    (x1, y2 + 24),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    hud_color,
                    2,
                )
                self.card_perf.configure(text="AI gated (0 FPS)")
                self.lbl_status_badge.configure(
                    text="⚠️ VẬT THỂ KHÔNG HỢP LỆ",
                    text_color="#FFB74D",
                    fg_color="#3A2600"
                )
                self._render_video_frame(frame)
                self.after(33, self._update_video_feed)
                return
            
            # 1. Chạy suy luận AI CHỈ TRÊN VÙNG ROI CẮT ĐƯỢC
            start_time = time.time()
            predict_result = self.engine.predict(roi_frame)
            latency = (time.time() - start_time) * 1000 # ms
            
            # Tính trung bình trễ AI
            self.inference_times.append(latency)
            if len(self.inference_times) > 50:
                self.inference_times.pop(0)
            avg_latency = sum(self.inference_times) / len(self.inference_times)
            fps = 1000 / avg_latency if avg_latency > 0 else 0
            
            # Cập nhật Card hiệu năng
            self.card_perf.configure(text=f"{avg_latency:.2f} ms ({fps:.1f} FPS)")
            
            # 2. Cơ chế Bầu chọn Đa khung hình (Multi-frame Voting)
            # Thêm nhãn FAIL (0) hoặc OK (1) vào hàng đợi voting
            # Lưu ý: predict_result["status"] có thể là "OK" hoặc "FAIL"
            self.voting_buffer.append(1 if predict_result["status"] == "OK" else 0)
            
            # Phân tích kết quả sau bầu chọn:
            # Nếu số lượng ảnh FAIL (0) trong buffer của 5 frames gần nhất >= 3, kết luận là sản phẩm lỗi thực tế
            fail_votes = self.voting_buffer.count(0)
            
            final_status = "OK"
            if len(self.voting_buffer) == 5 and fail_votes >= 3:
                final_status = "FAIL"
            
            # 3. Vẽ HUD lên frame hiển thị (được vẽ trên frame gốc để hiển thị toàn cảnh)
            # Định nghĩa màu sắc HUD dựa trên kết quả cuối cùng
            hud_color = (0, 255, 0) if final_status == "OK" else (0, 0, 255) # BGR
            hud_label = f"AI STATUS: {final_status} ({predict_result['confidence']*100:.1f}%)"
            
            # Override HUD label and color if detailed defect type is available from async audit
            if final_status == "FAIL":
                current_t = time.time()
                if hasattr(self, "active_defect_display") and self.active_defect_display is not None:
                    if current_t - self.active_defect_display["timestamp"] < 2.5:
                        dtype = self.active_defect_display["type"]
                        hud_label = f"AI STATUS: FAIL - {dtype.upper()} ({predict_result['confidence']*100:.1f}%)"
                        if dtype == "Crushed":
                            hud_color = (0, 165, 255) # Orange (BGR)
                        elif dtype == "Torn":
                            hud_color = (0, 0, 255) # Red (BGR)
                        elif dtype == "Dirty":
                            hud_color = (0, 215, 255) # Yellow-orange (BGR)
            
            # Vẽ hộp ROI tâm tĩnh làm vùng quy chiếu
            cv2.rectangle(frame, (x1, y1), (x2, y2), (80, 80, 80), 1) # Viền ROI tĩnh nét mảnh sang trọng
            
            # --- VẼ BOUNDING BOX ĐỘNG CỦA HỘP DO BOXGATE PHÁT HIỆN ---
            if hasattr(self, "last_detected_bbox") and self.last_detected_bbox is not None:
                bx, by, bw, bh = self.last_detected_bbox
                # Chuyển đổi tọa độ tương đối từ ROI sang Frame gốc
                bx_cam = x1 + bx
                by_cam = y1 + by
                
                # Vẽ khung Bounding Box bám sát sản phẩm thực tế
                cv2.rectangle(frame, (bx_cam, by_cam), (bx_cam + bw, by_cam + bh), hud_color, 2)
                # Nhãn phụ hiển thị chỉ số đo đạc dưới cạnh hộp
                metrics_label = f"Cov: {box_gate['coverage']:.2f} | AR: {box_gate['aspect_ratio']:.2f} | Rect: {box_gate['rectangularity']:.2f}"
                cv2.putText(frame, metrics_label, (bx_cam, by_cam + bh + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, hud_color, 1)
            else:
                # Fallback vẽ hộp ROI nếu không lấy được bbox chi tiết
                cv2.rectangle(frame, (x1, y1), (x2, y2), hud_color, 2)

            cv2.putText(frame, hud_label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, hud_color, 2)
            
            # Vẽ viền ngoài màn hình LED nhấp nháy đỏ khi phát hiện lỗi
            if final_status == "FAIL":
                border_color = (0, 0, 255)
                dtype_str = "🚨 PRODUCT DEFECT DETECTED 🚨"
                if hasattr(self, "active_defect_display") and self.active_defect_display is not None:
                    if time.time() - self.active_defect_display["timestamp"] < 2.5:
                        dtype = self.active_defect_display["type"]
                        dtype_str = f"🚨 FAIL - {dtype.upper()} DETECTED 🚨"
                        if dtype == "Crushed":
                            border_color = (0, 165, 255)
                        elif dtype == "Torn":
                            border_color = (0, 0, 255)
                        elif dtype == "Dirty":
                            border_color = (0, 215, 255)
                
                cv2.rectangle(frame, (0, 0), (w, h), border_color, 10)
                cv2.putText(frame, dtype_str, (w//2 - 220, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, border_color, 3)
            
            # 4. Lưu log và Kích hoạt Arduino gạt lỗi (Reject Mechanism)
            current_time = time.time()
            if final_status == "FAIL" and (current_time - self.last_reject_time) > self.reject_cooldown:
                # Kích hoạt phần cứng gạt lỗi tức thời ở biên (Trễ 0ms)
                self.gpio.trigger_reject()
                self.last_reject_time = current_time
                
                # Cập nhật số liệu thống kê cục bộ lập tức
                self.total_count += 1
                self.fail_count += 1
                
                # Chuẩn bị luồng ngầm chạy mô hình đa lớp bất đồng bộ (Async Audit)
                import threading
                
                # Tính ID sản phẩm trước để tránh trùng lặp khi chạy đa luồng
                self.logger._product_counter += 1
                product_id = f"P{self.logger._product_counter:05d}"
                # Lùi counter lại để hàm log() thực tế tự động cộng và khớp ID!
                self.logger._product_counter -= 1
                
                # Tạo bản sao của roi và frame để tránh xung đột luồng
                roi_copy = roi_frame.copy()
                frame_copy = frame.copy()
                binary_conf = predict_result["confidence"]
                
                def run_multiclass_audit(roi_img, frame_img, p_id, b_conf):
                    # Gọi mô hình TFLite đa lớp để phân loại chi tiết dạng lỗi
                    audit_res = self.engine.predict_multiclass(roi_img)
                    
                    # Cập nhật trạng thái hiển thị chi tiết cho luồng chính
                    self.active_defect_display = {
                        "type": audit_res["defect_type"],
                        "timestamp": time.time()
                    }

                    # Tăng bộ đếm loại lỗi tương ứng
                    dtype = audit_res["defect_type"]
                    if dtype == "Crushed":
                        self.crushed_count += 1
                    elif dtype == "Torn":
                        self.torn_count += 1
                    elif dtype == "Dirty":
                        self.dirty_count += 1
                    
                    # Ghép kết quả đa lớp vào bản ghi
                    final_res = {
                        "status": "FAIL",
                        "confidence": b_conf,
                        "defect_type": dtype
                    }
                    # Ghi log CSV & Lưu ảnh minh chứng
                    self.logger.log(final_res, frame_img)
                    
                    # Thêm vào bảng lịch sử UI hiển thị dạng lỗi chi tiết
                    self._add_to_history(p_id, f"FAIL ({dtype})", b_conf)
                    
                    # Cập nhật hiển thị số liệu thống kê an toàn trên luồng chính
                    self.after(0, self._update_stats_ui)
                    
                    print(f"📊 [Async Audit] Product {p_id} classified as FAIL ({dtype})")

                # Chạy background thread ngầm
                t = threading.Thread(target=run_multiclass_audit, args=(roi_copy, frame_copy, product_id, binary_conf))
                t.daemon = True
                t.start()
                
            elif final_status == "OK" and (current_time - self.last_ok_time) > self.ok_cooldown:
                # Ghi nhận log sản phẩm đạt chất lượng (OK) vào CSV và lưu ảnh minh chứng
                predict_result["defect_type"] = "None"
                product_id = self.logger.log(predict_result, frame)
                self.last_ok_time = current_time
                
                # Cập nhật số liệu thống kê cục bộ
                self.total_count += 1
                self.ok_count += 1
                
                # Cập nhật bảng lịch sử hiển thị trên giao diện UI
                self._add_to_history(product_id, final_status, predict_result["confidence"])

            # Cập nhật số lượng hiển thị thực tế (để demo mượt, ta hiển thị trực quan)
            # Cập nhật số liệu Cards
            self._update_stats_ui()

            # 5. Chuyển đổi OpenCV Frame ➔ PIL ImageTk để hiển thị trên Label Tkinter
            self._render_video_frame(frame)
            
        # Lặp lại sau 33ms (đạt xấp xỉ ~30 FPS)
        self.after(33, self._update_video_feed)


    def _detect_roi_presence(self, roi_frame):
        """Phát hiện ROI có sản phẩm đủ lớn hay chỉ là nền trống/vật nhỏ."""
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

        # Lưu trữ mặt nạ chuyển động nhị phân để phục vụ thuật toán Masked Canny của BoxGate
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

    def _classify_box_gate(self, roi_frame):
        """Lọc vật lạ bằng luật hình học trước khi đưa ROI vào model OK/FAIL."""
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
        
        use_mask = hasattr(self, "current_presence_mask") and self.current_presence_mask is not None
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

    def _render_video_frame(self, frame):
        """Hiển thị frame OpenCV lên khung video Tkinter."""
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(frame_rgb)
        img_pil = img_pil.resize((760, 420), Image.Resampling.LANCZOS)

        img_tk = ImageTk.PhotoImage(image=img_pil)
        self.lbl_video.img_tk = img_tk
        self.lbl_video.configure(image=img_tk, text="")

    def _update_stats_ui(self):
        """Cập nhật các chỉ số hiển thị trên thẻ thống kê."""
        self.card_total.configure(text=str(self.total_count))
        
        ok_percentage = (self.ok_count / self.total_count * 100) if self.total_count > 0 else 100.0
        self.card_ok.configure(text=f"{self.ok_count} ({ok_percentage:.1f}%)")
        
        fail_percentage = (self.fail_count / self.total_count * 100) if self.total_count > 0 else 0.0
        self.card_fail.configure(text=f"{self.fail_count} ({fail_percentage:.1f}%)")

        # Cập nhật phân bổ khuyết tật đa lớp (Giai đoạn 4)
        if hasattr(self, "lbl_defect_dist"):
            self.lbl_defect_dist.configure(
                text=f"💥 Crushed: {self.crushed_count}  |  ✂️ Torn: {self.torn_count}  |  🧹 Dirty: {self.dirty_count}"
            )

    def _add_to_history(self, product_id, status, confidence):
        """Thêm kết quả quét vào lịch sử UI hiển thị."""
        ts = datetime.now().strftime("%H:%M:%S")
        self.history_data.insert(0, {
            "time": ts,
            "id": product_id,
            "result": status,
            "conf": f"{confidence*100:.2f}%"
        })
        # Giới hạn hiển thị tối đa 5 bản ghi gần nhất
        if len(self.history_data) > 5:
            self.history_data.pop()
            
        self._update_history_ui_table()

    def _update_history_ui_table(self):
        """Vẽ lại bảng lịch sử quét trên giao diện UI."""
        self.txt_history.configure(state="normal")
        self.txt_history.delete("1.0", tk.END)
        
        # Header cột
        self.txt_history.insert(tk.END, f"{'THỜI GIAN':<12} | {'MÃ SẢN PHẨM':<15} | {'KẾT QUẢ':<10} | {'ĐỘ TIN CẬY AI':<15}\n")
        self.txt_history.insert(tk.END, "-" * 60 + "\n")
        
        if not self.history_data:
            self.txt_history.insert(tk.END, "\n               Chưa có dữ liệu sản phẩm được quét.\n")
        else:
            for item in self.history_data:
                res_str = f"🚨 {item['result']}" if item["result"] == "FAIL" else f"✅ {item['result']}"
                self.txt_history.insert(
                    tk.END, 
                    f"{item['time']:<12} | {item['id']:<15} | {res_str:<10} | {item['conf']:<15}\n"
                )
        
        self.txt_history.configure(state="disabled")

    def _inject_simulated_failure(self):
        """Nút giả lập: Bơm tín hiệu lỗi FAIL nhân tạo để test hệ thống."""
        if not self.is_scanning:
            # Nếu chưa chạy camera, cho phép cộng trực tiếp vào thống kê để test UI
            self.total_count += 1
            self.fail_count += 1
            product_id = f"P{self.total_count:05d}"
            self._add_to_history(product_id, "FAIL", 0.9854)
            self._update_stats_ui()
            self.gpio.trigger_reject()
            return
            
        # Nếu đang quét, ép buffer voting có 3 phiếu FAIL liên tiếp để kích hoạt reject tự nhiên
        self.voting_buffer.clear()
        self.voting_buffer.append(0)
        self.voting_buffer.append(0)
        self.voting_buffer.append(0)
        print("🚨 Đã bơm tín hiệu lỗi nhân tạo (Inject defect signal)!")

    def _export_excel(self):
        """Xuất báo cáo Excel chuyên nghiệp ra thư mục báo cáo."""
        export_path = os.path.join(os.path.dirname(os.path.abspath(self.config["system"]["log_file"])), "reports", f"BaoCao_ComvisBox_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
        success = self.exporter.export(export_path)
        if success:
            # Tạo popup thông báo đẹp mắt
            dialog = ctkinter.CTkLabel(self, text="") # Dùng để trỏ thông báo
            messagebox.showinfo("Thành Công", f"Đã xuất báo cáo Excel thành công tại:\n{export_path}")
        else:
            messagebox.showerror("Thất Bại", "Không xuất được báo cáo! Vui lòng chạy quét để có dữ liệu lịch sử quét trước.")
        
    def _reset_system(self):
        """Xóa toàn bộ lịch sử quét, reset bộ đếm và làm sạch file log CSV."""
        confirm = messagebox.askyesno(
            "Xác Nhận Reset", 
            "Bạn có chắc chắn muốn reset toàn bộ số liệu thống kê và xóa tất cả lịch sử quét (bao gồm cả file log CSV và ảnh lỗi) không?"
        )
        if confirm:
            # 1. Reset các biến số liệu trong bộ nhớ
            self.total_count = 0
            self.ok_count = 0
            self.fail_count = 0
            self.crushed_count = 0
            self.torn_count = 0
            self.dirty_count = 0
            self.inference_times.clear()
            self.voting_buffer.clear()
            self.bg_frame_roi = None
            self.history_data.clear()
            
            # Cập nhật hiển thị lên UI lập tức
            self._update_stats_ui()
            self._update_history_ui_table()
            self.card_perf.configure(text="0.00 ms (0 FPS)")
            
            # 2. Xóa và khởi tạo lại các file dữ liệu cứng
            try:
                # Xóa file log CSV cũ
                if os.path.exists(self.logger.log_file):
                    os.remove(self.logger.log_file)
                # Kêu gọi logger sinh lại file CSV trống có tiêu đề
                self.logger._ensure_files()
                
                # Xóa và làm sạch các thư mục lưu ảnh lỗi và ảnh OK
                for img_dir in [self.logger.defect_dir, self.logger.ok_dir]:
                    if os.path.exists(img_dir):
                        import shutil
                        shutil.rmtree(img_dir)
                        os.makedirs(img_dir, exist_ok=True)
                
                messagebox.showinfo("Thành Công", "Hệ thống đã được reset sạch sẽ về trạng thái ban đầu!")
            except Exception as e:
                messagebox.showerror("Lỗi", f"Không thể xóa tệp tin log: {e}")

    def run(self):
        """Chạy ứng dụng chính."""
        self.mainloop()
        # Đảm bảo đóng camera khi thoát
        self._stop_scanning()
        self.gpio.close()
