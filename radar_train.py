"""Select on Thursday only, then refit and freeze before the Friday test."""

import hashlib
import json
import platform
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

from radar_data import ARCHIVE_SHA256, OUT, ROOT, sha256
from radar_features import FEATURES, features
from radar_split import DEVELOPMENT, REPORT

BUNDLE = OUT / "model.joblib"
FREEZE = OUT / "freeze.json"
SOURCE_FILES = ("radar_data.py", "radar_features.py", "radar_split.py", "radar_train.py",
                "radar_evaluate.py", "radar_replay.py", "radar_checks.py")
SEED = 42
MAX_FALSE_ALARM_RATE = 0.01


def text_hash(path: Path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def dependencies():
    return {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
            "numpy": np.__version__, "scipy": scipy.__version__,
            "joblib": joblib.__version__, "pandas": pd.__version__}


def inputs():
    return {
        "source_sha256_lf": {name: text_hash(ROOT / name) for name in SOURCE_FILES},
        "archive_sha256": ARCHIVE_SHA256,
        "development_sha256": sha256(DEVELOPMENT),
        "report_sha256_lf": text_hash(REPORT),
        "versions": dependencies(),
    }


def metrics(truth, alerts):
    """Attack is positive. Undefined precision is recorded as zero."""
    tn, fp, fn, tp = map(int, np.bincount(2 * np.asarray(truth, dtype=int)
                                         + np.asarray(alerts, dtype=int), minlength=4))
    if min(tn + fp, tp + fn) == 0:
        raise ValueError("Both classes are required")
    total = tn + fp + fn + tp
    return dict(normal=tn + fp, attack=tp + fn, TN=tn, FP=fp, FN=fn, TP=tp,
                majority_accuracy=max(tn + fp, tp + fn) / total,
                accuracy=(tn + tp) / total, precision=tp / max(tp + fp, 1),
                recall=tp / (tp + fn), f1=2 * tp / (2 * tp + fp + fn),
                false_alarm_rate=fp / (tn + fp))


def candidates():
    for depth, leaf in [(4, 20), (8, 5), (12, 2)]:
        for kind in ("tree", "forest"):
            params = dict(max_depth=depth, min_samples_leaf=leaf,
                          class_weight="balanced", random_state=SEED)
            if kind == "forest":
                model = RandomForestClassifier(n_estimators=48, max_features="sqrt",
                                               n_jobs=1, **params)
            else:
                model = DecisionTreeClassifier(**params)
            yield f"{kind}-d{depth}-leaf{leaf}", model


def choose(x, y, is_train):
    best_key = None
    trials = []
    for name, model in candidates():
        model.fit(x.loc[is_train], y[is_train])
        scores = model.predict_proba(x.loc[~is_train])[:, 1]
        for pct in range(5, 101, 5):
            threshold = pct / 100
            result = metrics(y[~is_train], scores >= threshold)
            row = dict(candidate=name, threshold=threshold, **result)
            trials.append(row)
            # Prefer recall under a 1% false-alarm budget. If no trial qualifies,
            # minimize false alarms first. Keep the first candidate on exact ties.
            rate = result["false_alarm_rate"]
            key = (-max(0.0, rate - MAX_FALSE_ALARM_RATE), result["recall"],
                   -rate, -abs(pct - 50))
            if best_key is None or key > best_key:
                best_key, best_model, best_row = key, model, row
    return best_model, best_row, trials


def train():
    if FREEZE.exists() or BUNDLE.exists() or (OUT / "test_started.json").exists():
        raise FileExistsError("Existing radar experiment. Do not retrain or overwrite.")
    manifest = inputs()
    if json.loads(REPORT.read_text(encoding="utf-8"))["development_sha256"] != manifest["development_sha256"]:
        raise ValueError("Development file differs from cleaning report")
    table = pd.read_csv(DEVELOPMENT)
    if set(table.partition) != {"train", "validation"}:
        raise ValueError("Unexpected development partitions")
    x = features(table)
    y = table.Label.ne("BENIGN").to_numpy(dtype=int)
    model, selected, trials = choose(x, y, table.partition.eq("train").to_numpy())
    # Refit once on both Thursday partitions with the chosen settings.
    model.fit(x, y)
    bundle = dict(model=model, features=FEATURES, threshold=selected["threshold"],
                  positive_class=1, labels=["Normal", "Suspicious"])
    with BUNDLE.open("xb") as stream:
        joblib.dump(bundle, stream, compress=3)
    lock = dict(manifest, model_path=BUNDLE.relative_to(ROOT).as_posix(),
                model_sha256=sha256(BUNDLE), features=FEATURES, positive_class=1,
                decision="P(class 1) >= threshold", threshold=selected["threshold"],
                parameters=model.get_params(), validation_choice=selected,
                validation_trials=trials, false_alarm_budget=MAX_FALSE_ALARM_RATE)
    with FREEZE.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(lock, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(selected, indent=2))
    print("Model SHA-256:", lock["model_sha256"])
    print("Commit the freeze before testing.")


if __name__ == "__main__":
    train()
