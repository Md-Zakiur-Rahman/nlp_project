"""
live_monitor.py
===============
Fetches EONET + GDACS, normalizes to unified schema, deduplicates.
Public function: fetch_live_events() -> pd.DataFrame
"""

import logging
import socket
from typing import Optional

import feedparser
import numpy as np
import pandas as pd
import requests

from config import (
    EONET_URL, GDACS_URL,
    EONET_FILTER_CATEGORIES, MAX_WILDFIRES_FROM_EONET,
)
from schema import normalize_schema, enforce_unified_cols, UNIFIED_FIELDS

logger = logging.getLogger(__name__)


def _can_reach(host: str, port: int = 443, timeout: int = 4) -> bool:
    try:
        socket.setdefaulttimeout(timeout)
        socket.create_connection((host, port))
        return True
    except OSError:
        return False


# ── NASA EONET ────────────────────────────────────────────────────────────────

def _fetch_eonet() -> pd.DataFrame:
    if not _can_reach("eonet.gsfc.nasa.gov"):
        logger.warning("EONET: unreachable.")
        return pd.DataFrame(columns=UNIFIED_FIELDS)

    try:
        resp = requests.get(
            EONET_URL,
            headers={"User-Agent": "DisasterIntelligenceSystem/2.0"},
            params={"status": "open", "days": 60, "limit": 200},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        logger.error("EONET fetch error: %s", exc)
        return pd.DataFrame(columns=UNIFIED_FIELDS)

    if not isinstance(data.get("events"), list):
        return pd.DataFrame(columns=UNIFIED_FIELDS)

    rows = []
    wildfire_count = 0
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

        lon = lat = event_date = magnitude = None
        for geo in reversed(geom):
            coords = geo.get("coordinates", [])
            if isinstance(coords, list) and len(coords) >= 2:
                lon, lat  = coords[0], coords[1]
                event_date = geo.get("date")
                magnitude  = geo.get("magnitudeValue")
                break

        rows.append({
            "Title":     event.get("title", "Unknown"),
            "Category":  cat_title,
            "Longitude": lon,
            "Latitude":  lat,
            "Date":      event_date,
            "Magnitude": magnitude,
            "source_api": "EONET",
        })

    if not rows:
        return pd.DataFrame(columns=UNIFIED_FIELDS)

    df = pd.DataFrame(rows)
    df = normalize_schema(df, source="eonet", data_source_tag="live")
    logger.info("EONET: %d events fetched.", len(df))
    return df


# ── GDACS ─────────────────────────────────────────────────────────────────────

def _categorize_gdacs(title: str) -> Optional[str]:
    t = title.lower()
    if "earthquake"            in t: return "Earthquake"
    if "flood"                 in t: return "Flood"
    if "cyclone" or "storm"    in t: return "Cyclone"
    if "volcano"               in t: return "Volcano"
    if "wildfire" or "forest fire" in t: return "Wildfire"
    if "drought"               in t: return "Drought"
    return None


def _fetch_gdacs() -> pd.DataFrame:
    if not _can_reach("www.gdacs.org"):
        logger.warning("GDACS: unreachable.")
        return pd.DataFrame(columns=UNIFIED_FIELDS)

    try:
        resp = requests.get(GDACS_URL, timeout=15)
        resp.raise_for_status()
        feed = feedparser.parse(resp.text)
    except Exception as exc:
        logger.error("GDACS fetch error: %s", exc)
        return pd.DataFrame(columns=UNIFIED_FIELDS)

    rows = []
    for entry in feed.entries:
        title    = entry.get("title", "Unknown")
        category = _categorize_gdacs(title)
        if category is None:
            continue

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
            "country":     entry.get("gdacs_country", "Unknown"),
            "event_date":  entry.get("published"),
            "latitude":    lat,
            "longitude":   lon,
            "magnitude":   magnitude,
            "source_api":  "GDACS",
        })

    if not rows:
        return pd.DataFrame(columns=UNIFIED_FIELDS)

    df = pd.DataFrame(rows)
    df = normalize_schema(df, source="gdacs", data_source_tag="live")
    logger.info("GDACS: %d events fetched.", len(df))
    return df


# ── Public API ────────────────────────────────────────────────────────────────

def fetch_live_events() -> pd.DataFrame:
    """
    Fetch EONET + GDACS, merge, deduplicate, return unified DataFrame.
    Returns empty DataFrame (with correct columns) if both APIs fail.
    """
    eonet_df = _fetch_eonet()
    gdacs_df = _fetch_gdacs()

    eonet_aligned = enforce_unified_cols(eonet_df, "EONET")
    gdacs_aligned = enforce_unified_cols(gdacs_df, "GDACS")

    combined = pd.concat([eonet_aligned, gdacs_aligned], ignore_index=True)

    if combined.empty:
        logger.warning("Both EONET and GDACS returned empty.")
        return combined

    combined = (
        combined
        .sort_values("event_date", ascending=False)
        .drop_duplicates(subset=["title", "event_date", "category"])
        .reset_index(drop=True)
    )

    logger.info("Live feed: %d unique events after dedup.", len(combined))
    return combined