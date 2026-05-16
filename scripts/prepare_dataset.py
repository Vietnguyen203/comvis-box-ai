import cv2
from pathlib import Path
from tqdm import tqdm

# --- CONFIGURATION ---
BASE_DIR = Path(__file__).parent.parent  # Relative path (works on any machine)
RAW_DIR = BASE_DIR / "data/raw"
PROCESSED_DIR = BASE_DIR / "data/processed"
IMG_SIZE = (224, 224)
VALID_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}  # FIX #3: Only valid formats

def prepare_data():
    print("🎨 Starting image preprocessing (Resize to 224x224)...")

    classes = ["OK", "FAIL"]
    total_corrupted = 0

    for cls in classes:
        src_path = RAW_DIR / cls
        dst_path = PROCESSED_DIR / cls
        dst_path.mkdir(parents=True, exist_ok=True)

        # FIX #3: Filter only valid image extensions
        images = [p for p in src_path.glob("*.*") if p.suffix.lower() in VALID_EXTS]
        print(f"\n📂 Processing {cls} class ({len(images)} images):")

        count = 0
        corrupted = 0
        for img_path in tqdm(images, desc=f"Resizing {cls}"):
            try:
                img = cv2.imread(str(img_path))

                # FIX #1: Detect and report corrupted images
                if img is None:
                    print(f"\n  ❌ Corrupted/unreadable: {img_path.name}")
                    corrupted += 1
                    continue

                resized = cv2.resize(img, IMG_SIZE, interpolation=cv2.INTER_AREA)

                # FIX #1: Convert BGR → RGB before saving
                # OpenCV reads as BGR, but TensorFlow/Keras expects RGB
                rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

                # Save back with PIL to preserve RGB channel order
                from PIL import Image
                Image.fromarray(rgb).save(str(dst_path / (img_path.stem + ".jpg")))
                count += 1

            except Exception as e:
                print(f"\n  ⚠️ Error processing {img_path.name}: {e}")
                corrupted += 1

        print(f"✅ Processed: {count}/{len(images)} | Corrupted/Skipped: {corrupted}")
        total_corrupted += corrupted

    print(f"\n✨ FINISHED!")
    print(f"   Processed dataset: {PROCESSED_DIR}")
    if total_corrupted > 0:
        print(f"   ⚠️  Total corrupted files skipped: {total_corrupted}")
    else:
        print(f"   ✅ No corrupted files found.")

if __name__ == "__main__":
    prepare_data()
