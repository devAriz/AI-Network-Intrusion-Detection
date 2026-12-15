r"""Check that frontend\src\data\overview.json still tells the truth.

How to run (from the project folder):
    .\.venv\Scripts\python.exe verify_overview_data.py

It runs the real prediction command (predict_csv.py --model ...) on every file and model
the prototype shows, compares the answers row by row, compares every held-out number
with artifacts\stage6\evaluation.json, checks that each file is described correctly
(made-up demo or real held-out records), and prints PASS or FAIL for each check.
Exit status is 0 only if all pass.
"""

import ast
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile

PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(PROJECT_FOLDER, "frontend", "src", "data", "overview.json")
EVALUATION_PATH = os.path.join(PROJECT_FOLDER, "artifacts", "stage6", "evaluation.json")

# What overview.json must contain: exactly these files, each read by exactly these models,
# and described as exactly this kind of data. A file labelled with the wrong kind would
# show made-up rows as real ones (or the reverse), so the kinds are fixed here on purpose.
EXPECTED_DATASETS = {
    "demo_3": {"file": "data/example_unlabeled.csv", "kind": "demo",
               "id_column": "connection_id", "models": ["dt_3", "rf_3"],
               "unavailable": ["dt_ext", "rf_ext"]},      # 3 columns can't feed a 9-feature model
    "demo_9": {"file": "data/example_extended.csv", "kind": "demo",
               "id_column": "connection_id", "models": ["dt_3", "rf_3", "dt_ext", "rf_ext"],
               "unavailable": []},
    "sample": {"file": "data/demo_heldout_sample.csv", "kind": "heldout_sample",
               "id_column": "record_id", "models": ["dt_3", "rf_3", "dt_ext", "rf_ext"],
               "unavailable": []},
}
EXPECTED_DEMO = {"dt_3": "demo_3", "rf_3": "demo_3", "dt_ext": "demo_9", "rf_ext": "demo_9"}
HELDOUT_PREDICTIONS_PATH = os.path.join(PROJECT_FOLDER, "artifacts", "stage6", "heldout_predictions.csv")
FULL_DATA_PATH = os.path.join(PROJECT_FOLDER, "data", "prepared", "nsl_kdd_train_extended.csv")
# The KDD Cup 1999 attack categories ("training_attack_types", UCI KDD Archive), typed out a
# second time here so a slip in the export's copy would show up.
EXPECTED_CATEGORIES = {
    "DoS": {"back", "land", "neptune", "pod", "smurf", "teardrop"},
    "Probe": {"ipsweep", "nmap", "portsweep", "satan"},
    "R2L": {"ftp_write", "guess_passwd", "imap", "multihop", "phf", "spy", "warezclient", "warezmaster"},
    "U2R": {"buffer_overflow", "loadmodule", "perl", "rootkit"},
}
HELDOUT_KEYS = {"precision", "recall", "f1", "accuracy",
                "true_positives", "false_negatives", "false_positives", "true_negatives"}
results = []


def check(passed, description):
    results.append(bool(passed))
    print(f"[{'PASS' if passed else 'FAIL'}] {description}")


def read_csv(path):
    """The header and data rows, skipping blank lines the same way predict_csv.py does."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    return [rows[0]] + [row for row in rows[1:] if row != []]


def run_cli(input_path, model_path, folder):
    """Run predict_csv.py exactly as a person would. Return (predictions, error message)."""
    output_path = os.path.join(folder, "predictions.csv")
    run = subprocess.run([sys.executable, "predict_csv.py", input_path, output_path,
                          "--model", model_path], capture_output=True, text=True,
                         cwd=PROJECT_FOLDER)
    if run.returncode != 0:
        first_line = (run.stdout.strip() or run.stderr.strip()).splitlines()[0]
        return [], first_line.removeprefix("ERROR: ")
    with open(output_path, newline="", encoding="utf-8") as f:
        return [row["prediction"] for row in csv.DictReader(f)], None


def cli_predictions(input_path, model_path, folder):
    predictions, error = run_cli(input_path, model_path, folder)
    if error:
        print(f"       predict_csv.py said: {error}")
    return predictions


def streamlit_models():
    """Return {display name: family} from MODELS in app.py, without running the app."""
    with open(os.path.join(PROJECT_FOLDER, "app.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "MODELS":
            names = [key.value for key in node.value.keys]
            families = []
            for value in node.value.values:
                fields = {k.value: v for k, v in zip(value.keys, value.values)}
                families.append(fields["family"].value)
            return dict(zip(names, families))
    return {}


def run_checks():
    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)
    with open(EVALUATION_PATH, encoding="utf-8") as f:
        evaluation = json.load(f)

    # 1. The file was made from the current evaluation.json
    with open(EVALUATION_PATH, "rb") as f:
        current_hash = hashlib.sha256(f.read()).hexdigest()
    check(data["sources"]["evaluation_sha256"] == current_hash,
          "overview.json was exported from the current evaluation.json")

    # 2. Same models and names as the Streamlit app, each with the right demo file
    models = {m["id"]: m for m in data["models"]}
    check({m["name"]: m["id"] for m in data["models"]} == streamlit_models(),
          "model names and families match MODELS in app.py")
    check({key: m["demo_dataset"] for key, m in models.items()} == EXPECTED_DEMO and
          all(m.get("inputs") == evaluation["heldout_results"][key]["features"]
              for key, m in models.items()),
          "each model lists its input columns and the demo file that fits them")
    check(data["default_model"] == "dt_3" and data.get("default_dataset") == "demo_3",
          "first visit opens the 3-column classroom demo with the original Stage 3 tree (dt_3)")

    # 3. Held-out numbers are copied exactly
    counts = evaluation["split"]["counts"]["heldout"]
    benchmark = data["benchmark"]
    check(benchmark["training"] == evaluation["split"]["counts"]["training"] and
          benchmark["seed"] == evaluation["seed"] and
          benchmark["fold_sizes"] == evaluation["split"]["fold_sizes"],
          "training distribution, seed and validation fold sizes match the saved comparison")
    baseline = [v["f1"] for v in evaluation["validation_results"] if v["family"] == "baseline"]
    check(benchmark["baseline"] == evaluation["heldout_results"]["baseline"] and
          baseline == [benchmark["baseline_validation_f1"]],
          "training-majority baseline and validation score match the saved comparison")
    check(set(benchmark["details"]) == set(EXPECTED_DEMO) and
          all(benchmark["details"][model_id][key] == evaluation["heldout_results"][model_id][key]
              for model_id in EXPECTED_DEMO
              for key in ("settings", "top_inputs", "false_alarms_by_service")),
          "all model settings, top inputs and false alarm summaries match the saved comparison")
    check(data["heldout_set"] == {"records": counts["total"], "normal": counts["Normal"],
                                  "attacks": counts["Suspicious"], "dataset": evaluation["dataset"]},
          f"held-out set size matches ({counts['total']:,} records, {counts['Suspicious']:,} attacks)")
    for model_id in EXPECTED_DEMO:
        model, saved = models.get(model_id, {}), evaluation["heldout_results"][model_id]
        heldout = model.get("heldout", {})
        same = set(heldout) == HELDOUT_KEYS and all(heldout[k] == saved[k] for k in HELDOUT_KEYS)
        same &= model.get("model_path") == saved["model_path"]
        same &= model.get("validation_f1") == evaluation["chosen_on_validation"][model_id]["f1"]
        same &= model.get("chosen_by_validation") == (model_id == evaluation["selected_family"])
        check(same, f"{model_id}: held-out precision {saved['precision']:.3f}, recall "
                    f"{saved['recall']:.3f}, F1 {saved['f1']:.3f}, false alarms "
                    f"{saved['false_positives']}, missed {saved['false_negatives']} match evaluation.json")

    # 4. Exactly the expected files, described correctly, and every prediction equals the CLI
    check(set(data["datasets"]) == set(EXPECTED_DATASETS),
          f"overview.json has exactly the three files: {', '.join(EXPECTED_DATASETS)}")
    with tempfile.TemporaryDirectory() as folder:
        for key, want in EXPECTED_DATASETS.items():
            dataset = data["datasets"].get(key, {})
            on_disk = read_csv(os.path.join(PROJECT_FOLDER, want["file"]))
            described = all(dataset.get(field) == want[field] for field in ("file", "kind", "id_column"))
            check(described and [dataset.get("header")] + (dataset.get("rows") or []) == on_disk,
                  f"{want['file']}: described as '{want['kind']}', rows equal the file "
                  f"({len(on_disk) - 1} rows)")
            check(sorted(dataset.get("predictions", {})) == sorted(want["models"]) and
                  sorted(dataset.get("shares", {})) == sorted(want["models"]) and
                  all(dataset.get("inputs", {}).get(m) == evaluation["heldout_results"][m]["features"]
                      for m in want["models"]),
                  f"{want['file']}: has predictions and the model's input columns for "
                  f"{', '.join(want['models'])}")
            # Models that can't read this file: the saved reason must be the CLI's own message.
            unavailable = dataset.get("unavailable", {})
            same_reasons = sorted(unavailable) == sorted(want["unavailable"])
            for model_id in want["unavailable"]:
                _, error = run_cli(want["file"], models[model_id]["model_path"], folder)
                same_reasons &= error is not None and unavailable.get(model_id) == error
            check(same_reasons,
                  f"{want['file']}: models that can't read it are "
                  f"{', '.join(want['unavailable']) or 'none'}, with predict_csv.py's own reason")
            for model_id in want["models"]:
                predictions = dataset.get("predictions", {}).get(model_id)
                expected = cli_predictions(want["file"], models[model_id]["model_path"], folder)
                shares = {label: f"{expected.count(label) / len(expected):.1%}" if expected else None
                          for label in ("Normal", "Suspicious")}
                check(bool(expected) and predictions == expected and
                      dataset.get("shares", {}).get(model_id) == shares,
                      f"{want['file']} with {model_id}: equals predict_csv.py output "
                      f"({expected.count('Suspicious')} Suspicious of {len(expected)}, "
                      f"{shares['Suspicious']})")

    # 5. The classroom numbers for the original model
    demo = data["datasets"]["demo_3"]["predictions"]["dt_3"]
    share = data["datasets"]["demo_3"]["shares"]["dt_3"]["Suspicious"]
    check((len(demo), demo.count("Suspicious"), demo.count("Normal"), share) == (7, 4, 3, "57.1%"),
          f"Load Demo Data with the original model: {len(demo)} analyzed, "
          f"{demo.count('Suspicious')} flagged, {share}, {demo.count('Normal')} Normal")

    # 6. Attack Statistics: recount every held-out attack from the per-record predictions
    stats = data["attack_stats"]
    recount = {}
    with open(HELDOUT_PREDICTIONS_PATH, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["true_label"] != "Suspicious":
                continue
            entry = recount.setdefault(row["attack_type"], {"total": 0, "caught": dict.fromkeys(EXPECTED_DEMO, 0)})
            entry["total"] += 1
            for model_id in EXPECTED_DEMO:
                entry["caught"][model_id] += row[model_id] == "Suspicious"
    saved = {t["attack_type"]: {"total": t["total"], "caught": t["caught"]} for t in stats["types"]}
    check(saved == recount,
          f"attack statistics equal a recount of heldout_predictions.csv ({len(recount)} attack types, "
          f"{sum(e['total'] for e in recount.values()):,} attacks, caught counts for all four models)")
    totals_match = sum(t["total"] for t in stats["types"]) == counts["Suspicious"]
    for model_id in EXPECTED_DEMO:
        totals_match &= sum(t["caught"][model_id] for t in stats["types"]) == \
            evaluation["heldout_results"][model_id]["true_positives"]
    check(totals_match, "the types add up to the held-out attacks, and each model's caught attacks "
                        "add up to its true positives in evaluation.json")
    order = [(-t["total"], t["attack_type"]) for t in stats["types"]]
    check(order == sorted(order), "attack types are listed largest first")
    category_of = {name: kind for kind, names in EXPECTED_CATEGORIES.items() for name in names}
    with open(FULL_DATA_PATH, newline="", encoding="utf-8") as f:
        in_file = {}
        for row in csv.DictReader(f):
            in_file[row["attack_type"]] = in_file.get(row["attack_type"], 0) + 1
    named = [t["attack_type"] for t in stats["types"]] + [a["attack_type"] for a in stats["absent"]]
    check(set(in_file) - {"normal"} == set(category_of) and
          all(t["category"] == category_of[t["attack_type"]] for t in stats["types"] + stats["absent"]) and
          sorted(named) == sorted(category_of),
          f"all {len(category_of)} attack types in the dataset have their KDD Cup 99 category "
          "(DoS, Probe, R2L or U2R)")
    absent = {a["attack_type"]: a["records"] for a in stats["absent"]}
    absent_order = [(-a["records"], a["attack_type"]) for a in stats["absent"]]
    check(absent == {name: n for name, n in in_file.items() if name != "normal" and name not in recount}
          and absent_order == sorted(absent_order),
          "types never in the held-out set, with their record counts: " +
          ", ".join(f"{name} {n:,}" for name, n in absent.items()))


def main():
    try:
        run_checks()
    except (OSError, KeyError, IndexError, AttributeError, TypeError, ValueError) as error:
        # A missing file or a changed layout is a failure, reported in one plain line.
        check(False, f"could not finish the checks ({type(error).__name__}: {error})")
    print(f"\n{sum(results)} of {len(results)} checks passed.")
    sys.exit(0 if results and all(results) else 1)


if __name__ == "__main__":
    main()
