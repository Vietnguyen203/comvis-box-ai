from __future__ import annotations

from dataclasses import dataclass, asdict
from threading import Lock


@dataclass
class RuntimeState:
    running: bool = False
    status: str = "STOPPED"
    pipeline_state: str | None = None
    gate_status: str | None = None
    ai_status: str | None = None
    confidence: float | None = None
    defect_type: str | None = None
    message: str = "Web backend is stopped"
    avg_latency_ms: float = 0.0
    fps: float = 0.0


class StateStore:
    def __init__(self) -> None:
        self._state = RuntimeState()
        self._lock = Lock()

    def snapshot(self) -> dict:
        with self._lock:
            return asdict(self._state)

    def update(self, **kwargs) -> dict:
        with self._lock:
            for key, value in kwargs.items():
                if hasattr(self._state, key):
                    setattr(self._state, key, value)
            return asdict(self._state)
