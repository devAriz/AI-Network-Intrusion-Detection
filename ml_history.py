"""Audit the four frozen classroom models against KDDTrain+ without any fitting.

Run with Python 3.12 from the project folder. Use --output with a new .json
filename for the full report. No input or model paths are accepted.
"""

import argparse
import io
import json
import random
import statistics
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import average_precision_score, matthews_corrcoef, roc_auc_score
from threadpoolctl import threadpool_limits

from package_submission import REFERENCE_BYTES, source_bytes


SEED = 42
LABELS = ["Normal", "Suspicious"]
BASIC = ["duration_seconds", "bytes_sent", "bytes_received"]
TEXT = ["protocol_type", "service", "flag"]
EXTENDED = BASIC + TEXT + ["land", "wrong_fragment", "urgent"]
RAW = "data/raw/KDDTrain+.txt"
PREPARED = "data/prepared/nsl_kdd_train.csv"
PREPARED_EXT = "data/prepared/nsl_kdd_train_extended.csv"
MODELS = {
    "dt_3": "artifacts/stage3/model.joblib",
    "rf_3": "artifacts/stage6/rf_3features.joblib",
    "dt_ext": "artifacts/stage6/dt_extended.joblib",
    "rf_ext": "artifacts/stage6/rf_extended.joblib",
}

# Historical validation_sensitivity.py output, recorded before this audit.
# Each tuple is (TN, FP, FN, TP). Keep this small excerpt here because the
# original local log is excluded from Git. Verify it against the saved scores.
SENSITIVITY = {
    1: [(7429, 37, 17, 3988), (8070, 11, 30, 3360), (9132, 4, 58, 2277),
        (7935, 21, 23623, 23316), (11039, 2, 25, 404)],
    10: [(7465, 1, 67, 3938), (8073, 8, 904, 2486), (9095, 41, 135, 2200),
         (7809, 147, 7773, 39166), (11040, 1, 79, 350)],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reference(name):
    # The packaging manifest pins the original files by SHA-256. Read verified
    # bytes directly, including for joblib, so no path is reopened after checking.
    require(name in REFERENCE_BYTES, f"Missing reference hash for {name}")
    return source_bytes(name)


def read_table(name, **options):
    return pd.read_csv(io.BytesIO(reference(name)), **options)


def read_training_data():
    raw = read_table(RAW, header=None)
    require(raw.shape == (125973, 43) and not raw.isna().any().any(), "Unexpected raw data")
    # Source columns 41 and 42 (zero-based) are attack name and difficulty.
    # Neither is a predictor. Derive labels directly, independently of preparation.
    data = raw[[0, 4, 5, 1, 2, 3, 6, 7, 8]].copy()
    data.columns = EXTENDED
    data["label"] = np.where(raw[41] == "normal", *LABELS)
    data["attack_type"] = raw[41]
    require(data[BASIC + ["label"]].equals(read_table(PREPARED)), "Three-field CSV differs")
    require(data.equals(read_table(PREPARED_EXT)), "Nine-field CSV differs")
    return data, raw.iloc[:, :41]


def counts(table):
    result = {name: int((table.label == name).sum()) for name in LABELS}
    require(sum(result.values()) == len(table), "Unexpected class")
    return {**result, "total": len(table)}


def group_summary(inputs, labels):
    """Count identical input vectors and ambiguous groups, ignoring labels as keys."""
    groups = inputs.assign(_positive=labels == "Suspicious").groupby(
        list(inputs.columns), sort=False, dropna=False
    )["_positive"].agg(["size", "sum"])
    normal = groups["size"] - groups["sum"]
    repeated = groups["size"] > 1
    mixed = (normal > 0) & (groups["sum"] > 0)
    return {
        "distinct_inputs": len(groups),
        "repeated_groups": int(repeated.sum()),
        "rows_in_repeated_groups": int(groups.loc[repeated, "size"].sum()),
        "duplicates_after_first": len(inputs) - len(groups),
        "mixed_label_groups": int(mixed.sum()),
        "rows_in_mixed_groups": int(groups.loc[mixed, "size"].sum()),
        "minimum_in_sample_errors": int(np.minimum(normal, groups["sum"]).sum()),
        "largest_group": int(groups["size"].max()),
    }


def split(data):
    """Reconstruct the seed-42 partition and folds independently of training code."""
    triples = list(data[BASIC].itertuples(index=False, name=None))
    sizes = Counter(triples)
    order = sorted(sizes)
    random.Random(SEED).shuffle(order)
    test_groups = set()
    rows = 0
    for key in order:
        test_groups.add(key)
        rows += sizes[key]
        if rows * 5 >= len(data):
            break

    train_groups = sorted(sizes.keys() - test_groups)
    random.Random(SEED).shuffle(train_groups)
    totals = [0] * 5
    assigned = {}
    for key in train_groups:
        fold = totals.index(min(totals))
        assigned[key] = fold
        totals[fold] += sizes[key]
    ids = pd.Series([assigned.get(key, -1) for key in triples], index=data.index)
    return data[ids != -1], data[ids == -1], ids[ids != -1]


def from_counts(tn, fp, fn, tp):
    """Suspicious is positive. Both evaluation partitions contain both classes."""
    require(tn + fp > 0 and tp + fn > 0, "Both true classes are required")
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn)
    return {
        "confusion_matrix": [[tn, fp], [fn, tp]],
        "true_negatives": tn, "false_positives": fp, "false_negatives": fn, "true_positives": tp,
        "accuracy": (tn + tp) / (tn + fp + fn + tp),
        "precision": precision, "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if tp else 0.0,
        "f2": 5 * tp / (5 * tp + 4 * fn + fp),
        "balanced_accuracy": (recall + tn / (tn + fp)) / 2,
        "fpr": fp / (fp + tn), "fnr": fn / (tp + fn),
    }


def metrics(truth, predicted, scores):
    require(len(truth) == len(predicted) == len(scores), "Prediction count differs")
    require(set(truth) == set(LABELS) and set(predicted) <= set(LABELS), "Unexpected classes")
    actual = np.asarray(truth) == "Suspicious"
    flagged = np.asarray(predicted) == "Suspicious"
    return {
        **from_counts(int((~actual & ~flagged).sum()), int((~actual & flagged).sum()),
                      int((actual & ~flagged).sum()), int((actual & flagged).sum())),
        "roc_auc": float(roc_auc_score(actual, scores)),
        "average_precision": float(average_precision_score(actual, scores)),
        "mcc": float(matthews_corrcoef(actual, flagged)),
    }


def check_metrics(result, saved, name):
    for field in ("confusion_matrix", "true_negatives", "false_positives", "false_negatives",
                  "true_positives", "accuracy", "precision", "recall", "f1"):
        require(result[field] == saved[field], f"{name} differs from saved {field}")


def check_fold_scores(values, record):
    require([v["f1"] for v in values] == record["fold_f1"], "Validation fold F1 differs")
    for metric in ("accuracy", "precision", "recall", "f1"):
        require(sum(v[metric] for v in values) / 5 == record[metric], f"Fold {metric} differs")


def check_validation(folds, stage6):
    """Check the archived selection arithmetic. No models are fitted here."""
    records = stage6["validation_results"]
    winners = {}
    for item in records:
        scores = item["fold_f1"]
        require(len(scores) == 5 and sum(scores) / 5 == item["f1"], "Inconsistent fold F1")
    for name in ["baseline", *MODELS]:
        options = [item for item in records if item["family"] == name]
        winners[name] = max(options, key=lambda x: (x["f1"], x["recall"]))
        if name in MODELS:
            chosen = stage6["chosen_on_validation"][name]
            require(all(winners[name][k] == v for k, v in chosen.items()), f"Choice differs: {name}")
    selected = max(MODELS, key=lambda key: (winners[key]["f1"], winners[key]["recall"]))
    require(selected == stage6["selected_family"], "Historical family choice differs")

    baseline = []
    for index, check in enumerate(folds):
        fit = [part for i, part in enumerate(folds) if i != index]
        majority = max(LABELS, key=lambda name: sum(part[name] for part in fit))
        n, p = check["Normal"], check["Suspicious"]
        baseline.append(from_counts(n, 0, p, 0) if majority == "Normal" else from_counts(0, n, 0, p))
    check_fold_scores(baseline, winners["baseline"])

    sensitivity = {}
    for leaf, matrices in SENSITIVITY.items():
        settings = {"n_estimators": 100, "max_depth": 16, "min_samples_leaf": leaf}
        record = next(r for r in records if r["family"] == "rf_ext" and r["settings"] == settings)
        values = [from_counts(*matrix) for matrix in matrices]
        for (tn, fp, fn, tp), part in zip(matrices, folds, strict=True):
            require((tn + fp, fn + tp) == (part["Normal"], part["Suspicious"]), "Fold size differs")
        check_fold_scores(values, record)
        pooled = from_counts(*(sum(column) for column in zip(*matrices)))
        sensitivity[str(leaf)] = {"equal_fold_f1": record["f1"], "pooled": pooled}
    return winners, sensitivity


def load_historical(name, features, categories, settings):
    """Only deserialize exact, hash-verified classroom models."""
    blob = reference(MODELS[name])
    saved = joblib.load(io.BytesIO(blob))
    if name == "dt_3":
        model = estimator = saved
    else:
        require(saved["format"] == "nids-model-1" and saved["features"] == features,
                f"{name} feature list differs")
        model = saved["estimator"]
        estimator = model.named_steps["model"]
        require(list(model.feature_names_in_) == features, f"{name} fitted input order differs")
        require(saved["categories"] == categories, f"{name} category metadata differs")
        if categories:
            encoder = model.named_steps["encode"].named_transformers_["text"]
            vocabulary = dict(zip(TEXT, map(list, encoder.categories_), strict=True))
            require(vocabulary == categories, f"{name} vocabulary differs from training")
    require(list(model.classes_) == LABELS, f"{name} probability columns differ")
    require(estimator.random_state == SEED and
            all(estimator.get_params()[key] == value for key, value in settings.items()),
            f"{name} settings differ")
    if name.startswith("rf_"):
        estimator.n_jobs = 1  # Only in memory, for consistent single-worker timing.
    return model, len(blob)


def predictions(name, train, test, categories, settings):
    if name == "baseline":
        majority = max(LABELS, key=lambda label: int((train.label == label).sum()))
        require(settings["predict"] == majority, "Majority label differs")

        def constant(part):
            return np.full(len(part), majority), np.full(len(part), float(majority == "Suspicious"))

        return constant(train), constant(test), None, None

    features = EXTENDED if name.endswith("_ext") else BASIC
    model, size = load_historical(name, features, categories if features == EXTENDED else {}, settings)

    def inputs(part):
        x = part[features].astype({key: float for key in features if key not in TEXT})
        return x.to_numpy() if name == "dt_3" else x

    x_train, x_test = inputs(train), inputs(test)
    training = model.predict(x_train), model.predict_proba(x_train)[:, 1]
    test_scores = model.predict_proba(x_test)[:, 1]
    times = []
    for _ in range(3):
        start = time.perf_counter()
        predicted = model.predict(x_test)
        times.append(1000 * (time.perf_counter() - start))
        require(np.array_equal(predicted == "Suspicious", test_scores > 0.5),
                f"{name} predicted labels differ from class probability ordering")
    return training, (predicted, test_scores), size, round(statistics.median(times), 3)


def error_summary(test, predicted):
    errors = test[test.label != predicted]
    fp = errors[errors.label == "Normal"]
    fn = errors[errors.label == "Suspicious"]
    return {
        "false_alarms_by_service": dict(Counter(fp.service).most_common()),
        "false_alarms_by_protocol": dict(Counter(fp.protocol_type).most_common()),
        "missed_by_attack_type": dict(Counter(fn.attack_type).most_common()),
        "missed_by_protocol": dict(Counter(fn.protocol_type).most_common()),
    }


def check_predictions(test, outputs):
    """Compare entire CSVs, including original 1-based row numbers, labels and order."""
    rows = test.rename(columns={"label": "true_label"}).copy()
    rows.insert(0, "row_number", rows.index + 1)
    for name, values in outputs.items():
        rows[name] = values
    rows = rows.reset_index(drop=True)
    old = rows[["row_number", *BASIC, "true_label", "dt_3", "baseline"]].rename(
        columns={"dt_3": "model_prediction", "baseline": "baseline_prediction"})
    for stage, expected in [(3, old), (6, rows)]:
        actual = read_table(f"artifacts/stage{stage}/heldout_predictions.csv")
        require(expected.equals(actual), f"Stage {stage} prediction CSV differs")


def audit():
    stage3 = json.loads(reference("artifacts/stage3/evaluation.json"))
    stage6 = json.loads(reference("artifacts/stage6/evaluation.json"))
    require(stage3["seed"] == stage6["seed"] == SEED, "Unexpected seed")
    require(stage3["positive_class"] == stage6["positive_class"] == LABELS[1], "Positive class differs")
    require(stage3["input_sha256"].lower() == REFERENCE_BYTES[PREPARED] and
            stage6["input_sha256"].lower() == REFERENCE_BYTES[PREPARED_EXT], "CSV hashes differ")
    require(stage3["features"] == stage6["basic_features"] == BASIC and
            stage6["extended_features"] == EXTENDED, "Feature definitions differ")
    require(stage3["model"]["settings"] == stage6["heldout_results"]["dt_3"]["settings"],
            "Stage 3 settings differ")
    data, full = read_training_data()
    train, test, ids = split(data)
    folds = [counts(train[ids == k]) for k in range(5)]
    require([part["total"] for part in folds] == stage6["split"]["fold_sizes"], "Fold sizes differ")
    for part, table in [("training", train), ("heldout", test)]:
        require(counts(table) == stage3[part + "_counts"] == stage6["split"]["counts"][part],
                f"{part} class counts differ")
    winners, sensitivity = check_validation(folds, stage6)
    categories = {key: sorted(train[key].unique()) for key in TEXT}
    require(categories == stage6["category_values"], "Category values differ")
    zero = data[(data[BASIC] == 0).all(axis=1)]
    require(zero.index.isin(train.index).all(), "Zero triple did not stay in training")
    grouped = {}
    for key, part in [("all", data), ("training", train), ("heldout", test)]:
        grouped[key] = {"3": group_summary(part[BASIC], part.label),
                        "9": group_summary(part[EXTENDED], part.label)}
    grouped["all"]["41"] = group_summary(full, data.label)
    require(grouped["all"]["3"]["distinct_inputs"] == stage3["distinct_predictor_triples"],
            "Triple count differs")
    del full
    for width in ("3", "9"):
        distinct = {key: value[width]["distinct_inputs"] for key, value in grouped.items()}
        require(distinct["training"] + distinct["heldout"] == distinct["all"], "Split overlap")
    train_keys = set(map(tuple, train[BASIC].to_numpy("float32")))
    overlap = train_keys.intersection(map(tuple, test[BASIC].to_numpy("float32")))
    require(not overlap, "Float32 overlap")

    models, outputs = {}, {}
    with threadpool_limits(limits=1):
        for name, validation in winners.items():
            saved = stage6["heldout_results"][name]
            settings = saved["settings"]
            if name in MODELS:
                require(settings == validation["settings"], f"{name} settings differ from validation")
            fitting, heldout, size, elapsed = predictions(name, train, test, categories, settings)
            result = metrics(test.label, *heldout)
            check_metrics(result, saved, name)
            if name in ("dt_3", "baseline"):
                field = "model_results" if name == "dt_3" else "baseline_results"
                check_metrics(result, stage3[field], name)
            outputs[name] = heldout[0]
            errors = error_summary(test, heldout[0])
            if name in MODELS:
                missed = {r["attack_type"]: r["missed"] for r in saved["missed_by_attack_type"]}
                alarms = {r["service"]: r["false_alarms"] for r in saved["false_alarms_by_service"]}
                require(errors["missed_by_attack_type"] == missed, f"{name} missed counts differ")
                require(dict(list(errors["false_alarms_by_service"].items())[:10]) == alarms,
                        f"{name} false alarm counts differ")
            models[name] = {
                "settings": settings, "training": metrics(train.label, *fitting),
                "saved_validation": validation, "heldout": result,
                "errors": errors,
                "bytes": size, "prediction_ms_median": elapsed, "training_seconds": None,
            }
    check_predictions(test, outputs)
    all_labels = pd.DataFrame({name: outputs[name] for name in MODELS}, index=test.index)
    return {
        "dataset": "NSL-KDD KDDTrain+", "seed": SEED, "positive_class": LABELS[1],
        "scikit_learn": sklearn.__version__, "selected_historical_family": stage6["selected_family"],
        "counts": {"all": counts(data), "training": counts(train), "heldout": counts(test)},
        "groups": grouped, "overlapping_triples": 0, "overlapping_float32_triples": len(overlap),
        "zero_triple": {**counts(zero), "training_fold": int(ids.loc[zero.index[0]]) + 1,
                        "attack_types": dict(Counter(zero.attack_type).most_common())},
        "attack_types": {key: dict(Counter(part.attack_type).most_common())
                         for key, part in [("training", train), ("heldout", test)]},
        "ping_services": {key: counts(part[part.service.isin(["eco_i", "ecr_i"])])
                          for key, part in [("training", train), ("heldout", test)]},
        "training_folds": folds, "saved_depth16_rf_ext_sensitivity_by_leaf_size": sensitivity,
        "prediction_rows_matched_per_stage": len(test), "models": models,
        "missed_by_all_four": int((all_labels.eq("Normal").all(axis=1) &
                                   test.label.eq("Suspicious")).sum()),
        "false_alarms_by_all_four": int((all_labels.eq("Suspicious").all(axis=1) &
                                         test.label.eq("Normal")).sum()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New .json file. An existing file is never replaced.")
    args = parser.parse_args()
    if args.output and (args.output.suffix.lower() != ".json" or args.output.exists()):
        parser.error("Choose a new .json output file.")
    report = audit()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2, allow_nan=False)
            file.write("\n")
    print(f"Both historical prediction files match all {report['prediction_rows_matched_per_stage']:,} rows.")
    for name, values in report["models"].items():
        result = values["heldout"]
        print(f"{name:8} F1 {result['f1']:.5f}  confusion matrix {result['confusion_matrix']}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Historical audit failed. {exc}") from None
