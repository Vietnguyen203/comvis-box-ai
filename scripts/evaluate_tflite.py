"""
scripts/evaluate_tflite.py
--------------------------
Official evaluation for the production TensorFlow Lite model.

This script evaluates the deployable artifact, not the training-time Keras
model. It uses the sealed test split and writes machine-readable metrics for
future comparison.
"""

import csv
import json
from pathlib import Path

import cv2
import matplotlib
import numpy as np
import seaborn as sns
import tensorflow as tf
from matplotlib import pyplot as plt
from sklearn.metrics import (
    auc,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_curve,
)
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input


matplotlib.use("Agg")


ROOT_DIR = Path(__file__).resolve().parents[1]
SPLIT_DIR = ROOT_DIR / "data" / "split" / "test"
MODEL_PATH = ROOT_DIR / "models" / "box_defect_model_optimized_fp16.tflite"
REPORT_DIR = ROOT_DIR.parent / "report"
SCREENSHOT_DIR = REPORT_DIR / "screenshots"
METRICS_PATH = REPORT_DIR / "tflite_official_metrics.json"
THRESHOLD_CSV_PATH = REPORT_DIR / "tflite_threshold_tuning.csv"

IMG_SIZE = (224, 224)
CLASS_NAMES = ["FAIL", "OK"]


def save_figure_with_fallback(path: Path, dpi=150):
    """Save a figure, using a numbered fallback if the target file is locked."""
    try:
        plt.savefig(path, dpi=dpi)
        return path
    except PermissionError:
        for index in range(1, 100):
            fallback = path.with_name(f"{path.stem}_{index:02d}{path.suffix}")
            if not fallback.exists():
                plt.savefig(fallback, dpi=dpi)
                return fallback
        raise


def list_test_images():
    paths = []
    labels = []
    for class_name, label in [("FAIL", 0), ("OK", 1)]:
        class_dir = SPLIT_DIR / class_name
        if not class_dir.exists():
            raise FileNotFoundError(f"Missing test directory: {class_dir}")

        class_paths = []
        for pattern in ("*.jpg", "*.jpeg", "*.png", "*.bmp"):
            class_paths.extend(class_dir.glob(pattern))

        for path in sorted(class_paths):
            paths.append(path)
            labels.append(label)

    if not paths:
        raise RuntimeError(f"No test images found under {SPLIT_DIR}")
    return paths, np.array(labels, dtype=np.int32)


def preprocess_image(path: Path, input_dtype):
    image_bgr = cv2.imread(str(path))
    if image_bgr is None:
        raise ValueError(f"OpenCV could not read image: {path}")

    image_bgr = cv2.resize(image_bgr, IMG_SIZE, interpolation=cv2.INTER_AREA)
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    batch = np.expand_dims(image_rgb.astype(np.float32), axis=0)
    batch = preprocess_input(batch)
    return batch.astype(input_dtype)


def run_tflite_predictions(paths):
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"TFLite model not found: {MODEL_PATH}")

    interpreter = tf.lite.Interpreter(model_path=str(MODEL_PATH))
    interpreter.allocate_tensors()

    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]
    input_dtype = input_details["dtype"]

    probs_ok = []
    for path in paths:
        batch = preprocess_image(path, input_dtype)
        interpreter.set_tensor(input_details["index"], batch)
        interpreter.invoke()
        probs_ok.append(float(interpreter.get_tensor(output_details["index"])[0][0]))

    metadata = {
        "model_path": str(MODEL_PATH.relative_to(ROOT_DIR)),
        "model_size_mb": round(MODEL_PATH.stat().st_size / (1024 * 1024), 4),
        "input_shape": input_details["shape"].tolist(),
        "input_dtype": str(input_details["dtype"]),
        "output_shape": output_details["shape"].tolist(),
        "output_dtype": str(output_details["dtype"]),
    }
    return np.array(probs_ok, dtype=np.float32), metadata


def metrics_at_ok_threshold(y_true, probs_ok, ok_threshold):
    y_pred = (probs_ok >= ok_threshold).astype(np.int32)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    report = classification_report(
        y_true,
        y_pred,
        labels=[0, 1],
        target_names=CLASS_NAMES,
        digits=4,
        output_dict=True,
        zero_division=0,
    )
    return y_pred, cm, report


def build_threshold_table(y_true, probs_ok):
    rows = []
    y_true_fail = 1 - y_true
    probs_fail = 1.0 - probs_ok

    for fail_threshold in np.linspace(0.05, 0.95, 19):
        pred_fail = (probs_fail >= fail_threshold).astype(np.int32)
        precision, recall, f1, _ = precision_recall_fscore_support(
            y_true_fail,
            pred_fail,
            labels=[1],
            average=None,
            zero_division=0,
        )
        ok_threshold = 1.0 - fail_threshold
        rows.append(
            {
                "ok_threshold": round(float(ok_threshold), 4),
                "fail_threshold": round(float(fail_threshold), 4),
                "precision_fail": round(float(precision[0]), 6),
                "recall_fail": round(float(recall[0]), 6),
                "f1_fail": round(float(f1[0]), 6),
            }
        )
    return rows


def save_plots(y_true, probs_ok, cm_05, cm_085):
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    for suffix, cm, title in [
        ("tflite_th05", cm_05, "TFLite Confusion Matrix - OK Threshold 0.50"),
        ("tflite_th085", cm_085, "TFLite Confusion Matrix - OK Threshold 0.85"),
    ]:
        plt.figure(figsize=(8, 6))
        sns.heatmap(
            cm,
            annot=True,
            fmt="d",
            cmap="Greens",
            xticklabels=CLASS_NAMES,
            yticklabels=CLASS_NAMES,
        )
        plt.xlabel("Predicted Class")
        plt.ylabel("Actual Class")
        plt.title(title)
        plt.tight_layout()
        save_figure_with_fallback(SCREENSHOT_DIR / f"ch4_confusion_matrix_{suffix}.png")
        plt.close()

    fpr, tpr, _ = roc_curve(y_true, probs_ok)
    roc_auc = auc(fpr, tpr)
    plt.figure(figsize=(8, 6))
    plt.plot(fpr, tpr, color="darkgreen", lw=2, label=f"TFLite ROC (AUC = {roc_auc:.4f})")
    plt.plot([0, 1], [0, 1], color="navy", lw=2, linestyle="--")
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title("TFLite ROC Curve - Sealed Test Set")
    plt.legend(loc="lower right")
    plt.grid(True)
    plt.tight_layout()
    save_figure_with_fallback(SCREENSHOT_DIR / "ch4_roc_curve_tflite.png")
    plt.close()
    return float(roc_auc)


def choose_recommendations(threshold_rows):
    best_f1 = max(threshold_rows, key=lambda row: row["f1_fail"])
    high_recall = [row for row in threshold_rows if row["recall_fail"] >= 0.95]
    if high_recall:
        safety = max(high_recall, key=lambda row: (row["precision_fail"], row["f1_fail"]))
    else:
        safety = max(threshold_rows, key=lambda row: (row["recall_fail"], row["precision_fail"]))
    return best_f1, safety


def main():
    print("=" * 72)
    print("OFFICIAL TFLITE MODEL EVALUATION - SEALED TEST SET")
    print("=" * 72)

    paths, y_true = list_test_images()
    probs_ok, model_metadata = run_tflite_predictions(paths)

    y_pred_05, cm_05, report_05 = metrics_at_ok_threshold(y_true, probs_ok, 0.50)
    y_pred_085, cm_085, report_085 = metrics_at_ok_threshold(y_true, probs_ok, 0.85)
    roc_auc = save_plots(y_true, probs_ok, cm_05, cm_085)

    threshold_rows = build_threshold_table(y_true, probs_ok)
    best_f1, safety = choose_recommendations(threshold_rows)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    with THRESHOLD_CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(threshold_rows[0].keys()))
        writer.writeheader()
        writer.writerows(threshold_rows)

    metrics = {
        "model": model_metadata,
        "dataset": {
            "test_dir": str(SPLIT_DIR.relative_to(ROOT_DIR)),
            "total_images": int(len(y_true)),
            "fail_images": int(np.sum(y_true == 0)),
            "ok_images": int(np.sum(y_true == 1)),
        },
        "auc_roc_ok_probability": round(roc_auc, 6),
        "threshold_0_50": {
            "ok_threshold": 0.50,
            "confusion_matrix_labels": CLASS_NAMES,
            "confusion_matrix": cm_05.tolist(),
            "accuracy": round(float(report_05["accuracy"]), 6),
            "classification_report": report_05,
        },
        "threshold_0_85": {
            "ok_threshold": 0.85,
            "confusion_matrix_labels": CLASS_NAMES,
            "confusion_matrix": cm_085.tolist(),
            "accuracy": round(float(report_085["accuracy"]), 6),
            "classification_report": report_085,
        },
        "recommended_thresholds": {
            "best_fail_f1": best_f1,
            "safety_recall_at_least_95_percent": safety,
        },
        "outputs": {
            "metrics_json": str(METRICS_PATH.relative_to(REPORT_DIR.parent)),
            "threshold_csv": str(THRESHOLD_CSV_PATH.relative_to(REPORT_DIR.parent)),
            "confusion_matrix_threshold_0_50": "report/screenshots/ch4_confusion_matrix_tflite_th05.png",
            "confusion_matrix_threshold_0_85": "report/screenshots/ch4_confusion_matrix_tflite_th085.png",
            "roc_curve": "report/screenshots/ch4_roc_curve_tflite.png",
        },
    }

    with METRICS_PATH.open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(f"Model: {model_metadata['model_path']} ({model_metadata['model_size_mb']} MB)")
    print(
        "Dataset: "
        f"{metrics['dataset']['total_images']} images "
        f"({metrics['dataset']['fail_images']} FAIL, {metrics['dataset']['ok_images']} OK)"
    )
    print(f"AUC-ROC: {roc_auc:.4f}")
    print("\nThreshold OK >= 0.50")
    print(cm_05)
    print(classification_report(y_true, y_pred_05, target_names=CLASS_NAMES, digits=4, zero_division=0))
    print("\nThreshold OK >= 0.85")
    print(cm_085)
    print(classification_report(y_true, y_pred_085, target_names=CLASS_NAMES, digits=4, zero_division=0))
    print("\nRecommended thresholds")
    print(f"Best FAIL F1: OK >= {best_f1['ok_threshold']:.2f} / FAIL >= {best_f1['fail_threshold']:.2f}")
    print(
        "Safety target recall>=95%: "
        f"OK >= {safety['ok_threshold']:.2f} / FAIL >= {safety['fail_threshold']:.2f} "
        f"(Precision FAIL={safety['precision_fail']:.4f}, Recall FAIL={safety['recall_fail']:.4f})"
    )
    print(f"\nSaved metrics: {METRICS_PATH}")
    print(f"Saved threshold table: {THRESHOLD_CSV_PATH}")
    print("=" * 72)


if __name__ == "__main__":
    main()
