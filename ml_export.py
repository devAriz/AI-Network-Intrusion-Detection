"""Derive reports from fixed predictions without loading or fitting any model."""
import argparse
import csv
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ml_features import (
    BASIC, CATEGORIES, COMPACT, FULL, ROOT, TEST_SHA, checked_frame, partitions, sha256,
)
from ml_freeze import STUDY, check, read_json
from ml_evaluate import check_lock, decision
from ml_metrics import counts, meets, pr_points, ranking_metrics
from model_catalog import MODELS
from package_submission import REFERENCE_BYTES

DASHBOARD = ROOT / "frontend/src/data/ml.json"
CSV_PATH = ROOT / "MODEL_COMPARISON.csv"
METRICS = ["accuracy", "precision", "recall", "f1", "f2", "balanced_accuracy",
           "mcc", "roc_auc", "average_precision", "brier", "fpr", "fnr", "tn", "fp", "fn", "tp"]


def overlap(train, frame, features):
    # Exact input equality. Never include label, difficulty or a row identifier.
    known = pd.MultiIndex.from_frame(train[features])
    return pd.MultiIndex.from_frame(frame[features]).isin(known)


def outcome(y, flagged):
    return counts((~y & ~flagged).sum(), (~y & flagged).sum(),
                  (y & ~flagged).sum(), (y & flagged).sum())


def errors(frame, y, flagged, scores, features):
    masks = {"fp": ~y & flagged, "fn": y & ~flagged, "tp": y & flagged, "tn": ~y & ~flagged}
    examples = {}
    for key, mask in masks.items():
        if mask.any():
            i = int(np.flatnonzero(mask)[0])
            examples[key] = {"row": int(frame.index[i]), "score": float(scores[i]),
                             "label": str(frame.attack_type.iloc[i]),
                             "values": frame[features].iloc[i].to_dict()}
    return {
        "examples": examples,
        "false_alarms_by_service": frame.loc[masks["fp"], "service"].value_counts().to_dict(),
        "misses_by_label": frame.loc[masks["fn"], "attack_type"].value_counts().to_dict(),
        "caught_by_label": frame.loc[masks["tp"], "attack_type"].value_counts().to_dict(),
    }


def cohort_report(cohort, train, frame, lock, saved):
    truth = (frame.label == "Suspicious").to_numpy()
    check(np.array_equal(frame.index, saved[cohort + "_row"])
          and np.array_equal(truth, saved[cohort + "_truth"]), f"Bad alignment in {cohort}")
    unseen = ~frame.attack_type.isin(train.attack_type.unique()).to_numpy()
    shared = {schema: overlap(train, frame, fields)
              for schema, fields in (("basic", BASIC), ("compact", COMPACT), ("full", FULL))}
    if cohort == "comparison":
        check(not shared["basic"].any(), "Identical input crossed the original split")
    unfamiliar = {field: sorted(set(frame[field]) - set(train[field])) for field in CATEGORIES}
    results = {}
    for key in lock[cohort]:
        raw = saved[cohort + "_" + key]
        check(raw.shape == truth.shape and np.isfinite(raw).all()
              and (raw >= 0).all() and (raw <= 1).all(), "Invalid saved scores")
        flagged = decision(raw, key, lock)
        point = {**outcome(truth, flagged), **ranking_metrics(truth, raw)}
        fields = (COMPACT if key == "ml_compact" else FULL if key == "ml_full"
                  else BASIC + (CATEGORIES + ["land", "wrong_fragment", "urgent"]
                                if key.endswith("_ext") else []))
        known = ~unseen
        schema = "compact" if key == "ml_compact" else "full" if key == "ml_full" else "basic"
        distinct = ~shared[schema]
        result = {"metrics": point, "all_targets": meets(point),
                  "novel_attacks": int((unseen & truth).sum()),
                  "novel_detected": int((unseen & truth & flagged).sum()),
                  "familiar_attacks": int((known & truth).sum()),
                  "familiar_detected": int((known & truth & flagged).sum()),
                  "no_shared_triple": outcome(truth[~shared["basic"]], flagged[~shared["basic"]]),
                  **errors(frame, truth, flagged, raw, fields)}
        if key.startswith("ml_"):
            result["pr"] = pr_points(truth, raw)
            result["without_matching_inputs"] = outcome(truth[distinct], flagged[distinct])
        results[key] = result
    original = decision(saved[cohort + "_dt_3"], "dt_3", lock)
    recommended = decision(saved[cohort + "_" + lock["recommended"]], lock["recommended"], lock)
    return {
        "rows": len(frame), "attacks": int(truth.sum()), "normal": int((~truth).sum()),
        "overlap_rows": {key: int(rows.sum()) for key, rows in shared.items()},
        "unseen_categories": unfamiliar, "unseen_attack_types": sorted(set(frame.attack_type[unseen])),
        "attack_counts": frame.attack_type.value_counts().to_dict(),
        "change_from_tree": {
            "newly_caught": int((truth & recommended & ~original).sum()),
            "newly_missed": int((truth & ~recommended & original).sum()),
            "new_false_alarms": int((~truth & recommended & ~original).sum()),
            "resolved_false_alarms": int((~truth & ~recommended & original).sum()),
        },
        "models": results,
    }


def evaluation(folder):
    digest = REFERENCE_BYTES["artifacts/ml_v1/freeze.json"]
    lock = check_lock(folder, digest)
    scores = folder / "scores.npz"
    checksum = sha256(scores)
    check(checksum == REFERENCE_BYTES["artifacts/ml_v1/scores.npz"], "Score archive changed")
    train, heldout = partitions()
    independent = checked_frame(ROOT / "data/raw/KDDTest+.txt", TEST_SHA, 22544)
    report = {"freeze_sha256": digest, "scores_sha256": checksum,
              "recommended": lock["recommended"]}
    with np.load(scores, allow_pickle=False) as saved:
        check(saved["lock"].item() == digest, "Scores were not produced by this freeze")
        expected = {"lock"}
        for cohort, frame in (("comparison", heldout), ("independent", independent)):
            expected.update(cohort + "_" + key for key in ["row", "truth", *lock[cohort]])
            report[cohort] = cohort_report(cohort, train, frame, lock, saved)
            report[cohort]["dataset"] = DATASETS[cohort]
        check(set(saved.files) == expected, "Unexpected evaluation runs")
    history = read_json(folder / "history.json")["models"]
    for m in MODELS:
        old = history[m["id"]]["heldout"]
        new = report["comparison"]["models"][m["id"]]["metrics"]
        check(old["confusion_matrix"] == [[new["tn"], new["fp"]], [new["fn"], new["tp"]]],
              "Historical scores differ")
    return report


DATASETS = {"comparison": "KDDTrain+ seed-42 retrospective", "independent": "KDDTest+ clean test"}


def dashboard(report):
    """Export aggregate test figures only. Training templates live in ml_models.json."""
    summary = {key: report[key] for key in ("recommended", "freeze_sha256", "scores_sha256")}
    for cohort in DATASETS:
        section = report[cohort]
        summary[cohort] = {
            **{key: section[key] for key in ("dataset", "rows", "attacks", "normal")},
            "metrics": {key: entry["metrics"] for key, entry in section["models"].items()},
        }
    return summary


def comparison_csv(folder, report):
    """Keep scores on distinct populations on separate, explicitly marked rows."""
    lock = read_json(folder / "freeze.json")
    records = read_json(folder / "trials.json")
    history = read_json(folder / "history.json")["models"]
    out = io.StringIO(newline="")
    fields = ["dataset", "model", "trial", "algorithm", "feature_set", "feature_count",
              "point", "threshold", "weights", "params", "seed", "rows", *METRICS, "all_targets",
              "cv_train_seconds", "cv_predict_seconds", "train_seconds", "predict_seconds", "model_bytes"]
    writer = csv.DictWriter(out, fields, lineterminator="\n")
    writer.writeheader()

    def append(name, metrics, info, dataset, point, threshold):
        writer.writerow({
            **info, "dataset": dataset, "model": name, "point": point, "threshold": threshold,
            "rows": sum(metrics[k] for k in ("tn", "fp", "fn", "tp")),
            **{k: metrics[k] for k in METRICS}, "all_targets": meets(metrics),
        })

    def trial_info(key, *, frozen_bytes=None):
        r = records[key]
        spec = r["spec"]
        info = {
            "trial": key, "algorithm": spec["algorithm"], "feature_set": spec["schema"],
            "feature_count": len(spec["features"]), "weights": spec["weights"], "seed": spec["seed"],
            "params": json.dumps(spec["params"], sort_keys=True),
        }
        if frozen_bytes is not None:
            # Trial timings describe validation, not the frozen evaluation run.
            return {**info, "model_bytes": frozen_bytes}
        return {**info, **{k: r[k] for k in ("cv_train_seconds", "cv_predict_seconds",
                                             "train_seconds", "predict_seconds", "model_bytes")}}

    for key, entry in records.items():
        for point in ("default", "tuned"):
            m = entry[point]
            append(key, m, trial_info(key), "KDDTrain+ grouped OOF 2026", point, m["threshold"])
    for schema, selection in lock["selected"].items():
        m = selection["second_partition"]["pooled"]
        append(selection["id"], m, trial_info(selection["key"]),
               "KDDTrain+ grouped OOF 2027", "fixed sensitivity", m["threshold"])
    for cohort, label in DATASETS.items():
        # Saved JSON sorts object keys. Keep the CSV in the original frozen order.
        for name in lock[cohort]:
            result = report[cohort]["models"][name]
            if name.startswith("ml_"):
                entry = lock["selected"][name[3:]]
                info = trial_info(entry["key"], frozen_bytes=entry["bytes"])
                rule, cut = "frozen >=", entry["threshold"]
            else:
                original = history[name]
                info = {
                    "algorithm": "Decision Tree" if name.startswith("dt_") else "Random Forest",
                    "feature_set": "basic" if name.endswith("_3") else "nine",
                    "feature_count": 3 if name.endswith("_3") else 9, "seed": 42,
                    "params": json.dumps(original["settings"], sort_keys=True),
                    "model_bytes": original["bytes"],
                }
                rule, cut = "original >", .50
            append(name, result["metrics"], info, label, rule, cut)
    return out.getvalue()


def render_json(data, pretty=False):
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      indent=2 if pretty else None, separators=None if pretty else (",", ":"))
    return (text + "\n").encode("utf-8")


def reports(folder):
    report = evaluation(folder)
    return report, {
        "evaluation.json": render_json(report, pretty=True),
        "ml.json": render_json(dashboard(report)),
        "MODEL_COMPARISON.csv": comparison_csv(folder, report).encode("utf-8"),
    }


def publish(folder):
    report, items = reports(folder)
    destinations = {key: folder / key for key in items}
    if folder.resolve() == STUDY.resolve():
        destinations.update({"ml.json": DASHBOARD, "MODEL_COMPARISON.csv": CSV_PATH})
    for name, output in destinations.items():
        if output.exists():
            check(output.read_bytes() == items[name], f"Different report exists at {output}")
        else:
            with output.open("xb") as f:
                f.write(items[name])
    for cohort in ("comparison", "independent"):
        print(DATASETS[cohort], report[cohort]["rows"], "rows")
        for key, item in report[cohort]["models"].items():
            m = item["metrics"]
            print(f"{key:12} TP {m['tp']:5} FN {m['fn']:5} FP {m['fp']:5} TN {m['tn']:5} "
                  f"recall {m['recall']:.4%} accuracy {m['accuracy']:.4%} "
                  f"precision {m['precision']:.4%} F1 {m['f1']:.4%} FPR {m['fpr']:.4%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=STUDY)
    args = parser.parse_args()
    publish(args.out)
