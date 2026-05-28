# models/

Trained ML artefacts are saved here automatically when you run the pipeline.

| File                              | Contents                             |
|-----------------------------------|--------------------------------------|
| disaster_prediction_model.pkl     | Trained RandomForestClassifier       |
| category_encoder.pkl              | Fitted LabelEncoder for categories   |
| severity_encoder.pkl              | Fitted LabelEncoder for severity     |
| feature_importance.pkl            | Feature importance DataFrame         |

These files are generated on first run (or when you call `POST /pipeline/run`).
Subsequent startups will load them instead of retraining.

Add this directory to `.gitignore` if you don't want to commit trained models.
