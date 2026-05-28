# Disaster Intelligence — Viva Cheat Sheet

One-page summary for oral exams: definitions, pipeline steps, data-cleaning checklist, evaluation metrics, and short answers.

Core definitions
- Feature: measurable input used by the model (e.g., `latitude`, `Month`, `normalized_unified_severity_value`).
- Label: the target (severity band: `Low`, `Medium`, `High`).
- Training set: data used to fit model weights.
- Test set: held-out data for evaluating generalisation.
- Cross-validation: repeated splitting to estimate performance variance.

Pipeline (ordered steps you should be able to explain)
1. Data ingestion: load six historical CSVs and optional live feeds (EONET, GDACS).
2. Normalisation: align column names and units to the canonical schema.
3. Cleaning & imputation: remove or fill missing essential fields (lat/lon, severity proxies).
4. Feature engineering: compute year/month/day, normalize raw magnitudes to a unified scale, estimate exposure (population/casualties proxies).
5. Encoding: convert categorical fields (category) to numeric codes using LabelEncoder.
6. Split: hold out test set (default 20%) and optionally run k-fold CV (k=5).
7. Train: fit Random Forest with class_weight='balanced' to reduce class imbalance effects.
8. Evaluate: compute accuracy, precision, recall, F1, and confusion matrix.
9. Persist: save model and encoders to `models/` as `.pkl` files.

Data-cleaning checklist (things to mention in viva)
- Ensure consistent date formats and derive `year/month/day`.
- Convert coordinates to numeric and filter impossible values (lat outside [-90,90]).
- Standardise magnitude units (e.g., convert wind speed units if needed).
- Fill or drop rows missing essential fields used by the model.
- Preserve raw provenance columns for audit.

Evaluation metrics (quick formulas)
- Accuracy = (TP + TN) / (TP + TN + FP + FN)
- Precision = TP / (TP + FP)
- Recall = TP / (TP + FN)
- F1 = 2 * (Precision * Recall) / (Precision + Recall)

Short viva Q&A (memorise these)
- Q: Why normalise data? A: To provide consistent inputs to models and analytics so features mean the same thing across rows.
- Q: Why Random Forest? A: Works with mixed data types, robust to noise, gives feature importances and is fast to run.
- Q: How to handle class imbalance? A: Use class weights, oversampling/undersampling, or collect more examples for rare classes.
- Q: Where are models saved? A: `models/` directory as `.pkl` files (model + encoders + importances).
- Q: How to validate the model? A: Use hold-out test metrics, per-class precision/recall, confusion matrices, and k-fold cross-validation.

Quick commands
- Start backend and train on first run:
```powershell
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
- Print saved model report (script):
```powershell
python backend/scripts/print_model_report.py
```

Good luck — use this sheet to practice short, precise answers and to walk examiners through the pipeline step-by-step.
