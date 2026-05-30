"""
scripts/train_multiclass.py — HUẤN LUYỆN MÔ HÌNH ĐA LỚP NÂNG CAO (4 LỚP)
Áp dụng Transfer Learning + Fine-tuning trên MobileNetV2 để phân loại:
  [OK, Crushed, Torn, Dirty]
Tích hợp tối ưu hóa công nghiệp:
  1. Label Smoothing (0.1) trong CategoricalCrossentropy
  2. Cosine Decay Learning Rate Scheduler
  3. Tự động tính Class Weights cân bằng mẫu
  4. Lưu mô hình gốc models/box_defect_model_multiclass.h5
"""
import os
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models
from tensorflow.keras.applications.mobilenet_v2 import MobileNetV2, preprocess_input
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from sklearn.metrics import confusion_matrix, classification_report
import seaborn as sns
from pathlib import Path

# Khắc phục lỗi Windows console encoding
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# --- CONFIGURATION ---
BASE_DIR = Path(__file__).resolve().parent.parent
SPLIT_DIR = BASE_DIR / "data/split_multiclass"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "report/screenshots/multiclass"

IMG_SIZE = (224, 224)
BATCH_SIZE = 32

# --- SIÊU THAM SỐ HUẤN LUYỆN (HYPERPARAMETERS) ---
P1_EPOCHS = 15          # Giai đoạn 1: Feature Extraction
P1_LR = 1e-3

P2_EPOCHS = 10          # Giai đoạn 2: Fine-tuning
P2_LR = 1e-5
P2_UNFREEZE_N = 30      # Mở khóa 30 layers cuối của MobileNetV2

def build_multiclass_model(input_shape=(224, 224, 3), num_classes=4):
    """Xây dựng mô hình đa lớp sử dụng MobileNetV2 làm Backbone"""
    base = MobileNetV2(input_shape=input_shape, include_top=False, weights='imagenet')
    base.trainable = False  # Đóng băng toàn bộ backbone ở Phase 1

    # Khung đầu phân loại đa lớp Softmax
    model = models.Sequential([
        base,
        layers.GlobalAveragePooling2D(),
        layers.Dense(128, activation='relu'),
        layers.Dropout(0.3),
        layers.Dense(num_classes, activation='softmax') # Đầu ra phân phối Softmax
    ])
    return model, base

def get_callbacks(model_path: Path, phase: int):
    return [
        tf.keras.callbacks.EarlyStopping(
            monitor='val_loss', patience=4 if phase == 1 else 3,
            restore_best_weights=True, verbose=1
        ),
        tf.keras.callbacks.ModelCheckpoint(
            str(model_path),
            monitor='val_accuracy', save_best_only=True, verbose=1
        )
    ]

def make_generators():
    """Tạo bộ Augmentation sinh mẫu Train và Val sạch cho đa lớp"""
    train_datagen = ImageDataGenerator(
        preprocessing_function=preprocess_input,
        rotation_range=20,
        width_shift_range=0.15,
        height_shift_range=0.15,
        horizontal_flip=True,
        zoom_range=0.15,
        brightness_range=[0.75, 1.25],
        fill_mode='nearest',
    )
    val_datagen = ImageDataGenerator(
        preprocessing_function=preprocess_input
    )
    
    train_gen = train_datagen.flow_from_directory(
        SPLIT_DIR / "train", target_size=IMG_SIZE,
        batch_size=BATCH_SIZE, class_mode='categorical', # Đa lớp sử dụng categorical
        shuffle=True, seed=42
    )
    val_gen = val_datagen.flow_from_directory(
        SPLIT_DIR / "val", target_size=IMG_SIZE,
        batch_size=BATCH_SIZE, class_mode='categorical',
        shuffle=False, seed=42
    )
    return train_gen, val_gen

def compute_class_weights(generator):
    """Tính toán trọng số nghịch đảo (Class Weights) cân bằng tỷ lệ mẫu chênh lệch"""
    n_samples = generator.n
    n_classes = len(generator.class_indices)
    classes = generator.classes
    
    class_counts = np.bincount(classes)
    class_weights = {}
    
    print("[STATS] Phan bo so luong mau trong tap Train:")
    for cls_name, idx in generator.class_indices.items():
        cnt = class_counts[idx]
        # Tính trọng số nghịch đảo: n_samples / (n_classes * class_count)
        w = n_samples / (n_classes * cnt) if cnt > 0 else 1.0
        class_weights[idx] = w
        print(f"   - {cls_name:<10}: {cnt:>4} anh | Trong so weight: {w:.4f}")
        
    return class_weights

def plot_training_curves(histories, class_names, val_gen, model):
    """Vẽ và lưu đồ thị chất lượng huấn luyện cùng ma trận nhầm lẫn 4x4"""
    all_acc = sum([h.history['accuracy'] for h in histories], [])
    all_vacc = sum([h.history['val_accuracy'] for h in histories], [])
    all_loss = sum([h.history['loss'] for h in histories], [])
    all_vloss = sum([h.history['val_loss'] for h in histories], [])
    p1_end = len(histories[0].history['accuracy'])

    # 1. Đồ thị Accuracy / Loss
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    for ax, vals, vvals, title in [
        (axes[0], all_acc, all_vacc, 'Multiclass Accuracy'),
        (axes[1], all_loss, all_vloss, 'Multiclass Loss'),
    ]:
        ax.plot(vals, label='Train')
        ax.plot(vvals, label='Validation')
        ax.axvline(x=p1_end-1, color='gray', linestyle='--', label='Fine-tuning start')
        ax.set_title(title)
        ax.legend()
        ax.grid(True)

    plt.tight_layout()
    curve_out = REPORT_DIR / "multiclass_training_curves.png"
    plt.savefig(curve_out, dpi=150)
    print(f"[GRID] Do thi hieu nang train da luu: {curve_out.relative_to(BASE_DIR)}")

    # 2. Ma trận nhầm lẫn Confusion Matrix 4x4
    val_gen.reset()
    preds = model.predict(val_gen, verbose=1)
    y_pred = np.argmax(preds, axis=1)
    y_true = val_gen.classes

    print("\n[STATS] --- CLASSIFICATION REPORT (Validation Set) ---")
    print(classification_report(y_true, y_pred, target_names=class_names))

    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(8, 6))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=class_names, yticklabels=class_names)
    plt.xlabel('Predicted')
    plt.ylabel('Actual')
    plt.title('Confusion Matrix — Multiclass Validation')
    plt.tight_layout()
    
    cm_out = REPORT_DIR / "multiclass_confusion_matrix.png"
    plt.savefig(cm_out, dpi=150)
    print(f"[GRID] Ma tran nham lan Confusion Matrix da luu: {cm_out.relative_to(BASE_DIR)}")

def train_multiclass():
    MODEL_DIR.mkdir(exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    train_gen, val_gen = make_generators()
    class_names = list(train_gen.class_indices.keys())
    num_classes = len(class_names)
    
    class_weights = compute_class_weights(train_gen)
    steps_per_epoch = len(train_gen)

    # ==========================================
    # PHASE 1: Feature Extraction (Frozen Base)
    # ==========================================
    print("\n" + "=" * 60)
    print("🚀 PHASE 1 — Feature Extraction (Frozen MobileNetV2)")
    print("=" * 60)

    # Thiết lập bộ chia Learning Rate Cosine Decay cho Phase 1
    p1_lr_schedule = tf.keras.optimizers.schedules.CosineDecay(
        initial_learning_rate=P1_LR,
        decay_steps=P1_EPOCHS * steps_per_epoch
    )

    model, base = build_multiclass_model(num_classes=num_classes)
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=p1_lr_schedule),
        # Categorical Cross-Entropy tích hợp Label Smoothing để tăng tính tổng quát hóa
        loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.1),
        metrics=['accuracy']
    )
    model.summary()

    p1_history = model.fit(
        train_gen, epochs=P1_EPOCHS,
        validation_data=val_gen,
        class_weight=class_weights,
        callbacks=get_callbacks(MODEL_DIR / "phase1_best_multiclass.keras", phase=1)
    )

    # ==========================================
    # PHASE 2: Fine-tuning (Unfreeze 30 Layers)
    # ==========================================
    print("\n" + "=" * 60)
    print(f"🚀 PHASE 2 — Fine-tuning (Mở khóa {P2_UNFREEZE_N} lớp cuối)")
    print("=" * 60)
    base.trainable = True
    for layer in base.layers[:-P2_UNFREEZE_N]:
        layer.trainable = False

    trainable_count = sum(1 for l in model.layers if l.trainable)
    print(f"   So layer trainable trong model: {trainable_count}")

    # Cosine Decay Learning Rate cho Phase 2 (Với LR thấp hơn để tinh chỉnh)
    p2_lr_schedule = tf.keras.optimizers.schedules.CosineDecay(
        initial_learning_rate=P2_LR,
        decay_steps=P2_EPOCHS * steps_per_epoch
    )

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=p2_lr_schedule),
        loss=tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.1),
        metrics=['accuracy']
    )

    p2_history = model.fit(
        train_gen, epochs=P2_EPOCHS,
        validation_data=val_gen,
        class_weight=class_weights,
        callbacks=get_callbacks(MODEL_DIR / "phase2_best_multiclass.keras", phase=2)
    )

    # ==========================================
    # LƯU TRỮ VÀ THỐNG KÊ KẾT QUẢ CUỐI CÙNG
    # ==========================================
    final_model_path = MODEL_DIR / "box_defect_model_multiclass.h5"
    model.save(str(final_model_path))
    print(f"\n[SUCCESS] Da luu mo hinh da lop cuoi cung: {final_model_path.relative_to(BASE_DIR)}")

    plot_training_curves([p1_history, p2_history], class_names, val_gen, model)

    best_p1_acc = max(p1_history.history['val_accuracy'])
    best_p2_acc = max(p2_history.history['val_accuracy'])
    print(f"\n{'=' * 60}")
    print("🎉 QUÁ TRÌNH HUẤN LUYỆN ĐA LỚP HOÀN TẤT")
    print(f"   Phase 1 Best Val Accuracy: {best_p1_acc*100:.2f}%")
    print(f"   Phase 2 Best Val Accuracy: {best_p2_acc*100:.2f}%")
    print("=" * 60)
    print("👉 Hãy mở terminal và chạy lệnh sau để nén mô hình sang TFLite:")
    print("   python scripts/compress_multiclass.py")

if __name__ == "__main__":
    train_multiclass()
