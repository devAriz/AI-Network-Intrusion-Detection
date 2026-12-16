r"""Stage 6 checks: independently verify the saved comparison.

How to run (from the project folder):
    .\.venv312\Scripts\python.exe verify_stage6.py

It re-reads artifacts\stage6 and artifacts\stage3, recomputes what it can, runs the
prediction command for every model on the full held-out set, and prints PASS or FAIL
for each check. Exit status is 0 only if all pass.
"""

import argparse
import csv
import json
import math
import os
import subprocess
import sys
import tempfile
from collections import Counter

import predict_csv
import train_compare
from pipeline_files import checked_rows
from train_model import FEATURES, LABELS, POSITIVE, confusion_matrix, file_sha256, metrics_from_matrix
from verify_stage3 import expected_heldout

STAGE6 = os.path.join("artifacts", "stage6")
STAGE3_PREDICTIONS = os.path.join("artifacts", "stage3", "heldout_predictions.csv")
FAMILIES = ["dt_3", "rf_3", "dt_ext", "rf_ext"]
results = []


def check(passed, description):
    results.append(bool(passed))
    print(f"[{'PASS' if passed else 'FAIL'}] {description}")


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def close(a, b):
    return math.isclose(a, b, rel_tol=0, abs_tol=1e-12)


def check_validation(evaluation, train, folds):
    """Recompute the baseline and verify the grid, fold means and tie-breaking."""
    baseline = []
    for k in range(train_compare.FOLDS):
        fit, check_part = train[folds != k], train[folds == k]
        counts = Counter(fit["label"])
        majority = max(LABELS, key=counts.get)
        baseline.append(train_compare.score(check_part["label"], [majority] * len(check_part)))
    expected = [("baseline", {"predict": "fold majority"})]
    for family in FAMILIES:
        expected.extend((family, settings) for settings in train_compare.FAMILIES[family]["grid"])
    scores = evaluation["validation_results"]
    if [(s["family"], s["settings"]) for s in scores] != expected:
        raise ValueError("The validation grid is incomplete or out of order.")
    if any(scores[0][name] != value for name, value in train_compare.average(baseline).items()):
        raise ValueError("The validation baseline differs from the fold training majorities.")

    best = {}
    for result in scores[1:]:
        family = result["family"]
        fold_f1 = result["fold_f1"]
        values = [result[key] for key in ("f1", "precision", "recall", "accuracy")]
        if (len(fold_f1) != train_compare.FOLDS or not all(0 <= v <= 1 for v in values + fold_f1)
                or not close(sum(fold_f1) / len(fold_f1), result["f1"])):
            raise ValueError(f"{family} has invalid validation scores or mean F1.")
        previous = best.get(family)
        if previous is None or (result["f1"], result["recall"]) > (previous["f1"], previous["recall"]):
            best[family] = result
    chosen = evaluation["chosen_on_validation"]
    check(all(chosen[f][k] == best[f][k] for f in FAMILIES for k in ("settings", "f1", "precision", "recall")),
          "validation grid, fold means, baseline and best settings match the saved scores")
    check(all(best[f]["settings"] == evaluation["heldout_results"][f]["settings"] for f in FAMILIES),
          "the held-out reports use the validation-chosen settings")
    top = max(FAMILIES, key=lambda family: (best[family]["f1"], best[family]["recall"]))
    check(top == evaluation["selected_family"], f"selected family '{top}' has the best validation F1")


def model_matches(model, family, saved, categories):
    spec = train_compare.FAMILIES[family]
    expected_categories = {c: values for c, values in categories.items() if c in spec["features"]}
    if (model.features != spec["features"] or saved["features"] != spec["features"]
            or model.categories != expected_categories or model.is_bundle != (family != "dt_3")):
        return False
    estimator = model.estimator
    if model.is_bundle:
        if list(estimator.feature_names_in_) != spec["features"]:
            return False
        if expected_categories:
            encoder = estimator.named_steps["encode"].named_transformers_["text"]
            learned = dict(zip(encoder.feature_names_in_, map(list, encoder.categories_)))
            if learned != expected_categories:
                return False
        estimator = estimator.named_steps["model"]
    expected_type = (train_compare.DecisionTreeClassifier if spec["kind"] == "tree"
                     else train_compare.RandomForestClassifier)
    return (isinstance(estimator, expected_type) and estimator.random_state == train_compare.SEED
            and all(estimator.get_params()[k] == v for k, v in saved["settings"].items()))


def main():
    results.clear()
    parser = argparse.ArgumentParser(description="Verify local, trusted Stage 6 artifacts.")
    parser.add_argument("folder", nargs="?", default=STAGE6, help="Stage 6 output folder")
    folder = parser.parse_args().folder
    with open(os.path.join(folder, "evaluation.json"), encoding="utf-8") as source:
        evaluation = json.load(source)
    features = train_compare.EXTENDED_FEATURES
    columns = ["row_number", *features, "true_label", "attack_type", "baseline", *FAMILIES]
    heldout = [r for _, r in checked_rows(os.path.join(folder, "heldout_predictions.csv"), columns)]
    basic_columns = ["row_number", *FEATURES, "true_label", "model_prediction", "baseline_prediction"]
    stage3 = [r for _, r in checked_rows(STAGE3_PREDICTIONS, basic_columns)]
    truth = [r["true_label"] for r in heldout]
    path = evaluation["input_file"]
    if file_sha256(path) != evaluation["input_sha256"]:
        raise ValueError("The input SHA-256 differs from evaluation.json. Check the extended CSV.")
    if (evaluation["seed"] != train_compare.SEED or evaluation["basic_features"] != FEATURES
            or evaluation["extended_features"] != features or evaluation["positive_class"] != POSITIVE):
        raise ValueError("The seed, feature list or positive class differs from the Stage 6 definition.")
    table = train_compare.load_table(path)
    dataset = {n: ((d, s, b), label) for n, d, s, b, label in
               table[["row_number", *FEATURES, "label"]].itertuples(index=False, name=None)}
    heldout_numbers = expected_heldout(dataset, evaluation["seed"])
    is_heldout = table["row_number"].isin(heldout_numbers)
    train, test = table[~is_heldout], table[is_heldout]
    categories = {c: sorted(train[c].unique()) for c in train_compare.CATEGORY_COLUMNS}
    counts = {}
    for name, part in (("training", train), ("heldout", test)):
        counts[name] = {**Counter(part["label"]), "total": len(part)}
        if set(part["label"]) != set(LABELS):
            raise ValueError(f"The {name} partition must contain both classes.")

    # 1. Same held-out rows as Stage 3
    check([r["row_number"] for r in heldout] == [r["row_number"] for r in stage3]
          == [str(n) for n in sorted(heldout_numbers)] and evaluation["split"]["heldout_same_as_stage3"] is True,
          f"input hash and seeded split agree with Stage 3 ({len(heldout)} held-out rows)")
    saved_rows = [[r[c] for c in [*features, "true_label", "attack_type"]] for r in heldout]
    source_rows = test[[*features, "label", "attack_type"]].astype(str).values.tolist()
    check(saved_rows == source_rows and all(r[c] == s[c] for r, s in zip(heldout, stage3) for c in FEATURES),
          "all nine held-out features, true labels and attack types match the source rows")
    check(truth == [s["true_label"] for s in stage3] and counts == evaluation["split"]["counts"]
          and categories == evaluation["category_values"],
          "Stage 3 labels, partition counts and training-only category lists match")
    check([r["dt_3"] for r in heldout] == [s["model_prediction"] for s in stage3],
          "dt_3 predictions equal the Stage 3 model's saved predictions")

    # 1b. The split itself: no triple on both sides, and each fold keeps triples whole
    triple = lambda part: set(zip(*(part[c] for c in ("duration_seconds", "bytes_sent", "bytes_received"))))
    check(not (triple(train) & triple(test)),
          "no (duration, bytes_sent, bytes_received) triple is in both training and held-out")
    folds = train_compare.assign_folds(train, evaluation["seed"])
    fold_of = {}
    whole = all(fold_of.setdefault(t, k) == k for t, k in
                zip(zip(train["duration_seconds"], train["bytes_sent"], train["bytes_received"]), folds))
    check(whole and [int((folds == k).sum()) for k in range(train_compare.FOLDS)]
          == evaluation["split"]["fold_sizes"],
          f"validation folds keep every triple whole; sizes {evaluation['split']['fold_sizes']}")

    # 2. Metrics recomputed from the saved predictions
    for family in ["baseline", *FAMILIES]:
        saved = evaluation["heldout_results"][family]
        matrix = confusion_matrix(truth, [r[family] for r in heldout])
        recomputed = metrics_from_matrix(matrix)
        same = matrix == saved["confusion_matrix"] and all(close(value, saved[k])
                                                          for k, value in recomputed.items())
        check(same, f"{family}: held-out confusion matrix and metrics match evaluation.json {matrix}")

    # 3. Rebuild the selection from the saved validation scores only.
    check_validation(evaluation, train, folds)
    majority = max(LABELS, key=counts["training"].get)
    check(evaluation["heldout_results"]["baseline"]["settings"]["predict"] == majority
          and all(r["baseline"] == majority for r in heldout)
          and all(r["baseline_prediction"] == majority for r in stage3),
          f"every baseline prediction is the training majority ({majority})")

    # 4. Missed-attack summaries recomputed
    for family in FAMILIES:
        summary = train_compare.missed_summary(test, [r[family] for r in heldout])
        saved = evaluation["heldout_results"][family]
        check(all(saved[k] == v for k, v in summary.items()),
              f"{family}: caught attacks, missed attacks and false alarms match the source")

    # 5. Every model, run through the prediction command, reproduces its saved column
    # Load only the expected local files, never an arbitrary joblib path from JSON.
    paths = {"dt_3": train_compare.STAGE3_MODEL}
    for family in FAMILIES[1:]:
        paths[family] = os.path.join(folder, train_compare.FAMILIES[family]["file"])
    with tempfile.TemporaryDirectory() as temporary:
        input_path = os.path.join(temporary, "heldout_unlabeled.csv")
        with open(input_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(list(reversed(features)))       # a different column order on purpose
            for r in heldout:
                writer.writerow([r[c] for c in reversed(features)])
        for family in FAMILIES:
            model_path = paths[family]
            output_path = os.path.join(temporary, f"{family}.csv")
            run = subprocess.run([sys.executable, "predict_csv.py", input_path, output_path,
                                  "--model", model_path], capture_output=True, text=True)
            if run.returncode != 0:
                raise ValueError(f"{family} prediction failed: {(run.stderr or run.stdout).strip()}")
            predicted = [r["prediction"] for r in read_csv(output_path)]
            check(predicted == [r[family] for r in heldout],
                  f"{family}: predict_csv.py --model {model_path} reproduces all {len(heldout)} predictions")

    # 6. Model files declare the right input columns
    for family in FAMILIES:
        saved = evaluation["heldout_results"][family]
        model = predict_csv.load_model(paths[family])
        check(os.path.samefile(saved["model_path"], paths[family])
              and model_matches(model, family, saved, categories),
              f"{family}: fitted model matches path, settings, feature order and categories")

    print(f"\n{sum(results)} of {len(results)} checks passed.")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    try:
        main()
    except (OSError, csv.Error, ValueError, KeyError, TypeError, IndexError, OverflowError,
            AttributeError, predict_csv.InputError) as error:
        sys.exit(f"ERROR: Cannot verify Stage 6: {error}")
