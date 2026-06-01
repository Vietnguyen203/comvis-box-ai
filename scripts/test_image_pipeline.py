"""
Test the still-image inspection pipeline against images in test_images/.

This script emulates the live-camera path:
image -> camera-sized frame -> center ROI crop -> presence sensor -> AI prediction.
"""
import argparse
import csv
import os
import sys
from pathlib import Path

import cv2
import yaml

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from src.core.inference import InferenceEngine
from src.core.vision import VisionProcessor


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_labels(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", newline="", encoding="utf-8") as f:
        return {row["filename"]: row for row in csv.DictReader(f)}


def letterbox_to_frame(image, width: int, height: int):
    """Resize an image into a camera-sized frame without changing aspect ratio."""
    src_h, src_w = image.shape[:2]
    scale = min(width / src_w, height / src_h)
    new_w = max(1, int(src_w * scale))
    new_h = max(1, int(src_h * scale))

    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
    frame = cv2.copyMakeBorder(
        resized,
        (height - new_h) // 2,
        height - new_h - ((height - new_h) // 2),
        (width - new_w) // 2,
        width - new_w - ((width - new_w) // 2),
        borderType=cv2.BORDER_CONSTANT,
        value=(0, 0, 0),
    )
    return frame


def center_roi(frame, box_w: int, box_h: int):
    h, w = frame.shape[:2]
    box_w, box_h = min(box_w, w), min(box_h, h)
    x1, y1 = (w - box_w) // 2, (h - box_h) // 2
    x2, y2 = x1 + box_w, y1 + box_h
    return frame[y1:y2, x1:x2], (x1, y1, x2, y2)


def draw_debug(frame, roi_rect, presence, area, box_gate, result):
    x1, y1, x2, y2 = roi_rect
    if presence == "INSPECTING" and box_gate["status"] == "VALID_BOX":
        color = (0, 255, 0) if result and result["status"] == "OK" else (0, 0, 255)
        label = f"{result['status']} | OK prob {result['confidence']:.4f}"
    elif presence == "INSPECTING":
        color = (0, 165, 255)
        label = f"{box_gate['status']} | {box_gate['reason']}"
    elif presence == "OBJECT_TOO_SMALL":
        color = (0, 165, 255)
        label = f"OBJECT TOO SMALL | area {area:.0f}"
    else:
        color = (128, 128, 128)
        label = "WAITING FOR PRODUCT"

    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    cv2.putText(frame, label, (x1, max(24, y1 - 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)
    cv2.putText(frame, f"Presence: {presence} | area {area:.0f}", (24, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.75, color, 2)
    if box_gate:
        cv2.putText(
            frame,
            f"Gate: {box_gate['status']} | cov {box_gate['coverage']:.2f} | ar {box_gate['aspect_ratio']:.2f} | rect {box_gate['rectangularity']:.2f}",
            (24, 68),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.62,
            color,
            2,
        )
    return frame


def main():
    parser = argparse.ArgumentParser(description="Test Comvis Box still images through ROI + presence + AI.")
    parser.add_argument("--dir", default="test_images", help="Folder containing test images.")
    parser.add_argument("--config", default="configs/settings.yaml", help="Path to settings.yaml.")
    parser.add_argument("--background", default=None, help="Optional empty-background image for presence calibration.")
    parser.add_argument("--out", default="report/screenshots/image_pipeline_debug", help="Folder for debug images.")
    parser.add_argument("--labels", default="test_images/labels.csv", help="Optional CSV with filename,expected_gate,expected_ai.")
    parser.add_argument("--results", default="report/image_pipeline_results.csv", help="CSV path for structured test results.")
    args = parser.parse_args()

    config = load_config(ROOT_DIR / args.config)
    engine = InferenceEngine(config["model"])
    labels = load_labels(ROOT_DIR / args.labels)

    camera_config = config["camera"]
    frame_w = camera_config.get("width", 1280)
    frame_h = camera_config.get("height", 720)
    vision_config = config.get("vision", {})
    roi_w = vision_config.get("roi_width", 300)
    roi_h = vision_config.get("roi_height", 300)

    image_dir = ROOT_DIR / args.dir
    out_dir = ROOT_DIR / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    results_path = ROOT_DIR / args.results
    results_path.parent.mkdir(parents=True, exist_ok=True)

    images = sorted(p for p in image_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not images:
        raise SystemExit(f"No images found in {image_dir}")

    background_roi = None
    if args.background:
        bg = cv2.imread(str(ROOT_DIR / args.background))
        if bg is None:
            raise SystemExit(f"Cannot read background image: {args.background}")
        bg_frame = letterbox_to_frame(bg, frame_w, frame_h)
        background_roi, _ = center_roi(bg_frame, roi_w, roi_h)

    print(f"Frame: {frame_w}x{frame_h} | ROI: {roi_w}x{roi_h}")
    print(f"{'IMAGE':<18} {'PRESENCE':<18} {'BOX_GATE':<12} {'AI':<8} {'DEFECT':<10} {'EXP_DEF':<10} {'DEF?':<5} {'OK_PROB':>8} {'CHECK':<8}")
    print("-" * 135)

    rows = []
    for image_path in images:
        image = cv2.imread(str(image_path))
        if image is None:
            print(f"{image_path.name:<18} READ_ERROR")
            continue

        frame = letterbox_to_frame(image, frame_w, frame_h)
        roi, roi_rect = center_roi(frame, roi_w, roi_h)

        # Mỗi ảnh dùng một VisionProcessor riêng (lõi thị giác dùng chung với Desktop GUI).
        vision = VisionProcessor(config)
        if background_roi is None:
            blank_bg = cv2.GaussianBlur(cv2.cvtColor(roi * 0, cv2.COLOR_BGR2GRAY), (21, 21), 0)
            vision.bg_frame_roi = blank_bg.astype("float")
        else:
            vision.detect_presence(background_roi)

        presence, area = vision.detect_presence(roi)
        box_gate = vision.classify_box_gate(roi) if presence == "INSPECTING" else {
            "status": "-",
            "reason": "-",
            "coverage": 0.0,
            "aspect_ratio": 0.0,
            "rectangularity": 0.0,
        }
        result = engine.predict(roi) if presence == "INSPECTING" and box_gate["status"] == "VALID_BOX" else None

        defect_type = "-"
        if result:
            if result["status"] == "FAIL":
                # defect_only=True khớp với luồng audit Tier-2: luôn ra một dạng lỗi cụ thể.
                mc_res = engine.predict_multiclass(roi, defect_only=True)
                defect_type = mc_res["defect_type"]
            else:
                defect_type = "None"

        debug = draw_debug(frame.copy(), roi_rect, presence, area, box_gate, result)
        debug_path = out_dir / f"{image_path.stem}_debug.jpg"
        cv2.imwrite(str(debug_path), debug)

        ai_status = result["status"] if result else "-"
        ok_prob = f"{result['confidence']:.4f}" if result else "-"
        label = labels.get(image_path.name, {})
        expected_gate = (label.get("expected_gate") or "").strip()
        expected_ai = (label.get("expected_ai") or "").strip()
        expected_defect = (label.get("expected_defect") or "").strip()
        gate_pass = not expected_gate or box_gate["status"] == expected_gate
        ai_pass = not expected_ai or ai_status == expected_ai
        # CHECK chỉ tính gate + OK/FAIL. Loại lỗi (defect) báo cáo riêng để không che giấu trần Tier-2.
        check = "PASS" if gate_pass and ai_pass else "FAIL"

        # Khớp loại lỗi: chỉ xét khi sản phẩm thực sự FAIL và có nhãn defect kỳ vọng.
        if expected_defect and ai_status == "FAIL":
            defect_match = "OK" if defect_type == expected_defect else "MISS"
        else:
            defect_match = "-"

        row = {
            "filename": image_path.name,
            "presence": presence,
            "presence_area": f"{area:.0f}",
            "box_gate": box_gate["status"],
            "box_gate_reason": box_gate["reason"],
            "coverage": f"{box_gate['coverage']:.4f}",
            "aspect_ratio": f"{box_gate['aspect_ratio']:.4f}",
            "rectangularity": f"{box_gate['rectangularity']:.4f}",
            "ai_result": ai_status,
            "defect_type": defect_type,
            "expected_defect": expected_defect,
            "defect_match": defect_match,
            "ok_probability": ok_prob,
            "expected_gate": expected_gate,
            "expected_ai": expected_ai,
            "check": check,
            "debug_path": str(debug_path.relative_to(ROOT_DIR)),
            "notes": label.get("notes", ""),
        }
        rows.append(row)
        print(
            f"{image_path.name:<18} {presence:<18} {box_gate['status']:<12} "
            f"{ai_status:<8} {defect_type:<10} {expected_defect or '-':<10} {defect_match:<5} {ok_prob:>8} {check:<8}"
        )

    if rows:
        with results_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        passed = sum(1 for row in rows if row["check"] == "PASS")
        defect_total = sum(1 for row in rows if row["defect_match"] != "-")
        defect_hit = sum(1 for row in rows if row["defect_match"] == "OK")
        print("-" * 128)
        print(f"Saved results: {results_path.relative_to(ROOT_DIR)}")
        print(f"Checks (gate + OK/FAIL): {passed}/{len(rows)} PASS")
        if defect_total:
            print(f"Defect type match (Tier-2, informational): {defect_hit}/{defect_total}")


if __name__ == "__main__":
    main()
