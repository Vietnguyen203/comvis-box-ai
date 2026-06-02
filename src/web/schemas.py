from pydantic import BaseModel
from typing import Optional

class StatusResponse(BaseModel):
    running: bool
    status: str
    pipeline_state: str
    gate_status: str
    ai_status: str
    confidence: float
    message: str

class MetricsResponse(BaseModel):
    total: int
    ok_count: int
    fail_count: int
    pass_rate: float
    avg_latency_ms: float
    fps: float

class HistoryItem(BaseModel):
    timestamp: str
    product_id: str
    result: str
    defect_type: Optional[str] = "N/A"
    confidence: float
    image_path: str

class ControlResponse(BaseModel):
    ok: bool
    message: str
    path: Optional[str] = None
