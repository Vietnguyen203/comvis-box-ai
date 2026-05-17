# Comvis Box AI 🤖📦

Hệ thống AI phát hiện sản phẩm lỗi (hộp vuông) sử dụng Computer Vision.

## 🚀 Cài đặt nhanh

```bash
# 1. Clone repo
git clone <repo-url>
cd comvis-box

# 2. Tạo môi trường ảo
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # Linux/Mac

# 3. Cài thư viện
pip install -r requirements.txt

# 4. Chạy ứng dụng
python main.py
```

---

## 🔬 Hướng Dẫn Tái Lập Hệ Thống (Reproducibility)
Để tái lập 100% kết quả huấn luyện, xử lý dữ liệu và cấu hình y hệt máy gốc (đạt **92.45% Accuracy**), vui lòng đọc và làm theo hướng dẫn từng bước chi tiết tại:
👉 **[REPRODUCTION_GUIDE.md](file:///d:/money/2-Comvis%20Box/comvis-box/REPRODUCTION_GUIDE.md)**

---


## 📁 Cấu trúc thư mục

```
comvis-box/
├── configs/              # [Chung] File cấu hình trung tâm
├── src/
│   ├── core/             # [A & B] AI Inference Engine
│   ├── drivers/          # [B] Camera & Arduino Drivers
│   ├── ui/               # [C] Dashboard & GUI
│   └── services/         # [C] Logger & Report
├── models/               # [A] File model đã train (.h5)
├── notebooks/            # [A] Jupyter notebook huấn luyện
├── data/                 # [A] Dataset (không push lên Git)
└── logs/                 # [C] Lịch sử quét (không push lên Git)
```

## ⚙️ Cấu hình

Chỉnh sửa `configs/settings.yaml` để:
- Đổi nguồn camera (Webcam USB / IP Cam điện thoại)
- Điều chỉnh ngưỡng nhận diện (confidence_threshold)
- Bật/tắt kết nối Arduino

## 👥 Phân vai Team

| Vai trò | Thành viên | Phụ trách |
|---|---|---|
| AI & Data Engineer | Thành viên A | `notebooks/`, `models/`, `src/core/` |
| System Engineer | Thành viên B | `src/drivers/`, `main.py`, Git |
| UI/UX Developer | Thành viên C | `src/ui/`, `src/services/` |

## 📋 Dataset

Sử dụng dataset từ [Roboflow Universe](https://universe.roboflow.com) — tìm "Cardboard Box Defect".  
Dataset tự thu thập lưu vào `data/raw/OK/` và `data/raw/FAIL/`.
