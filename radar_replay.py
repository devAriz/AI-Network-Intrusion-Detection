"""Export a short, time-ordered CSV from the saved test rows. No inference."""

import json

import numpy as np
import pandas as pd

from radar_data import OUT, PREPARED, sha256
from radar_evaluate import RESULTS, SCORES, write_json
from radar_features import FEATURES, features
from radar_train import FREEZE, text_hash

REPLAY = PREPARED / "replay_stream.csv"
SUMMARY = OUT / "replay.json"


def select_clip(times, labels):
    """Use truth only for locating a burst. Within seconds sample by time order."""
    if not len(times) or (np.diff(times) < 0).any():
        raise ValueError("Expected ordered completion times")
    seconds = (times - times[0]) // 1_000_000
    scans = np.bincount(seconds[labels != "BENIGN"], minlength=int(seconds[-1]) + 1)
    if not scans.any():
        raise ValueError("Missing port scan")
    # Find a busy 10 seconds preceded by a quieter 30 seconds. Break ties early.
    cumulative = np.r_[0, scans.cumsum()]
    ticks = np.arange(len(scans))
    next_ten = cumulative[np.minimum(ticks + 10, len(scans))] - cumulative[ticks]
    previous = cumulative[ticks] - cumulative[np.maximum(ticks - 30, 0)]

    # A mixed capture can still become a single-class clip after sampling.
    # Sample once, then check every candidate window against the retained rows.
    edges = np.searchsorted(seconds, np.arange(len(scans) + 1))
    sampled = np.concatenate([
        np.linspace(lo, hi - 1, min(20, hi - lo), dtype=int)
        for lo, hi in zip(edges[:-1], edges[1:]) if hi > lo
    ])
    starts = np.clip(ticks - 40, 0, max(0, len(scans) - 180))
    left = np.searchsorted(seconds[sampled], starts)
    right = np.searchsorted(seconds[sampled], starts + 180)
    totals = np.r_[0, np.cumsum(labels[sampled] != "BENIGN")]
    attacks = totals[right] - totals[left]
    mixed = ticks[(attacks > 0) & (attacks < right - left)]
    if not len(mixed):
        raise ValueError("No mixed clip available after sampling")
    peak = mixed[np.argmax((next_ten - previous)[mixed])]
    return sampled[left[peak]:right[peak]]


def clip_frame(times, labels, matrix):
    chosen = select_clip(times, labels)
    clip = features(pd.DataFrame(matrix[chosen], columns=FEATURES))
    offsets = (times[chosen] - times[chosen[0]]) // 1000
    clip.insert(0, "offset_ms", offsets)
    clip["true_label"] = np.where(labels[chosen] == "BENIGN", "Normal", "Suspicious")
    clip["attack_type"] = labels[chosen]
    if len(clip) > 3600 or offsets[-1] >= 180_000 or clip.true_label.nunique() != 2:
        raise ValueError("Expected a mixed demonstration within three minutes")
    return clip, chosen


def export():
    result = json.loads(RESULTS.read_text(encoding="utf-8"))
    if result["scores_sha256"] != sha256(SCORES) or result["freeze_sha256_lf"] != text_hash(FREEZE):
        raise ValueError("Changed scores or freeze")
    with np.load(SCORES, allow_pickle=False) as cache:
        if cache["features"].tolist() != FEATURES:
            raise ValueError("Changed feature order")
        clip, rows = clip_frame(cache["completed_us"], cache["labels"], cache["x"])
        alerts = cache["scores"][rows] >= result["threshold"]
    with REPLAY.open("x", encoding="utf-8", newline="") as stream:
        clip.to_csv(stream, index=False, lineterminator="\n")
    pd.testing.assert_frame_equal(clip, pd.read_csv(REPLAY), check_dtype=False)
    attacks = clip.true_label.eq("Suspicious")
    summary = dict(source_scores_sha256=result["scores_sha256"], csv_sha256_lf=text_hash(REPLAY),
                   rows=len(clip), duration_ms=int(clip.offset_ms.iloc[-1]),
                   normal=int((~attacks).sum()), portscan=int(attacks.sum()),
                   first_scan_ms=int(clip.offset_ms[attacks].min()),
                   last_scan_ms=int(clip.offset_ms[attacks].max()),
                   peak_scans_per_second=int((clip.offset_ms[attacks] // 1000).value_counts().max()),
                   detected=int(alerts[attacks].sum()), false_alarms=int(alerts[~attacks].sum()))
    write_json(SUMMARY, summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    export()
