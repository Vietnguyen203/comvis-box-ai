import os
import time
import pandas as pd
import yaml
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from datetime import datetime

from src.web.state import state
from src.web.schemas import StatusResponse, MetricsResponse, ControlResponse
try:
    from src.web.pipeline import WebPipeline
    HAS_AI = True
except ImportError as e:
    print(f"WARNING: AI modules could not be loaded ({e}). The Web UI will run in Demo mode.")
    HAS_AI = False

from src.services.exporter import ExcelExporter
from src.services.logger import Logger

app = FastAPI(title="Comvis Box Web Dashboard")

def load_config():
    with open("configs/settings.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

config = load_config()

if HAS_AI:
    pipeline = WebPipeline(config)
else:
    class DummyWebPipeline:
        def start(self):
            state.is_scanning = True
            return True
        def stop(self):
            state.is_scanning = False
            return True
    pipeline = DummyWebPipeline()

logger = Logger(config)

@app.get("/api/status", response_model=StatusResponse)
def get_status():
    return StatusResponse(
        running=state.is_scanning,
        status=getattr(state, 'status', state.ai_status),
        pipeline_state=state.pipeline_state,
        gate_status=state.gate_status,
        ai_status=state.ai_status,
        confidence=state.confidence,
        message=state.message
    )

@app.get("/api/metrics", response_model=MetricsResponse)
def get_metrics():
    pass_rate = 0.0
    if state.total_count > 0:
        pass_rate = (state.ok_count / state.total_count) * 100.0
        
    return MetricsResponse(
        total=state.total_count,
        ok_count=state.ok_count,
        fail_count=state.fail_count,
        pass_rate=round(pass_rate, 2),
        avg_latency_ms=round(state.avg_latency_ms, 2),
        fps=round(state.fps, 1)
    )

@app.get("/api/history")
def get_history(limit: int = 20):
    log_file = config["system"]["log_file"]
    if not os.path.exists(log_file):
        return []
    try:
        df = pd.read_csv(log_file)
        recent = df.tail(limit).iloc[::-1] # reverse so newest is first
        res = []
        for _, row in recent.iterrows():
            res.append({
                "timestamp": str(row.get("timestamp", "")),
                "product_id": str(row.get("product_id", "")),
                "result": str(row.get("result", "")),
                "confidence": float(row.get("confidence", 0.0)),
                "image_path": str(row.get("image_path", ""))
            })
        return res
    except Exception:
        return []

def video_stream():
    while True:
        if state.latest_frame_jpg:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + state.latest_frame_jpg + b'\r\n')
        else:
            # Just wait if no frame is ready
            time.sleep(0.1)
        time.sleep(0.03)

@app.get("/api/video_feed")
def video_feed():
    return StreamingResponse(video_stream(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.post("/api/start", response_model=ControlResponse)
def start_pipeline():
    success = pipeline.start()
    return ControlResponse(ok=success, message="started" if success else "already running or error")

@app.post("/api/stop", response_model=ControlResponse)
def stop_pipeline():
    success = pipeline.stop()
    return ControlResponse(ok=success, message="stopped" if success else "already stopped")

@app.post("/api/reset", response_model=ControlResponse)
def reset_system():
    pipeline.stop()
    state.reset()
    
    log_file = config["system"]["log_file"]
    if os.path.exists(log_file):
        os.remove(log_file)
    logger._ensure_files()
    
    import shutil
    for img_dir in [logger.defect_dir, logger.ok_dir]:
        if os.path.exists(img_dir):
            shutil.rmtree(img_dir)
            os.makedirs(img_dir, exist_ok=True)
            
    return ControlResponse(ok=True, message="System reset successfully")

@app.post("/api/export", response_model=ControlResponse)
def export_excel():
    exporter = ExcelExporter(config["system"]["log_file"])
    export_path = os.path.join(os.path.dirname(os.path.abspath(config["system"]["log_file"])), "reports", f"BaoCao_ComvisBox_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
    success = exporter.export(export_path)
    if success:
        return ControlResponse(ok=True, message="Export successful", path=export_path)
    return ControlResponse(ok=False, message="Export failed", path=None)

# Mount frontend
app.mount("/", StaticFiles(directory="web_dashboard", html=True), name="static")

@app.on_event("startup")
def startup_event():
    print("\n" + "="*60)
    print("🚀 COMVIS BOX AI - WEB DASHBOARD IS READY!")
    # Sử dụng mã màu ANSI để in đậm và tô màu xanh cho link
    print("👉 Mở đường link sau để xem giao diện: \033[1;36mhttp://127.0.0.1:8000\033[0m")
    print("="*60 + "\n")
    
    # Tự động mở trình duyệt web luôn
    import webbrowser
    import threading
    def open_browser():
        import time
        time.sleep(1) # Đợi 1s cho server khởi động hẳn
        webbrowser.open("http://127.0.0.1:8000")
    threading.Thread(target=open_browser).start()
