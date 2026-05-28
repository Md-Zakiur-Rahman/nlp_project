"""
live_feeds.py
=============
Fetches, parses, and normalizes live disaster events from:
  - NASA EONET API  (v3)
  - GDACS RSS feed

Returns a single unified DataFrame that can be fed directly into the
intelligence and ML pipeline.
"""

import socket
import logging
from typing import Optional

import feedparser
import numpy as np
import pandas as pd
import requests

from config import (
    EONET_URL, GDACS_URL,
    EONET_FILTER_CATEGORIES, MAX_WILDFIRES_FROM_EONET,
    GDACS_CATEGORY_MAPPING, STANDARD_COLS,
)
from schema import normalize_schema, enforce_unified_cols

logger = logging.getLogger(__name__)


# ── Network Utilities ─────────────────────────────────────────────────────────

def _can_reach(host: str, port: int = 443, timeout: int = 4) -> bool:
    """Return True if the host is reachable on the given port."""
    try:
        socket.setdefaulttimeout(timeout)
        socket.create_connection((host, port))
        return True
    except OSError:
        return False


# ── NASA EONET ────────────────────────────────────────────────────────────────

def _fetch_eonet_raw() -> Optional[list]:
    """
    Hit the EONET v3 API and return raw event list, or None on failure.
    Applies wildfire cap and category filter before returning.
    """
    if not _can_reach("eonet.gsfc.nasa.gov"):
        logger.warning("EONET: host unreachable — skipping.")
        return None

    try:
        resp = requests.get(
            EONET_URL,
            headers={"User-Agent": "DisasterIntelligenceSystem/1.0"},
            params={"status": "open", "days": 60, "limit": 200},
            timeout=15,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        logger.error("EONET request failed: %s", exc)
        return None

    try:
        data = resp.json()
    except ValueError as exc:
        logger.error("EONET JSON decode error: %s", exc)
        return None

    if not isinstance(data.get("events"), list):
        logger.warning("EONET response missing 'events' list.")
        return None

    filtered, wildfire_count = [], 0
    for event in data["events"]:
        cats = event.get("categories", [])
        geom = event.get("geometry", [])
        if not cats or not geom:
            continue
        cat_title = cats[0].get("title", "")
        if cat_title not in EONET_FILTER_CATEGORIES:
            continue
        if cat_title == "Wildfires":
            if wildfire_count >= MAX_WILDFIRES_FROM_EONET:
                continue
            wildfire_count += 1
        filtered.append(event)

    logger.info("EONET: %d events after filtering.", len(filtered))
    return filtered


def _parse_eonet_events(raw_events: list) -> pd.DataFrame:
    """Convert raw EONET event dicts into a flat DataFrame."""
    rows = []
    for event in raw_events:
        title    = event.get("title", "Unknown")
        category = next(
            (c["title"] for c in event.get("categories", []) if c.get("title")),
            "Unknown",
        )
        lon = lat = date = magnitude = None
        for geo in reversed(event.get("geometry", [])):
            coords = geo.get("coordinates", [])
            if isinstance(coords, list) and len(coords) >= 2:
                lon, lat = coords[0], coords[1]
                date      = geo.get("date")
                magnitude = geo.get("magnitudeValue")
                break

        rows.append({
            "Title":     title,
            "Category":  category,
            "Longitude": lon,
            "Latitude":  lat,
            "Date":      date,
            "Magnitude": magnitude,
        })

    if not rows:
        return pd.DataFrame(columns=["Title", "Category", "Longitude", "Latitude", "Date", "Magnitude"])

    df = pd.DataFrame(rows)
    df = normalize_schema(df, source="eonet", data_source_tag="live")
    logger.info("EONET DataFrame: %d rows.", len(df))
    return df


def fetch_eonet() -> pd.DataFrame:
    """Public entry point: fetch and return normalized EONET events."""
    raw = _fetch_eonet_raw()
    if not raw:
        return pd.DataFrame(columns=STANDARD_COLS)
    return _parse_eonet_events(raw)


# ── GDACS ─────────────────────────────────────────────────────────────────────

def _categorize_gdacs_title(title: str) -> Optional[str]:
    """Infer disaster category from a GDACS RSS entry title."""
    t = title.lower()
    if "earthquake"   in t:                        return "Earthquake"
    if "flood"        in t:                        return "Flood"
    if "cyclone"      in t or "storm" in t:        return "Cyclone"
    if "volcano"      in t:                        return "Volcano"
    if "wildfire"     in t or "forest fire" in t:  return "Wildfire"
    if "drought"      in t:                        return "Drought"
    return None


def _fetch_gdacs_raw() -> list:
    """
    Fetch and parse the GDACS RSS feed. Returns a list of row dicts.
    """
    if not _can_reach("www.gdacs.org"):
        logger.warning("GDACS: host unreachable — skipping.")
        return []

    try:
        resp = requests.get(GDACS_URL, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as exc:
        logger.error("GDACS request failed: %s", exc)
        return []

    try:
        feed = feedparser.parse(resp.text)
    except Exception as exc:
        logger.error("GDACS feedparser error: %s", exc)
        return []

    rows = []
    for entry in feed.entries:
        title    = entry.get("title", "Unknown")
        category = _categorize_gdacs_title(title)
        if category is None:
            continue  # skip uncategorized

        country   = entry.get("gdacs_country", "Unknown")
        from_date = entry.get("published", None)

        try:
            lat = float(entry.get("geo_lat",  0) or 0)
            lon = float(entry.get("geo_long", 0) or 0)
        except (TypeError, ValueError):
            lat = lon = 0.0

        magnitude = 0.0
        try:
            sev = entry.get("gdacs_severity", {})
            if isinstance(sev, dict):
                magnitude = float(sev.get("value", 0) or 0)
        except (TypeError, ValueError):
            pass

        rows.append({
            "title":       title,
            "description": title,
            "category":    category,
            "country":     country,
            "fromdate":    from_date,
            "latitude":    lat,
            "longitude":   lon,
            "magnitude":   magnitude,
            "source_api":  "GDACS",
        })

    logger.info("GDACS: %d categorized events.", len(rows))
    return rows


def fetch_gdacs() -> pd.DataFrame:
    """Public entry point: fetch and return normalized GDACS events."""
    rows = _fetch_gdacs_raw()
    if not rows:
        return pd.DataFrame(columns=STANDARD_COLS)
    df = pd.DataFrame(rows)
    df = normalize_schema(df, source="gdacs", data_source_tag="live")
    df["source_api"] = "GDACS"
    return df


# ── Merge EONET + GDACS ────────────────────────────────────────────────────────

def fetch_live_events() -> pd.DataFrame:
    """
    Fetch both EONET and GDACS feeds, merge into a single deduplicated
    DataFrame sorted newest-first.

    Returns
    -------
    pd.DataFrame  (empty with STANDARD_COLS if both APIs fail)
    """
    eonet_df = fetch_eonet()
    gdacs_df = fetch_gdacs()

    eonet_aligned = enforce_unified_cols(eonet_df, "EONET")
    gdacs_aligned = enforce_unified_cols(gdacs_df, "GDACS")

    combined = pd.concat([eonet_aligned, gdacs_aligned], ignore_index=True)

    if combined.empty:
        logger.warning("Both EONET and GDACS returned empty — no live events.")
        return combined

    # Deduplicate on description + date + category
    combined = (
        combined
        .sort_values("event_date", ascending=False)
        .drop_duplicates(subset=["description", "event_date", "category"])
        .reset_index(drop=True)
    )

    logger.info("Unified live feed: %d unique events.", len(combined))
    return combined
