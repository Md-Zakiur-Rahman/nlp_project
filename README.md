# 🌍 Disaster Intelligence & Operational Response System

An AI-powered platform for analyzing, predicting, and responding to global disaster events. The backend is a production-ready FastAPI service; the frontend is designed to be built in React .

---

## Architecture Overview

```
disaster_intelligence/
├── backend/                  ← Python FastAPI backend (this repo)
│   ├── main.py               ← REST API (FastAPI + Uvicorn)
│   ├── pipeline.py           ← Orchestrates the full ML + analytics pipeline
│   ├── config.py             ← All constants, mappings, country profiles
│   ├── schema.py             ← Unified DataFrame schema normalization
│   ├── data_loader.py        ← Loads 6 historical disaster CSVs
│   ├── feature_engineering.py← Severity labels, population/casualty estimates
│   ├── live_feeds.py         ← NASA EONET + GDACS live event fetchers
│   ├── ml_model.py           ← Random Forest training, prediction, XAI
│   ├── intelligence.py       ← Operational response intelligence generation
│   ├── analytics.py          ← Chart-ready aggregations (no Plotly here)
│   └── requirements.txt
│
├── data/                     ← Place your 6 historical CSVs here
│   └── README.md
│
├── models/                   ← Auto-generated ML artefacts (gitignore-able)
│   └── README.md
│
└── 
```

---

## Prerequisites

- Python **3.10+**
- pip
- Internet access (for live NASA EONET + GDACS feeds — optional, degrades gracefully)

---

## 1. Clone / Download

```bash
git clone <your-repo-url>
cd disaster_intelligence
```

---

## 2. Place Historical Data

Drop these six CSV files into the `data/` folder:

| File                        | Disaster Type |
|-----------------------------|---------------|
| `Drought_clean.csv`         | Drought       |
| `Earthquake_clean.csv`      | Earthquake    |
| `Eruption_clean.csv`        | Volcano       |
| `Flood_clean.csv`           | Flood         |
| `Forest_Fires_clean.csv`    | Wildfire      |
| `Tropical_Cyclone_clean.csv`| Cyclone       |

> **Note:** The system degrades gracefully if files are missing — it will skip unavailable datasets and log warnings.

---

## 3. Install Backend Dependencies

```bash
cd backend
pip install -r requirements.txt
```

---

## 4. Run the Backend

```bash
# From the backend/ directory
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

On **first startup** the server will automatically:
1. Load all historical CSVs from `../data/`
2. Run feature engineering (severity labels, population estimates, etc.)
3. Train the Random Forest severity classifier
4. Save ML artefacts to `../models/`
5. Fetch live events from NASA EONET and GDACS

Subsequent startups load saved models instead of retraining (much faster).

### Environment Variables (optional)

| Variable    | Default      | Description                                  |
|-------------|--------------|----------------------------------------------|
| `DATA_DIR`  | `../data`    | Path to historical CSV directory             |
| `MODEL_DIR` | `../models`  | Path where ML artefacts are saved/loaded     |

```bash
DATA_DIR=/custom/path/data MODEL_DIR=/custom/path/models uvicorn main:app --port 8000
```

---

## 5. Verify the API

Open your browser at:

```
http://localhost:8000/docs
```

This shows the full **interactive Swagger UI** for all endpoints.

Quick health check:
```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "ok",
  "pipeline_ready": true,
  "historical_rows": 15000,
  "live_events": 42
}
```

---

## 6. Key API Endpoints

### System
| Method | Endpoint            | Description                              |
|--------|---------------------|------------------------------------------|
| GET    | `/health`           | Pipeline status + row counts             |
| POST   | `/pipeline/run`     | Retrain model + refresh everything       |
| POST   | `/pipeline/live`    | Refresh live events only (fast)          |

### Historical Intelligence
| Method | Endpoint                    | Description                           |
|--------|-----------------------------|---------------------------------------|
| GET    | `/historical`               | Paginated + filtered events           |
| GET    | `/historical/summary`       | KPI metrics (totals, counts)          |
| GET    | `/historical/analytics`     | All chart payloads in one call        |

### Live Monitoring
| Method | Endpoint         | Description                              |
|--------|------------------|------------------------------------------|
| GET    | `/live`          | Current live events (EONET + GDACS)      |
| GET    | `/live/summary`  | Live feed aggregate metrics              |

### Geospatial
| Method | Endpoint | Description                                         |
|--------|----------|-----------------------------------------------------|
| GET    | `/map`   | Coordinate-valid events (`source=historical/live/both`) |

### AI
| Method | Endpoint         | Description                              |
|--------|------------------|------------------------------------------|
| POST   | `/predict`       | Severity prediction + XAI explanation    |
| POST   | `/intelligence`  | Full operational intelligence report     |

### Analytics
| Method | Endpoint                       | Description                   |
|--------|--------------------------------|-------------------------------|
| GET    | `/analytics/categories`        | Category distribution         |
| GET    | `/analytics/severity`          | Severity distribution         |
| GET    | `/analytics/by-year`           | Event counts + casualties/year|
| GET    | `/analytics/by-month`          | Seasonality analysis          |
| GET    | `/analytics/category-trends`   | Category × Year matrix        |
| GET    | `/analytics/countries`         | Top countries by event count  |
| GET    | `/analytics/humanitarian`      | Humanitarian impact by type   |

### Metadata (for frontend dropdowns)
| Method | Endpoint              | Description              |
|--------|-----------------------|--------------------------|
| GET    | `/meta/categories`    | Available categories     |
| GET    | `/meta/countries`     | All countries in data    |
| GET    | `/meta/year-range`    | Min/max year             |

---

## 7. Example API Calls

### Predict Severity

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "category": "Earthquake",
    "latitude": 35.6,
    "longitude": 139.7,
    "year": 2024,
    "month": 3,
    "day": 11,
    "normalized_severity": 0.72
  }'
```

### Get Intelligence Report

```bash
curl -X POST http://localhost:8000/intelligence \
  -H "Content-Type: application/json" \
  -d '{
    "category": "Cyclone",
    "severity": "High",
    "country": "Bangladesh",
    "priority_level": "Critical",
    "estimated_population": 85000,
    "estimated_casualties": 3200,
    "normalized_unified_severity_value": 0.81,
    "description": "Category 4 cyclone making landfall"
  }'
```

### Filtered Historical Events

```bash
# High-severity earthquakes in Japan, 2010–2020
curl "http://localhost:8000/historical?categories=Earthquake&severities=High&countries=Japan&year_min=2010&year_max=2020&page=1&page_size=20"
```

---

## 8. Pipeline Architecture (Technical)

```
Historical CSVs
      │
      ▼
 data_loader.py         ← Load + per-dataset fixes
      │
      ▼
 feature_engineering.py ← Severity, population, casualties, priority
      │
      ▼
 intelligence.py        ← Response plans, resources, exec summary
      │
      ▼
 ml_model.py            ← Random Forest training + artefact save
      │
      ▼
 live_feeds.py          ← EONET + GDACS fetch + normalize
      │
      ▼
 feature_engineering.py ← Live preprocessing (reuse historical bounds)
      │
      ▼
 intelligence.py        ← Enrich live events with response intelligence
      │
      ▼
 analytics.py           ← Chart-ready aggregations
      │
      ▼
 main.py (FastAPI)      ← REST endpoints → React frontend
```

---

## 9. Live Data Sources

| Source     | URL                                          | Data                            |
|------------|----------------------------------------------|---------------------------------|
| NASA EONET | `https://eonet.gsfc.nasa.gov/api/v3/events`  | Open natural events (60 days)   |
| GDACS      | `https://www.gdacs.org/xml/rss.xml`          | Global disaster alerts RSS feed |

Both APIs are optional — if unreachable, the system falls back to historical data only and logs a warning.

---

## 10. Building the Frontend

The frontend should communicate with the backend at `http://localhost:8000` (configurable via `VITE_API_URL` / `VITE_API_BASE` env var).

Running the frontend (PowerShell)

 - Start the backend first (see section 4). The frontend expects the API to be available before loading.

 - From PowerShell set the Vite API base and start the dev server:

```powershell
PS D:\disaster> cd disaster_intelligence
PS D:\disaster\disaster_intelligence> cd frontend
PS D:\disaster\disaster_intelligence\frontend> Set-Content .env.local "VITE_API_BASE=http://10.11.70.166:8000"
PS D:\disaster\disaster_intelligence\frontend> Get-Content .env.local
VITE_API_BASE=http://10.11.70.166:8000
PS D:\disaster\disaster_intelligence\frontend> npm run dev
```

 - If you prefer `localhost` during local development, set `VITE_API_BASE=http://localhost:8000` instead.

Verify backend before starting frontend

 - Ensure the backend is running (from `backend/`) and then run a quick health check:

```powershell
curl http://localhost:8000/health
```

 - The backend log prints model training metrics on first-run. Look for a log line like:

```
Model trained. Accuracy: 0.XXXX | CV: 0.XXXX ± 0.XXXX
```

This shows the in-run accuracy and cross-validation summary. See `HOW_IT_WORKS.md` for details on how accuracy is computed and where the artefacts are saved.

---

## 11. Production Deployment Notes

- Replace `allow_origins=["*"]` in `main.py` CORS config with your actual frontend domain
- Use `gunicorn` with `uvicorn` workers for multi-process production: `gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker`
- Set `DATA_DIR` and `MODEL_DIR` env vars to absolute paths
- Consider a cron job or APScheduler to call `POST /pipeline/live` every 30 minutes
- The ML model retrains on full pipeline restart — not on every live refresh

---

## 12. Troubleshooting

| Issue | Fix |
|-------|-----|
| `Pipeline not initialized` on first call | Wait for startup to complete, or call `POST /pipeline/run` |
| `No historical data loaded` | Check that CSVs are in the `data/` directory |
| Live events = 0 | EONET/GDACS unreachable — normal in restricted network environments |
| Model artefacts missing warnings | Delete `models/` and restart to retrain from scratch |
| Port already in use | Change port: `uvicorn main:app --port 8001` |
