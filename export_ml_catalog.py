r"""Write frontend/src/data/ml_models.json, the dashboard's list of the two upgraded models.

This runs before the models' final test, so the file holds no test or validation scores:
only each model's name, inputs, decision threshold and one example record for its
download template. It reads artifacts/ml_v1/freeze.json and trials.json without changing
them, loads each frozen model file only to confirm its inputs and threshold, and reads the
first record of the training example. It scores no data.

    .\.venv312\Scripts\python.exe export_ml_catalog.py           # write the file
    .\.venv312\Scripts\python.exe export_ml_catalog.py --check   # compare, change nothing
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

from ml_reference import REFERENCE
from model_catalog import UPGRADED_EXAMPLES, UPGRADED_MODELS
from predict_csv import load_model

ROOT = Path(__file__).resolve().parent
STUDY = ROOT / "artifacts" / "ml_v1"
OUTPUT = ROOT / "frontend" / "src" / "data" / "ml_models.json"
PENDING = ("Final test pending. These models were chosen using the training data only and "
           "have not been scored on test data yet, so no test scores are shown.")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    lock = json.loads((STUDY / "freeze.json").read_text(encoding="utf-8"))
    trials = json.loads((STUDY / "trials.json").read_text(encoding="utf-8"))
    [example] = UPGRADED_EXAMPLES
    with (ROOT / example["file"]).open(encoding="utf-8-sig", newline="") as stream:
        first = next(csv.DictReader(stream))
    models = []
    for entry in UPGRADED_MODELS:
        schema = entry["id"].removeprefix("ml_")
        frozen = lock["selected"][schema]
        path = ROOT / entry["model_path"]
        if sha256(path) != frozen["bundle_sha256"]:
            raise ValueError(f"{entry['model_path']} differs from the frozen model.")
        model = load_model(path)
        spec = trials[frozen["key"]]["spec"]
        if (model.id != entry["id"] or model.name != entry["name"]
                or model.threshold != frozen["threshold"] or model.features != spec["features"]):
            raise ValueError(f"{entry['model_path']} does not match freeze.json and trials.json.")
        models.append({
            "id": entry["id"],
            "name": entry["name"],
            "schema": schema,
            "algorithm": spec["algorithm"].capitalize(),   # "Random Forest" -> "Random forest"
            "inputs": spec["features"],
            "threshold": frozen["threshold"],
            "recommended": entry["id"] == lock["recommended"],
            "sample": {"record_id": first["record_id"],
                       **{name: first[name] for name in spec["features"]}},
        })
    return {
        "status": "final_test_pending",
        "note": PENDING,
        "example": {key: example[key] for key in ("id", "file", "title")},
        "models": models,
        "reference": {name: REFERENCE[name] for name in sorted({n for m in models for n in m["inputs"]})},
    }


def render(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with the saved file only")
    args = parser.parse_args(argv)
    try:
        expected = render(build())
    except (OSError, ValueError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != expected:
            print(f"ERROR: {OUTPUT.relative_to(ROOT)} is missing or out of date. "
                  "Run export_ml_catalog.py to rewrite it.", file=sys.stderr)
            return 1
        print(f"OK: {OUTPUT.relative_to(ROOT)} matches the frozen models.")
        return 0
    OUTPUT.write_bytes(expected)
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({len(expected):,} bytes, no scores).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
