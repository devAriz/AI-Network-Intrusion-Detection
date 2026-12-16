"""Fast audit checks. Run ml_history.py for full raw-data and prediction parity."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import ml_history as history
import package_submission as package


class HistoricalAuditTests(unittest.TestCase):
    def test_unequal_groups_count_rows_and_conflicts_separately(self):
        inputs = pd.DataFrame({"duration": [1, 1, 1, 2, 2, 3]})
        labels = pd.Series(["Suspicious", "Normal", "Normal", "Normal", "Normal", "Suspicious"])
        self.assertEqual(history.group_summary(inputs, labels), {
            "distinct_inputs": 3, "repeated_groups": 2, "rows_in_repeated_groups": 5,
            "duplicates_after_first": 3, "mixed_label_groups": 1, "rows_in_mixed_groups": 3,
            "minimum_in_sample_errors": 1, "largest_group": 3,
        })

    def test_split_is_grouped_and_independent_of_labels_and_row_order(self):
        triples = [(i, i, 0) for i in range(30) for _ in range(1 + i % 4)]
        table = pd.DataFrame(triples, columns=history.BASIC)
        table["label"] = ["Suspicious" if i % 2 else "Normal" for i in table.index]
        train, test, folds = history.split(table)
        self.assertEqual(set(folds.index), set(train.index))
        self.assertEqual(set(folds), set(range(5)))
        self.assertGreaterEqual(len(test), 0.2 * len(table))
        self.assertFalse(set(train.duration_seconds) & set(test.duration_seconds))
        self.assertTrue((folds.groupby(train.duration_seconds).nunique() == 1).all())
        alternate = table.iloc[::-1].assign(label="Normal")
        _, other_test, other_folds = history.split(alternate)
        self.assertEqual(set(test.index), set(other_test.index))
        self.assertEqual(folds.to_dict(), other_folds.to_dict())

    def test_rank_metrics_use_scores_instead_of_hard_labels(self):
        labels = ["Normal", "Normal", "Suspicious", "Suspicious"]
        scores = [0.1, 0.2, 0.3, 0.4]
        result = history.metrics(labels, ["Normal"] * 4, scores)
        self.assertEqual(result["confusion_matrix"], [[2, 0], [2, 0]])
        self.assertEqual(result["roc_auc"], 1)
        self.assertEqual(result["average_precision"], 1)
        self.assertEqual(result["mcc"], 0)
        self.assertEqual(result["f2"], 0)
        self.assertEqual(result["balanced_accuracy"], 0.5)
        result = history.from_counts(8, 2, 1, 3)
        self.assertAlmostEqual(result["fpr"], 2 / 10)
        self.assertAlmostEqual(result["fnr"], 1 / 4)
        self.assertAlmostEqual(result["f2"], 15 / 21)
        with self.assertRaisesRegex(ValueError, "Prediction count"):
            history.metrics(labels, labels[:3], scores)
        with self.assertRaisesRegex(ValueError, "Unexpected classes"):
            history.metrics(labels, ["unknown"] * 4, scores)

    def test_corrupt_model_is_rejected_before_deserialization(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        model = root / history.MODELS["dt_3"]
        model.parent.mkdir(parents=True)
        model.write_bytes(b"not the reference model")
        with patch.object(package, "ROOT", root), patch.object(history.joblib, "load") as load:
            with self.assertRaisesRegex(ValueError, "Changed reference"):
                history.load_historical("dt_3", history.BASIC, {}, {})
            load.assert_not_called()

    def test_existing_output_is_preserved_before_audit(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        output = root / "saved.json"
        output.write_bytes(b"unchanged")
        with patch.object(sys, "argv", ["ml_history.py", "--output", str(output)]), \
                patch.object(history, "audit") as run, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as failure:
                history.main()
            self.assertEqual(failure.exception.code, 2)
            run.assert_not_called()
        self.assertEqual(output.read_bytes(), b"unchanged")

    def test_reordered_rows_fail_even_with_the_same_metrics(self):
        test = pd.DataFrame([(1, 2, 3, "Normal"), (1, 2, 3, "Normal")],
                            columns=history.BASIC + ["label"])
        outputs = {"baseline": ["Suspicious"] * 2, "dt_3": ["Normal"] * 2}
        rows = test.rename(columns={"label": "true_label"})
        rows.insert(0, "row_number", [2, 1])
        rows["model_prediction"] = outputs["dt_3"]
        rows["baseline_prediction"] = outputs["baseline"]
        with patch.object(history, "read_table", return_value=rows):
            with self.assertRaisesRegex(ValueError, "Stage 3 prediction CSV differs"):
                history.check_predictions(test, outputs)


class PublishedHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        artifact = Path(__file__).resolve().parents[1] / "artifacts/ml_v1/history.json"
        cls.report = json.loads(artifact.read_text(encoding="utf-8"))
        cls.stage3 = json.loads(history.reference("artifacts/stage3/evaluation.json"))
        cls.stage6 = json.loads(history.reference("artifacts/stage6/evaluation.json"))

    def test_all_original_classifiers_and_majority_match_frozen_metrics(self):
        report = self.report
        self.assertEqual(set(report["models"]), {"baseline", "dt_3", "rf_3", "dt_ext", "rf_ext"})
        self.assertEqual(report["prediction_rows_matched_per_stage"], 25195)
        self.assertEqual(report["counts"]["training"], self.stage3["training_counts"])
        self.assertEqual(report["counts"]["heldout"], self.stage3["heldout_counts"])
        for name, result in report["models"].items():
            with self.subTest(name=name):
                saved = self.stage6["heldout_results"][name]
                history.check_metrics(result["heldout"], saved, name)
                for part in ("training", "heldout"):
                    metrics = result[part]
                    (tn, fp), (fn, tp) = metrics["confusion_matrix"]
                    self.assertEqual(tn + fp, report["counts"][part]["Normal"])
                    self.assertEqual(tp + fn, report["counts"][part]["Suspicious"])
                    for field, score in history.from_counts(tn, fp, fn, tp).items():
                        self.assertEqual(metrics[field], score)
                    for field in ("roc_auc", "average_precision"):
                        self.assertTrue(0 <= metrics[field] <= 1)
                    self.assertTrue(-1 <= metrics["mcc"] <= 1)
                self.assertIsNone(result["training_seconds"])
                if name in history.MODELS:
                    self.assertEqual(result["bytes"], len(history.reference(history.MODELS[name])))
                    self.assertGreater(result["prediction_ms_median"], 0)
                errors = result["errors"]
                self.assertEqual(sum(errors["missed_by_attack_type"].values()), saved["false_negatives"])
                self.assertEqual(sum(errors["false_alarms_by_service"].values()), saved["false_positives"])
        tree = report["models"]["dt_3"]["heldout"]
        history.check_metrics(tree, self.stage3["model_results"], "dt_3")
        with self.assertRaisesRegex(ValueError, "differs from saved f1"):
            history.check_metrics({**tree, "f1": tree["f1"] + 1e-12}, tree, "dt_3")

    def test_archived_fold_sensitivity_and_class_shift(self):
        folds = self.report["training_folds"]
        winners, evidence = history.check_validation(folds, self.stage6)
        self.assertEqual(self.report["saved_depth16_rf_ext_sensitivity_by_leaf_size"], evidence)
        for name, record in winners.items():
            self.assertEqual(self.report["models"][name]["saved_validation"], record)
        self.assertGreater(evidence["1"]["equal_fold_f1"], evidence["10"]["equal_fold_f1"])
        self.assertLess(evidence["1"]["pooled"]["f1"], evidence["10"]["pooled"]["f1"])
        self.assertAlmostEqual(evidence["1"]["pooled"]["f1"], 0.73676, places=5)
        self.assertAlmostEqual(evidence["10"]["pooled"]["f1"], 0.91316, places=5)
        self.assertEqual(self.report["zero_triple"]["training_fold"], 4)
        self.assertEqual(self.report["zero_triple"]["Suspicious"], 45449)
        self.assertEqual(self.report["overlapping_triples"], 0)
        self.assertEqual(self.report["overlapping_float32_triples"], 0)
        for width, distinct, ambiguous, minimum in [
                ("3", 42355, 56949, 3317), ("9", 42913, 14825, 707), ("41", 125957, 14, 7)]:
            groups = self.report["groups"]["all"][width]
            self.assertEqual(groups["distinct_inputs"], distinct)
            self.assertEqual(groups["rows_in_mixed_groups"], ambiguous)
            self.assertEqual(groups["minimum_in_sample_errors"], minimum)
