"""
scripts/validate_data.py — STEP 1 of ML Pipeline
Validates data quality before training:
  - Checks for corrupted images
  - Detects duplicate images (via MD5 hash)
  - Analyzes image size distribution
  - Saves sample grid for visual inspection
"""
import cv2
import hashlib
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from collections import defaultdict
from tqdm import tqdm

BASE_DIR = Path(__file__).parent.parent
RAW_DIR  = BASE_DIR / "data/raw"
REPORT_DIR = BASE_DIR.parent / "report/screenshots"
VALID_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}

def hash_image(path: Path) -> str:
    """MD5 hash of file content to detect duplicates"""
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()

def validate():
    print("="*55)
    print("  DATA VALIDATION REPORT")
    print("="*55)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    classes = ["OK", "FAIL"]
    all_hashes = defaultdict(list)
    total_corrupted = 0
    total_valid = 0
    size_data = {}

    for cls in classes:
        cls_path = RAW_DIR / cls
        if not cls_path.exists():
            print(f"❌ Directory not found: {cls_path}")
            continue

        images = [p for p in cls_path.glob("*.*") if p.suffix.lower() in VALID_EXTS]
        print(f"\n📂 Class: {cls} — {len(images)} image files found")

        widths, heights, corrupted = [], [], 0

        for img_path in tqdm(images, desc=f"Validating {cls}"):
            img = cv2.imread(str(img_path))
            if img is None:
                corrupted += 1
                print(f"  ❌ Corrupted: {img_path.name}")
                continue
            h, w = img.shape[:2]
            widths.append(w); heights.append(h)

            # Check duplicates
            h_hash = hash_image(img_path)
            all_hashes[h_hash].append(img_path)
            total_valid += 1

        total_corrupted += corrupted
        size_data[cls] = (widths, heights)

        print(f"  ✅ Valid    : {len(images) - corrupted}")
        print(f"  ❌ Corrupted: {corrupted}")
        if widths:
            print(f"  📐 Width    : min={min(widths)}, max={max(widths)}, avg={np.mean(widths):.0f}px")
            print(f"  📐 Height   : min={min(heights)}, max={max(heights)}, avg={np.mean(heights):.0f}px")

    # --- Duplicate report ---
    duplicates = {h: paths for h, paths in all_hashes.items() if len(paths) > 1}
    print(f"\n{'='*55}")
    print(f"  SUMMARY")
    print(f"{'='*55}")
    print(f"  Total valid images : {total_valid}")
    print(f"  Total corrupted    : {total_corrupted}")
    print(f"  Duplicate groups   : {len(duplicates)}")
    if duplicates:
        total_dup = sum(len(v)-1 for v in duplicates.values())
        print(f"  Duplicate files    : {total_dup} (should be removed)")
        for h, paths in list(duplicates.items())[:5]:
            print(f"    → {[p.name for p in paths]}")

    # --- Size distribution plot ---
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for i, cls in enumerate(classes):
        if cls not in size_data: continue
        w, h = size_data[cls]
        axes[i].scatter(w, h, alpha=0.3, s=5)
        axes[i].set_title(f"{cls} — Image Size Distribution")
        axes[i].set_xlabel("Width (px)"); axes[i].set_ylabel("Height (px)")
        axes[i].axhline(224, color='red', linestyle='--', label='Target 224px')
        axes[i].axvline(224, color='red', linestyle='--')
        axes[i].legend()

    plt.tight_layout()
    out = REPORT_DIR / "ch4_data_validation.png"
    plt.savefig(out, dpi=150)
    print(f"\n📸 Size distribution plot saved: {out}")

    # --- Sample grid ---
    fig2, axes2 = plt.subplots(2, 10, figsize=(20, 4))
    fig2.suptitle("Sample Images — OK (top) vs FAIL (bottom)")
    for row, cls in enumerate(classes):
        cls_path = RAW_DIR / cls
        imgs = [p for p in cls_path.glob("*.*") if p.suffix.lower() in VALID_EXTS][:10]
        for col, img_path in enumerate(imgs):
            img = cv2.cvtColor(cv2.imread(str(img_path)), cv2.COLOR_BGR2RGB)
            img = cv2.resize(img, (112, 112))
            axes2[row][col].imshow(img)
            axes2[row][col].axis('off')
            axes2[row][col].set_title(cls, fontsize=7)

    plt.tight_layout()
    out2 = REPORT_DIR / "ch4_sample_grid.png"
    plt.savefig(out2, dpi=150)
    print(f"📸 Sample grid saved: {out2}")

    print(f"\n{'='*55}")
    print("  VALIDATION COMPLETE ✅")
    print(f"{'='*55}")

if __name__ == "__main__":
    validate()
