"""Shared file checks for the offline data and training scripts. Standard library only."""

import csv
import os
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path


def checked_rows(path, columns):
    """Read a prepared CSV, rejecting ambiguous headers and incomplete records."""
    with open(path, newline="", encoding="utf-8-sig") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if sorted(header) != sorted(columns):
            raise ValueError(f"{path}: expected each of these columns exactly once: {', '.join(columns)}.")
        count = 0
        for count, row in enumerate(reader, start=1):
            if len(row) != len(header):
                raise ValueError(f"{path}: data row {count} has {len(row)} fields, expected {len(header)}.")
            yield count, dict(zip(header, row))
        if not count:
            raise ValueError(f"{path}: the file has a header but no data rows.")


@contextmanager
def staged_outputs(folder, names, inputs):
    """Build files together, then replace the old files only after every write succeeds."""
    folder = Path(folder)
    paths = [folder / name for name in names]
    for path in paths:
        if path.exists() and not path.is_file():
            raise ValueError(f"Output '{path}' must be a file.")
        for source in inputs:
            if path.resolve() == Path(source).resolve() or (path.exists() and path.samefile(source)):
                raise ValueError(f"Output '{path}' is the same file as input '{source}'. Choose another path.")

    folder.mkdir(parents=True, exist_ok=True)
    # Keep temporary files on the same drive so each replacement is atomic.
    with tempfile.TemporaryDirectory(prefix=".staging-", dir=folder) as temporary:
        stage = Path(temporary)
        yield stage
        backups = stage / "previous"
        if len(paths) > 1:
            backups.mkdir()
        for path in paths:
            if not (stage / path.name).is_file():
                raise ValueError(f"Missing staged output '{path.name}'.")
            if len(paths) > 1 and path.exists():
                shutil.copy2(path, backups / path.name)
        # A lock on a later file (e.g. an open CSV) must not leave a mixed model set.
        replaced = []
        try:
            for path in paths:
                os.replace(stage / path.name, path)
                replaced.append(path)
        except OSError:
            for path in reversed(replaced):
                backup = backups / path.name
                if backup.exists():
                    os.replace(backup, path)
                else:
                    path.unlink()
            raise


@contextmanager
def staged_csv(output, inputs):
    path = Path(output)
    with staged_outputs(path.parent, [path.name], inputs) as stage:
        with open(stage / path.name, "w", newline="", encoding="utf-8") as destination:
            yield csv.writer(destination)
