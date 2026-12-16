"""Small, deterministic controls for model selection and evaluation boundaries."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from sklearn import metrics

import ml_evaluate
from ml_features import BASIC, COMPACT, FULL, RAW, SCHEMAS
from ml_freeze import code_hash, membership_check, select
from package_submission import REFERENCE_BYTES
from ml_metrics import assessment, at_threshold, meets, operating_points
from ml_train import fit_one, folds_for, plan


class ProtocolTests(unittest.TestCase):
    def test_features_exclude_every_answer_and_identifier(self):
        self.assertEqual([len(fields) for fields in SCHEMAS.values()], [3, 9, 16, 40])
        self.assertEqual(set(RAW) - set(FULL), {"num_outbound_cmds"})
        self.assertTrue(set(COMPACT) < set(FULL))
        for trial in plan():
            features = trial["features"]
            self.assertEqual(features, SCHEMAS[trial["schema"]])
            self.assertEqual(len(features), len(set(features)))
            self.assertFalse(set(features) & {"label", "attack_type", "difficulty", "row_number"})
            self.assertTrue(set(BASIC) <= set(features) <= set(RAW))

    def test_group_membership_even_when_labels_conflict(self):
        rows = [[i, i, i, label] for i in range(60) for label in ("Normal", "Suspicious")]
        train = pd.DataFrame(rows, columns=BASIC + ["label"])
        folds = folds_for(train)
        membership_check(train, folds)
        self.assertTrue(np.array_equal(folds, folds_for(train)))
        folds[0] = (folds[0] + 1) % 4
        with self.assertRaisesRegex(ValueError, "crosses"):
            membership_check(train, folds)

    def test_category_vocabulary_is_fit_on_the_given_fold(self):
        trial = next(t for t in plan() if t["schema"] == "nine")
        x = pd.DataFrame([[0, 20, 100, "tcp", "http", "SF", 0, 0, 0]]*16,
                         columns=trial["features"])
        x["label"] = ["Normal", "Suspicious"] * 8
        x.loc[15, "service"] = "ftp"
        model, _ = fit_one(x.iloc[:-1], trial)
        encoder = model.named_steps["encode"].named_transformers_["text"]
        self.assertEqual(list(encoder.categories_[1]), ["http"])
        self.assertEqual(model.predict_proba(x.iloc[[-1]][trial["features"]]).shape, (1, 2))

    def test_positive_class_and_metric_denominators(self):
        y = np.array([0, 0, 0, 1, 1, 1, 1])
        s = np.array([0., .1, .5, .49, .9, .7, 1.])
        got = assessment(y, s, .5)
        pred = s >= .5
        self.assertEqual([got[k] for k in ("tn", "fp", "fn", "tp")], [2, 1, 1, 3])
        self.assertAlmostEqual(got["fpr"], 1/3)
        self.assertAlmostEqual(got["fnr"], 1/4)
        for k, func in (("f1", metrics.f1_score), ("balanced_accuracy", metrics.balanced_accuracy_score),
                        ("mcc", metrics.matthews_corrcoef), ("precision", metrics.precision_score),
                        ("recall", metrics.recall_score), ("accuracy", metrics.accuracy_score)):
            self.assertAlmostEqual(got[k], func(y, pred))
        self.assertAlmostEqual(got["f2"], metrics.fbeta_score(y, pred, beta=2))
        self.assertEqual(at_threshold(y, s, 1)["tp"], 1)
        for bad in ([-1], [np.nan], [np.inf], [1.01], [], [[.5]]):
            with self.assertRaises(ValueError):
                at_threshold([True], bad, .5)

    def test_frozen_threshold_includes_ties_only_for_upgrade(self):
        lock = {"selected": {"compact": {"threshold": .2}}}
        s = np.array([.1, .2, .5, .9])
        self.assertEqual(ml_evaluate.decision(s, "dt_3", lock).tolist(), [False, False, False, True])
        self.assertEqual(ml_evaluate.decision(s, "ml_compact", lock).tolist(), [False, True, True, True])

    def test_feasibility_before_recall_and_recall_before_accuracy(self):
        y = np.array([0]*100 + [1]*100)
        s = np.array([.1]*97 + [.2]*2 + [.4] + [.3]*5 + [.9]*95)
        points = operating_points(y, s)
        self.assertTrue(meets(points["tuned"]))
        self.assertLessEqual(points["tuned"]["fpr"], .02)
        self.assertEqual(points["tuned"]["recall"], 1.)
        self.assertEqual(points["default"]["recall"], .95)
        def record(schema, values):
            return {"spec": {"schema": schema, "algorithm": "Random Forest"}, "tuned": values}
        choices = {"a": record("compact", points["default"]),
                   "b": record("full", points["tuned"]),
                   "c": record("compact", {**points["tuned"], "fpr": .03})}
        self.assertEqual(select(choices), ({"compact": "a", "full": "b"}, "ml_full"))

    def test_lock_and_existing_scores_fail_before_any_inference(self):
        with tempfile.TemporaryDirectory() as tmp, patch("ml_evaluate.load_cohort") as load:
            root = Path(tmp)
            (root / "freeze.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "digest"):
                ml_evaluate.run(root, "wrong")
            (root / "scores.npz").write_bytes(b"preserve")
            with patch("ml_evaluate.check_lock", return_value={}):
                with self.assertRaisesRegex(ValueError, "Scores exist"):
                    ml_evaluate.run(root, "unused")
            self.assertEqual((root / "scores.npz").read_bytes(), b"preserve")
            load.assert_not_called()

    def test_code_hash_normalizes_mixed_crlf_but_detects_edits(self):
        with tempfile.TemporaryDirectory() as tmp, patch("ml_freeze.ROOT", Path(tmp)):
            source = Path(tmp) / "code.py"
            expected = hashlib.sha256(b"x = 1\ny = 2\n").hexdigest()
            for ending in (b"\r\n", b"\n"):
                source.write_bytes(b"x = 1" + ending + b"y = 2\n")
                self.assertEqual(code_hash(source.name), expected)
            source.write_bytes(b"x = 3\r\ny = 2\n")
            self.assertNotEqual(code_hash(source.name), expected)

    def test_pre_evaluation_lock_rejects_drift_before_loading(self):
        digest = REFERENCE_BYTES["artifacts/ml_v1/freeze.json"]
        ml_evaluate.check_sources(ml_evaluate.STUDY, digest)
        with patch("ml_evaluate.load_cohort") as load:
            for target in ("ml_evaluate.py", "predict_csv.py", "model_catalog.py"):
                with self.subTest(target=target), patch(
                    "ml_evaluate.code_hash", side_effect=lambda n: "changed" if n == target else code_hash(n)
                ):
                    with self.assertRaisesRegex(ValueError, target):
                        ml_evaluate.run(ml_evaluate.STUDY, digest, dry_run=True)
            load.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ml_evaluate.SOURCE_LOCK).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "lock changed"):
                ml_evaluate.check_sources(Path(tmp), digest)

