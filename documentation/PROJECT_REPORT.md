# AI-Based Network Intrusion Detection System — Project Report

*First-semester group project · December 2026*

> Every number in this report comes from a saved project file or from a recorded run (see
> [FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md)). This report does not name the group members.
> Each member's own contribution is stated in the table at the end of
> [GROUP_RESPONSIBILITIES.md](GROUP_RESPONSIBILITIES.md), and the use of AI tools is
> described in [section 13](#13-use-of-ai-tools).

## Abstract

Network intrusion detection means watching records of network connections and raising an
alert when one looks like an attack. We built a small, fully local system that reads
connection records from a CSV file and labels each one **Normal** or **Suspicious** with a
machine-learning model trained on the public NSL-KDD dataset (125,973 labelled records of
simulated 1998 traffic). We compared a majority-class baseline, decision trees and random
forests, using three inputs (duration, bytes sent, bytes received) or nine basic connection
fields. To avoid an over-optimistic test, records with identical inputs were never split
between training and testing. On the resulting held-out set of 25,195 records, the original
three-input decision tree reached 96.0% accuracy but caught only 670 of 1,532 attacks
(recall 0.44, precision 0.83, F1 0.57). The best held-out F1 was 0.58 (three-input random
forest). The high accuracy mostly reflects the fact that 94% of held-out records are
normal. The system includes a command-line tool, a local Python server and a six-view React
dashboard with a 3-D view of the records, alerts, attack statistics and model explanations.
It is a teaching tool, not a production security product.

## 1. Introduction

Every connection between two computers leaves a trace: how long it lasted, how much data
went each way, which protocol and service it used. Attacks often leave unusual traces, for
example thousands of tiny connections to different ports (a *port sweep*). An *intrusion
detection system* (IDS) studies such traces and alerts a person when something looks wrong.

Classic IDS tools use hand-written rules ("alert if more than 100 ports are tried in a
minute"). *Machine learning* (ML) instead learns patterns from examples that are already
labelled as normal or attack. Our project asks a simple question: **how far can a small,
explainable ML model get with only a few basic facts about each connection, and how should
its results be presented honestly to a person?**

We built the project in stages, checking each stage before moving on: CSV checking, data
preparation, training and evaluation, prediction on new files, a first dashboard, a model
comparison, and finally a React dashboard with a local prediction API.

## 2. Problem statement

Given a CSV file in which each row describes one network connection, label each row as
**Normal** or **Suspicious**, and help a reader understand:

- which rows were flagged and what their values were;
- how much the label can be trusted, based on a fair test on records the model never saw;
- which kinds of attack the model tends to catch or miss.

The system must run on an ordinary Windows laptop without internet access, must not store
the files it is given and must never claim more than the model actually knows (for example,
it must not invent attack names or severity for a user's rows).

## 3. Objectives

1. **Check the data first:** refuse files with missing columns or invalid values, and name
   the row and column at fault.
2. **Use a documented public dataset** (NSL-KDD) and record its source, terms and checksum.
3. **Train an explainable model** (a decision tree) and compare it fairly with a baseline and
   a stronger model (a random forest).
4. **Evaluate honestly:** keep identical records together during the split, choose settings
   without the test set, and report recall and false alarms, not only accuracy.
5. **Label new files** from the command line and from a local dashboard, with identical
   results.
6. **Explain the results** visually: where the records sit, what was flagged, what each model
   relies on and where it fails.

These six objectives are also listed on the dashboard's **About the Model** page.

## 4. Scope

**In scope:** offline analysis of CSV files; four trained models plus a baseline; a
command-line tool; a local web dashboard on `127.0.0.1`; teaching material.

**Out of scope (by design):** capturing live traffic, scanning networks, blocking
connections, attack simulation, cloud hosting, user accounts, and any claim about the type,
severity or origin of attacks in a user's own file. The models were trained on 1998
simulated traffic and are not meant to protect a real network.

## 5. Technologies

| Area | Technology (version used) | Why |
|------|---------------------------|-----|
| Language | Python 3.12 | Readable; the standard for teaching ML |
| ML | scikit-learn 1.9.1 [4] (with NumPy 2.5.5, SciPy 1.18.1, joblib 1.6.0) | Well-documented trees and forests; saves models with joblib |
| Data handling | pandas 3.1.1 | Tables for training and comparison |
| First dashboard (removed) | Streamlit 1.67.0, altair 6.3.0 | A first dashboard in pure Python (Stages 5–6). The React dashboard replaced it; it was removed on 16 December 2026 so there is one dashboard to run, test and explain |
| Local server | Python standard library (`http.server`) | No extra dependencies; easy to audit |
| Web page | React 19.3.1, Vite 8.3.8, lucide-react 1.72.0 | Component-based interface; fast production build |
| Font | Atkinson Hyperlegible Next (bundled locally) | Designed for readability; works offline |
| Testing | `unittest`, Node's test runner, Playwright 1.66.0 with Microsoft Edge, axe-core 4.14.1 | Python, page logic, full browser journeys and accessibility |
| Tools | Node.js 26.12.1, npm 12.2.1, Git, Windows PowerShell | npm 12.2.1 was installed separately; the npm bundled with Node 26.12.1 is 11.20.0 |

## 6. Dataset

**NSL-KDD** (Canadian Institute for Cybersecurity) is a cleaned-up version of the KDD Cup
1999 data, created by Tavallaee et al. (2009) to remove duplicate records that made earlier
results look too good. We use the full training file `KDDTrain+.txt`:

- 125,973 records, 43 fields per record, no header row;
- 67,343 normal records and 58,630 attack records of 22 attack types;
- SHA-256 `1B86D2F957B33082081BBA410FE129B475EFEBCC13C9014C3F447C8271AADF95`.

The licence allows redistribution and mirrors but requires citing NSL-KDD [2] and the paper
[1]. The dataset's authors report results for several standard classifiers trained on all 41
features and tested on the separate `KDDTest+` file [1]. Our numbers are not comparable with
theirs: we use 3 or 9 features and a held-out part of `KDDTrain+`. The data is **simulated military network traffic from 1998**; modern
traffic looks different.

**Fields used.** Three in the original model: `duration_seconds`, `bytes_sent` (source
bytes) and `bytes_received` (destination bytes). The nine-input models add the six other
"basic features of an individual connection": `protocol_type`, `service`, `flag`, `land`,
`wrong_fragment` and `urgent`. Labels: `normal` becomes **Normal**; every attack type
becomes **Suspicious**.

**Preparation** (`prepare_data.py`, `prepare_extended.py`) checks every field, counts any
excluded record by reason (none were excluded: 125,973 considered, 0 excluded), and writes
the files in a way that restores the previous version if anything fails.

## 7. Methodology

### 7.1 A split that keeps identical records together

Many records share exactly the same three input values. One triple, (0 s, 0 bytes, 0 bytes),
alone covers 48,632 records (45,449 attacks and 3,183 normal). There are 42,355 distinct
triples. If copies of a triple were on both sides of the split, the model could "recognise"
test records it had effectively seen. So the split keeps every copy of a triple together:
sort the distinct triples, shuffle them with seed 42, and move whole groups to the held-out
set until it holds at least 20% of records.

This removes one kind of leakage: no exact copy of a test record's three inputs is in
training. It does not remove every bias. Records with *nearly* the same values can still
fall on both sides, and moving whole groups changed the class balance sharply, as the table
shows.

| Part | Records | Normal | Suspicious |
|------|--------:|-------:|-----------:|
| Training | 100,778 | 43,680 | 57,098 (56.7%) |
| Held-out (test) | 25,195 | 23,663 | 1,532 (6.1%) |

The large attack groups fell into training, so the held-out set is mostly normal. With seed
42 the largest groups landed in training; we did not test how often that happens with other
seeds. The held-out set has 34.7% of the distinct triples but
only 20% of the records (1.72 records per triple, against 3.64 in training). Four attack
types (neptune, smurf, teardrop and land) are not in it at all.

The held-out attacks are also highly repetitive. The 1,532 attack records come from only 570
distinct triples, and one triple (0 s, 334 bytes, 0 bytes; 425 `warezclient` records) is 28%
of them. 769 of the default tree's 862 misses come from 7 triples. This makes the test
difficult, but it is one particular split of one file with one seed (we did not try other
seeds), and the test records come from `KDDTrain+`, not from the separate `KDDTest+` file.

### 7.2 Models

- **Baseline:** always predicts the most common training label (Suspicious). It shows what
  a model that learned nothing would score. On this mostly normal test it is a low bar:
  always predicting Normal would be 93.9% accurate and catch no attacks.
- **Decision tree:** a flowchart of yes/no questions. The default tree's first question is
  "is bytes sent at most 28.5?"; it is 6 questions deep and has 51 leaves (final answers).
  Settings: `max_depth` 6, `min_samples_leaf` 20 (small enough to read, and no leaf decided
  by a handful of records). The nine-input tree uses the same settings and has 34 leaves.
- **Random forest** [5]**:** 100 trees. Each tree is grown from a *bootstrap sample* of the training
  records (a random sample of the same size, drawn with repeats) and considers a random
  subset of the inputs at each question. Each tree estimates the probability that a record
  is Suspicious; the forest **averages these probabilities** and picks the more likely label
  (scikit-learn does not count one yes/no vote per tree). Six settings were tried
  (`max_depth` 8, 16 or unlimited; `min_samples_leaf` 1 or 10).

Each tree and forest was trained with 3 inputs and with all 9 (text fields become 0/1
columns, called *one-hot encoding*).

### 7.3 Choosing without the test set

Settings were chosen by **grouped 5-fold cross-validation** inside the training records: the
training part is cut into 5 parts (copies of a triple stay in one part), each setting is
trained on 4 parts and scored on the 5th, five times, and the F1 scores are averaged. Only
then was each family's winner retrained on all training records and scored on the held-out
set. *Honesty note:* an earlier version used a single validation split whose scores jumped
between almost identical settings; that run also printed held-out scores. We moved to five
folds because validation was unstable, not because of the held-out results, and both methods
picked the same family (that run's files were overwritten, so this comes from its console
output). We therefore claim that nothing was tuned on the held-out set, not
that it was never seen.

### 7.4 Measures

With Suspicious as the "positive" class: **precision** is the share of alerts that were real
attacks; **recall** is the share of attacks that raised an alert; **F1** is their harmonic
mean; **accuracy** is the share of all records labelled correctly. Because 94% of held-out
records are normal, a model that never alerts would already be 93.9% accurate, so accuracy
alone is misleading. We report all four, plus the confusion matrix (TN, FP, FN, TP).

## 8. Implementation

```
CSV file -> React page -> POST /api/predict?model=<id> -> serve_dashboard.py
         -> predict_csv.py (checks + saved model) -> labels -> page and downloads
```

| Part | Files | Role |
|------|-------|------|
| CSV check | `check_csv.py` | Stage 1 checker: required columns, preview, row count |
| Preparation | `prepare_data.py`, `prepare_extended.py`, `pipeline_files.py` | Dataset to clean CSVs, safe writes |
| Training | `train_model.py`, `train_compare.py` | Grouped split, tree, baseline, comparison with cross-validation |
| Verification | `verify_stage3.py`, `verify_stage6.py`, `verify_overview_data.py` | Recompute every saved number (22, 27 and 38 checks) |
| Prediction | `predict_csv.py` | One shared code path for the CLI and the server; validates model bundles |
| Catalogue | `model_catalog.py` | The only models and example files the server will use |
| Server | `serve_dashboard.py` | Local API and page server with host/origin checks and limits |
| Dashboard | `frontend/src/` | Six React views |
| Launcher | `start_dashboard.cmd` | One-command start on Windows |

**Dashboard views.**

1. **Overview** — the records in a 3-D "prediction field" (bytes sent × bytes received ×
   duration, on ten-times scales with a band for zero), a breakdown, a record inspector and
   explorer, and the held-out scores. It can be turned with the mouse, keyboard or buttons,
   and has a flat alternative.
2. **Analyze CSV** — upload a file or pick an example, choose a model, see every row's label,
   search and page through them, download the results (byte-for-byte the CLI's output), or
   download a template for the chosen model.
3. **Alerts** — only the Suspicious rows: cards, groups of identical inputs or a table with a
   details panel, plus traffic filters that describe values ("nothing received"), never
   causes.
4. **Attack Statistics** — what was flagged in the current file and how the four models
   compare on it; then, on the labelled held-out set, caught and missed attacks by type and
   category.
5. **Model Performance** — held-out scores of all models and the baseline, confusion
   matrices, false alarms by service, and feature importance.
6. **About the Model** — problem, objectives, an interactive architecture diagram, how a
   prediction is made, future work and the data source.

**Accessibility.** Pages were audited automatically against WCAG 2.2 level A and AA rules [6]
(see section 9.5).

**Safety by design.** The server listens only on `127.0.0.1`, checks the `Host` and `Origin`
headers, accepts only `text/csv` up to 20 MB and 100,000 lines within 60 seconds, runs at most
two analyses at a time, keeps uploads in memory only and never logs file names. It loads only
the four catalogued model files and never accepts a model upload.

## 9. Results

### 9.1 Held-out scores (25,195 records, 1,532 attacks)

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
- **The validation winner did not win the test.** The nine-input forest had the best
  cross-validation F1 (0.921), but its recall fell from 0.880 in validation to 0.473 on the
  held-out set, and its false alarms rose to 678. The training folds were very uneven (one
  held 54,895 records, 85.5% Suspicious, another only 3.7% Suspicious, as printed by
  `validation_sensitivity.py`), and that training-only check showed that how the fold scores are combined matters: the
  selected forest's F1 falls from 0.921 to 0.737 when every validation record counts once
  (*pooled*), while the same forest with leaf size 10 scores 0.913. We did not recompute the
  other candidates this way, so the validation winner is not a robust choice. Its recall of
  0.880 is also a mean over folds, so it is not directly comparable with the test recall.
  Validation was a weak guide here. We kept the
  selection rule rather than switching to the test winner after the fact.
- **More inputs did not help here.** The nine-input tree raised 543 false alarms (310 on the
  `ftp_data` service and 189 on `ecr_i`) and the nine-input forest 678 (472 on `eco_i` and
  189 on `ecr_i`). `eco_i` and `ecr_i` are ICMP echo services, the kind used by `ping`.
- **What the tree relies on.** Bytes sent carries 94.7% of the default tree's importance,
  bytes received 5.0% and duration 0.4%.

### 9.3 Attacks caught by the default tree (held-out set)

| Category | Attacks | Caught | Examples |
|----------|-------:|-------:|----------|
| Probe | 781 | 508 | portsweep 450 of 451; nmap 0 of 245 |
| R2L (remote to local) | 701 | 137 | warezclient 133 of 634; guess_passwd 0 of 50 |
| DoS (denial of service) | 29 | 24 | back 24 of 26 |
| U2R (user to root) | 21 | 1 | buffer_overflow 0 of 14 |

The tree caught almost every port sweep but none of the 50 password-guessing
(`guess_passwd`) or 14 `buffer_overflow` records, and no other model caught any
`guess_passwd` record either. We did not test *why*. One visible factor is the split, which
kept identical records together and so sent some attack variants almost entirely to the
test set: only 3 of the 53 `guess_passwd` records were left for training, and the held-out
`nmap` records are UDP probes of 100–215 bytes, a kind that barely appears in training
(where `nmap` is mostly 8-byte ICMP pings). These are also few distinct examples: the 245
`nmap` records have only 3 different triples and the 50 `guess_passwd` records 3. Only the
nine-input forest caught any nmap scans (39 of 245).

### 9.4 Classroom demonstration

On the seven-record `data/example_unlabeled.csv`, the default tree flags rows 2, 4, 6 and 7
(4 of 7, 57.1%) and the three-input forest flags 2, 6 and 7. Rows 2 and 6 have identical
inputs (0, 0, 0), so every model gives them the same label. On the 400-record held-out sample,
the four models flag 17, 17, 23 and 25 records.

### 9.5 Testing

The project has 38 Python tests, 22 + 27 + 38 verifier checks that recompute the saved
numbers, 40 page-logic tests, 54 browser tests (including 28 accessibility audits) and 19
motion checks. All of them passed on the final build; the last full browser run, after the
Streamlit dashboard was removed, gave `54 passed (10.6m)`. Earlier in the session, one full browser run found a real fault (a first
attempt at a bug fix that broke a fallback; it was undone), and in two other runs one test
timed out (a different test each time) and then passed when run again on its own; the cause
of the timeouts was not found. The file-chooser test may click a second time if the browser
sends no file dialog within 15 seconds, and reports it when it does; the final run did not
need it. Repeating the training from a fresh clone gave byte-identical results. Details and
outputs are in [FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md).

### 9.6 Model upgrade: 16 and 40 inputs (final test pending)

The four models above use 3 or 9 inputs and miss many attacks. A second study, kept separate
from them, trained two wider models. Their final test has **not** been run yet, so this
section gives no test numbers. Every place a test number will go says
**[final test result pending]**.

**Inputs.** NSL-KDD has 41 fields per record. One (`num_outbound_cmds`) is zero in every
training row, so it was dropped, leaving 40. The *full* model reads all 40 fields. The
*compact* model reads 16 chosen in advance to cover traffic volume, connection status,
content and recent-history windows: `duration_seconds`, `bytes_sent`, `bytes_received`,
`protocol_type`, `service`, `flag`, `hot`, `logged_in`, `count`, `srv_count`, `serror_rate`,
`same_srv_rate`, `dst_host_srv_count`, `dst_host_same_src_port_rate`,
`dst_host_diff_srv_rate` and `dst_host_rerror_rate`.

**Candidates.** 27 fixed settings ("trials") were tried on the 100,778 training rows only:
decision trees, random forests, extra trees, histogram gradient boosting and logistic
regression, with 16 or 40 inputs, plus the original 3- and 9-input tree and forest settings
for comparison. XGBoost, LightGBM and CatBoost were run as benchmarks only and could not be
chosen, because they need extra libraries.

**Validation.** Each trial was scored with grouped 4-fold cross-validation (seed 2026). As
in Section 7.1, rows with the same duration and byte counts stay in the same fold, so a
model is never checked on a copy of a row it learned from. Encoders and scalers were fitted
inside each fold, on that fold's training part only.

**Threshold rule.** A forest gives each record a score between 0 and 1. The upgraded models
flag a record as Suspicious when its score is **at or above** a threshold. For each trial,
every threshold from 0.01 to 0.99 was checked on the pooled out-of-fold scores. The rule,
written down before the experiments, prefers settings that meet all five targets (accuracy
≥ 90%, recall ≥ 90%, precision ≥ 85%, F1 ≥ 0.87, false-alarm rate ≤ 2%). Among those it
prefers higher recall, then higher F2, fewer false alarms and higher precision. If none
qualified, it would pick the smallest total shortfall. Accuracy alone never decides.

**Chosen models.** Both are random forests that count a missed attack twice as heavily as a
false alarm during training:

| Model | Trial | Inputs | Threshold | Trees |
| --- | --- | --- | --- | --- |
| Compact (recommended) | c23 | 16 | 0.20 | 64 |
| Full | c24 | 40 | 0.17 | 96 |

**Validation figures (optimistic, training-only estimates).** These come from training rows
only. They are optimistic because the same out-of-fold scores were used both to choose the
threshold and to measure it. They are not test results.

| Model | Accuracy | Recall | Precision | False-alarm rate |
| --- | --- | --- | --- | --- |
| Compact (c23) | 99.20% | 99.92% | 98.68% | 1.75% |
| Full (c24) | 98.93% | 99.52% | 98.59% | 1.86% |

The folds are uneven: fold 1 has 56,370 rows (80.6% attacks), the others about 14,800 each.
On fold 1 the compact model's false-alarm rate was 5.7%, above the 2% target; pooling the
folds hides this.

**Sensitivity check.** The validation was repeated with a second partition (seed 2027, same
grouping fields), without choosing again. The compact model kept a pooled recall of 99.9%,
accuracy of 99.27% and false-alarm rate of 1.59% (training-only estimates). Only the seed
changed, so this checks luck in the fold assignment, not a different kind of grouping.

**Freeze.** Before any test scoring, `artifacts/ml_v1/freeze.json` recorded the two model
files, all trial records and validation scores, the four original models' fingerprints, the
training data and the planned test. Its SHA-256 fingerprint is
`582a7eb6a2e9fe5f7fdf99a5b8178698b0e3f0e3c3e97b047ab3cb472008db5c`. Nothing it lists may
change after this point, so the test can't influence the choice.

**Final test.** The frozen models will be scored once on `KDDTest+`, NSL-KDD's separate test
file, which has not been used in any way except to check its fingerprint. This is the only
clean test. Accuracy: [final test result pending]. Recall: [final test result pending].
False alarms: [final test result pending].

The original 25,195-row held-out set (Section 9.1) will also be scored, but only as a
**retrospective** comparison. It is not a clean test, because the earlier models' mistakes
on it were studied before the compact input list was chosen. Result:
[final test result pending].

In the dashboard, the two models can be chosen in **Analyze CSV** and **Alerts**. They show
"Final test pending" instead of scores. Their example file, `data/example_ml_training.csv`,
holds 400 training records, so it shows how to use the models, not how well they work.

## 10. Limitations

- **Old, simulated data.** NSL-KDD describes 1998 military traffic. Attack styles, encryption
  and traffic volumes are different today.
- **Low recall.** The default model misses more than half of the held-out attacks; it is not
  safe as a real defence.
- **One split, one file.** The held-out set comes from `KDDTrain+` and has few attacks of some
  types and none of four. Other splits or `KDDTest+` would give different numbers.
- **Few inputs.** None of the four models, with three or nine inputs, caught any of the 50
  held-out password-guessing records. Richer inputs (such as NSL-KDD's content and
  time-window fields) were not tried.
- **Offline only.** The system labels files after the fact; it does not watch live traffic.
- **No explanation per prediction.** Feature importance describes a model overall, not why
  one row was flagged.
- **Labels are not causes.** A Suspicious label means "looks like the training attacks", not
  "this is an attack of type X".

## 11. Future work

None of these is built.

1. Evaluate on `KDDTest+` and on modern datasets such as CIC-IDS2017 (with their licences).
2. Add time-window features (connections per host per second), which NSL-KDD also offers.
3. Choose an alert threshold on validation data to trade false alarms for recall.
4. Explain single predictions, for example by showing the tree's decision path.
5. Read live flow summaries from a monitoring tool, with proper privacy safeguards.

## 12. Conclusion

We built a complete, local, tested pipeline from a public dataset to an interactive
dashboard. The main lesson is about evaluation: a careful split shows that a 96%-accurate
model still misses most attacks, and that the model chosen by validation can do worse on new
data than a simpler one. Presenting recall, false alarms and missed attack types alongside
accuracy, and refusing to claim what the model cannot know, matters as much as the model
itself.

## 13. Use of AI tools

This project was built with substantial help from AI coding assistants. The Git history
records this: many commits carry co-author lines such as `Co-Authored-By: Claude Opus 5.5`.
The development notes in the Git repository (`CLAUDE.md`, `AGENTS.md`, `PROJECT_PROGRESS.md`
and `OPUS_HANDOFF.md`) describe how OpenAI models (GPT and Codex, called "Astra" in the
notes) and Anthropic Claude models wrote, tested and reviewed code, tests and documents. The
ZIP leaves these notes out because they are working instructions for the tools, not part of
the system; they stay in the repository and can be shown on request. The four final reviews
in [FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md) were also carried out by AI reviewers, not
by people.

> **To be completed by the group before submission.** State what each member did
> themselves (for example: which stages they ran and checked, which parts they wrote or
> edited, which slides they prepared) and how the group checked the assistants' work.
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
