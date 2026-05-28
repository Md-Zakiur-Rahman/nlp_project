"""
feature_engineering.py
=======================
Feature engineering for historical and live DataFrames.
All column references use the unified snake_case schema.
"""

import logging

import numpy as np
import pandas as pd

from config import (
    ALERTSCORE_TO_SEVERITY, PRIORITY_TO_EMERGENCY,
    SEVERITY_SOURCE_COLS, WILDFIRE_SEVERITY_SCALE,
)

logger = logging.getLogger(__name__)


# ── Coordinate + temporal cleanup ────────────────────────────────────────────

def _clean_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    for col in ("longitude", "latitude"):
        df[col] = pd.to_numeric(df.get(col, pd.Series(dtype=float)), errors="coerce")
    zero_mask = (df["longitude"] == 0) & (df["latitude"] == 0)
    df.loc[zero_mask, ["longitude", "latitude"]] = np.nan
    return df


def _extract_temporal(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure year/month/day columns exist from event_date."""
    df["event_date"] = pd.to_datetime(df.get("event_date"), errors="coerce")
    df["year"]  = df["event_date"].dt.year.fillna(0).astype(int)
    df["month"] = df["event_date"].dt.month.fillna(0).astype(int)
    df["day"]   = df["event_date"].dt.day.fillna(0).astype(int)
    return df


# ── Unified severity (historical) ────────────────────────────────────────────

def build_unified_severity(df: pd.DataFrame):
    df["unified_severity_value"] = np.nan
    for category, col_name in SEVERITY_SOURCE_COLS.items():
        if col_name not in df.columns:
            continue
        mask   = df["category"] == category
        values = df.loc[mask, col_name].fillna(0)
        if category == "Wildfire":
            values = values * WILDFIRE_SEVERITY_SCALE
        df.loc[mask, "unified_severity_value"] = values

    df["unified_severity_value"] = df["unified_severity_value"].fillna(0)
    min_v = df["unified_severity_value"].min()
    max_v = df["unified_severity_value"].max()
    rng   = max_v - min_v

    df["normalized_severity"] = (
        ((df["unified_severity_value"] - min_v) / rng) if rng != 0 else 0.0
    )
    return df, min_v, max_v


# ── Population / casualty estimations ────────────────────────────────────────

def estimate_population(severity: str) -> int:
    ranges = {
        "High":    (50_000, 150_000),
        "Medium":  (10_000,  50_000),
        "Unknown": ( 1_000,  10_000),
    }
    lo, hi = ranges.get(severity, (1_000, 10_000))
    return int(np.random.randint(lo, hi))


def estimate_casualties(row: pd.Series) -> int:
    category   = row.get("category", "Other")
    severity   = row.get("severity", "Low")
    intensity  = row.get("normalized_severity", 0)
    population = row.get("estimated_population", 0)

    base_ranges = {
        "High":    (0.03, 0.08),
        "Medium":  (0.01, 0.03),
        "Low":     (0.001, 0.01),
        "Unknown": (0.001, 0.01),
    }
    lo, hi = base_ranges.get(severity, (0.001, 0.01))
    base   = float(np.random.uniform(lo, hi))

    cat_multipliers = {
        "Earthquake": min(base * (1 + intensity * 2), 0.15),
        "Wildfire":   min(base * (0.5 + intensity),   0.03),
        "Flood":      min(base * (1 + intensity),      0.08),
        "Cyclone":    min(base * (1.2 + intensity),    0.10),
        "Volcano":    min(base * (1.5 + intensity * 3), 0.20),
        "Drought":    min(base * (0.2 + intensity / 2), 0.005),
    }
    rate = cat_multipliers.get(category, base)
    return int(population * rate)


def assign_priority(row: pd.Series) -> str:
    sev_scores = {"Low": 1, "Medium": 2, "High": 3, "Unknown": 1}
    boost      = sev_scores.get(row.get("severity", "Low"), 1)

    casualties = row.get("estimated_casualties", 0)
    intensity  = row.get("normalized_severity", 0)
    population = row.get("estimated_population", 0)
    category   = row.get("category", "Other")

    if casualties > 5_000: boost = max(boost, 3)
    elif casualties > 1_000: boost = max(boost, 2)

    cat_floors = {"Earthquake": 2, "Flood": 2, "Wildfire": 2, "Cyclone": 2, "Volcano": 3}
    boost = max(boost, cat_floors.get(category, 1))

    if intensity > 0.6 or population > 50_000:
        boost = max(boost, 3)

    return {3: "Critical", 2: "Important", 1: "Normal"}[min(boost, 3)]


# ── Historical full pipeline ──────────────────────────────────────────────────

def apply_historical_features(df: pd.DataFrame):
    df = _clean_coordinates(df)
    df = _extract_temporal(df)
    df = df.replace([-1, "-1"], np.nan)

    # If severity not yet set from alertscore, default Low
    if "severity" not in df.columns:
        df["severity"] = "Low"
    df["severity"] = df["severity"].fillna("Low")

    df, min_v, max_v = build_unified_severity(df)
    df["estimated_population"] = df["severity"].apply(estimate_population)
    df["estimated_casualties"] = df.apply(estimate_casualties, axis=1)
    df["priority_level"]       = df.apply(assign_priority, axis=1)
    df["emergency_level"]      = df["priority_level"].map(PRIORITY_TO_EMERGENCY)

    # ML feature column (needed by ml_model.py)
    from sklearn.preprocessing import LabelEncoder
    cat_enc = LabelEncoder()
    df["category_encoded"] = cat_enc.fit_transform(df["category"].astype(str))

    logger.info("Historical features applied. Shape: %s", df.shape)
    return df, min_v, max_v


# ── Live data feature engineering ────────────────────────────────────────────

def _live_risk_score(row: pd.Series) -> float:
    base = {"Wildfire": 45, "Volcano": 55, "Cyclone": 50, "Earthquake": 40, "Flood": 35, "Drought": 20}
    score = base.get(row.get("category", "Other"), 20)
    mag   = row.get("magnitude", 0) or 0
    if pd.notna(mag):
        score += 30 if mag > 50_000 else 20 if mag > 10_000 else 10
    if row.get("month", 0) in (5, 6, 7, 8):
        score += 15
    return score


def preprocess_live_data(
    live_df: pd.DataFrame,
    min_severity: float,
    max_severity: float,
    category_encoder,
) -> pd.DataFrame:
    if live_df.empty:
        return live_df

    df = live_df.copy()
    df = _clean_coordinates(df)
    df = _extract_temporal(df)
    df["magnitude"] = pd.to_numeric(df.get("magnitude"), errors="coerce").fillna(0)
    df["unified_severity_value"] = df["magnitude"]

    rng = max_severity - min_severity
    df["normalized_severity"] = (
        ((df["unified_severity_value"] - min_severity) / rng).clip(0, 1)
        if rng != 0 else 0.0
    )

    # Safe category encoding
    known = list(category_encoder.classes_)
    if "Other" not in known:
        
        category_encoder.classes_ = np.append(category_encoder.classes_, "Other")

    def _safe_encode(val):
        try:    return int(category_encoder.transform([val])[0])
        except: return int(category_encoder.transform(["Other"])[0])

    df["category_encoded"] = df["category"].apply(_safe_encode)

    df["risk_score"] = df.apply(_live_risk_score, axis=1)
    df["severity"]   = df["risk_score"].apply(
        lambda s: "High" if s >= 75 else "Medium" if s >= 45 else "Low"
    )

    def _est_pop(row):
        mag = max(row.get("magnitude", 1) or 1, 1_000)
        sev = row.get("severity", "Low")
        lo, hi = {"High": (3, 6), "Medium": (1.5, 3)}.get(sev, (0.5, 1.5))
        return int(mag * float(np.random.uniform(lo, hi)))

    df["estimated_population"] = df.apply(_est_pop, axis=1)
    df["estimated_casualties"] = df.apply(estimate_casualties, axis=1)
    df["priority_level"]       = df.apply(assign_priority, axis=1)
    df["emergency_level"]      = df["priority_level"].map(PRIORITY_TO_EMERGENCY)

    logger.info("Live features applied. %d events.", len(df))
    return df