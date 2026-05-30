from __future__ import annotations

import csv
import os
import time
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np

from src.drivers.camera import CameraDriver
from src.services.exporter import ExcelExporter
from src.web.state import StateStore


class WebInspectionPipeline:
    """Runtime wrapper used only by the web dashboard.

    This class is intentionally separate from the Tkinter app. It gives the web
    team a stable API surface without changing `src/ui/main_app.py`.
    """

    def __init__(self, config: dict, state: StateStore) -> None:
        self.config = config
        self.state = state
        self.camera: CameraDriver | None = None
        self._last_frame = None

    @property
    def log_file(self) -> str:
        return self.config["system"]["log_file"]

    def start(self) -> tuple[bool, str]:
        if self.camera is not None:
            self.state.update(
                running=True,
                status="RUNNING",
                pipeline_state="WAITING",
                message="Web inspection pipeline is already running",
            )
            return True, "already running"

        camera = CameraDriver(self.config["camera"])
        if not camera.open():
            self.state.update(
                running=False,
                status="ERROR",
                pipeline_state="ERROR",
                message="Cannot open camera. Stop Tkinter if it is using the same camera.",
            )
            return False, "cannot open camera"

        self.camera = camera
        self.state.update(
            running=True,
            status="RUNNING",
            pipeline_state="WAITING",
            gate_status=None,
            ai_status=None,
            confidence=None,
            message="Web inspection pipeline started",
        )
        return True, "started"

    def stop(self) -> tuple[bool, str]:
        if self.camera is not None:
            self.camera.close()
            self.camera = None
        self.state.update(
            running=False,
            status="STOPPED",
            pipeline_state=None,
            gate_status=None,
            ai_status=None,
            confidence=None,
            fps=0.0,
            message="Web inspection pipeline stopped",
        )
        return True, "stopped"

    def reset(self) -> tuple[bool, str]:
        self.state.update(
            status="RUNNING" if self.camera is not None else "STOPPED",
            pipeline_state="WAITING" if self.camera is not None else None,
            gate_status=None,
            ai_status=None,
            confidence=None,
            avg_latency_ms=0.0,
            fps=0.0,
            message="Runtime state reset",
        )
        return True, "reset"

    def export_report(self, export_path: str = "report/sample_excel_report.xlsx") -> tuple[bool, str]:
        exporter = ExcelExporter(self.log_file)
        ok = exporter.export(export_path)
        return ok, export_path

    def read_history(self, limit: int = 20) -> list[dict]:
        if not os.path.exists(self.log_file):
            return []

        with open(self.log_file, "r", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        records: list[dict] = []
        for row in rows[-limit:]:
            try:
                confidence = float(row.get("confidence") or 0.0)
            except ValueError:
                confidence = 0.0
            records.append(
                {
                    "timestamp": row.get("timestamp", ""),
                    "product_id": row.get("product_id", ""),
                    "result": row.get("result", ""),
                    "confidence": confidence,
                    "image_path": row.get("image_path", ""),
                    "defect_type": row.get("defect_type", "None"),
                }
            )
        return records

    def read_metrics(self) -> dict:
        records = self.read_history(limit=100000)
        total = len(records)
        ok_count = sum(1 for item in records if item["result"] == "OK")
        fail_count = sum(1 for item in records if item["result"] == "FAIL")
        pass_rate = (ok_count / total * 100.0) if total else 0.0
        snapshot = self.state.snapshot()
        return {
            "total": total,
            "ok_count": ok_count,
            "fail_count": fail_count,
            "pass_rate": round(pass_rate, 2),
            "avg_latency_ms": round(float(snapshot.get("avg_latency_ms") or 0.0), 2),
            "fps": round(float(snapshot.get("fps") or 0.0), 2),
        }

    def frame_generator(self) -> Iterator[bytes]:
        while True:
            start = time.perf_counter()
            frame = self._read_frame_or_placeholder()
            ok, buffer = cv2.imencode(".jpg", frame)
            if ok:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n"
                    + buffer.tobytes()
                    + b"\r\n"
                )
            elapsed = max(time.perf_counter() - start, 1e-6)
            self.state.update(fps=1.0 / elapsed)
            time.sleep(0.03)

    def _read_frame_or_placeholder(self):
        if self.camera is not None:
            ok, frame = self.camera.read_frame()
            if ok and frame is not None:
                self._last_frame = frame
                self.state.update(
                    status="RUNNING",
                    pipeline_state="WAITING",
                    message="Camera stream is active. AI integration for web pipeline is pending.",
                )
                return frame

        if self._last_frame is not None:
            return self._last_frame

        width = int(self.config.get("camera", {}).get("width", 1280))
        height = int(self.config.get("camera", {}).get("height", 720))
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:] = (24, 24, 28)
        text = "Comvis Box AI - Web Dashboard"
        sub = "Press Start to open camera. Do not run Tkinter with the same webcam."
        cv2.putText(frame, text, (60, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
        cv2.putText(frame, sub, (60, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (180, 180, 190), 2)
        return frame


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]
