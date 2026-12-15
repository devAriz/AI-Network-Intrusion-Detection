"""CSV validation, failed-write protection and the Stage 4 acceptance checks."""

import csv
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import predict_csv as prediction

ROOT = Path(__file__).resolve().parents[1]
HEADER = "duration_seconds,bytes_sent,bytes_received\n"


class ValidationTests(unittest.TestCase):
    def test_reordered_columns_and_extra_fields(self):
        text = ('note, bytes_sent ,duration_seconds,bytes_received,note\r\n'
                '"a,b",0007, .25 ,0,"extra\r\nline"\r\n\r\n'
                '"a,b",0007, .25 ,0,"extra\r\nline"')
        header, rows, values = prediction.read_rows(io.StringIO(text, newline=""))
        self.assertEqual(header, ["note", " bytes_sent ", "duration_seconds", "bytes_received", "note"])
        self.assertEqual(rows, [["a,b", "0007", " .25 ", "0", "extra\r\nline"]] * 2)
        self.assertEqual(values, [[0.25, 7.0, 0.0]] * 2)

    def test_invalid_csvs(self):
        cases = [
            ("", "empty"),
            (HEADER, "no data rows"),
            ("duration_seconds,bytes_received\n0,1\n", "required column 'bytes_sent'"),
            (HEADER.strip() + ", bytes_sent \n", "appears 2 times"),
            (HEADER.strip() + ", Prediction \n", "already has a 'prediction'"),
            (HEADER + "1,2\n", "data row 1 has 2 fields"),
            (HEADER + "1,2,3,4\n", "data row 1 has 4 fields"),
            (HEADER + '0,1,"unclosed', "not valid CSV"),
            (HEADER + "1,2,3\n\n0,-20,1\n", "data row 2, column 'bytes_sent'"),
            (HEADER + "0,1,\x00\n", "data row 1"),
            ("\x00" + HEADER, "null character"),
        ]
        for text, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(prediction.InputError, message):
                prediction.read_rows(io.StringIO(text))

    def test_encoding_errors_and_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "traffic.csv"
            with self.assertRaisesRegex(prediction.InputError, "could not read"):
                prediction.read_input(path)
            data = (HEADER + "0,0,0\n").encode("utf-8-sig")
            path.write_bytes(data)
            self.assertEqual(prediction.read_input(path)[2], [[0.0, 0.0, 0.0]])
            self.assertEqual(prediction.decode_upload(data), HEADER + "0,0,0\n")
            path.write_bytes(b"\xff")
            for reader, source in [(prediction.read_input, path), (prediction.decode_upload, b"\xff")]:
                with self.assertRaisesRegex(prediction.InputError, "not valid UTF-8"):
                    reader(source)

    def test_numbers_and_categories(self):
        for field, bad in [
            ("duration_seconds", ["", ".", "-0", "+1", "1e3", "nan", "inf", "9" * 50]),
            ("bytes_sent", ["-3", ".5", "3.0", "1,000", " "]),
            ("land", ["2", "-1", "1.0"]),
            ("wrong_fragment", ["3.5"]),
            ("urgent", ["-3"]),
            ("service", ["bad"]),
        ]:
            for value in bad:
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(prediction.InputError, f"data row 9, column '{field}'"):
                        prediction.parse_value(value, field, 9, {"service": ["http"]})
        self.assertEqual(prediction.parse_value(" http ", "service", 1, {"service": ["http"]}), "http")
        self.assertEqual(prediction.parse_value("1", "land", 1), 1)

    def test_bad_model_metadata(self):
        estimator = SimpleNamespace(n_features_in_=3, classes_=prediction.LABELS, predict=list,
                                    feature_names_in_=prediction.FEATURES)
        bundle = {"format": prediction.BUNDLE_FORMAT, "estimator": estimator,
                  "features": prediction.FEATURES, "categories": {}}
        self.assertTrue(prediction.validate_model(bundle, "test").is_bundle)
        for change in [
            {"format": "other"}, {"estimator": None}, {"features": None}, {"features": []},
            {"features": [[]]}, {"features": ["unknown"]}, {"features": ["bytes_sent"] * 3},
            {"features": prediction.FEATURES[::-1]}, {"features": ["duration_seconds"]},
            {"categories": []}, {"features": ["service"]},
            {"features": ["service"], "categories": {"service": "http"}},
            {"features": ["service"], "categories": {"service": ["http", "http"]}},
            {"features": ["service"], "categories": {"service": [""]}},
        ]:
            with self.subTest(change=change), self.assertRaises(prediction.ModelError):
                prediction.validate_model({**bundle, **change}, "test")
        estimator.classes_ = ["No", "Yes"]
        with self.assertRaisesRegex(prediction.ModelError, "predict exactly"):
            prediction.validate_model(estimator, "test")
        with self.assertRaisesRegex(prediction.ModelError, "could not find the model"):
            prediction.load_model(ROOT / "artifacts/missing-model.joblib")

    def test_failure_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.csv"
            output = Path(folder) / "result.csv"
            output.write_bytes(b"earlier result")
            source.write_text(HEADER + "0,1,2\n", encoding="utf-8")
            for result in [[], ["Normal", "Normal"], ["Unknown"], None]:
                model = prediction.LoadedModel(None, prediction.FEATURES)
                with self.subTest(result=result), patch.object(model, "predict", return_value=result):
                    with patch.object(prediction, "load_model", return_value=model):
                        with patch.object(sys, "argv", ["predict_csv.py", str(source), str(output)]):
                            stream = io.StringIO()
                            with redirect_stdout(stream), self.assertRaises(SystemExit) as caught:
                                prediction.main()
                            self.assertEqual(caught.exception.code, 1)
                            self.assertIn("No predictions were written.", stream.getvalue())
                            self.assertEqual(output.read_bytes(), b"earlier result")
            with patch.object(prediction.os, "replace", side_effect=PermissionError("file locked")):
                with self.assertRaises(PermissionError):
                    prediction.write_output(output, ["id"], [["1"]], ["Normal"])
            self.assertEqual(output.read_bytes(), b"earlier result")
            self.assertEqual(list(Path(folder).glob(".predict_*.tmp")), [])


class Stage4AcceptanceTests(unittest.TestCase):
    """Run the real CLI in a temporary folder and compare with the saved project results."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "input.csv"
        self.output = Path(folder.name) / "result.csv"

    def cli(self, *args, expected=0):
        result = subprocess.run([sys.executable, "predict_csv.py", *args], cwd=ROOT,
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_classroom_demo(self):
        source = ROOT / "data/example_unlabeled.csv"
        message = self.cli(source, self.output)
        with source.open(newline="", encoding="utf-8") as f:
            original = list(csv.reader(f))
        with self.output.open(newline="", encoding="utf-8") as f:
            saved = list(csv.reader(f))
        self.assertEqual([row[:-1] for row in saved], original)
        self.assertEqual(saved[0][-1], "prediction")
        self.assertEqual(saved[2][1:], saved[6][1:])
        self.assertEqual(saved[1][2], "0.5")
        self.assertEqual(saved[2][2], "0")
        self.assertEqual(len(saved), 8)
        self.assertIn("Records: 7", message)
        for label, count in [("Normal", 3), ("Suspicious", 4)]:
            self.assertEqual(sum(row[-1] == label for row in saved[1:]), count)
            self.assertIn(f"{label}: {count}", message)

    def test_reordered_heldout_set(self):
        truth = []
        with (ROOT / "artifacts/stage3/heldout_predictions.csv").open(newline="", encoding="utf-8") as f:
            with self.source.open("w", newline="", encoding="utf-8") as out:
                writer = csv.writer(out)
                writer.writerow(["bytes_received", " bytes_sent ", "duration_seconds"])
                for row in csv.DictReader(f):
                    writer.writerow([row["bytes_received"], row["bytes_sent"], row["duration_seconds"]])
                    truth.append(row["model_prediction"])
        self.cli(self.source, self.output)
        with self.output.open(newline="", encoding="utf-8") as f:
            predicted = [row["prediction"] for row in csv.DictReader(f)]
        self.assertEqual(len(predicted), 25195)
        self.assertEqual(predicted, truth)
        self.assertEqual(predicted.count("Normal"), 24388)
        self.assertEqual(predicted.count("Suspicious"), 807)

    def test_cli_errors_and_output_protection(self):
        for text, message in [("duration_seconds,bytes_sent\n1,2\n", "required column 'bytes_received'"),
                              (HEADER + "1,2,3\n0,abc,4\n", "data row 2, column 'bytes_sent'")]:
            self.source.write_text(text, encoding="utf-8")
            self.output.write_bytes(b"earlier result")
            self.assertIn(message, self.cli(self.source, self.output, expected=1))
            self.assertEqual(self.output.read_bytes(), b"earlier result")
        before = self.source.read_bytes()
        self.assertIn("same file as the input", self.cli(self.source, self.source, expected=1))
        self.assertEqual(self.source.read_bytes(), before)
        model = self.output.with_suffix(".joblib")
        model.write_bytes(b"untouched")
        self.assertIn("model file", self.cli(self.source, model, "--model", model, expected=1))
        self.assertEqual(model.read_bytes(), b"untouched")
        self.assertEqual(list(self.output.parent.glob(".predict_*.tmp")), [])

    def test_stage3_verifier(self):
        result = subprocess.run([sys.executable, "verify_stage3.py", "data/prepared/nsl_kdd_train.csv",
                                 "artifacts/stage3"], cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("22 of 22 checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
