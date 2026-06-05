"""
src/ui/main_app.py  — [Thành viên A & B]
Giao diện Dashboard chính (CustomTkinter) kết nối Camera thời gian thực,
chạy suy luận AI nén TFLite, ghi log và điều khiển thiết bị ngoại vi Arduino.
"""
import os
import time
from datetime import datetime
import tkinter as tk
from tkinter import messagebox
import cv2
import customtkinter as ctkinter
from PIL import Image, ImageTk

# Import các module lõi từ hệ thống
from src.core.inspection import InspectionPipeline, draw_hud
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

        # Lõi điều phối kiểm định HEADLESS — cùng một lõi này được Web Dashboard tái sử dụng.
        # GUI chỉ còn lo phần hiển thị; toàn bộ logic AI/voting/reject/log nằm trong pipeline.
        self.pipeline = InspectionPipeline(
            config, engine, logger=self.logger, gpio=self.gpio,
            event_callback=self._on_pipeline_event,
        )

        # Trạng thái vận hành hệ thống
        self.is_scanning = False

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

        # Thống kê đã được pipeline khôi phục từ CSV trong __init__ của nó — chỉ cần vẽ lên UI.
        self._update_stats_ui()
        self._restore_history_from_csv()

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
            text="COMVIS BOX AI — CONVEYOR QUALITY INSPECTION", 
            font=ctkinter.CTkFont(size=18, weight="bold", family="Segoe UI")
        )
        self.lbl_title.pack(side="left", anchor="w")
        
        self.lbl_status_badge = ctkinter.CTkLabel(
            header_frame,
            text="⏸️ SYSTEM PAUSED",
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
        self.lbl_video = ctkinter.CTkLabel(video_outer_frame, text="Press [Start Scanning] to activate live feed", text_color="#55555A")
        self.lbl_video.grid(row=0, column=0, sticky="nsew")
        
        # Table Frame: Bảng Lịch sử Quét Gần Nhất
        history_frame = ctkinter.CTkFrame(left_panel, fg_color="#121214", corner_radius=10)
        history_frame.grid(row=2, column=0, padx=15, pady=15, sticky="nsew")
        
        lbl_hist_title = ctkinter.CTkLabel(
            history_frame,
            text="📋 RECENT SCAN HISTORY",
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
        self.card_total = self._create_stat_card(stats_frame, "TOTAL SCANNED", "0", "#2196F3", 0, 0)
        # Card 2: Đạt chuẩn (OK) (Hàng 0, Cột 1)
        self.card_ok = self._create_stat_card(stats_frame, "ACCEPTED (OK)", "0 (100.0%)", "#4CAF50", 0, 1)
        # Card 3: Phát hiện lỗi (FAIL) (Hàng 1, Cột 0)
        self.card_fail = self._create_stat_card(stats_frame, "REJECTED (FAIL)", "0 (0.0%)", "#F44336", 1, 0)
        # Card 4: Hiệu năng phần cứng (Hàng 1, Cột 1)
        self.card_perf = self._create_stat_card(stats_frame, "AI LATENCY", "0.00 ms (0 FPS)", "#9C27B0", 1, 1)
        
        # 2. Khối Điều khiển & Cấu hình Model Info
        controls_frame = ctkinter.CTkFrame(right_panel, fg_color="#1E1E24", corner_radius=12)
        controls_frame.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        controls_frame.grid_columnconfigure(0, weight=1)
        controls_frame.grid_columnconfigure(1, weight=1)
        
        lbl_ctrl_title = ctkinter.CTkLabel(
            controls_frame, 
            text="🎮 SYSTEM CONTROL PANEL", 
            font=ctkinter.CTkFont(size=12, weight="bold")
        )
        lbl_ctrl_title.grid(row=0, column=0, columnspan=2, padx=15, pady=10, sticky="w")
        
        # Các nút bấm
        self.btn_start = ctkinter.CTkButton(
            controls_frame, 
            text="▶️ START SCANNING", 
            fg_color="#2E7D32", 
            hover_color="#1B5E20",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._start_scanning
        )
        self.btn_start.grid(row=1, column=0, padx=10, pady=8, sticky="ew")
        
        self.btn_stop = ctkinter.CTkButton(
            controls_frame, 
            text="⏸️ PAUSE SCANNING", 
            fg_color="#B71C1C", 
            hover_color="#7F0000",
            state="disabled",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._stop_scanning
        )
        self.btn_stop.grid(row=1, column=1, padx=10, pady=8, sticky="ew")
        
        self.btn_export = ctkinter.CTkButton(
            controls_frame, 
            text="📊 EXPORT EXCEL REPORT", 
            fg_color="#1565C0", 
            hover_color="#0D47A1",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._export_excel
        )
        self.btn_export.grid(row=2, column=0, padx=10, pady=8, sticky="ew")
        
        self.btn_inject_fail = ctkinter.CTkButton(
            controls_frame, 
            text="🚨 INJECT DEFECT", 
            fg_color="#E65100", 
            hover_color="#B33F00",
            font=ctkinter.CTkFont(size=11, weight="bold"),
            command=self._inject_simulated_failure
        )
        self.btn_inject_fail.grid(row=2, column=1, padx=10, pady=8, sticky="ew")
        
        # Nút Reset Hệ Thống
        self.btn_reset = ctkinter.CTkButton(
            controls_frame, 
            text="🔄 RESET SYSTEM", 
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
            text="📊 DEFECT DISTRIBUTION STATISTICS",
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
                self.lbl_model_info.configure(text="🤖 AI Model: TFLite Float16 | Config: configs/settings.yaml")
        except Exception as e:
            self.lbl_model_info.configure(text="🤖 AI Model: TFLite Float16 | Config: configs/settings.yaml")

    def _restore_history_from_csv(self):
        """Khôi phục 5 bản ghi quét gần nhất từ file CSV để hiển thị lên bảng UI."""
        if not os.path.exists(self.logger.log_file):
            return
        try:
            import csv
            rows = []
            with open(self.logger.log_file, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rows.append(row)
            # Lấy 5 dòng cuối cùng
            recent_rows = rows[-5:]
            # Đảo ngược thứ tự để dòng mới nhất lên đầu
            for row in reversed(recent_rows):
                dt_str = row.get("timestamp", "")
                try:
                    dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
                    ts = dt.strftime("%H:%M:%S")
                except ValueError:
                    ts = dt_str.split()[-1] if len(dt_str.split()) > 1 else dt_str
                
                res = row.get("result", "")
                dtype = row.get("defect_type", "None")
                status = f"FAIL ({dtype})" if (res == "FAIL" and dtype != "None") else res
                
                try:
                    conf = float(row.get("confidence", 1.0))
                except ValueError:
                    conf = 1.0
                
                self.history_data.append({
                    "time": ts,
                    "id": row.get("product_id", ""),
                    "result": status,
                    "conf": f"{conf*100:.2f}%"
                })
            self._update_history_ui_table()
        except Exception as e:
            print(f"[WARNING] Khong the khoi phuc lich su UI tu CSV: {e}")

    def _start_scanning(self):
        """Khởi động luồng đọc camera và quét sản phẩm."""
        if not self.is_scanning:
            if self.camera.open():
                self.is_scanning = True
                self.pipeline.reset_runtime()
                self.btn_start.configure(state="disabled")
                self.btn_stop.configure(state="normal")
                self.lbl_status_badge.configure(
                    text="🟢 ACTIVE - INSPECTING CONVEYOR",
                    text_color="#4CAF50",
                    fg_color="#0A2F0A"
                )
                # Kích hoạt vòng lặp cập nhật frame camera
                self._update_video_feed()
            else:
                messagebox.showerror("Camera Error", "Cannot connect to Camera! Please check device connections or 'source' in configs/settings.yaml.")

    def _stop_scanning(self):
        """Tạm dừng quét sản phẩm."""
        if self.is_scanning:
            self.is_scanning = False
            self.pipeline.reset_runtime()
            self.camera.close()
            self.btn_start.configure(state="normal")
            self.btn_stop.configure(state="disabled")
            self.lbl_status_badge.configure(
                text="⏸️ SYSTEM PAUSED",
                text_color="#FFA000",
                fg_color="#332200"
            )
            self.lbl_video.configure(image="", text="Press [Start Scanning] to activate live feed", text_color="#55555A")

    def _update_video_feed(self):
        """Vòng lặp đọc frame từ Camera, gọi lõi kiểm định và vẽ HUD."""
        if not self.is_scanning:
            return

        success, frame = self.camera.read_frame()
        if success and frame is not None:
            # Toàn bộ quyết định AI (ROI → presence → gate → voting → reject/audit/log)
            # nằm trong lõi pipeline dùng chung; GUI chỉ vẽ HUD và cập nhật widget.
            result = self.pipeline.process(frame)
            draw_hud(frame, result)
            self._apply_result_to_widgets(result)
            self._render_video_frame(frame)

        # Lặp lại sau 33ms (đạt xấp xỉ ~30 FPS)
        self.after(33, self._update_video_feed)

    def _apply_result_to_widgets(self, result):
        """Cập nhật badge trạng thái + card hiệu năng từ kết quả pipeline."""
        state = result["state"]
        if state in ("WAITING", "OBJECT_TOO_SMALL"):
            self.card_perf.configure(text="AI idle (0 FPS)")
            self.lbl_status_badge.configure(
                text="⏳ WAITING FOR PRODUCT", text_color="#B0BEC5", fg_color="#263238"
            )
        elif state == "GATED":
            self.card_perf.configure(text="AI gated (0 FPS)")
            self.lbl_status_badge.configure(
                text="⚠️ INVALID OBJECT (GATED)", text_color="#FFB74D", fg_color="#3A2600"
            )
        else:  # OK / FAIL
            self.card_perf.configure(text=f"{result['avg_latency_ms']:.2f} ms ({result['fps']:.1f} FPS)")
            self.lbl_status_badge.configure(
                text="🟢 INSPECTING PRODUCT", text_color="#4CAF50", fg_color="#0A2F0A"
            )
        self._update_stats_ui()

    def _on_pipeline_event(self, event, data):
        """Nhận sự kiện từ pipeline (có thể từ luồng audit) và marshal an toàn về main thread."""
        self.after(0, lambda: self._handle_pipeline_event(event, data))

    def _handle_pipeline_event(self, event, data):
        """Cập nhật bảng lịch sử + thống kê khi pipeline chốt một sản phẩm."""
        if event == "product_logged" and data.get("status") == "OK":
            self._add_to_history(data.get("product_id"), "OK", data.get("confidence") or 0.0)
        elif event == "audit_complete":
            dtype = data.get("defect_type")
            self._add_to_history(data.get("product_id"), f"FAIL ({dtype})", data.get("confidence") or 0.0)
            print(f"📊 [Async Audit] Product {data.get('product_id')} classified as FAIL ({dtype})")
        self._update_stats_ui()

    def _render_video_frame(self, frame):
        """Hiển thị frame OpenCV lên khung video Tkinter."""
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(frame_rgb)
        img_pil = img_pil.resize((760, 420), Image.Resampling.LANCZOS)

        img_tk = ImageTk.PhotoImage(image=img_pil)
        self.lbl_video.img_tk = img_tk
        self.lbl_video.configure(image=img_tk, text="")

    def _update_stats_ui(self):
        """Cập nhật các chỉ số hiển thị trên thẻ thống kê (đọc từ pipeline — nguồn sự thật duy nhất)."""
        s = self.pipeline.stats()
        total, ok, fail = s["total"], s["ok"], s["fail"]
        self.card_total.configure(text=str(total))

        ok_percentage = (ok / total * 100) if total > 0 else 100.0
        self.card_ok.configure(text=f"{ok} ({ok_percentage:.1f}%)")

        fail_percentage = (fail / total * 100) if total > 0 else 0.0
        self.card_fail.configure(text=f"{fail} ({fail_percentage:.1f}%)")

        # Cập nhật phân bổ khuyết tật đa lớp (Giai đoạn 4)
        if hasattr(self, "lbl_defect_dist"):
            self.lbl_defect_dist.configure(
                text=f"💥 Crushed: {s['crushed']}  |  ✂️ Torn: {s['torn']}  |  🧹 Dirty: {s['dirty']}"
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
        self.txt_history.insert(tk.END, f"{'TIME':<12} | {'PRODUCT ID':<15} | {'RESULT':<10} | {'AI CONFIDENCE':<15}\n")
        self.txt_history.insert(tk.END, "-" * 60 + "\n")
        
        if not self.history_data:
            self.txt_history.insert(tk.END, "\n               No products scanned yet.\n")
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
            fake_total = self.pipeline.register_manual_fail()
            product_id = f"P{fake_total:05d}"
            self._add_to_history(product_id, "FAIL", 0.9854)
            self._update_stats_ui()
            self.gpio.trigger_reject()
            return

        # Nếu đang quét, ép buffer voting có 3 phiếu FAIL liên tiếp để kích hoạt reject tự nhiên
        self.pipeline.inject_failure_votes()
        print("🚨 Đã bơm tín hiệu lỗi nhân tạo (Inject defect signal)!")

    def _export_excel(self):
        """Xuất báo cáo Excel chuyên nghiệp ra thư mục báo cáo."""
        export_path = os.path.join(os.path.dirname(os.path.abspath(self.config["system"]["log_file"])), "reports", f"BaoCao_ComvisBox_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
        success = self.exporter.export(export_path)
        if success:
            # Tạo popup thông báo đẹp mắt
            dialog = ctkinter.CTkLabel(self, text="") # Dùng để trỏ thông báo
            messagebox.showinfo("Success", f"Excel report exported successfully at:\n{export_path}")
        else:
            messagebox.showerror("Failed", "Failed to export report! Please run scanning first to generate historical records.")
        
    def _reset_system(self):
        """Xóa toàn bộ lịch sử quét, reset bộ đếm và làm sạch file log CSV."""
        confirm = messagebox.askyesno(
            "Confirm Reset", 
            "Are you sure you want to reset all statistics and clear all scan logs (including CSV history and images)?"
        )
        if confirm:
            # 1. Reset bộ đếm & trạng thái runtime trong lõi pipeline
            self.pipeline.reset_counts()
            self.pipeline.reset_runtime()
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
                
                messagebox.showinfo("Success", "System statistics and logs have been reset successfully!")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to clear log files: {e}")

    def run(self):
        """Chạy ứng dụng chính."""
        self.mainloop()
        # Đảm bảo đóng camera khi thoát
        self._stop_scanning()
        self.gpio.close()
