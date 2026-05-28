"""
data_loader.py
==============
Loads the six historical disaster CSVs and returns a combined,
schema-normalized DataFrame ready for feature engineering.
"""

import logging
from pathlib import Path
from typing import Union

import numpy as np
import pandas as pd

from schema import normalize_schema

logger = logging.getLogger(__name__)

DEFAULT_FILES = {
    "drought":     "Drought_clean.csv",
    "earthquake":  "Earthquake_clean.csv",
    "eruption":    "Eruption_clean.csv",
    "flood":       "Flood_clean.csv",
    "forest_fire": "Forest_Fires_clean.csv",
    "cyclone":     "Tropical_Cyclone_clean.csv",
}


def _load_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        logger.warning("Missing file: %s", path)
        return None
    df = pd.read_csv(path)
    df.columns = df.columns.str.lower()
    return df


def _fix_drought(df):    df["category"] = "Drought";    return df
def _fix_earthquake(df): df = df.drop(columns=["capacity"], errors="ignore"); df["category"] = "Earthquake"; return df
def _fix_forest_fire(df): df["category"] = "Wildfire";  return df


def _fix_eruption(df):
    if "severity" in df.columns and df["severity"].fillna(0).eq(0).all():
        df = df.drop(columns=["severity"])
    df["category"] = "Volcano"
    return df


def _fix_flood(df):
    df = df.drop(columns=["unnamed: 0"], errors="ignore")
    for col in ("longitude", "latitude"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "longitude" in df.columns and "latitude" in df.columns:
        zero_mask = (df["longitude"] == 0) & (df["latitude"] == 0)
        df.loc[zero_mask, ["longitude", "latitude"]] = np.nan
    df["category"] = "Flood"
    return df


def _fix_cyclone(df):
    if "exposed countries" in df.columns and "country" not in df.columns:
        df["country"] = (
            df["exposed countries"].astype(str).str.split(",").str[0].str.strip()
        )
    if "category" in df.columns:
        df = df.rename(columns={"category": "cyclone_intensity"})
    df["category"] = "Cyclone"
    return df


def _common_fixes(df: pd.DataFrame) -> pd.DataFrame:
    if "alertlevel" in df.columns:
        df["alertlevel"] = df["alertlevel"].astype(str).str.strip().str.capitalize()
    df = df.replace([-1, "-1"], np.nan)
    for col in ("people affected", "exposed population", "death"):
        if col in df.columns:
            df[col] = df[col].replace(0, np.nan)
    if "country" not in df.columns:
        df["country"] = "Unknown"
    df["country"] = df["country"].fillna("Unknown")
    return df


def load_historical_data(data_dir: Union[str, Path] = ".") -> pd.DataFrame:
    """
    Load, fix, and combine all six historical CSVs.
    Returns a schema-normalized DataFrame (snake_case, unified fields).
    """
    data_dir = Path(data_dir)
    loaders  = {
        "drought":     _fix_drought,
        "earthquake":  _fix_earthquake,
        "eruption":    _fix_eruption,
        "flood":       _fix_flood,
        "forest_fire": _fix_forest_fire,
        "cyclone":     _fix_cyclone,
    }

    frames = []
    for key, fix_fn in loaders.items():
        df = _load_csv(data_dir / DEFAULT_FILES[key])
        if df is None:
            continue
        df = fix_fn(df)
        df = _common_fixes(df)
        df = df.loc[:, ~df.columns.duplicated()]

        # Map alertscore → severity string before normalization
        if "alertscore" in df.columns:
            score_map = {1: "Low", 2: "Medium", 3: "High"}
            df["severity"] = df["alertscore"].map(score_map).fillna("Unknown")

        frames.append(df)

    if not frames:
        logger.error("No historical datasets loaded.")
        return pd.DataFrame()

    combined = pd.concat(frames, ignore_index=True)
    combined = normalize_schema(combined, source="historical", data_source_tag="historical")

    logger.info("Historical data: %d rows loaded.", len(combined))
    return combined