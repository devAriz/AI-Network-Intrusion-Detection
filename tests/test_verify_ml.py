"""Synthetic cache checks and consistency checks on the published aggregates."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import verify_ml
from ml_export import comparison_csv
from ml_features import ROOT, sha256
from ml_freeze import STUDY, read_json


class PublishedResultsTests(unittest.TestCase):
    def test_comparison_distinguishes_trial_measurements_from_frozen_bundles(self):
        trials = read_json(STUDY / "trials.json")
        selected = read_json(STUDY / "freeze.json")["selected"]
        history = read_json(STUDY / "history.json")["models"]
        exported = comparison_csv(STUDY, read_json(STUDY / "evaluation.json"))
        self.assertEqual(exported, (ROOT / "MODEL_COMPARISON.csv").read_text(encoding="utf-8"))
        timings = ("cv_train_seconds", "cv_predict_seconds", "train_seconds", "predict_seconds")
        for row in csv.DictReader(io.StringIO(exported)):
            model = row["model"]
            with self.subTest(dataset=row["dataset"], model=model, point=row["point"]):
                if "grouped OOF" in row["dataset"]:
                    trial = trials[row["trial"]]
                    for field in (*timings, "model_bytes"):
                        value = trial[field]
                        self.assertEqual(row[field], "" if value is None else str(value))
                else:
                    entry = selected[model[3:]] if model.startswith("ml_") else history[model]
                    self.assertEqual(int(row["model_bytes"]), entry["bytes"])
                    for field in timings:
                        self.assertEqual(row[field], "")

    def test_published_cohorts_and_exports_match_the_frozen_evaluation(self):
        report = read_json(STUDY / "evaluation.json")
        dashboard = read_json(ROOT / "frontend/src/data/ml.json")
        freeze = read_json(STUDY / "freeze.json")
        self.assertEqual(dashboard["recommended"], freeze["recommended"])
        for field, name in [("scores_sha256", "scores.npz"), ("freeze_sha256", "freeze.json")]:
            self.assertEqual(report[field], sha256(STUDY / name))
            self.assertEqual(dashboard[field], report[field])
        with (ROOT / "MODEL_COMPARISON.csv").open(encoding="utf-8", newline="") as stream:
            rows = [r for r in csv.DictReader(stream) if "grouped OOF" not in r["dataset"]]
        self.assertEqual(len(rows), 11)
        for cohort, label in [("independent", "KDDTest+ clean test"),
                              ("comparison", "KDDTrain+ seed-42 retrospective")]:
            source, result = report[cohort], dashboard[cohort]
            self.assertEqual(set(result), {"dataset", "attacks", "normal", "rows", "metrics"})
            self.assertEqual(result["dataset"], label)
            for field in ("dataset", "attacks", "normal", "rows"):
                self.assertEqual(result[field], source[field])
            exported = {r["model"]: r for r in rows if r["dataset"] == label}
            self.assertEqual(set(exported), set(freeze[cohort]))
            self.assertEqual(set(result["metrics"]), set(freeze[cohort]))
            for key, metrics in result["metrics"].items():
                self.assertEqual(metrics, source["models"][key]["metrics"])
                self.assertEqual(int(exported[key]["rows"]), result["rows"])
                for field, value in metrics.items():
                    self.assertEqual(float(exported[key][field]), value)
                if key.startswith("ml_"):
                    self.assertEqual(float(exported[key]["threshold"]),
                                     freeze["selected"][key[3:]]["threshold"])


class VerifyMLTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "scores.npz"
        self.digest = "a" * 64
        self.pins = {"artifacts/ml_v1/freeze.json": self.digest}
        self.enterContext(patch.object(verify_ml, "REFERENCE_BYTES", self.pins))
        self.lock = {
            "comparison": ["dt_3", "ml_compact", "ml_full"],
            "independent": ["dt_3", "ml_compact"],
            "recommended": "ml_compact",
            "selected": {"compact": {"threshold": .2}, "full": {"threshold": .17}},
        }
        self.check_lock = self.enterContext(patch.object(verify_ml, "check_lock", return_value=self.lock))
        frame = pd.DataFrame({"label": ["Normal", "Normal", "Suspicious", "Suspicious"]},
                             index=[2, 5, 6, 8])
        self.enterContext(patch.object(verify_ml, "partitions", return_value=(None, frame)))
        self.enterContext(patch.object(verify_ml, "checked_frame", return_value=frame))
        self.arrays = {"lock": np.array(self.digest)}
        for cohort in ("comparison", "independent"):
            self.arrays[cohort + "_row"] = frame.index.to_numpy()
            self.arrays[cohort + "_truth"] = np.array([False, False, True, True])
            self.arrays[cohort + "_dt_3"] = np.array([.5, 1., .5, 1.])
            self.arrays[cohort + "_ml_compact"] = np.array([0., .19, .2, .5])
        self.arrays["comparison_ml_full"] = np.array([0., .17, .17, .1])
        history = {"models": {"dt_3": {"heldout": {"confusion_matrix": [[1, 1], [1, 1]]}}}}
        (self.folder / "history.json").write_text(json.dumps(history), encoding="utf-8")
        self.save(self.arrays)

    def save(self, arrays):
        np.savez_compressed(self.path, **arrays)
        self.pins["artifacts/ml_v1/scores.npz"] = sha256(self.path)

    def test_decisions_and_output(self):
        results = verify_ml.verify(self.folder)
        self.check_lock.assert_called_once_with(self.folder, self.digest)
        self.assertEqual(results["comparison"]["dt_3"]["recall"], .5)
        self.assertEqual(results["comparison"]["ml_full"]["fpr"], .5)
        self.assertEqual(results["independent"]["ml_compact"]["accuracy"], 1.)
        with patch.object(verify_ml, "verify", return_value=results), patch("sys.argv", ["verify_ml.py"]), \
                patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(verify_ml.main(), 0)
        self.assertEqual(output.getvalue().count("both 90% YES"), 2)
        self.assertEqual(output.getvalue().count("both 90% NO"), 3)

    def test_digest_checked_before_opening_arrays(self):
        self.path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            verify_ml.verify(self.folder)

    def test_malformed_cache_rejected_even_with_matching_digest(self):
        rows = self.arrays["comparison_row"]
        truth = self.arrays["comparison_truth"]
        scores = self.arrays["comparison_dt_3"]
        cases = [
            ("lock", np.array("b" * 64)), ("lock", np.array([self.digest])),
            ("independent_ml_full", scores), ("comparison_row", rows[::-1]),
            ("comparison_row", rows.astype(float)), ("comparison_truth", ~truth),
            ("comparison_truth", truth.astype(int)), ("comparison_dt_3", scores[:, None]),
            ("comparison_dt_3", scores.astype(np.float32)),
        ]
        cases.extend(("comparison_dt_3", np.array([x, 1., .5, 1.]))
                     for x in (np.nan, np.inf, -.01, 1.01))
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.save({**self.arrays, key: value})
                with self.assertRaises(ValueError):
                    verify_ml.verify(self.folder)
        self.save({k: v for k, v in self.arrays.items() if k != "independent_truth"})
        with self.assertRaisesRegex(ValueError, "Missing"):
            verify_ml.verify(self.folder)

    def test_historical_confusion_must_match(self):
        self.save({**self.arrays, "comparison_dt_3": np.array([0., 0., 1., 1.])})
        with self.assertRaisesRegex(ValueError, "Historical"):
            verify_ml.verify(self.folder)

    def test_report_checked_when_present(self):
        results = verify_ml.verify(self.folder)
        report = {"freeze_sha256": self.digest, "scores_sha256": sha256(self.path),
                  "recommended": "ml_compact"}
        for cohort, models in results.items():
            report[cohort] = {"rows": 4, "attacks": 2, "normal": 2,
                              "models": {k: {"metrics": v} for k, v in models.items()}}
        path = self.folder / "evaluation.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        verify_ml.verify(self.folder)
        report["independent"]["models"]["ml_compact"]["metrics"]["fpr"] = .5
        path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Wrong fpr"):
            verify_ml.verify(self.folder)
