from pydantic import BaseModel


class StatusResponse(BaseModel):
    running: bool
    status: str
    pipeline_state: str | None = None
    gate_status: str | None = None
    ai_status: str | None = None
    confidence: float | None = None
    defect_type: str | None = None
    message: str = ""


class MetricsResponse(BaseModel):
    total: int
    ok_count: int
    fail_count: int
    pass_rate: float
    crushed_count: int = 0
    torn_count: int = 0
    dirty_count: int = 0
    avg_latency_ms: float
    fps: float


class HistoryRecord(BaseModel):
    timestamp: str
    product_id: str
    result: str
    confidence: float
    image_path: str
    defect_type: str | None = None


class CommandResponse(BaseModel):
    ok: bool
    message: str
    path: str | None = None
