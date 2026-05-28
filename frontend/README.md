# Disaster Intelligence Frontend

This React app is the command-center UI for the FastAPI backend.

## What this app includes

- Dashboard: command overview, historical trend chart, alert feed, map snippet
- Historical Intelligence: searchable archive with expandable full report cards
- Live Monitoring: EONET + GDACS live cards, live counters, update ticker, live map
- AI Operations Center: predictive severity + tactical intelligence generation
- Analytics: category/severity/country/season/humanitarian dashboards
- Global Intelligence Map: geospatial filters + expanded marker intelligence report
- What Is This?: tab guide and platform explanation
- Settings: API/model/dataset/project metadata

## Prerequisites

- Python 3.10+ (backend)
- Node.js 18+ and npm (frontend)

## 1) Run backend (FastAPI)

```powershell
cd D:\disaster\disaster_intelligence\backend
$env:DATA_DIR="..\data"
$env:MODEL_DIR=".\models_local"
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Verify:

```powershell
curl http://localhost:8000/health
```

## 2) Configure frontend API URL

Create `frontend/.env.local`:

```env
VITE_API_BASE=http://localhost:8000
```

If you access the UI from another device on LAN, use your machine IP:

```env
VITE_API_BASE=http://10.11.70.166:8000
```

## 3) Run frontend

```powershell
cd D:\disaster\disaster_intelligence\frontend
npm install
npm run dev
```

Open:

- local: `http://localhost:5173`
- LAN: `http://<your-ip>:5173`

## 4) Troubleshooting

- If pages are empty, check browser console and network tab for failed API calls.
- Ensure backend is running and reachable on the same host/IP as `VITE_API_BASE`.
- If endpoint errors appear, test directly:

```powershell
curl http://localhost:8000/historical/summary
curl http://localhost:8000/historical/analytics
curl http://localhost:8000/live
curl http://localhost:8000/map
```
