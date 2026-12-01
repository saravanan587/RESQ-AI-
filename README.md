# RESQ-AI

**Agentic AI-Powered Disaster Assessment and Emergency Response System**  
*From Disaster Detection to Intelligent Rescue Planning.*

RESQ-AI is a full-stack disaster intelligence and emergency decision-support platform combining computer vision (YOLOv8 + OpenCV), a 5-agent LangGraph orchestration pipeline, photogrammetric & GeoPandas geospatial analysis, transparent risk prioritization, and resource/route recommendation.

---

## Architecture & Five Specialized AI Agents

1. **Image Detection Agent** (`backend/app/agents/detection_agent.py`): Singleton YOLOv8 detector for people & vehicles + deterministic OpenCV structural footprint detector for aerial buildings (`model_source` explicitly distinguishes model inference from heuristics). Supports single images, before/after pairs, batches, and sampled drone videos with annotated outputs.
2. **Damage Assessment Agent** (`backend/app/agents/damage_agent.py`): Evaluates flood inundation extent, flood-exposed buildings, road disruption, and before-and-after surface change percentage.
3. **Geospatial Intelligence Agent** (`backend/app/agents/geospatial_agent.py`): Reads EXIF GPS/camera metadata (or explicit UAV telemetry), projects pixel bounding boxes to WGS84 via UTM (`pyproj`), refuses to fabricate coordinates when metadata is missing, and analyzes nearby hospitals, shelters, and road segments via `geopandas`/`shapely`.
4. **Risk Prioritisation Agent** (`backend/app/agents/risk_agent.py`): Computes explainable 0–100 sector scores (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) using configurable weights.
5. **Emergency Response Planning Agent** (`backend/app/agents/response_agent.py`): Generates proposed rescue team, boat, ambulance, and medical kit allocations respecting inventory limits and accessible routes (`PROPOSED_NOT_DEPLOYED` decision-support only).

---

## Tech Stack
- **Frontend:** React 18, TypeScript, Tailwind CSS, Leaflet, Recharts, Lucide Icons, Vitest + React Testing Library
- **Backend:** Python, FastAPI, Pydantic v2, SQLite (WAL mode), LangGraph
- **CV & Geospatial:** Ultralytics YOLOv8, OpenCV (`opencv-python-headless`), Pillow, GeoPandas, Shapely, PyProj

---

## Local Development Setup

### 1. Environment Configuration
Copy `.env.example` to `.env` if you want custom settings (optional; safe defaults work out of the box):
```bash
cp .env.example .env
```

### 2. Backend (FastAPI)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8080 --reload
```
API docs: `http://127.0.0.1:8080/api/docs`

### 3. Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Dashboard URL: `http://127.0.0.1:5173`

---

## Running Tests

### Backend (`pytest`)
```bash
cd backend
pytest -v
```

### Frontend (`vitest`)
```bash
cd frontend
npm test
npm run build
```

---

## Key API Endpoints
- `GET /api/health` & `GET /api/system/info`
- `POST /api/analyze/image` | `POST /api/analyze/video` | `POST /api/analyze/batch` | `POST /api/analyze/demo`
- `GET /api/agents/status` | `GET /api/detections` | `GET /api/risk/assessment` | `GET /api/response/recommendations`
- `GET /api/map/geojson` & `POST /api/geospatial/evaluate-accuracy`
- `GET /api/reports/csv` | `GET /api/reports/geojson` | `GET /api/reports/summary` | `GET /api/reports/plan`
- `GET /api/resources` | `PATCH /api/resources/{id}` | `GET /api/settings/risk-weights` | `PUT /api/settings/risk-weights`

---

## Deployment & Repository Hygiene
- See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for Google Cloud Run single-service deployment instructions.
- See [docs/EVALUATION_AUDIT.md](docs/EVALUATION_AUDIT.md) for the parameter-by-parameter audit.
- `.gitignore` excludes model weights (`*.pt`), virtualenvs, `node_modules`, build artifacts, `.env`, datasets, and generated videos so the Git repository stays strictly under 10 MB on a single branch.
