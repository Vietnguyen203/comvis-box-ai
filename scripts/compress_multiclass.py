"""
scripts/compress_multiclass.py — NÉN MÔ HÌNH ĐA LỚP & ĐÁNH GIÁ TỐC ĐỘ (TFLITE)
Chuyển đổi mô hình Keras đa lớp (.h5) sang định dạng TFLite Float16 siêu nhẹ,
và chạy Benchmark so sánh hiệu năng xử lý (Độ trễ Latency, FPS, Tỷ lệ nén).
"""
import sys
import time
import numpy as np
import tensorflow as tf
from pathlib import Path

# Khắc phục lỗi Windows console encoding
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DIR = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT_DIR / "models" / "box_defect_model_multiclass.h5"
TFLITE_PATH = ROOT_DIR / "models" / "box_defect_model_multiclass_fp16.tflite"

TFLITE_PATH.parent.mkdir(parents=True, exist_ok=True)

def benchmark_h5(model, dummy_input, runs=150):
    """Đo đạc độ trễ của mô hình gốc Keras .h5"""
    print("[INFO] Dang benchmark mo hinh Keras .h5...")
    # Warm-up runs
    for _ in range(10):
        _ = model(dummy_input, training=False)
        
    latencies = []
    for _ in range(runs):
        start = time.perf_counter()
        _ = model(dummy_input, training=False)
        latencies.append((time.perf_counter() - start) * 1000)  # ms
        
    avg_latency = np.mean(latencies)
    p95_latency = np.percentile(latencies, 95)
    fps = 1000.0 / avg_latency
    return avg_latency, p95_latency, fps

def benchmark_tflite(tflite_model_bytes, dummy_input, runs=150):
    """Đo đạc độ trễ của mô hình nén TFLite"""
    print("[INFO] Dang benchmark mo hinh TFLite Float16...")
    interpreter = tf.lite.Interpreter(model_content=tflite_model_bytes)
    interpreter.allocate_tensors()
    
    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]
    
    # Warm-up runs
    for _ in range(10):
        interpreter.set_tensor(input_details['index'], dummy_input)
        interpreter.invoke()
        _ = interpreter.get_tensor(output_details['index'])
        
    latencies = []
    for _ in range(runs):
        start = time.perf_counter()
        interpreter.set_tensor(input_details['index'], dummy_input)
        interpreter.invoke()
        _ = interpreter.get_tensor(output_details['index'])
        latencies.append((time.perf_counter() - start) * 1000)  # ms
        
    avg_latency = np.mean(latencies)
    p95_latency = np.percentile(latencies, 95)
    fps = 1000.0 / avg_latency
    return avg_latency, p95_latency, fps

def main():
    print("=" * 70)
    print("⚡ MODEL COMPRESSION & SPEED BENCHMARKING (MULTICLASS TFLITE)")
    print("=" * 70)
    
    if not MODEL_PATH.exists():
        print(f"[ERROR] Khong tim thay mo hinh goc tai {MODEL_PATH}")
        return
        
    print("[AI] Dang nap mo hinh Keras .h5...")
    model = tf.keras.models.load_model(str(MODEL_PATH))
    # Warm up Keras 3 symbolic tensors
    _ = model(tf.zeros((1, 224, 224, 3)))
    print("[SUCCESS] Da nap model.")
    
    # --- 1. Chuyển đổi mô hình đa lớp sang TFLite ---
    print("\n[AI] Dang nen mo hinh sang TensorFlow Lite (Float16 PTQ)...")
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.target_spec.supported_types = [tf.float16]
    
    try:
        tflite_model = converter.convert()
        with open(str(TFLITE_PATH), "wb") as f:
            f.write(tflite_model)
        print(f"[SUCCESS] Da nen va luu model TFLite tai: {TFLITE_PATH}")
    except Exception as e:
        print(f"[ERROR] Nen sang TFLite that bai: {e}")
        return
        
    # --- 2. Benchmark so sánh tốc độ ---
    dummy_input = tf.zeros((1, 224, 224, 3), dtype=tf.float32)
    
    # Benchmark H5
    avg_h5, p95_h5, fps_h5 = benchmark_h5(model, dummy_input)
    
    # Benchmark TFLite
    avg_tf, p95_tf, fps_tf = benchmark_tflite(tflite_model, dummy_input)
    
    # Tính toán kích thước file
    h5_size = MODEL_PATH.stat().st_size / (1024 * 1024)      # MB
    tflite_size = TFLITE_PATH.stat().st_size / (1024 * 1024)  # MB
    compression_ratio = h5_size / tflite_size
    
    # --- 3. Báo cáo chi tiết ---
    print("\n" + "=" * 70)
    print("📊 MULTICLASS BENCHMARK COMPARISON REPORT")
    print("=" * 70)
    print(f"{'Metric':<25} | {'Keras .h5 (Baseline)':<20} | {'TFLite FP16 (Optimized)':<22}")
    print("-" * 75)
    print(f"{'File Size (MB)':<25} | {h5_size:16.2f} MB | {tflite_size:18.2f} MB")
    print(f"{'Compression Ratio':<25} | {'1.00x':<20} | {f'{compression_ratio:.2f}x':<22}")
    print(f"{'Average Latency':<25} | {avg_h5:16.2f} ms | {avg_tf:18.2f} ms")
    print(f"{'P95 Tail Latency':<25} | {p95_h5:16.2f} ms | {p95_tf:18.2f} ms")
    print(f"{'Real-time Throughput':<25} | {fps_h5:16.2f} FPS| {fps_tf:18.2f} FPS")
    print("-" * 75)
    print(f"🎯 Speed Improvement: {((avg_h5 - avg_tf) / avg_h5) * 100:.1f}% Reduction in Latency")
    print(f"🎯 Size Improvement: {((h5_size - tflite_size) / h5_size) * 100:.1f}% Reduction in Disk footprint")
    print("=" * 70)
    print("✅ COMPRESSION & PERFORMANCE PROFILING COMPLETE!")
    print("=" * 70)

if __name__ == "__main__":
    main()
