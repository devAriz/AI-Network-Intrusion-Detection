r"""Stage 1: check that a network-traffic CSV file has the columns we need.

How to run (from the project folder, in PowerShell):
    python check_csv.py data\practice_traffic.csv

This script uses only Python's standard library (no installs needed).
"""

import csv
import sys

# The column names every traffic CSV must have.
REQUIRED_HEADERS = ["duration_seconds", "bytes_sent", "bytes_received", "label"]

# How many data rows to show in the preview.
PREVIEW_ROWS = 3


def main():
    # sys.argv is the list of words typed on the command line.
    # sys.argv[0] is the script name; sys.argv[1] should be the CSV path.
    if len(sys.argv) != 2:
        print("Usage: python check_csv.py <path-to-csv-file>")
        print(r"Example: python check_csv.py data\practice_traffic.csv")
        sys.exit(2)

    csv_path = sys.argv[1]

    try:
        with open(csv_path, newline="", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)

            # reader.fieldnames holds the header row (or None if the file is empty).
            headers = reader.fieldnames or []
            headers = [name.strip() for name in headers]

            # Give the trimmed names back to the reader, so each row's keys match
            # the names we validate (" bytes_sent " becomes "bytes_sent").
            reader.fieldnames = headers

            # Find any required header that is not in the file.
            missing = [name for name in REQUIRED_HEADERS if name not in headers]
            if missing:
                for name in missing:
                    print(f"ERROR: Required column '{name}' is missing from {csv_path}")
                print("Columns found: " + (", ".join(headers) if headers else "(none)"))
                sys.exit(1)

            print(f"OK: All required columns found in {csv_path}")
            print("Columns: " + ", ".join(headers))
            print()
            print(f"Preview (first {PREVIEW_ROWS} rows):")

            row_count = 0
            for row in reader:
                row_count += 1
                if row_count <= PREVIEW_ROWS:
                    values = [(row.get(name) or "").strip() for name in REQUIRED_HEADERS]
                    print("  " + " | ".join(values))

            print()
            print(f"Number of data rows: {row_count}")

    except FileNotFoundError:
        print(f"ERROR: Could not find the file '{csv_path}'. Check the path and spelling.")
        sys.exit(1)
    except PermissionError:
        print(f"ERROR: Permission denied when opening '{csv_path}'. Is it open in another program?")
        sys.exit(1)
    except UnicodeDecodeError:
        print(f"ERROR: '{csv_path}' is not a readable UTF-8 text file. Is it really a CSV?")
        sys.exit(1)
    except IsADirectoryError:
        print(f"ERROR: '{csv_path}' is a folder, not a file.")
        sys.exit(1)


if __name__ == "__main__":
    main()
