"""
schema.py
=========
Unified schema normalization for ALL data sources.

Rules
-----
- All column names are snake_case
- event_id format: {CATEGORY_CODE}_{ZERO_PADDED_INDEX}  e.g. EQ_0001
- Every field in UNIFIED_FIELDS is guaranteed to exist after normalize()
- Historical + live data are identical in structure after this pass
"""

import hashlib
import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Canonical column names (ALL snake_case) ───────────────────────────────────

UNIFIED_FIELDS = [
    "event_id",
    "title",
    "description",
    "category",
    "country",
    "severity",
    "priority_level",
    "latitude",
    "longitude",
    "event_date",
    "year",
    "month",
    "day",
    "estimated_population",
    "estimated_casualties",
    "magnitude",
    "resources",
    "response_plan",
    "executive_summary",
    "source_api",
    "severity_colour",
    "data_source",
]

# Category code prefixes for event_id generation
CATEGORY_CODES = {
    "Earthquake": "EQ",
    "Flood":      "FL",
    "Wildfire":   "WF",
    "Cyclone":    "CY",
    "Volcano":    "VO",
    "Drought":    "DR",
    "Other":      "OT",
}

SEVERITY_COLOURS = {
    "High":    "#FF4444",
    "Medium":  "#FFA500",
    "Low":     "#44AA44",
    "Unknown": "#888888",
}


# ── Source-specific rename maps ───────────────────────────────────────────────

_EONET_RENAMES = {
    "Title":     "title",
    "Category":  "category",
    "Longitude": "longitude",
    "Latitude":  "latitude",
    "Date":      "event_date",
    "Magnitude": "magnitude",
}

_GDACS_RENAMES = {
    "title":          "title",
    "event_type":     "category",
    "from_date":      "event_date",
    "severity_value": "magnitude",
}

_HISTORICAL_RENAMES = {
    # description → title + description (handled below)
    "description": "title",
    "fromdate":    "event_date",
    "Severity":         "severity",
    "Priority_Level":   "priority_level",
    "Estimated_Population": "estimated_population",
    "Estimated_Casualties": "estimated_casualties",
    "Emergency_Level":  "emergency_level",
}


# ── Public normalize function ─────────────────────────────────────────────────

def normalize_schema(
    df: pd.DataFrame,
    source: str = "historical",
    data_source_tag: str = "historical",
) -> pd.DataFrame:
    """
    Normalize any raw DataFrame into the unified snake_case schema.

    Parameters
    ----------
    df              : Raw DataFrame from any source.
    source          : "historical" | "eonet" | "gdacs"
    data_source_tag : Value for the data_source column.

    Returns
    -------
    DataFrame with all UNIFIED_FIELDS guaranteed present.
    """
    df = df.copy()

    # ── Source renames ─────────────────────────────────────────────────────────
    if source == "eonet":
        df = df.rename(columns=_EONET_RENAMES)
    elif source == "gdacs":
        df = df.rename(columns=_GDACS_RENAMES)
    else:
        df = df.rename(columns=_HISTORICAL_RENAMES)

    # ── Ensure title and description both exist ────────────────────────────────
    if "title" not in df.columns and "description" in df.columns:
        df["title"] = df["description"]
    elif "title" in df.columns and "description" not in df.columns:
        df["description"] = df["title"]
    elif "title" not in df.columns:
        df["title"] = "Unnamed Event"
        df["description"] = "No description available."

    df["title"]       = df["title"].fillna("Unnamed Event").astype(str)
    df["description"] = df["description"].fillna(df["title"]).astype(str)

    # ── Coerce core types ──────────────────────────────────────────────────────
    df["category"] = df.get("category", pd.Series("Unknown", index=df.index)).fillna("Unknown").astype(str)
    df["country"]  = df.get("country",  pd.Series("Unknown", index=df.index)).fillna("Unknown").astype(str)
    df["severity"] = df.get("severity", pd.Series("Low",     index=df.index)).fillna("Low").astype(str)
    df["priority_level"] = df.get("priority_level", pd.Series("Normal", index=df.index)).fillna("Normal").astype(str)
    df["source_api"]     = df.get("source_api",     pd.Series(data_source_tag, index=df.index)).fillna(data_source_tag).astype(str)
    df["data_source"]    = data_source_tag

    # ── Numeric fields ─────────────────────────────────────────────────────────
    # Use Series defaults so missing columns never collapse to scalar values.
    df["latitude"]  = pd.to_numeric(df.get("latitude", pd.Series(np.nan, index=df.index)), errors="coerce")
    df["longitude"] = pd.to_numeric(df.get("longitude", pd.Series(np.nan, index=df.index)), errors="coerce")
    df["magnitude"] = pd.to_numeric(df.get("magnitude", pd.Series(np.nan, index=df.index)), errors="coerce")
    df["estimated_population"] = (
        pd.to_numeric(df.get("estimated_population", pd.Series(0, index=df.index)), errors="coerce")
        .fillna(0)
        .astype(int)
    )
    df["estimated_casualties"] = (
        pd.to_numeric(df.get("estimated_casualties", pd.Series(0, index=df.index)), errors="coerce")
        .fillna(0)
        .astype(int)
    )

    # Replace (0, 0) coordinate placeholders with NaN
    zero_mask = (df["longitude"] == 0) & (df["latitude"] == 0)
    df.loc[zero_mask, ["longitude", "latitude"]] = np.nan

    # ── Temporal fields ────────────────────────────────────────────────────────
    date_col = "event_date" if "event_date" in df.columns else df.get("fromdate")
    df["event_date"] = pd.to_datetime(df.get("event_date", pd.Series(dtype="object")), errors="coerce", utc=True)
    df["event_date"] = df["event_date"].dt.tz_localize(None)
    df["year"]  = df["event_date"].dt.year.fillna(0).astype(int)
    df["month"] = df["event_date"].dt.month.fillna(0).astype(int)
    df["day"]   = df["event_date"].dt.day.fillna(0).astype(int)

    # ── Intelligence fields (filled in later by intelligence.py) ──────────────
    for col in ("resources", "response_plan", "executive_summary"):
        if col not in df.columns:
            df[col] = None

    # ── Severity colour ────────────────────────────────────────────────────────
    df["severity_colour"] = df["severity"].map(SEVERITY_COLOURS).fillna("#888888")

    # ── Generate event_id ──────────────────────────────────────────────────────
    df = _assign_event_ids(df)

    # ── Final reindex to guarantee all fields ─────────────────────────────────
    for col in UNIFIED_FIELDS:
        if col not in df.columns:
            df[col] = None

    return df[UNIFIED_FIELDS + [c for c in df.columns if c not in UNIFIED_FIELDS]]


def _assign_event_ids(df: pd.DataFrame) -> pd.DataFrame:
    """
    Assign stable, unique event IDs in format CATEGORY_CODE_ZEROPADDED.
    e.g. EQ_0001, FL_0042, WF_0003

    Stability: same description + date + category → same ID (hash-based).
    """
    def _make_id(row, idx: int) -> str:
        code = CATEGORY_CODES.get(row.get("category", "Other"), "OT")
        # Use hash of (title + event_date) for stability, fall back to index
        raw = f"{row.get('title', '')}{row.get('event_date', idx)}"
        h   = int(hashlib.md5(raw.encode()).hexdigest(), 16) % 99999
        return f"{code}_{h:05d}"

    df["event_id"] = [_make_id(row, i) for i, row in enumerate(df.to_dict("records"))]
    return df


def enforce_unified_cols(df: pd.DataFrame, source_tag: str) -> pd.DataFrame:
    """Reindex to UNIFIED_FIELDS, filling gaps, and tag source."""
    if "source_api" not in df.columns:
        df["source_api"] = source_tag
    if "data_source" not in df.columns:
        df["data_source"] = source_tag
    for col in UNIFIED_FIELDS:
        if col not in df.columns:
            df[col] = None
    return df
