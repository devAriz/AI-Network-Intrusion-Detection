"""The models and example files the React dashboard offers, in one place.

MODELS and EXAMPLES keep the historical Overview comparison reproducible.
The local CSV prediction API also offers the upgraded models and wider example.
verify_overview_data.py checks the saved results for the original four.
"""

MODELS = [
    {"id": "dt_3", "name": "Decision tree, 3 features (original Stage 3)",
     "model_path": "artifacts/stage3/model.joblib", "demo": "demo_3"},
    {"id": "rf_3", "name": "Random forest, 3 features",
     "model_path": "artifacts/stage6/rf_3features.joblib", "demo": "demo_3"},
    {"id": "dt_ext", "name": "Decision tree, 9 basic features",
     "model_path": "artifacts/stage6/dt_extended.joblib", "demo": "demo_9"},
    {"id": "rf_ext", "name": "Random forest, 9 basic features",
     "model_path": "artifacts/stage6/rf_extended.joblib", "demo": "demo_9"},
]
DEFAULT_MODEL = "dt_3"

UPGRADED_MODELS = [
    {"id": "ml_compact", "name": "Compact model, 16 features",
     "model_path": "artifacts/ml_v1/compact.joblib", "demo": "expanded"},
    {"id": "ml_full", "name": "Expanded model, 40 features",
     "model_path": "artifacts/ml_v1/full.joblib", "demo": "expanded"},
]

# Example files the Analyze CSV page can load with one click. Only these files can be
# fetched through the API; the id is looked up here, never used as a path.
EXAMPLES = [
    {"id": "classroom_3", "file": "data/example_unlabeled.csv",
     "title": "Classroom demo, 3 columns", "description": "7 made-up records"},
    {"id": "classroom_9", "file": "data/example_extended.csv",
     "title": "Classroom demo, 9 columns", "description": "the same 7 records with all 9 columns"},
    {"id": "heldout_400", "file": "data/demo_heldout_sample.csv",
     "title": "Held-out sample", "description": "400 real NSL-KDD records, labels removed"},
    {"id": "invalid", "file": "data/example_invalid.csv",
     "title": "A file with a mistake", "description": "shows what an error looks like"},
]

# Training records only. The models were fitted on these rows, so the example shows how to use
# them, not how well they work. data/example_ml.csv (the original held-out sample with 40
# columns) stays out of the dashboard and the ZIP until the final evaluation.
UPGRADED_EXAMPLES = [
    {"id": "ml_training", "file": "data/example_ml_training.csv",
     "title": "Training example, 40 columns",
     "description": "400 NSL-KDD training records, labels removed"},
]
