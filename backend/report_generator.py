"""
report_generator.py
===================
Public entry point for generating per-event intelligence reports.
Wraps intelligence.py with lazy generation and caching support.

Public function
---------------
generate_event_report(row)     → dict
generate_report_by_id(event_id, df) → dict | None
"""

import logging

import pandas as pd

from intelligence import generate_event_report as _generate

logger = logging.getLogger(__name__)


def generate_event_report(row: pd.Series) -> dict:
    """
    Generate and return a complete operational intelligence report for a single event.

    Parameters
    ----------
    row : A single row from any enriched DataFrame (historical or live).
          Must have at minimum: category, severity, country, priority_level.

    Returns
    -------
    dict with keys:
        event_id, title, category, severity, priority_level, country,
        estimated_population, estimated_casualties, latitude, longitude,
        executive_summary, response_plan, resources,
        infrastructure_risks, operational_timeline,
        humanitarian_needs, containment_notes
    """
    return _generate(row)


def generate_report_by_id(event_id: str, df: pd.DataFrame) -> dict | None:
    """
    Look up an event by event_id and generate its full report.

    Parameters
    ----------
    event_id : e.g. "EQ_04521"
    df       : The enriched DataFrame to search in.

    Returns
    -------
    Report dict, or None if event_id not found.
    """
    if df is None or df.empty or "event_id" not in df.columns:
        return None

    matches = df[df["event_id"] == event_id]
    if matches.empty:
        logger.warning("generate_report_by_id: event_id %s not found.", event_id)
        return None

    return _generate(matches.iloc[0])