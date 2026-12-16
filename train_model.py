r"""Stage 3: train and evaluate a classifier on held-out labeled records.

How to run (from the project folder, with the virtual environment active):
    python train_model.py data\prepared\nsl_kdd_train.csv artifacts\stage3 --seed 42

Inputs:  the prepared 4-column CSV from Stage 2.
Outputs (in the output folder):
    model.joblib                 the fitted decision tree
    evaluation.json              seed, input hash, split counts, confusion matrices, metrics
    heldout_predictions.csv      one line per held-out record with both predictions

Needs scikit-learn (see requirements.txt).
"""

import argparse
import csv
import hashlib
import json
import os
import random
import sys

from pipeline_files import checked_rows, staged_outputs
from prepare_data import parse_measurement

try:
    import joblib
    import numpy as np
    import sklearn
    from sklearn.tree import DecisionTreeClassifier
except (ImportError, OSError) as error:
    print(f"ERROR: scikit-learn could not be loaded for this Python ({error}).")
    print(r"Activate the virtual environment first:  .\.venv312\Scripts\Activate.ps1")
    print(r"(see documentation\INSTALLATION_GUIDE.md for setup steps)")
    sys.exit(1)

FEATURES = ["duration_seconds", "bytes_sent", "bytes_received"]
LABELS = ["Normal", "Suspicious"]   # order used for every confusion matrix
POSITIVE = "Suspicious"             # the class we are trying to detect
HELDOUT_FRACTION = 0.20             # aim: about 20% of records held out

# The model is deliberately simple. A depth limit stops the tree from memorising
# every training record; min_samples_leaf stops tiny, noisy leaves.
MODEL_SETTINGS = {"max_depth": 6, "min_samples_leaf": 20}
MAX_MEASUREMENT = int(np.finfo(np.float32).max)  # Trees compare 32-bit floating-point values.


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def training_number(text, column, row_number):
    try:
        number = parse_measurement(text)
    except ValueError:
        raise ValueError(f"Row {row_number}: {column} must be a nonnegative whole number.") from None
    if number > MAX_MEASUREMENT:
        raise ValueError(f"Row {row_number}: {column} is too large for the model.")
    return number


def load_records(csv_path):
    """Return a list of (row_number, (duration, sent, received), label).

    row_number counts data rows from 1 (the header is not counted), the same
    way check_csv.py counts them.
    """
    records = []
    for row_number, row in checked_rows(csv_path, FEATURES + ["label"]):
        triple = tuple(training_number(row[name], name, row_number) for name in FEATURES)
        label = row["label"]
        if label not in LABELS:
            raise ValueError(f"Row {row_number}: unexpected label {label!r}")
        records.append((row_number, triple, label))
    return records


def grouped_split(records, seed):
    """Choose held-out rows so every copy of a predictor triple stays together.

    1. List the distinct triples in sorted order (so the starting order never
       depends on the file layout or on Python's hashing).
    2. Shuffle that list with random.Random(seed).
    3. Walk the shuffled list, moving whole groups into the held-out set until it
       holds at least HELDOUT_FRACTION of all records.
    """
    rows_by_triple = {}
    for row_number, triple, _label in records:
        rows_by_triple.setdefault(triple, []).append(row_number)

    triples = sorted(rows_by_triple)
    random.Random(seed).shuffle(triples)

    target = HELDOUT_FRACTION * len(records)
    heldout_rows = set()
    for triple in triples:
        if len(heldout_rows) >= target:
            break
        heldout_rows.update(rows_by_triple[triple])
    return heldout_rows, len(triples)


def count_labels(labels):
    return {name: labels.count(name) for name in LABELS}


def confusion_matrix(true_labels, predicted_labels):
    """Rows are the TRUE label, columns are the PREDICTED label, in LABELS order."""
    if len(true_labels) != len(predicted_labels):
        raise ValueError("There must be exactly one prediction per label.")
    matrix = [[0, 0], [0, 0]]
    for truth, guess in zip(true_labels, predicted_labels):
        matrix[LABELS.index(truth)][LABELS.index(guess)] += 1
    return matrix


def metrics_from_matrix(matrix):
    """Accuracy, precision, recall and F1 with Suspicious as the positive class.

    A ratio whose bottom number is 0 (for example, precision when the model never
    predicts Suspicious) is reported as 0.0.
    """
    p = LABELS.index(POSITIVE)
    n = 1 - p
    tp, fn = matrix[p][p], matrix[p][n]
    fp, tn = matrix[n][p], matrix[n][n]
    total = tp + fn + fp + tn

    def ratio(top, bottom):
        return top / bottom if bottom else 0.0

    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    return {
        "true_positives": tp, "false_negatives": fn,
        "false_positives": fp, "true_negatives": tn,
        "accuracy": ratio(tp + tn, total),
        "precision": precision,
        "recall": recall,
        "f1": ratio(2 * precision * recall, precision + recall),
    }


def describe(name, matrix, metrics):
    print(f"{name}:")
    print("                      predicted Normal  predicted Suspicious")
    print(f"  true Normal       {matrix[0][0]:>18}  {matrix[0][1]:>20}")
    print(f"  true Suspicious   {matrix[1][0]:>18}  {matrix[1][1]:>20}")
    print(f"  accuracy {metrics['accuracy']:.4f}  precision {metrics['precision']:.4f}  "
          f"recall {metrics['recall']:.4f}  F1 {metrics['f1']:.4f}")


def main():
    parser = argparse.ArgumentParser(description="Train and evaluate the Stage 3 model.")
    parser.add_argument("input_csv", help=r"prepared CSV, e.g. data\prepared\nsl_kdd_train.csv")
    parser.add_argument("output_dir", help=r"folder for the artifacts, e.g. artifacts\stage3")
    parser.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    args = parser.parse_args()

    if not os.path.isfile(args.input_csv):
        print(f"ERROR: Could not find the input file '{args.input_csv}'.")
        sys.exit(1)

    if not 0 <= args.seed < 2**32:
        raise ValueError("The seed must be a whole number from 0 to 4294967295.")
    input_hash = file_sha256(args.input_csv)
    records = load_records(args.input_csv)
    heldout_rows, distinct_triples = grouped_split(records, args.seed)

    train = [r for r in records if r[0] not in heldout_rows]
    test = [r for r in records if r[0] in heldout_rows]   # stays in row order

    train_counts = count_labels([r[2] for r in train])
    test_counts = count_labels([r[2] for r in test])
    for part, counts in (("training", train_counts), ("held-out", test_counts)):
        if min(counts.values()) == 0:
            print(f"ERROR: the {part} partition is missing a class: {counts}")
            sys.exit(1)

    # Fit the model on training records only.
    model = DecisionTreeClassifier(random_state=args.seed, **MODEL_SETTINGS)
    model.fit([list(r[1]) for r in train], [r[2] for r in train])

    # Baseline: always predict the most common training label.
    majority = max(LABELS, key=lambda name: train_counts[name])

    true_labels = [r[2] for r in test]
    model_predictions = [str(p) for p in model.predict([list(r[1]) for r in test])]
    baseline_predictions = [majority] * len(test)

    model_matrix = confusion_matrix(true_labels, model_predictions)
    baseline_matrix = confusion_matrix(true_labels, baseline_predictions)
    model_metrics = metrics_from_matrix(model_matrix)
    baseline_metrics = metrics_from_matrix(baseline_matrix)

    matrix_note = ("rows = true label, columns = predicted label, both in the order "
                   + str(LABELS))
    evaluation = {
        "seed": args.seed,
        "input_sha256": input_hash,
        "total_records": len(records),
        "distinct_predictor_triples": distinct_triples,
        "split_rule": ("Distinct (duration_seconds, bytes_sent, bytes_received) triples are "
                       "sorted, shuffled with random.Random(seed), then moved whole into the "
                       f"held-out set until it holds at least {HELDOUT_FRACTION:.0%} of records."),
        "training_counts": {**train_counts, "total": len(train)},
        "heldout_counts": {**test_counts, "total": len(test)},
        "heldout_fraction_actual": len(test) / len(records),
        "features": FEATURES,
        "positive_class": POSITIVE,
        "model": {"type": "DecisionTreeClassifier", "settings": MODEL_SETTINGS,
                  "scikit_learn_version": sklearn.__version__},
        "baseline": {"type": "always predict the training-set majority class",
                     "majority_class": majority},
        "confusion_matrix_layout": matrix_note,
        "model_results": {"confusion_matrix": model_matrix, **model_metrics},
        "baseline_results": {"confusion_matrix": baseline_matrix, **baseline_metrics},
    }
    names = ["model.joblib", "heldout_predictions.csv", "evaluation.json"]
    with staged_outputs(args.output_dir, names, [args.input_csv]) as stage:
        joblib.dump(model, stage / "model.joblib")
        with open(stage / "heldout_predictions.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["row_number", *FEATURES, "true_label",
                             "model_prediction", "baseline_prediction"])
            for (row_number, triple, label), m, b in zip(test, model_predictions, baseline_predictions):
                writer.writerow([row_number, *triple, label, m, b])
        with open(stage / "evaluation.json", "w", encoding="utf-8") as f:
            json.dump(evaluation, f, indent=2)
            f.write("\n")
        if file_sha256(args.input_csv) != input_hash:
            raise ValueError("The input changed during training. Run training again with a stable file.")

    print(f"Input: {args.input_csv}  ({len(records)} records, {distinct_triples} distinct triples)")
    print(f"Seed:  {args.seed}")
    print(f"Training records: {len(train)}  (Normal {train_counts['Normal']}, "
          f"Suspicious {train_counts['Suspicious']})")
    print(f"Held-out records: {len(test)}  (Normal {test_counts['Normal']}, "
          f"Suspicious {test_counts['Suspicious']})  = {len(test) / len(records):.2%} of all")
    print()
    describe("Decision tree (held-out)", model_matrix, model_metrics)
    print()
    describe(f"Baseline: always '{majority}' (held-out)", baseline_matrix, baseline_metrics)
    print()
    print("Saved:")
    for name in names:
        print(f"  {os.path.join(args.output_dir, name)}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"ERROR: {error}")
