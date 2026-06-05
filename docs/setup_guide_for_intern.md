# HƯỚNG DẪN CÀI ĐẶT & CHẠY LÕI DỰ ÁN (CORE APP) DÀNH CHO INTERN MỚI

Tài liệu này hướng dẫn chi tiết từ bước chuẩn bị môi trường, cài đặt thư viện phụ thuộc, cấu hình phần cứng giả lập, cho đến khởi chạy ứng dụng GUI Desktop chính (Tkinter CustomTkinter + AI TFLite).

---

## 📌 1. YÊU CẦU HỆ THỐNG TRƯỚC KHI CÀI ĐẶT
Trước khi bắt đầu, hãy đảm bảo máy tính cá nhân của bạn đã cài đặt các phần mềm sau:
*   **Git:** Dùng để quản lý mã nguồn.
*   **Python:** Khuyến nghị phiên bản **3.10** hoặc **3.11** (Tránh dùng 3.12+ do một số phiên bản TensorFlow cũ chưa hỗ trợ đầy đủ thư viện nhị phân).
*   **Webcam:** Có sẵn webcam trên laptop hoặc webcam cắm ngoài cổng USB (nếu không có, bạn vẫn có thể chạy ở chế độ giả lập).

---

## 🛠️ 2. CHUẨN BỊ MÔI TRƯỜNG & CÀI ĐẶT THƯ VIỆN

Bạn có 2 sự lựa chọn để thiết lập môi trường Python: **Cách A (Khuyên dùng - Dùng `uv`)** hoặc **Cách B (Dùng `venv` mặc định)**.

### CÁCH A: Sử dụng công cụ `uv` (Cực nhanh & Ổn định)
`uv` là trình quản lý gói thế hệ mới của Python, tốc độ cài đặt nhanh gấp 10 lần pip truyền thống.

1.  **Cài đặt `uv`:**
    *   **Windows (Mở PowerShell với quyền Admin):**
        ```powershell
        powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
        ```
    *   **macOS / Linux:**
        ```bash
        curl -LsSf https://astral.sh/uv/install.sh | sh
        ```
2.  **Di chuyển vào thư mục dự án và tạo môi trường ảo:**
    ```bash
    cd comvis-box
    uv venv
    ```
3.  **Cài đặt các thư viện cần thiết:**
    ```bash
    uv pip install -r requirements.txt
    ```

---

### CÁCH B: Sử dụng Python `venv` truyền thống
Nếu không muốn cài thêm `uv`, bạn có thể dùng công cụ tích hợp sẵn của Python.

1.  **Di chuyển vào thư mục dự án và tạo môi trường ảo:**
    ```bash
    cd comvis-box
    python -m venv .venv
    ```
2.  **Kích hoạt môi trường ảo (Virtual Environment):**
    *   **Windows (PowerShell):**
        ```powershell
        .venv\Scripts\activate.ps1
        ```
    *   **Windows (Command Prompt - CMD):**
        ```cmd
        .venv\Scripts\activate.bat
        ```
    *   **macOS / Linux:**
        ```bash
        source .venv/bin/activate
        ```
3.  **Nâng cấp pip và cài đặt thư viện:**
    ```bash
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    ```

---

## 📁 3. HIỂU CẤU TRÚC THƯ MỤC CỐT LÕI (CORE INTERN)
Khi làm việc với phần Core (Tkinter + AI), bạn chỉ cần tập trung vào các file/thư mục sau:

*   [configs/settings.yaml](file:///d:/money/2-Comvis%20Box/comvis-box/configs/settings.yaml): **File cấu hình trung tâm.** Bạn có thể chỉnh sửa webcam source, độ nhạy cảm biến tiệm cận phần mềm, kích thước ROI, và bật/tắt kết nối cơ khí Arduino ở đây mà không cần sửa code.
*   [models/](file:///d:/money/2-Comvis%20Box/comvis-box/models): Nơi lưu trữ các mô hình AI nhị phân và đa lớp dạng `.tflite` đã được lượng hóa tối ưu.
*   [src/ui/main_app.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/ui/main_app.py): Giao diện điều khiển chính viết bằng **CustomTkinter** (Dark Mode, KPIs, live feed camera, lịch sử bảng quét).
*   [src/core/inference.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/core/inference.py): Lõi nạp mô hình TFLite và chạy dự đoán AI nhị phân/đa lớp (Hỗ trợ chế độ giả lập ngẫu nhiên nếu thiếu thư viện TensorFlow hoặc lỗi nạp file model).
*   [src/drivers/camera.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/drivers/camera.py): Trình điều khiển camera OpenCV đọc dữ liệu từ webcam hoặc IP camera.
*   [src/drivers/gpio.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/drivers/gpio.py): Trình giao tiếp cổng COM (Serial) gửi tín hiệu điều khiển piston gạt sản phẩm lỗi tới Arduino.
*   [main.py](file:///d:/money/2-Comvis%20Box/comvis-box/main.py): **Entrypoint chính.** Chạy file này để khởi động toàn bộ ứng dụng lõi.

---

## ⚙️ 4. CẤU HÌNH THÔNG SỐ TRƯỚC KHI CHẠY
Hãy mở file [configs/settings.yaml](file:///d:/money/2-Comvis%20Box/comvis-box/configs/settings.yaml) bằng VS Code và kiểm tra các thông số sau:

1.  **Cài đặt Camera (`camera`):**
    ```yaml
    camera:
      source: 0                 # 0 = Webcam mặc định của máy tính | "http://IP:PORT/video" = Địa chỉ IP Cam
      width: 1280
      height: 720
      fps: 30
    ```
    *Mẹo: Nếu laptop của bạn không có webcam hoặc camera bị lỗi hỏng, ứng dụng vẫn hiển thị màn hình và cảnh báo nhưng bạn vẫn có thể kiểm thử giao diện nhờ nút giả lập.*

2.  **Cấu hình Arduino kết nối ngoại vi (`industrial`):**
    ```yaml
    industrial:
      enable_arduino: false     # ĐỂ LÀ FALSE nếu bạn không kết nối với kit Arduino vật lý thực tế!
      port: "COM3"
      baudrate: 9600
      pulse_duration: 0.5
    ```
    > [!IMPORTANT]
    > **Tuyệt đối lưu ý:** Nếu bạn đặt `enable_arduino: true` mà không cắm bo mạch Arduino vào cổng USB, ứng dụng sẽ báo lỗi cổng COM và có thể không chạy được. Hãy chắc chắn đặt thuộc tính này là `false` khi test offline trên máy cá nhân.

---

## 🚀 5. KHỞI CHẠY ỨNG DỤNG CORE

Đảm bảo bạn đang ở thư mục `comvis-box` và môi trường ảo đã được kích hoạt.

Chạy lệnh sau:
*   Nếu dùng **`uv`**:
    ```bash
    uv run main.py
    ```
*   Nếu dùng **Python thường**:
    ```bash
    python main.py
    ```

### Kết quả mong đợi:
1.  Giao diện Dashboard tối màu (Dark Mode Premium) hiển thị lên.
2.  Bảng thống kê KPIs (`TỔNG SẢN PHẨM QUÉT`, `ĐẠT CHẤT LƯỢNG`, `PHÁT HIỆN LỖI`) tự động tải lại dữ liệu lịch sử từ file [logs/history.csv](file:///d:/money/2-Comvis%20Box/comvis-box/logs/history.csv) (nếu đã chạy trước đó).
3.  Nhấp vào nút **`▶️ KHỞI ĐỘNG QUÉT`**: Đèn trạng thái chuyển sang màu xanh lá cây, camera bắt đầu hoạt động và truyền hình ảnh trực tiếp lên khung nhìn.

---

## 🚨 6. HƯỚNG DẪN TEST CÁC TÍNH NĂNG CHÍNH (DÀNH CHO INTERN)

### Test Chế Độ Quét & Nhận Diện AI Bình Thường (Có Camera):
*   Đặt một vỏ hộp nguyên vẹn (không bẹp, rách, bẩn) vào trung tâm vùng quét **ROI** (khung nét đứt màu trắng). Hệ thống sẽ tự kích hoạt trạng thái quét, ô bounding box màu xanh lá bao quanh và ghi nhận kết quả là `OK`.
*   Đặt một vỏ hộp bị móp méo, rách hoặc bẩn vào ROI. Hệ thống sẽ báo lỗi `FAIL` màu đỏ, đồng thời kích hoạt chuỗi Voting 3/5 liên tiếp để tránh nhiễu và lưu ảnh lỗi vào thư mục [logs/defect_images/](file:///d:/money/2-Comvis%20Box/comvis-box/logs/defect_images/).
*   Sau khi báo `FAIL`, một tiến trình ngầm (Async Background Thread) sẽ tự động gọi mô hình đa lớp phụ trợ để phân loại chi tiết lỗi xem đó là loại lỗi gì (`Crushed` - Móp méo, `Torn` - Rách nát, `Dirty` - Bẩn bám). Phân bổ lỗi sẽ được hiển thị ngay ở góc dưới cùng bên phải.

### Test Chế Độ Giả Lập (Khi Không Có Băng Tải/Vật Thể Thật):
Để tạo điều kiện cho các bạn intern có thể kiểm thử hệ thống phần mềm độc lập không phụ thuộc vào thiết bị cơ khí:
1.  Nhấp nút **`🚨 GIẢ LẬP LỖI`** (Inject Simulated Failure):
    *   Hệ thống sẽ giả lập bơm tín hiệu lỗi FAIL nhân tạo.
    *   Bạn sẽ thấy bộ đếm lỗi `FAIL` tăng lên, âm thanh hoặc tín hiệu cơ khí giả lập kích hoạt reject piston được hiển thị trên Console log: `🔌 [DEMO] Tín hiệu REJECT gửi (Arduino chưa bật)`.
    *   Lịch sử quét phía dưới sẽ ghi nhận thêm một sản phẩm lỗi `FAIL` với mã `Pxxxxx`.
2.  Nhấp nút **`📊 XUẤT BÁO CÁO EXCEL`**:
    *   Xuất tệp báo cáo chi tiết ra thư mục `logs/reports/BaoCao_ComvisBox_YYYYMMDD_HHMMSS.xlsx`.
    *   Hãy mở file Excel này ra xem, hệ thống có tự động cấu hình định dạng tô màu cảnh báo lỗi (Conditional Formatting) rất trực quan cho quản lý nhà máy.
3.  Nhấp nút **`🔄 RESET HỆ THỐNG`**:
    *   Hệ thống sẽ hỏi xác nhận. Nếu đồng ý, toàn bộ số liệu đếm trên bảng điều khiển sẽ quay về `0`.
    *   File log CSV và toàn bộ ảnh chụp lưu trong thư mục `logs/` sẽ bị xóa sạch để sẵn sàng cho ca làm việc mới.

---

## 🔍 7. MỘT SỐ LỖI THƯỜNG GẶP & CÁCH XỬ LÝ (FAQ)

1.  **Lỗi: `ModuleNotFoundError: No module named '...'`**
    *   *Nguyên nhân:* Chưa kích hoạt môi trường ảo `.venv` trước khi chạy hoặc chưa cài đặt thư viện phụ thuộc.
    *   *Khắc phục:* Chạy lệnh kích hoạt môi trường ảo (Mục 2) rồi cài đặt lại bằng `pip install -r requirements.txt`.

2.  **Lỗi: `Không kết nối được Camera! Vui lòng kiểm tra lại...`**
    *   *Nguyên nhân:* Webcam đang bị ứng dụng khác sử dụng (như Teams, Zoom), hoặc chỉ số camera trong config bị sai.
    *   *Khắc phục:* Tắt hết các app dùng camera. Mở [configs/settings.yaml](file:///d:/money/2-Comvis%20Box/comvis-box/configs/settings.yaml), thử đổi giá trị `camera.source` từ `0` sang `1` hoặc `2` (đối với máy tính có nhiều camera/thiết bị stream).

3.  **Lỗi: App bị đứng hoặc đơ ở log `SerialException: ...` hoặc báo lỗi cổng COM**
    *   *Nguyên nhân:* Bạn đang bật chế độ kết nối cơ khí Arduino (`enable_arduino: true`) nhưng chưa cắm Arduino thật vào máy tính.
    *   *Khắc phục:* Mở file config đổi `enable_arduino: false`.

---

## 🗺️ 8. LỘ TRÌNH TÌM HIỂU CHI TIẾT DỰ ÁN THEO GIAI ĐOẠN (ROADMAP CHO INTERN)

Lộ trình được chia thành **5 giai đoạn học tập** từ cơ bản đến nâng cao để Intern tự chủ động nghiên cứu và thực hành theo năng lực, không bị gò bó bởi thời gian:

---

### 📌 GIAI ĐOẠN 1: Thiết lập môi trường & Chạy thử
*   **Mục tiêu:** Setup thành công môi trường phát triển và làm quen giao diện.
*   **Nhiệm vụ:**
    1. Cài đặt Python 3.10/3.11, Git và trình quản lý gói `uv` (hoặc `venv`).
    2. Pull dự án về máy, khởi tạo môi trường ảo và cài đặt thư viện (`pip install -r requirements.txt`).
    3. Chạy lệnh `python main.py` ở chế độ **DEMO** (đặt `enable_arduino: false` trong `configs/settings.yaml`).
*   **Tệp tin cần đọc:** `README.md`, `configs/settings.yaml`, `main.py`.
*   **Checkpoint đánh giá:** Chụp ảnh màn hình GUI hoạt động bình thường, xuất thử báo cáo Excel thành công.

---

### 📌 GIAI ĐOẠN 2: Tìm hiểu Bộ lọc hình học & Cảm biến tiệm cận phần mềm
*   **Mục tiêu:** Hiểu cách hệ thống phát hiện vật thể đi vào vùng quét và tự động lọc bỏ dị vật.
*   **Nhiệm vụ:**
    1. Nghiên cứu cách phát hiện chuyển động (Presence Sensor) bằng hiệu số ảnh nền (`cv2.absdiff`) để tối ưu hóa CPU (hệ thống nghỉ `WAITING` khi băng tải trống).
    2. Nghiên cứu cách vẽ Bounding Box bao khít hộp và lọc cơ học dị vật (tay người, ngón tay, bút viết) bằng Aspect Ratio, Coverage và Rectangularity.
*   **Tệp tin cần đọc:**
    *   [src/core/inspection.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/core/inspection.py) (Xem hàm `process`, phương thức `_check_geometry_gate` và các tham số lọc hình học).
*   **Checkpoint đánh giá:** Giải thích được ý nghĩa các tham số `presence_min_area` và `box_min_coverage` trong cấu hình. Giải thích vì sao một cây bút bi đặt vào vùng quét ROI lại bị hệ thống từ chối trạng thái quét (`GATED`).

---

### 📌 GIAI ĐOẠN 3: Suy luận AI Tầng 1 & Phân tích lỗi Tầng 2 bất đồng bộ
*   **Mục tiêu:** Hiểu suy luận AI nhị phân thời gian thực, cơ chế bầu cử và luồng phân loại lỗi ngầm.
*   **Nhiệm vụ:**
    1. Nghiên cứu cách TFLite chạy mô hình nhị phân phân loại nhanh OK/FAIL và cơ chế biểu quyết đa khung hình (Multi-frame Voting 3/5) để lọc báo động giả.
    2. Nghiên cứu cách hệ thống mở luồng phụ (`threading.Thread`) để gọi mô hình đa lớp phân loại lỗi cụ thể (`Crushed`, `Torn`, `Dirty`) mà không gây sụt giảm FPS của camera chính.
*   **Tệp tin cần đọc:**
    *   [src/core/inference.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/core/inference.py) (Hàm `predict` và `predict_multiclass`).
    *   [src/core/inspection.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/core/inspection.py) (Logic Multi-frame Voting và hàm khởi tạo Thread phụ `_trigger_async_audit`).
*   **Checkpoint đánh giá:** Vẽ sơ đồ khối luồng đi của dữ liệu từ lúc phát hiện hộp đến lúc chốt kết quả OK/FAIL qua biểu quyết. Giải thích cách luồng phụ truyền kết quả về Main GUI Thread an toàn (`event_callback` sử dụng hàm `after()` của Tkinter).

---

### 📌 GIAI ĐOẠN 4: Tìm hiểu Quy trình xử lý dữ liệu & Huấn luyện AI từ đầu
*   **Mục tiêu:** Nắm được quy trình tiền xử lý, huấn luyện MobileNetV2 và nén lượng hóa mô hình.
*   **Nhiệm vụ:**
    1. Nghiên cứu cách chuẩn hóa ảnh và chia tập dữ liệu theo tỷ lệ vàng 70/15/15.
    2. Nghiên cứu quy trình huấn luyện Transfer Learning trên MobileNetV2 và nén lượng hóa mô hình sang Float16 để tối ưu tốc độ chạy ở thiết bị biên.
*   **Tệp tin cần đọc:**
    *   `scripts/prepare_multiclass.py` (Resize ảnh về `224x224` chuẩn hóa đầu vào).
    *   `scripts/split_multiclass.py` (Chia dữ liệu Stratified Split).
    *   `scripts/train_multiclass.py` (Thiết lập lớp Softmax, đóng băng backbone, thiết lập Random Seed = 42).
    *   `scripts/compress_multiclass.py` (Cách dùng TensorFlow Lite Converter để chuyển đổi mô hình gốc sang định dạng `.tflite` với kiểu dữ liệu nén Float16).
*   **Checkpoint đánh giá:** Đọc file [REPRODUCTION_GUIDE.md](file:///d:/money/2-Comvis%20Box/comvis-box/REPRODUCTION_GUIDE.md) và giải thích tại sao nén Float16 lại giúp giảm kích thước mô hình từ hàng chục MB xuống còn ~4.8MB mà độ chính xác (Accuracy) hầu như không đổi.

### 📌 GIAI ĐOẠN 5: Thực hành thực tế & Báo cáo tổng kết
*   **Mục tiêu:** Củng cố kiến thức bằng cách thực hành tùy biến cấu hình và bổ sung tính năng.
*   **Nhiệm vụ thực hành:**
    1. **Bài tập 1:** Thay đổi ROI quét thành `400x400` và tăng ngưỡng kích hoạt AI `presence_min_area` lên `15000` trong `configs/settings.yaml`. Chạy thử chương trình kiểm định ngoại tuyến trên 8 ảnh mẫu qua lệnh:
       ```bash
       python scripts/test_image_pipeline.py
       ```
    2. **Bài tập 2:** Viết mã bổ sung vào [src/ui/main_app.py](file:///d:/money/2-Comvis%20Box/comvis-box/src/ui/main_app.py) để đo thời gian hoạt động liên tục (Uptime) của hệ thống kể từ khi người dùng click vào nút `▶️ KHỞI ĐỘNG QUÉT` và hiển thị nó lên giao diện.
    3. **Báo cáo tổng kết:** Vẽ sơ đồ tư duy (Mindmap) hoặc sơ đồ tuần tự biểu diễn toàn bộ luồng đi của dữ liệu từ camera thu nhận khung hình đến khi ghi log và kích hoạt ngoại vi.
*   **Checkpoint đánh giá:** Demo chạy thử bài tập 2 trực tiếp trên giao diện GUI, in kết quả bài tập 1 trên console, và nộp tài liệu báo cáo tổng kết.

---

## 📋 9. ĐỐI CHIẾU VỚI PROPOSAL BAN ĐẦU & CÁC CẢI TIẾN (COMPLIANCE & IMPROVEMENTS)

Để giúp các bạn Intern dễ dàng viết báo cáo thực tập, dưới đây là bảng đối chiếu giữa Đề xuất đề tài (Proposal) ban đầu và kết quả thực tế của dự án:

### 1. Bảng đối chiếu các tiêu chí cốt lõi
*   **Mục tiêu nhận diện:** Đề xuất yêu cầu nhận diện hộp vuông Đạt/Lỗi (`Defective` / `Non-defective`) -> Dự án thực tế thực hiện nhận diện qua camera thời gian thực, lưu trữ ảnh minh chứng và báo lỗi chính xác.
*   **Công nghệ sử dụng:** Đúng theo đề xuất: Sử dụng OpenCV + CustomTkinter cho giao diện (Frontend) và Python, TensorFlow, OpenCV cho xử lý nghiệp vụ (Backend).
*   **Độ trễ và Hiệu năng:** Đề xuất yêu cầu phản hồi trong vòng **1-2 giây** -> Dự án thực tế tối ưu hóa bằng mô hình TFLite lượng hóa Float16 đạt tốc độ xử lý chỉ **~5.8 ms** (gần như tức thời).
*   **Độ chính xác (Accuracy):** Đề xuất đặt mục tiêu từ **80% - 90%** -> Mô hình thực tế đạt độ chính xác kiểm thử **89.09%** và độ chính xác phân tầng validation **93.12%**.

### 2. Sự tiến hóa của các lớp nhận diện lỗi
Trong đề xuất ban đầu (mục Description), dự án hướng tới phát hiện các lỗi vật lý như: *dents (vết móp)*, *tears (vết rách)*, *deformation (biến dạng)*, *damaged edges (hỏng mép góc)* và *surface irregularities (bất thường bề mặt)*.
Dự án thực tế đã chuẩn hóa thành 3 nhóm lỗi máy học để đạt độ chính xác tối ưu nhất:
*   **`Crushed` (Bẹp móp):** Bao gồm lỗi **`dents`**, **`deformation`** và **`damaged edges`**.
*   **`Torn` (Rách thủng):** Bao gồm lỗi **`tears`**.
*   **`Dirty` (Bẩn/Dơ):** Bao gồm lỗi **`surface irregularities`** (các vết nhám bẩn, lem mực, dầu mỡ trên vỏ hộp).

### 3. Các cải tiến nâng cao vượt trội
Ngoài việc đáp ứng các tiêu chuẩn cũ, dự án đã phát triển thêm các module cao cấp:
1.  **Software Presence Sensor:** Tự động phát hiện hộp đi vào và tắt AI khi băng tải trống để tiết kiệm tài nguyên.
2.  **Geometry Gate Filter:** Lọc cơ học các dị vật không mong muốn (tay người, dụng cụ) trước khi gọi AI.
3.  **Kiến trúc Kép (Dual-Tier Hybrid):** Tầng 1 phân loại nhị phân nhanh; Tầng 2 (chạy luồng phụ bất đồng bộ) phân loại chi tiết lỗi đa lớp để không ảnh hưởng đến FPS.
4.  **Multi-frame Voting:** Cơ chế bầu cử đa khung hình giúp giảm thiểu tối đa các báo động giả.
5.  **Arduino & Excel Exporter:** Tích hợp cơ cấu đẩy piston cơ khí qua cổng Serial và tự động tạo báo cáo Excel chuyên nghiệp có định dạng màu sắc.

---

Chúc các bạn Intern thực hành thành công! Nếu gặp khó khăn hay phát hiện bug phần mềm, hãy tạo một Issue trên hệ thống Git nội bộ hoặc liên hệ quản lý dự án để được hỗ trợ.
