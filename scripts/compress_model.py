"""
scripts/compress_model.py
-------------------------
Model Compression and Production Benchmarking Pipeline.
Tasks:
  1. Converts the loaded box defect .h5 model into a lightweight, high-performance TFLite Float16 model.
  2. Benchmarks inference performance on CPU to compute average latency, P95 tail latency, and Throughput (FPS).
  3. Saves the optimized model to models/box_defect_model_fp16.tflite.
"""

import time
import numpy as np
import tensorflow as tf
from pathlib import Path

# --- Path Configuration ---
ROOT_DIR   = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT_DIR / "models" / "box_defect_model_optimized.h5"
TFLITE_PATH = ROOT_DIR / "models" / "box_defect_model_optimized_fp16.tflite"

TFLITE_PATH.parent.mkdir(parents=True, exist_ok=True)

def benchmark_h5(model, dummy_input, runs=150):
    """Benchmarks the standard Keras .h5 model."""
    print("📈 Benchmarking standard Keras H5 model...")
    # Warm-up runs
    for _ in range(10):
        _ = model(dummy_input, training=False)
        
    latencies = []
    for _ in range(runs):
        start = time.perf_counter()
        _ = model(dummy_input, training=False)
        latencies.append((time.perf_counter() - start) * 1000)  # to ms
        
    avg_latency = np.mean(latencies)
    p95_latency = np.percentile(latencies, 95)
    fps = 1000.0 / avg_latency
    return avg_latency, p95_latency, fps

def benchmark_tflite(tflite_model_bytes, dummy_input, runs=150):
    """Benchmarks the optimized TFLite model using the interpreter."""
    print("⚡ Benchmarking optimized TFLite Float16 model...")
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
        latencies.append((time.perf_counter() - start) * 1000)  # to ms
        
    avg_latency = np.mean(latencies)
    p95_latency = np.percentile(latencies, 95)
    fps = 1000.0 / avg_latency
    return avg_latency, p95_latency, fps

def main():
    print("=" * 70)
    print("⚡ INITIATING MODEL COMPRESSION & SPEED BENCHMARKING (TFLITE)")
    print("=" * 70)
    
    if not MODEL_PATH.exists():
        print(f"❌ Error: Source .h5 model not found at {MODEL_PATH}")
        return
        
    print("🧠 Loading standard .h5 model...")
    model = tf.keras.models.load_model(str(MODEL_PATH))
    # Warm up Keras 3 symbolic tensors
    _ = model(tf.zeros((1, 224, 224, 3)))
    print("✅ Model loaded successfully.")
    
    # --- 1. Perform TFLite Conversion ---
    print("\n📦 Converting to TensorFlow Lite (Float16 Post-Training Quantization)...")
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.target_spec.supported_types = [tf.float16]
    
    try:
        tflite_model = converter.convert()
        with open(str(TFLITE_PATH), "wb") as f:
            f.write(tflite_model)
        print(f"✅ TFLite Float16 model successfully saved to: {TFLITE_PATH}")
    except Exception as e:
        print(f"❌ Error converting to TFLite: {str(e)}")
        return
        
    # --- 2. Load and Benchmark both formats ---
    dummy_input = tf.zeros((1, 224, 224, 3), dtype=tf.float32)
    
    # Benchmark H5
    avg_h5, p95_h5, fps_h5 = benchmark_h5(model, dummy_input)
    
    # Benchmark TFLite
    avg_tf, p95_tf, fps_tf = benchmark_tflite(tflite_model, dummy_input)
    
    # Get File Sizes
    h5_size = MODEL_PATH.stat().st_size / (1024 * 1024)      # MB
    tflite_size = TFLITE_PATH.stat().st_size / (1024 * 1024)  # MB
    compression_ratio = h5_size / tflite_size
    
    # --- 3. Output Beautiful Comparison Table ---
    print("\n" + "=" * 70)
    print("📊 BENCHMARK COMPARISON REPORT (INTEL/AMD CPU HOST)")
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
