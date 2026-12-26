# AI-Based Network Intrusion Detection System: Project Report

*First-semester group project, December 2026*

## Summary:

This project reads records of network connections from a CSV file and labels each one **Normal** or
**Suspicious**. It runs offline on one laptop. A label is an estimate that a person must review. It
is never proof of an attack.

We trained models on NSL-KDD, a public dataset. Our first model was a small decision tree with three
inputs. On held-out training data it was 96.03% accurate, but it caught only 670 of 1,532 attacks.
This taught us that accuracy alone can be misleading.

We then trained a random forest with 16 inputs. On KDDTest+, our only clean test, it caught 10,336 of
12,833 attacks (**80.54% recall**) with **84.66% accuracy**. It also raised 962 false alarms among
9,711 normal records (**9.91%**). It caught more attacks than the tree but raised more false alarms.
**No model reached both 90% recall and 90% accuracy.**

## The problem:

Every network connection leaves a record: how long it lasted, how much data was sent and how much
came back. Attacks often leave unusual records. In a *port scan*, for example, one computer tries
many ports on another to see which ones answer.

A person cannot read thousands of records by hand. An *intrusion detection system* (IDS) helps by
pointing to the records that look wrong. Many such systems use rules written by experts. *Machine
learning* takes another path. It finds patterns in examples that already have the right answer.

Our question was: **how many attacks can we catch from a few basic facts, and what happens to false
alarms when we add more inputs?**

We set three rules for ourselves:

- The program must run on an ordinary Windows laptop without internet access.
- It must not save the files that people give it.
- It must not claim more than the model knows. It never invents an attack name or a severity for a
  user's own rows.

The main project labels records from CSV files. It does not scan networks or block connections. The
code also includes an experimental Live Monitor that watches live traffic. It is still being tested.

## The data:

**NSL-KDD** [2] is published by the Canadian Institute for Cybersecurity. It is a cleaned version of
the older KDD Cup 1999 data. Tavallaee et al. [1] made it because repeated records in the old data
made results look too good. The traffic was simulated on a military network in 1998. Its licence
allows sharing if the dataset and the paper are cited.

| File | Records | Normal | Attacks | How we used it |
|---|---:|---:|---:|---|
| `KDDTrain+` | 125,973 | 67,343 | 58,630 | Training and choosing models |
| `KDDTest+` | 22,544 | 9,711 | 12,833 | One final test |

The training file names 22 attack types [3]. We turned all of them into one label, Suspicious. The
attack name is never an input.

### Splitting the training file:

We kept about 20% of `KDDTrain+` aside to check our first models. There was one trap. Many records
have exactly the same duration, bytes sent and bytes received. The largest group, all zeros, has
48,632 records. If copies of one record are in both parts, a model can score well by remembering
them.

So we kept identical records together. We listed the 42,355 different combinations, shuffled them
with a fixed seed of 42, and moved whole groups until the held-out part had at least 20% of the
records.

| Part | Records | Normal | Attacks |
|---|---:|---:|---:|
| Training | 100,778 | 43,680 | 57,098 (56.7%) |
| Held-out | 25,195 | 23,663 | 1,532 (6.1%) |

The largest attack groups went into the training part, so the held-out part is mostly normal. This
matters for the lesson about accuracy below.

## Model 1, a decision tree with three inputs:

A *decision tree* is a list of yes/no questions. Each answer leads to another question until the row
reaches an end point, called a *leaf*, which holds the label.

Our tree reads three inputs: `duration_seconds`, `bytes_sent` and `bytes_received`. Its first
question is always "is bytes sent at most 28.5?". It asks at most six questions and has 51 leaves.
Each leaf holds at least 20 training records. We chose these limits so that the tree stays small
enough to explain. We trained it with scikit-learn [4]. It is the default model in the dashboard.

### Why was this flagged:

The dashboard can show the exact path that one alert took through this tree. The program reads the
path from the saved model with scikit-learn's `decision_path`, so no reason is invented. For row 7 of
our example file it shows:

1. Bytes sent 1,032 is more than 28.5
2. Bytes sent 1,032 is more than 519.5
3. Bytes received 0 is at most 168
4. Bytes sent 1,032 is at most 1,518
5. Bytes sent 1,032 is more than 1,031
6. Bytes sent 1,032 is at most 1,070.5

The path ends at a leaf labelled Suspicious. All 1,999 training records that reached this leaf were
attacks.

Not every leaf is so clear. Row 2 has zero in all three inputs. Its leaf holds 48,632 training
records: 45,449 attacks and 3,183 normal. The tree calls every such row Suspicious, so it will be
wrong about some of them.

This explains the model's rule. It does not prove an attack. We offer it only for this tree. A forest
combines many trees and has no single path to show.

## Why accuracy misleads:

We count Suspicious as the positive answer. Every prediction is then one of four kinds. This is what
the tree did on the 25,195 held-out records:

| | Predicted Normal | Predicted Suspicious |
|---|---:|---:|
| **Really normal** | 23,526 correct | 137 false alarms |
| **Really an attack** | 862 missed | 670 caught |

From these counts we calculate four measures:

- **Accuracy** is the share of all records labelled correctly: (23,526 + 670) ÷ 25,195 = **96.03%**.
- **Recall** is the share of attacks caught: 670 ÷ 1,532 = **43.73%**.
- **Precision** is the share of alerts that were attacks: 670 ÷ 807 = **83.02%**.
- **False-alarm rate** is the share of normal records flagged by mistake: 137 ÷ 23,663 = **0.58%**.

The accuracy looks excellent, yet the tree missed more than half of the attacks. The reason is that
almost all of these records are normal. A program that always answers Normal would score 93.92% and
catch nothing.

For this reason we always report recall and false alarms next to accuracy.

These records are **not** our final test. We studied the tree's mistakes on them before we chose the
inputs of the second model. We therefore call this result *retrospective* and use it only as an
example.

## Model 2, a random forest with 16 inputs:

A *random forest* [5] trains many trees on different random samples of the data and averages their
scores. Our recommended forest has 64 trees and reads 16 inputs:

| Group | Inputs |
|---|---|
| Traffic volume | `duration_seconds`, `bytes_sent`, `bytes_received` |
| Connection details | `protocol_type`, `service`, `flag` |
| Content | `hot`, `logged_in` |
| Recent activity | `count`, `srv_count`, `serror_rate`, `same_srv_rate`, `dst_host_srv_count`, `dst_host_same_src_port_rate`, `dst_host_diff_srv_rate`, `dst_host_rerror_rate` |

The last group is the biggest change. It describes what other connections were doing, for example how
many went to the same service. The three-input tree sees each connection alone.

### Choosing the model:

We compared 27 training runs using only the 100,778 training records. We divided these into four
parts, trained on three and checked the fourth, and repeated this for each part. Identical records
stayed in the same part.

A forest gives a score from 0 to 1. The *threshold* is the lowest score that raises an alert. We
tried 99 thresholds and chose **0.20**. A low threshold catches more attacks but flags more normal
records. During training we also made each attack count twice as much as a normal record.

On the training data this forest reached 99.92% recall. We do not present that as a result, because we
used the same scores to choose the threshold. The clean test below shows how different new data can
be.

Before the final test we saved the models, the threshold and the test plan with digital fingerprints.
We ran the test once, on 17 December 2026, and changed nothing afterwards.

## Results on the clean test:

`KDDTest+` was not used to train or choose any model. It is our only clean test. It has 22,544
records: 12,833 attacks and 9,711 normal.

| Model | Accuracy | Precision | Recall | False alarms | False-alarm rate | Attacks caught |
|---|---:|---:|---:|---:|---:|---:|
| Decision tree, 3 inputs (default) | 81.52% | 96.71% | 69.91% | 305 | 3.14% | 8,972 |
| Random forest, 3 inputs | 82.10% | 97.00% | 70.74% | 281 | 2.89% | 9,078 |
| Decision tree, 9 inputs | 82.58% | 96.88% | 71.70% | 296 | 3.05% | 9,201 |
| Random forest, 9 inputs | 79.93% | 91.28% | 71.58% | 878 | 9.04% | 9,186 |
| **Random forest, 16 inputs (recommended)** | **84.66%** | **91.49%** | **80.54%** | **962** | **9.91%** | **10,336** |

The three models in the middle were steps between the tree and the final forest. The nine-input
models add protocol, service, connection flag and three other basic fields.

### What the results mean:

**The 16-input forest catches the most attacks.** It found 1,364 more than the default tree.

**It pays for this with false alarms.** It raised 657 more than the tree. Almost one normal record in
ten was flagged. In a busy network, a person would have to check many harmless connections.

**No model reached our goal** of 90% recall and 90% accuracy together.

**More inputs did not always help.** The nine-input forest caught fewer attacks than the nine-input
tree and raised almost three times as many false alarms.

So we do not say that the forest is simply better. It makes a different trade. If missing an attack is
worse, the forest is the better choice. If false alarms are worse, the simple tree is easier to live
with and to explain.

## The dashboard and live demo:

The dashboard is a web page that runs on the same laptop. This is what happens to a file:

```
CSV file -> web page -> serve_dashboard.py -> predict_csv.py -> saved model -> labels
```

`predict_csv.py` checks every value before the model sees it. If one is wrong, the whole file is
refused with a message such as "Data row 2, column 'bytes_sent' has '-20'". The command line uses the
same code, so both give the same answers.

The ZIP version has six pages:

- **Overview** shows example records on a chart.
- **Analyze CSV** labels a file.
- **Alerts** lists the flagged rows and explains them for the default tree.
- **Attack Statistics** shows which attack types the original models caught or missed.
- **Model Performance** shows the results.
- **About the Model** describes how the system works.

The server listens only on `127.0.0.1`, which means this computer. It accepts CSV files up to 20 MiB
and 100,000 lines. It keeps them in memory and never saves them. It loads only our own six saved
models. The [system architecture](SYSTEM_ARCHITECTURE.md) gives the details.

### Optional Attack Radar:

The full project also has a page called **Attack Radar**. It replays recorded traffic from another
public dataset, CIC-IDS2017 [7], using corrected files [8, 9]. A separate random forest judges each
connection as it appears. It detects **port scans only**, and it is not a live network.

On its own full test it caught 4,473 of 6,214 port scans (71.98% recall) and raised 47 false alarms
among 78,901 normal connections (0.06%). These numbers come from different data, so they cannot be
compared with the NSL-KDD table.

The model and the recorded traffic are in our GitHub repository, with credit to the authors. We will
remove them if the authors ask. The submission ZIP does not include them.

## Testing:

We repeated the checks on 24 December 2026:

- All 115 Python tests passed.
- The three checkers for the original models passed 22 of 22, 27 of 27 and 38 of 38 checks.
- `verify_ml.py` recalculated every final score from the saved predictions and found no difference.
- All 52 page-logic tests and all 67 browser tests passed. The browser tests include automatic
  accessibility checks against WCAG 2.2 [6].

The [test summary](TEST_SUMMARY.md) lists each command. These tests show that the software works as
planned. They do not show that it would detect attacks on a real network.

## Limitations:

- **The data is old and simulated.** It describes traffic from 1998. Networks and attacks have
  changed, so we cannot claim that these results hold today.
- **The best recall still leaves many misses.** The forest missed 2,497 of 12,833 attacks. It caught
  only 12 of 1,231 password-guessing records (`guess_passwd`) and none of the 293 `mailbomb` records.
- **Many false alarms.** The forest flagged 9.91% of normal records. During training we aimed for at
  most 2%.
- **New attack types are harder.** The forest caught 74.49% of attacks whose type was not in its
  training records, compared with 83.04% of attack records from types it had seen.
- **The clean test is not perfectly separate.** Of its 22,544 rows, 9,953 have the same duration and
  byte counts as some training record. Of these, 580 match a training record in every field, including
  the label. We did not measure how much this overlap changes the results.
- **Accuracy and precision depend on the mix of records.** Attacks are 6.1% of the held-out part but
  56.9% of the clean test, so the two should not be compared directly.
- **The main project uses only recorded files.** It labels records from CSV files, and a label cannot
  tell what caused a connection. The experimental Live Monitor, which watches live traffic, is still
  being tested. This report gives no results for it.

## Future work:

1. Test on newer data that was collected separately.
2. Keep whole attack types out of training to measure how well the model finds unknown attacks.
3. Look for ways to reduce false alarms, then check them on a new test set that nobody has studied.

## Conclusion:

We wanted to know how many attacks a small model can catch from basic connection facts. The
three-input tree caught 69.91% of attacks on the clean test, and it can explain every decision. The
16-input forest caught 80.54%, but its false-alarm rate rose from 3.14% to 9.91%.

The main lesson is about measuring. A model that was 96.03% accurate missed more than half of the
attacks in our example. Recall and false alarms show what accuracy hides. Even then, an alert is only a
reason to look more closely.

## Group contributions:

The table in [GROUP_RESPONSIBILITIES.md](GROUP_RESPONSIBILITIES.md) is **to be completed by the
group** before submission.

## Use of AI tools:

AI coding assistants gave substantial help with this project: OpenAI Codex, Anthropic Claude Code and
Google Antigravity. The Git history records their use.

> **To be completed by the group before submission.** State what each member did, what the assistants
> did and how the group checked their work. Follow the module's policy on AI use. Do not submit the
> report with this paragraph unchanged.

## References:

1. M. Tavallaee, E. Bagheri, W. Lu and A. A. Ghorbani, "A Detailed Analysis of the KDD CUP 99 Data
   Set," in *Proc. IEEE Symposium on Computational Intelligence for Security and Defense Applications
   (CISDA)*, 2009.
2. Canadian Institute for Cybersecurity, "NSL-KDD dataset," University of New Brunswick.
   https://www.unb.ca/cic/datasets/nsl.html
3. KDD Cup 1999 task description and attack categories (`training_attack_types`), UCI KDD Archive.
   http://kdd.ics.uci.edu/databases/kddcup99/task.html
4. F. Pedregosa et al., "Scikit-learn: Machine Learning in Python," *Journal of Machine Learning
   Research*, 12, pp. 2825–2830, 2011.
5. L. Breiman, "Random Forests," *Machine Learning*, 45(1), pp. 5–32, 2001.
6. W3C, *Web Content Accessibility Guidelines (WCAG) 2.2*, 2023.
7. I. Sharafaldin, A. Habibi Lashkari and A. A. Ghorbani, "Toward Generating a New Intrusion Detection
   Dataset and Intrusion Traffic Characterization," *ICISSP*, 2018.
8. G. Engelen, V. Rimmer and W. Joosen, "Troubleshooting an Intrusion Detection Dataset: the CICIDS2017
   Case Study," *IEEE Security and Privacy Workshops*, pp. 7–12, 2021.
9. L. Liu, G. Engelen, T. Lynar, D. Essam and W. Joosen, "Error Prevalence in NIDS Datasets: A Case
   Study on CIC-IDS-2017 and CSE-CIC-IDS-2018," *IEEE CNS*, pp. 254–262, 2022.
