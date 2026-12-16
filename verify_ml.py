"""Check the frozen score cache and optional evaluation report without running a model."""
import argparse
import math
import sys
from zipfile import BadZipFile

import numpy as np
from sklearn import metrics

from ml_evaluate import check_lock
from ml_features import ROOT, TEST_SHA, checked_frame, partitions, sha256
from ml_freeze import STUDY, check, read_json
from package_submission import REFERENCE_BYTES


COHORTS = {"comparison": "KDDTrain+ retrospective holdout", "independent": "KDDTest+ independent test"}


def measure(truth, scores, key, lock):
    """Reproduce the two tie rules and check the exporter's formulas independently."""
    if key.startswith("ml_"):
        flags = scores >= lock["selected"][key[3:]]["threshold"]
    else:
        flags = scores > .5  # The original classifiers pick Normal on a tie.
    tn, fp, fn, tp = metrics.confusion_matrix(truth, flags, labels=[False, True]).ravel().tolist()
    return {
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "accuracy": metrics.accuracy_score(truth, flags),
        "precision": metrics.precision_score(truth, flags, zero_division=0),
        "recall": metrics.recall_score(truth, flags),
        "f1": metrics.f1_score(truth, flags),
        "f2": metrics.fbeta_score(truth, flags, beta=2),
        "balanced_accuracy": metrics.balanced_accuracy_score(truth, flags),
        "mcc": metrics.matthews_corrcoef(truth, flags),
        "fpr": fp / (fp + tn), "fnr": fn / (fn + tp),
        "roc_auc": metrics.roc_auc_score(truth, scores),
        "average_precision": metrics.average_precision_score(truth, scores),
        "brier": metrics.brier_score_loss(truth, scores),
    }


def check_report(report, cohort, results, truth):
    section = report[cohort]
    check((section["rows"], section["attacks"], section["normal"])
          == (len(truth), int(truth.sum()), int((~truth).sum())), f"Wrong totals in {cohort}")
    models = section["models"]
    check(models.keys() == results.keys(), f"Wrong models in {cohort}")
    for key, expected in results.items():
        actual = models[key]["metrics"]
        check(actual.keys() == expected.keys(), f"Wrong metrics for {cohort} {key}")
        for name, value in expected.items():
            check(type(actual[name]) in (int, float)
                  and math.isclose(actual[name], value, rel_tol=0, abs_tol=1e-12),
                  f"Wrong {name} for {cohort} {key}")


def verify(folder=STUDY):
    digest = REFERENCE_BYTES["artifacts/ml_v1/freeze.json"]
    lock = check_lock(folder, digest)
    path = folder / "scores.npz"
    checksum = sha256(path)
    check(checksum == REFERENCE_BYTES.get("artifacts/ml_v1/scores.npz"),
          "Missing or mismatched scores.npz SHA-256")
    report_path = folder / "evaluation.json"
    report = None
    if report_path.exists():
        report = read_json(report_path)
        check(report["freeze_sha256"] == digest and report["scores_sha256"] == checksum
              and report["recommended"] == lock["recommended"], "Wrong evaluation provenance")

    history = read_json(folder / "history.json")["models"]
    results = {}
    with np.load(path, allow_pickle=False) as saved:
        expected = {"lock"}
        for cohort in COHORTS:
            expected.update(f"{cohort}_{key}" for key in ["row", "truth", *lock[cohort]])
        check(sorted(saved.files) == sorted(expected), "Missing, extra or duplicate score arrays")
        marker = saved["lock"]
        check(marker.shape == () and marker.dtype == np.dtype("U64") and marker.item() == digest,
              "Wrong score cache lock")

        frames = {"comparison": partitions()[1],
                  "independent": checked_frame(ROOT / "data/raw/KDDTest+.txt", TEST_SHA, 22544)}
        for cohort, frame in frames.items():
            rows = saved[cohort + "_row"]
            truth = saved[cohort + "_truth"]
            check(rows.dtype == np.int64 and np.array_equal(rows, frame.index),
                  f"Bad row alignment in {cohort}")
            check(truth.dtype == np.bool_ and np.array_equal(truth, frame.label == "Suspicious"),
                  f"Bad truth alignment in {cohort}")
            results[cohort] = {}
            for key in lock[cohort]:
                scores = saved[f"{cohort}_{key}"]
                check(scores.dtype == np.float64 and scores.shape == truth.shape
                      and np.isfinite(scores).all() and (scores >= 0).all() and (scores <= 1).all(),
                      f"Invalid scores for {cohort} {key}")
                point = measure(truth, scores, key, lock)
                if cohort == "comparison" and not key.startswith("ml_"):
                    matrix = [[point["tn"], point["fp"]], [point["fn"], point["tp"]]]
                    check(matrix == history[key]["heldout"]["confusion_matrix"],
                          f"Historical confusion matrix changed for {key}")
                results[cohort][key] = point
            if report is not None:
                check_report(report, cohort, results[cohort], truth)
    return results


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        results = verify()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, BadZipFile) as exc:
        print(f"Verification failed: {exc}", file=sys.stderr)
        return 1
    for cohort, models in results.items():
        print(COHORTS[cohort], "(both 90% = recall and accuracy each at least 90%)")
        for key, m in models.items():
            reached = m["recall"] >= .90 and m["accuracy"] >= .90
            print(f"{key:12} TN {m['tn']:5} FP {m['fp']:5} FN {m['fn']:5} TP {m['tp']:5} "
                  f"recall {m['recall']:.4%} precision {m['precision']:.4%} "
                  f"accuracy {m['accuracy']:.4%} F1 {m['f1']:.4%} FPR {m['fpr']:.4%} "
                  f"both 90% {'YES' if reached else 'NO'}")
    print("OK: verified frozen scores and historical confusion matrices.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
