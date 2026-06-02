from __future__ import annotations

import csv
import os
import time
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np

from src.core.inspection import InspectionPipeline, draw_hud
from src.drivers.camera import CameraDriver
from src.services.exporter import ExcelExporter
from src.web.state import StateStore


class WebInspectionPipeline:
    """Runtime wrapper used only by the web dashboard.

    This class is intentionally separate from the Tkinter app, but it drives the
    SAME headless ``InspectionPipeline`` core (crop -> presence -> BoxGate -> Tier-1
    voting -> reject + async Tier-2 audit -> log) and the SAME ``draw_hud`` overlay,
    so the AI behaviour shown on the web is identical to the desktop dashboard.
    """

    def __init__(self, config: dict, state: StateStore) -> None:
        self.config = config
        self.state = state
        self.camera: CameraDriver | None = None
        self.inspection: InspectionPipeline | None = None
        self._last_frame = None

    @property
    def log_file(self) -> str:
        return self.config["system"]["log_file"]

    def _ensure_inspection(self) -> None:
        """Lazily build the shared core (loads TFLite models on first start only)."""
        if self.inspection is not None:
            return
        # Imported lazily so that importing the FastAPI app does not pull in TensorFlow.
        from src.core.inference import InferenceEngine
        from src.services.logger import Logger
        from src.drivers.gpio import GPIOHandler

        engine = InferenceEngine(self.config["model"])
        logger = Logger(self.config)
        gpio = GPIOHandler(self.config)
        self.inspection = InspectionPipeline(
            self.config, engine, logger=logger, gpio=gpio,
            event_callback=self._on_pipeline_event,
        )

    def _on_pipeline_event(self, event: str, data: dict) -> None:
        """Pipeline emits this when a product is committed/audited (may be off-thread)."""
        if event == "audit_complete":
            self.state.update(
                defect_type=data.get("defect_type"),
                message=f"Defect logged: {data.get('product_id')} ({data.get('defect_type')})",
            )
        elif event == "product_logged":
            self.state.update(message=f"OK logged: {data.get('product_id')}")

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

        self._ensure_inspection()
        self.inspection.reset_runtime()
        self.camera = camera
        self.state.update(
            running=True,
            status="RUNNING",
            pipeline_state="WAITING",
            gate_status=None,
            ai_status=None,
            confidence=None,
            defect_type=None,
            message="Web inspection pipeline started (shared InspectionPipeline core)",
        )
        return True, "started"

    def stop(self) -> tuple[bool, str]:
        if self.camera is not None:
            self.camera.close()
            self.camera = None
        if self.inspection is not None:
            self.inspection.reset_runtime()
        self.state.update(
            running=False,
            status="STOPPED",
            pipeline_state=None,
            gate_status=None,
            ai_status=None,
            confidence=None,
            defect_type=None,
            fps=0.0,
            message="Web inspection pipeline stopped",
        )
        return True, "stopped"

    def reset(self) -> tuple[bool, str]:
        if self.inspection is not None:
            self.inspection.reset_runtime()
        self.state.update(
            status="RUNNING" if self.camera is not None else "STOPPED",
            pipeline_state="WAITING" if self.camera is not None else None,
            gate_status=None,
            ai_status=None,
            confidence=None,
            defect_type=None,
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
        # Aggregate the multiclass defect distribution so the web mirrors the desktop KPIs.
        crushed = sum(1 for item in records if item.get("defect_type") == "Crushed")
        torn = sum(1 for item in records if item.get("defect_type") == "Torn")
        dirty = sum(1 for item in records if item.get("defect_type") == "Dirty")
        snapshot = self.state.snapshot()
        return {
            "total": total,
            "ok_count": ok_count,
            "fail_count": fail_count,
            "pass_rate": round(pass_rate, 2),
            "crushed_count": crushed,
            "torn_count": torn,
            "dirty_count": dirty,
            "avg_latency_ms": round(float(snapshot.get("avg_latency_ms") or 0.0), 2),
            "fps": round(float(snapshot.get("fps") or 0.0), 2),
        }

    def frame_generator(self) -> Iterator[bytes]:
        while True:
            start = time.perf_counter()
            frame = self._read_and_process_frame()
            ok, buffer = cv2.imencode(".jpg", frame)
            if ok:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n"
                    + buffer.tobytes()
                    + b"\r\n"
                )
            elapsed = max(time.perf_counter() - start, 1e-6)
            # Cap the stream pace; the inference FPS is reported separately from pipeline stats.
            time.sleep(max(0.0, 0.03 - elapsed))

    def _read_and_process_frame(self):
        """Grab a camera frame, run the shared inspection core, draw the HUD, push live state."""
        if self.camera is not None and self.inspection is not None:
            ok, frame = self.camera.read_frame()
            if ok and frame is not None:
                result = self.inspection.process(frame)
                draw_hud(frame, result)
                self._publish_state(result)
                self._last_frame = frame
                return frame

        if self._last_frame is not None:
            return self._last_frame
        return self._placeholder_frame()

    def _publish_state(self, result: dict) -> None:
        """Mirror the pipeline result into the shared StateStore for the JSON endpoints."""
        state = result["state"]
        gate = result.get("gate") or {}
        snap = self.inspection.stats()
        self.state.update(
            status="RUNNING",
            pipeline_state=state,
            gate_status=gate.get("status"),
            ai_status=state if state in ("OK", "FAIL") else None,
            confidence=result.get("confidence"),
            defect_type=result.get("display_defect"),
            avg_latency_ms=round(snap["avg_latency_ms"], 2),
            fps=round(snap["fps"], 2),
        )

    def _placeholder_frame(self):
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
