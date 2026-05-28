"""
filters.py
==========
Centralized filtering for all frontend pages.
All filter logic lives here — frontend just passes parameters.

Public function: apply_filters(df, **kwargs) -> pd.DataFrame
"""

import logging
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)


def apply_filters(
    df: pd.DataFrame,
    categories:   Optional[list] = None,
    severities:   Optional[list] = None,
    countries:    Optional[list] = None,
    sources:      Optional[list] = None,
    year_range:   Optional[tuple] = None,
    month_range:  Optional[tuple] = None,
    search_query: Optional[str]  = None,
) -> pd.DataFrame:
    """
    Apply all supported filters to a DataFrame.

    Parameters
    ----------
    categories   : e.g. ["Earthquake", "Flood"]
    severities   : e.g. ["High", "Medium"]
    countries    : e.g. ["Japan", "India"]
    sources      : e.g. ["EONET", "GDACS", "historical"]
    year_range   : (min_year, max_year) inclusive
    month_range  : (min_month, max_month) inclusive
    search_query : Free-text match against title + description

    Returns
    -------
    Filtered DataFrame, reset index.
    """
    if df is None or df.empty:
        return df

    result = df.copy()

    if categories:
        result = result[result["category"].isin(categories)]

    if severities:
        result = result[result["severity"].isin(severities)]

    if countries:
        result = result[result["country"].isin(countries)]

    if sources:
        if "source_api" in result.columns:
            result = result[result["source_api"].isin(sources)]
        elif "data_source" in result.columns:
            result = result[result["data_source"].isin(sources)]

    if year_range and "year" in result.columns:
        lo, hi = year_range
        result = result[(result["year"] >= lo) & (result["year"] <= hi)]

    if month_range and "month" in result.columns:
        lo, hi = month_range
        result = result[result["month"].between(lo, hi)]

    if search_query and search_query.strip():
        q = search_query.strip().lower()
        mask = pd.Series(False, index=result.index)
        for col in ("title", "description", "country", "category"):
            if col in result.columns:
                mask |= result[col].astype(str).str.lower().str.contains(q, na=False)
        result = result[mask]

    logger.debug("apply_filters: %d → %d rows", len(df), len(result))
    return result.reset_index(drop=True)