# Test summary

All results on this page were observed on **24 December 2026** on one Windows 11 laptop with Python
3.12.10, Node 26.12.1 and Microsoft Edge. No model was trained and no final evaluation was repeated.
The score checks read saved results.

## Checks in the full project

| Check | Command | Observed result |
|---|---|---|
| Python tests | `python -m unittest discover -s tests` | 115 tests, OK |
| Original tree | `verify_stage3.py` | 22 of 22 checks passed |
| Four-model comparison | `verify_stage6.py` | 27 of 27 checks passed |
| Data shown on Overview | `verify_overview_data.py` | 38 of 38 checks passed |
| Saved final scores | `verify_ml.py` | OK, all saved scores match |
| Dashboard model list | `export_ml_catalog.py --check` | OK, matches the saved models |
| Attack Radar rules | `radar_checks.py -v` | 9 tests, OK |
| Page logic | `npm.cmd --prefix frontend test` | 52 passed, 0 failed |
| Production build | `npm.cmd --prefix frontend run build` | Built without errors |
| Whole dashboard in Edge | `npm.cmd --prefix frontend run test:browser` | 67 passed, including 28 accessibility checks |

The browser tests ran against a second copy of the server on port 4173, because port 8765 was in use.
Three of them follow the [demo script](DEMO_SCRIPT.md) step by step. The Attack Radar replay finished
in about 36 seconds at 5x. The [installation guide](INSTALLATION_GUIDE.md#6-run-the-tests) gives the
full commands.

## Submission ZIP

A trial ZIP was built, verified and extracted into a new folder. It held 206 project files. Its
115 Python tests gave **OK with 6 skipped**. Five skipped tests need the Attack Radar files, which are left
out on purpose. The sixth needs Git. `verify_ml.py`, the three checkers for the original models (22, 27
and 38 checks) and the model list check also passed there.

## Command-line checks

| Input | Observed result |
|---|---|
| `check_csv.py` with `practice_traffic.csv` | 7 data rows, exit code 0 |
| `check_csv.py` with `practice_missing_column.csv` | Names the missing `bytes_received`, exit code 1 |
| `predict_csv.py` with `example_unlabeled.csv` | 3 Normal and 4 Suspicious, exit code 0 |

## Saved results that were checked again

| Model and data | Recall | Accuracy | False alarms |
|---|---:|---:|---:|
| 16-input forest, KDDTest+ (the only clean NSL-KDD test) | 80.54% | 84.66% | 962 of 9,711 (9.91%) |
| Default tree, KDDTest+ | 69.91% | 81.52% | 305 of 9,711 (3.14%) |
| Default tree, held-out KDDTrain+ rows (retrospective) | 43.73% | 96.03% | 137 of 23,663 (0.58%) |

`verify_ml.py` recalculated these from the saved scores. No NSL-KDD model reached both 90% recall and
90% accuracy.

The Attack Radar clip was also replayed through its saved model. It caught 949 of 1,242 port scans with 0
false alarms among 1,041 normal connections. This short clip is a demonstration, not a test score.

## What these checks cannot show

- Passing tests show that the software works as intended. They do not show that it would detect attacks on
  a modern or live network.
- Nobody tested the classroom game from a real phone or repeated the separate animation check
  (`motion-check.mjs`) on this date.
- The slides were checked as images made with LibreOffice. Look through them once in PowerPoint on the
  laptop you will use.
