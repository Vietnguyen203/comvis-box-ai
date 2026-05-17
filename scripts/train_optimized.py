"""
scripts/train_optimized.py — ADVANCED AI MODEL OPTIMIZATION
Two-phase transfer learning with:
  1. Label Smoothing (0.1) in BinaryCrossentropy loss to prevent overconfidence.
  2. Cosine Decay Learning Rate Scheduler for smooth step-based convergence.
  3. Saves optimized model as box_defect_model_optimized.h5 for Ablation Studies.
"""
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

# --- CONFIGURATION ---
BASE_DIR   = Path(__file__).parent.parent
SPLIT_DIR  = BASE_DIR / "data/split"
MODEL_DIR  = BASE_DIR / "models"
REPORT_DIR = BASE_DIR.parent / "report/screenshots"

IMG_SIZE   = (224, 224)
BATCH_SIZE = 32

# --- OPTIMIZED HYPERPARAMETERS ---
P1_EPOCHS = 15
P1_LR     = 1e-3

P2_EPOCHS      = 10
P2_LR          = 1e-5
P2_UNFREEZE_N  = 30

def build_model(input_shape=(224, 224, 3)):
    """Build model with MobileNetV2 as frozen base."""
    base = MobileNetV2(input_shape=input_shape, include_top=False, weights='imagenet')
    base.trainable = False

    # Enhanced classifier head with slightly refined dropout structure
    model = models.Sequential([
        base,
        layers.GlobalAveragePooling2D(),
        layers.Dense(128, activation='relu'),
        layers.Dropout(0.3),
        layers.Dense(1, activation='sigmoid')
    ])
    return model, base

def get_callbacks(model_path: Path, phase: int):
    # For optimized training, we rely on CosineDecay scheduler instead of ReduceLROnPlateau.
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
    """Create augmented train generator and clean val generator."""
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
        batch_size=BATCH_SIZE, class_mode='binary',
        shuffle=True, seed=42
    )
    val_gen = val_datagen.flow_from_directory(
        SPLIT_DIR / "val", target_size=IMG_SIZE,
        batch_size=BATCH_SIZE, class_mode='binary',
        shuffle=False, seed=42
    )
    return train_gen, val_gen

def compute_class_weights(generator):
    """Compute inverse-frequency class weights."""
    n = generator.n
    classes = generator.classes
    n_fail = sum(classes == generator.class_indices.get('FAIL', 0))
    n_ok   = n - n_fail
    w_fail = n / (2 * n_fail) if n_fail else 1.0
    w_ok   = n / (2 * n_ok)   if n_ok   else 1.0
    cw = {
        generator.class_indices.get('FAIL', 0): w_fail,
        generator.class_indices.get('OK',   1): w_ok
    }
    print(f"⚖️  Class weights: {cw}")
    return cw

def plot_history(histories, class_names, val_gen, model):
    """Generate training curves and confusion matrix for the optimized run."""
    all_acc   = sum([h.history['accuracy']     for h in histories], [])
    all_vacc  = sum([h.history['val_accuracy']  for h in histories], [])
    all_loss  = sum([h.history['loss']           for h in histories], [])
    all_vloss = sum([h.history['val_loss']       for h in histories], [])
    p1_end    = len(histories[0].history['accuracy'])

    # Accuracy / Loss plots
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    for ax, vals, vvals, title in [
        (axes[0], all_acc,  all_vacc,  'Accuracy (Optimized)'),
        (axes[1], all_loss, all_vloss, 'Loss (Optimized)'),
    ]:
        ax.plot(vals, label='Train')
        ax.plot(vvals, label='Validation')
        ax.axvline(x=p1_end-1, color='gray', linestyle='--', label='Fine-tuning start')
        ax.set_title(title); ax.legend(); ax.grid(True)

    plt.tight_layout()
    out = REPORT_DIR / "ch4_accuracy_loss_curve_optimized.png"
    plt.savefig(out, dpi=150)
    print(f"✅ Optimized Training curves saved: {out}")

    # Confusion Matrix
    val_gen.reset()
    preds  = model.predict(val_gen, verbose=1)
    y_pred = (preds > 0.5).astype(int).flatten()
    y_true = val_gen.classes

    print("\n--- 📊 CLASSIFICATION REPORT (Optimized Val Set) ---")
    print(classification_report(y_true, y_pred, target_names=class_names))

    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(8, 6))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Oranges', # Orange theme for the optimized model run
                xticklabels=class_names, yticklabels=class_names)
    plt.xlabel('Predicted'); plt.ylabel('Actual')
    plt.title('Confusion Matrix — Validation Set (Optimized)')
    plt.tight_layout()
    out2 = REPORT_DIR / "ch4_confusion_matrix_optimized.png"
    plt.savefig(out2, dpi=150)
    print(f"✅ Optimized Confusion Matrix saved: {out2}")

def train():
    MODEL_DIR.mkdir(exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    train_gen, val_gen = make_generators()
    class_names = list(train_gen.class_indices.keys())
    print(f"📋 Classes: {train_gen.class_indices}")
    class_weight = compute_class_weights(train_gen)
    
    steps_per_epoch = len(train_gen)

    # ==============================
    # PHASE 1: Feature Extraction
    # ==============================
    print("\n" + "="*60)
    print("🚀 PHASE 1 — Feature Extraction with Cosine Decay LR Scheduler")
    print("="*60)
    
    # 1. Cosine Decay Schedule for Phase 1
    p1_lr_schedule = tf.keras.optimizers.schedules.CosineDecay(
        initial_learning_rate=P1_LR,
        decay_steps=P1_EPOCHS * steps_per_epoch
    )
    
    model, base = build_model()
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=p1_lr_schedule),
        # 2. BinaryCrossentropy with Label Smoothing
        loss=tf.keras.losses.BinaryCrossentropy(label_smoothing=0.1),
        metrics=['accuracy',
                 tf.keras.metrics.Precision(name='precision'),
                 tf.keras.metrics.Recall(name='recall')]
    )
    model.summary()

    p1_history = model.fit(
        train_gen, epochs=P1_EPOCHS,
        validation_data=val_gen,
        class_weight=class_weight,
        callbacks=get_callbacks(MODEL_DIR / "phase1_best_optimized.keras", phase=1)
    )

    # ==============================
    # PHASE 2: Fine-tuning
    # ==============================
    print("\n" + "="*60)
    print(f"🚀 PHASE 2 — Fine-tuning (unfreezing last {P2_UNFREEZE_N} layers)")
    print("="*60)
    base.trainable = True
    for layer in base.layers[:-P2_UNFREEZE_N]:
        layer.trainable = False

    trainable_count = sum(1 for l in model.layers if l.trainable)
    print(f"  Trainable layers: {trainable_count}")

    # 3. Cosine Decay Schedule for Phase 2 (Unfrozen)
    p2_lr_schedule = tf.keras.optimizers.schedules.CosineDecay(
        initial_learning_rate=P2_LR,
        decay_steps=P2_EPOCHS * steps_per_epoch
    )

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=p2_lr_schedule),
        loss=tf.keras.losses.BinaryCrossentropy(label_smoothing=0.1),
        metrics=['accuracy',
                 tf.keras.metrics.Precision(name='precision'),
                 tf.keras.metrics.Recall(name='recall')]
    )

    p2_history = model.fit(
        train_gen, epochs=P2_EPOCHS,
        validation_data=val_gen,
        class_weight=class_weight,
        callbacks=get_callbacks(MODEL_DIR / "phase2_best_optimized.keras", phase=2)
    )

    # ==============================
    # SAVE & VISUALIZE OPTIMIZED RUN
    # ==============================
    model.save(MODEL_DIR / "box_defect_model_optimized.h5")
    print(f"\n✅ Optimized model saved: {MODEL_DIR / 'box_defect_model_optimized.h5'}")

    plot_history([p1_history, p2_history], class_names, val_gen, model)

    best_p1 = max(p1_history.history['val_accuracy'])
    best_p2 = max(p2_history.history['val_accuracy'])
    print(f"\n{'='*60}")
    print(f"🎉 OPTIMIZED TRAINING COMPLETE")
    print(f"  Phase 1 best val_accuracy : {best_p1*100:.2f}%")
    print(f"  Phase 2 best val_accuracy : {best_p2*100:.2f}%")
    print(f"{'='*60}")

if __name__ == "__main__":
    train()
