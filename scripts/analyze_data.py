import os
import shutil
from pathlib import Path

# Path Configuration
BASE_DIR = Path("d:/money/2-Comvis Box/comvis-box")
RAW_DATA_DIR = BASE_DIR / "data/raw"
ROBOFLOW_DIR = RAW_DATA_DIR / "Damaged Box Detection.v1i.folder"

# Target Directories
TARGET_OK = RAW_DATA_DIR / "OK"
TARGET_FAIL = RAW_DATA_DIR / "FAIL"

def reorganize_and_analyze():
    print("🔍 Analyzing dataset structure...")
    
    # 1. Check if we need to reorganize from Roboflow folder
    if ROBOFLOW_DIR.exists():
        print("📦 Found Roboflow folder. Reorganizing files...")
        TARGET_OK.mkdir(exist_ok=True)
        TARGET_FAIL.mkdir(exist_ok=True)

        subsets = ["train", "test", "valid"]
        for subset in subsets:
            subset_path = ROBOFLOW_DIR / subset
            if not subset_path.exists(): continue
            
            # FAIL class
            fail_src = subset_path / "damagedpackages"
            if fail_src.exists():
                for img in fail_src.glob("*.*"):
                    shutil.move(str(img), str(TARGET_FAIL / f"{subset}_{img.name}"))
            
            # OK class
            ok_src = subset_path / "undamagedpackages"
            if ok_src.exists():
                for img in ok_src.glob("*.*"):
                    shutil.move(str(img), str(TARGET_OK / f"{subset}_{img.name}"))
        
        shutil.rmtree(ROBOFLOW_DIR)
        print("🧹 Cleanup complete.")

    # 2. Count images in final directories
    count_ok = len(list(TARGET_OK.glob("*.*"))) if TARGET_OK.exists() else 0
    count_fail = len(list(TARGET_FAIL.glob("*.*"))) if TARGET_FAIL.exists() else 0
    total = count_ok + count_fail

    # 3. Quality Analysis Report
    print("\n--- 📊 DATA QUALITY ANALYSIS REPORT ---")
    if total == 0:
        print("❌ No images found in data/raw/OK or data/raw/FAIL.")
        return

    ok_perc = (count_ok / total) * 100
    fail_perc = (count_fail / total) * 100

    print(f"✅ Total Images : {total}")
    print(f"✅ OK Class     : {count_ok} ({ok_perc:.1f}%)")
    print(f"✅ FAIL Class   : {count_fail} ({fail_perc:.1f}%)")

    # 4. Check Balance
    if 40 <= ok_perc <= 60:
        print("⚖️  Data Balance : EXCELLENT (Approx. 50/50)")
    else:
        print("⚠️  Data Balance : SKEWED (Monitor closely during training)")
    
    print(f"\n📂 Data location: {RAW_DATA_DIR}")

if __name__ == "__main__":
    reorganize_and_analyze()
