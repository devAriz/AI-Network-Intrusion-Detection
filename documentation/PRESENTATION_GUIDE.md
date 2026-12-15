# Presentation guide

Three ready-made formats, from shortest to longest. The slides are in
[AI_Network_Intrusion_Detection.pptx](AI_Network_Intrusion_Detection.pptx) (14 editable
slides). The live demo is in [DEMO_SCRIPT.md](DEMO_SCRIPT.md); the questions you are likely
to get are in [VIVA_GUIDE.md](VIVA_GUIDE.md).

## 1. The 30-second introduction

Use it to open the talk, to start the viva, or when someone asks "what did you build?".

> "Our project is a small, local intrusion detection system for teaching. It reads a CSV of
> network connections and labels each one Normal or Suspicious using a decision tree trained
> on the public NSL-KDD dataset. We split the data so that identical records never appear in
> both training and testing, compared the tree with a baseline and random forests, and found
> that a 96% accurate model still misses more than half of the attacks, so we report recall
> and false alarms, not just accuracy. A React dashboard, served by a small Python server on
> the same computer, shows the records in 3-D, lists the alerts and explains what each model
> catches and misses. Nothing leaves the computer."

## 2. The 3-minute demo

Follow [DEMO_SCRIPT.md](DEMO_SCRIPT.md). It is checked by an automated test
(`frontend/browser/demo-script.spec.js`), so every number it promises is what the dashboard
really shows. Start the dashboard **before** you begin talking.

## 3. The 7-minute talk (14 slides)

About 30 seconds per slide. The bold sentence is the one point the audience must remember.

| # | Slide | Time | What to say |
|---|-------|------|-------------|
| 1 | Title | 0:00 | Names (from your group's own record), course and date. Then the 30-second introduction, shortened to one sentence. |
| 2 | The problem | 0:20 | Connections leave traces; attacks leave unusual traces. **Can a small, explainable model spot them from a few basic facts, and can we present its results honestly?** |
| 3 | Objectives | 0:50 | Read the six objectives quickly; they are the structure of the talk. |
| 4 | The dataset | 1:15 | NSL-KDD, 125,973 records, 22 attack types, simulated 1998 traffic. **Public, labelled and documented, so no one's private data is used.** Citation on the slide. |
| 5 | A split that does not leak | 1:45 | One input triple (0, 0, 0) covers 48,632 records. **Identical records stay on one side**, so the test cannot be passed by memory. Training 100,778, test 25,195 (6.1% attacks). |
| 6 | The models | 2:20 | Baseline, decision tree (first question: bytes sent ≤ 28.5), random forest; 3 or 9 inputs. **Settings were chosen by 5-fold cross-validation on training data only.** |
| 7 | Results | 2:55 | Walk the table left to right for the default tree. Point out the forest's 96 false alarms and the nine-input forest's 678. |
| 8 | Accuracy is misleading | 3:30 | **96.0% accurate, yet 862 of 1,532 attacks missed.** A model that never alerts would be 93.9% accurate. |
| 9 | What it catches and misses | 4:05 | Port sweeps 450 of 451; nmap 0 of 245; password guessing 0 of 50. **Three numbers cannot describe every attack.** |
| 10 | Architecture | 4:40 | Offline: prepare → train → verify → export. Live: page → local server → `predict_csv` → model. **One prediction path for the CLI, Streamlit and the dashboard.** |
| 11 | The dashboard | 5:10 | The six views in one sentence each. (Or switch to the live demo here if time allows.) |
| 12 | Safe by design, and tested | 5:40 | 127.0.0.1 only, uploads never stored, only trusted models. 32 Python tests, 87 verifier checks, 33 page tests, 48 browser tests including 28 accessibility audits. |
| 13 | Limitations and future work | 6:15 | Old simulated data, low recall, one split, offline only. Next: KDDTest+, time-window features, a tuned threshold, explanations per prediction. |
| 14 | Conclusion | 6:45 | **The evaluation design mattered as much as the model.** Thank the audience and invite questions. |

## Delivery tips

- **Rehearse with a timer**, twice. If you run long, shorten slides 3 and 11, never 8.
- **Point, don't read.** Each slide has few words on purpose; the table on this page is for
  you, not for the screen.
- **Say numbers the same way every time** ("670 of 1,532", not "about 44%" on one slide and
  "670" on another).
- **Hand over cleanly** between speakers ([GROUP_RESPONSIBILITIES.md](GROUP_RESPONSIBILITIES.md)
  suggests one hand-over per question: data → model → API → dashboard).
- **If the demo fails**, stay calm, press F5 or restart `start_dashboard.cmd`, and use the
  screenshots on slide 11 instead.
- **When you don't know an answer**, say what you would check and in which file. Examiners
  value that more than a guess.
