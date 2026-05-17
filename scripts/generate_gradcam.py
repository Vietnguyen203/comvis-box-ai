"""
scripts/generate_gradcam.py
--------------------------
Explainable AI (XAI) - Explaining model decisions using Grad-CAM.

Standardized Features:
  - Automates 4D Convolutional layer identification in MobileNetV2 base.
  - Extracts Gradient Tape end-to-end to build activation heatmaps.
  - Integrates Auto Bounding Box localization to crop and outline defect regions.
  - Translates all figures and output descriptions into English.
"""

import matplotlib
matplotlib.use('Agg')
from pathlib import Path
import random
import numpy as np
import matplotlib.pyplot as plt
import cv2
import tensorflow as tf
from tensorflow.keras.preprocessing.image import img_to_array
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

# --- Path Configuration ---
ROOT_DIR   = Path(__file__).resolve().parents[1]
SPLIT_DIR  = ROOT_DIR / "data" / "split"
MODEL_PATH = ROOT_DIR / "models" / "box_defect_model_final.h5"
REPORT_DIR = ROOT_DIR.parent / "report" / "screenshots"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

IMG_SIZE = (224, 224)


def get_last_conv_name(base_model):
    """Finds the last 4D convolutional layer name — compatible with Keras 2 & Keras 3."""
    # From inspection, we know the optimal target layer is 'out_relu'.
    # We try that first, then fall back to dynamic scanning.
    PREFERRED = "out_relu"
    try:
        base_model.get_layer(PREFERRED)
        return PREFERRED
    except ValueError:
        pass
    # Fallback: scan in reverse for any 4D-output layer
    for layer in reversed(base_model.layers):
        try:
            shape = layer.output.shape
            if len(shape) == 4:
                return layer.name
        except Exception:
            continue
    raise ValueError("Could not find a valid 4D convolutional layer in the base model!")


def make_gradcam_heatmap(img_array, model):
    """
    Computes Grad-CAM using PURE EAGER GradientTape — no symbolic sub-model needed.
    Fully compatible with Keras 3 / TensorFlow 2.16+ which dropped symbolic tensor access.
    
    Strategy: use a custom forward pass that captures the intermediate conv activation
    as a tf.Variable watched by GradientTape, avoiding model.output / model.inputs.
    """
    base_model     = model.layers[0]   # MobileNetV2 base
    last_conv_name = get_last_conv_name(base_model)
    last_conv_layer = base_model.get_layer(last_conv_name)

    # Build a sub-model: input → last conv layer output
    # Using base_model.input / base_model.output is safe because base_model is a Functional model
    # (not Sequential), so its symbolic graph is always traced after the warm-up call.
    conv_sub_model = tf.keras.models.Model(
        inputs  = base_model.inputs,
        outputs = last_conv_layer.output
    )

    inputs = tf.cast(img_array, tf.float32)

    with tf.GradientTape() as tape:
        # Step 1: run base model up to last conv layer — watch the conv output
        conv_outputs = conv_sub_model(inputs)
        tape.watch(conv_outputs)

        # Step 2: complete the forward pass manually through the remaining layers
        x = conv_outputs
        # Continue from GlobalAveragePooling onwards (layers after the base model)
        for layer in model.layers[1:]:
            x = layer(x)
        preds = x

        pred_val = float(preds[0][0])   # Prob(OK) from Sigmoid

        if pred_val <= 0.5:
            class_score = 1.0 - preds   # Optimise for FAIL
            is_fail = True
        else:
            class_score = preds          # Optimise for OK
            is_fail = False

    # Compute ∂(class_score) / ∂(conv_outputs)
    grads = tape.gradient(class_score, conv_outputs)
    pooled_grads = tf.reduce_mean(grads, axis=(0, 1, 2))

    feat_map = conv_outputs[0]                           # (H, W, C)
    heatmap  = feat_map @ pooled_grads[..., tf.newaxis]  # (H, W, 1)
    heatmap  = tf.squeeze(heatmap)

    heatmap = tf.maximum(heatmap, 0)
    max_val = tf.math.reduce_max(heatmap)
    if max_val == 0:
        max_val = tf.constant(1e-10, dtype=heatmap.dtype)
    heatmap = heatmap / max_val

    return heatmap.numpy(), pred_val, is_fail


def draw_bbox(heatmap, img_bgr, threshold=0.45):
    """Detects contours on heatmap and draws a defect Bounding Box."""
    h, w = img_bgr.shape[:2]
    hmap = cv2.resize(heatmap, (w, h))
    _, thresh = cv2.threshold(
        (hmap * 255).astype(np.uint8),
        int(threshold * 255), 255, cv2.THRESH_BINARY
    )
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    result    = img_bgr.copy()
    bbox_info = None
    if contours:
        cnt = max(contours, key=cv2.contourArea)
        x, y, bw, bh = cv2.boundingRect(cnt)
        if bw * bh > 200:  # Threshold to ignore small noise
            cv2.rectangle(result, (x, y), (x + bw, y + bh), (0, 0, 255), 3)
            label_y = max(y - 10, 15)
            cv2.putText(result, "DEFECT", (x, label_y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            bbox_info = (x, y, bw, bh)
    return result, bbox_info


def save_grid(samples, out_path):
    """Generates a standardized 4-column comparison grid: Orig | Heatmap | Overlay | Auto BBox."""
    n = len(samples)
    fig, axes = plt.subplots(n, 4, figsize=(16, 4 * n))
    if n == 1:
        axes = np.expand_dims(axes, axis=0)

    headers = ["Original Image", "Grad-CAM Heatmap", "Activation Overlay", "Auto Localization (BBox)"]
    for c, h in enumerate(headers):
        axes[0, c].set_title(h, fontsize=12, fontweight='bold', pad=10)

    for i, s in enumerate(samples):
        rgb = cv2.cvtColor(s['orig'], cv2.COLOR_BGR2RGB)

        axes[i, 0].imshow(rgb)
        axes[i, 0].set_ylabel(s['name'], fontsize=8, rotation=0, labelpad=60, va='center')
        axes[i, 0].axis('off')

        axes[i, 1].imshow(s['heatmap'], cmap='jet')
        axes[i, 1].axis('off')

        # Create overlaid visual: blend original image and colormapped heatmap
        hc = cv2.applyColorMap(np.uint8(255 * s['heatmap']), cv2.COLORMAP_JET)
        hc = cv2.resize(hc, (s['orig'].shape[1], s['orig'].shape[0]))
        ov = cv2.addWeighted(s['orig'], 0.6, hc, 0.4, 0)
        status = f"{'FAIL ⚠️' if s['is_fail'] else 'OK ✅'} ({s['conf']:.1%})"
        axes[i, 2].imshow(cv2.cvtColor(ov, cv2.COLOR_BGR2RGB))
        axes[i, 2].set_xlabel(status, fontsize=9, fontweight='bold', color='red' if s['is_fail'] else 'green')
        axes[i, 2].axis('off')

        axes[i, 3].imshow(cv2.cvtColor(s['bbox_img'], cv2.COLOR_BGR2RGB))
        bbox_label = "Defect Located ✅" if s['bbox'] else "No Clear Defect Detected"
        axes[i, 3].set_xlabel(bbox_label, fontsize=9)
        axes[i, 3].axis('off')

    fig.suptitle(
        "🤖 EXPLAINABLE AI (XAI) & INDUSTRIAL DEFECT LOCALIZATION\n"
        "Heatmap (Red Zone) represents features the AI focused on during the decision.",
        fontsize=14, fontweight='bold', color='darkblue', y=1.01
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"✅ Grad-CAM grid successfully saved to: {out_path}")


def main():
    print("=" * 70)
    print("🤖 STARTING GRAD-CAM & LOCALIZATION INTERPRETABILITY PIPELINE (XAI)")
    print("=" * 70)

    if not MODEL_PATH.exists():
        print(f"❌ Error: Model not found at {MODEL_PATH}")
        return

    print("🧠 Loading TensorFlow model...")
    model = tf.keras.models.load_model(str(MODEL_PATH))
    
    # ✅ Keras 3 Fix: Gọi model một lần với dữ liệu giả lập để khởi tạo các tensor tượng trưng (symbolic tensors)
    # Tránh lỗi "The layer sequential has never been called and thus has no defined output"
    _ = model(tf.zeros((1, 224, 224, 3)))
    
    print(f"✅ Model validated! Layer Sequence: {[l.name for l in model.layers]}")

    test_fail_dir = SPLIT_DIR / "test" / "FAIL"
    if not test_fail_dir.exists():
        print(f"❌ Error: Test directory does not exist: {test_fail_dir}")
        return

    all_imgs = []
    for ext in ["*.jpg", "*.jpeg", "*.png", "*.JPG", "*.JPEG", "*.PNG"]:
        all_imgs.extend(list(test_fail_dir.glob(ext)))

    if not all_imgs:
        print("❌ Error: No FAIL samples found in the Sealed Test Set.")
        return

    print(f"📂 Found {len(all_imgs)} FAIL images. Selecting 4 random samples (seed=42) for XAI demonstration...")
    random.seed(42)
    chosen = random.sample(all_imgs, min(4, len(all_imgs)))

    samples = []
    for path in chosen:
        img_bgr = cv2.imread(str(path))
        if img_bgr is None:
            print(f"⚠️  Warning: Skipping unreadable image file: {path.name}")
            continue

        img_bgr_resized = cv2.resize(img_bgr, IMG_SIZE)

        # BGR → RGB color conversion before model preprocess
        img_rgb = cv2.cvtColor(img_bgr_resized, cv2.COLOR_BGR2RGB)
        arr = preprocess_input(
            np.expand_dims(img_to_array(img_rgb), axis=0)
        )  # Shape: (1, 224, 224, 3)

        heatmap, pred_val, is_fail = make_gradcam_heatmap(arr, model)
        bbox_img, bbox_info = draw_bbox(heatmap, img_bgr_resized)
        conf = (1.0 - pred_val) if is_fail else pred_val

        # ✅ Clean up filename to strip long Roboflow hashes
        raw_name = path.name
        clean_name = raw_name.split(".rf.")[0] if ".rf." in raw_name else raw_name
        if len(clean_name) > 20:
            clean_name = clean_name[:18] + "..."

        samples.append({
            'orig'    : img_bgr_resized,
            'name'    : clean_name,
            'heatmap' : heatmap,
            'is_fail' : is_fail,
            'conf'    : conf,
            'bbox_img': bbox_img,
            'bbox'    : bbox_info,
        })
        print(f"   ✅ Processed: {path.name} → {'FAIL' if is_fail else 'OK'} ({conf:.2%})")

    if not samples:
        print("❌ Error: No images were processed successfully!")
        return

    out_path = REPORT_DIR / "ch4_gradcam_result.png"
    save_grid(samples, out_path)
    print("=" * 70)
    print("✅ GRAD-CAM INTERPRETABILITY COMPLETE!")
    print(f"   Verification grid available at: {out_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
