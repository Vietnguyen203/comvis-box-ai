"""
scripts/error_analysis.py
-------------------------
In-depth Error Analysis:
1. Filters out incorrectly predicted samples on the Sealed Test Set.
2. Categorizes errors into: Missed Defects (FAIL -> OK) and False Alarms (OK -> FAIL).
3. Visualizes a grid of misclassified images along with prediction confidence levels.
4. Saves the results as a report-ready screenshot: `report/screenshots/ch4_error_analysis.png`.
"""

import matplotlib
matplotlib.use('Agg')
from pathlib import Path
import random
import numpy as np
import matplotlib.pyplot as plt
import cv2
import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

# --- Path Configuration ---
ROOT_DIR   = Path(__file__).resolve().parents[1]
SPLIT_DIR  = ROOT_DIR / "data" / "split"
MODEL_PATH = ROOT_DIR / "models" / "box_defect_model_final.h5"
REPORT_DIR = ROOT_DIR.parent / "report" / "screenshots"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# --- Hyperparameters ---
IMG_SIZE   = (224, 224)
BATCH_SIZE = 32


def main():
    print("=" * 70)
    print("🔍 INITIATING AUDIT-READY ERROR ANALYSIS PIPELINE")
    print("=" * 70)

    # 1. Model Check
    if not MODEL_PATH.exists():
        print(f"❌ Error: Model not found at {MODEL_PATH}")
        return

    print("🧠 Loading TensorFlow model...")
    model = tf.keras.models.load_model(str(MODEL_PATH))

    # 2. Setup Test Generator (shuffle=False to ensure index alignment with file paths!)
    test_datagen = ImageDataGenerator(preprocessing_function=preprocess_input)
    test_gen = test_datagen.flow_from_directory(
        str(SPLIT_DIR / "test"),
        target_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        class_mode='binary',
        shuffle=False,
        seed=42
    )

    filenames = test_gen.filenames
    filepaths = [str(SPLIT_DIR / "test" / f) for f in filenames]
    y_true    = test_gen.classes

    # 3. Model Prediction
    print("🚀 Running inference on the Sealed Test Set...")
    test_gen.reset()
    y_probs = model.predict(test_gen, verbose=1).flatten()

    # FAIL=0, OK=1 mapping. Pred is OK if y_probs > 0.5, else FAIL.
    y_pred = (y_probs > 0.5).astype(int)

    # 4. Error Identification
    missed_defects = []  # Actual FAIL (0) -> Predicted OK (1) (False OK / FN)
    false_alarms   = []  # Actual OK (1) -> Predicted FAIL (0) (False Alarm / FP)

    for i in range(len(y_true)):
        true_label = y_true[i]
        pred_label = y_pred[i]
        prob       = y_probs[i]

        # Case: Missed Defect (Dangerous!)
        if true_label == 0 and pred_label == 1:
            missed_defects.append({
                'filepath': filepaths[i],
                'filename': filenames[i],
                'prob_ok': prob,
                'prob_fail': 1.0 - prob
            })
        
        # Case: False Alarm (Annoying!)
        elif true_label == 1 and pred_label == 0:
            false_alarms.append({
                'filepath': filepaths[i],
                'filename': filenames[i],
                'prob_ok': prob,
                'prob_fail': 1.0 - prob
            })

    print(f"\n📊 Error statistics on Sealed Test Set ({len(y_true)} images):")
    print(f"   ↳ Missed Defects (FN): {len(missed_defects)} samples")
    print(f"   ↳ False Alarms   (FP): {len(false_alarms)} samples")
    print(f"   ↳ Total Errors       : {len(missed_defects) + len(false_alarms)} / {len(y_true)} samples")

    # 5. Grid Visualization of Representative Errors
    num_display = min(4, max(len(missed_defects), len(false_alarms)))
    if num_display == 0:
        print("🎉 No prediction errors found to analyze! Perfection achieved!")
        return

    random.seed(42)
    selected_missed = random.sample(missed_defects, min(4, len(missed_defects)))
    selected_false  = random.sample(false_alarms, min(4, len(false_alarms)))

    # Grid layout: 2 rows (Missed, False Alarm) × 4 columns
    fig, axes = plt.subplots(2, 4, figsize=(16, 8))

    # Turn off axes for empty grid cells initially
    for ax in axes.flatten():
        ax.axis('off')

    # Vẽ dòng 1 (Missed Defects)
    print("\n✍️  Drawing Missed Defects (FN) to grid...")
    for idx, item in enumerate(selected_missed):
        if idx >= 4: break
        ax = axes[0, idx]
        img = cv2.imread(item['filepath'])
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        ax.imshow(img)
        ax.axis('on')
        ax.set_xticks([]); ax.set_yticks([])
        # Vẽ viền đỏ thể hiện ảnh sai nguy hiểm
        for spine in ax.spines.values():
            spine.set_color('red')
            spine.set_linewidth(3)
        
        # ✅ FIX: Loại bỏ hash dài của Roboflow và rút gọn tên file để tránh đè chữ
        raw_name = Path(item['filename']).name
        clean_name = raw_name.split(".rf.")[0] if ".rf." in raw_name else raw_name
        if len(clean_name) > 20:
            clean_name = clean_name[:18] + "..."
            
        ax.set_title(f"Missed: {clean_name}\nProb(OK): {item['prob_ok']:.2%}", color='red', fontsize=9)

    # Vẽ dòng 2 (False Alarms)
    print("✍️  Drawing False Alarms (FP) to grid...")
    for idx, item in enumerate(selected_false):
        if idx >= 4: break
        ax = axes[1, idx]
        img = cv2.imread(item['filepath'])
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        ax.imshow(img)
        ax.axis('on')
        ax.set_xticks([]); ax.set_yticks([])
        # Vẽ viền cam
        for spine in ax.spines.values():
            spine.set_color('orange')
            spine.set_linewidth(3)
            
        # ✅ FIX: Loại bỏ hash dài của Roboflow và rút gọn tên file để tránh đè chữ
        raw_name = Path(item['filename']).name
        clean_name = raw_name.split(".rf.")[0] if ".rf." in raw_name else raw_name
        if len(clean_name) > 20:
            clean_name = clean_name[:18] + "..."
            
        ax.set_title(f"False Alarm: {clean_name}\nProb(FAIL): {item['prob_fail']:.2%}", color='orange', fontsize=9)

    # Figure titles
    fig.suptitle("MODEL ERROR ANALYSIS & AUDITING — SEALED TEST SET\n"
                 "Row 1 (Red Border): Missed Defects (True FAIL, Predicted OK)\n"
                 "Row 2 (Orange Border): False Alarms (True OK, Predicted FAIL)",
                 fontsize=13, fontweight='bold', color='darkblue')

    plt.tight_layout()
    # Tăng khoảng cách đứng (hspace) để các tiêu đề không bị chạm vào ảnh hàng dưới
    plt.subplots_adjust(top=0.85, hspace=0.45)
    out_path = REPORT_DIR / "ch4_error_analysis.png"
    plt.savefig(out_path, dpi=150)
    plt.close()
    print(f"✅ Error Analysis grid saved successfully: {out_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
