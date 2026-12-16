r"""Stage 3 checks: independently verify the saved artifacts.

How to run (from the project folder, with the virtual environment active):
    python verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3

It re-reads the prepared CSV and the three artifacts, recomputes everything it
can, and prints PASS or FAIL for each check. Exit status is 0 only if all pass.

Only load model files you created yourself: joblib files can run code when loaded.
"""

import csv
import hashlib
import json
import math
import os
import random
import sys

from pipeline_files import checked_rows
from train_model import MODEL_SETTINGS, load_records

try:
    import joblib
    from sklearn.tree import DecisionTreeClassifier
except (ImportError, OSError):
    print("ERROR: joblib/scikit-learn is not installed for this Python.")
    print(r"Activate the virtual environment first:  .\.venv312\Scripts\Activate.ps1")
    sys.exit(1)

FEATURES = ["duration_seconds", "bytes_sent", "bytes_received"]
LABELS = ["Normal", "Suspicious"]

results = []  # (passed, description)


def check(passed, description):
    results.append((bool(passed), description))
    print(f"[{'PASS' if passed else 'FAIL'}] {description}")


def close(a, b):
    return math.isclose(a, b, rel_tol=0, abs_tol=1e-12)


def expected_heldout(dataset, seed):
    """Reconstruct the documented split without using the training split function."""
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Invalid training seed in evaluation.json.")
    groups = {}
    for number, (triple, _label) in dataset.items():
        groups.setdefault(triple, []).append(number)
    triples = sorted(groups)
    random.Random(seed).shuffle(triples)
    heldout = set()
    for triple in triples:
        heldout.update(groups[triple])
        if 5 * len(heldout) >= len(dataset):
            break
    return heldout


def main():
    results.clear()
    if len(sys.argv) != 3:
        print("Usage: python verify_stage3.py <prepared-csv> <artifacts-folder>")
        sys.exit(2)
    csv_path, folder = sys.argv[1], sys.argv[2]
    model_path = os.path.join(folder, "model.joblib")
    eval_path = os.path.join(folder, "evaluation.json")
    pred_path = os.path.join(folder, "heldout_predictions.csv")

    for path in (csv_path, model_path, eval_path, pred_path):
        if not os.path.isfile(path):
            print(f"ERROR: missing file {path}")
            sys.exit(1)

    # --- Load everything ---------------------------------------------------
    with open(csv_path, "rb") as f:
        input_hash = hashlib.sha256(f.read()).hexdigest().upper()
    dataset = {n: (triple, label) for n, triple, label in load_records(csv_path)}
    with open(eval_path, encoding="utf-8-sig") as f:
        ev = json.load(f)
    columns = ["row_number", *FEATURES, "true_label", "model_prediction", "baseline_prediction"]
    preds = [row for _, row in checked_rows(pred_path, columns)]

    # --- Input and coverage ------------------------------------------------
    check(ev["input_sha256"] == input_hash, f"input SHA-256 matches evaluation.json ({input_hash[:12]}...)")
    check(ev["total_records"] == len(dataset) and ev["features"] == FEATURES
          and ev["positive_class"] == "Suspicious",
          f"total records = {len(dataset)} and feature and label definitions match")

    held = [int(p["row_number"]) for p in preds]
    held_set = set(held)
    check(held == sorted(held_set), f"held-out row numbers are unique and ordered ({len(held)} rows)")
    check(held_set <= set(dataset), "every held-out row number exists in the dataset")
    if not held_set <= set(dataset):
        raise ValueError("Cannot compare out-of-range row numbers to the source CSV.")
    train_set = set(dataset) - held_set
    check(held_set == expected_heldout(dataset, ev["seed"]),
          f"seed {ev['seed']} reproduces {len(train_set)} training and {len(held_set)} held-out rows")
    check(ev["heldout_counts"]["total"] == len(held_set) and ev["training_counts"]["total"] == len(train_set)
          and close(ev["heldout_fraction_actual"], len(held_set) / len(dataset)),
          "partition totals and held-out fraction match evaluation.json")

    # --- The predictions file matches the dataset --------------------------
    mismatched = [p["row_number"] for p in preds
                  if dataset[int(p["row_number"])] !=
                  (tuple(int(p[k]) for k in FEATURES), p["true_label"])]
    check(not mismatched, "held-out features and true labels match the dataset rows")

    # --- Grouping and class balance ---------------------------------------
    train_triples = {dataset[n][0] for n in train_set}
    held_triples = {dataset[n][0] for n in held_set}
    shared = train_triples & held_triples
    check(not shared, f"no predictor triple appears in both partitions "
                      f"({len(train_triples)} training / {len(held_triples)} held-out triples)")
    check(len(train_triples) + len(held_triples) == ev["distinct_predictor_triples"],
          "distinct triples match evaluation.json")

    for name, rows, key in (("training", train_set, "training_counts"), ("held-out", held_set, "heldout_counts")):
        counts = {lab: sum(1 for n in rows if dataset[n][1] == lab) for lab in LABELS}
        check(min(counts.values()) > 0, f"{name} partition has both labels {counts}")
        check(all(ev[key][lab] == counts[lab] for lab in LABELS), f"{name} class counts match evaluation.json")

    # --- Reload the model and reproduce its predictions --------------------
    try:
        model = joblib.load(model_path)
    except Exception as error:
        raise ValueError(f"Cannot read '{model_path}': {error}") from error
    if not isinstance(model, DecisionTreeClassifier) or not hasattr(model, "tree_"):
        raise ValueError("Expected a fitted decision tree in model.joblib.")
    settings_match = (ev["model"]["type"] == type(model).__name__
                      and ev["model"]["settings"] == MODEL_SETTINGS
                      and all(model.get_params()[k] == v for k, v in MODEL_SETTINGS.items())
                      and model.random_state == ev["seed"] and list(model.classes_) == LABELS
                      and model.n_features_in_ == len(FEATURES)
                      and model.tree_.n_node_samples[0] == len(train_set))
    reproduced = [str(x) for x in model.predict([list(dataset[n][0]) for n in held])]
    check(settings_match and reproduced == [p["model_prediction"] for p in preds],
          "reloaded tree matches training settings, training size and all held-out predictions")

    # --- Baseline -----------------------------------------------------------
    train_counts = {lab: sum(1 for n in train_set if dataset[n][1] == lab) for lab in LABELS}
    majority = max(LABELS, key=lambda lab: train_counts[lab])
    check(ev["baseline"]["majority_class"] == majority, f"baseline class is the training majority ({majority})")
    check(all(p["baseline_prediction"] == majority for p in preds), "every baseline prediction is the majority class")

    # --- Recompute confusion matrices and metrics --------------------------
    truth = [p["true_label"] for p in preds]
    for name, column, key in (("model", "model_prediction", "model_results"),
                              ("baseline", "baseline_prediction", "baseline_results")):
        guesses = [p[column] for p in preds]
        matrix = [[sum(1 for t, g in zip(truth, guesses) if t == tl and g == gl) for gl in LABELS]
                  for tl in LABELS]
        check(sum(map(sum, matrix)) == len(held_set), f"{name} confusion matrix sums to {len(held_set)}")
        tn, fp = matrix[0]
        fn, tp = matrix[1]
        counts = {"true_negatives": tn, "false_positives": fp, "false_negatives": fn, "true_positives": tp}
        check(matrix == ev[key]["confusion_matrix"] and all(ev[key][k] == v for k, v in counts.items()),
              f"{name} confusion matrix and error counts match evaluation.json {matrix}")
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        recomputed = {
            "accuracy": (tp + tn) / len(held_set),
            "precision": precision,
            "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        }
        check(all(close(recomputed[m], ev[key][m]) for m in recomputed),
              f"{name} accuracy/precision/recall/F1 match evaluation.json "
              + " ".join(f"{m}={recomputed[m]:.4f}" for m in recomputed))

    failed = sum(1 for ok, _ in results if not ok)
    print()
    print(f"{len(results) - failed} of {len(results)} checks passed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    try:
        main()
    except (OSError, csv.Error, ValueError, KeyError, TypeError, IndexError, OverflowError) as error:
        sys.exit(f"ERROR: Cannot verify Stage 3: {error}")
