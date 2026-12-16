r"""Stage 2: turn the raw NSL-KDD file into our 4-column CSV.

How to run (from the project folder, in PowerShell):
    python prepare_data.py data\raw\KDDTrain+.txt data\prepared\nsl_kdd_train.csv

Input:  KDDTrain+.txt from NSL-KDD (no header row, 43 comma-separated fields).
Output: duration_seconds,bytes_sent,bytes_received,label

Uses only Python's standard library.
"""

import csv
import os
import sys
from collections import Counter

from pipeline_files import staged_csv

# Positions (counting from 0) of the fields we need in each raw NSL-KDD row.
# Field names and meanings come from the KDD Cup 1999 task description.
DURATION = 0    # "duration": length (number of seconds) of the connection
SRC_BYTES = 4   # "src_bytes": data bytes from source (the side that started) to destination
DST_BYTES = 5   # "dst_bytes": data bytes from destination back to source
LABEL = 41      # "normal" or the name of one attack type
EXPECTED_FIELDS = 43  # 41 features + label + difficulty level

# Labels documented in kddcup.names. "normal" is benign; all others are attacks.
NORMAL_LABEL = "normal"
ATTACK_LABELS = {
    "back", "buffer_overflow", "ftp_write", "guess_passwd", "imap", "ipsweep",
    "land", "loadmodule", "multihop", "neptune", "nmap", "perl", "phf", "pod",
    "portsweep", "rootkit", "satan", "smurf", "spy", "teardrop",
    "warezclient", "warezmaster",
}

OUTPUT_HEADERS = ["duration_seconds", "bytes_sent", "bytes_received", "label"]


ASCII_DIGITS = set("0123456789")


def parse_measurement(text):
    """Return a non-negative whole number, or raise ValueError.

    The text must be plain digits 0-9 only, such as "0", "491" or "9007199254740993".
    Anything else is invalid: a minus sign, a decimal point ("1.5", even "1.0"),
    "inf", "nan" or letters. We check the text itself and never go through float,
    because floats cannot hold every large whole number exactly and would let
    values like "1.00000000000000001" slip through as 1.

    Zero is a legitimate value (for example, no bytes came back), so it is kept.
    """
    text = text.strip()
    if text == "":
        raise ValueError("missing")
    if not set(text) <= ASCII_DIGITS:
        raise ValueError("invalid")
    return int(text)  # Python integers are exact, however large


def main():
    if len(sys.argv) != 3:
        print("Usage: python prepare_data.py <raw-input-file> <output-csv>")
        print(r"Example: python prepare_data.py data\raw\KDDTrain+.txt data\prepared\nsl_kdd_train.csv")
        sys.exit(2)

    input_path, output_path = sys.argv[1], sys.argv[2]

    if not os.path.isfile(input_path):
        print(f"ERROR: Could not find the raw input file '{input_path}'.")
        print("See the README section 'The dataset (NSL-KDD, Stage 2)' for download steps.")
        sys.exit(1)

    considered = 0
    excluded = Counter()      # reason -> how many rows
    written_labels = Counter()  # Normal / Suspicious -> how many rows

    with open(input_path, newline="", encoding="utf-8-sig") as raw_file, \
         staged_csv(output_path, [input_path]) as writer:
        reader = csv.reader(raw_file, strict=True)
        writer.writerow(OUTPUT_HEADERS)

        for row in reader:
            considered += 1

            if len(row) != EXPECTED_FIELDS:
                excluded["wrong number of fields"] += 1
                continue

            # Decide the output label.
            raw_label = row[LABEL].strip().lower()
            if raw_label == NORMAL_LABEL:
                label = "Normal"
            elif raw_label in ATTACK_LABELS:
                label = "Suspicious"
            else:
                excluded["unknown label"] += 1
                continue

            # Read the three measurements.
            try:
                duration = parse_measurement(row[DURATION])
                sent = parse_measurement(row[SRC_BYTES])
                received = parse_measurement(row[DST_BYTES])
            except ValueError as problem:
                if str(problem) == "missing":
                    excluded["missing measurement"] += 1
                else:
                    excluded["invalid measurement"] += 1
                continue

            # NSL-KDD durations are already in seconds, so no conversion is needed.
            writer.writerow([duration, sent, received, label])
            written_labels[label] += 1

        # Validate before the temporary file replaces a previous, usable dataset.
        written = sum(written_labels.values())
        total_excluded = sum(excluded.values())
        if considered != written + total_excluded:
            raise ValueError("Counts do not add up.")
        if written_labels["Normal"] == 0 or written_labels["Suspicious"] == 0:
            raise ValueError("The prepared file is missing one of the two classes.")

    print(f"Input:  {input_path}")
    print(f"Output: {output_path}")
    print()
    print(f"Source records considered: {considered}")
    print(f"Records excluded:          {total_excluded}")
    for reason in ["wrong number of fields", "unknown label",
                   "missing measurement", "invalid measurement"]:
        print(f"  - {reason}: {excluded[reason]}")
    print(f"Records written:           {written}")
    print(f"  - Normal:     {written_labels['Normal']}")
    print(f"  - Suspicious: {written_labels['Suspicious']}")
    print()

    print(f"Check: {written} written + {total_excluded} excluded = {considered} considered (OK)")
    print("Check: both Normal and Suspicious rows are present (OK)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, csv.Error, ValueError) as error:
        sys.exit(f"ERROR: {error}")
