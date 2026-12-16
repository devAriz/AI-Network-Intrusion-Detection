r"""Stage 6: compare a decision tree, a random forest and a baseline, fairly.

How to run (from the project folder):
    .\.venv312\Scripts\python.exe train_compare.py data\prepared\nsl_kdd_train_extended.csv artifacts\stage6

The steps, in order:
1. Held-out set: exactly the Stage 3 split (grouped by the three-number triple,
   seed 42). It is NOT looked at while choosing models.
2. Validation: grouped 5-fold cross-validation inside the training rows only.
   Each triple's rows sit in one fold; every candidate is fitted on four folds and
   scored on the fifth, five times, and the five scores are averaged.
3. Selection: in each model family, the settings with the best mean validation F1
   (Suspicious = positive class) win. The family with the best mean validation F1
   is the "selected" model.
4. Each family's winner is refitted on ALL training rows, then scored once on the
   held-out set. Those held-out numbers are reported separately from validation.

Families:
    baseline   always predict the most common training label
    dt_3       decision tree, 3 features, the Stage 3 settings (not tuned)
    rf_3       random forest, 3 features, settings tuned on validation
    dt_ext     decision tree, 9 basic features, the Stage 3 settings
    rf_ext     random forest, 9 basic features, settings tuned on validation

Outputs (in the output folder): rf_3features.joblib, dt_extended.joblib,
rf_extended.joblib, evaluation.json, heldout_predictions.csv.
The dt_3 winner is the Stage 3 model itself (artifacts/stage3/model.joblib); this
script checks that refitting it reproduces every Stage 3 prediction.
"""

import argparse
import csv
import json
import os
import random
import sys
import time
from collections import Counter

try:
    import joblib
    import pandas as pd
    import sklearn
    from sklearn.compose import ColumnTransformer
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder
    from sklearn.tree import DecisionTreeClassifier
except (ImportError, OSError) as error:
    sys.exit(f"ERROR: Could not load the training libraries ({error}). Check the project environment.")

from pipeline_files import checked_rows, staged_outputs
from predict_csv import BUNDLE_FORMAT
from prepare_data import ATTACK_LABELS, NORMAL_LABEL
from prepare_extended import OUTPUT_HEADERS, check_categories
from train_model import (FEATURES, LABELS, MODEL_SETTINGS, POSITIVE, confusion_matrix,
                         file_sha256, grouped_split, metrics_from_matrix, training_number)

SEED = 42
FOLDS = 5
CATEGORY_COLUMNS = ["protocol_type", "service", "flag"]
EXTENDED_FEATURES = FEATURES + CATEGORY_COLUMNS + ["land", "wrong_fragment", "urgent"]
NUMBER_COLUMNS = [c for c in EXTENDED_FEATURES if c not in CATEGORY_COLUMNS]

# Random forest settings to try. Kept small so the script finishes in a few minutes.
RF_GRID = [{"n_estimators": 100, "max_depth": depth, "min_samples_leaf": leaf}
           for depth in (8, 16, None) for leaf in (1, 10)]

FAMILIES = {
    "dt_3":   {"name": "Decision tree (3 features)", "features": FEATURES, "kind": "tree",
               "grid": [MODEL_SETTINGS]},
    "rf_3":   {"name": "Random forest (3 features)", "features": FEATURES, "kind": "forest",
               "grid": RF_GRID, "file": "rf_3features.joblib"},
    "dt_ext": {"name": "Decision tree (9 basic features)", "features": EXTENDED_FEATURES,
               "kind": "tree", "grid": [MODEL_SETTINGS], "file": "dt_extended.joblib"},
    "rf_ext": {"name": "Random forest (9 basic features)", "features": EXTENDED_FEATURES,
               "kind": "forest", "grid": RF_GRID, "file": "rf_extended.joblib"},
}
STAGE3_MODEL = os.path.join("artifacts", "stage3", "model.joblib")
STAGE3_PREDICTIONS = os.path.join("artifacts", "stage3", "heldout_predictions.csv")


def load_table(path):
    # Read the original text before any type conversion can hide a bad number or header.
    records = []
    for n, row in checked_rows(path, OUTPUT_HEADERS):
        for column in NUMBER_COLUMNS:
            row[column] = training_number(row[column], column, n)
        if row["land"] not in (0, 1):
            raise ValueError(f"Row {n}: land must be 0 or 1.")
        try:
            check_categories(*(row[c] for c in CATEGORY_COLUMNS))
        except ValueError as error:
            raise ValueError(f"Row {n}: {error}") from None
        attack = row["attack_type"]
        if attack != NORMAL_LABEL and attack not in ATTACK_LABELS:
            raise ValueError(f"Row {n}: unknown attack_type {attack!r}.")
        if row["label"] != ("Normal" if attack == NORMAL_LABEL else POSITIVE):
            raise ValueError(f"Row {n}: label and attack_type do not agree.")
        records.append(row)
    table = pd.DataFrame.from_records(records, columns=OUTPUT_HEADERS)
    table.insert(0, "row_number", range(1, len(table) + 1))
    return table


def split_rows(table, seed):
    """Run the Stage 3 grouped split on a table; return the set of held-out row numbers."""
    records = [(r, (d, s, b), None) for r, d, s, b in
               table[["row_number", *FEATURES]].itertuples(index=False)]
    heldout_rows, _ = grouped_split(records, seed)
    return heldout_rows


def assign_folds(train, seed):
    """Give every training row a fold number 0..FOLDS-1, keeping each triple together.

    Triples are sorted, shuffled with random.Random(seed), then each whole group goes
    to whichever fold currently has the fewest rows. A single validation split was
    too dependent on which few large groups it happened to contain.
    """
    triples = list(zip(*(train[c] for c in FEATURES)))
    sizes = Counter(triples)
    order = sorted(sizes)
    random.Random(seed).shuffle(order)
    fold_rows, fold_of = [0] * FOLDS, {}
    for triple in order:
        k = fold_rows.index(min(fold_rows))
        fold_of[triple] = k
        fold_rows[k] += sizes[triple]
    folds = pd.Series([fold_of[t] for t in triples], index=train.index)
    for k in range(FOLDS):
        if set(train.loc[folds == k, "label"]) != set(LABELS):
            raise ValueError(f"Validation fold {k + 1} must contain both classes.")
    return folds


def average(fold_scores):
    """Mean precision/recall/F1 over folds (each fold counts equally)."""
    result = {name: sum(s[name] for s in fold_scores) / len(fold_scores)
              for name in ("precision", "recall", "f1", "accuracy")}
    result["fold_f1"] = [s["f1"] for s in fold_scores]
    return result


def make_model(kind, features, settings):
    """A pipeline that takes a named table. Text columns are one-hot encoded:
    each value (e.g. tcp/udp/icmp) becomes its own 0/1 column the trees can use."""
    if kind == "tree":
        estimator = DecisionTreeClassifier(random_state=SEED, **settings)
    else:
        estimator = RandomForestClassifier(random_state=SEED, n_jobs=-1, **settings)
    categories = [c for c in features if c in CATEGORY_COLUMNS]
    if not categories:
        return Pipeline([("model", estimator)])
    encode = ColumnTransformer(
        [("text", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categories)],
        remainder="passthrough")
    return Pipeline([("encode", encode), ("model", estimator)])


def inputs(table, features):
    data = table[features].copy()
    for column in features:
        if column not in CATEGORY_COLUMNS:
            data[column] = data[column].astype(float)
    return data


def score(true_labels, predictions):
    matrix = confusion_matrix(list(true_labels), list(predictions))
    return {"confusion_matrix": matrix, **metrics_from_matrix(matrix)}


def validation_scores(train, folds, spec, settings):
    """Fit the complete pipeline afresh for each training fold."""
    scores = []
    for k in range(FOLDS):
        fit, check = train[folds != k], train[folds == k]
        model = make_model(spec["kind"], spec["features"], settings)
        model.fit(inputs(fit, spec["features"]), fit["label"])
        scores.append(score(check["label"], model.predict(inputs(check, spec["features"]))))
    return scores


def majority_label(part):
    counts = part["label"].value_counts()
    return max(LABELS, key=lambda name: counts.get(name, 0))


def missed_summary(table, predictions):
    """Which attack types were missed, and which services caused false alarms."""
    truth = table["label"].tolist()
    attacks = Counter(table.loc[table["label"] == POSITIVE, "attack_type"])
    missed = Counter(a for a, t, p in zip(table["attack_type"], truth, predictions)
                     if t == POSITIVE and p != POSITIVE)
    false_alarms = Counter(s for s, t, p in zip(table["service"], truth, predictions)
                           if t != POSITIVE and p == POSITIVE)
    return {
        "missed_by_attack_type": [{"attack_type": a, "missed": n, "of": attacks[a]}
                                  for a, n in missed.most_common()],
        "caught_by_attack_type": [{"attack_type": a, "caught": attacks[a] - missed[a], "of": attacks[a]}
                                  for a, _ in attacks.most_common()],
        "false_alarms_by_service": [{"service": s, "false_alarms": n}
                                    for s, n in false_alarms.most_common(10)],
    }


def main():
    parser = argparse.ArgumentParser(description="Stage 6 model comparison.")
    parser.add_argument("input_csv", help=r"data\prepared\nsl_kdd_train_extended.csv")
    parser.add_argument("output_dir", help=r"artifacts\stage6")
    args = parser.parse_args()
    names = [spec["file"] for spec in FAMILIES.values() if "file" in spec]
    names.extend(["heldout_predictions.csv", "evaluation.json"])
    sources = [args.input_csv, STAGE3_PREDICTIONS, STAGE3_MODEL]
    if not os.path.isfile(STAGE3_MODEL):
        raise ValueError(f"Missing {STAGE3_MODEL}. Train the Stage 3 tree first.")
    with staged_outputs(args.output_dir, names, sources) as stage:
        compare(args, stage)
    print(f"Saved to {args.output_dir}")


def compare(args, stage):
    started = time.time()

    input_hash = file_sha256(args.input_csv)
    table = load_table(args.input_csv)
    heldout_rows = split_rows(table, SEED)

    # The held-out set must be the very same rows Stage 3 used.
    columns = ["row_number", *FEATURES, "true_label", "model_prediction", "baseline_prediction"]
    stage3 = [row for _, row in checked_rows(STAGE3_PREDICTIONS, columns)]
    if sorted(heldout_rows) != [int(r["row_number"]) for r in stage3]:
        raise ValueError("The held-out rows differ from Stage 3.")

    is_heldout = table["row_number"].isin(heldout_rows)
    train, heldout = table[~is_heldout], table[is_heldout]
    stage3_inputs = [tuple(r[c] for c in [*FEATURES, "true_label"]) for r in stage3]
    current_inputs = heldout[[*FEATURES, "label"]].astype(str).itertuples(index=False, name=None)
    if stage3_inputs != list(current_inputs):
        raise ValueError("Held-out values or labels differ from Stage 3.")
    folds = assign_folds(train, SEED)
    if heldout["label"].nunique() != 2:
        sys.exit("ERROR: the held-out part is missing a class.")
    print(f"Rows: training {len(train)} in {FOLDS} grouped folds "
          f"{[int((folds == k).sum()) for k in range(FOLDS)]}, held-out {len(heldout)}")

    # ---- Steps 2-3: choose settings on training folds only ----------------
    validation_results, chosen = [], {}
    baseline_folds = []
    for k in range(FOLDS):
        fit, check = train[folds != k], train[folds == k]
        guess = majority_label(fit)
        baseline_folds.append(score(check["label"], [guess] * len(check)))
    validation_results.append({"family": "baseline", "settings": {"predict": "fold majority"},
                               **average(baseline_folds)})
    for family, spec in FAMILIES.items():
        best = None
        for settings in spec["grid"]:
            fold_scores = validation_scores(train, folds, spec, settings)
            result = {"family": family, "settings": settings, **average(fold_scores)}
            validation_results.append(result)
            print(f"  validation {family:7} {json.dumps(settings):70} mean F1 {result['f1']:.4f}  "
                  f"(folds {' '.join(f'{x:.2f}' for x in result['fold_f1'])})")
            # Higher F1 wins; on a tie, higher recall; on a further tie, the earlier (simpler) one.
            if best is None or (result["f1"], result["recall"]) > (best["f1"], best["recall"]):
                best = result
        chosen[family] = best
    selected = max(FAMILIES, key=lambda fam: (chosen[fam]["f1"], chosen[fam]["recall"]))
    print(f"Selected on validation: {selected} ({FAMILIES[selected]['name']})")

    # ---- Step 4: refit winners on all training rows, score held-out once ----
    majority = majority_label(train)
    heldout_predictions = {"baseline": [majority] * len(heldout)}
    heldout_results = {"baseline": {"name": f"Baseline (always '{majority}')",
                                    "settings": {"predict": majority},
                                    **score(heldout["label"], heldout_predictions["baseline"])}}
    categories = {c: sorted(train[c].unique()) for c in CATEGORY_COLUMNS}

    for family, spec in FAMILIES.items():
        settings = chosen[family]["settings"]
        model = make_model(spec["kind"], spec["features"], settings)
        model.fit(inputs(train, spec["features"]), train["label"])
        predictions = [str(p) for p in model.predict(inputs(heldout, spec["features"]))]
        heldout_predictions[family] = predictions

        if family == "dt_3":
            path = STAGE3_MODEL
            if predictions != [r["model_prediction"] for r in stage3]:
                sys.exit("ERROR: refitting the Stage 3 tree did not reproduce its predictions.")
        else:
            path = os.path.join(args.output_dir, spec["file"])
            joblib.dump({"format": BUNDLE_FORMAT, "name": spec["name"], "features": spec["features"],
                         "categories": {c: v for c, v in categories.items() if c in spec["features"]},
                         "estimator": model}, stage / spec["file"], compress=3)

        result = {"name": spec["name"], "model_path": path.replace("\\", "/"),
                  "features": spec["features"], "settings": settings,
                  **score(heldout["label"], predictions), **missed_summary(heldout, predictions)}
        estimator = model.named_steps["model"]
        names = (model.named_steps["encode"].get_feature_names_out() if "encode" in model.named_steps
                 else spec["features"])
        importance = sorted(zip(names, estimator.feature_importances_), key=lambda x: -x[1])
        result["top_inputs"] = [{"input": str(n).replace("text__", "").replace("remainder__", ""),
                                 "importance": round(float(v), 4)} for n, v in importance[:8]]
        heldout_results[family] = result

    # ---- Save ----------------------------------------------------------------
    with open(stage / "heldout_predictions.csv", "w", newline="",
              encoding="utf-8") as f:
        writer = csv.writer(f)
        families = ["baseline", *FAMILIES]
        writer.writerow(["row_number", *EXTENDED_FEATURES, "true_label", "attack_type", *families])
        columns = heldout[["row_number", *EXTENDED_FEATURES, "label", "attack_type"]]
        for i, row in enumerate(columns.itertuples(index=False)):
            writer.writerow([*row, *(heldout_predictions[fam][i] for fam in families)])

    evaluation = {
        "seed": SEED,
        "input_file": args.input_csv.replace("\\", "/"),
        "input_sha256": input_hash,
        "dataset": "NSL-KDD KDDTrain+.txt (Canadian Institute for Cybersecurity); see README Stage 2",
        "positive_class": POSITIVE,
        "basic_features": FEATURES,
        "extended_features": EXTENDED_FEATURES,
        "category_values": categories,
        "split": {
            "rule": "Stage 3 grouped split (seed 42) for held-out; grouped 5-fold "
                    "cross-validation (triples kept whole, seed 42) inside the training rows.",
            "heldout_same_as_stage3": True,
            "fold_sizes": [int((folds == k).sum()) for k in range(FOLDS)],
            "counts": {name: {**part["label"].value_counts().to_dict(), "total": len(part)}
                       for name, part in (("training", train), ("heldout", heldout))},
        },
        "selection_rule": "Within each family, the settings with the highest mean 5-fold validation F1 "
                          "(tie: higher recall, then the earlier/simpler setting). The selected "
                          "model is the family with the highest validation F1. Held-out data was "
                          "not used for any choice.",
        "selected_family": selected,
        "validation_results": validation_results,
        "chosen_on_validation": {fam: {"settings": res["settings"], "f1": res["f1"],
                                       "recall": res["recall"], "precision": res["precision"]}
                                 for fam, res in chosen.items()},
        "heldout_results": heldout_results,
        "confusion_matrix_layout": f"rows = true label, columns = predicted label, order {LABELS}",
        "scikit_learn_version": sklearn.__version__,
    }
    with open(stage / "evaluation.json", "w", encoding="utf-8") as f:
        json.dump(evaluation, f, indent=2)
        f.write("\n")
    if file_sha256(args.input_csv) != input_hash:
        raise ValueError("The input changed during training. Run training again with a stable file.")

    print("\nHeld-out results (reported after selection):")
    print(f"  {'model':34} {'precision':>9} {'recall':>7} {'F1':>7} {'false alarms':>12} {'missed':>7}")
    for family, res in heldout_results.items():
        name = res["name"] + (" *" if family == selected else "")
        print(f"  {name:34} {res['precision']:9.4f} {res['recall']:7.4f} {res['f1']:7.4f} "
              f"{res['false_positives']:12} {res['false_negatives']:7}")
    print("  * selected on validation F1")
    print(f"\nTraining finished in {time.time() - started:.0f} s")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"ERROR: {error}")
