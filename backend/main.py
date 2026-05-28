"""
main.py
=======
FastAPI REST API for the Disaster Intelligence System.

Endpoints
---------
GET  /health                    — Health check + pipeline status
POST /pipeline/run              — Full pipeline (historical + ML + live)
POST /pipeline/live             — Refresh live events only

GET  /historical                — Filtered historical events (paginated)
GET  /historical/summary        — Aggregate metrics
GET  /historical/analytics      — All analytics payloads for charts

GET  /live                      — Current live events
GET  /live/summary              — Live feed aggregate metrics

GET  /map                       — Map-ready data (historical + live merged)

POST /predict                   — Predict severity for a single event
POST /intelligence              — Full intelligence report for an event row

GET  /analytics/categories      — Category distribution
GET  /analytics/severity        — Severity distribution
GET  /analytics/priority        — Priority distribution
GET  /analytics/by-year         — Events by year
GET  /analytics/by-month        — Events by month (seasonality)
GET  /analytics/category-trends — Category × Year matrix
GET  /analytics/countries       — Top countries by events
GET  /analytics/humanitarian    — Humanitarian impact by category
"""

import logging
import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ── Import backend modules (all in same package dir) ─────────────────────────
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from pipeline import DisasterPipeline
import analytics as analytics_mod
import intelligence as intel_mod

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)

# ── Globals ───────────────────────────────────────────────────────────────────

DATA_DIR  = Path(os.environ.get("DATA_DIR",  "../data"))
MODEL_DIR = Path(os.environ.get("MODEL_DIR", "../models"))

_pipeline: Optional[DisasterPipeline] = None
_pipeline_ready = False


def get_pipeline() -> DisasterPipeline:
    global _pipeline, _pipeline_ready
    if _pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline not initialized. Call POST /pipeline/run first.")
    return _pipeline


# ── App Lifecycle ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _pipeline, _pipeline_ready
    logger.info("Starting Disaster Intelligence API …")
    _pipeline = DisasterPipeline(data_dir=DATA_DIR, model_dir=MODEL_DIR)
    try:
        _pipeline.run()
        _pipeline_ready = True
        logger.info("Pipeline initialized successfully on startup.")
    except Exception as exc:
        logger.error("Startup pipeline failed: %s — API will still start.", exc)
        _pipeline_ready = False
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="Disaster Intelligence API",
    version="1.0.0",
    description="AI-powered Disaster Intelligence and Operational Response System",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class PredictRequest(BaseModel):
    category: str
    latitude: float
    longitude: float
    year: int = 2024
    month: int = 6
    day: int = 1
    normalized_severity: float = 0.0


class IntelligenceRequest(BaseModel):
    category: str
    severity: str = "Medium"
    country: str = "Unknown"
    priority_level: str = "Normal"
    emergency_level: str = "Level 1 Emergency"
    estimated_population: int = 10000
    estimated_casualties: int = 100
    normalized_unified_severity_value: float = 0.3
    description: str = "Unnamed disaster event"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    magnitude: Optional[float] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _df_to_records(df: pd.DataFrame) -> list:
    """Convert a DataFrame to a JSON-safe list of dicts."""
    if df is None or df.empty:
        return []
    clean = df.copy()
    # Convert Timestamps → ISO strings
    for col in clean.select_dtypes(include=["datetime64[ns]", "datetimetz"]).columns:
        clean[col] = clean[col].dt.strftime("%Y-%m-%dT%H:%M:%S").where(clean[col].notna(), None)
    # Replace NaN/Inf with None (including object columns that may carry np.nan)
    clean = clean.replace([np.inf, -np.inf], np.nan)
    clean = clean.astype(object).where(pd.notnull(clean), None)
    return clean.to_dict(orient="records")


def _paginate(records: list, page: int, page_size: int) -> dict:
    total = len(records)
    start = (page - 1) * page_size
    end   = start + page_size
    return {
        "total":     total,
        "page":      page,
        "page_size": page_size,
        "pages":     math.ceil(total / page_size) if page_size else 1,
        "data":      records[start:end],
    }


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
def health():
    return {
        "status":         "ok",
        "pipeline_ready": _pipeline_ready,
        "historical_rows": len(_pipeline.historical_df) if (_pipeline and _pipeline.historical_df is not None) else 0,
        "live_events":     len(_pipeline.live_df) if (_pipeline and _pipeline.live_df is not None) else 0,
    }


# ── Pipeline Control ──────────────────────────────────────────────────────────

@app.post("/pipeline/run", tags=["Pipeline"])
def run_full_pipeline():
    """Rebuild historical features, retrain model, refresh live events."""
    global _pipeline_ready
    p = get_pipeline()
    try:
        p.run()
        _pipeline_ready = True
        return {"status": "ok", "message": "Full pipeline executed successfully."}
    except Exception as exc:
        logger.exception("Pipeline run failed.")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/pipeline/live", tags=["Pipeline"])
def refresh_live():
    """Refresh live events without retraining the model."""
    p = get_pipeline()
    try:
        p.run_live_only()
        return {"status": "ok", "live_events": len(p.live_df) if p.live_df is not None else 0}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Historical Events ─────────────────────────────────────────────────────────

@app.get("/historical", tags=["Historical"])
def get_historical(
    page:       int            = Query(1, ge=1),
    page_size:  int            = Query(50, ge=1, le=500),
    categories: Optional[List[str]] = Query(None),
    severities: Optional[List[str]] = Query(None),
    countries:  Optional[List[str]] = Query(None),
    year_min:   Optional[int]  = Query(None),
    year_max:   Optional[int]  = Query(None),
    search:     Optional[str]  = Query(None),
):
    p = get_pipeline()
    df = analytics_mod.filter_events(
        p.historical_df,
        categories=categories,
        severities=severities,
        countries=countries,
        year_range=(year_min, year_max) if year_min and year_max else None,
        search_query=search,
    )
    return _paginate(_df_to_records(df), page, page_size)


@app.get("/historical/summary", tags=["Historical"])
def historical_summary():
    p = get_pipeline()
    return analytics_mod.compute_summary_metrics(p.historical_df)


@app.get("/historical/analytics", tags=["Historical"])
def historical_analytics():
    """Return all chart-ready analytics payloads in one call."""
    p = get_pipeline()
    df = p.historical_df
    return {
        "category_distribution": _df_to_records(analytics_mod.category_distribution(df)),
        "severity_distribution": _df_to_records(analytics_mod.severity_distribution(df)),
        "priority_distribution": _df_to_records(analytics_mod.priority_distribution(df)),
        "events_by_year":        _df_to_records(analytics_mod.events_by_year(df)),
        "events_by_month":       _df_to_records(analytics_mod.events_by_month(df)),
        "category_by_year":      _df_to_records(analytics_mod.category_by_year(df)),
        "top_countries":         _df_to_records(analytics_mod.top_countries_by_events(df)),
        "humanitarian_impact":   _df_to_records(analytics_mod.humanitarian_impact_summary(df)),
    }


# ── Live Events ───────────────────────────────────────────────────────────────

@app.get("/live", tags=["Live"])
def get_live(
    categories: Optional[List[str]] = Query(None),
    severities: Optional[List[str]] = Query(None),
):
    p = get_pipeline()
    df = p.live_df if p.live_df is not None else pd.DataFrame()
    if categories:
        df = df[df["category"].isin(categories)]
    if severities:
        df = df[df["Severity"].isin(severities)]
    return {"total": len(df), "data": _df_to_records(df)}


@app.get("/live/summary", tags=["Live"])
def live_summary():
    p = get_pipeline()
    df = p.live_df if p.live_df is not None else pd.DataFrame()
    return analytics_mod.compute_summary_metrics(df)


# ── Map Data ──────────────────────────────────────────────────────────────────

@app.get("/map", tags=["Geospatial"])
def map_data(
    source: str = Query("both", description="historical | live | both"),
):
    """Return coordinate-valid events for map rendering."""
    p = get_pipeline()

    frames = []
    if source in ("historical", "both") and p.historical_df is not None:
        hist = analytics_mod.get_map_data(p.historical_df).copy()
        hist["data_source"] = "historical"
        frames.append(hist)
    if source in ("live", "both") and p.live_df is not None and not p.live_df.empty:
        live = analytics_mod.get_map_data(p.live_df).copy()
        live["data_source"] = "live"
        frames.append(live)

    if not frames:
        return {"total": 0, "data": []}

    combined = pd.concat(frames, ignore_index=True)
    records  = _df_to_records(combined)
    return {"total": len(records), "data": records}


# ── AI Prediction ─────────────────────────────────────────────────────────────

@app.post("/predict", tags=["AI"])
def predict_severity(req: PredictRequest):
    """Predict disaster severity using the trained Random Forest model."""
    p = get_pipeline()
    features = {
        "category":                          req.category,
        "latitude":                          req.latitude,
        "longitude":                         req.longitude,
        "Year":                              req.year,
        "Month":                             req.month,
        "Day":                               req.day,
        "normalized_unified_severity_value": req.normalized_severity,
    }
    severity = p.predict(features)

    # Also return XAI explanation
    row = pd.Series({
        "category":                          req.category,
        "Severity":                          severity,
        "latitude":                          req.latitude,
        "longitude":                         req.longitude,
        "Year":                              req.year,
        "Month":                             req.month,
        "normalized_unified_severity_value": req.normalized_severity,
        "unified_severity_value":            req.normalized_severity,
    })
    explanation = p.explain(row)

    return {
        "severity":    severity,
        "explanation": explanation,
        "features":    features,
    }


# ── Operational Intelligence ──────────────────────────────────────────────────

@app.post("/intelligence", tags=["AI"])
def get_intelligence(req: IntelligenceRequest):
    """Generate full operational intelligence report for any event."""
    row = pd.Series(req.model_dump())
    row = row.rename({
        "estimated_population": "Estimated_Population",
        "estimated_casualties": "Estimated_Casualties",
        "priority_level":       "Priority_Level",
        "emergency_level":      "Emergency_Level",
    })

    report = intel_mod.generate_full_intelligence_report(row)

    # Serialise operational_timeline (list of tuples → list of dicts)
    timeline = report.get("operational_timeline", [])
    normalized_timeline = []
    for t in timeline:
        if isinstance(t, dict):
            normalized_timeline.append({
                "phase": t.get("phase"),
                "timeframe": t.get("timeframe"),
                "actions": t.get("actions"),
            })
        elif isinstance(t, (list, tuple)) and len(t) >= 3:
            normalized_timeline.append({
                "phase": t[0],
                "timeframe": t[1],
                "actions": t[2],
            })
    report["operational_timeline"] = normalized_timeline

    return report


# ── Analytics (individual endpoints) ─────────────────────────────────────────

@app.get("/analytics/categories", tags=["Analytics"])
def analytics_categories(source: str = Query("historical")):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.category_distribution(df))


@app.get("/analytics/severity", tags=["Analytics"])
def analytics_severity(source: str = Query("historical")):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.severity_distribution(df))


@app.get("/analytics/priority", tags=["Analytics"])
def analytics_priority(source: str = Query("historical")):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.priority_distribution(df))


@app.get("/analytics/by-year", tags=["Analytics"])
def analytics_by_year(source: str = Query("historical")):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.events_by_year(df))


@app.get("/analytics/by-month", tags=["Analytics"])
def analytics_by_month(source: str = Query("historical")):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.events_by_month(df))


@app.get("/analytics/category-trends", tags=["Analytics"])
def analytics_category_trends(source: str = Query("historical")):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.category_by_year(df))


@app.get("/analytics/countries", tags=["Analytics"])
def analytics_countries(
    source: str = Query("historical"),
    n:      int = Query(15, ge=1, le=50),
):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.top_countries_by_events(df, n=n))


@app.get("/analytics/humanitarian", tags=["Analytics"])
def analytics_humanitarian(source: str = Query("historical")):
    p  = get_pipeline()
    df = p.get_active_df(source)
    return _df_to_records(analytics_mod.humanitarian_impact_summary(df))


# ── Metadata helpers (for frontend filter dropdowns) ─────────────────────────

@app.get("/meta/categories", tags=["Meta"])
def meta_categories():
    p = get_pipeline()
    cats = sorted(p.historical_df["category"].dropna().unique().tolist()) if p.historical_df is not None else []
    return {"categories": cats}


@app.get("/meta/countries", tags=["Meta"])
def meta_countries():
    p = get_pipeline()
    countries = (
        sorted(p.historical_df[p.historical_df["country"] != "Unknown"]["country"].dropna().unique().tolist())
        if p.historical_df is not None else []
    )
    return {"countries": countries}


@app.get("/meta/year-range", tags=["Meta"])
def meta_year_range():
    p = get_pipeline()
    if p.historical_df is None:
        return {"min_year": 2000, "max_year": 2024}
    years = p.historical_df[p.historical_df["Year"] > 0]["Year"]
    return {"min_year": int(years.min()), "max_year": int(years.max())}
