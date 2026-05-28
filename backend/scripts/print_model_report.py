"""Print model classification report and feature importances from saved artefacts.

Usage:
    python backend/scripts/print_model_report.py

This script attempts to:
 - load persisted artefacts from `models/`
 - load historical data using the pipeline to prepare features
 - evaluate the saved model on the prepared historical DataFrame

If artefacts are missing it prints an informative error.
"""
from pathlib import Path
import sys

try:
    import joblib
    import pandas as pd
    from sklearn.metrics import classification_report, confusion_matrix
except Exception as e:
    print("Missing dependency:", e)
    print("Run: pip install -r requirements.txt in backend/")
    sys.exit(1)

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"
BACKEND_DIR = ROOT / "backend"

sys.path.insert(0, str(BACKEND_DIR))

try:
    from pipeline import DisasterPipeline
    import ml_model
    from config import ML_FEATURES
except Exception as e:
    print("Error importing backend modules:", e)
    sys.exit(1)


def safe_transform_label(encoder, series):
    """Transform series values using encoder, mapping unknowns to a fallback."""
    classes = list(encoder.classes_)
    fallback = "Other" if "Other" in classes else classes[0]
    mapped = []
    for v in series.astype(str):
        if v in classes:
            mapped.append(v)
        else:
            mapped.append(fallback)
    return encoder.transform(mapped)


def main():
    if not MODELS_DIR.exists():
        print(f"Models directory not found: {MODELS_DIR}")
        print("Run the backend to train and save artefacts first.")
        return

    artefacts = ml_model.load_artefacts(model_dir=MODELS_DIR)
    if artefacts is None:
        print("Model artefacts missing or incomplete in:", MODELS_DIR)
        return

    model = artefacts["model"]
    cat_enc = artefacts.get("category_encoder")
    sev_enc = artefacts.get("severity_encoder")
    imp_df = artefacts.get("feature_importance_df")

    print("Loaded artefacts from:", MODELS_DIR)

    # Build historical dataframe using pipeline so preprocessing matches
    pipeline = DisasterPipeline(data_dir=ROOT / "data", model_dir=MODELS_DIR)
    try:
        hist = pipeline.build_historical()
    except Exception as e:
        print("Failed to build historical DataFrame:", e)
        hist = None

    if hist is None or hist.empty:
        print("No historical data available to evaluate the model.")
        return

    # Ensure legacy columns and create Severity strings
    hist = ml_model._ensure_legacy_training_columns(hist)

    # Prepare X and y compatible with the saved encoders
    # Create Category_Encoded column from saved encoder if possible
    if "Category_Encoded" not in hist.columns and "category" in hist.columns and cat_enc is not None:
        cats = hist["category"].astype(str).tolist()
        # Map unknown categories to fallback
        classes = list(cat_enc.classes_)
        fallback = "Other" if "Other" in classes else classes[0]
        safe_cats = [c if c in classes else fallback for c in cats]
        hist["Category_Encoded"] = cat_enc.transform(safe_cats)

    # Fill missing ML_FEATURES
    for col in ML_FEATURES:
        if col not in hist.columns:
            hist[col] = 0

    X = hist[ML_FEATURES].fillna(0)

    # True labels (strings) -> encoded integers using saved severity encoder
    if sev_enc is None:
        print("Severity encoder missing from artefacts; cannot compute report.")
        return

    try:
        y_true = safe_transform_label(sev_enc, hist["Severity"].fillna("Unknown"))
    except Exception as e:
        print("Failed to encode true labels:", e)
        return

    try:
        y_pred = model.predict(X)
    except Exception as e:
        print("Model prediction failed:", e)
        return

    # Print classification report with human readable class names
    target_names = list(sev_enc.classes_)
    print("\nClassification report:\n")
    print(classification_report(y_true, y_pred, target_names=target_names))

    print("Confusion matrix (rows=true, cols=pred):\n")
    print(confusion_matrix(y_true, y_pred))

    if imp_df is not None:
        print("\nTop features by importance:\n")
        try:
            print(imp_df.head(10).to_string(index=False))
        except Exception:
            print(imp_df)


if __name__ == "__main__":
    main()
