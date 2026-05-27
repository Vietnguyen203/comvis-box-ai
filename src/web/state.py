import threading

class WebState:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(WebState, cls).__new__(cls)
                cls._instance._init_state()
            return cls._instance

    def _init_state(self):
        self.is_scanning = False
        self.total_count = 0
        self.ok_count = 0
        self.fail_count = 0
        self.avg_latency_ms = 0.0
        self.fps = 0.0
        self.pipeline_state = "STOPPED" # STOPPED, WAITING, OBJECT_TOO_SMALL, INSPECTING
        self.gate_status = "None" # VALID_BOX, UNKNOWN, None
        self.ai_status = "None" # OK, FAIL, ERROR, None
        self.confidence = 0.0
        self.message = "System stopped"
        self.latest_frame_jpg = b""
        self.history = []
        
        # Internal tracking
        self.inference_times = []

    def reset(self):
        # We don't reset history here if it's supposed to be persistent via CSV, 
        # but for state we just reset the counters if needed.
        # According to main_app.py, reset clears everything.
        self._init_state()

# Global singleton state
state = WebState()
