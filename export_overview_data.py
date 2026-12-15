r"""Write the numbers that the React dashboard (frontend/) shows without the local API.

The Overview and Attack Statistics pages do not run a model. Instead, this script runs the
same functions that predict_csv.py uses on the project's demo files, once for each saved
model. It also copies each model's held-out test results, including caught attacks by type,
from artifacts\stage6\evaluation.json. Everything goes into one file:
frontend\src\data\overview.json.

How to run (from the project folder):
    .\.venv\Scripts\python.exe export_overview_data.py

Run it again whenever a model, a demo file or evaluation.json changes.
verify_overview_data.py checks that the file still matches.
"""

import collections
import csv
import hashlib
import json
import os
import sys

import predict_csv

PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))
EVALUATION_PATH = os.path.join("artifacts", "stage6", "evaluation.json")
OUTPUT_PATH = os.path.join("frontend", "src", "data", "overview.json")
# The prepared dataset with each record's attack name, used to list attack types that never
# reach the held-out set.
FULL_DATA_PATH = os.path.join("data", "prepared", "nsl_kdd_train_extended.csv")

# The four kinds of attack in NSL-KDD, from the attack list published with the KDD Cup 1999
# data it is based on ("training_attack_types", UCI KDD Archive): every attack name in
# KDDTrain+ and its category. DoS = denial of service, Probe = scanning, R2L = remote to
# local (an outsider getting in), U2R = user to root (becoming administrator).
ATTACK_CATEGORIES_SOURCE = "KDD Cup 1999 training_attack_types (UCI KDD Archive)"
ATTACK_CATEGORIES = {
    "back": "DoS", "land": "DoS", "neptune": "DoS", "pod": "DoS", "smurf": "DoS",
    "teardrop": "DoS",
    "ipsweep": "Probe", "nmap": "Probe", "portsweep": "Probe", "satan": "Probe",
    "ftp_write": "R2L", "guess_passwd": "R2L", "imap": "R2L", "multihop": "R2L", "phf": "R2L",
    "spy": "R2L", "warezclient": "R2L", "warezmaster": "R2L",
    "buffer_overflow": "U2R", "loadmodule": "U2R", "perl": "U2R", "rootkit": "U2R",
}

# The same four models, names and demo files as MODELS in app.py (the Streamlit dashboard),
# shared with the Analyze CSV API through model_catalog.py. verify_overview_data.py checks
# that the names still match app.py.
from model_catalog import DEFAULT_MODEL, MODELS
DEFAULT_DATASET = "demo_3"      # the Overview opens on the original seven-row classroom demo

# The files the Overview can load. Every model that can read a file gets predictions for
# it; a model that can't (a 9-feature model and the 3-column demo) gets predict_csv's error
# message instead, under "unavailable".
DATASETS = {
    "demo_3": {"file": "data/example_unlabeled.csv", "kind": "demo", "id_column": "connection_id",
               "description": "7 made-up classroom records"},
    "demo_9": {"file": "data/example_extended.csv", "kind": "demo", "id_column": "connection_id",
               "description": "The same 7 made-up records with all 9 input columns"},
    "sample": {"file": "data/demo_heldout_sample.csv", "kind": "heldout_sample",
               "id_column": "record_id",
               "description": "400 real NSL-KDD records from the held-out test set, labels removed"},
}

# Held-out numbers copied for each model. Nothing is recomputed here.
HELDOUT_KEYS = ["precision", "recall", "f1", "accuracy",
                "true_positives", "false_negatives", "false_positives", "true_negatives"]


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def shares_of(predictions):
    """Each label's share, formatted exactly as the Streamlit app does (e.g. 57.1%).

    Python and JavaScript round halves differently (4.25% becomes 4.2% here but 4.3% in
    JavaScript), so the prototype shows these strings instead of rounding by itself.
    """
    return {label: f"{predictions.count(label) / len(predictions):.1%}"
            for label in predict_csv.LABELS}


def predictions_for(dataset, model_info):
    """Predict every row of one dataset with one model, the same way predict_csv.py does."""
    model = predict_csv.load_model(os.path.join(PROJECT_FOLDER, model_info["model_path"]))
    header, rows, values = predict_csv.read_input(
        os.path.join(PROJECT_FOLDER, dataset["file"]), model.features, model.categories)
    return model.features, header, rows, predict_csv.predict(model, values)


def attack_stats(evaluation):
    """Caught attacks of each known type on the held-out set, for every model, copied from
    evaluation.json, and the attack types that never reach the held-out set."""
    by_type = {}
    for info in MODELS:
        for entry in evaluation["heldout_results"][info["id"]]["caught_by_attack_type"]:
            name = entry["attack_type"]
            row = by_type.setdefault(name, {"attack_type": name, "category": ATTACK_CATEGORIES[name],
                                            "total": entry["of"], "caught": {}})
            if row["total"] != entry["of"]:
                raise ValueError(f"models disagree on how many {name} records the held-out set has")
            row["caught"][info["id"]] = entry["caught"]
    for row in by_type.values():
        if len(row["caught"]) != len(MODELS):
            raise ValueError(f"evaluation.json lacks {row['attack_type']} for some models")

    # Attack types in the dataset but not in the held-out set: the split kept every record
    # with the same duration and byte counts on one side, and all of these stayed in
    # training. Largest first (the page names the first one).
    with open(os.path.join(PROJECT_FOLDER, FULL_DATA_PATH), newline="", encoding="utf-8") as f:
        in_file = collections.Counter(row["attack_type"] for row in csv.DictReader(f))
    absent = [{"attack_type": name, "category": ATTACK_CATEGORIES[name], "records": n}
              for name, n in sorted(in_file.items(), key=lambda item: (-item[1], item[0]))
              if name != "normal" and name not in by_type]
    return {
        "categories_source": ATTACK_CATEGORIES_SOURCE,
        "types": sorted(by_type.values(), key=lambda row: (-row["total"], row["attack_type"])),
        "absent": absent,
    }


def build():
    with open(os.path.join(PROJECT_FOLDER, EVALUATION_PATH), encoding="utf-8") as f:
        evaluation = json.load(f)
    counts = evaluation["split"]["counts"]["heldout"]

    models = []
    for info in MODELS:
        saved = evaluation["heldout_results"][info["id"]]
        models.append({
            "id": info["id"],
            "name": info["name"],
            "model_path": info["model_path"],
            "demo_dataset": info["demo"],
            "inputs": saved["features"],
            "chosen_by_validation": info["id"] == evaluation["selected_family"],
            "validation_f1": evaluation["chosen_on_validation"][info["id"]]["f1"],
            "heldout": {key: saved[key] for key in HELDOUT_KEYS},
        })

    datasets = {}
    for key, dataset in DATASETS.items():
        entry = dict(dataset, header=None, rows=None, inputs={}, predictions={}, shares={},
                     unavailable={})
        for info in MODELS:
            try:
                features, header, rows, predictions = predictions_for(dataset, info)
            except predict_csv.InputError as error:
                # This model can't read this file (for example, a 9-feature model and the
                # 3-column demo). Keep predict_csv's own message so the page can explain it.
                entry["unavailable"][info["id"]] = str(error)
                continue
            if entry["header"] is None:
                entry["header"], entry["rows"] = header, rows
            elif (header, rows) != (entry["header"], entry["rows"]):
                sys.exit(f"ERROR: {dataset['file']} was read differently by two models.")
            entry["inputs"][info["id"]] = features
            entry["predictions"][info["id"]] = predictions
            entry["shares"][info["id"]] = shares_of(predictions)
        if entry["header"] is None:
            raise ValueError(f"no model could read {dataset['file']}")
        datasets[key] = entry

    return {
        "about": "Written by export_overview_data.py. Do not edit by hand.",
        "sources": {
            "evaluation": EVALUATION_PATH.replace(os.sep, "/"),
            "evaluation_sha256": sha256_of(os.path.join(PROJECT_FOLDER, EVALUATION_PATH)),
        },
        "heldout_set": {
            "records": counts["total"],
            "normal": counts["Normal"],
            "attacks": counts["Suspicious"],
            "dataset": evaluation["dataset"],
        },
        "benchmark": {
            "training": evaluation["split"]["counts"]["training"],
            "fold_sizes": evaluation["split"]["fold_sizes"],
            "seed": evaluation["seed"],
            "baseline": evaluation["heldout_results"]["baseline"],
            "baseline_validation_f1": next(
                row["f1"] for row in evaluation["validation_results"] if row["family"] == "baseline"
            ),
            "details": {
                info["id"]: {key: evaluation["heldout_results"][info["id"]][key]
                             for key in ("settings", "top_inputs", "false_alarms_by_service")}
                for info in MODELS
            },
        },
        "default_model": DEFAULT_MODEL,
        "default_dataset": DEFAULT_DATASET,
        "models": models,
        "datasets": datasets,
        "attack_stats": attack_stats(evaluation),
    }


def main():
    try:
        data = build()
    except (OSError, KeyError, ValueError, predict_csv.InputError) as error:
        print(f"ERROR: could not build the Overview data ({error}).")
        print("Nothing was written.")
        sys.exit(1)

    output = os.path.join(PROJECT_FOLDER, OUTPUT_PATH)
    temporary = output + ".tmp"
    try:
        os.makedirs(os.path.dirname(output), exist_ok=True)
        with open(temporary, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=1)
            f.write("\n")
        os.replace(temporary, output)  # replace in one step, so a half-written file never shows
    except (OSError, TypeError, ValueError) as error:
        try:
            os.remove(temporary)       # don't leave a stray .tmp file next to the real one
        except OSError:
            pass                       # it was never created, or it is locked; report the real error
        print(f"ERROR: could not write {OUTPUT_PATH} ({error}).")
        print("The previous file, if any, was left unchanged.")
        sys.exit(1)

    print(f"Wrote {OUTPUT_PATH}")
    for key, dataset in data["datasets"].items():
        totals = ", ".join(f"{model} {preds.count('Suspicious')} of {len(preds)} Suspicious"
                           for model, preds in dataset["predictions"].items())
        print(f"  {dataset['file']}: {totals}")
        for model, message in dataset["unavailable"].items():
            print(f"    {model} can't read it: {message}")
    stats = data["attack_stats"]
    print(f"  attack statistics: {len(stats['types'])} attack types in the held-out set, "
          f"{len(stats['absent'])} only in training ({', '.join(a['attack_type'] for a in stats['absent'])})")


if __name__ == "__main__":
    main()
