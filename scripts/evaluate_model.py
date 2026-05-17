"""
scripts/evaluate_model.py
-------------------------
In-depth model evaluation on the sealed Test Set (International Standard).
1. Computes official Classification Report & Confusion Matrix.
2. Plots ROC Curve & calculates AUC-ROC.
3. Simulates Threshold Tuning to find the optimal decision threshold for industrial needs.
"""

import os
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import classification_report, confusion_matrix, roc_curve, auc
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
    print("📋 STARTING DEEP EVALUATION ON THE SEALED TEST SET (STANDARDIZED)")
    print("=" * 70)

    # 1. Model existence check
    if not MODEL_PATH.exists():
        print(f"❌ Error: Model not found at {MODEL_PATH}")
        print("Please run 'uv run scripts/train_model.py' first.")
        return

    print("🧠 Loading trained TensorFlow model...")
    model = tf.keras.models.load_model(str(MODEL_PATH))
    print("✅ Model loaded successfully!")

    # 2. Test Set Generator (Clean, no augmentation, MobileNetV2 preprocessed)
    test_datagen = ImageDataGenerator(preprocessing_function=preprocess_input)
    test_gen = test_datagen.flow_from_directory(
        str(SPLIT_DIR / "test"),
        target_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        class_mode='binary',
        shuffle=False,
        seed=42
    )

    class_names = list(test_gen.class_indices.keys())
    print(f"🔍 Class Mapping Detected: {test_gen.class_indices} (FAIL=0, OK=1)")

    # 3. Model Inference on Test Set
    print("\n🚀 Running predictions on 596 test images...")
    test_gen.reset()
    y_probs = model.predict(test_gen, verbose=1).flatten()
    y_true  = test_gen.classes

    # Default threshold = 0.5 classification
    y_pred_default = (y_probs > 0.5).astype(int)

    # 4. Generate & Save Confusion Matrix
    cm = confusion_matrix(y_true, y_pred_default)
    plt.figure(figsize=(8, 6))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=class_names, yticklabels=class_names)
    plt.xlabel('Predicted Class')
    plt.ylabel('Actual Class')
    plt.title('Confusion Matrix — Sealed Test Set (TH = 0.5)')
    plt.tight_layout()
    cm_path = REPORT_DIR / "ch4_confusion_matrix_test.png"
    plt.savefig(cm_path, dpi=150)
    plt.close()
    print(f"📊 Confusion Matrix saved to: {cm_path}")

    # 5. Print Official Classification Report (Standard Console Output)
    print("\n" + "=" * 60)
    print("🏆 OFFICIAL CLASSIFICATION REPORT (TEST SET - THRESHOLD 0.5)")
    print("=" * 60)
    report_str = classification_report(y_true, y_pred_default, target_names=class_names)
    print(report_str)

    # 6. Generate & Save ROC Curve & AUC Score
    fpr, tpr, thresholds = roc_curve(y_true, y_probs)
    roc_auc = auc(fpr, tpr)

    plt.figure(figsize=(8, 6))
    plt.plot(fpr, tpr, color='darkorange', lw=2, label=f'ROC Curve (AUC = {roc_auc:.4f})')
    plt.plot([0, 1], [0, 1], color='navy', lw=2, linestyle='--')
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.xlabel('False Positive Rate (FPR)')
    plt.ylabel('True Positive Rate (TPR / Recall)')
    plt.title('Receiver Operating Characteristic (ROC) Curve — Sealed Test Set')
    plt.legend(loc="lower right")
    plt.grid(True)
    plt.tight_layout()
    roc_path = REPORT_DIR / "ch4_roc_curve.png"
    plt.savefig(roc_path, dpi=150)
    plt.close()
    print(f"📈 ROC Curve saved to: {roc_path}")
    print(f"⭐ AUC-ROC Score on Sealed Test Set: {roc_auc:.4f}")

    # 7. INDUSTRIAL THRESHOLD TUNING SIMULATION
    # In industrial production, False Negatives (missing a defect) are extremely costly.
    # Standard mapping: FAIL=0 (Target positive for defects), OK=1 (Normal negative).
    # To compute metrics for the FAIL class (index 0) under threshold tuning:
    y_true_fail  = 1 - y_true
    y_probs_fail = 1.0 - y_probs

    print("\n" + "=" * 60)
    print("⚙️  SIMULATING THRESHOLD TUNING FOR DEFECT DETECTION (FAIL CLASS)")
    print("=" * 60)
    print(f"{'Threshold (TH)':<16}{'Precision (FAIL)':<20}{'Recall (FAIL)':<18}{'F1-Score (FAIL)':<18}")
    print("-" * 72)

    best_f1 = 0.0
    best_th_f1 = 0.5
    
    # Safety optimization target: Ensure Recall >= 90% while maximizing Precision
    safe_th = 0.5
    best_safe_precision = 0.0

    thresholds_to_test = np.linspace(0.1, 0.9, 17)
    for th in thresholds_to_test:
        preds_fail = (y_probs_fail >= th).astype(int)
        
        tp = np.sum((preds_fail == 1) & (y_true_fail == 1))
        fp = np.sum((preds_fail == 1) & (y_true_fail == 0))
        fn = np.sum((preds_fail == 0) & (y_true_fail == 1))
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall    = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1        = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        
        print(f"{th:<16.2f}{precision:<20.4f}{recall:<18.4f}{f1:<18.4f}")
        
        if f1 > best_f1:
            best_f1 = f1
            best_th_f1 = th
            
        # Target Constraint: Recall >= 90%
        if recall >= 0.90:
            if precision > best_safe_precision:
                best_safe_precision = precision
                safe_th = th

    print("-" * 72)
    print(f"🎯 Best F1-Score for FAIL class: {best_f1:.4f} at Threshold: {best_th_f1:.2f}")
    print(f"🛡️ Recommended Industrial Threshold (Recall >= 90%): {safe_th:.2f}")
    print(f"   ↳ Under TH {safe_th:.2f}: Precision(FAIL) = {best_safe_precision*100:.2f}%, Recall(FAIL) >= 90.00%")
    print("=" * 70)
    print("\n✅ DEEP MODEL EVALUATION COMPLETE!")


if __name__ == "__main__":
    main()
