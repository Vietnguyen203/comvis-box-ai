"""
scripts/train_model.py — STEP 4 of ML Pipeline (v3 — Full Standard)
Two-phase transfer learning:
  Phase 1: Feature Extraction (base model frozen)
  Phase 2: Fine-tuning (unfreeze last 30 layers of MobileNetV2)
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
SPLIT_DIR  = BASE_DIR / "data/split"    # Use proper 3-way split
MODEL_DIR  = BASE_DIR / "models"
REPORT_DIR = BASE_DIR.parent / "report/screenshots"

IMG_SIZE   = (224, 224)
BATCH_SIZE = 32

# --- PHASE 1 HYPERPARAMETERS ---
P1_EPOCHS = 15
P1_LR     = 1e-3

# --- PHASE 2 HYPERPARAMETERS ---
P2_EPOCHS      = 10
P2_LR          = 1e-5        # MUST be 100x smaller than P1
P2_UNFREEZE_N  = 30          # Unfreeze last N layers of MobileNetV2

def build_model(input_shape=(224, 224, 3)):
    """Build model with MobileNetV2 as frozen base."""
    base = MobileNetV2(input_shape=input_shape, include_top=False, weights='imagenet')
    base.trainable = False

    model = models.Sequential([
        base,
        layers.GlobalAveragePooling2D(),
        layers.Dense(128, activation='relu'),
        layers.Dropout(0.3),
        layers.Dense(1, activation='sigmoid')
    ])
    return model, base

def get_callbacks(model_path: Path, phase: int):
    return [
        tf.keras.callbacks.EarlyStopping(
            monitor='val_loss', patience=4 if phase == 1 else 3,
            restore_best_weights=True, verbose=1
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor='val_loss', factor=0.5, patience=2,
            min_lr=1e-7, verbose=1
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
        # NO augmentation on validation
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
    """Generate all training plots."""
    all_acc   = sum([h.history['accuracy']     for h in histories], [])
    all_vacc  = sum([h.history['val_accuracy']  for h in histories], [])
    all_loss  = sum([h.history['loss']           for h in histories], [])
    all_vloss = sum([h.history['val_loss']       for h in histories], [])
    p1_end    = len(histories[0].history['accuracy'])

    # Accuracy / Loss / Phase marker
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    for ax, vals, vvals, title in [
        (axes[0], all_acc,  all_vacc,  'Accuracy'),
        (axes[1], all_loss, all_vloss, 'Loss'),
    ]:
        ax.plot(vals, label='Train')
        ax.plot(vvals, label='Validation')
        ax.axvline(x=p1_end-1, color='gray', linestyle='--', label='Fine-tuning start')
        ax.set_title(title); ax.legend(); ax.grid(True)

    plt.tight_layout()
    out = REPORT_DIR / "ch4_accuracy_loss_curve.png"
    plt.savefig(out, dpi=150)
    print(f"✅ Training curves saved: {out}")

    # Confusion Matrix
    val_gen.reset()
    preds  = model.predict(val_gen, verbose=1)
    y_pred = (preds > 0.5).astype(int).flatten()
    y_true = val_gen.classes

    print("\n--- 📊 CLASSIFICATION REPORT (Val Set) ---")
    print(classification_report(y_true, y_pred, target_names=class_names))

    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(8, 6))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=class_names, yticklabels=class_names)
    plt.xlabel('Predicted'); plt.ylabel('Actual')
    plt.title('Confusion Matrix — Validation Set')
    plt.tight_layout()
    out2 = REPORT_DIR / "ch4_confusion_matrix.png"
    plt.savefig(out2, dpi=150)
    print(f"✅ Confusion Matrix saved: {out2}")

def train():
    MODEL_DIR.mkdir(exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    train_gen, val_gen = make_generators()
    class_names = list(train_gen.class_indices.keys())
    print(f"📋 Classes: {train_gen.class_indices}")
    class_weight = compute_class_weights(train_gen)

    # ==============================
    # PHASE 1: Feature Extraction
    # ==============================
    print("\n" + "="*55)
    print("  PHASE 1 — Feature Extraction (base frozen)")
    print("="*55)
    model, base = build_model()
    model.compile(
        optimizer=tf.keras.optimizers.Adam(P1_LR),
        loss='binary_crossentropy',
        metrics=['accuracy',
                 tf.keras.metrics.Precision(name='precision'),
                 tf.keras.metrics.Recall(name='recall')]
    )
    model.summary()

    p1_history = model.fit(
        train_gen, epochs=P1_EPOCHS,
        validation_data=val_gen,
        class_weight=class_weight,
        callbacks=get_callbacks(MODEL_DIR / "phase1_best.keras", phase=1)
    )

    # ==============================
    # PHASE 2: Fine-tuning
    # ==============================
    print("\n" + "="*55)
    print(f"  PHASE 2 — Fine-tuning (unfreeze last {P2_UNFREEZE_N} layers)")
    print("="*55)
    base.trainable = True
    for layer in base.layers[:-P2_UNFREEZE_N]:
        layer.trainable = False

    trainable_count = sum(1 for l in model.layers if l.trainable)
    print(f"  Trainable layers: {trainable_count}")

    model.compile(
        optimizer=tf.keras.optimizers.Adam(P2_LR),  # MUST use very small LR
        loss='binary_crossentropy',
        metrics=['accuracy',
                 tf.keras.metrics.Precision(name='precision'),
                 tf.keras.metrics.Recall(name='recall')]
    )

    p2_history = model.fit(
        train_gen, epochs=P2_EPOCHS,
        validation_data=val_gen,
        class_weight=class_weight,
        callbacks=get_callbacks(MODEL_DIR / "phase2_best.keras", phase=2)
    )

    # ==============================
    # SAVE & VISUALIZE
    # ==============================
    model.save(MODEL_DIR / "box_defect_model_final.h5")
    print(f"\n✅ Final model saved: {MODEL_DIR / 'box_defect_model_final.h5'}")

    plot_history([p1_history, p2_history], class_names, val_gen, model)

    best_p1 = max(p1_history.history['val_accuracy'])
    best_p2 = max(p2_history.history['val_accuracy'])
    print(f"\n{'='*55}")
    print(f"  TRAINING COMPLETE")
    print(f"  Phase 1 best val_accuracy : {best_p1*100:.2f}%")
    print(f"  Phase 2 best val_accuracy : {best_p2*100:.2f}%")
    print(f"{'='*55}")

if __name__ == "__main__":
    train()
