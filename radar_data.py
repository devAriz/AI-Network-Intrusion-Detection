"""Read the corrected CIC-IDS2017 flows locally. The CLI opens Thursday only."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "data/raw/cicids2017/CICIDS2017_improved.zip"
PREPARED = ROOT / "data/prepared/cicids2017"
OUT = ROOT / "artifacts/radar_v1"
ARCHIVE_SHA256 = "97fdb91d339e2d8cf5627f981b831e5e7e400b981c58181c451a38fd03c48883"

# UTC flow starts, inclusive on the left and exclusive on the right.
WINDOWS = {
    "thursday.csv": ("2017-07-06 16:30", "2017-07-06 19:30"),
    "friday.csv": ("2017-07-07 16:30", "2017-07-07 18:45"),
}
TEXT_COLUMNS = {"Flow ID", "Src IP", "Dst IP", "Timestamp", "Label"}


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _clean_chunk(frame, start, stop, removed):
    """Apply each rule only to the survivors of earlier rules."""
    def exclude(rule, mask):
        removed[rule] += int(mask.sum())
        return frame.loc[~mask]

    # Whitespace-only cells can make an otherwise numeric column look like text.
    for name in frame.select_dtypes(exclude="number"):
        text = frame[name].astype("string").str.strip()
        text = text.mask(text.eq(""))
        frame[name] = text if name in TEXT_COLUMNS else pd.to_numeric(text)
    frame = exclude("missing_or_blank", frame.isna().any(axis=1))
    frame = exclude("infinite", frame.isin([np.inf, -np.inf]).any(axis=1))

    frame["Timestamp"] = pd.to_datetime(
        frame["Timestamp"], format="ISO8601", utc=True, errors="coerce"
    )
    duration = frame["Flow Duration"]
    invalid = frame["Timestamp"].isna() | (duration < 0) | (duration % 1 != 0)
    frame = exclude("invalid_time_or_duration", invalid)
    frame["Flow Duration"] = frame["Flow Duration"].astype("int64")
    frame = exclude("outside_window", ~frame["Timestamp"].between(start, stop, inclusive="left"))

    labels = frame["Label"]
    selected = labels.eq("BENIGN") | labels.str.contains("portscan", case=False, regex=False)
    return exclude("outside_labels", ~selected | frame["Attempted Category"].ne(-1))


def load_day(member: str) -> tuple[pd.DataFrame, dict]:
    """Return flows in source order and an audit report. Reserve Friday for final scoring."""
    if member not in WINDOWS:
        raise ValueError("Expected thursday.csv or friday.csv")
    if sha256(ARCHIVE) != ARCHIVE_SHA256:
        raise ValueError("CIC-IDS2017 archive SHA-256 mismatch")
    start, stop = (pd.Timestamp(t, tz="UTC") for t in WINDOWS[member])
    removed = dict.fromkeys(
        ["missing_or_blank", "infinite", "invalid_time_or_duration",
         "outside_window", "outside_labels", "exact_duplicate"], 0
    )
    chunks = []
    rows_read = 0
    with ZipFile(ARCHIVE) as archive:
        with archive.open(member) as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        with archive.open(member) as source, pd.read_csv(
            source, chunksize=40_000, skip_blank_lines=False
        ) as reader:
            for chunk in reader:
                rows_read += len(chunk)
                cleaned = _clean_chunk(chunk, start, stop, removed)
                if not cleaned.empty:
                    chunks.append(cleaned)
    if not chunks:
        raise ValueError(f"No eligible flows in {member}")

    # A fresh export row number does not make a repeated record a new flow.
    # Deduplicate across chunks, retaining the first occurrence in file order.
    data = pd.concat(chunks, ignore_index=True)
    duplicate = data.duplicated(subset=data.columns.drop("id"))
    removed["exact_duplicate"] = int(duplicate.sum())
    data = data.loc[~duplicate].reset_index(drop=True)
    if len(data) + sum(removed.values()) != rows_read:
        raise ValueError("Cleaning counts do not reconcile")
    report = {
        "member": member,
        "sha256": digest,
        "rows_read": rows_read,
        "removed": removed,
        "rows_kept": len(data),
        "labels": data["Label"].value_counts().to_dict(),
    }
    return data, report


if __name__ == "__main__":
    _, summary = load_day("thursday.csv")
    print(json.dumps(summary, indent=2))
