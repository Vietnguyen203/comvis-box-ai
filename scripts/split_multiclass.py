"""
scripts/split_multiclass.py — PHÂN TÁCH DATASET ĐA LỚP
Tạo bộ phân chia chuẩn 3 tập: Train (70%) / Val (15%) / Test (15%)
Sử dụng train_test_split với stratify=y để giữ nguyên tỷ lệ phân bổ các lớp lỗi.
"""
import sys
import shutil
import numpy as np
from pathlib import Path
from sklearn.model_selection import train_test_split
from tqdm import tqdm

# Khắc phục lỗi Windows console encoding
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
PROC_DIR = BASE_DIR / "data/processed_multiclass"   # Nguồn ảnh đã resize
SPLIT_DIR = BASE_DIR / "data/split_multiclass"       # Đích lưu phân tách
VALID_EXTS = {'.jpg', '.jpeg', '.png'}

TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15
RANDOM_SEED = 42

def split_multiclass_data():
    print("=" * 60)
    print("  MULTICLASS DATASET SPLITTING (Train/Val/Test - 70/15/15)")
    print("=" * 60)

    if not PROC_DIR.exists():
        print(f"[ERROR] Thu muc processed_multiclass khong ton tai: {PROC_DIR}")
        return

    # Thu thập tất cả các ảnh và nhãn tương ứng
    all_paths, all_labels = [], []
    classes = sorted([d.name for d in PROC_DIR.iterdir() if d.is_dir()])
    print(f"[INFO] Cac lop tim thay: {classes}")

    for cls in classes:
        imgs = [p for p in (PROC_DIR / cls).glob("*.*") if p.suffix.lower() in VALID_EXTS]
        all_paths.extend(imgs)
        all_labels.extend([cls] * len(imgs))
        print(f"   - {cls}: {len(imgs)} anh")

    if not all_paths:
        print("[ERROR] Khong co anh processed nao de phan tach!")
        return

    all_paths = np.array(all_paths)
    all_labels = np.array(all_labels)

    # Chia tách lần 1: Train vs (Val + Test)
    X_train, X_temp, y_train, y_temp = train_test_split(
        all_paths, all_labels,
        test_size=(VAL_RATIO + TEST_RATIO),
        stratify=all_labels,
        random_state=RANDOM_SEED
    )

    # Chia tách lần 2: Val vs Test
    val_ratio_adjusted = VAL_RATIO / (VAL_RATIO + TEST_RATIO)
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp,
        test_size=(1 - val_ratio_adjusted),
        stratify=y_temp,
        random_state=RANDOM_SEED
    )

    splits = {
        "train": (X_train, y_train),
        "val": (X_val, y_val),
        "test": (X_test, y_test),
    }

    # Sao chép file vào thư mục split tương ứng
    for split_name, (paths, labels) in splits.items():
        print(f"\n[FOLDER] Dang tao tap du lieu {split_name} ({len(paths)} anh):")
        split_counts = {}
        for img_path, label in tqdm(zip(paths, labels), total=len(paths), desc=split_name):
            dst = SPLIT_DIR / split_name / label
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(img_path), str(dst / img_path.name))
            split_counts[label] = split_counts.get(label, 0) + 1
            
        for cls, cnt in split_counts.items():
            print(f"    {cls}: {cnt} ({cnt/len(paths)*100:.1f}%)")

    print(f"\n{'=' * 60}")
    print("[SUCCESS] PHAN TACH DATASET DA LOP THANH CONG!")
    print(f"   Train : {len(X_train)} anh")
    print(f"   Val   : {len(X_val)} anh")
    print(f"   Test  : {len(X_test)} anh (Niem phong danh gia cuoi)")
    print(f"   Thu muc dau ra: {SPLIT_DIR.relative_to(BASE_DIR)}")
    print("=" * 60)

if __name__ == "__main__":
    split_multiclass_data()
