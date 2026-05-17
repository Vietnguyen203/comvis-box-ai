"""
scripts/robustness_test.py
--------------------------
Industrial Robustness & Stress Testing for Box Defect Detection Model.
Evaluates model resistance against simulated real-world factory noise:
  - Gaussian Noise (representing sensor noise / low-light static)
  - Motion Blur (representing vibration / fast-moving conveyor belts)
  - Brightness Shifts (representing factory lighting fluctuations)
Saves summary performance charts in report/screenshots/ch4_robustness_test.png.
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import cv2
import tensorflow as tf
from pathlib import Path
from tensorflow.keras.preprocessing.image import img_to_array
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

# --- Path Configurations ---
ROOT_DIR   = Path(__file__).resolve().parents[1]
SPLIT_DIR  = ROOT_DIR / "data" / "split"
MODEL_PATH = ROOT_DIR / "models" / "box_defect_model_optimized.h5"
REPORT_DIR = ROOT_DIR.parent / "report" / "screenshots"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

IMG_SIZE = (224, 224)

# --- Perturbation Helper Functions ---
def add_gaussian_noise(img_rgb, std=20):
    """Simulates camera sensor noise."""
    noise = np.random.normal(0, std, img_rgb.shape)
    noisy = np.clip(img_rgb + noise, 0, 255).astype(np.uint8)
    return noisy

def add_motion_blur(img_rgb, kernel_size=9):
    """Simulates fast conveyor belt movement or camera vibration."""
    if kernel_size % 2 == 0:
        kernel_size += 1
    kernel = np.zeros((kernel_size, kernel_size))
    # Horizontal motion blur
    kernel[int((kernel_size - 1) / 2), :] = np.ones(kernel_size)
    kernel = kernel / kernel_size
    blurred = cv2.filter2D(img_rgb, -1, kernel)
    return blurred

def adjust_brightness(img_rgb, factor=0.7):
    """Simulates shift in factory lighting conditions."""
    adjusted = np.clip(img_rgb * factor, 0, 255).astype(np.uint8)
    return adjusted

# --- Robustness Evaluator ---
def evaluate_robustness(model, test_images, y_true, perturbation_func, param_val):
    """Evaluates accuracy under specific image perturbation."""
    correct = 0
    total = len(test_images)
    
    # Process images batch-by-batch or one by one
    processed_imgs = []
    for img_rgb in test_images:
        perturbed = perturbation_func(img_rgb, param_val) if param_val is not None else img_rgb
        arr = img_to_array(perturbed)
        processed_imgs.append(preprocess_input(arr))
        
    x_test = np.array(processed_imgs)
    preds = model.predict(x_test, batch_size=32, verbose=0)
    
    # Compute accuracy based on threshold 0.5
    y_pred = (preds[:, 0] > 0.5).astype(int)  # 1 = OK, 0 = FAIL
    correct = np.sum(y_pred == y_true)
    
    return (correct / total) * 100

def main():
    print("=" * 70)
    print("🔬 RUNNING SCIENTIFIC ROBUSTNESS & ENVIRONMENTAL STRESS TESTING")
    print("=" * 70)
    
    if not MODEL_PATH.exists():
        print(f"❌ Error: Final model not found at {MODEL_PATH}")
        return
        
    print("🧠 Loading TensorFlow model...")
    model = tf.keras.models.load_model(str(MODEL_PATH))
    # Warm up Keras 3 symbolic tensors
    _ = model(tf.zeros((1, 224, 224, 3)))
    print("✅ Model loaded and warmed up successfully.")
    
    # Load all images from the Sealed Test Set
    test_ok_dir = SPLIT_DIR / "test" / "OK"
    test_fail_dir = SPLIT_DIR / "test" / "FAIL"
    
    if not test_ok_dir.exists() or not test_fail_dir.exists():
        print("❌ Error: Test directory structure is invalid.")
        return
        
    ok_paths = list(test_ok_dir.glob("*.jpg")) + list(test_ok_dir.glob("*.png")) + list(test_ok_dir.glob("*.jpeg"))
    fail_paths = list(test_fail_dir.glob("*.jpg")) + list(test_fail_dir.glob("*.png")) + list(test_fail_dir.glob("*.jpeg"))
    
    print(f"📂 Loading Test dataset: {len(ok_paths)} OK samples, {len(fail_paths)} FAIL samples...")
    
    test_images = []
    y_true = []
    
    for p in ok_paths:
        img_bgr = cv2.imread(str(p))
        if img_bgr is not None:
            img_resized = cv2.resize(img_bgr, IMG_SIZE)
            img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)
            test_images.append(img_rgb)
            y_true.append(1)  # OK = 1
            
    for p in fail_paths:
        img_bgr = cv2.imread(str(p))
        if img_bgr is not None:
            img_resized = cv2.resize(img_bgr, IMG_SIZE)
            img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)
            test_images.append(img_rgb)
            y_true.append(0)  # FAIL = 0
            
    y_true = np.array(y_true)
    total_samples = len(test_images)
    print(f"✅ Loaded {total_samples} total images for robustness profiling.")
    
    # Define perturbation scenarios
    scenarios = [
        {"name": "Clean Baseline", "func": lambda img, p: img, "param": None, "desc": "Standard lab conditions"},
        {"name": "Low Noise (σ=15)", "func": add_gaussian_noise, "param": 15, "desc": "Light sensor static"},
        {"name": "High Noise (σ=30)", "func": add_gaussian_noise, "param": 30, "desc": "Heavy sensor static"},
        {"name": "Low Blur (k=7)", "func": add_motion_blur, "param": 7, "desc": "Conveyor vibration"},
        {"name": "High Blur (k=15)", "func": add_motion_blur, "param": 15, "desc": "Fast conveyor blur"},
        {"name": "Low Light (x0.6)", "func": adjust_brightness, "param": 0.6, "desc": "Dim factory lights"},
        {"name": "Overexposure (x1.4)", "func": adjust_brightness, "param": 1.4, "desc": "Strong bulb glare"}
    ]
    
    results = []
    print("\n🚀 Initiating stress evaluation across scenarios...")
    for idx, sc in enumerate(scenarios):
        acc = evaluate_robustness(model, test_images, y_true, sc["func"], sc["param"])
        results.append((sc["name"], acc, sc["desc"]))
        print(f"   [{idx + 1}/{len(scenarios)}] {sc['name']:<22} | Accuracy: {acc:6.2f}% | {sc['desc']}")
        
    # --- Generate Beautiful Chart ---
    print("\n📊 Generating beautiful comparative performance chart...")
    names = [r[0] for r in results]
    accuracies = [r[1] for r in results]
    
    plt.figure(figsize=(10, 6))
    colors = ['#1f77b4', '#aec7e8', '#ff7f0e', '#ffbb78', '#2ca02c', '#98df8a', '#d62728']
    bars = plt.bar(names, accuracies, color=colors, edgecolor='black', width=0.6)
    
    plt.title("ENVIRONMENTAL ROBUSTNESS & STRESS TESTING — SEALED TEST SET\n"
              "Model: MobileNetV2 | Task: Box Defect Classification", fontsize=12, fontweight='bold', pad=15)
    plt.ylabel("Classification Accuracy (%)", fontsize=10, fontweight='bold')
    plt.xlabel("Industrial Environmental Scenario", fontsize=10, fontweight='bold')
    plt.ylim(0, 110)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    # Draw a threshold line at 80.00% (Acceptable industrial minimum)
    plt.axhline(y=80.0, color='red', linestyle=':', label='Industrial Limit (80%)', linewidth=1.5)
    
    for bar in bars:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2.0, yval + 1.5, f"{yval:.2f}%", 
                 ha='center', va='bottom', fontsize=9, fontweight='bold')
                 
    plt.xticks(rotation=20, ha='right')
    plt.legend(loc='lower left')
    plt.tight_layout()
    
    out_path = REPORT_DIR / "ch4_robustness_test.png"
    plt.savefig(out_path, dpi=150)
    plt.close()
    
    print(f"✅ Robustness Chart saved successfully at: {out_path}")
    print("=" * 70)
    print("📊 ROBUSTNESS PROFILE COMPLETE!")
    print("=" * 70)

if __name__ == "__main__":
    main()
