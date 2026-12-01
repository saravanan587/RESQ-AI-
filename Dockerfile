# Multi-stage Dockerfile for single-service Google Cloud Run deployment of RESQ-AI

# --- Stage 1: Build React + TypeScript + Tailwind production frontend ---
FROM node:20-slim AS frontend-build
WORKDIR /app/frontend
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts tailwind.config.js postcss.config.js* ./
COPY src/ ./src/
RUN npm run build
RUN npm run build

# --- Stage 2: Python FastAPI + CV + Geospatial runtime ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    HOST=0.0.0.0 \
    PORT=8080 \
    ENABLE_MODEL_PRELOAD=true \
    YOLO_MODEL_NAME=yolov8n.pt

# System libs required for OpenCV, GDAL/Pyogrio, and PyProj
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install CPU-only PyTorch first to keep container size small for Cloud Run
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
    torch torchvision

COPY backend/requirements-prod.txt /app/backend/requirements-prod.txt
RUN pip install --no-cache-dir -r /app/backend/requirements-prod.txt

COPY backend/ /app/backend/
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist

RUN mkdir -p /app/backend/storage/uploads /app/backend/storage/outputs /app/backend/data/samples \
    && useradd -m -u 10001 resqapp \
    && chown -R resqapp:resqapp /app

USER resqapp
WORKDIR /app/backend

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", 8080)}/api/health')" || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
