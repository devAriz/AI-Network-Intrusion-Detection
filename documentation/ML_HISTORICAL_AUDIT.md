# What the original four classifiers actually detected

**All 25,195 held-out rows match both saved prediction files.** The original three-field
tree correctly labelled 96.03% of records, yet missed 862 of the 1,532 labelled attacks.
Every one of the four models missed more than half of those attacks. A Suspicious
prediction is a reason to review a record. It cannot establish an intrusion.

This audit covers the original Stage 3 and Stage 6 models on the local NSL-KDD
`KDDTrain+.txt` file. It uses the existing fitted models and saved training-fold
evidence. It performs no training, tuning, threshold adjustment or external testing.
The old held-out results had already appeared in earlier project work, including an
initial single-validation-split run. Treat this partition as a historical comparison.

## Reproduce the audit

From the project folder, use the Python 3.12 environment in the
[installation guide](INSTALLATION_GUIDE.md). The complete check needs the original
raw file, both prepared CSVs and both prediction CSVs, in addition to the four trusted
model files and two evaluations. The original submission includes these files. A Git
checkout may omit the raw and derived data. The small tests can still check the published
summary, frozen evaluations and model bytes without the omitted files.

```powershell
$python = '.\.venv312\Scripts\python.exe'
& $python -m unittest discover -s tests -p test_ml_history.py -v
& $python ml_history.py
```

The second command prints the row parity result and five confusion matrices. To save a
new machine-readable report while preserving the reference copy, use a fresh filename.

```powershell
$audit = Join-Path '.verification' ("history-" + [guid]::NewGuid() + ".json")
& .\.venv312\Scripts\python.exe ml_history.py --output $audit
if ($LASTEXITCODE) { throw 'Historical audit failed.' }
$report = Get-Content -LiteralPath $audit -Raw | ConvertFrom-Json
$report.models.dt_3.heldout
$report.models.rf_ext.errors.false_alarms_by_service
```

- [ml_history.py](../ml_history.py) reads only fixed reference inputs. It checks
  their SHA-256 fingerprints through [package_submission.py](../package_submission.py)
  before reading the model bytes. It refuses an existing output filename.
- [history.json](../artifacts/ml_v1/history.json) contains counts, full-precision
  training and held-out scores, validation evidence, error breakdowns and timings.
  [test_ml_history.py](../tests/test_ml_history.py) checks the report and failure cases.
- The audit reconstructs the prepared rows from the 43 raw columns, compares both
  prepared tables, rebuilds the split and checks the saved CSVs in their original order.
  That comparison includes the 1-based row numbers, features, true labels, attack names
  where present and every prediction. All original confusion counts, precision, recall,
  F1 and accuracy agree exactly with the saved evaluations.

## Why accuracy can mislead

The positive class is **Suspicious**. A baseline that always guesses the training
majority flags every row. An illustrative rule that always says Normal would score
93.92% accuracy on the held-out rows and miss every attack. That second rule is an
arithmetic example only. The comparison below keeps the genuine training-majority
baseline.

| Partition | Normal | Suspicious | Total | Suspicious share |
|---|---:|---:|---:|---:|
| All of KDDTrain+ | 67,343 | 58,630 | 125,973 | 46.54% |
| Training | 43,680 | 57,098 | 100,778 | 56.66% |
| Historical held-out | 23,663 | 1,532 | 25,195 | 6.08% |

The split grouped records by the exact triple of duration, bytes sent and bytes
received. It sorted distinct triples, shuffled them with Python's random seed 42 and
took whole groups until at least 20% of rows were held out. Training had 27,678
different triples and held-out had 14,677. **Zero triples crossed the boundary**,
including after conversion to the 32-bit numbers used by the trees. Since the nine
inputs include the three, no identical nine-field vector crossed either. This checks
one kind of leakage. Related traffic can still have different triples.

One group explains much of the class shift. **48,632 rows** had zero seconds, zero
bytes sent and zero bytes received. All went to training, including 3,183 Normal and
45,449 Suspicious rows. That group alone contains 77.52% of the dataset's suspicious
records and 41,213 records labelled `neptune`. Even outside that group, 22.34% of
the remaining training rows are Suspicious, compared with 6.08% held out. We retained
every row. The split tests unseen triples and does not estimate the prevalence of
attacks on a current network.

## What identical inputs conceal

Two records can differ in the raw data and still look identical to a model that sees
only three fields. A mixed group contains both labels for the same inputs. A fixed
classifier has to return the same answer for each copy, so at least the smaller class
count in that group must be wrong. Summing those smaller counts gives the last column.

| Inputs on all rows | Distinct vectors | Extra copies after the first | Mixed groups | Rows in mixed groups | Minimum errors on these rows |
|---|---:|---:|---:|---:|---:|
| 3 | 42,355 | 83,618 | 41 | 56,949 | 3,317 |
| 9 | 42,913 | 83,060 | 43 | 14,825 | 707 |
| All 41 | 125,957 | 16 | 7 | 14 | 7 |

The 41-field row excludes the attack name and difficulty score. It describes the
data only. No historical model used all 41 fields. Splitting a large mixed group into
several smaller groups can raise the number of mixed groups while leaving far fewer
rows in them. These lower bounds describe the observed rows only. They use labels to
diagnose ambiguity and cannot predict future error rates.

On the held-out portion alone, the corresponding minima are 47 errors for three inputs
and 16 for nine inputs. The actual models made 958 to 1,485 errors. Ambiguity alone
cannot explain that gap.

## What was fitted and how it was chosen

The three numeric fields entered the original tree directly. The other three models
used named input tables. Both nine-field models added protocol, service, connection
flag, land, wrong fragments and urgent packets. Each category became a separate 0/1
column, a method called one-hot encoding. The two fitted encoders match the training
vocabulary of 3 protocols, 70 services and 11 flags. With the six numbers this gives
90 model inputs. The training code builds and fits a new pipeline inside each fold,
then fits the chosen settings on the entire training part. The final vocabulary check
corroborates the saved pipeline. It cannot independently prove the history of each
discarded fold model.

Neither labels, attack names, difficulty nor row numbers entered a classifier. There
was no fitted scaling, imputation, class weighting or class rebalancing. The forests
sampled training rows with replacement for individual trees, tried a square-root
subset of inputs at each split and averaged class probabilities. For these frozen
classifiers, a Suspicious score above 0.5 produced Suspicious. A tie favored Normal.

| Original ID | Model | Maximum depth | Minimum rows per leaf | Training F1 | Mean validation F1 | Held-out F1 |
|---|---|---:|---:|---:|---:|---:|
| baseline | Training majority | — | — | 0.72333 | 0.27683 | 0.11464 |
| dt_3 | Tree, 3 fields | 6 | 20 | 0.96871 | 0.52105 | 0.57289 |
| rf_3 | 100-tree forest, 3 fields | 16 | 10 | 0.97101 | 0.70270 | 0.58312 |
| dt_ext | Tree, 9 fields | 6 | 20 | 0.99033 | 0.86626 | 0.48651 |
| rf_ext | 100-tree forest, 9 fields | 16 | 1 | 0.99345 | 0.92100 | 0.49404 |

Training F1 scores the same rows the final classifiers learned from. The much lower
scores on unfamiliar groups are consistent with overfitting. The severe change in
class balance and attack mix also affects F1. These results cannot separate those
effects. For example, the nine-field forest missed just 256 out of 57,098 training
positives but 807 out of 1,532 held-out positives.

### How one large training fold affected selection

The tree settings were fixed. For each forest, the historical comparison tried depths
8, 16 and unlimited, each with minimum leaf sizes 1 and 10. Within training, the code
shuffled sorted groups again with seed 42, assigning each whole group to the fold
with the fewest rows so far. A fold is the portion set aside to score a model
trained on the other four portions. The baseline independently picked the majority
among those four portions each time.

| Training fold | Rows | Normal | Suspicious | Suspicious share |
|---|---:|---:|---:|---:|
| 1 | 11,471 | 7,466 | 4,005 | 34.91% |
| 2 | 11,471 | 8,081 | 3,390 | 29.55% |
| 3 | 11,471 | 9,136 | 2,335 | 20.36% |
| 4, including the zero triple | 54,895 | 7,956 | 46,939 | 85.51% |
| 5 | 11,470 | 11,041 | 429 | 3.74% |

Stage 6 chose the highest mean of the five F1 scores, breaking ties by higher mean
recall and then earlier settings. Every fold received 20% of the weight. **Fold 4
contains more than half of all training rows.** Adding each fold's confusion counts
first and then calculating F1 gives a second view in which each row counts once.

| Historical 9-field forest at depth 16 | Equal-fold F1 | Pooled F1 | Pooled recall | Misses in fold 4 | Total validation misses |
|---|---:|---:|---:|---:|---:|
| Minimum leaf 1, selected | 0.92100 | 0.73676 | 0.58400 | 23,623 | 23,753 |
| Minimum leaf 10 | 0.92072 | 0.91316 | 0.84311 | 7,773 | 8,958 |

The ranking reverses. The selected forest's often-quoted validation recall of 0.88010
is also an equal-fold average. Its pooled recall is 0.58400. These two settings alone
have archived fold confusion counts from the earlier training-only
[sensitivity check](../validation_sensitivity.py). The audit includes the ten count
tuples, checks each against the reconstructed class totals and saved fold F1, and
checks all four saved mean scores before pooling. For the other classifiers it verifies
the saved mean F1 arithmetic and choice, without claiming a fresh validation run.
The historical choice remains unchanged. Held-out scores did not select a replacement.

## Held-out scores at the original decision rule

TN and TP count correct Normal and Suspicious decisions. FP counts Normal records
flagged by mistake. FN counts Suspicious records that were missed. Matrices in the
JSON have true classes down the rows and predicted classes across columns, each in
Normal, Suspicious order.

| Model | TN | FP | FN | TP | Accuracy | Precision | Recall | F1 | F2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Majority | 0 | 23,663 | 0 | 1,532 | 0.06081 | 0.06081 | 1.00000 | 0.11464 | 0.24455 |
| Tree 3 | 23,526 | 137 | 862 | 670 | 0.96035 | 0.83024 | 0.43734 | 0.57289 | 0.48306 |
| Forest 3 | 23,567 | 96 | 862 | 670 | 0.96198 | 0.87467 | 0.43734 | 0.58312 | 0.48593 |
| Tree 9 | 23,120 | 543 | 865 | 667 | 0.94412 | 0.55124 | 0.43538 | 0.48651 | 0.45448 |
| Forest 9 | 22,985 | 678 | 807 | 725 | 0.94106 | 0.51675 | 0.47324 | 0.49404 | 0.48134 |

Precision asks how many flagged records really carry the Suspicious label. Recall
asks how many labelled Suspicious records were caught. F1 combines these two rates
using their harmonic mean. F2 gives misses four times the weight of false alarms
in its count formula, `5 × TP / (5 × TP + 4 × FN + FP)`.

| Model | Balanced accuracy | FPR | FNR | ROC AUC | Average precision | MCC |
|---|---:|---:|---:|---:|---:|---:|
| Majority | 0.50000 | 1.00000 | 0.00000 | 0.50000 | 0.06081 | 0.00000 |
| Tree 3 | 0.71577 | 0.00579 | 0.56266 | 0.86829 | 0.54805 | 0.58569 |
| Forest 3 | 0.71664 | 0.00406 | 0.56266 | 0.92469 | 0.59622 | 0.60307 |
| Tree 9 | 0.70622 | 0.02295 | 0.56462 | 0.71062 | 0.33812 | 0.46095 |
| Forest 9 | 0.72229 | 0.02865 | 0.52676 | 0.91236 | 0.62195 | 0.46331 |

- Balanced accuracy averages the recall of each class. False positive rate (FPR)
  divides false alarms by 23,663 Normal rows. False negative rate (FNR) divides misses
  by 1,532 Suspicious rows.
- ROC AUC measures how well scores rank Suspicious records above Normal ones. Average
  precision (AP) summarizes precision across increases in recall. Both use the models'
  Suspicious scores. High ranking scores can coexist with missed attacks at a fixed
  cutoff. The scores have no demonstrated probability calibration.
- Matthews correlation coefficient (MCC) summarizes agreement across all four confusion
  counts. Perfect agreement is 1. The library gives the constant baseline 0.

## Where errors accumulated

All four classifiers missed **798 of the same suspicious records** and raised false
alarms on **11 of the same Normal records**. Equal totals do not imply identical
mistakes. For example, the three-field tree missed 14 `ipsweep` rows and the
three-field forest missed 7, even though both missed 862 attacks overall.

| Model | Missed of 634 warezclient | Missed of 245 nmap | Missed of 50 guess_passwd | Largest source of false alarms |
|---|---:|---:|---:|---|
| Tree 3 | 501 | 245 | 50 | ftp_data, 78 of 137 |
| Forest 3 | 501 | 245 | 50 | ftp_data, 53 of 96 |
| Tree 9 | 493 | 245 | 50 | ftp_data, 310 of 543 |
| Forest 9 | 494 | 206 | 50 | eco_i, 472 of 678 |

The nine-field forest caught 55 more attacks than the original tree but raised 541
more false alarms. Of its 678 false alarms, 661 had the ICMP service labels `eco_i`
or `ecr_i`. Across these two services the training rows contained just 1 Normal and
6,976 Suspicious records. All 686 held-out rows were Normal. That association is a
warning about the shift in data. The audit did not establish a cause.

The original tree detected 450 of 451 `portsweep` records but none of the 245
`nmap` records. Only three `guess_passwd` examples appeared in training. All four
`phf` examples were held out and all were missed. No `neptune`, `smurf`,
`teardrop` or `land` examples reached the held-out portion, so no held-out detection
rate can be given for them. Tiny groups are weak evidence even when all are detected.

## Runtime and scope

| Historical file | Stored bytes | Median milliseconds for 25,195 predictions |
|---|---:|---:|
| stage3/model.joblib | 9,449 | 5.751 |
| stage6/rf_3features.joblib | 536,718 | 812.255 |
| stage6/dt_extended.joblib | 4,513 | 350.318 |
| stage6/rf_extended.joblib | 743,232 | 981.476 |

These are local wall-clock measurements from the recorded audit with scikit-learn
1.9.1. The script times three warmed `predict` calls and reports the median. Forests
use one worker in memory for this measurement. The time includes pipeline encoding
and excludes loading, input parsing and the separate probability calls. Other work
was running on the machine, so timings will vary. Stage 6 files use compression.
File size does not measure memory use. The original per-model training times were
unavailable and are recorded as null. The constant baseline has no model file.

**Practice exercise.** Calculate the three-field tree's recall from the first table
of held-out counts. Dividing 670 by 670 + 862 gives approximately 43.73%. Compare
that with its 96.03% accuracy and explain which number answers the question
“How many labelled attacks did it catch?”

For the dataset attribution and earlier evaluation history, see the
[original project report](PROJECT_REPORT.md). The records describe historical
simulated traffic. These results support an offline classroom demonstration only.
