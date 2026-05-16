"""
scripts/split_dataset.py — STEP 2 of ML Pipeline
Creates a proper 3-way stratified split: Train (70%) / Val (15%) / Test (15%)
Uses sklearn.train_test_split with stratify=y to preserve class ratios.
Test set is "sealed" and must only be used for final evaluation.
"""
import shutil
import numpy as np
from pathlib import Path
from sklearn.model_selection import train_test_split
from tqdm import tqdm

BASE_DIR   = Path(__file__).parent.parent
PROC_DIR   = BASE_DIR / "data/processed"   # Source (resize already done)
SPLIT_DIR  = BASE_DIR / "data/split"       # Destination
VALID_EXTS = {'.jpg', '.jpeg', '.png'}

TRAIN_RATIO = 0.70
VAL_RATIO   = 0.15
TEST_RATIO  = 0.15
RANDOM_SEED = 42

def split():
    print("="*55)
    print("  DATASET SPLITTING (70 / 15 / 15)")
    print("="*55)

    # Gather all images with labels
    all_paths, all_labels = [], []
    classes = sorted([d.name for d in PROC_DIR.iterdir() if d.is_dir()])
    print(f"\n  Classes found: {classes}")

    for cls in classes:
        imgs = [p for p in (PROC_DIR / cls).glob("*.*") if p.suffix.lower() in VALID_EXTS]
        all_paths.extend(imgs)
        all_labels.extend([cls] * len(imgs))
        print(f"  {cls}: {len(imgs)} images")

    all_paths  = np.array(all_paths)
    all_labels = np.array(all_labels)

    # First split: Train vs (Val+Test)
    X_train, X_temp, y_train, y_temp = train_test_split(
        all_paths, all_labels,
        test_size=(VAL_RATIO + TEST_RATIO),
        stratify=all_labels,
        random_state=RANDOM_SEED
    )

    # Second split: Val vs Test
    val_ratio_adjusted = VAL_RATIO / (VAL_RATIO + TEST_RATIO)
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp,
        test_size=(1 - val_ratio_adjusted),
        stratify=y_temp,
        random_state=RANDOM_SEED
    )

    splits = {
        "train": (X_train, y_train),
        "val":   (X_val, y_val),
        "test":  (X_test, y_test),
    }

    # Copy files to split directories
    for split_name, (paths, labels) in splits.items():
        print(f"\n📂 Creating {split_name} set ({len(paths)} images):")
        split_counts = {}
        for img_path, label in tqdm(zip(paths, labels), total=len(paths), desc=split_name):
            dst = SPLIT_DIR / split_name / label
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(img_path), str(dst / img_path.name))
            split_counts[label] = split_counts.get(label, 0) + 1
        for cls, cnt in split_counts.items():
            print(f"    {cls}: {cnt} ({cnt/len(paths)*100:.1f}%)")

    print(f"\n{'='*55}")
    print(f"  SPLIT COMPLETE ✅")
    print(f"  Train : {len(X_train)} images")
    print(f"  Val   : {len(X_val)} images")
    print(f"  Test  : {len(X_test)} images (SEALED — use only for final report!)")
    print(f"  Output: {SPLIT_DIR}")
    print(f"{'='*55}")

if __name__ == "__main__":
    split()
