"""
map_utils.py
============
Produces lightweight, map-ready data for the frontend.

Public functions
----------------
get_map_markers(df)     → list of dicts (one per valid-coordinate event)
get_map_summary(df)     → dict (category + severity breakdown for map legend)
"""

import logging
from typing import Optional

import pandas as pd

from schema import SEVERITY_COLOURS

logger = logging.getLogger(__name__)

# Category display icons (emoji — works in all frontends)
CATEGORY_ICONS = {
    "Earthquake": "🌍",
    "Flood":      "🌊",
    "Wildfire":   "🔥",
    "Cyclone":    "🌀",
    "Volcano":    "🌋",
    "Drought":    "☀️",
    "Other":      "⚠️",
}


def get_map_markers(df: pd.DataFrame) -> list:
    """
    Return a list of lightweight marker dicts for map rendering.
    Only includes events with valid coordinates.
    Each marker contains enough info for a popup + styling without
    sending the full DataFrame row.

    Fields per marker
    -----------------
    event_id, title, category, severity, country, priority_level,
    estimated_population, estimated_casualties, latitude, longitude,
    event_date, severity_colour, category_icon, marker_radius,
    source_api, data_source, executive_summary (truncated)
    """
    if df is None or df.empty:
        return []

    map_df = df.dropna(subset=["latitude", "longitude"]).copy()
    map_df = map_df[
        map_df["latitude"].between(-90, 90) &
        map_df["longitude"].between(-180, 180)
    ]

    if map_df.empty:
        return []

    # Marker radius: proportional to population, capped
    def _radius(pop):
        try:
            return min(6 + int(pop or 0) // 20_000, 20)
        except Exception:
            return 6

    markers = []
    for _, row in map_df.iterrows():
        summary = str(row.get("executive_summary") or "")
        # Truncate executive summary to first 300 chars for popup
        popup_summary = summary[:300] + "…" if len(summary) > 300 else summary

        markers.append({
            "event_id":             row.get("event_id", ""),
            "title":                str(row.get("title", "Unknown Event")),
            "category":             str(row.get("category", "Other")),
            "severity":             str(row.get("severity", "Low")),
            "country":              str(row.get("country", "Unknown")),
            "priority_level":       str(row.get("priority_level", "Normal")),
            "estimated_population": int(row.get("estimated_population", 0) or 0),
            "estimated_casualties": int(row.get("estimated_casualties", 0) or 0),
            "latitude":             float(row["latitude"]),
            "longitude":            float(row["longitude"]),
            "event_date":           str(row["event_date"]) if pd.notna(row.get("event_date")) else None,
            "severity_colour":      SEVERITY_COLOURS.get(str(row.get("severity", "Low")), "#888888"),
            "category_icon":        CATEGORY_ICONS.get(str(row.get("category", "Other")), "⚠️"),
            "marker_radius":        _radius(row.get("estimated_population", 0)),
            "source_api":           str(row.get("source_api", "")),
            "data_source":          str(row.get("data_source", "")),
            "popup_summary":        popup_summary,
        })

    logger.debug("get_map_markers: %d valid markers.", len(markers))
    return markers


def get_map_summary(df: pd.DataFrame) -> dict:
    """Return category + severity counts for the map legend."""
    if df is None or df.empty:
        return {"by_severity": {}, "by_category": {}, "total_markers": 0}

    valid = df.dropna(subset=["latitude", "longitude"])
    return {
        "total_markers": len(valid),
        "by_severity":   valid["severity"].value_counts().to_dict(),
        "by_category":   valid["category"].value_counts().to_dict(),
    }