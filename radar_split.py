"""Separate capture sessions and purge identical model inputs across periods."""

import json

import numpy as np
import pandas as pd

from radar_data import OUT, PREPARED, WINDOWS, load_day, sha256
from radar_features import features


DEVELOPMENT = PREPARED / "development.csv.gz"
REPORT = OUT / "development.json"
TRAIN_END = pd.Timestamp("2017-07-06 17:50", tz="UTC")
VALIDATION_START = pd.Timestamp("2017-07-06 18:00", tz="UTC")


def _labels(frame):
    return frame["Label"].value_counts().to_dict()


def _summary(frame):
    if frame.empty:
        raise ValueError("No flows retained for a partition")
    benign = int(frame["Label"].eq("BENIGN").sum())
    return {
        "rows": len(frame),
        "labels": _labels(frame),
        "normal": benign,
        "suspicious": len(frame) - benign,
        "first_start_utc": frame["Timestamp"].min().isoformat(),
        "last_start_utc": frame["Timestamp"].max().isoformat(),
        "first_completion_utc": frame["completed"].min().isoformat(),
        "last_completion_utc": frame["completed"].max().isoformat(),
    }


def _within_window(frame, member, removed):
    start, stop = (pd.Timestamp(t, tz="UTC") for t in WINDOWS[member])
    starts = frame["Timestamp"]
    if starts.isna().any() or not starts.between(start, stop, inclusive="left").all():
        raise ValueError(f"Unexpected flow start outside {member} window")

    # All features become available only once the flow has finished.
    completed = starts + pd.to_timedelta(frame["Flow Duration"], unit="us")
    if completed.isna().any() or (completed < starts).any():
        raise ValueError("Invalid completion time")
    late = completed >= stop
    removed["end_at_or_after_cutoff"] = _labels(frame.loc[late])
    kept = frame.loc[~late].assign(completed=completed.loc[~late])
    return kept.sort_values("completed", kind="stable")


def _unseen(later, earlier, removed):
    # Scikit-learn trees convert inputs to float32. Different integer durations
    # can become identical at this precision. Compare all columns, never labels.
    previous = pd.MultiIndex.from_frame(features(earlier).astype(np.float32))
    current = pd.MultiIndex.from_frame(features(later).astype(np.float32))
    seen = current.isin(previous)
    removed["already_seen_inputs"] = _labels(later.loc[seen])
    retained = later.loc[~seen]
    if current[~seen].intersection(previous).size:
        raise ValueError("Cross-period feature overlap")
    return retained


def development():
    """Use only Thursday. Exclude the gap and flows crossing either boundary."""
    data, cleaning = load_day("thursday.csv")
    removed = {}
    data = _within_window(data, "thursday.csv", removed)
    early = data["completed"] < TRAIN_END
    late = data["Timestamp"] >= VALIDATION_START
    removed["gap_or_crossing"] = _labels(data.loc[~early & ~late])
    train = data.loc[early]
    validation = _unseen(data.loc[late], train, removed)
    report = {
        "cleaning": cleaning,
        "removed_by_label": removed,
        "train": _summary(train),
        "validation": _summary(validation),
    }
    return train, validation, report


def final_partition(frame, development_frame):
    """Apply the predeclared Friday rules to an already cleaned frame."""
    removed = {}
    candidate = _within_window(frame, "friday.csv", removed)
    final = _unseen(candidate, development_frame, removed)
    return final, {"removed_by_label": removed, "test": _summary(final)}


def main():
    if (OUT / "freeze.json").exists():
        raise SystemExit("A model is frozen. Refusing to rewrite the development data.")
    train, validation, report = development()
    combined = pd.concat([
        features(train).assign(Label=train["Label"], partition="train"),
        features(validation).assign(Label=validation["Label"], partition="validation"),
    ], ignore_index=True)
    PREPARED.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    combined.to_csv(
        DEVELOPMENT, index=False, lineterminator="\n",
        compression={"method": "gzip", "mtime": 0, "compresslevel": 6},
    )
    report["development_sha256"] = sha256(DEVELOPMENT)
    summary = json.dumps(report, indent=2, sort_keys=True)
    REPORT.write_text(summary + "\n", encoding="utf-8", newline="\n")
    print(summary)


if __name__ == "__main__":
    main()
