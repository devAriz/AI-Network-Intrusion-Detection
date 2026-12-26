"""Try the finished live model on a dataset it has never seen: CSE-CIC-IDS2018.

    .\\.venv312\\Scripts\\python.exe live_outside_test.py --data PATH\\CSECICIDS2018_improved.zip

Nothing is trained or tuned here. The method was written down first, in
documentation/LIVE_OUTSIDE_TEST.md. The ZIP is only read, never unpacked, and it is not in Git.
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import joblib
import pandas as pd

from live_train import COLUMNS, label_windows, prepare
from radar_data import sha256

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "documentation/live_outside_test.json"
ARCHIVE_SHA256 = "7f7b6f8065a88527bcb6e1579f088e1d0480a49903c5fd7e4e907ab238344f6e"
PARTS = 8             # a day is worked on in 8 parts, because this laptop has little free memory
CHUNK = 400_000       # rows read at a time


def read_in_parts(source, chunk=CHUNK):
    """Read one day's CSV piece by piece. Every device pair stays whole inside one part.

    Addresses become plain numbers to save memory. They only group rows, as in training.
    """
    numbers, parts = {}, [[] for _ in range(PARTS)]
    kinds = {name: "category" for name in ("Src IP", "Dst IP", "Label")}
    for raw in pd.read_csv(source, usecols=list(COLUMNS), dtype=kinds, chunksize=chunk):
        flows = prepare(raw).drop(columns=["duration_us", "protocol"])
        for side in ("src", "dst"):
            names = flows[side].cat.categories
            flows[side] = flows[side].cat.rename_categories(
                [numbers.setdefault(name, len(numbers)) for name in names]).astype("int32")
        flows["label"] = flows["label"].astype(str).astype("category")
        flows = flows.astype({"port": "int32", "seconds": "float32"})
        for part, rows in flows.groupby((flows["src"] + flows["dst"]) % PARTS):
            parts[part].append(rows)
    for pieces in parts:
        if pieces:
            rows = pd.concat(pieces, ignore_index=True)
            pieces.clear()
            yield rows.assign(label=rows["label"].astype(str))


def score_day(models, source, chunk=CHUNK):
    """Count windows, caught attack windows by type, and false alarms, for every model."""
    normal, windows, found = 0, set(), Counter()
    caught = {name: Counter() for name in models}
    alarms = Counter()
    for flows in read_in_parts(source, chunk):
        table, types = label_windows(flows)
        windows.update(table.index.get_level_values("window").unique())
        normal += int((table["attack"] == 0).sum())
        found.update(types["label"])
        for name, saved in models.items():
            alerts = saved["model"].predict_proba(table[saved["features"]])[:, 1] >= saved["threshold"]
            alarms[name] += int((alerts & (table["attack"] == 0)).sum())
            hit = types.set_index(["src", "dst", "window"]).index.isin(table.index[alerts])
            caught[name].update(types["label"][hit])
    return dict(hours=round(len(windows) / 120, 2), normal=normal, attacks=dict(sorted(found.items())),
                models={name: dict(false_alarms=alarms[name],
                                   caught={label: caught[name][label] for label in sorted(found)})
                        for name in models})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", required=True, help="path to CSECICIDS2018_improved.zip")
    args = parser.parse_args()
    if RESULTS.exists():
        raise SystemExit(f"{RESULTS.name} already exists. This test is run once.")
    if sha256(Path(args.data)) != ARCHIVE_SHA256:
        raise SystemExit("This is not the expected dataset file (wrong SHA-256).")
    models = {folder: joblib.load(ROOT / "artifacts" / folder / "model.joblib")
              for folder in ("live_v1", "live_v2_candidate")
              if (ROOT / "artifacts" / folder / "model.joblib").exists()}
    days = {}
    with ZipFile(args.data) as files:
        for day in files.namelist():
            with files.open(day) as source:
                days[day] = score_day(models, source)
            print(day, json.dumps(days[day]), flush=True)
    RESULTS.write_text(json.dumps(dict(archive_sha256=ARCHIVE_SHA256, days=days), indent=1) + "\n",
                       encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
