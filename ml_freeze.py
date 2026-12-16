"""Lock deployable models using grouped, training-only evidence. No test scoring.

Only use a directory you trained yourself. A joblib file contains executable
Python objects. A completed freeze is never silently replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from ml_train import (
    FOLDS, OPTIONAL, SEED, fit_one, fold_report, folds_for, plan, scores_for, write_json,
)
from ml_features import (
    BASIC, CATEGORIES, ROOT, SCHEMAS, TRAIN_SHA, TEST_SHA, partitions, sha256,
)
from ml_metrics import TARGETS, assessment, operating_points, preference, at_threshold
from model_catalog import MODELS, UPGRADED_MODELS
from predict_csv import ML_FORMAT, load_model

import joblib
import numpy as np
import sklearn
from threadpoolctl import threadpool_limits

STUDY = ROOT / "artifacts/ml_v1"
SECOND_SEED = 2027


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def code_hash(name):
    return hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def membership_check(train, fold):
    """Independent check on actual triples, including reduced tree precision."""
    import pandas as pd

    check(len(fold) == len(train) and set(fold) == set(range(FOLDS)), "Invalid fold vector")
    keys = train[BASIC].astype("float32").assign(fold=fold)
    check(keys.groupby(BASIC).fold.nunique().max() == 1,
          "A predictor triple crosses validation folds")
    check(pd.Index(train.index).is_unique and not train.empty, "Invalid training alignment")


def verify_predictions(train, folds, trial, record, oof):
    name = trial["key"]
    check(record["spec"] == trial and record["rows"] == len(train), name + " input mismatch")
    truth = train.label.to_numpy() == "Suspicious"
    for key, expected in (("row", train.index.to_numpy()), ("fold", folds), ("y", truth)):
        check(np.array_equal(oof[key], expected), f"{name} {key} differs")
    values = oof["score"]
    points = operating_points(truth, values)
    summary = fold_report(train, folds, values, points["tuned"]["threshold"])
    for key, expected in {**points, **summary}.items():
        check(record[key] == expected, f"{name} {key} differs")


def collect(train, folder, include_boost):
    protocol = read_json(folder / "plan.json")
    check(protocol["train_sha256"] == TRAIN_SHA and protocol["trials"] == plan()
          and protocol["fold_count"] == FOLDS and protocol["split_seed"] == SEED
          and protocol["sklearn"] == sklearn.__version__, "Different training plan or runtime")
    for path in ("ml_train.py", "ml_metrics.py", "ml_features.py"):
        check(protocol["code"][path] == code_hash(path), path + " changed")
    folds = folds_for(train)
    membership_check(train, folds)
    arrays = {"row": train.index.to_numpy(), "fold": folds, "y": (train.label == "Suspicious").to_numpy()}
    records = {}
    for trial in protocol["trials"]:
        if not include_boost and trial["algorithm"] in OPTIONAL:
            continue
        name = trial["key"]
        source = folder / "candidates" / name
        record = read_json(source / "result.json")
        for path, key in (("fit.joblib", "fit_sha256"), ("oof.npz", "oof_sha256")):
            check(record[key] == sha256(source / path), name + " corrupt " + path)
        with np.load(source / "oof.npz", allow_pickle=False) as oof:
            verify_predictions(train, folds, trial, record, oof)
            arrays[name] = oof["score"]
        records[name] = record
        print("Verified", name, flush=True)
    return records, arrays


def select(records):
    def rank(key):
        return preference(records[key]["tuned"])

    # Preserve the runtime dependency boundary declared before the first fit.
    selected = {}
    for schema in ("compact", "full"):
        eligible = [key for key, record in records.items()
                    if record["spec"]["schema"] == schema
                    and record["spec"]["algorithm"] not in OPTIONAL]
        selected[schema] = max(eligible, key=rank)
    winner = max(selected, key=lambda schema: rank(selected[schema]))
    return selected, "ml_" + winner


def package_model(train, folder, record, entry, output):
    spec = record["spec"]
    pipeline = joblib.load(folder / "candidates" / spec["key"] / "fit.joblib")
    text = pipeline.named_steps["encode"].named_transformers_["text"]
    categories = {k: v.tolist() for k, v in zip(CATEGORIES, text.categories_, strict=True)}
    check(categories == {k: sorted(train[k].unique()) for k in CATEGORIES},
          "Mismatched training vocabulary")
    threshold = record["tuned"]["threshold"]
    check(spec["features"] == SCHEMAS[spec["schema"]], "Mismatched column order")
    # Deterministic score summation for the CLI, dashboard and evaluation.
    classifier = pipeline.named_steps["model"]
    if "n_jobs" in classifier.get_params():
        classifier.n_jobs = 1
    bundle = dict(format=ML_FORMAT, id=entry["id"], name=entry["name"],
                  features=spec["features"], estimator=pipeline,
                  categories=categories, threshold=threshold)
    joblib.dump(bundle, output, compress=3)
    loaded = load_model(output)
    x = train[spec["features"]]
    values = scores_for(loaded.estimator, x)
    fit = assessment((train.label == "Suspicious").to_numpy(), values, threshold)
    for name in ("tn", "fp", "fn", "tp"):
        check(fit[name] == record["fit"][name], f"Training prediction drift in {name}")
    predicted = loaded.predict(x.iloc[:128].values.tolist())
    check(np.array_equal(np.array(predicted) == "Suspicious", values[:128] >= threshold),
          "CLI differs from saved decision rule")
    # Aggregate the one-hot columns back to each original field.
    importance = classifier.feature_importances_
    weights = {}
    offset = 0
    for field in CATEGORIES:
        end = offset + len(categories[field])
        weights[field] = float(importance[offset:end].sum())
        offset = end
    numbers = [k for k in spec["features"] if k not in CATEGORIES]
    weights.update(dict(zip(numbers, importance[offset:].tolist(), strict=True)))
    check(abs(sum(weights.values()) - 1) < 1e-9, "Incomplete global importance")
    return {"id": entry["id"], "key": spec["key"], "threshold": threshold,
            "bundle_sha256": sha256(output), "bytes": output.stat().st_size,
            "global_importance": weights}


def sensitivity(train, record, folds):
    """Keep the setting unchanged. For each new validation fold, permute only
    its own sampled input fields, using a fresh model trained on its complement.
    """
    seed = SECOND_SEED
    rng = np.random.default_rng(seed)
    spec = record["spec"]
    threshold = record["tuned"]["threshold"]
    y = (train.label == "Suspicious").to_numpy()
    values = np.full(len(y), np.nan)
    features = spec["features"]
    # One fixed simple random sample per fold for the explanation, never for scoring.
    drops = {key: [] for key in features}
    sizes = []
    for k in range(FOLDS):
        print(spec["key"], "second partition, fold", k+1, flush=True)
        fit = train.loc[folds != k]
        pipeline, _ = fit_one(fit, spec)
        pipeline.named_steps["model"].n_jobs = 1
        validation = train.loc[folds == k, features]
        values[folds == k] = scores_for(pipeline, validation)
        indexes = rng.choice(len(validation), min(len(validation), 2000), replace=False)
        subset = validation.iloc[indexes].copy()
        truth = y[folds == k][indexes]
        base = at_threshold(truth, values[folds == k][indexes], threshold)["f2"]
        sizes.append(len(subset))
        for field in features:
            original = subset[field].to_numpy(copy=True)
            for _ in range(2):
                subset[field] = rng.permutation(original)
                permuted = scores_for(pipeline, subset)
                drops[field].append(base - at_threshold(truth, permuted, threshold)["f2"])
            subset[field] = original
    return {
        "seed": seed, "pooled": assessment(y, values, threshold),
        **fold_report(train, folds, values, threshold),
        "permutation": {"metric": "F2", "repeats": 2, "rows_per_fold": sizes,
                        "mean_drop": {k: float(np.mean(v)) for k, v in drops.items()},
                        "sd": {k: float(np.std(v, ddof=1)) for k, v in drops.items()}},
    }, values

def freeze(folder, include_boost, audit_only=False):
    final = folder / "freeze.json"
    if not audit_only:
        check(not final.exists() and not (folder / "scores.npz").exists(),
              "A completed run is read-only. Use a new study.")
    train, _ = partitions()
    records, arrays = collect(train, folder, include_boost)
    selected, recommendation = select(records)
    print("Grouped selection", selected, "recommendation", recommendation, flush=True)
    if audit_only:
        return
    work = folder / "work"
    work.mkdir(exist_ok=True)
    folds = folds_for(train, seed=SECOND_SEED)
    membership_check(train, folds)
    check(not np.array_equal(folds, arrays["fold"]), "Second partition did not change")
    arrays["second_fold"] = folds
    locked = {}
    for entry in UPGRADED_MODELS:
        schema = entry["id"].removeprefix("ml_")
        record = records[selected[schema]]
        bundle = work / (schema + ".joblib")
        locked[schema] = package_model(train, folder, record, entry, bundle)
        report, scores = sensitivity(train, record, folds)
        locked[schema]["second_partition"] = report
        arrays["second_" + schema] = scores
        print(schema, report["pooled"], flush=True)
    np.savez_compressed(work / "validation.npz", **arrays)
    write_json(work / "trials.json", records)
    outputs = ["compact.joblib", "full.joblib", "validation.npz", "trials.json"]
    meta = {
        "selection": "Prefer meeting all five targets, then recall, F2 and lower FPR. "
                     "Use only pooled primary grouped out-of-fold estimates for selection.",
        "targets": TARGETS, "recommended": recommendation, "selected": locked,
        "group_fields": BASIC, "development_rows": len(train), "fold_count": FOLDS, "seed": SEED,
        "comparison": [m["id"] for m in MODELS + UPGRADED_MODELS],
        "independent": [m["id"] for m in MODELS] + [recommendation],
        "rule": "Upgrades use >= threshold. Originals use the class with highest score, ties Normal.",
        "source_train": TRAIN_SHA, "source_test": TEST_SHA,
        "references": {m["id"]: sha256(ROOT / m["model_path"]) for m in MODELS},
        "study_files": {n: sha256(work / n) for n in outputs} |
                       {n: sha256(folder / n) for n in ["plan.json", "features.json"]},
        "code": {n: code_hash(n) for n in
                 ["ml_features.py", "ml_train.py", "ml_freeze.py", "ml_metrics.py"]},
    }
    for name in outputs:
        check(not (folder / name).exists(), f"Refusing to replace {name}")
    for name in outputs:
        shutil.copyfile(work / name, folder / name)
    write_json(final, meta)
    print("Frozen manifest SHA-256", sha256(final))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=STUDY)
    parser.add_argument("--boost", action="store_true", help="Also verify the optional benchmarks.")
    parser.add_argument("--audit-only", action="store_true", help="Recheck candidate caches only.")
    args = parser.parse_args()
    with threadpool_limits(limits=2):
        freeze(args.out, args.boost, args.audit_only)

