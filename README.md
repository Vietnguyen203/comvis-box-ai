# Comvis Box AI 🤖📦 — Industrial Box Defect Monitoring System
> **Hệ thống AI giám sát chất lượng sản phẩm băng tải tích hợp Kiến trúc Kép tối ưu biên (Dual-Tier Hybrid) & Xử lý đa lớp thời gian thực.**

[![Python Version](https://img.shields.io/badge/python-3.10%20%7C%203.11-blue.svg)](https://www.python.org/)
[![TensorFlow](https://img.shields.io/badge/TensorFlow-2.16%20%7C%202.21-orange.svg)](https://tensorflow.org)
[![OpenCV](https://img.shields.io/badge/OpenCV-4.13-green.svg)](https://opencv.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110-blue.svg)](https://fastapi.tiangolo.com)
[![CustomTkinter](https://img.shields.io/badge/CustomTkinter-5.2-darkblue.svg)](https://github.com/tomschimansky/CustomTkinter)

---

## 🌟 Các Tính Năng Đột Phá Lõi (Key Core Capabilities)

Hệ thống **Comvis Box AI** đã được thiết kế và tối ưu hoàn chỉnh cho các dây chuyền băng tải QC công nghiệp với các giải thuật xử lý biên cao cấp:

1. **Software Presence Sensor (Cảm biến tiệm cận phần mềm):** Nhận diện chuyển động ROI thời gian thực bằng thuật toán trừ nền động OpenCV (`cv2.absdiff` và Gaussian Blur). Hệ thống tự động ở trạng thái `WAITING` (ngắt hoàn toàn luồng suy luận AI để tiết kiệm 100% CPU/GPU) và chỉ kích hoạt gọi AI khi phát hiện vật thể đủ diện tích đi vào vùng quét.
2. **Masked Canny Box Gate (Bộ lọc hình học chống nhiễu nền):** Lọc bỏ nhiễu vân băng tải, các dị vật không hợp lệ (tay, bút bi, ngón tay) bằng quy tắc hình học OpenCV (`Aspect Ratio`, `Coverage`, `Rectangularity`). Thuật toán chạy tích chập Canny trên ảnh gốc trước rồi che phủ bằng mặt nạ chuyển động giúp vẽ **Bounding Box động khít 100% hình học hộp thực tế**.
3. **Kiến Trúc Kép Tối Ưu Biên (Dual-Tier Hybrid Pipeline):**
   * **Tầng 1 (Thời gian thực ở Biên):** Gọi mô hình nén **TFLite Float16 Nhị phân** (`box_defect_model_optimized_fp16.tflite`) siêu tốc với độ trễ **~5.8ms (đạt ~170 FPS)** và thuật toán bầu chọn **Multi-frame Voting (3/5)**. Tránh báo động giả và kích hoạt piston cơ khí gạt sản phẩm lỗi trễ 0ms.
   * **Tầng 2 (Phân tích Đa lớp offline ngầm):** Khi Tầng 1 báo `FAIL`, hệ thống kích hoạt luồng phụ bất đồng bộ (`threading.Thread`) gọi mô hình **TFLite Float16 Đa lớp** (`box_defect_model_multiclass_fp16.tflite`) để phân loại chính xác dạng khuyết tật: `Crushed` (Bẹp móp), `Torn` (Rách thủng) hoặc `Dirty` (Bẩn/Dơ). Không làm sụt giảm FPS của luồng camera chính (giữ vững 30 FPS mượt mà).
4. **Dashboard Desktop CustomTkinter Premium:** Giao diện Dark mode hiển thị camera live vẽ bounding box động đổi màu theo dạng lỗi, tích hợp KPI tổng lượng quét, tỷ lệ đạt chuẩn, độ trễ và **bảng thống kê lỗi đa lớp** tự động khôi phục số liệu từ tệp log CSV khi khởi động.
5. **FastAPI & Static Web Dashboard:** Tích hợp máy chủ API FastAPI cấp dữ liệu MJPEG camera stream, thống kê thời gian thực và lịch sử quét chi tiết có phân loại lỗi lên màn hình Web Monitoring từ xa.
6. **Báo cáo openpyxl Excel Chuyên nghiệp:** Tự động ghi nhận loại khuyết tật đa lớp và xuất tệp Excel `.xlsx` cao cấp có tô màu phân loại khuyết tật có điều kiện trực quan.

---

## 📐 Kiến Trúc Luồng Xử Lý (System Pipeline Architecture)

```mermaid
graph TD
    A[Camera Frame 1280x720] --> B[Crop Center ROI 500x500]
    B --> C{Presence Sensor?<br>OpenCV AbsDiff}
    C -- Nền trống/Nhiễu nhỏ --> D[State: WAITING FOR PRODUCT<br>AI Idle 0 FPS]
    C -- Vật thể đủ lớn --> E{Box Gate?<br>Aspect/Coverage/Rect}
    E -- Không hợp lệ / Dị vật --> F[State: UNKNOWN / NOT_READY<br>AI Gated]
    E -- Khớp hình học hộp --> G[Tier 1: TFLite Binary Model<br>optimized_fp16.tflite]
    G --> H{Prediction?<br>Threshold >= 0.75}
    H -- OK >= 0.75 --> I[State: OK<br>Save log & OK Image]
    H -- FAIL / Borderline --> J[Multi-frame Voting 3/5]
    J -- PASS --> I
    J -- FAIL --> K[🚨 TRIGGER REJECT PISTON<br>Hardware Latency 0ms]
    K --> L[Launch Async Background Thread<br>Multiclass Audit]
    L --> M[Tier 2: TFLite Multiclass Model<br>multiclass_fp16.tflite]
    M --> N[Classify Defect: Crushed / Torn / Dirty]
    N --> O[Save Defect Image & Write log CSV]
    O --> P[Update GUI Stats & Conditional Excel Report]
```

---

## 🛠️ Hướng Dẫn Cài Đặt (Setup Instructions)

Dự án hỗ trợ trình quản lý gói siêu tốc **`uv`** (Astral) để tự động hóa môi trường cực kỳ ổn định, hoặc có thể dùng `python -m venv` truyền thống.

### Cách 1: Sử dụng `uv` (Khuyên dùng - Tốc độ cài đặt < 5 giây)
1. **Cài đặt `uv`:**
   * **Windows (PowerShell):**
     ```powershell
     powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
     ```
2. **Khởi tạo môi trường và cài đặt tự động:**
   ```bash
   cd comvis-box
   uv venv
   uv pip install -r requirements.txt
   ```

### Cách 2: Sử dụng Python `venv` truyền thống
```bash
cd comvis-box
python -m venv .venv
# Kích hoạt trên Windows:
.venv\Scripts\activate
# Kích hoạt trên Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
```

---

## 🚀 Hướng Dẫn Khởi Chạy (Execution Guide)

### 1. Chạy Ứng Dụng Dashboard Desktop Chính (Tkinter GUI)
```bash
uv run main.py
```
*   **💡 Chế độ DEMO thông minh:** Nếu máy tính không cắm camera thật hoặc thiếu file cấu hình phần cứng, app sẽ tự động chuyển sang chế độ giả lập Webcam & giả lập AI predictions mà không gây crash, cho phép đội UI/UX làm việc độc lập 100%.

### 2. Chạy Web Dashboard (FastAPI)

**Cách A — Native (dev):**
```bash
uv run -m uvicorn src.web.app:app --reload --port 8000
```

**Cách B — Docker (1 lệnh, khuyên dùng để deploy):**
```bash
docker compose up --build
```
*   Web là server headless nên đóng gói Docker rất gọn (image lean chỉ gồm dependency web). Models `.tflite` build sẵn trong image; `logs/`, `configs/`, `report/` mount ra host.
*   **Lưu ý camera:** Docker Desktop trên Windows/Mac **không truy cập được USB webcam** → chỉnh `camera.source` trong `configs/settings.yaml` sang luồng mạng (IP/RTSP), hoặc chạy Linux + bỏ comment `devices: /dev/video0` trong `docker-compose.yml`. Không có camera thì dashboard vẫn hiển thị KPI/lịch sử từ log.
*   Desktop GUI **không** đóng Docker (Tkinter + webcam + serial chạy native tốt hơn).

*   Mở trình duyệt truy cập: **`http://localhost:8000`** để theo dõi live stream, KPI tổng hợp, phân bổ loại lỗi và lịch sử quét từ xa.

### 3. Chạy Kiểm Định Tích Hỏng Ngoại Tuyến (Testing Team)
```bash
uv run scripts/test_image_pipeline.py
```
*   Chạy mô phỏng toàn bộ chuỗi thuật toán xử lý đối với 8 ảnh tĩnh mẫu trong `test_images/`. Kết quả in trực tiếp dạng bảng lên console và lưu báo cáo CSV tại `report/image_pipeline_results.csv`.

---

## 🔬 Hướng Dẫn Tái Lập AI & Dataset từ Đầu (Reproduction)

Để phục vụ bàn giao outsource hoặc đào tạo lại mô hình AI đa lớp (Validation Accuracy **93.12%**, Test Accuracy thực tế của bản TFLite triển khai **89.09%** trên tập niêm phong 596 ảnh) y hệt máy gốc nhờ hạt giống tĩnh (`RANDOM_SEED = 42`), bạn chỉ cần làm theo hướng dẫn từng bước chi tiết tại:
👉 **[REPRODUCTION_GUIDE.md](file:///d:/money/2-Comvis%20Box/comvis-box/REPRODUCTION_GUIDE.md)**

---

## 📁 Cấu Trúc Thư Mục Chuẩn Hóa (Project Directory Structure)

```text
comvis-box/
├── configs/
│   └── settings.yaml       # File cấu hình trung tâm (ROI, Threshold, Canny, COM Port)
├── models/
│   ├── box_defect_model_optimized_fp16.tflite   # Mô hình nhị phân biên (4.6MB)
│   └── box_defect_model_multiclass_fp16.tflite  # Mô hình đa lớp biên (4.6MB)
├── scripts/
│   ├── auto_cluster.py     # AI Auto-Clustering (Phân cụm tự động tập FAIL)
│   ├── prepare_multiclass.py# Resize & Chuẩn màu RGB cho đa lớp
│   ├── split_multiclass.py  # Stratified split phân tầng tỉ lệ vàng 70/15/15
│   ├── train_multiclass.py  # Huấn luyện MobileNetV2 Softmax 4 nhãn
│   ├── compress_multiclass.py# Quantize mô hình đa lớp sang Float16
│   └── test_image_pipeline.py# Script kiểm định tích hợp ngoại tuyến (8/8 PASS)
├── src/
│   ├── core/
│   │   └── inference.py    # Inference Engine (Dual-Model & Softmax decoder)
│   ├── drivers/
│   │   ├── camera.py       # Driver OpenCV camera (hỗ trợ mô phỏng)
│   │   └── gpio.py         # Handler GPIO gạt piston (Demo/Simulation mode)
│   ├── ui/
│   │   └── main_app.py     # GUI CustomTkinter (Async audit, HUD, BBox, Auto-Restore)
│   ├── services/
│   │   ├── logger.py       # Logging CSV & Lưu trữ ảnh khuyết tật
│   │   └── exporter.py     # openpyxl Excel Exporter (Tô màu phân loại lỗi)
│   └── web/
│       ├── app.py          # FastAPI Server entrypoint
│       ├── pipeline.py     # Web runtime inspection pipeline
│       └── schemas.py      # Pydantic schemas (hỗ trợ defect_type)
├── web_dashboard/          # Tệp tĩnh frontend Web Dashboard (HTML, JS, CSS)
├── test_images/            # Tập 8 ảnh mẫu kiểm thử offline & Labels CSV
└── logs/                   # Thư mục lưu trữ lịch sử quét & ảnh lỗi thực tế (ignored)
```