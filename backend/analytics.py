"""
analytics.py
============
Pure data functions that return chart-ready DataFrames and summary dicts.
No plotting libraries. All column references use unified snake_case schema.

Public functions
----------------
get_dashboard_summary(df)          → dict  (KPI cards)
category_distribution(df)          → DataFrame
severity_distribution(df)          → DataFrame
priority_distribution(df)          → DataFrame
events_by_year(df)                 → DataFrame
events_by_month(df)                → DataFrame
category_by_year(df)               → DataFrame
top_countries(df, n)               → DataFrame
humanitarian_impact(df)            → DataFrame
live_event_metrics(df)             → dict
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def get_dashboard_summary(df: pd.DataFrame) -> dict:
    """
    Return a flat dict of high-level KPI metrics.
    All keys are snake_case and frontend-ready.
    """
    if df is None or df.empty:
        return {
            "total_events": 0, "total_pop_affected": 0,
            "total_casualties": 0, "critical_events": 0,
            "high_severity_events": 0, "unique_countries": 0,
            "unique_categories": 0, "latest_event_date": None,
        }

    return {
        "total_events":         int(len(df)),
        "total_pop_affected":   int(df["estimated_population"].sum()),
        "total_casualties":     int(df["estimated_casualties"].sum()),
        "critical_events":      int((df["priority_level"] == "Critical").sum()),
        "high_severity_events": int((df["severity"] == "High").sum()),
        "unique_countries":     int(df["country"].nunique()) if "country" in df.columns else 0,
        "unique_categories":    int(df["category"].nunique()),
        "latest_event_date":    (
            df["event_date"].dropna().max().isoformat()
            if "event_date" in df.columns and not df["event_date"].dropna().empty
            else None
        ),
    }


def category_distribution(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["category", "count"])
    result = df["category"].value_counts().reset_index()
    result.columns = ["category", "count"]
    return result


def severity_distribution(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["severity", "count"])
    result = (
        df["severity"]
        .value_counts()
        .reindex(["High", "Medium", "Low", "Unknown"], fill_value=0)
        .reset_index()
    )
    result.columns = ["severity", "count"]
    return result


def priority_distribution(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["priority_level", "count"])
    result = (
        df["priority_level"]
        .value_counts()
        .reindex(["Critical", "Important", "Normal"], fill_value=0)
        .reset_index()
    )
    result.columns = ["priority_level", "count"]
    return result


def events_by_year(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "year" not in df.columns:
        return pd.DataFrame(columns=["year", "event_count", "total_casualties", "total_population"])
    result = (
        df[df["year"] > 0]
        .groupby("year")
        .agg(
            event_count      =("category", "count"),
            total_casualties =("estimated_casualties", "sum"),
            total_population =("estimated_population", "sum"),
        )
        .reset_index()
        .sort_values("year")
    )
    return result


def events_by_month(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "month" not in df.columns:
        return pd.DataFrame(columns=["month", "event_count"])
    result = (
        df[df["month"] > 0]
        .groupby("month")
        .agg(event_count=("category", "count"))
        .reindex(range(1, 13), fill_value=0)
        .reset_index()
    )
    result.columns = ["month", "event_count"]
    return result


def category_by_year(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["year", "category", "count"])
    result = (
        df[df["year"] > 0]
        .groupby(["year", "category"])
        .size()
        .reset_index(name="count")
        .sort_values(["year", "category"])
    )
    return result


def top_countries(df: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    if df is None or df.empty or "country" not in df.columns:
        return pd.DataFrame(columns=["country", "event_count"])
    result = (
        df[df["country"] != "Unknown"]
        .groupby("country")
        .agg(
            event_count      =("category", "count"),
            total_casualties =("estimated_casualties", "sum"),
            total_population =("estimated_population", "sum"),
        )
        .reset_index()
        .sort_values("event_count", ascending=False)
        .head(n)
    )
    return result


def humanitarian_impact(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    result = (
        df.groupby("category")
        .agg(
            total_population =("estimated_population", "sum"),
            total_casualties =("estimated_casualties", "sum"),
            event_count      =("category", "count"),
        )
        .reset_index()
    )
    result["casualty_rate"] = (
        result["total_casualties"] / result["total_population"].replace(0, np.nan)
    ).round(4)
    return result.sort_values("total_casualties", ascending=False)


def live_event_metrics(df: pd.DataFrame) -> dict:
    """Metrics specifically for the Live Monitoring page."""
    base = get_dashboard_summary(df)
    if df is None or df.empty:
        return {**base, "eonet_count": 0, "gdacs_count": 0, "active_categories": []}

    source_counts = df["source_api"].value_counts().to_dict() if "source_api" in df.columns else {}
    active_cats   = df["category"].unique().tolist()

    return {
        **base,
        "eonet_count":       int(source_counts.get("EONET", 0)),
        "gdacs_count":       int(source_counts.get("GDACS", 0)),
        "active_categories": active_cats,
    }


# Backward-compatible API expected by main.py / pipeline.py
def compute_summary_metrics(df: pd.DataFrame) -> dict:
    return get_dashboard_summary(df)


def top_countries_by_events(df: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    return top_countries(df, n=n)


def humanitarian_impact_summary(df: pd.DataFrame) -> pd.DataFrame:
    return humanitarian_impact(df)


def get_map_data(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    out["latitude"] = pd.to_numeric(out.get("latitude"), errors="coerce")
    out["longitude"] = pd.to_numeric(out.get("longitude"), errors="coerce")
    out = out[out["latitude"].notna() & out["longitude"].notna()]
    return out.reset_index(drop=True)


def filter_events(
    df: pd.DataFrame,
    categories=None,
    severities=None,
    countries=None,
    year_range=None,
    search_query=None,
) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()

    out = df.copy()

    if categories:
        out = out[out["category"].isin(categories)]

    if severities:
        sev_col = "severity" if "severity" in out.columns else ("Severity" if "Severity" in out.columns else None)
        if sev_col:
            out = out[out[sev_col].isin(severities)]

    if countries and "country" in out.columns:
        out = out[out["country"].isin(countries)]

    if year_range:
        y0, y1 = year_range
        year_col = "year" if "year" in out.columns else ("Year" if "Year" in out.columns else None)
        if year_col:
            out = out[(out[year_col] >= y0) & (out[year_col] <= y1)]

    if search_query:
        q = str(search_query).strip().lower()
        if q:
            t = out.get("title", pd.Series("", index=out.index)).astype(str).str.lower()
            d = out.get("description", pd.Series("", index=out.index)).astype(str).str.lower()
            c = out.get("country", pd.Series("", index=out.index)).astype(str).str.lower()
            out = out[t.str.contains(q, na=False) | d.str.contains(q, na=False) | c.str.contains(q, na=False)]

    return out.reset_index(drop=True)
