"""Exercise submission packaging with a tiny, disposable project."""

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import package_submission as package


class PackagingTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder).resolve()
        self.output = self.root / "submission" / "first.zip"
        self.source = self.root / "README.md"
        self.source.write_bytes(b"Classroom example\n")
        self.example = self.root / "data" / "example.csv"
        self.example.parent.mkdir()
        self.example.write_bytes(b"a,b\r\n1,2\r\n")
        self.enterContext(patch.multiple(
            package,
            ROOT=self.root,
            SOURCE_FILES={"": "README.md"},
            REFERENCE_TEXT={"data/example.csv": hashlib.sha256(b"a,b\n1,2\n").hexdigest()},
            REFERENCE_BYTES={},
        ))

    def test_reproducible_zip_includes_only_named_files_and_exact_byte_hashes(self):
        for name in (".env", "data/upload.csv", ".streamlit/secrets.toml", "other.py"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"private")
        package.build_archive(self.output)
        self.assertEqual(package.verify_archive(self.output), 2)
        second = self.root / "second.zip"
        package.build_archive(second)
        package.build_archive(self.output)
        self.assertEqual(self.output.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(archive.namelist(), [
                "NIDS/README.md", "NIDS/data/example.csv", "NIDS/SHA256SUMS.txt",
            ])
            self.assertIsNone(archive.testzip())
            expected = (
                f"{hashlib.sha256(self.source.read_bytes()).hexdigest()}  README.md\n"
                f"{hashlib.sha256(self.example.read_bytes()).hexdigest()}  data/example.csv\n"
            )
            self.assertEqual(archive.read("NIDS/SHA256SUMS.txt").decode(), expected)

    def test_offline_build_uses_content_and_rejects_missing_or_stale_files(self):
        import serve_dashboard
        base = self.root / "frontend"
        inputs = ["index.html", "package.json", "package-lock.json", "vite.config.js", "src/app.js"]
        outputs = ["dist/index.html", "dist/favicon.svg", "dist/assets/app.js"]
        for name in inputs + outputs:
            path = base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"example")
        (base / "dist/index.html").write_bytes(b'<script src="/assets/app.js"></script>')

        def hashes(names):
            return {name: hashlib.sha256((base / name).read_bytes()).hexdigest() for name in names}

        record = dict(inputs=hashes(inputs), outputs=hashes(outputs))
        self.enterContext(patch.object(package, "SOURCE_FILES", {"frontend/": " ".join(inputs)}))
        with self.assertRaisesRegex(ValueError, "frontend/dist"):
            package.build_archive(self.output)
        (base / "dist/build.json").write_text(json.dumps(record))
        (base / "dist/private.txt").write_bytes(b"private")
        os.utime(base / "dist/index.html", (1000000000, 1000000000))
        self.assertFalse(serve_dashboard.frontend_is_stale())
        package.build_archive(self.output)
        with zipfile.ZipFile(self.output) as archive:
            self.assertIn("NIDS/frontend/dist/assets/app.js", archive.namelist())
            self.assertNotIn("NIDS/frontend/dist/private.txt", archive.namelist())
        for name in ("src/app.js", "dist/assets/app.js"):
            path = base / name
            for content in (b"modified", None):
                with self.subTest(name=name, content=content):
                    if content is None:
                        path.unlink()
                    else:
                        path.write_bytes(content)
                    self.assertTrue(serve_dashboard.frontend_is_stale())
                    with self.assertRaisesRegex(ValueError, "frontend/dist"):
                        package.build_archive(self.root / "bad.zip")
                    path.write_bytes(b"example")

    def test_unrelated_output_is_preserved(self):
        self.output.parent.mkdir()
        self.output.write_bytes(b"another submission")
        with self.assertRaisesRegex(ValueError, "new --output"):
            package.build_archive(self.output)
        self.assertEqual(self.output.read_bytes(), b"another submission")

    def test_missing_or_changed_input_never_produces_an_archive(self):
        with patch.object(package, "REFERENCE_BYTES", {"model.joblib": hashlib.sha256(b"x").hexdigest()}):
            (self.root / "model.joblib").write_bytes(b"wrong model")
            with self.assertRaisesRegex(ValueError, "Changed reference file: model.joblib"):
                package.build_archive(self.output)
            self.assertFalse(self.output.exists())
        self.example.write_bytes(b"private replacement")
        with self.assertRaisesRegex(ValueError, "Changed reference"):
            package.build_archive(self.output)
        self.assertFalse(self.output.exists())
        self.example.unlink()
        with self.assertRaisesRegex(ValueError, "missing or redirected"):
            package.build_archive(self.output)
        self.assertFalse(self.output.exists())

    def test_unsafe_or_duplicate_paths_are_rejected(self):
        for name in ("../outside", "C:/outside", "/outside", "readme.md", "sha256sums.txt"):
            with self.subTest(name=name), patch.object(
                    package, "SOURCE_FILES", {"": f"README.md {name}"}):
                with self.assertRaisesRegex(ValueError, "Duplicate or unsafe"):
                    package.build_archive(self.output)
                self.assertFalse(self.output.exists())

    def test_verification_rejects_additional_entries_and_links(self):
        package.build_archive(self.output)
        with zipfile.ZipFile(self.output, "a") as archive:
            archive.writestr("NIDS/secret.txt", b"extra")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            package.verify_archive(self.output)
        with zipfile.ZipFile(self.output, "w") as archive:
            link = zipfile.ZipInfo("NIDS/README.md")
            link.create_system = 3
            link.external_attr = 0o120777 << 16
            archive.writestr(link, b"outside")
            archive.writestr("NIDS/data/example.csv", self.example.read_bytes())
            archive.writestr("NIDS/SHA256SUMS.txt", b"")
        with self.assertRaisesRegex(ValueError, "Unsafe archive entry"):
            package.verify_archive(self.output)

    def test_verification_checks_bytes_and_manifest(self):
        package.build_archive(self.output)
        with zipfile.ZipFile(self.output) as archive:
            entries = {name: archive.read(name) for name in archive.namelist()}
        for name in ("NIDS/README.md", "NIDS/SHA256SUMS.txt"):
            with self.subTest(name=name):
                with zipfile.ZipFile(self.output, "w") as archive:
                    for key, data in entries.items():
                        # Keep size and CRC valid so verification must compare the contents.
                        archive.writestr(key, b"!" * len(data) if key == name else data)
                with self.assertRaisesRegex(ValueError, "differs from|Incorrect"):
                    package.verify_archive(self.output)


class RepositoryCoverageTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.run(["git", *args], cwd=package.ROOT, capture_output=True,
                              text=True, check=True).stdout

    def test_every_project_file_is_packaged_or_deliberately_left_out(self):
        # A new source file must be reviewed and added to SOURCE_FILES (or to
        # DEVELOPMENT_ONLY), so it can't silently go missing from the submission ZIP.
        try:
            top = Path(self.git("rev-parse", "--show-toplevel").strip()).resolve()
        except (OSError, subprocess.CalledProcessError):
            top = None
        if top != package.ROOT:
            self.skipTest("needs the project's Git repository (the extracted ZIP has none)")
        # Tracked files only, so a stray untracked file (notes, a saved output) can't fail
        # the run. -z splits on NUL and stops Git quoting non-ASCII names.
        listed = self.git("ls-files", "-z", "--cached")
        in_repository = {name for name in listed.split("\0") if name}
        packaged = set(package.submission_files())
        self.assertEqual(sorted(in_repository - packaged - package.DEVELOPMENT_ONLY), [],
                         "These tracked files are not packaged: add each one to the packaged "
                         "list in package_submission.py, or to DEVELOPMENT_ONLY.")
        self.assertEqual(sorted(package.DEVELOPMENT_ONLY & packaged), [])
        self.assertEqual(sorted(package.DEVELOPMENT_ONLY - in_repository), [])


class ReferenceFileTests(unittest.TestCase):
    def test_replaced_upgrade_bundles_and_training_example_block_packaging(self):
        for name in ("artifacts/ml_v1/compact.joblib", "artifacts/ml_v1/full.joblib",
                     "data/example_ml_training.csv"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                original = (package.ROOT / name).read_bytes()
                root = Path(folder).resolve()
                copy = root / name
                copy.parent.mkdir(parents=True)
                copy.write_bytes(original)
                output = root / "submission.zip"
                with patch.object(package, "ROOT", root), \
                        patch.object(package, "submission_files", return_value=[name]):
                    self.assertEqual(package.source_bytes(name), original)
                    copy.write_bytes(original + b"changed")
                    with self.assertRaisesRegex(ValueError, "Changed reference file"):
                        package.build_archive(output)
                    self.assertFalse(output.exists())

    def test_reference_files_in_this_folder_still_match(self):
        # A deliberate change to one of these files must also update its hash in
        # package_submission.py, or the ZIP can't be built. That once happened unnoticed,
        # because the tests above use a small temporary project. Files that a Git clone
        # doesn't have (the large data) are skipped.
        checked = 0
        for name, expected in {**package.REFERENCE_TEXT, **package.REFERENCE_BYTES}.items():
            path = package.ROOT / name
            if not path.exists():
                continue
            data = path.read_bytes()
            if name in package.REFERENCE_TEXT:
                data = data.replace(b"\r\n", b"\n")
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected,
                                 f"{name} changed: if that was intended, update its hash in "
                                 "package_submission.py")
            checked += 1
        self.assertGreater(checked, 0)
