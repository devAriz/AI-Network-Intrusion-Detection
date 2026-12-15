"""The models and example files the React dashboard offers, in one place.

Both export_overview_data.py (the Overview's saved predictions) and serve_dashboard.py
(the local API behind the Analyze CSV page) read this list, so they always agree.
The names match MODELS in app.py (the Streamlit dashboard); verify_overview_data.py
checks that.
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
