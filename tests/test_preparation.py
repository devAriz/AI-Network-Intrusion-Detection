"""Offline preparation and output safety. Run with Python's built-in unittest."""

import csv
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import prepare_data
import prepare_extended
from pipeline_files import checked_rows, staged_outputs


def raw_record(label, sent="491"):
    fields = ["0"] * 43
    fields[1:6] = ["tcp", "http", "SF", sent, "100"]
    fields[41] = label
    return fields


class PreparationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.raw = self.root / "raw.txt"
        self.basic = self.root / "prepared" / "basic.csv"
        self.extended = self.root / "extended.csv"
        self.normal = raw_record("normal")
        self.attack = raw_record("neptune", "0")
        self.write_raw(self.normal, self.attack)

    def write_raw(self, *records):
        with self.raw.open("w", newline="", encoding="utf-8") as stream:
            csv.writer(stream).writerows(records)

    def run_script(self, module, *paths):
        output = io.StringIO()
        with patch.object(sys, "argv", [module.__file__, *map(str, paths)]), redirect_stdout(output):
            module.main()
        return output.getvalue()

    def prepare(self):
        return self.run_script(prepare_data, self.raw, self.basic)

    def extend(self):
        return self.run_script(prepare_extended, self.raw, self.basic, self.extended)

    def test_prepare_and_extend(self):
        self.assertIn("Records written:           2", self.prepare())
        self.assertIn("all 2 rows match", self.extend())
        records = list(checked_rows(self.extended, prepare_extended.OUTPUT_HEADERS))
        self.assertEqual([r["label"] for _, r in records], ["Normal", "Suspicious"])
        self.assertEqual(records[1][1]["attack_type"], "neptune")
        self.assertEqual(records[1][1]["bytes_sent"], "0")
        self.assertEqual(records[0][1]["service"], "http")

    def test_exclusion_reasons_and_exact_integers(self):
        self.write_raw(raw_record("normal", "9007199254740993"), self.attack, ["short"],
                       raw_record("unknown"), raw_record("normal", ""), raw_record("normal", "-1"))
        output = self.prepare()
        self.assertIn("2 written + 4 excluded = 6 considered", output)
        for reason in ("wrong number of fields", "unknown label", "missing measurement", "invalid measurement"):
            self.assertIn(f"{reason}: 1", output)
        self.assertIn("9007199254740993", self.basic.read_text())

    def test_no_overwrite_of_inputs_or_hard_links(self):
        self.prepare()
        initial = (self.raw.read_bytes(), self.basic.read_bytes())
        with self.assertRaisesRegex(ValueError, "same file"):
            self.run_script(prepare_data, self.raw, self.root / "." / "raw.txt")
        for output in (self.raw, self.basic):
            with self.assertRaisesRegex(ValueError, "same file"):
                self.run_script(prepare_extended, self.raw, self.basic, output)
        self.assertEqual(initial, (self.raw.read_bytes(), self.basic.read_bytes()))
        alias = self.root / "alias"
        try:
            os.link(self.raw, alias)
        except OSError:
            return  # File systems without hard links still ran all the other path checks.
        with self.assertRaisesRegex(ValueError, "same file"):
            self.run_script(prepare_data, self.raw, alias)

    def test_rejected_basic_data_preserves_previous_output(self):
        self.prepare()
        previous = self.basic.read_bytes()
        self.write_raw(self.normal)
        with self.assertRaisesRegex(ValueError, "missing one"):
            self.prepare()
        self.raw.write_bytes(b'"unclosed')
        with self.assertRaises(csv.Error):
            self.prepare()
        self.raw.write_bytes(b"\xff")
        with self.assertRaises(UnicodeDecodeError):
            self.prepare()
        self.assertEqual(self.basic.read_bytes(), previous)
        self.assertEqual(list(self.basic.parent.iterdir()), [self.basic])

    def test_rejected_extended_data_preserves_previous_output(self):
        self.prepare()
        self.extend()
        previous = self.extended.read_bytes()
        for field, value in ((1, "other"), (2, ""), (3, "bad flag"), (4, "99"),
                             (6, "2"), (7, "-1"), (8, "1.5"), (41, "unknown")):
            with self.subTest(field=field):
                bad = self.attack.copy()
                bad[field] = value
                self.write_raw(self.normal, bad)
                with self.assertRaisesRegex(ValueError, "raw line 2"):
                    self.extend()
                self.assertEqual(self.extended.read_bytes(), previous)
        self.write_raw(self.normal)
        with self.assertRaisesRegex(ValueError, "more records"):
            self.extend()
        self.assertEqual(self.extended.read_bytes(), previous)

    def test_bad_headers_missing_fields_and_unexpected_extra_rows(self):
        self.prepare()
        lines = self.basic.read_text().splitlines()
        for contents in (lines[0].replace("label", "bytes_sent"), lines[0], lines[0] + "\n1,2,3",
                         "\n".join(lines[:2])):
            with self.subTest(contents=contents):
                self.basic.write_text(contents)
                with self.assertRaises(ValueError):
                    self.extend()
                self.assertFalse(self.extended.exists())

    def test_missing_file_cli_returns_clean_error(self):
        run = subprocess.run([sys.executable, "-B", prepare_extended.__file__,
                              self.raw, self.basic, self.extended], capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERROR:", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertFalse(self.extended.exists())

    def test_failed_multifile_write_restores_old_set(self):
        names = ["new.csv", "model", "evaluation"]
        for name in names[1:]:
            (self.root / name).write_text("previous")
        replace = os.replace

        def locked_last_file(source, destination):
            if destination.name == "evaluation":
                raise PermissionError("file locked")
            replace(source, destination)

        with self.assertRaises(PermissionError), patch("pipeline_files.os.replace", locked_last_file):
            with staged_outputs(self.root, names, [self.raw]) as stage:
                for name in names:
                    (stage / name).write_text("new")
        self.assertFalse((self.root / "new.csv").exists())
        for name in names[1:]:
            self.assertEqual((self.root / name).read_text(), "previous")
        self.assertFalse(list(self.root.glob(".staging-*")))


if __name__ == "__main__":
    unittest.main()
