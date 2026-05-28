# How It Works — Disaster Intelligence System (Textbook Primer)

Purpose
-------

This primer is written to teach a reader who is new to disaster analytics and machine learning the complete workings of the Disaster Intelligence & Operational Response platform. Read this chapter to understand the data flow, definitions of core concepts, the ML lifecycle used in this project, the meaning of evaluation metrics, and how to explain the system in an oral exam.

Learning objectives
-------------------

After reading this primer you should be able to:

- Describe the architecture and data flow of the system in your own words.
- Define fundamental ML terms used in the project (feature, label, training, test, cross-validation, overfitting, precision, recall).
- Explain how a Random Forest classifier works at a conceptual level and why it was chosen.
- Interpret standard evaluation metrics and a confusion matrix.
- Retrain the model, find saved artefacts, and report accuracy and cross-validation results.

Overview (system at a glance)
----------------------------

The system ingests historical CSV files and optional live feeds, normalises records into a common schema, engineers features (derived columns), and trains or loads a Random Forest classifier to predict a categorical severity label per event. The backend exposes REST endpoints (for prediction, analytics, and live data) consumed by the frontend.

Data model and schema
---------------------

- Historical CSVs: each row is an event with raw attributes depending on the source (date, location, event-specific magnitude, narrative text).
- Normalised schema: the pipeline converts raw columns into a shared table with consistent column names: `category`, `year`, `month`, `day`, `latitude`, `longitude`, `normalized_unified_severity_value`, `Severity`, and engineered columns.
- Why normalise: models require consistent inputs; analytics and maps rely on standard column names.

Core definitions (concise)
------------------------

- Feature: a measurable input used by the model (e.g., `latitude`, `Month`, `Category_Encoded`).
- Label: the target the model predicts — here a severity band (`Low`, `Medium`, `High`).
- Training set: portion of the data used to fit the model's parameters.
- Test set: held-out data used to measure model generalisation.
- Cross-validation: repeated re-splitting of data to estimate performance variability.
- Overfitting: when a model learns noise in the training set and performs poorly on new data.
- Underfitting: model too simple to capture patterns in the data.

The Random Forest model (conceptual)
------------------------------------

A Random Forest is an ensemble of decision trees. Each tree is trained on a bootstrap sample of the training data and considers a random subset of features for splitting at each node. The forest predicts by aggregating (majority voting) the predictions of individual trees. This reduces variance compared to a single tree and provides a measure of feature importance.

Key advantages:

- Handles mixed numeric and categorical features.
- Robust to outliers and noise.
- Produces feature importances for explainability.

Training pipeline (step-by-step)
-------------------------------

1. Load and concatenate historical CSVs.
2. Clean and normalise columns; apply per-source fixes.
3. Compute derived features: date parts, normalized magnitudes, exposure estimates.
4. Encode categorical values (e.g., `category` → `Category_Encoded`).
5. Drop rows missing essential features.
6. Split into training and test sets (default test_size=0.2).
7. Fit Random Forest on training data.
8. Evaluate on test set and run 5-fold cross-validation.
9. Save artefacts to `models/` (`.pkl` files).

Evaluation metrics and formulas
-------------------------------

Definitions from the confusion matrix (binary example extended to multiclass):

- True Positive (TP): model predicted the class and it was correct.
- False Positive (FP): model predicted the class but it was incorrect.
- False Negative (FN): model failed to predict the class when it was present.
- True Negative (TN): model correctly predicted not the class.

Common metrics (binary formulas extend to multiclass via per-class or macro averaging):

- Accuracy: fraction correct

$$\text{Accuracy} = \frac{TP + TN}{TP + TN + FP + FN}$$

- Precision: fraction of predicted positives that are correct

$$\text{Precision} = \frac{TP}{TP + FP}$$

- Recall (Sensitivity): fraction of actual positives correctly predicted

$$\text{Recall} = \frac{TP}{TP + FN}$$

- F1-score: harmonic mean of precision and recall

$$\text{F1} = 2\cdot\frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$$

Confusion matrix (multiclass)

A confusion matrix for three classes (`Low`, `Medium`, `High`) is a 3×3 table where row i is the true class and column j is the predicted class. Diagonal entries are correct predictions; off-diagonals are misclassifications.

Cross-validation and stability
-----------------------------

Cross-validation (k-fold) repeats training and evaluation across k splits and returns mean and standard deviation for metrics. Use the standard deviation to judge model stability: a low std indicates consistent performance across samples.

Model explainability
--------------------

Random Forest provides global feature importances (how often and how much a feature reduced impurity across trees) and we use the top features to generate short textual explanations for a single prediction (e.g., “Predicted High because magnitude and location indicate high exposure”). These are heuristics built from importance ranks and raw feature values.

Where artefacts live
--------------------

- `models/disaster_prediction_model.pkl` — trained model
- `models/category_encoder.pkl` — label encoder for categories
- `models/severity_encoder.pkl` — label encoder for severities
- `models/feature_importance.pkl` — DataFrame of feature importances

Commands to run (practical)
---------------------------

Start backend and train on first run:

```powershell
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Health check:

```powershell
curl http://localhost:8000/health
```

Retrain from runtime:

```http
POST /pipeline/run
```

Best practices and limitations
------------------------------

- Garbage in, garbage out: model quality depends on the cleanliness, representativeness, and labelling quality of historical data.
- Class imbalance: if most events are `Low` severity, accuracy can be high while performance for `High` events remains poor. Mitigate with balanced class weights or sampling strategies.
- External validation: always corroborate model outputs with domain experts and official sources before acting on high-stakes recommendations.

Exam (viva) study guide — condensed answers
-------------------------------------------

- What is a feature? — A measurable variable used as input to the model (e.g., latitude).
- What is the label? — The category we want the model to predict (here, severity band).
- Why Random Forest? — Robust, interpretable via feature importances, handles mixed data.
- Key metric to check? — Use accuracy plus per-class precision/recall and the confusion matrix; prefer F1 for imbalanced classes.
- Where are models saved? — `models/` directory as `.pkl` files.

Practice oral questions (short model answers)
--------------------------------------------

Q: Explain how the system turns a CSV row into a severity label.
A: The CSV row is normalised to the shared schema, derived features are computed (date parts, normalized magnitude), categorical values are encoded numerically, the feature vector is passed to the Random Forest, which aggregates votes from its trees to produce an encoded severity label; the severity encoder translates it into `Low/Medium/High` and the system attaches a short explanation using top feature importances.

Q: How do you judge if the model is trustworthy for a given region?
A: Check test-set metrics overall and per-region, inspect confusion matrices by country or category, monitor cross-validation spread, and compare predictions against recent labelled events or expert assessments.

Q: What steps would you take to improve recall on `High` events?
A: Increase training examples of `High` events (data augmentation or targeted collection), adjust class weights to penalise missing `High` examples more, oversample `High` class during training, or tune model hyperparameters for higher recall.

Further reading and references
------------------------------

- Breiman, L. (2001). Random Forests. Machine Learning.
- Molnar, C. (2019). Interpretable Machine Learning. (for understanding feature importance and XAI techniques)

---

If you want this textbook primer converted into a printable PDF or a single-page cheat-sheet for quick oral revision, tell me which format you prefer and I will create it. I can also add a small script that programmatically loads `models/` and prints the model's `classification_report` for the current artefact set.
I have added a one-page cheat-sheet at `CHEAT_SHEET.md` and a script `backend/scripts/print_model_report.py` that loads saved artefacts from `models/`, prepares the historical DataFrame using the pipeline's preprocessing, and prints a classification report, confusion matrix, and top feature importances. Run the script from the repo root:

```powershell
python backend/scripts/print_model_report.py
```

If models or historical data are missing the script prints an informative message and hints for next steps.
