from __future__ import annotations

from pathlib import Path

import yaml
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.web.pipeline import WebInspectionPipeline, project_root
from src.web.schemas import CommandResponse, HistoryRecord, MetricsResponse, StatusResponse
from src.web.state import StateStore


ROOT_DIR = project_root()
WEB_DIR = ROOT_DIR / "web_dashboard"


def load_config(path: str = "configs/settings.yaml") -> dict:
    with open(ROOT_DIR / path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


config = load_config()
state_store = StateStore()
pipeline = WebInspectionPipeline(config=config, state=state_store)

app = FastAPI(title="Comvis Box AI Web Dashboard API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/", include_in_schema=False)
def index():
    index_path = WEB_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"message": "Web dashboard files are not available yet."}


@app.get("/api/status", response_model=StatusResponse)
def get_status():
    return state_store.snapshot()


@app.get("/api/metrics", response_model=MetricsResponse)
def get_metrics():
    return pipeline.read_metrics()


@app.get("/api/history", response_model=list[HistoryRecord])
def get_history(limit: int = 20):
    return pipeline.read_history(limit=limit)


@app.get("/api/video_feed")
def video_feed():
    return StreamingResponse(
        pipeline.frame_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.post("/api/start", response_model=CommandResponse)
def start():
    ok, message = pipeline.start()
    return {"ok": ok, "message": message}


@app.post("/api/stop", response_model=CommandResponse)
def stop():
    ok, message = pipeline.stop()
    return {"ok": ok, "message": message}


@app.post("/api/reset", response_model=CommandResponse)
def reset():
    ok, message = pipeline.reset()
    return {"ok": ok, "message": message}


@app.post("/api/export", response_model=CommandResponse)
def export():
    ok, path = pipeline.export_report()
    return {"ok": ok, "message": "exported" if ok else "export failed", "path": path}
