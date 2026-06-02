"""
scripts/evaluate_multiclass_tflite.py
-------------------------------------
Đánh giá CHÍNH THỨC mô hình TFLite đa lớp (Tier-2) trên tập test niêm phong
`data/split_multiclass/test/`, xuất evidence cứng (JSON + confusion matrix PNG)
tương đương bộ evidence đã có cho mô hình nhị phân (Tier-1).

Dùng chung `InferenceEngine` để tiền xử lý y hệt lúc chạy thật (BGR→RGB→preprocess_input).
Đánh giá ở chế độ argmax ĐẦY ĐỦ 4 lớp (gồm cả OK) để phản ánh đúng năng lực model gốc
— KHÁC với chế độ `defect_only` chỉ dùng trong luồng audit khi đã FAIL.

Chạy:  python scripts/evaluate_multiclass_tflite.py
"""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from src.core.inference import InferenceEngine

CLASS_NAMES = ["Crushed", "Dirty", "OK", "Torn"]   # khớp thứ tự sorted() lúc train
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

TEST_DIR = ROOT_DIR / "data" / "split_multiclass" / "test"
REPORT_DIR = ROOT_DIR.parent / "report"
METRICS_PATH = REPORT_DIR / "multiclass_official_metrics.json"
CM_PATH = REPORT_DIR / "screenshots" / "multiclass" / "multiclass_confusion_matrix_test.png"


def load_config():
    with (ROOT_DIR / "configs" / "settings.yaml").open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def iter_test_images():
    for cls in CLASS_NAMES:
        cdir = TEST_DIR / cls
        if not cdir.is_dir():
            continue
        for p in sorted(cdir.iterdir()):
            if p.suffix.lower() in IMAGE_EXTS:
                yield cls, p


def save_confusion_matrix(cm, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns
        path.parent.mkdir(parents=True, exist_ok=True)
        plt.figure(figsize=(6, 5))
        sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
                    xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES)
        plt.xlabel("Predicted")
        plt.ylabel("True")
        plt.title("Multiclass TFLite — Test Confusion Matrix")
        plt.tight_layout()
        plt.savefig(path, dpi=150)
        plt.close()
        return str(path)
    except Exception as e:
        print(f"[WARNING] Không vẽ được confusion matrix: {e}")
        return None


def main():
    config = load_config()
    if not TEST_DIR.is_dir():
        raise SystemExit(f"Không tìm thấy test set: {TEST_DIR}")

    engine = InferenceEngine(config["model"])
    if engine.multiclass_interpreter is None and engine.multiclass_model is None:
        raise SystemExit("Mô hình đa lớp chưa nạp được — kiểm tra multiclass_path trong settings.yaml")

    idx = {c: i for i, c in enumerate(CLASS_NAMES)}
    y_true, y_pred = [], []
    per_class_total = {c: 0 for c in CLASS_NAMES}

    for cls, path in iter_test_images():
        img = cv2.imread(str(path))
        if img is None:
            print(f"[skip] đọc lỗi: {path.name}")
            continue
        res = engine.predict_multiclass(img, defect_only=False)
        pred = res["candidates"][0]["label"]   # argmax đầy đủ 4 lớp
        y_true.append(idx[cls])
        y_pred.append(idx[pred])
        per_class_total[cls] += 1

    total = len(y_true)
    if total == 0:
        raise SystemExit("Không có ảnh test nào được đánh giá.")

    from sklearn.metrics import classification_report, confusion_matrix
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(CLASS_NAMES))))
    report = classification_report(
        y_true, y_pred, labels=list(range(len(CLASS_NAMES))),
        target_names=CLASS_NAMES, output_dict=True, zero_division=0,
    )
    accuracy = sum(1 for t, p in zip(y_true, y_pred) if t == p) / total

    cm_png = save_confusion_matrix(cm, CM_PATH)

    metrics = {
        "model": {
            "multiclass_model_path": config["model"].get("multiclass_path"),
            "labels": CLASS_NAMES,
            "eval_mode": "argmax full 4-class (not defect_only)",
        },
        "dataset": {
            "test_dir": str(TEST_DIR.relative_to(ROOT_DIR)),
            "total_images": total,
            "per_class": per_class_total,
        },
        "accuracy": accuracy,
        "confusion_matrix_labels": CLASS_NAMES,
        "confusion_matrix": cm.tolist(),
        "classification_report": report,
        "outputs": {
            "metrics_json": str(METRICS_PATH),
            "confusion_matrix_png": cm_png,
        },
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    with METRICS_PATH.open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)

    # In bảng tóm tắt ra console
    print("=" * 64)
    print("MULTICLASS TFLITE — OFFICIAL TEST METRICS (Tier-2)")
    print("=" * 64)
    print(f"Test images: {total}  |  per-class: {per_class_total}")
    print(f"Overall accuracy: {accuracy*100:.2f}%")
    print(f"{'CLASS':<10}{'Precision':>10}{'Recall':>10}{'F1':>10}{'Support':>10}")
    for c in CLASS_NAMES:
        r = report[c]
        print(f"{c:<10}{r['precision']*100:>9.2f}%{r['recall']*100:>9.2f}%{r['f1-score']*100:>9.2f}%{int(r['support']):>10}")
    print("-" * 64)
    print(f"Saved: {METRICS_PATH}")
    if cm_png:
        print(f"Saved: {cm_png}")


if __name__ == "__main__":
    main()
