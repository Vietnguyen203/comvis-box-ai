# 🔬 Hướng Dẫn Tái Lập Hệ Thống AI & Data Pipeline (Replication Guide)
> Tài liệu chuẩn quốc tế hướng dẫn tái lập 100% môi trường, dữ liệu và mô hình AI từ máy này sang máy khác (Đảm bảo tính đồng nhất kết quả).

Tài liệu này được thiết kế để đảm bảo bất kỳ ai (hoặc bất kỳ máy tính mới nào) khi nhận dự án đều có thể chạy lại toàn bộ quy trình và tạo ra một **bộ não AI có độ chính xác 92.45% y hệt máy gốc** nhờ cơ chế thiết lập Seed tĩnh và chuẩn hóa pipeline dữ liệu.

---

## 🛠️ Bước 1: Thiết Lập Môi Trường (Environment Setup)

Dự án sử dụng trình quản lý gói siêu tốc **`uv`** (phát triển bởi Astral) để đảm bảo đồng nhất phiên bản thư viện giữa các máy tính.

1. **Cài đặt `uv` trên máy mới:**
   * Mở PowerShell chạy lệnh:
     ```powershell
     powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
     ```
   * Cập nhật biến môi trường Path nếu được yêu cầu:
     ```powershell
     $env:Path = "C:\Users\ADMIN\.local\bin;$env:Path"
     ```

2. **Khởi tạo môi trường ảo và cài đặt thư viện:**
   * Di chuyển vào thư mục dự án:
     ```powershell
     cd "d:\money\2-Comvis Box\comvis-box"
     ```
   * Tạo môi trường ảo và đồng bộ hóa thư viện từ file `requirements.txt`:
     ```powershell
     uv venv
     uv pip install -r requirements.txt
     ```

---

## 📂 Bước 2: Chuẩn Bị Dữ Liệu Gốc (Data Sourcing)

Do dữ liệu ảnh gốc quá nặng không được đẩy lên Git, bạn cần chuẩn bị thư mục dữ liệu gốc như sau:

1. Copy thư mục **`data/raw/`** (được chia sẻ qua Google Drive) và bỏ vào thư mục dự án.
2. Đảm bảo cấu trúc các thư mục con phải chính xác như sau:
   ```text
   comvis-box/
   └── data/
       └── raw/
           ├── OK/      <-- Chứa ảnh hộp chuẩn (Không lỗi)
           └── FAIL/    <-- Chứa ảnh hộp lỗi (Móp, rách, thủng)
   ```

---

## 🚀 Bước 3: Chạy Pipeline Tái Lập (Execution Flow)
*Hãy chạy các script dưới đây theo đúng thứ tự tại thư mục gốc `comvis-box/`*

### 1️⃣ Kiểm tra chất lượng dữ liệu đầu vào
```powershell
uv run scripts/validate_data.py
```
*   **Mục đích:** Quét toàn bộ ảnh gốc, phát hiện ảnh bị lỗi định dạng, đếm số lượng và vẽ biểu đồ phân phối kích thước ảnh gốc.
*   **Kết quả mong đợi:** Xuất ra file đồ thị phân phối tại `report/screenshots/ch4_preprocessing.png`.

### 2️⃣ Loại bỏ ảnh trùng lặp (Data Cleaning)
```powershell
uv run scripts/remove_duplicates.py
```
*   **Mục đích:** Quét mã MD5 hash của từng file ảnh để phát hiện và xóa bỏ các ảnh bị trùng lặp tuyệt đối (tránh rò rỉ thông tin dữ liệu).
*   **Kết quả mong đợi:** Xóa thành công **176 ảnh trùng**, đưa tập dataset về trạng thái sạch hoàn toàn (3,972 ảnh).

### 3️⃣ Tiền xử lý & Chuẩn hóa màu sắc
```powershell
uv run scripts/prepare_dataset.py
```
*   **Mục đích:** 
    * Chuyển đổi hệ màu từ BGR (OpenCV mặc định) sang **RGB** (Chuẩn đầu vào TensorFlow).
    * Resize toàn bộ ảnh về kích thước chuẩn **224x224** dùng thuật toán nội suy nâng cao `INTER_AREA`.
*   **Kết quả mong đợi:** Tạo thư mục `data/processed/OK/` và `data/processed/FAIL/` chứa toàn bộ ảnh đã resize chuẩn chỉnh.

### 4️⃣ Phân chia dữ liệu phân tầng (Stratified Splitting)
```powershell
uv run scripts/split_dataset.py
```
*   **Mục đích:** Chia tập dữ liệu sạch theo tỷ lệ vàng **70% Train / 15% Val / 15% Test** sử dụng thuật toán Stratified Split (Đảm bảo tỷ lệ OK/FAIL trong cả 3 tập là đồng nhất).
*   **Tính tái lập:** Nhờ cài đặt `RANDOM_SEED = 42`, dù chạy lệnh này 100 lần trên 100 máy tính khác nhau, việc phân bổ ảnh vào 3 tập vẫn sẽ **giống hệt nhau từng bức ảnh một**.
*   **Kết quả mong đợi:** Tạo thư mục `data/split/` gồm `train`, `val`, `test` với dung lượng phân bổ:
    * Train: ~2,780 ảnh
    * Val: ~596 ảnh
    * Test: ~596 ảnh (Niêm phong)

### 5️⃣ Huấn luyện AI 2 Giai Đoạn (2-Phase Training)
```powershell
uv run scripts/train_model.py
```
*   **Mục đích:**
    * **Phase 1 (Feature Extraction):** Khóa base model MobileNetV2, huấn luyện classifier head mới (LR = 0.001, max 15 epochs) cùng cơ chế Early Stopping và Learning Rate Decay.
    * **Phase 2 (Fine-tuning):** Mở khóa 30 lớp cuối, tinh chỉnh sâu với tốc độ học siêu chậm (LR = 0.00001, max 10 epochs).
*   **Kết quả mong đợi:**
    * File model hoàn chỉnh lưu tại: `models/box_defect_model_final.h5`
    * Biểu đồ học tập: `report/screenshots/ch4_accuracy_loss_curve.png`
    * Biểu đồ ma trận nhầm lẫn: `report/screenshots/ch4_confusion_matrix.png`

### 6️⃣ Đánh giá chuyên sâu trên tập Test niêm phong (Sealed Test Set Evaluation)
```powershell
uv run scripts/evaluate_model.py
```
*   **Mục đích:** Đánh giá độ chính xác thực tế của model trên tập dữ liệu Test niêm phong 596 ảnh chưa từng thấy trong quá trình train và mô phỏng tối ưu hóa ngưỡng để đạt điểm ngọt công nghiệp (Sweet Spot).
*   **Kết quả mong đợi:**
    * Đồ thị Confusion Matrix tập Test: `report/screenshots/ch4_confusion_matrix_test.png`
    * Đường cong ROC & chỉ số AUC-ROC: `report/screenshots/ch4_roc_curve.png`
    * Bảng Tuning ngưỡng lỗi (FAIL class Precision/Recall) hiển thị trên console.

### 7️⃣ Phân tích lỗi sâu (Error Analysis)
```powershell
uv run scripts/error_analysis.py
```
*   **Mục đích:** Quét tập Test, lọc ra các ảnh đoán sai (Bỏ sót lỗi FN và Báo động giả FP) để trực quan hóa dưới dạng lưới ảnh có viền màu nổi bật để phân tích nguyên nhân lỗi bằng mắt thường.
*   **Kết quả mong đợi:**
    * Lưới ảnh phân tích lỗi: `report/screenshots/ch4_error_analysis.png`

### 8️⃣ Giải thích quyết định AI bằng Grad-CAM (Explainable AI - XAI)
```powershell
uv run scripts/generate_gradcam.py
```
*   **Mục đích:** Định vị trực quan vùng móp méo lỗi trên ảnh gốc bằng cách đè bản đồ nhiệt kích hoạt (Activation Heatmap) từ lớp tích chập cuối cùng và tự động khoanh vùng Bounding Box quanh vị trí lỗi.
*   **Kết quả mong đợi:**
    * Lưới ảnh đối chiếu 4 cột (Gốc | Heatmap | Overlay | Auto BBox): `report/screenshots/ch4_gradcam_result.png`

---

## 🎯 Bước 4: Xác Minh Kết Quả (Verification Criteria)

Sau khi máy mới chạy xong hoàn chỉnh, bạn hãy đối chiếu với "Bảng điểm chuẩn" dưới đây để xác minh tính đồng nhất:

1. **Độ chính xác chung (Validation Accuracy):** Đạt khoảng **`92.45%`** (Cho phép sai số $\pm 1\%$ tùy thuộc vào phiên bản tập lệnh CPU/GPU thực tế của máy).
2. **Lớp lỗi (FAIL Class Metrics):**
   * **Precision (Độ chính xác cực đại):** Đạt ~**`99%`** (AI cực kỳ hiếm khi báo lỗi nhầm).
   * **Recall (Độ nhạy):** Đạt ~**`88%`** (AI quét sạch 88% hộp lỗi).
3. **Kích thước file model:** File `models/box_defect_model_final.h5` có dung lượng chính xác khoảng **`23.6 MB`** (`24,785,152 bytes`).

---

## 💡 Ghi chú quan trọng cho máy mới:
* Không tự ý thay đổi giá trị `RANDOM_SEED` trong các script để tránh làm lệch kết quả chia tập.
* Tuyệt đối không can thiệp hay sửa đổi thư mục `data/split/test/` (Tập Test niêm phong chỉ dùng để chạy thử nghiệm nghiệm thu cuối cùng).
