"""Finite CPU comparison. This module never opens KDDTest+.

Run ml_train.py for the portable batch, then ml_train.py --boost for the
three optional packages, using the same output folder. Keep a new study in
a new folder. Sessions can resume after completed candidates.
"""
import argparse
import gc
import json
import os
from pathlib import Path
import sys
import time
import warnings

# Set limits before importing native libraries. Avoid filling laptop RAM with workers.
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[variable] = "2"

import joblib
import numpy as np
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import ParameterSampler, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight
from threadpoolctl import threadpool_limits

from ml_features import BASIC, CATEGORIES, COMPACT, ROOT, SCHEMAS, TRAIN_SHA, group_ids, partitions, profile, sha256
from ml_metrics import assessment, operating_points, preference

SEED = 2026
FOLDS = 4
OPTIONAL = {"XGBoost", "LightGBM", "CatBoost"}
FOREST = {"n_estimators": 72, "max_depth": 20, "min_samples_leaf": 2, "max_features": "sqrt"}
HIST = {"max_iter": 100, "max_leaf_nodes": 25, "learning_rate": .10, "early_stopping": False}


def plan():
    """Named controls, weighting comparisons and a fixed random parameter sample."""
    trials = []

    def add(schema, algorithm, settings, weights="none"):
        trials.append({"key": f"c{len(trials)+1:02d}", "schema": schema,
                       "algorithm": algorithm, "params": settings, "weights": weights,
                       "seed": SEED, "features": SCHEMAS[schema]})

    for schema in SCHEMAS:
        add(schema, "Decision Tree", {"max_depth": 12, "min_samples_leaf": 6})
        add(schema, "Random Forest", FOREST)
    for schema in ("compact", "full"):
        add(schema, "Extra Trees", FOREST)
        add(schema, "Logistic Regression", {"C": 1., "solver": "lbfgs", "max_iter": 600})
        add(schema, "HistGradientBoosting", HIST)
        add(schema, "HistGradientBoosting", HIST, "miss_2x")
        add(schema, "Random Forest", FOREST, "balanced")
        add(schema, "Extra Trees", FOREST, "alarm_3x")
    grid = {"max_depth": [14, 22, None], "max_features": ["sqrt", .3, .5],
            "min_samples_leaf": [1, 3, 8], "n_estimators": [64, 96]}
    for i, settings in enumerate(ParameterSampler(grid, n_iter=4, random_state=SEED)):
        add(("compact", "full")[i % 2], ("Extra Trees", "Random Forest")[i // 2],
            {k: v.item() if hasattr(v, "item") else v for k, v in settings.items()}, "miss_2x")
    add("full", "XGBoost", {"max_depth": 6, "n_estimators": 100, "learning_rate": .1,
                            "tree_method": "hist", "eval_metric": "logloss"})
    add("full", "LightGBM", {"n_estimators": 100, "num_leaves": 25, "learning_rate": .1,
                             "verbosity": -1, "deterministic": True, "force_col_wise": True})
    add("full", "CatBoost", {"iterations": 100, "depth": 6, "learning_rate": .1,
                             "allow_writing_files": False, "verbose": False})
    return trials


def classifier(spec):
    algorithm = spec["algorithm"]
    params = {**spec["params"], "random_state": spec["seed"]}
    if algorithm == "Decision Tree":
        return DecisionTreeClassifier(**params)
    if algorithm == "Random Forest":
        return RandomForestClassifier(n_jobs=2, **params)
    if algorithm == "Extra Trees":
        return ExtraTreesClassifier(n_jobs=2, **params)
    if algorithm == "Logistic Regression":
        return LogisticRegression(**params)
    if algorithm == "HistGradientBoosting":
        return HistGradientBoostingClassifier(**params)
    if algorithm == "XGBoost":
        from xgboost import XGBClassifier
        return XGBClassifier(n_jobs=2, **params)
    if algorithm == "LightGBM":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_jobs=2, **params)
    if algorithm == "CatBoost":
        from catboost import CatBoostClassifier
        return CatBoostClassifier(thread_count=2, **params)
    raise ValueError(f"Unknown algorithm {algorithm}")


def pipeline(spec):
    features = spec["features"]
    cats = [c for c in CATEGORIES if c in features]
    nums = [c for c in features if c not in cats]
    numbers = "passthrough"
    if spec["algorithm"] == "Logistic Regression":
        numbers = Pipeline([("compress", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
                            ("scale", StandardScaler())])
    transformers = []
    if cats:
        transformers.append(("text", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cats))
    transformers.append(("numbers", numbers, nums))
    return Pipeline([("encode", ColumnTransformer(transformers)), ("model", classifier(spec))])


def folds_for(train, columns=BASIC, seed=SEED):
    """Attempt to stratify, but never break a group to force equal percentages."""
    y = (train.label == "Suspicious").to_numpy()
    groups = group_ids(train, columns)
    folds = np.full(len(y), -1, dtype=np.int8)
    splitter = StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=seed)
    for k, (fit, val) in enumerate(splitter.split(np.zeros(len(train)), y, groups)):
        if np.intersect1d(groups[fit], groups[val]).size or np.any(folds[val] != -1):
            raise ValueError("Invalid validation membership.")
        if len(np.unique(y[val])) != 2 or len(np.unique(y[fit])) != 2:
            raise ValueError("Each fold needs both labels.")
        folds[val] = k
    if np.any(folds < 0):
        raise ValueError("Missing validation predictions.")
    return folds


def fit_one(frame, spec):
    """Only this fit partition supplies classes, weights and fitted preprocessing."""
    actual = frame.label
    weights = spec["weights"]
    if weights == "balanced":
        w = compute_sample_weight("balanced", actual)
    elif weights == "miss_2x":
        w = np.where(actual == "Suspicious", 2., 1.)
    elif weights == "alarm_3x":
        w = np.where(actual == "Normal", 3., 1.)
    elif weights == "none":
        w = None
    else:
        raise ValueError("Unexpected weighting")
    if spec["algorithm"] in OPTIONAL:
        actual = (actual == "Suspicious").astype(int)
    model = pipeline(spec)
    kwargs = {"model__sample_weight": w} if w is not None else {}
    start = time.perf_counter()
    model.fit(frame[spec["features"]], actual, **kwargs)
    return model, time.perf_counter()-start


def scores_for(model, frame):
    labels = list(model.classes_)
    if labels not in (["Normal", "Suspicious"], [0, 1]):
        raise ValueError(f"Unexpected class order {labels}")
    return np.asarray(model.predict_proba(frame)[:, 1], dtype=float)


def fold_report(train, folds, values, threshold):
    truth = (train.label == "Suspicious").to_numpy()
    result = []
    for k in range(FOLDS):
        m = folds == k
        result.append({"fold": k+1, "rows": int(m.sum()), "positive": int(truth[m].sum()),
                       **assessment(truth[m], values[m], threshold)})
    stats = {name: {"mean": float(np.mean([f[name] for f in result])),
                    "sd": float(np.std([f[name] for f in result], ddof=1))}
             for name in ["f1", "recall", "precision", "fpr", "accuracy"]}
    return {"folds": result, "fold_summary": stats}


def validate(train, folds, spec):
    values = np.full(len(train), np.nan)
    train_seconds, score_seconds = 0., 0.
    for k in range(FOLDS):
        fit, val = train.loc[folds != k], train.loc[folds == k]
        model, seconds = fit_one(fit, spec)
        train_seconds += seconds
        start = time.perf_counter()
        values[folds == k] = scores_for(model, val[spec["features"]])
        score_seconds += time.perf_counter()-start
        del model
    return values, train_seconds, score_seconds


def write_json(path, value):
    body = json.dumps(value, sort_keys=True, indent=2, allow_nan=False, ensure_ascii=False)
    path.write_bytes((body+"\n").encode("utf-8"))


def candidate(train, folds, spec, output):
    folder = output / "candidates" / spec["key"]
    folder.mkdir(exist_ok=True, parents=True)
    marker = folder / "result.json"
    if marker.exists():
        saved = json.loads(marker.read_text(encoding="utf-8"))
        if (saved["spec"] != spec or sha256(folder / "fit.joblib") != saved["fit_sha256"]
                or sha256(folder / "oof.npz") != saved["oof_sha256"]):
            raise ValueError(f"{folder} changed. Use a new output folder.")
        return saved
    values, cv_seconds, pred_seconds = validate(train, folds, spec)
    y = (train.label == "Suspicious").to_numpy()
    metrics = operating_points(y, values)
    model, fit_seconds = fit_one(train, spec)
    start = time.perf_counter()
    fitted_scores = scores_for(model, train[spec["features"]])
    inference_seconds = time.perf_counter()-start
    fit_path = folder / "fit.joblib"
    joblib.dump(model, fit_path, compress=3)
    np.savez_compressed(folder / "oof.npz", row=train.index.to_numpy(), fold=folds, y=y, score=values)
    chosen = metrics["tuned"]["threshold"]
    result = {
        "spec": spec, "train_seconds": fit_seconds, "predict_seconds": inference_seconds,
        "cv_train_seconds": cv_seconds, "cv_predict_seconds": pred_seconds,
        "model_bytes": fit_path.stat().st_size, "fit_sha256": sha256(fit_path),
        "oof_sha256": sha256(folder / "oof.npz"), "rows": len(train),
        "fit": assessment(y, fitted_scores, chosen),
        **metrics, **fold_report(train, folds, values, chosen),
    }
    write_json(marker, result)
    return result

def run_training(output, boost=False):
    train, _ = partitions()
    output.mkdir(parents=True, exist_ok=True)
    trial_plan = plan()
    # Don't resume across changes in training code, source population or library version.
    spec = {"train_sha256": TRAIN_SHA, "sklearn": sklearn.__version__, "trials": trial_plan,
            "fold_count": FOLDS, "split_seed": SEED,
            "code": {n: __import__("hashlib").sha256((ROOT / n).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                     for n in ["ml_features.py", "ml_metrics.py", "ml_train.py"]}}
    config = output / "plan.json"
    if config.exists():
        if json.loads(config.read_text(encoding="utf-8")) != spec:
            raise ValueError("Do not mix different studies. Choose a different output folder.")
    else:
        write_json(config, spec)
    if not boost:
        write_json(output / "features.json", profile(train))
    folds = folds_for(train)
    print("Fold rows and attacks:", [(int((folds == k).sum()),
        int((train.label[folds == k] == "Suspicious").sum())) for k in range(FOLDS)], flush=True)
    for trial in trial_plan:
        if (trial["algorithm"] in OPTIONAL) != boost:
            continue
        print(trial["key"], trial["schema"], trial["algorithm"], trial["weights"], flush=True)
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            result = candidate(train, folds, trial, output)
        for message in sorted({str(w.message) for w in notices}):
            print("Warning:", message, flush=True)
        m = result["tuned"]
        print(" OOF", " ".join(f"{k}={m[k]:.5f}" for k in
              ("threshold", "accuracy", "precision", "recall", "f1", "fpr")),
              f"CV fit {result['cv_train_seconds']:.2f}s", flush=True)
        gc.collect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts/ml_v1")
    parser.add_argument("--boost", action="store_true", help="Run the separate three-library batch.")
    args = parser.parse_args()
    with threadpool_limits(limits=2):
        run_training(args.out, args.boost)
