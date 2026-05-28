"""
ml_model.py
===========
Encapsulates the Random Forest severity classifier:
  - Training
  - Evaluation & cross-validation
  - Persistence (save / load)
  - Batch and single-row prediction
  - Explainable AI (feature-importance-based natural-language explanation)
"""

import calendar
import logging
from pathlib import Path
from typing import Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import LabelEncoder

from config import ML_FEATURES

logger = logging.getLogger(__name__)

# Default paths for persisted artefacts
MODEL_PATH    = Path("models/disaster_prediction_model.pkl")
CAT_ENC_PATH  = Path("models/category_encoder.pkl")
SEV_ENC_PATH  = Path("models/severity_encoder.pkl")
IMP_DF_PATH   = Path("models/feature_importance.pkl")


# ── Training ──────────────────────────────────────────────────────────────────

def _encode_features(
    df: pd.DataFrame,
) -> Tuple[pd.DataFrame, LabelEncoder, LabelEncoder]:
    """
    Encode 'category' and 'Severity' columns and return the modified DataFrame
    together with the two fitted encoders.
    """
    df = df.copy()
    df["category"] = df["category"].astype(str)
    df["Severity"]  = df["Severity"].astype(str)

    cat_enc = LabelEncoder()
    sev_enc = LabelEncoder()

    df["Category_Encoded"] = cat_enc.fit_transform(df["category"])
    df["Severity_Encoded"]  = sev_enc.fit_transform(df["Severity"])
    return df, cat_enc, sev_enc


def _ensure_legacy_training_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Backfill legacy model-training columns from current snake_case schema.
    This keeps ML code compatible while the rest of the backend migrates.
    """
    df = df.copy()

    if "Severity" not in df.columns and "severity" in df.columns:
        df["Severity"] = df["severity"]
    if "Year" not in df.columns and "year" in df.columns:
        df["Year"] = df["year"]
    if "Month" not in df.columns and "month" in df.columns:
        df["Month"] = df["month"]
    if "Day" not in df.columns and "day" in df.columns:
        df["Day"] = df["day"]
    if "normalized_unified_severity_value" not in df.columns:
        if "normalized_severity" in df.columns:
            df["normalized_unified_severity_value"] = df["normalized_severity"]
        else:
            df["normalized_unified_severity_value"] = 0.0

    return df


def train(
    df: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = 42,
    n_estimators: int = 100,
) -> dict:
    """
    Train a Random Forest classifier on the preprocessed historical DataFrame.

    Parameters
    ----------
    df            : Fully engineered historical DataFrame.
    test_size     : Fraction of data held out for evaluation.
    random_state  : Reproducibility seed.
    n_estimators  : Number of trees in the forest.

    Returns
    -------
    dict containing:
        model           : Fitted RandomForestClassifier
        category_encoder: Fitted LabelEncoder for categories
        severity_encoder: Fitted LabelEncoder for severity labels
        feature_importance_df : pd.DataFrame ranked by importance
        metrics         : dict with accuracy, cv_mean, cv_std
        classification_report : str
        confusion_matrix : np.ndarray (normalised)
    """
    df = _ensure_legacy_training_columns(df)

    # Drop rows where required raw features are NaN.
    # Category_Encoded is created later by _encode_features().
    required_cols = [
        "category",
        "latitude",
        "longitude",
        "Year",
        "Month",
        "Day",
        "normalized_unified_severity_value",
        "Severity",
    ]
    df_clean = df.dropna(subset=required_cols).copy()
    logger.info("Training on %d rows (dropped %d NaN rows).", len(df_clean), len(df) - len(df_clean))

    df_clean, cat_enc, sev_enc = _encode_features(df_clean)

    X = df_clean[ML_FEATURES]
    y = df_clean["Severity_Encoded"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state
    )

    model = RandomForestClassifier(
        n_estimators=n_estimators,
        random_state=random_state,
        class_weight="balanced",
        n_jobs=-1,
    )
    model.fit(X_train, y_train)
    logger.info("Random Forest trained (%d trees).", n_estimators)

    # ── Evaluation ─────────────────────────────────────────────────────────────
    y_pred   = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    report   = classification_report(y_test, y_pred, target_names=sev_enc.classes_)
    cm       = confusion_matrix(y_test, y_pred, normalize="true")

    cv_scores = cross_val_score(model, X, y, cv=5, scoring="accuracy", n_jobs=-1)
    logger.info(
        "Accuracy: %.4f | CV mean: %.4f ± %.4f",
        accuracy, cv_scores.mean(), cv_scores.std(),
    )

    # ── Feature importance ─────────────────────────────────────────────────────
    importance_df = (
        pd.DataFrame({"Feature": ML_FEATURES, "Importance": model.feature_importances_})
        .sort_values("Importance", ascending=False)
        .reset_index(drop=True)
    )

    return {
        "model":                model,
        "category_encoder":     cat_enc,
        "severity_encoder":     sev_enc,
        "feature_importance_df": importance_df,
        "metrics": {
            "accuracy": accuracy,
            "cv_mean":  float(cv_scores.mean()),
            "cv_std":   float(cv_scores.std()),
        },
        "classification_report": report,
        "confusion_matrix":      cm,
    }


# ── Persistence ───────────────────────────────────────────────────────────────

def save_artefacts(
    model: RandomForestClassifier,
    category_encoder: LabelEncoder,
    severity_encoder: LabelEncoder,
    importance_df: pd.DataFrame,
    model_dir: Path = Path("models"),
) -> None:
    """Persist the model and encoders to disk."""
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model,            model_dir / "disaster_prediction_model.pkl")
    joblib.dump(category_encoder, model_dir / "category_encoder.pkl")
    joblib.dump(severity_encoder, model_dir / "severity_encoder.pkl")
    joblib.dump(importance_df,    model_dir / "feature_importance.pkl")
    logger.info("Artefacts saved to %s.", model_dir)


def load_artefacts(model_dir: Path = Path("models")) -> Optional[dict]:
    """
    Load persisted model + encoders.  Returns None if any file is missing.
    """
    paths = {
        "model":            model_dir / "disaster_prediction_model.pkl",
        "category_encoder": model_dir / "category_encoder.pkl",
        "severity_encoder": model_dir / "severity_encoder.pkl",
        "feature_importance_df": model_dir / "feature_importance.pkl",
    }
    for name, path in paths.items():
        if not path.exists():
            logger.error("Missing artefact: %s (%s)", name, path)
            return None

    return {k: joblib.load(p) for k, p in paths.items()}


# ── Prediction ────────────────────────────────────────────────────────────────

def predict_severity(
    model: RandomForestClassifier,
    category_encoder: LabelEncoder,
    severity_encoder: LabelEncoder,
    features: dict,
) -> str:
    """
    Predict severity label for a single event.

    Parameters
    ----------
    features : dict with keys matching ML_FEATURES
               ('Category_Encoded' may be omitted if 'category' is present)
    """
    if "Category_Encoded" not in features and "category" in features:
        try:
            features["Category_Encoded"] = int(
                category_encoder.transform([features["category"]])[0]
            )
        except ValueError:
            features["Category_Encoded"] = int(
                category_encoder.transform(["Other"])[0]
            )

    row = pd.DataFrame([{col: features.get(col, 0) for col in ML_FEATURES}])
    encoded = model.predict(row)[0]
    return str(severity_encoder.inverse_transform([encoded])[0])


def predict_batch(
    df: pd.DataFrame,
    model: RandomForestClassifier,
    severity_encoder: LabelEncoder,
) -> pd.Series:
    """
    Predict severity for every row in a DataFrame that has ML_FEATURES columns.
    Missing feature columns are filled with 0.
    """
    for col in ML_FEATURES:
        if col not in df.columns:
            df[col] = 0

    X = df[ML_FEATURES].fillna(0)
    encoded = model.predict(X)
    return pd.Series(severity_encoder.inverse_transform(encoded), index=df.index)


# ── Explainable AI ────────────────────────────────────────────────────────────

def explain_prediction(
    row: pd.Series,
    importance_df: pd.DataFrame,
    top_n: int = 3,
) -> str:
    """
    Generate a concise natural-language explanation for a severity prediction.

    Parameters
    ----------
    row          : A single row from the disaster DataFrame.
    importance_df: Feature importance DataFrame (Feature, Importance columns).
    top_n        : Number of top features to explain.

    Returns
    -------
    Human-readable explanation string.
    """
    sev = row.get("Severity", "Unknown")
    cat = row.get("category", row.get("Category", "Unknown"))

    parts = [f"The model predicted '{sev}' severity for this {cat} event."]

    top_features = (
        importance_df.sort_values("Importance", ascending=False)["Feature"]
        .head(top_n)
        .tolist()
    )

    factors = []
    for feat in top_features:
        if feat == "Category_Encoded":
            factors.append(f"disaster type ('{cat}')")

        elif feat in ("latitude", "longitude"):
            lat = row.get("latitude", row.get("Latitude"))
            lon = row.get("longitude", row.get("Longitude"))
            if pd.notna(lat) and pd.notna(lon):
                factors.append(f"geographic location (Lat {lat:.2f}, Lon {lon:.2f})")

        elif feat == "Year":
            yr = row.get("Year")
            if yr and yr != 0:
                factors.append(f"event year ({int(yr)})")

        elif feat == "Month":
            mo = row.get("Month")
            if mo and mo != 0:
                factors.append(f"event month ({calendar.month_name[int(mo)]})")

        elif feat == "normalized_unified_severity_value":
            val = row.get("unified_severity_value") or row.get("magnitude")
            if val and val != 0:
                magnitude_labels = {
                    "Earthquake": "magnitude",
                    "Cyclone":    "wind speed (km/h)",
                    "Wildfire":   "burn area (ha)",
                    "Volcano":    "Volcanic Explosivity Index",
                    "Drought":    "affected area (km²)",
                    "Flood":      "flood magnitude",
                }
                label = magnitude_labels.get(cat, "intensity value")
                factors.append(f"{label} ({float(val):.1f})")

    if factors:
        parts.append("Key contributing factors: " + ", ".join(factors) + ".")

    coda = {
        "High":    "Situation is critical — urgent large-scale intervention is required.",
        "Medium":  "Event warrants significant attention and targeted resource deployment.",
        "Low":     "Risk is currently low; monitoring and preparedness are recommended.",
        "Unknown": "Severity could not be confidently determined — recommend assessment.",
    }
    parts.append(coda.get(sev, ""))

    return " ".join(parts)
