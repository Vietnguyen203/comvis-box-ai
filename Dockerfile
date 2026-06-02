# ============================================================
# Comvis Box AI — Web Dashboard (FastAPI) container
# Headless monitoring server that runs the SHARED InspectionPipeline core.
# The desktop GUI is intentionally NOT containerised (Tkinter + USB webcam +
# serial port do not work reliably inside Docker, especially on Windows/Mac).
# ============================================================
FROM python:3.12-slim

# Shared libraries required by OpenCV (even the headless build)
RUN apt-get update && apt-get install -y --no-install-recommends \
        libglib2.0-0 libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first for better layer caching
COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt

# Copy only what the web runtime needs (TFLite models come via .dockerignore filter)
COPY src/ ./src/
COPY configs/ ./configs/
COPY models/ ./models/
COPY web_dashboard/ ./web_dashboard/

EXPOSE 8000

# Lazy model loading means the server starts fast; models load on first /api/start.
CMD ["uvicorn", "src.web.app:app", "--host", "0.0.0.0", "--port", "8000"]
