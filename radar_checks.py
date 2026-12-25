"""Offline regression checks with synthetic flows and isolated file paths."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import pandas as pd

import radar_data as data
import radar_evaluate as evaluation
import radar_replay as replay
import radar_split as split
import radar_train as training
from radar_features import FEATURES, features


def flows(day, times, durations):
    frame = pd.DataFrame(0, index=range(len(times)), columns=FEATURES)
    frame["Timestamp"] = pd.to_datetime(
        [f"2017-07-{day:02d} {time}" for time in times], utc=True
    )
    frame["Flow Duration"] = durations
    frame["Label"] = "BENIGN"
    return frame


class RadarChecks(unittest.TestCase):
    def setUp(self):
        # Relocate every module's copies of the path constants, including the
        # archive and one-shot marker, before calling any workflow function.
        root = data.ROOT
        scratch = root / ".verification"
        scratch.mkdir(exist_ok=True)
        tmp = Path(self.enterContext(TemporaryDirectory(dir=scratch)))
        for module in (data, split, training, evaluation, replay):
            paths = {name: tmp / path.relative_to(root) for name, path in vars(module).items()
                     if isinstance(path, Path)}
            self.enterContext(patch.multiple(module, **paths))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(evaluation, "git", side_effect=lambda cmd, *args: {
            "branch": "feature/attack-radar", "status": "", "ls-files": "",
            "rev-parse": "synthetic",
        }[cmd]))
        self.load_test = self.enterContext(patch.object(evaluation, "load_day"))
        self.load_train = self.enterContext(patch.object(split, "load_day"))

    def test_cleaning_and_duplicate_ignores_only_row_number(self):
        table = flows(6, ["17:00"] * 8 + ["19:30"], [1, 1, 2, 3, 4, 5, 6, -1, 7])
        table["id"] = range(len(table))
        table["Attempted Category"] = -1
        table["Flow Bytes/s"] = ["1", "1", " ", "inf", "-inf", "2", "3", "4", "5"]
        table.loc[5, "Label"] = "Portscan"
        table.loc[6, "Attempted Category"] = 1
        data.ARCHIVE.parent.mkdir(parents=True)
        with ZipFile(data.ARCHIVE, "w") as archive:
            archive.writestr("thursday.csv", table.to_csv(index=False))
        with patch.object(data, "ARCHIVE_SHA256", data.sha256(data.ARCHIVE)):
            kept, report = data.load_day("thursday.csv")
        self.assertEqual(kept.id.tolist(), [0, 5])
        self.assertEqual(report["removed"], dict(missing_or_blank=1, infinite=2,
                         invalid_time_or_duration=1, outside_window=1,
                         outside_labels=1, exact_duplicate=1))

    def test_features_exclude_metadata_and_reject_bad_values(self):
        row = {name: "1" for name in reversed(FEATURES)}
        sample = pd.DataFrame([{**row, "true_label": "Normal", "offset_ms": 500,
                                "Dst Port": 80, "Flow ID": "sample"}])
        self.assertEqual(features(sample).columns.tolist(), FEATURES)
        for invalid in [-1, 0.5, np.nan, np.inf, "text"]:
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                features(sample.assign(**{FEATURES[0]: invalid}))
        with self.assertRaises(ValueError):
            features(sample.drop(columns=FEATURES[0]))

    def test_windows_gap_and_float32_collisions(self):
        frame = flows(6, ["16:30", "17:49", "17:55", "18:00", "18:01", "18:02", "19:29"],
                      [2**24, 60_000_000, 2, 2**24 + 1, 7, 7, 60_000_000])
        frame.loc[3, "Label"] = "Portscan"  # Same float32 input as row zero.
        self.load_train.return_value = (frame, {})
        train, valid, report = split.development()
        self.assertEqual(train.index.tolist(), [0])
        self.assertEqual(valid.index.tolist(), [4, 5])
        self.assertEqual(report["removed_by_label"]["already_seen_inputs"], {"Portscan": 1})
        earlier = pd.concat([train, valid])
        with self.assertRaises(ValueError):
            split.final_partition(frame, earlier)
        later = flows(7, ["16:30", "16:31", "18:44", "17:20", "17:01"],
                      [7, 2**24 + 1, 60_000_000, 9, 8])
        final, _ = split.final_partition(later, earlier)
        self.assertEqual(final.index.tolist(), [4, 3])

    def test_metrics_and_inclusive_threshold(self):
        labels = np.array(["BENIGN", "BENIGN", "BENIGN", "A", "A", "B"])
        scores = np.array([0.1, 0.3, 0.6, 0.5, 0.2, 0.9])
        result = evaluation.summarize(labels, scores, 0.5)
        numbers = result["metrics"]
        self.assertEqual([numbers[k] for k in ("TN", "FP", "FN", "TP")], [2, 1, 1, 2])
        self.assertEqual(numbers["false_alarm_rate"], 1 / 3)
        self.assertEqual(numbers["f1"], 2 / 3)
        self.assertEqual(result["per_attack"]["A"], dict(count=2, detected=1, recall=0.5))
        self.assertEqual(result["per_attack"]["B"]["recall"], 1.0)

    def test_clip_preserves_order_and_limits_bursts(self):
        times = np.arange(240 * 40) * 25_000
        labels = np.where((times >= 70_000_000) & (times < 80_000_000), "Portscan", "BENIGN")
        matrix = np.zeros((len(times), len(FEATURES)), dtype=int)
        matrix[:, 0] = np.arange(len(times))
        clip, chosen = replay.clip_frame(times, labels, matrix)
        self.assertEqual(clip[FEATURES[0]].tolist(), chosen.tolist())
        self.assertTrue(clip.offset_ms.is_monotonic_increasing)
        self.assertEqual(clip.offset_ms.iloc[0], 0)
        self.assertLess(clip.offset_ms.iloc[-1], 180_000)
        self.assertEqual(len(clip), 3600)
        self.assertEqual(clip.true_label.eq("Suspicious").sum(), 200)

    def test_marker_alone_blocks_evaluation(self):
        data.OUT.mkdir(parents=True)
        evaluation.STARTED.touch()
        with self.assertRaises(FileExistsError):
            evaluation.evaluate()
        self.load_test.assert_not_called()

    def test_changed_zip_does_not_consume_test(self):
        data.OUT.mkdir(parents=True)
        data.ARCHIVE.parent.mkdir(parents=True)
        data.ARCHIVE.write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "archive SHA-256 mismatch"):
            evaluation.evaluate()
        self.assertFalse(evaluation.STARTED.exists())
        self.load_test.assert_not_called()

    def test_clip_skips_peak_that_loses_its_only_normal_row(self):
        # The first second retains even indices plus 39, omitting row 1.
        times = np.array([0] * 40 + [300, 301, 302]) * 1_000_000
        labels = np.array(["Portscan"] * 40 + ["BENIGN", "Portscan", "Portscan"])
        labels[1] = "BENIGN"
        self.assertEqual(replay.select_clip(times, labels).tolist(), [40, 41, 42])

    def test_synthetic_freeze_score_once_and_export(self):
        data.ARCHIVE.parent.mkdir(parents=True)
        with ZipFile(data.ARCHIVE, "w") as archive:
            archive.writestr("stub.txt", "synthetic")
        for module in (evaluation, training):
            self.enterContext(patch.object(module, "ARCHIVE_SHA256", data.sha256(data.ARCHIVE)))
        for filename in training.SOURCE_FILES:
            (data.ROOT / filename).write_bytes(b"# synthetic\r\n")
        dev = flows(6, ["17:00"] * 60 + ["18:10"] * 60, range(1, 121))
        test = flows(7, ["17:00:00", "17:00:30", "17:01:00", "17:01:30"], range(201, 205))
        for frame in (dev, test):
            frame.loc[1::2, "Label"] = "Portscan"
            frame.loc[1::2, "SYN Flag Count"] = 1
        self.load_train.return_value = (dev, {})
        self.load_test.return_value = (test, {})
        split.main()
        training.train()
        self.load_test.assert_not_called()
        lock = json.loads(training.FREEZE.read_text(encoding="utf-8"))
        self.assertEqual(lock["threshold"], 0.5)
        self.assertEqual(lock["model_sha256"], data.sha256(training.BUNDLE))
        with self.assertRaises(FileExistsError):
            training.train()
        evaluation.evaluate()
        with self.assertRaises(FileExistsError):
            evaluation.evaluate()
        self.load_test.assert_called_once_with("friday.csv")
        replay.export()
        clip = pd.read_csv(replay.REPLAY)
        self.assertEqual(clip.columns.tolist(), ["offset_ms", *FEATURES, "true_label", "attack_type"])
        self.assertEqual(clip.attack_type.tolist(), test.Label.tolist())
        summary = json.loads(replay.SUMMARY.read_text(encoding="utf-8"))
        self.assertEqual((summary["detected"], summary["false_alarms"]), (2, 0))


if __name__ == "__main__":
    unittest.main()
