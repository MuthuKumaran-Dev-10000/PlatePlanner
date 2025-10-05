import cv2
import numpy as np
import tensorflow as tf
import datetime
import os
import time

# Load pre-trained MobileNetV2 model (ImageNet)
model = tf.keras.applications.MobileNetV2(weights="imagenet")

# Folder to monitor
WATCH_FOLDER = r"C:\Users\muthu\PlatePlanner\Cam\images"
LOG_FILE = r"C:\Users\muthu\PlatePlanner\fridge_log.txt"

# Preprocess image for MobileNetV2
def preprocess_image(img_path):
    img = cv2.imread(img_path)
    if img is None:
        return None
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img_resized = cv2.resize(img, (224, 224))
    x = tf.keras.applications.mobilenet_v2.preprocess_input(
        np.expand_dims(img_resized, axis=0)
    )
    return x

# Predict food items
def predict_food(img_path):
    x = preprocess_image(img_path)
    if x is None:
        return []
    preds = model.predict(x)
    decoded = tf.keras.applications.mobilenet_v2.decode_predictions(preds, top=3)[0]
    return decoded

# Log results
def log_food_items(img_path, predictions):
    with open(LOG_FILE, "a") as f:
        f.write(f"\n---- {datetime.datetime.now()} ----\n")
        f.write(f"Image: {img_path}\n")
        for (_, label, prob) in predictions:
            f.write(f"{label}: {prob*100:.2f}%\n")

def monitor_folder():
    print(f"Monitoring folder: {WATCH_FOLDER}")
    seen_files = set()

    while True:
        files = set(os.listdir(WATCH_FOLDER))
        new_files = files - seen_files
        for file in new_files:
            if file.lower().endswith((".jpg", ".jpeg", ".png")):
                img_path = os.path.join(WATCH_FOLDER, file)
                print(f"🔍 New file detected: {img_path}")
                preds = predict_food(img_path)
                if preds:
                    print("Detected items:")
                    for (_, label, prob) in preds:
                        print(f"  {label} ({prob*100:.2f}%)")
                    log_food_items(img_path, preds)
                    print(f"Logged results to {LOG_FILE}")
        seen_files = files
        time.sleep(3) 

if __name__ == "__main__":
    monitor_folder()
