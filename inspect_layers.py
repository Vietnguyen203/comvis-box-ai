import tensorflow as tf

MODEL_PATH = "models/box_defect_model_final.h5"
model = tf.keras.models.load_model(MODEL_PATH)
print("Main model layers:")
for idx, l in enumerate(model.layers):
    print(f"Layer {idx}: {l.name}, Type: {type(l)}")

base_model = model.layers[0]
print("\nBase model layers:")
for l in list(reversed(base_model.layers))[:15]:
    try:
        shape = l.output_shape
    except Exception as e:
        shape = f"ERROR: {str(e)}"
    try:
        tensor_shape = l.output.shape
    except Exception as e:
        tensor_shape = f"ERROR: {str(e)}"
    print(f"Name: {l.name}, Type: {type(l).__name__}, output_shape: {shape}, output.shape: {tensor_shape}")
