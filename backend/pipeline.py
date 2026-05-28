"""
pipeline.py
===========
Top-level orchestrator for the Disaster Intelligence System backend.

Usage
-----
    from pipeline import DisasterPipeline

    pipeline = DisasterPipeline(data_dir="data/")
    pipeline.run()          # trains on historical + fetches live
    pipeline.run_live_only()# only refresh live feed (model already loaded)

The pipeline exposes:
    pipeline.historical_df    — enriched historical DataFrame
    pipeline.live_df          — enriched live events DataFrame
    pipeline.model_artefacts  — {model, category_encoder, severity_encoder, …}
    pipeline.analytics        — analytics module (call functions directly)
"""

import logging
from pathlib import Path
from typing import Optional

import pandas as pd

import analytics
import data_loader
import feature_engineering as fe
import intelligence
import live_feeds
import ml_model

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)


class DisasterPipeline:
    """
    Encapsulates the full backend workflow.

    Parameters
    ----------
    data_dir  : Path to directory containing the six historical CSV files.
    model_dir : Path for saving / loading ML artefacts.
    """

    def __init__(
        self,
        data_dir:  str = "data/",
        model_dir: str = "models/",
    ) -> None:
        self.data_dir  = Path(data_dir)
        self.model_dir = Path(model_dir)

        self.historical_df:   Optional[pd.DataFrame] = None
        self.live_df:         Optional[pd.DataFrame] = None
        self.model_artefacts: Optional[dict]         = None

        # Severity normalisation bounds (derived from historical data)
        self._min_severity: float = 0.0
        self._max_severity: float = 1.0

        # Expose analytics module directly
        self.analytics = analytics

    # ── Historical Pipeline ───────────────────────────────────────────────────

    def build_historical(self) -> pd.DataFrame:
        """
        Load → engineer features → enrich with intelligence → return DataFrame.
        """
        logger.info("=== Building historical pipeline ===")

        raw = data_loader.load_historical_data(data_dir=self.data_dir)
        if raw.empty:
            logger.error("No historical data loaded — pipeline cannot continue.")
            raise RuntimeError("Historical data directory is empty or files are missing.")

        enriched, self._min_severity, self._max_severity = fe.apply_historical_features(raw)
        enriched = intelligence.enrich_dataframe(enriched)

        self.historical_df = enriched
        logger.info("Historical pipeline complete. %d rows.", len(enriched))
        return enriched

    # ── ML Training ───────────────────────────────────────────────────────────

    def train_model(self) -> dict:
        """
        Train the severity classifier on the prepared historical DataFrame.
        Saves artefacts to model_dir.
        """
        if self.historical_df is None:
            self.build_historical()

        logger.info("=== Training ML model ===")
        results = ml_model.train(self.historical_df)

        ml_model.save_artefacts(
            model=            results["model"],
            category_encoder= results["category_encoder"],
            severity_encoder= results["severity_encoder"],
            importance_df=    results["feature_importance_df"],
            model_dir=        self.model_dir,
        )

        self.model_artefacts = results
        logger.info(
            "Model trained. Accuracy: %.4f | CV: %.4f ± %.4f",
            results["metrics"]["accuracy"],
            results["metrics"]["cv_mean"],
            results["metrics"]["cv_std"],
        )
        return results

    def load_or_train_model(self) -> dict:
        """
        Try to load persisted artefacts; train fresh if any are missing.
        """
        artefacts = ml_model.load_artefacts(model_dir=self.model_dir)
        if artefacts is None:
            logger.info("No saved artefacts found — training from scratch.")
            return self.train_model()

        self.model_artefacts = artefacts
        logger.info("Loaded existing model artefacts from %s.", self.model_dir)
        return artefacts

    # ── Live Feed Pipeline ────────────────────────────────────────────────────

    def fetch_and_enrich_live(self) -> pd.DataFrame:
        """
        Fetch live events → preprocess → enrich with intelligence.
        Requires model artefacts to be loaded first.
        """
        if self.model_artefacts is None:
            logger.warning("Model artefacts not loaded — running load_or_train_model().")
            self.load_or_train_model()

        logger.info("=== Fetching live disaster events ===")
        raw_live = live_feeds.fetch_live_events()

        if raw_live.empty:
            logger.warning("Live feed returned no events.")
            self.live_df = raw_live
            return raw_live

        live = fe.preprocess_live_data(
            live_df=          raw_live,
            min_severity=     self._min_severity,
            max_severity=     self._max_severity,
            category_encoder= self.model_artefacts["category_encoder"],
        )
        live = intelligence.enrich_dataframe(live)

        self.live_df = live
        logger.info("Live pipeline complete. %d events.", len(live))
        return live

    # ── Convenience Methods ───────────────────────────────────────────────────

    def run(self) -> None:
        """
        Execute the full pipeline:
          1. Build historical features
          2. Load or train ML model
          3. Fetch and enrich live events
        """
        self.build_historical()
        self.load_or_train_model()
        self.fetch_and_enrich_live()
        logger.info("=== Full pipeline complete ===")

    def run_live_only(self) -> pd.DataFrame:
        """
        Refresh live events without retraining the model.
        Assumes historical pipeline has already been run once.
        """
        return self.fetch_and_enrich_live()

    # ── Intelligence Report ───────────────────────────────────────────────────

    def get_intelligence_report(self, event_row: pd.Series) -> dict:
        """
        Generate and return a full intelligence report for a single event row.
        """
        return intelligence.generate_full_intelligence_report(event_row)

    # ── Prediction ────────────────────────────────────────────────────────────

    def predict(self, features: dict) -> str:
        """
        Predict severity for a single event given a features dict.
        Keys should match config.ML_FEATURES (raw 'category' string is accepted).
        """
        if self.model_artefacts is None:
            raise RuntimeError("Model not loaded. Call load_or_train_model() first.")

        return ml_model.predict_severity(
            model=            self.model_artefacts["model"],
            category_encoder= self.model_artefacts["category_encoder"],
            severity_encoder= self.model_artefacts["severity_encoder"],
            features=         features,
        )

    def explain(self, event_row: pd.Series) -> str:
        """Return an XAI explanation string for a single event row."""
        if self.model_artefacts is None:
            raise RuntimeError("Model not loaded. Call load_or_train_model() first.")

        return ml_model.explain_prediction(
            row=           event_row,
            importance_df= self.model_artefacts["feature_importance_df"],
        )

    # ── Analytics Shortcuts ───────────────────────────────────────────────────

    def get_active_df(self, source: str = "historical") -> pd.DataFrame:
        """Return historical or live DataFrame depending on `source` argument."""
        if source == "live" and self.live_df is not None and not self.live_df.empty:
            return self.live_df
        return self.historical_df if self.historical_df is not None else pd.DataFrame()

    def summary_metrics(self, source: str = "historical") -> dict:
        return analytics.compute_summary_metrics(self.get_active_df(source))

    def map_data(self, source: str = "historical") -> pd.DataFrame:
        return analytics.get_map_data(self.get_active_df(source))

    def filtered_events(self, source: str = "historical", **kwargs) -> pd.DataFrame:
        return analytics.filter_events(self.get_active_df(source), **kwargs)
