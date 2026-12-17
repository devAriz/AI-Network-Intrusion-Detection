# AI-Based Network Intrusion Detection System — Project Report

*First-semester group project · December 2026*

> The [test report](FINAL_TEST_REPORT.md) records checks on the upgraded six-model
> application alongside the earlier historical runs.
> Section 9.6 uses the frozen scores in `artifacts/ml_v1/scores.npz`.
> [GROUP_RESPONSIBILITIES.md](GROUP_RESPONSIBILITIES.md) provides a table for each
> member's own contribution. [Section 13](#13-use-of-ai-tools) explains how we used AI.

## Abstract

Network intrusion detection means watching records of network connections and raising an
alert when one looks like an attack. We built a small, fully local system that reads
connection records from a CSV file and labels each one **Normal** or **Suspicious** with a
machine-learning model. We trained on 100,778 NSL-KDD records of simulated 1998 traffic.
On the 25,195 records held out from `KDDTrain+`, the original three-input tree reached
96.03% accuracy but caught only 670 of 1,532 attacks. We studied those errors before
choosing the new inputs, so this comparison is retrospective.

We tested the four original models and the recommended 16-input forest on `KDDTest+`,
the only clean test. The 16-input forest caught 10,336 of 12,833 attacks (80.54% recall)
at 84.66% accuracy. It raised 962 false alarms among 9,711 normal records (9.91%).
**No model reached both 90% recall and 90% accuracy.** The 40-input forest has only a
retrospective result. The command-line tool and React dashboard are for teaching.
Each alert requires human review.

## 1. Introduction

Connection records can show how long a connection lasted, how much data went each way
and which protocol and service it used. Attacks often leave unusual traces, for
example thousands of tiny connections to different ports (a *port sweep*). An *intrusion
detection system* (IDS) studies such traces and alerts a person when something looks wrong.

Classic IDS tools use hand-written rules ("alert if more than 100 ports are tried in a
minute"). *Machine learning* (ML) instead learns patterns from examples that are already
labelled as normal or attack. **How many attacks can we catch from a few basic facts
about each connection, and what happens to false alarms when we add more inputs?**

We began with CSV checks, data preparation, training and prediction on new files.
We then built a dashboard, compared models and moved to React with a local prediction
API. The final study added two wider models and a separate test.

## 2. Problem statement

Given a CSV file in which each row describes one network connection, label each row as
**Normal** or **Suspicious**. Show which rows were flagged and their values. Use separate
labelled records to explain how often the model makes mistakes and which kinds of attack
it tends to catch or miss.

The system must run on an ordinary Windows laptop without internet access, must not store
the files it is given and must never claim more than the model actually knows (for example,
it must not invent attack names or severity for a user's rows).

## 3. Objectives

1. **Check the data first** by refusing files with missing columns or invalid values. Name
   the row and column at fault.
2. **Use a documented public dataset** (NSL-KDD) and record its source, terms and checksum.
3. **Train an explainable model** (a decision tree) and compare it fairly with a baseline and
   a random forest.
4. **Evaluate honestly** by keeping identical input triples together during the split,
   choosing settings on training data and reporting recall and false alarms with accuracy.
5. **Label new files** from the command line and from a local dashboard, with identical
   results.
6. **Explain the results** with views of the records, alerts, important inputs and errors.

These six objectives are also listed on the dashboard's **About the Model** page.

## 4. Scope

The project covers offline CSV analysis, six trained models, a baseline, a command-line
tool, a local web dashboard on `127.0.0.1` and teaching material.

The system does not capture live traffic, scan networks, block connections or simulate
attacks. It needs no cloud hosting or user accounts. Its predictions cannot establish
the type, severity or origin of attacks in a user's own file.

## 5. Technologies

| Area | Technology (version used) | Why |
|------|---------------------------|-----|
| Language | Python 3.12 | Readable code for teaching ML |
| ML | scikit-learn 1.9.1 [4] (with NumPy 2.5.5, SciPy 1.18.1, joblib 1.6.0) | Trains trees and forests and saves models with joblib |
| Data handling | pandas 3.1.1 | Tables for training and comparison |
| First dashboard (removed) | Streamlit 1.67.0, altair 6.3.0 | Python dashboard for Stages 5–6. We removed it on 16 December 2026 after moving to React |
| Local server | Python standard library (`http.server`) | No extra web framework required |
| Web page | React 19.3.1, Vite 8.3.8, lucide-react 1.72.0 | Component-based interface and fast production build |
| Font | Atkinson Hyperlegible Next (bundled locally) | Readable offline |
| Testing | `unittest`, Node's test runner, Playwright 1.66.0 with Microsoft Edge, axe-core 4.14.1 | Python, page logic, full browser journeys and accessibility |
| Tools | Node.js 26.12.1, npm 12.2.1, Git, Windows PowerShell | We installed npm 12.2.1 separately. Node 26.12.1 bundles npm 11.20.0 |

## 6. Dataset

**NSL-KDD** (Canadian Institute for Cybersecurity) is a cleaned-up version of the KDD Cup
1999 data, created by Tavallaee et al. (2009) to remove duplicate records that made earlier
results look too good. Each raw record has 41 possible inputs, an attack or normal label
and a difficulty value. Neither the label nor the difficulty is an input.

| File | Records | Normal | Attacks | Role |
| --- | ---: | ---: | ---: | --- |
| `KDDTrain+.txt` | 125,973 | 67,343 | 58,630 | Training and retrospective comparison |
| `KDDTest+.txt` | 22,544 | 9,711 | 12,833 | Only clean test |

`KDDTrain+` contains 22 attack types. The SHA-256 fingerprints in `ml_features.py`
identify both source files. Before the final evaluation we checked only the fingerprint
of `KDDTest+`.

The licence allows redistribution and mirrors but requires citing NSL-KDD [2] and the paper
[1]. The dataset's authors report results for several standard classifiers trained on all 41
features and tested on `KDDTest+` [1]. Our training subset and input lists differ from
theirs, so direct comparisons would be misleading. The data describes **simulated
military network traffic from 1998**.

**Fields used.** The original model reads `duration_seconds`, `bytes_sent` (source
bytes) and `bytes_received` (destination bytes). The nine-input models add `protocol_type`,
`service`, `flag`, `land`, `wrong_fragment` and `urgent`. Section 9.6 describes the two
wider input lists. We map `normal` to **Normal** and every attack type to **Suspicious**.

**Preparation** (`prepare_data.py`, `prepare_extended.py`) checks the input, counts
exclusions by reason and restores the previous files if a write fails. It considered
all 125,973 training-file records and excluded none.

## 7. Methodology

### 7.1 Grouped split of KDDTrain+

Many records share exactly the same three input values. One triple, (0 s, 0 bytes, 0 bytes),
alone covers 48,632 records (45,449 attacks and 3,183 normal). There are 42,355 distinct
triples. If copies of a triple were on both sides of the split, the model could "recognise"
records it had effectively seen. We sorted the distinct triples, shuffled them with seed
42 and moved whole groups to the held-out set until it held at least 20% of records.

No held-out triple appears in the training rows. Records with *nearly* the same values
can still fall on both sides. Moving whole groups changed the class balance sharply.

| Part | Records | Normal | Suspicious |
|------|--------:|-------:|-----------:|
| Training | 100,778 | 43,680 | 57,098 (56.7%) |
| Held-out (retrospective) | 25,195 | 23,663 | 1,532 (6.1%) |

With seed 42 the largest attack groups fell into training, so the held-out set is mostly
normal. The held-out set has 34.7% of the distinct triples but
only 20% of the records (1.72 records per triple, against 3.64 in training). Four attack
types (neptune, smurf, teardrop and land) are not in it at all.

The held-out attacks are also highly repetitive. The 1,532 attack records come from only 570
distinct triples. One triple (0 s, 334 bytes, 0 bytes) accounts for 425 `warezclient`
records, or 28% of the attacks. Seven triples account for 769 of the default tree's 862
misses. We kept this split fixed. The later changes of seed in section 9.6 affected
validation folds within training only.

### 7.2 Original models and baseline

- The **baseline** always predicts the most common training label (Suspicious).
  On the mostly normal held-out set, always predicting Normal would be 93.9% accurate
  and catch no attacks.
- A **decision tree** is a flowchart of yes/no questions. The default tree first asks
  whether bytes sent are at most 28.5. It is 6 questions deep and has 51 leaves (final
  answers). Both trees use `max_depth` 6 and `min_samples_leaf` 20 to keep them readable
  and require at least 20 training records per leaf. The nine-input tree has 34 leaves.
- Each original **random forest** [5] contains 100 trees. Each tree learns from a
  *bootstrap sample* of training records (a random sample of the same size, drawn with
  repeats) and considers a random subset of inputs at each question. The forest
  **averages the trees' estimated probabilities** and chooses the more likely label.
  We tried six combinations of `max_depth` (8, 16 or unlimited) and
  `min_samples_leaf` (1 or 10).

Each tree and forest was trained with 3 inputs and with all 9 (text fields become 0/1
columns, called *one-hot encoding*).

### 7.3 Choosing the original models

We chose the original forest settings by **grouped 5-fold cross-validation**. We divided
the training records into five parts, keeping each triple in one part. We trained on
four parts and scored the fifth, rotating five times and averaging the F1 scores.
We fitted each winner on all training records and scored it on the held-out set.
An earlier run with a single validation split had already printed held-out scores.
Its validation scores varied sharply between similar settings, so we moved to five folds.
Both methods selected the same family according to the earlier console output. The
earlier run's files were overwritten. Later, we examined the original models' held-out
mistakes before fixing the compact input list. This limits what the comparison can tell
us about new data.

### 7.4 Measures

We count Suspicious as positive. A true positive (TP) is an attack caught and a false
negative (FN) is an attack missed. A true negative (TN) is a normal record cleared and
a false positive (FP) is a normal record flagged by mistake.

**Recall** is the share of attacks caught. **Precision** is the share of alerts that
correspond to attacks. **F1** is their harmonic mean. **Accuracy** is the share of all
records labelled correctly. The **false-alarm rate** divides false alarms by all actual
normal records, FP ÷ (FP + TN).

## 8. Implementation

```
CSV file -> React page -> POST /api/predict?model=<id> -> serve_dashboard.py
         -> predict_csv.py (checks + saved model) -> labels -> page and downloads
```

| Part | Files | Role |
|------|-------|------|
| CSV check | `check_csv.py` | Required columns, preview and row count |
| Preparation | `prepare_data.py`, `prepare_extended.py`, `pipeline_files.py` | Dataset to clean CSVs, safe writes |
| Training | `train_model.py`, `train_compare.py` | Grouped split, tree, baseline, comparison with cross-validation |
| Original checks | `verify_stage3.py`, `verify_stage6.py`, `verify_overview_data.py` | Check the original models and dashboard data (22, 27 and 38 checks) |
| Upgrade | `ml_features.py`, `ml_train.py`, `ml_metrics.py`, `ml_freeze.py` | Inputs, grouped validation, thresholds and frozen choices |
| Final evaluation | `ml_evaluate.py`, `verify_ml.py` | One scoring pass, then independent checks on saved scores |
| Prediction | `predict_csv.py` | Validate model bundles and share prediction rules between the CLI and server |
| Catalogue | `model_catalog.py` | The only models and example files the server will use |
| Server | `serve_dashboard.py` | Local API and page server with host/origin checks and limits |
| Dashboard | `frontend/src/` | Six React views |
| Launcher | `start_dashboard.cmd` | One-command start on Windows |

**Dashboard views.**

1. **Overview** — the records in a 3-D "prediction field" (bytes sent × bytes received ×
   duration, on ten-times scales with a band for zero), a breakdown, a record inspector and
   explorer, and the original held-out scores. It can be turned with the mouse, keyboard or buttons,
   and has a flat alternative.
2. **Analyze CSV** — upload a file or pick an example, choose a model, see every row's label,
   search and page through them, download the results (byte-for-byte the CLI's output), or
   download a template for the chosen model.
3. **Alerts** — Suspicious rows shown as cards, groups of identical inputs or a table with a
   details panel, plus traffic filters that describe values ("nothing received"), never
   causes.
4. **Attack Statistics** — which rows were flagged, comparisons across compatible models
   (up to all six when the file supplies the wider inputs), and attacks caught or missed by
   type and category on the retrospective held-out set.
5. **Model Performance** — frozen evaluation scores switching between `KDDTest+`
   (only clean test, five models) and `KDDTrain+` (retrospective, all six models) with a
   combined CSV export, plus the retrospective original-model table, confusion matrices, false
   alarms by service, and feature importance.
6. **About the Model** — problem, objectives, an interactive architecture diagram, how a
   prediction is made, future work and the data source.

**Accessibility.** Pages were audited automatically against WCAG 2.2 level A and AA rules [6]
(see section 9.5).

**Safety by design.** The server listens only on `127.0.0.1`, checks the `Host` and `Origin`
headers, accepts only `text/csv` up to 20 MiB and 100,000 lines within 60 seconds, runs at most
two analyses at a time, keeps uploads in memory only and never logs file names. It loads only
the six catalogued model files and never accepts a model upload.

## 9. Results

### 9.1 Original models on the retrospective KDDTrain+ holdout

Sections 9.1–9.4 describe the original four models. The 25,195 held-out records contain
1,532 attacks and 23,663 normal records. Section 9.6 gives the clean test results and
the retrospective comparison of all six models.

| Model | Validation F1 | Accuracy | Precision | Recall | F1 | False alarms (FP) | Missed (FN) | Caught (TP) |
|-------|-----:|-----:|-----:|-----:|-----:|-----:|-----:|-----:|
| Baseline (always Suspicious) | 0.277 | 0.061 | 0.061 | 1.000 | 0.115 | 23,663 | 0 | 1,532 |
| Decision tree, 3 inputs (default) | 0.521 | 0.960 | 0.830 | 0.437 | 0.573 | 137 | 862 | 670 |
| Random forest, 3 inputs | 0.703 | 0.962 | 0.875 | 0.437 | **0.583** | **96** | 862 | 670 |
| Decision tree, 9 inputs | 0.866 | 0.944 | 0.551 | 0.435 | 0.487 | 543 | 865 | 667 |
| Random forest, 9 inputs (validation winner) | **0.921** | 0.941 | 0.517 | **0.473** | 0.494 | 678 | 807 | 725 |
| *Always Normal (reference, not trained)* | – | 0.939 | – | 0.000 | 0.000 | 0 | 1,532 | 0 |

*Validation F1 is the mean over the five training folds. For the baseline it describes the
cross-validation version, which predicts the majority label of each fold's training records.
In one fold that majority was Normal, so its F1 there was 0. On the held-out set the
baseline always predicts Suspicious, the majority of all training records.*

### 9.2 What the numbers mean

- **Accuracy hides the misses.** The default tree is 96.0% accurate yet misses 862 of 1,532
  attacks (56%).
- **Validation and held-out F1 ranked the original models differently.** The nine-input forest had the best
  cross-validation F1 (0.921), but its recall fell from 0.880 in validation to 0.473 on the
  held-out set, and its false alarms rose to 678. The training folds were very uneven (one
  held 54,895 records, 85.5% Suspicious, another only 3.7% Suspicious, as printed by
  `validation_sensitivity.py`). The selected forest's F1 falls from 0.921 to 0.737
  when every validation record counts once
  (*pooled*), while the same forest with leaf size 10 scores 0.913. We did not recompute the
  other candidates this way, so the validation winner is not a robust choice. Its recall of
  0.880 is also a mean over folds, which limits comparison with held-out recall.
  We kept the original selection rule.
- **The nine-input models raised more false alarms.** The nine-input tree raised 543 (310 on the
  `ftp_data` service and 189 on `ecr_i`) and the nine-input forest 678 (472 on `eco_i` and
  189 on `ecr_i`). `eco_i` and `ecr_i` are ICMP echo services, the kind used by `ping`.
- **What the tree relies on.** Bytes sent carries 94.7% of the default tree's importance,
  bytes received 5.0% and duration 0.4%.

### 9.3 Attacks caught by the default tree (held-out set)

| Category | Attacks | Caught | Examples |
|----------|-------:|-------:|----------|
| Probe | 781 | 508 | portsweep 450 of 451, nmap 0 of 245 |
| R2L (remote to local) | 701 | 137 | warezclient 133 of 634, guess_passwd 0 of 50 |
| DoS (denial of service) | 29 | 24 | back 24 of 26 |
| U2R (user to root) | 21 | 1 | buffer_overflow 0 of 14 |

The tree caught almost every port sweep but none of the 50 password-guessing
(`guess_passwd`) or 14 `buffer_overflow` records, and no other original model caught any
`guess_passwd` record either. We did not test *why*. One visible factor is the split, which
kept identical records together and so sent some attack variants almost entirely to the
held-out set. Only 3 of the 53 `guess_passwd` records were left for training, and the held-out
`nmap` records are UDP probes of 100–215 bytes, a kind that barely appears in training
(where `nmap` is mostly 8-byte ICMP pings). The 245 `nmap` records have only 3 different
triples and the 50 `guess_passwd` records also have 3. Of the original models only the
nine-input forest caught any `nmap` records (39 of 245).

### 9.4 Classroom demonstration

On the seven-record `data/example_unlabeled.csv`, the default tree flags rows 2, 4, 6 and 7
(4 of 7, 57.1%) and the three-input forest flags 2, 6 and 7. Rows 2 and 6 have identical
inputs (0, 0, 0), so each three-input model labels the pair alike. On the 400-record
held-out sample, the four original models flag 17, 17, 23 and 25 records respectively
in the order shown in section 9.1.

### 9.5 Testing

The original React build passed 38 Python tests, 22 + 27 + 38 verifier checks, 40
page-logic tests and 54 browser tests after the removal of Streamlit. The
[test report](FINAL_TEST_REPORT.md) records those historical runs, earlier failures,
intermittent timeouts and the checks on a fresh clone.

On 17 December 2026 the upgraded application passed 72 Python tests, the original
87 verifier checks, 47 page-logic tests, 60 browser tests and 19 motion checks.
The production build also passed.

For the upgrade, `verify_ml.py` checked the saved score archive against its fingerprint,
the planned model lists, the source rows and their labels. It recomputed the metrics
and matched the original four confusion matrices. To repeat these checks in PowerShell
from the project folder, use the following command. It reads saved scores without
running any model again.

```powershell
.\.venv312\Scripts\python.exe verify_ml.py
```

### 9.6 Model upgrade and final evaluation

**No tested model reached both 90% recall and 90% accuracy on either set.**
We kept the four original models and added two random forests. We chose the compact
forest on training data and kept both thresholds unchanged after the final evaluation.

#### Inputs and model selection

The full model uses 40 of the 41 possible inputs. We dropped `num_outbound_cmds`
because it was zero in every training record. We fixed the compact list before fitting
the candidates. Its 16 inputs cover traffic volume, connection status, content and
recent activity. They are `duration_seconds`, `bytes_sent`, `bytes_received`,
`protocol_type`, `service`, `flag`, `hot`, `logged_in`, `count`, `srv_count`, `serror_rate`,
`same_srv_rate`, `dst_host_srv_count`, `dst_host_same_src_port_rate`,
`dst_host_diff_srv_rate` and `dst_host_rerror_rate`.

We ran 27 trials on the 100,778 training records. The 24 scikit-learn trials included
decision trees, random forests, extra trees, histogram gradient boosting and logistic
regression. Trials with three or nine inputs provided comparisons. XGBoost, LightGBM
and CatBoost were benchmarks only because they require extra libraries.

The upgrade used four grouped validation folds (seed 2026). Each duration and
byte-count triple stayed in one fold. We fitted encoders, scalers and classifiers
on the other three folds, then predicted on the remaining fold. Combining these
predictions gives one *out-of-fold* score per training record. We checked all 99
thresholds from 0.01 to 0.99 on those combined scores.

Our rule favoured settings with at least 90% accuracy, 90% recall, 85% precision
and 0.87 F1, with at most 2% false alarms among normal records. We ranked qualifying
settings by recall, then F2 (which gives recall more weight than F1), fewer false
alarms and higher precision. The fallback rule minimised the total shortfall and
counted any excess false-alarm rate five times.

We chose one scikit-learn model per wider input list and recommended the higher-ranked
one. Both forests gave each attack record twice the weight of a normal record during
training. They flag a record when its score is **at or above** the threshold. The four
original models still flag only scores strictly above 0.50.

| Model | Trial | Inputs | Threshold | Trees |
| --- | --- | ---: | ---: | ---: |
| Compact (`ml_compact`, recommended) | c23 | 16 | 0.20 | 64 |
| Full (`ml_full`) | c24 | 40 | 0.17 | 96 |

#### Training-only validation

These estimates are optimistic because we used the same out-of-fold scores to choose
and measure the thresholds. Each record counts once in the pooled figures below.

| Model | Accuracy | Recall | Precision | False alarms / 43,680 normal records |
| --- | ---: | ---: | ---: | ---: |
| Compact (c23) | 99.20% | 99.92% | 98.68% | 765 (1.75%) |
| Full (c24) | 98.93% | 99.52% | 98.59% | 811 (1.86%) |

The first fold held 56,370 records (80.6% attacks), while the other three had about
14,800 each. The compact model raised 623 false alarms among 10,920 normal records
in that first fold (5.71%), above the 2% target. The pooled rate hides this variation.
A second fold assignment (seed 2027) gave 99.9% recall, 99.27% accuracy and a 1.59%
false-alarm rate for the same compact settings. We changed only the fold assignment.
Grouping by the original triple still allows familiar attack types in multiple folds.

In `MODEL_COMPARISON.csv`, the two “fixed sensitivity” rows report scores from
the second fold assignment. Their timing and size columns describe the original
2026-seed trials. We have no separate timing measurements for the 2027-seed
check. Final evaluation rows leave the timing fields blank and give the sizes
of the frozen files.

#### Frozen choices

Before the final run, `artifacts/ml_v1/freeze.json` recorded the model fingerprints,
trial records, thresholds, data and planned comparisons. Its SHA-256 fingerprint is
`582a7eb6a2e9fe5f7fdf99a5b8178698b0e3f0e3c3e97b047ab3cb472008db5c`.
The accompanying `pre_evaluation.json` also identifies the scoring code. On 17 December
2026 we scored the planned comparisons once and saved the results in `scores.npz`.
In both tables, `dt` means decision tree, `rf` means random forest and `ext` means
nine inputs. “Both” asks whether recall and accuracy each reached 90%.

#### KDDTest+ is the only clean test

The 22,544 records include 12,833 attacks (56.92%) and 9,711 normal records. Always
answering Normal gives 43.08% accuracy, zero recall and zero false alarms. The
training majority was Suspicious. Always giving that answer would catch every
attack (100% recall) at 56.92% accuracy and flag all 9,711 normal records (100%
false alarms). The plan included the four originals and the recommended compact
forest. **We did not evaluate
`ml_full` on KDDTest+.**

| Model | Recall | Accuracy | Both ≥90%? | False alarms / 9,711 | Precision | F1 | TP | FN | TN |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ml_compact | 80.54% | 84.66% | No | 962 (9.91%) | 91.49% | 85.67% | 10,336 | 2,497 | 8,749 |
| ml_full | — | — | Not evaluated | — | — | — | — | — | — |
| dt_3 | 69.91% | 81.52% | No | 305 (3.14%) | 96.71% | 81.16% | 8,972 | 3,861 | 9,406 |
| rf_3 | 70.74% | 82.10% | No | 281 (2.89%) | 97.00% | 81.81% | 9,078 | 3,755 | 9,430 |
| dt_ext | 71.70% | 82.58% | No | 296 (3.05%) | 96.88% | 82.41% | 9,201 | 3,632 | 9,415 |
| rf_ext | 71.58% | 79.93% | No | 878 (9.04%) | 91.28% | 80.24% | 9,186 | 3,647 | 8,833 |

At the frozen threshold of 0.20 the compact forest caught 1,364 more attacks than
the original three-input tree and raised 657 more false alarms. Its 9.91% false-alarm
rate exceeded the 2% target. It missed 2,497 attacks.

Here “clean” means we excluded KDDTest+ from model selection. Some input values
recur. Of the 22,544 test rows, 9,953 matched a training row on the original three
inputs and 836 matched on all 16 compact inputs. Among the other 21,708 records
the compact forest achieved 79.40% recall and 84.19% accuracy. It flagged 943
of 9,624 normal rows (9.80%).

The compact forest caught 2,795 of 3,752 attacks of types absent from training
(74.49%) and 7,541 of 9,081 attacks of familiar types (83.04%). These additional
breakdowns use the same saved predictions. We kept every row in the main result
and made no changes to the models or thresholds.

#### KDDTrain+ retrospective comparison

The 25,195 held-out records include 1,532 attacks (6.08%) and 23,663 normal records.
Always answering Normal gives 93.92% accuracy, zero recall and zero false alarms.
We studied earlier mistakes on these rows before choosing the compact inputs.
The 400-row held-out sample also comes from these records. We can compare all six
models here, but this comparison cannot establish independent performance.

| Model | Recall | Accuracy | Both ≥90%? | False alarms / 23,663 | Precision | F1 | TP | FN | TN |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ml_compact | 63.45% | 93.90% | No | 977 (4.13%) | 49.87% | 55.85% | 972 | 560 | 22,686 |
| ml_full | 88.64% | 94.19% | No | 1,289 (5.45%) | 51.30% | 64.99% | 1,358 | 174 | 22,374 |
| dt_3 | 43.73% | 96.03% | No | 137 (0.58%) | 83.02% | 57.29% | 670 | 862 | 23,526 |
| rf_3 | 43.73% | 96.20% | No | 96 (0.41%) | 87.47% | 58.31% | 670 | 862 | 23,567 |
| dt_ext | 43.54% | 94.41% | No | 543 (2.29%) | 55.12% | 48.65% | 667 | 865 | 23,120 |
| rf_ext | 47.32% | 94.11% | No | 678 (2.87%) | 51.67% | 49.40% | 725 | 807 | 22,985 |

The full forest caught 1,358 attacks and raised 1,289 false alarms. Its 88.64%
retrospective recall gives no estimate of how it would have scored on KDDTest+.
We kept the original recommendation and thresholds.

**Model Performance** opens on the clean test and can switch to the retrospective
comparison. **Export both datasets** downloads the scores for the 11 evaluated
combinations. Both new models are available in **Analyze CSV** and **Alerts**. Their example file,
`data/example_ml_training.csv`, contains 400 training records with labels removed.
Use it to demonstrate the workflow. It cannot measure performance on new records.

## 10. Limitations

- **Old, simulated data.** NSL-KDD describes 1998 military traffic. Attack styles,
  encryption and traffic volumes have changed.
- **Missed attacks and false alarms.** On the clean test, the compact forest missed
  nearly one in five attacks and flagged nearly one in ten normal records.
- **Different class balances.** Attacks make up 6.08% of the retrospective set and
  56.92% of the clean test. Accuracy and precision depend on the mix of records.
  Four attack types are absent from the retrospective set.
- **Limited evidence.** The full forest has no clean result. Neither validation folds
  nor repeated records tell us how well a model recognises unfamiliar attack types.
- **Offline analysis.** The system reads recorded connections only. A Suspicious
  label estimates similarity to training attacks. It cannot establish cause, severity
  or attack type. Feature importance describes the model overall.

## 11. Future work

1. Evaluate on more recent, independently collected data with compatible inputs and
   permission to use it.
2. Test generalisation to unfamiliar attack types by keeping whole types together
   during a new training-only study.
3. Reserve fresh data for a final test of any new model or threshold.
4. Explain single predictions, for example by showing a tree's decision path.

## 12. Conclusion

On the retrospective split, a tree with 96.03% accuracy missed more than half the
attacks. On the only clean test, the compact forest achieved 80.54% recall and
84.66% accuracy, with 962 false alarms among 9,711 normal records (9.91%). It caught
more attacks than any of the four original models on that test and raised more false
alarms than any of them. The dashboard lets students inspect this trade-off and review
flagged records. An alert alone cannot prove that an intrusion occurred.

## 13. Use of AI tools

This project was built with substantial help from AI coding assistants across three
platforms: **OpenAI GPT-6.3 Astra / Codex**, **Anthropic Claude Opus 5.5 / Claude Code**,
and **Google Gemini / Antigravity**. Many Git commits carry co-author lines such as
`Co-Authored-By: Claude Opus 5.5`. The development notes kept in the Git repository
(`AGENTS.md`, `CLAUDE.md`, `HANDOFF.md`, `ASTRA_HANDOFF.md`, `OPUS_HANDOFF.md`,
`PROJECT_PROGRESS.md`, `ML_PROGRESS.md`, `STAGE_2_HANDOFF.md`, and `STAGE_4_HANDOFF.md`)
record how those assistants wrote, tested, and reviewed code, tests, slides, and documents.
The submission ZIP omits these development notes. They remain in the repository.
[FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md) and [FINAL_REVIEW.md](FINAL_REVIEW.md)
record the earlier checks and the independent Phase 10 reviews of the release candidate.

> **To be completed by the group before submission.** State what each member ran,
> checked, wrote, edited or presented and how the group checked the assistants' work.
> Follow your module's policy on AI use. Do not submit the report with this paragraph
> unchanged.

## References

1. M. Tavallaee, E. Bagheri, W. Lu and A. A. Ghorbani, "A Detailed Analysis of the KDD CUP 99
   Data Set," in *Proc. IEEE Symposium on Computational Intelligence for Security and Defense
   Applications (CISDA)*, 2009.
2. Canadian Institute for Cybersecurity, "NSL-KDD dataset," University of New Brunswick.
   https://www.unb.ca/cic/datasets/nsl.html
3. KDD Cup 1999 task description and attack categories (`training_attack_types`), UCI KDD
   Archive. http://kdd.ics.uci.edu/databases/kddcup99/task.html
4. F. Pedregosa et al., "Scikit-learn: Machine Learning in Python," *Journal of Machine
   Learning Research*, 12, pp. 2825–2830, 2011.
5. L. Breiman, "Random Forests," *Machine Learning*, 45(1), pp. 5–32, 2001.
6. W3C, *Web Content Accessibility Guidelines (WCAG) 2.2*, 2023.
