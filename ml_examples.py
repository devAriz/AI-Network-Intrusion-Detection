"""Rebuild or check label-free classroom CSVs without loading a classifier.

The default samples only the training partition. Select historical explicitly
after evaluation to reproduce the 400 records used in the original dashboard.
See documentation/FEATURE_GUIDE.md for commands and the input definitions.
"""

import argparse
import csv
from decimal import Decimal
from pathlib import Path
import random
import re
import sys

import ml_features as mf
from ml_reference import EXAMPLE, SAMPLE, SIZE


def sample_records(source):
    """Use the same sorted positions as make_demo_data.py, without its predictions."""
    if source not in ("training", "historical"):
        raise ValueError("Choose training or historical.")
    training, historical = mf.partitions()
    population = training if source == "training" else historical
    # Original row numbers are one-based and survive the grouped split.
    if not population.index.is_unique or not population.index.is_monotonic_increasing:
        raise ValueError("Expected unique source row numbers in their original order.")
    positions = sorted(random.Random(42).sample(range(len(population)), SIZE))
    selected = population.iloc[positions][mf.FULL]
    for field in mf.CATEGORIES:
        if not selected[field].isin(training[field].unique()).all():
            raise ValueError(f"Sample contains a {field} code absent from training.")
    return [
        [f"nslkdd-{number}", *map(str, values)]
        for number, *values in selected.itertuples(name=None)
    ]


def project(records, fields, id_column):
    """Keep only the requested observations, in their model's input order."""
    columns = [mf.FULL.index(name) + 1 for name in fields]
    table = [[id_column, *fields]]
    for row in records:
        table.append([row[0], *(row[index] for index in columns)])
    return table


def verify_file(path, expected):
    """Match IDs, row order and values. Allow 0.50 and 0.5 to mean the same rate."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if header != expected[0]:
            raise ValueError(f"{path} has a missing, extra or out-of-order column.")
        for number, wanted in enumerate(expected[1:], start=1):
            row = next(reader, None)
            if row is None or len(row) != len(header):
                raise ValueError(f"{path} has a missing or incomplete data row {number}.")
            for name, actual, value in zip(header, row, wanted, strict=True):
                if actual == value:
                    continue
                if (mf.KINDS.get(name) in ("rate", "duration")
                        and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", actual)
                        and Decimal(actual) == Decimal(value)):
                    continue
                raise ValueError(f"{path} differs at data row {number}, column '{name}'.")
        if next(reader, None) is not None:
            raise ValueError(f"{path} has extra rows.")


def examples(source, templates):
    records = sample_records(source)
    if source == "historical":
        # A disagreement here means the two demos would describe different rows.
        verify_file(SAMPLE, project(records, mf.NINE, "record_id"))
    files = {EXAMPLE.name: project(records, mf.FULL, "record_id")}
    if templates:
        for fields in (mf.COMPACT, mf.FULL):
            name = f"nids_template_{len(fields)}_columns.csv"
            files[name] = project(records[:1], fields, "connection_id")
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", metavar="DIR", type=Path,
                        help="create a new scratch folder, write CSVs and check them")
    action.add_argument("--verify", metavar="DIR", type=Path,
                        help="check an existing folder without writing any files")
    parser.add_argument("--source", choices=["training", "historical"], default="training",
                        help="use training rows (default) or the original held-out sample")
    parser.add_argument("--templates", action="store_true",
                        help="also include the one-row 16- and 40-input CSV templates")
    args = parser.parse_args(argv)
    folder = args.write or args.verify
    try:
        if args.write and folder.exists():
            raise ValueError(f"{folder} already exists. Choose a new scratch folder.")
        files = examples(args.source, args.templates)
        if args.write:
            folder.mkdir(parents=True, exist_ok=False)
            for name, rows in files.items():
                ending = "\n" if name == EXAMPLE.name else "\r\n"
                with (folder / name).open("x", encoding="utf-8", newline="") as stream:
                    csv.writer(stream, lineterminator=ending).writerows(rows)
        for name, rows in files.items():
            verify_file(folder / name, rows)
            count = len(rows) - 1
            noun = "record" if count == 1 else "records"
            print(f"Verified {folder / name} ({count} {args.source} {noun}).")
    except (OSError, ValueError, csv.Error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
