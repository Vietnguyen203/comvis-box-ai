"""
scripts/prepare_multiclass.py — TIỀN XỬ LÝ DỮ LIỆU ĐA LỚP
Đọc các ảnh trong data/raw_multiclass/ và thực hiện:
  1. Kiểm tra ảnh hỏng (corrupted)
  2. BGR -> RGB hệ màu Keras chuẩn
  3. Resize về chuẩn 224x224
  4. Lưu sang data/processed_multiclass/
"""
import sys
from pathlib import Path
import cv2
from tqdm import tqdm
from PIL import Image

# Khắc phục lỗi Windows console encoding
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# --- CONFIGURATION ---
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data/raw_multiclass"
PROCESSED_DIR = BASE_DIR / "data/processed_multiclass"
IMG_SIZE = (224, 224)
VALID_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}

def prepare_multiclass_data():
    print("=" * 60)
    print("  MULTICLASS DATA PREPROCESSING (Resize & Color Conversion)")
    print("=" * 60)

    if not RAW_DIR.exists():
        print(f"[ERROR] Thu muc raw_multiclass khong ton tai tai: {RAW_DIR}")
        return

    classes = sorted([d.name for d in RAW_DIR.iterdir() if d.is_dir()])
    print(f"[INFO] Cac nhan lop tim thay: {classes}")
    
    total_corrupted = 0

    for cls in classes:
        src_path = RAW_DIR / cls
        dst_path = PROCESSED_DIR / cls
        dst_path.mkdir(parents=True, exist_ok=True)

        images = [p for p in src_path.glob("*.*") if p.suffix.lower() in VALID_EXTS]
        if not images:
            print(f"\n[INFO] Khong co anh nao trong lop {cls}. Bo qua.")
            continue
            
        print(f"\n[FOLDER] Dang xu ly lop {cls} ({len(images)} anh):")

        count = 0
        corrupted = 0
        for img_path in tqdm(images, desc=f"Resizing {cls}"):
            try:
                img = cv2.imread(str(img_path))

                if img is None:
                    print(f"\n  [ERROR] Anh bi hong/khong doc duoc: {img_path.name}")
                    corrupted += 1
                    continue

                # Resize ve 224x224 bang INTER_AREA de giu net tot nhat khi thu nho
                resized = cv2.resize(img, IMG_SIZE, interpolation=cv2.INTER_AREA)

                # Chuyen BGR (OpenCV) -> RGB (Keras)
                rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

                # Luu lai bang PIL de dam bao dung channel RGB
                Image.fromarray(rgb).save(str(dst_path / (img_path.stem + ".jpg")))
                count += 1

            except Exception as e:
                print(f"\n  [WARNING] Loi khi xu ly {img_path.name}: {e}")
                corrupted += 1

        print(f"[SUCCESS] Hoan thanh: {count}/{len(images)} | Bo qua: {corrupted}")
        total_corrupted += corrupted

    print(f"\n{'=' * 60}")
    print("[DONE] HOAN THANH TIEN XU LY DATASET DA LOP!")
    print(f"       Thuc muc dau ra: {PROCESSED_DIR.relative_to(BASE_DIR)}")
    if total_corrupted > 0:
        print(f"       [WARNING] So file loi da bo qua: {total_corrupted}")
    else:
        print("       [SUCCESS] Khong phat hien bat ky file anh bi loi nao.")
    print("=" * 60)

if __name__ == "__main__":
    prepare_multiclass_data()
