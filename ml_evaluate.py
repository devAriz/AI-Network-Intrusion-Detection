"""One final inference pass. A freeze digest is required to unlock scoring.

This program does not search, refit, rank or compare operating points. Only
the two prespecified cohorts in freeze.json are scored. Recreate reports
from the saved arrays instead of running the models against either set again.
"""
import argparse
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from ml_features import ROOT, TRAIN_SHA, TEST_SHA, checked_frame, partitions, sha256
from ml_freeze import STUDY, check, code_hash, read_json
from ml_train import scores_for
from model_catalog import MODELS, UPGRADED_MODELS
from package_submission import REFERENCE_BYTES
from predict_csv import load_model

SOURCE_LOCK = "pre_evaluation.json"
SOURCE_DIGEST = REFERENCE_BYTES["artifacts/ml_v1/" + SOURCE_LOCK]
SCORING_FILES = {"ml_evaluate.py", "predict_csv.py", "model_catalog.py",
                 "train_model.py", "prepare_data.py", "pipeline_files.py"}


def check_sources(folder, digest):
    """Bind scoring and seed-42 partition code to this exact frozen study."""
    path = folder / SOURCE_LOCK
    check(sha256(path) == SOURCE_DIGEST, "Pre-evaluation lock changed")
    record = read_json(path)
    check(record["freeze_sha256"] == digest and set(record["code"]) == SCORING_FILES,
          "Pre-evaluation lock does not cover this study")
    for name, expected in record["code"].items():
        # Match ml_freeze's CRLF-to-LF convention only for Python sources.
        check(code_hash(name) == expected, f"Scoring code changed: {name}")


def check_lock(folder, digest):
    path = folder / "freeze.json"
    check(sha256(path) == digest, "Incorrect freeze digest")
    check_sources(folder, digest)
    lock = read_json(path)
    check(lock["source_train"] == TRAIN_SHA and lock["source_test"] == TEST_SHA,
          "Dataset version changed")
    for name, expected in lock["study_files"].items():
        check(sha256(folder / name) == expected, f"Changed evidence: {name}")
    for name, expected in lock["code"].items():
        check(code_hash(name) == expected, f"Training code changed: {name}")
    references = [m["id"] for m in MODELS]
    improved = [m["id"] for m in UPGRADED_MODELS]
    check(lock["recommended"] in improved and lock["comparison"] == references + improved
          and lock["independent"] == references + [lock["recommended"]], "Different scoring cohort")
    for entry in MODELS:
        check(sha256(ROOT / entry["model_path"]) == lock["references"][entry["id"]],
              "Historical bundle changed")
    return lock


def load_cohort(folder, lock):
    models = {}
    for entry in MODELS:
        model = load_model(ROOT / entry["model_path"])
        check(model.threshold is None, "Original threshold changed")
        models[entry["id"]] = model
    for entry in UPGRADED_MODELS:
        schema = entry["id"].removeprefix("ml_")
        path = folder / (schema + ".joblib")
        record = lock["selected"][schema]
        check(sha256(path) == record["bundle_sha256"], f"Changed model: {schema}")
        model = load_model(path)
        check(model.threshold == record["threshold"] and model.id == entry["id"],
              f"Wrong operating point: {schema}")
        models[entry["id"]] = model
    return models


def infer(model, frame):
    # The fitted estimators use the same inputs and positive column as predict_csv.
    x = frame[model.features].astype({k: float for k in model.features if k not in model.categories})
    values = scores_for(model.estimator, x if model.is_bundle else x.to_numpy())
    check(values.shape == (len(x),) and np.isfinite(values).all()
          and (values >= 0).all() and (values <= 1).all(), "Invalid positive score")
    return values


def decision(scores, model_id, lock):
    if model_id.startswith("ml_"):
        return scores >= lock["selected"][model_id[3:]]["threshold"]
    return scores > .5  # np.argmax breaks a tie in favour of class 0, Normal.


def preflight(train, models, lock):
    sample = train.iloc[::113]
    for key, model in models.items():
        values = infer(model, sample)
        labels = model.predict(sample[model.features].values.tolist())
        check(np.array_equal(decision(values, key, lock), np.asarray(labels) == "Suspicious"),
              f"Python prediction disagreement for {key}")


def run(folder, digest, dry_run=False):
    lock = check_lock(folder, digest)
    destination = folder / "scores.npz"
    if not dry_run:
        check(not destination.exists(), "Scores exist. Run verify_ml.py to check saved results.")
    models = load_cohort(folder, lock)
    train, heldout = partitions()
    preflight(train, models, lock)
    if dry_run:
        print("All six bundles agree with the CLI on the training preflight.")
        return
    test = checked_frame(ROOT / "data/raw/KDDTest+.txt", TEST_SHA, 22544)
    arrays = {"lock": np.array(digest)}
    # A second launch cannot overwrite scores. Cache each vector immediately so
    # interrupted runs can resume without duplicate inference or partial reports.
    work = folder / "work" / digest / SOURCE_DIGEST[:16]
    work.mkdir(exist_ok=True, parents=True)
    for cohort, frame in (("comparison", heldout), ("independent", test)):
        arrays[cohort + "_row"] = frame.index.to_numpy()
        arrays[cohort + "_truth"] = (frame.label == "Suspicious").to_numpy()
        for model_id in lock[cohort]:
            name = f"{cohort}_{model_id}"
            cache = work / (name + ".npy")
            if not cache.exists():
                scores = infer(models[model_id], frame)
                temporary = work / (name + ".incomplete.npy")
                np.save(temporary, scores, allow_pickle=False)
                temporary.rename(cache)
            arrays[name] = np.load(cache, allow_pickle=False)
    tmp = work / "scores.npz"
    np.savez_compressed(tmp, **arrays)
    tmp.rename(destination)
    print("Final score arrays saved once. SHA-256", sha256(destination))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=STUDY)
    parser.add_argument("--lock", required=True, help="SHA-256 of the frozen selection manifest")
    parser.add_argument("--dry-run", action="store_true", help="Training preflight only")
    args = parser.parse_args()
    with threadpool_limits(limits=2):
        run(args.out, args.lock, args.dry_run)
