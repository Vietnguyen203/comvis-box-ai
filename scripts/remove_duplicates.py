import hashlib
from pathlib import Path
from tqdm import tqdm

# --- CONFIGURATION ---
BASE_DIR = Path(__file__).parent.parent
RAW_DIR  = BASE_DIR / "data/raw"

def hash_file(path: Path) -> str:
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()

def remove_duplicates():
    print("="*55)
    print("  REMOVING DUPLICATE IMAGES")
    print("="*55)

    classes = ["OK", "FAIL"]
    all_hashes = {}
    removed_count = 0

    for cls in classes:
        cls_path = RAW_DIR / cls
        if not cls_path.exists(): continue

        images = list(cls_path.glob("*.*"))
        print(f"\n📂 Checking {cls} class...")

        for img_path in tqdm(images):
            h = hash_file(img_path)
            
            if h in all_hashes:
                # Duplicate found!
                img_path.unlink() # Delete the file
                removed_count += 1
            else:
                all_hashes[h] = img_path

    print(f"\n{'='*55}")
    print(f"  CLEANUP COMPLETE ✅")
    print(f"  Removed {removed_count} duplicate files.")
    print(f"{'='*55}")

if __name__ == "__main__":
    remove_duplicates()
