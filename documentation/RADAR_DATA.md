# Attack Radar | Recorded port scans

This is a local research demonstration with recorded laboratory traffic. A row
describes a completed flow. An alert is an estimate, never proof of an intrusion.
The scope is normal traffic and port scanning. Do not present this experiment
as a test of DDoS, other attacks, or a live network.

## Provenance and terms

The [Canadian Institute for Cybersecurity, University of New Brunswick](https://www.unb.ca/cic/datasets/ids-2017.html)
released CIC-IDS2017. Its licence section makes the data available for research
and asks users to cite the paper below. The [2021 correction](https://intrusion-detection.distrinet-research.be/WTMC2021/tools_datasets.html)
points to the [CNS 2022 revision](https://intrusion-detection.distrinet-research.be/CNS2022/).
We use that [research download](https://intrusion-detection.distrinet-research.be/CNS2022/Dataset_Download.html)
with corrected labels and UTC timestamps. The authors give researchers instructions
for using these files. We found no separate standard open licence or general
redistribution grant there, so do not read this repository as permission from them.

This repository includes files made from the corrected data: the development table and
replay clip in `data/prepared/cicids2017/`, the models and results in `artifacts/radar_v1/`
and the Live Monitor model in `artifacts/live_v1/`. It does not include the original
archive. **We will remove these files if the authors ask.**

Please cite the original CIC-IDS2017 paper (1) and both papers behind the corrected version
from the DistriNet group at KU Leuven (2 and 3).

1. Iman Sharafaldin, Arash Habibi Lashkari and Ali A. Ghorbani (2018).
   *Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization*.
   ICISSP.
2. Gints Engelen, Vera Rimmer and Wouter Joosen (2021).
   *Troubleshooting an Intrusion Detection Dataset: the CICIDS2017 Case Study*.
   IEEE Security and Privacy Workshops, pp. 7–12.
3. Lisa Liu, Gints Engelen, Timothy Lynar, Daryl Essam and Wouter Joosen (2022).
   *Error Prevalence in NIDS datasets: A Case Study on CIC-IDS-2017 and CSE-CIC-IDS-2018*.
   IEEE CNS, pp. 254–262.

## Input checksums

[Download CICIDS2017_improved.zip](https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/CICIDS2017_improved.zip)
to `data/raw/cicids2017/`. Leave it zipped. The scripts verify the entire
343,549,013-byte archive before use. Only the two named CSVs are used. Each CSV
hash covers the original decompressed bytes.

| File | SHA-256 |
| --- | --- |
| CICIDS2017_improved.zip | `97fdb91d339e2d8cf5627f981b831e5e7e400b981c58181c451a38fd03c48883` |
| thursday.csv | `78a4d11eaf473d099e30e71ddb01e0f38218e844c0a9cdd36602145d674af482` |
| friday.csv | `ebd499e6f23bd59f9cb81bec28178491b02b925fa5640a24215c9437d79482d0` |

Friday stayed unopened inside the checked archive until the single test, which ran
after the model and settings were fixed. That run recorded its individual checksum.

## Scope and cleaning

Use the [documented scan rounds, section 11.3](https://intrusion-detection.distrinet-research.be/CNS2022/CICIDS2017.html)
to select Thursday 6 July 2017, 16:30–19:30 UTC for development and Friday
7 July, 16:30–18:45 UTC for the final test. The end times are exclusive.
The Friday window covers the two scan rounds and ends before DDoS.
Only BENIGN and port scan labels qualify. Exclude all attempted and other
attacks to avoid treating ambiguous or unrelated flows as normal.

Run this from the project root to check the development data only.

```powershell
.\.venv312\Scripts\python.exe radar_data.py
```

Each row is charged to the first applicable rule in the order below. Check
all exported cells for missing or infinite values before choosing the window.
The exact duplicate check compares all remaining parsed fields except the
export row number `id`, including timestamps and endpoints. Independent
connections can legitimately have identical behaviour. Cross-period checks
for identical model inputs are separate.

| Rule in order | Thursday |
| --- | ---: |
| Raw records | 362,076 |
| Missing or blank | 0 |
| Infinite | 1 |
| Invalid timestamp or duration | 0 |
| Outside start window | 167,643 |
| Other labels or attempts | 80 |
| Exact repeats | 0 |
| Retained before splitting | 194,352 |

Thursday retained 122,585 BENIGN and 71,767 Infiltration - Portscan flows.

## What the model can see

The ordered allowlist in `radar_features.py` contains only statistics available
from the corrected CICFlowMeter **when the flow ends**. The model learns from
individual flows. It cannot count how many ports a host contacted.

| Inputs | Purpose |
| --- | --- |
| Flow Duration | Elapsed microseconds within one connection. Short probes can finish quickly. Timing may also reflect the lab network. |
| Total Fwd Packet, Total Bwd packets | Packet counts show whether traffic went both ways. |
| Total Length of Bwd Packet, Fwd Act Data Pkts | Response bytes and number of forward data packets distinguish exchanges from probes with little data. |
| Fwd RST Flags, Bwd RST Flags | Direction of resets can show which side rejected or stopped an exchange. |
| FIN, SYN, PSH, ACK and URG Flag Count | TCP setup, data and closing behaviour, including unusual flag combinations. These can also fingerprint the scanner. |

Everything else is excluded.

- Row number, Flow ID, both IPs, source port and time can reveal the machine,
  capture order or attack schedule. Time only controls splitting and replay.
  **Destination port** is observable but the chosen services and firewall rules
  can give away this lab exercise. Both ports stay out.
- Label and Attempted Category encode the answer. They only select the scope
  and provide ground truth. No day, split, offset or attack name enters the model.
- Omit forward byte totals and maximum lengths specifically used by the authors
  in Thursday labelling exceptions. Omit other packet size statistics, overall
  RST count, subflow and bulk summaries, ratios and rates to limit redundant
  measurements and avoid undefined rates on zero-duration flows.
- Omit initial TCP windows, headers and segment sizes because they can identify
  a host or its operating system. Protocol, ICMP fields and rare congestion
  flags can reveal the traffic mix. Extra TCP timing, packet intervals, active
  and idle statistics could learn capture conditions or session timing.
  Flow duration already describes elapsed time.

## Time split and leakage checks

`radar_split.py` requires both the first packet and the estimated last
packet (start + Flow Duration) to fall within one period. It leaves ten
minutes unused between training and validation. The final day comes from a
different capture with different scan rounds. No random row split is used.

| Period (UTC, exclusive end) | Normal | Port scan | Total |
| --- | ---: | ---: | ---: |
| Thu 16:30–17:50 train | 49,827 | 2,974 | 52,801 |
| Thu 18:00–19:30 validation | 55,213 | 26,115 | 81,328 |
| Thu combined for final fit | 105,040 | 29,089 | 134,129 |

After the initial cleaning, Thursday lost 85 normal flows ending at or
after 19:30 and 9,764 normal flows in the gap or crossing a boundary.
A second check compares the 12 inputs at the precision used by the trees
(float32), ignoring the labels. It removed 7,696 normal and 42,678 scan
flows from validation whose inputs appeared in training. The same rule
excluded Friday inputs seen in either Thursday set. This measures
performance on previously unseen input combinations. It changes the class
mix and may remove common, legitimate patterns. Results cannot describe
unfiltered traffic. Similar flows within a session remain correlated.

Run once before freezing, from the repository root.

```powershell
.\.venv312\Scripts\python.exe radar_split.py
```

The compressed development table `data/prepared/cicids2017/development.csv.gz`
contains only the 12 inputs, label and partition. Its SHA-256 is
`6d9d72c43b0766c1f74617d0f03d3e21db94d5b8a7bfa149efd620d509b5b7b6`.
See `artifacts/radar_v1/development.json` for the recorded time limits and counts.

## Choosing the model before opening Friday

Six candidates use a fixed seed of 42 and class-balanced training weights.
For each of a decision tree and a 48-tree random forest, try (maximum depth,
minimum leaf size) of (4, 20), (8, 5) and (12, 2). Try alert cutoffs from
0.05 to 1.00 in steps of 0.05 on the later Thursday session. Count a score
equal to the cutoff as an alert.

Prioritize recall subject to at most 1% false alarms on validation. This
budget is a demonstration choice. If no candidate qualifies, minimize the
excess first. Break recall ties by lower false-alarm rate, then by the cutoff
closest to 0.50, then by trial order. Refit only the winning settings on both
Thursday partitions. The cutoff stays fixed. A refit can change the score
distribution and the validation budget cannot guarantee a future rate.
Scores from balanced trees reflect votes or weighted leaves. They are uncalibrated.

The following are historical steps for a fresh experiment. The saved run
must stay locked. Only use the read-only checks below.

```powershell
.\.venv312\Scripts\python.exe radar_checks.py
.\.venv312\Scripts\python.exe radar_train.py
```

`artifacts/radar_v1/freeze.json` includes all 120 validation trials, chosen
settings, input order, cutoff, environment versions and SHA-256 checksums.
Python and JSON text digests normalize CRLF to LF. Binary digests use exact
bytes. The bundle in `artifacts/radar_v1/model.joblib` is trusted only
after the hash check. Never load uploads as bundles.

A clean Git commit must contain the freeze, sources, model, development
table and report before testing. The one-time command writes
`artifacts/radar_v1/test_started.json` exclusively before accessing Friday.
All calculations and replay selection after scoring use the same saved rows
and probabilities in `artifacts/radar_v1/test_scores.npz`. Do not delete
the marker or run the test again.

### Clip rule fixed before testing

Use the busiest ten seconds relative to the preceding thirty seconds,
measured as the increase in the number of labelled scans. Break ties at
the first second. Skip a window if the sample would contain only one class.
Start the 180-second clip 40 seconds before that point,
clamped to the available range. Keep up to 20 evenly spaced records in
completion order in each second, without using predictions. Offset zero
is the first retained flow. Milliseconds are rounded down. Preserve CSV
order for ties. The clip shows an attack on purpose. Its class mix and
performance do not estimate the test metrics.

### Safe checks

Run these in Windows PowerShell at the project root. The tests use synthetic
data. The other commands read the saved run without training or classifying.

```powershell
.\.venv312\Scripts\python.exe radar_checks.py
.\.venv312\Scripts\python.exe -c "from radar_evaluate import verify_freeze; b = verify_freeze(); print(b['features'], b['threshold'])"
Get-Content -Raw .\artifacts\radar_v1\test_results.json
Get-Content -Raw .\artifacts\radar_v1\replay.json
```

## Frozen decision and validation result

The selected random forest has 48 trees, maximum depth 12 and minimum
leaf size 2. The rule is **alert when the class 1 score is at least 0.25**.
This is the validation result used to choose settings before refitting.

| Thursday validation | Value |
| --- | ---: |
| Accuracy / majority baseline | 99.39% / 67.89% |
| Precision / recall / F1 | 99.51% / 98.59% / 99.05% |
| False alarms | 126 of 55,213 (0.2282%) |
| True negatives / false positives | 55,087 / 126 |
| False negatives / true positives | 369 / 25,746 |

**Why a score over 99% can mislead.** Scripted scans can produce almost the
same combinations of flags, packet counts and response times repeatedly.
The forest may recognize a lab scanner or network setup. Removing exact
matches cannot remove all such shortcuts. Validation helped choose this
model, so only the separate Friday run is the final test.

### Frozen checksums

| File | SHA-256, LF for text |
| --- | --- |
| `radar_data.py` | `5eac10e994e14ef95f690d57196f9112d984e5e0255691001cccae38026d783e` |
| `radar_features.py` | `d001c0f286e7c4877f24129752a0d7e08beb73a336c5d974eae17694b1a15a36` |
| `radar_split.py` | `558a122affe0d4841a6ec4ac55e2650ea444e0cb15538e4cd59e4dcacaa41423` |
| `radar_train.py` | `eaac45c37757d7cb147cce40ec2cce96163cf9ab1f75b07d170d4d07916d12d0` |
| `radar_evaluate.py` | `df9b1452fa05a37653f6bfc1fadac449dc9eb8ec9567418599584e48756a7561` |
| `radar_replay.py` | `a99ccbb5060448f5b6349dace3189da4906f7dbc73670522bb3f2faa1e3e41b2` |
| `radar_checks.py` | `c3fd701d8853d3e8c5a2466e3254b46c28e5ed20987a34eb90a1f005d793d9cc` |
| `artifacts/radar_v1/development.json` | `44e5df9438f99645ad8cc7e85890f363dfe7efb44b02587e6d07fc4b36bdaea5` |
| `artifacts/radar_v1/model.joblib` | `2f7951d5a0061ae8a20a687f117eb0d007ee8b1780651cf5fb676568f17b89e3` |
| `artifacts/radar_v1/freeze.json` | `3a9ed55853649cc4f7026899854ecd16e924a2eaee4d57c7516a940f6fd57fc2` |

## One final test on Friday 7 July 2017

The frozen revision was `46c389f7e567a8b444021ee743eb7bf6dc0fd7bd`. The only scoring command
was `.\.venv312\Scripts\python.exe radar_evaluate.py --test-once`. It has already
run. Use the saved report and scores. No settings changed after testing.

### Friday cleaning and split

| Rule in order | Rows |
| --- | ---: |
| Raw records | 547,557 |
| Missing or blank | 0 |
| Infinite | 0 |
| Invalid timestamp or duration | 0 |
| Outside start window | 291,638 |
| Other labels or attempts | 1,686 |
| Exact repeats | 0 |
| Retained before splitting | 254,233 |

- 19 normal flows ended at or after the cutoff.
- 152,852 scans and 16,247 normal flows matched Thursday input vectors and were excluded.

The held-out set has **85,115 flows** from 16:30–18:45 UTC, with 78,901
normal (92.70%) and 6,214 scans (7.30%).

| Metric | Friday test |
| --- | ---: |
| Accuracy | 97.8993% |
| Majority-class baseline | 92.6993% |
| Precision | 98.9602% |
| Recall | 71.9826% |
| F1 | 83.3426% |
| False alarms | 47 / 78,901 (0.0596%) |

| Actual class | Predicted Normal | Predicted Suspicious |
| --- | ---: | ---: |
| Normal | 78,854 (TN) | 47 (FP) |
| Scan | 1,741 (FN) | 4,473 (TP) |

| Attack type in the source | Caught | Total | Detection rate |
| --- | ---: | ---: | ---: |
| Portscan | 4,473 | 6,214 | 71.9826% |

**What to say in the viva.** The forest missed 1,741 of 6,214 scans.
Always predicting normal would already give 92.70% accuracy. Recall fell
from 98.59% on validation to 71.98% on the new day. The predeclared
overlap check excluded 96.09% of Friday's 159,066 eligible scans. Those
were separate flows whose 12 measurements matched Thursday examples.
This is a deliberately restricted test of unfamiliar patterns in one lab.
It cannot tell us the detection rate across the full capture or a real
deployment. No final-test metric here exceeded 99%.

| File | SHA-256, LF for text |
| --- | --- |
| `artifacts/radar_v1/test_started.json` | `451e0dc21e9a7ed6ea4c74e761d363f9e3c78a1b7a418012eefebb7ed5f4b818` |
| `artifacts/radar_v1/test_scores.npz` | `c37353fff4c466d3c0c69916052ff65a87deb202bd077a26619896a5f98c531b` |
| `artifacts/radar_v1/test_results.json` | `57bd29a7c192938fa0e20c68b16418fab10a80554304b9adc2e64fc322fe0632` |

## Files for the replay engine

The frozen CSV exporter ran once from the project root with
`.\.venv312\Scripts\python.exe radar_replay.py`. It used only the cached
Friday rows. There is no player or UI in this step.

- Read `data/prepared/cicids2017/replay_stream.csv` in file order. Its 2,283
  records span **177.762 seconds**. Expect 1,041 normal flows and 1,242 port
  scans, with scans from 38.479 s to 143.666 s and up to 20 scans in a second.
  The cached decisions flag 949 scans and zero normal rows in this selected
  clip. The complete Friday test above is the performance measure.
- `offset_ms` is the elapsed time from the first sampled completion.
  `true_label` is Normal or Suspicious. `attack_type` is BENIGN or Portscan.
  These three columns are for scheduling and checking answers only.
- Read `artifacts/radar_v1/freeze.json` for `features` in exact order,
  `model_sha256` and `threshold`. Verify the local file
  `artifacts/radar_v1/model.joblib` against the pinned digest before loading.
  The joblib dictionary contains `model`, `features`, `positive_class`,
  `labels` and `threshold`. Pass a named table of the 12 numeric inputs
  through `radar_features.features`. Use the model's `predict_proba`
  column for class 1 (Suspicious). Alert at **score >= 0.25**. A default
  class prediction can apply a different cutoff.
- `artifacts/radar_v1/replay.json` records the clip checks and source hash.
  All rows, feature values, labels and offsets were compared with the saved
  Friday sample, without another prediction pass.

| File | SHA-256, LF for text |
| --- | --- |
| `data/prepared/cicids2017/replay_stream.csv` | `b9c94a2b9d7cb056fbf83c7bc10c83e28f7c36522236e4b8e9eeda852a6a62da` |
| `artifacts/radar_v1/replay.json` | `97f3d2bc177f5a2d2a2a08d05acc0a57d09258d0564876d8a667cd67f6cd6202` |
