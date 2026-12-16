r"""Stage 6: create the two extra demo files (run once after train_compare.py).

How to run (from the project folder):
    .\.venv312\Scripts\python.exe make_demo_data.py

Writes:
    data\example_extended.csv     the same 7 made-up rows as data\example_unlabeled.csv,
                                  plus the six extra basic fields (made-up but realistic)
    data\demo_heldout_sample.csv  400 REAL recorded NSL-KDD records picked at random
                                  (seed 42) from the held-out set, labels removed.
                                  The models never trained on these rows.
Standard library only.
"""

import csv
import os
import random

EXAMPLE_IN = os.path.join("data", "example_unlabeled.csv")
EXAMPLE_OUT = os.path.join("data", "example_extended.csv")
HELDOUT_IN = os.path.join("artifacts", "stage6", "heldout_predictions.csv")
SAMPLE_OUT = os.path.join("data", "demo_heldout_sample.csv")
SAMPLE_SIZE = 400

EXTRA = ["protocol_type", "service", "flag", "land", "wrong_fragment", "urgent"]
BASIC = ["duration_seconds", "bytes_sent", "bytes_received"]

# Made-up extra fields for the 7 example rows, chosen to look like typical traffic.
EXAMPLE_EXTRA = {
    "c01": ["tcp", "http", "SF", 0, 0, 0],       # an ordinary web page
    "c02": ["tcp", "private", "S0", 0, 0, 0],    # a connection attempt with no reply
    "c03": ["tcp", "ftp_data", "SF", 0, 0, 0],   # a small file upload
    "c04": ["tcp", "telnet", "REJ", 0, 0, 0],    # a refused remote-login attempt
    "c05": ["udp", "domain_u", "SF", 0, 0, 0],   # a name lookup
    "c06": ["tcp", "private", "S0", 0, 0, 0],    # same as c02 (repeated row)
    "c07": ["icmp", "ecr_i", "SF", 0, 0, 0],     # a large ping reply
}


def main():
    with open(EXAMPLE_IN, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]
    note = header.index("note")
    with open(EXAMPLE_OUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([*header[:note], *EXTRA, *header[note:]])
        for row in body:
            writer.writerow([*row[:note], *EXAMPLE_EXTRA[row[0]], *row[note:]])

    with open(HELDOUT_IN, newline="", encoding="utf-8") as f:
        heldout = list(csv.DictReader(f))
    chosen = sorted(random.Random(42).sample(range(len(heldout)), SAMPLE_SIZE))
    with open(SAMPLE_OUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["record_id", *BASIC, *EXTRA])
        for i in chosen:
            row = heldout[i]
            writer.writerow([f"nslkdd-{row['row_number']}", *(row[c] for c in BASIC + EXTRA)])

    print(f"Wrote {EXAMPLE_OUT} ({len(body)} rows)")
    print(f"Wrote {SAMPLE_OUT} ({SAMPLE_SIZE} real held-out records, no labels)")


if __name__ == "__main__":
    main()
