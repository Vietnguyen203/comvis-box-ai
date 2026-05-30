"""
scripts/auto_cluster.py — TỰ ĐỘNG PHÂN CỤM DỮ LIỆU ĐA LỚP BẰNG AI
Sử dụng chính mô hình MobileNetV2 nhị phân đã train làm Feature Extractor (1280-dim),
sau đó áp dụng K-Means Clustering để gom 2.300+ ảnh FAIL thành 3 nhóm lớn.
"""
import os
import sys
import shutil
import argparse
import random
from pathlib import Path
import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input
import cv2
from sklearn.cluster import KMeans
from tqdm import tqdm

# Khắc phục lỗi encoding tiếng Việt và Emoji trên Windows Terminal
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# --- CONFIGURATION ---
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models/box_defect_model_optimized.h5"
RAW_FAIL_DIR = BASE_DIR / "data/raw/FAIL"
CLUSTER_OUT_DIR = BASE_DIR / "data/raw_multiclass_clusters"
FINAL_OUT_DIR = BASE_DIR / "data/raw_multiclass"

def load_feature_extractor():
    """Load model nhị phân gốc và biến đổi thành bộ trích xuất đặc trưng"""
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"[ERROR] Khong tim thay mo hinh {MODEL_PATH}! Vui long huan luyen model truoc.")
    
    print("[AI] Dang nap mo hinh AI...")
    model = load_model(str(MODEL_PATH))
    
    # Tránh lỗi AttributeError trên Keras 3 bằng cách xây dựng một Sequential model mới 
    # chứa MobileNetV2 base (layer 0) và GlobalAveragePooling2D. 
    # Keras sẽ tự động build model khi ta truyền batch dữ liệu vào predict().
    feature_extractor = tf.keras.Sequential([
        model.layers[0],
        tf.keras.layers.GlobalAveragePooling2D()
    ])
    
    print("[SUCCESS] Da khoi tao Feature Extractor thanh cong!")
    return feature_extractor

def extract_features(extractor, image_paths):
    """Trích xuất vector đặc trưng 1280 chiều cho toàn bộ ảnh"""
    print(f"\n[INFO] Dang trich xuat dac trung cho {len(image_paths)} anh loi...")
    features = []
    
    for img_path in tqdm(image_paths, desc="Extracting features"):
        try:
            # Đọc ảnh màu
            img = cv2.imread(str(img_path))
            if img is None:
                continue
            
            # Tiền xử lý chuẩn MobileNetV2
            resized = cv2.resize(img, (224, 224))
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            batch = np.expand_dims(rgb.astype(np.float32), axis=0)
            batch = preprocess_input(batch)
            
            # Dự đoán vector đặc trưng
            feat = extractor.predict(batch, verbose=0)[0]
            features.append(feat)
        except Exception as e:
            print(f"[WARNING] Loi xu ly anh {img_path.name}: {e}")
            features.append(np.zeros((1280,))) # Fallback vector không
            
    return np.array(features)

def create_sample_grid(cluster_images, cluster_id):
    """Tạo ảnh lưới 4x4 chứa 16 mẫu đại diện để người dùng dễ nhìn nhận"""
    sample_size = min(16, len(cluster_images))
    if sample_size == 0:
        return
    
    samples = random.sample(cluster_images, sample_size)
    thumbnails = []
    
    for img_path in samples:
        img = cv2.imread(str(img_path))
        if img is not None:
            thumb = cv2.resize(img, (150, 150))
            # Viết tên file nhỏ lên ảnh để đối chiếu
            cv2.putText(thumb, img_path.name[:12], (5, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
            thumbnails.append(thumb)
            
    # Điền thêm ảnh đen nếu thiếu
    while len(thumbnails) < 16:
        thumbnails.append(np.zeros((150, 150, 3), dtype=np.uint8))
        
    # Tạo lưới 4x4
    rows = []
    for i in range(4):
        row = np.hstack(thumbnails[i*4 : (i+1)*4])
        rows.append(row)
    grid = np.vstack(rows)
    
    # Lưu ảnh lưới minh họa
    report_dir = BASE_DIR / "report/screenshots/clusters"
    report_dir.mkdir(parents=True, exist_ok=True)
    grid_path = report_dir / f"cluster_{cluster_id}_samples.png"
    cv2.imwrite(str(grid_path), grid)
    print(f"[GRID] Da xuat anh mau luoi 4x4 cho Cum {cluster_id} tai: {grid_path.relative_to(BASE_DIR)}")

def run_clustering():
    """Bắt đầu chạy luồng trích xuất và phân cụm tự động"""
    valid_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    image_paths = sorted([p for p in RAW_FAIL_DIR.iterdir() if p.suffix.lower() in valid_exts])
    
    if not image_paths:
        print(f"[ERROR] Khong tim thay anh loi trong {RAW_FAIL_DIR}!")
        return
        
    extractor = load_feature_extractor()
    features = extract_features(extractor, image_paths)
    
    print("\n[K-Means] Dang chay thuat toan phan cum K-Means (3 cum)...")
    kmeans = KMeans(n_clusters=3, random_state=42, n_init="auto")
    labels = kmeans.fit_predict(features)
    
    # Tạo cấu trúc thư mục phân cụm tạm thời
    for i in range(3):
        (CLUSTER_OUT_DIR / f"cluster_{i}").mkdir(parents=True, exist_ok=True)
        
    # Sao chép/Di chuyển ảnh vào các thư mục cụm tương ứng
    print("\n[FOLDER] Dang phan phoi anh loi vao cac thu muc cum...")
    cluster_mapping = {0: [], 1: [], 2: []}
    for img_path, label in zip(image_paths, labels):
        dest_path = CLUSTER_OUT_DIR / f"cluster_{label}" / img_path.name
        shutil.copy2(str(img_path), str(dest_path))
        cluster_mapping[label].append(dest_path)
        
    print("\n[STATS] Ket qua phan cum tu dong:")
    for i in range(3):
        count = len(cluster_mapping[i])
        pct = (count / len(image_paths)) * 100
        print(f"   - Cum {i} (cluster_{i}): {count} anh ({pct:.2f}%)")
        create_sample_grid(cluster_mapping[i], i)
        
    print("\n[DONE] PHAN CUM TU DONG HOAN THANH!")
    print(f"[FOLDER] Anh phan cum da luu tam tai: {CLUSTER_OUT_DIR.relative_to(BASE_DIR)}")
    print("[NEXT] BUOC TIEP THEO:")
    print("   1. Mo xem cac anh luoi mau 4x4 trong thu muc `report/screenshots/clusters/` de xac dinh:")
    print("      - Cum nao la Mop meo (Crushed)?")
    print("      - Cum nao la Rach/Thung (Torn)?")
    print("      - Cum nao la Ban (Dirty)?")
    print("   2. Chay lenh sau de tu dong gan va dua anh vao cau hinh chinh thuc:")
    print("      Vi du: python scripts/auto_cluster.py --apply \"0=Torn,1=Crushed,2=Dirty\"")

def apply_mapping(mapping_str):
    """Áp dụng đổi tên cụm thành nhãn lỗi chính thức và chuyển vào raw_multiclass"""
    try:
        # Ví dụ: "0=Torn,1=Crushed,2=Dirty"
        pairs = mapping_str.strip().split(",")
        mapping = {}
        for pair in pairs:
            k, v = pair.split("=")
            mapping[int(k)] = v.strip()
    except Exception:
        print("[ERROR] Dinh dang chuoi map khong hop le. Vui long nhap dung dang: \"0=Torn,1=Crushed,2=Dirty\"")
        return
        
    print(f"\n[SYNC] Bat dau ap dung gan nhan chinh thuc: {mapping}")
    
    for cluster_id, label in mapping.items():
        src_folder = CLUSTER_OUT_DIR / f"cluster_{cluster_id}"
        dst_folder = FINAL_OUT_DIR / label
        
        if not src_folder.exists():
            print(f"[WARNING] Thu muc Cum {cluster_id} khong ton tai hoac da duoc xu ly!")
            continue
            
        dst_folder.mkdir(parents=True, exist_ok=True)
        images = list(src_folder.glob("*.*"))
        
        print(f"   [FOLDER] Dang di chuyen {len(images)} anh tu Cum {cluster_id} sang {label}...")
        for img_path in images:
            shutil.move(str(img_path), str(dst_folder / img_path.name))
            
        # Xóa thư mục cụm rỗng
        try:
            shutil.rmtree(src_folder)
        except Exception:
            pass
            
    # Tự động dọn dẹp thư mục cụm gốc nếu rỗng hoàn toàn
    try:
        if CLUSTER_OUT_DIR.exists() and not any(CLUSTER_OUT_DIR.iterdir()):
            shutil.rmtree(CLUSTER_OUT_DIR)
    except Exception:
        pass
        
    print("\n[CONGRATS] DA DONG BO DATASET DA LOP THANH CONG!")
    print(f"[FOLDER] Thu muc chua du lieu da lop chinh thuc: {FINAL_OUT_DIR.relative_to(BASE_DIR)}")

def main():
    parser = argparse.ArgumentParser(description="AI Auto-Clustering Helper for Comvis Box.")
    parser.add_argument("--apply", default=None, help="Chuỗi gán nhãn dạng \"0=Torn,1=Crushed,2=Dirty\" để chuyển ảnh sang thư mục chính thức.")
    args = parser.parse_args()
    
    if args.apply:
        apply_mapping(args.apply)
    else:
        run_clustering()

if __name__ == "__main__":
    main()
