"""One irreversible Friday evaluation of a committed, frozen radar model."""

import argparse
import json
import subprocess
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd

from radar_data import ARCHIVE, ARCHIVE_SHA256, OUT, ROOT, load_day, sha256
from radar_features import FEATURES, features
from radar_split import DEVELOPMENT, REPORT, final_partition
from radar_train import BUNDLE, FREEZE, SOURCE_FILES, inputs, metrics, text_hash

STARTED = OUT / "test_started.json"
SCORES = OUT / "test_scores.npz"
RESULTS = OUT / "test_results.json"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def verify_freeze():
    lock = json.loads(FREEZE.read_text(encoding="utf-8"))
    for field, value in inputs().items():
        if lock[field] != value:
            raise ValueError(f"Freeze mismatch: {field}")
    if lock["features"] != FEATURES or lock["model_sha256"] != sha256(BUNDLE):
        raise ValueError("Changed features or model")
    # Only the locally trained, hash-checked project bundle is ever loaded.
    bundle = joblib.load(BUNDLE)
    if (bundle["features"] != FEATURES or bundle["threshold"] != lock["threshold"]
            or bundle["positive_class"] != lock["positive_class"] or lock["positive_class"] != 1
            or list(bundle["model"].classes_) != [0, 1]
            or list(bundle["model"].feature_names_in_) != FEATURES):
        raise ValueError("Inconsistent model metadata")
    return bundle


def preflight():
    if any(p.exists() for p in (STARTED, SCORES, RESULTS)):
        raise FileExistsError("Friday already opened. Use saved results only.")
    if git("branch", "--show-current") != "feature/attack-radar" or git("status", "--porcelain"):
        raise ValueError("Commit the freeze on a clean feature/attack-radar branch first")
    files = [p.relative_to(ROOT).as_posix() for p in (BUNDLE, FREEZE, DEVELOPMENT, REPORT)]
    git("ls-files", "--error-unmatch", "--", *SOURCE_FILES, *files)
    # Catch a missing or damaged ZIP without opening any member or spending the test.
    if sha256(ARCHIVE) != ARCHIVE_SHA256:
        raise ValueError("CIC-IDS2017 archive SHA-256 mismatch")
    bundle = verify_freeze()
    return bundle, git("rev-parse", "HEAD")


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def summarize(labels, scores, threshold):
    positive = labels != "BENIGN"
    alerts = scores >= threshold
    per_type = {}
    for label in np.unique(labels[positive]):
        rows = labels == label
        per_type[str(label)] = dict(count=int(rows.sum()), detected=int(alerts[rows].sum()),
                                    recall=float(alerts[rows].mean()))
    return dict(metrics=metrics(positive, alerts), per_attack=per_type)


def evaluate():
    bundle, commit = preflight()
    development = pd.read_csv(DEVELOPMENT)
    marker = dict(freeze_commit=commit, freeze_sha256_lf=text_hash(FREEZE),
                  started_utc=datetime.now(timezone.utc).isoformat())
    # Exclusive creation before opening the held-out member also blocks retries.
    write_json(STARTED, marker)
    raw, cleaning = load_day("friday.csv")
    test, split = final_partition(raw, development)
    x = features(test)
    labels = test["Label"].to_numpy(dtype=str)
    times = test["completed"].to_numpy(dtype="datetime64[us]").astype(np.int64)
    scores = bundle["model"].predict_proba(x)[:, 1]
    with SCORES.open("xb") as stream:
        np.savez_compressed(stream, completed_us=times, labels=labels, x=x.to_numpy(),
                            features=np.array(FEATURES), scores=scores)
    result = dict(**marker, scores_sha256=sha256(SCORES), cleaning=cleaning, split=split,
                  threshold=bundle["threshold"], **summarize(labels, scores, bundle["threshold"]))
    write_json(RESULTS, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-once", action="store_true",
                        help="Open the reserved Friday capture and score it once.")
    if parser.parse_args().test_once:
        evaluate()
    else:
        _, revision = preflight()
        print("Ready at", revision, "No test data opened.")
