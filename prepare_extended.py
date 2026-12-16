r"""Stage 6: add the other documented "basic" connection fields to the prepared data.

How to run (from the project folder):
    .\.venv312\Scripts\python.exe prepare_extended.py data\raw\KDDTrain+.txt data\prepared\nsl_kdd_train.csv data\prepared\nsl_kdd_train_extended.csv

The KDD Cup 1999 task description lists nine "basic features of individual TCP
connections". Stage 2 kept three of them. This script keeps all nine, plus the
original attack name, so Stage 6 can test whether the extra six help:

    duration_seconds, bytes_sent, bytes_received   (same as Stage 2)
    protocol_type   tcp, udp or icmp
    service         network service on the destination, e.g. http, ftp_data, private
    flag            normal or error status of the connection, e.g. SF, S0, REJ
    land            1 if the connection is from/to the same host and port, else 0
    wrong_fragment  number of "wrong" fragments
    urgent          number of urgent packets
    label           Normal or Suspicious (same rule as Stage 2)
    attack_type     the raw NSL-KDD name (normal, neptune, ...); used only to explain mistakes

It also checks, row by row, that the first three columns and the label are identical
to the Stage 2 file, so both files describe exactly the same records.
Standard library only.
"""

import csv
import sys
from contextlib import closing

from pipeline_files import checked_rows, staged_csv
from prepare_data import (ATTACK_LABELS, DST_BYTES, DURATION, EXPECTED_FIELDS, LABEL,
                          NORMAL_LABEL, OUTPUT_HEADERS as BASIC_HEADERS, SRC_BYTES, parse_measurement)

# Positions (counting from 0) of the six extra basic fields in a raw row.
PROTOCOL_TYPE, SERVICE, FLAG, LAND, WRONG_FRAGMENT, URGENT = 1, 2, 3, 6, 7, 8

OUTPUT_HEADERS = ["duration_seconds", "bytes_sent", "bytes_received", "protocol_type",
                  "service", "flag", "land", "wrong_fragment", "urgent", "label", "attack_type"]


def check_categories(protocol, service, flag):
    if protocol not in ("tcp", "udp", "icmp"):
        raise ValueError(f"unexpected protocol_type {protocol!r}.")
    for name, value in (("service", service), ("flag", flag)):
        if not value or not value.isascii() or not value.replace("_", "").isalnum():
            raise ValueError(f"invalid {name} {value!r}.")


def extended_record(row):
    if len(row) != EXPECTED_FIELDS:
        raise ValueError(f"found {len(row)} fields, expected {EXPECTED_FIELDS}.")
    attack_type = row[LABEL].strip().lower()
    if attack_type != NORMAL_LABEL and attack_type not in ATTACK_LABELS:
        raise ValueError(f"unknown label {attack_type!r}.")
    label = "Normal" if attack_type == NORMAL_LABEL else "Suspicious"
    categories = [row[i].strip() for i in (PROTOCOL_TYPE, SERVICE, FLAG)]
    check_categories(*categories)
    numbers = []
    for i in (DURATION, SRC_BYTES, DST_BYTES, LAND, WRONG_FRAGMENT, URGENT):
        try:
            numbers.append(parse_measurement(row[i]))
        except ValueError:
            raise ValueError(f"field {i + 1} must be a nonnegative whole number.") from None
    if numbers[3] not in (0, 1):
        raise ValueError(f"land={numbers[3]}, expected 0 or 1.")
    return [*numbers[:3], *categories, *numbers[3:], label, attack_type]


def main():
    if len(sys.argv) != 4:
        print(r"Usage: python prepare_extended.py data\raw\KDDTrain+.txt "
              r"data\prepared\nsl_kdd_train.csv data\prepared\nsl_kdd_train_extended.csv")
        sys.exit(2)
    raw_path, stage2_path, output_path = sys.argv[1:]

    written = 0
    labels = set()
    with open(raw_path, newline="", encoding="utf-8-sig") as raw_file, \
         closing(checked_rows(stage2_path, BASIC_HEADERS)) as stage2_rows, \
         staged_csv(output_path, [raw_path, stage2_path]) as writer:
        writer.writerow(OUTPUT_HEADERS)
        for line_number, row in enumerate(csv.reader(raw_file, strict=True), start=1):
            try:
                record = extended_record(row)
            except ValueError as error:
                raise ValueError(f"raw line {line_number}: {error}") from None
            # Stage 2 excluded no rows in the original dataset. Check the alignment as we go.
            basic = next(stage2_rows, None)
            expected = [str(n) for n in record[:3]] + [record[-2]]
            if basic is None or [basic[1][column] for column in BASIC_HEADERS] != expected:
                raise ValueError(f"raw line {line_number} does not match Stage 2 data row {written + 1}.")
            writer.writerow(record)
            labels.add(record[-2])
            written += 1
        if next(stage2_rows, None) is not None:
            raise ValueError(f"raw input ended after {written} rows but Stage 2 has more records.")
        if len(labels) != 2:
            raise ValueError("The extended file must have both Normal and Suspicious rows.")
    print(f"Wrote {written} rows to {output_path}")
    print(f"Check: all {written} rows match {stage2_path} in the first three columns and label (OK)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, csv.Error, ValueError) as error:
        sys.exit(f"ERROR: {error}")
