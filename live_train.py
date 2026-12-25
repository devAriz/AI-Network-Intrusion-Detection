"""Train the live detector's model on Monday-Thursday and check it on Friday.

    .\\.venv312\\Scripts\\python.exe live_train.py --data PATH\\CICIDS2017_improved.zip

The dataset is only read, never copied. The Friday check covers port scans and floods
(DDoS). Friday has no password guessing, so our own recordings must test that.
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from live_features import FEATURES, GROUP, window_of, window_table
from radar_data import ARCHIVE_SHA256, sha256
from radar_train import metrics

OUT = Path(__file__).resolve().parent / "artifacts/live_v1"
TRAIN_DAYS = ["monday", "tuesday", "wednesday", "thursday"]
TEST_DAY = "friday"
THRESHOLD = 0.30
SETTINGS = dict(n_estimators=60, max_depth=12, min_samples_leaf=3, random_state=42)
# Written into documentation/LIVE_DETECTOR_PLAN.md before the first training run.
PASS_MARK = {"Portscan": 27, "DDoS": 30}

# Dataset column -> our short name. "Length" columns hold data bytes, without headers.
COLUMNS = {
    "Src IP": "src", "Dst IP": "dst", "Dst Port": "port", "Protocol": "protocol",
    "Timestamp": "start", "Flow Duration": "duration_us", "Label": "label",
    "Total Length of Fwd Packet": "sent", "Total Length of Bwd Packet": "received",
}


def prepare(raw: pd.DataFrame) -> pd.DataFrame:
    """Keep TCP (6) and UDP (17), and work out when each connection ended."""
    flows = raw.rename(columns=COLUMNS)
    flows = flows[flows["protocol"].isin([6, 17])].copy()
    start = pd.to_datetime(flows.pop("start"), format="ISO8601")
    flows["end_us"] = start.astype("datetime64[us]").astype("int64") + flows["duration_us"]
    flows["seconds"] = flows["duration_us"] / 1_000_000
    return flows


def label_windows(flows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the labelled windows, and which attack types each attack window holds."""
    table = window_table(flows)
    # A window is an attack if any connection in it is a real attack. Windows are matched
    # by their (source, destination, window) key.
    keys = flows[["src", "dst"]].assign(window=window_of(flows["end_us"]), label=flows["label"])
    attempted = keys["label"].str.contains("Attempted")
    real = keys["label"].ne("BENIGN") & ~attempted
    types = keys[real].drop_duplicates()
    is_attack = table.index.isin(pd.MultiIndex.from_frame(types[GROUP]))
    is_attempted = table.index.isin(pd.MultiIndex.from_frame(keys.loc[attempted, GROUP]))
    table["attack"] = is_attack.astype(int)
    # An "Attempted" attack never really worked, so such a window is neither class.
    return table[is_attack | ~is_attempted], types


def load_day(archive: str, day: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    with ZipFile(archive) as files, files.open(f"{day}.csv") as source:
        return label_windows(prepare(pd.read_csv(source, usecols=list(COLUMNS))))


def score(model, table: pd.DataFrame, types: pd.DataFrame) -> dict:
    """Overall numbers, plus windows caught for each attack type separately."""
    alerts = model.predict_proba(table[FEATURES])[:, 1] >= THRESHOLD
    flagged = table.index[alerts]
    by_type = {}
    for label, rows in types.groupby("label"):
        caught = pd.MultiIndex.from_frame(rows[GROUP]).isin(flagged)
        by_type[label] = {"windows": len(rows), "caught": int(caught.sum())}
    return {"overall": metrics(table["attack"], alerts), "by_type": by_type}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", required=True, help="path to CICIDS2017_improved.zip")
    parser.add_argument("--out", type=Path, default=OUT, help="a new folder for the model")
    args = parser.parse_args()
    if (args.out / "model.joblib").exists():
        raise SystemExit(f"{args.out} already holds a model. It will not be overwritten.")
    if sha256(Path(args.data)) != ARCHIVE_SHA256:
        raise SystemExit("This is not the expected dataset file (wrong SHA-256).")

    # Two days at a time keeps memory use reasonable on a laptop.
    days = [*TRAIN_DAYS, TEST_DAY]
    with ProcessPoolExecutor(max_workers=2) as pool:
        loaded = dict(zip(days, pool.map(load_day, [args.data] * len(days), days)))
    train = pd.concat([loaded[day][0] for day in TRAIN_DAYS])
    # n_jobs only makes training faster. It does not change the result.
    model = RandomForestClassifier(**SETTINGS, n_jobs=4).fit(train[FEATURES], train["attack"])
    model.set_params(n_jobs=1)

    result = score(model, *loaded[TEST_DAY])
    passed = all(result["by_type"][name]["caught"] >= mark for name, mark in PASS_MARK.items())
    args.out.mkdir(parents=True, exist_ok=True)
    joblib.dump(dict(model=model, features=FEATURES, threshold=THRESHOLD),
                args.out / "model.joblib", compress=3)
    report = {
        "train_windows": len(train), "train_attack_windows": int(train["attack"].sum()),
        "settings": SETTINGS, "threshold": THRESHOLD, "features": FEATURES,
        "importance": dict(zip(FEATURES, model.feature_importances_.round(4).tolist())),
        "friday": result, "pass_mark": PASS_MARK, "passed": passed,
        "model_sha256": sha256(args.out / "model.joblib"),
    }
    (args.out / "results.json").write_text(json.dumps(report, indent=2) + "\n",
                                           encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
