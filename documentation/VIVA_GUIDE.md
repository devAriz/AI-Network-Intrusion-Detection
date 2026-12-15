# Viva guide

A *viva* is the oral examination of a project. This guide gives a 30-second introduction, a
map of the key files, and 66 practice questions with short, accurate answers. Every number
is taken from the saved results (see [PROJECT_REPORT.md](PROJECT_REPORT.md) and
[FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md)).

**How to practise:** cover the answer, say yours out loud, then compare. Answer in your own
words; examiners notice memorised text. If you don't know, say what you *would* check and
where (file and function names below).

## The 30-second introduction

> "Our project is a small, local intrusion detection system for teaching. It reads a CSV of
> network connections and labels each one Normal or Suspicious using a decision tree trained
> on the public NSL-KDD dataset. We split the data so that identical records never appear in
> both training and testing, compared the tree with a baseline and random forests, and found
> that a 96% accurate model still misses more than half of the attacks, so we report recall
> and false alarms, not just accuracy. A React dashboard, served by a small Python server on
> the same computer, shows the records in 3-D, lists the alerts and explains what each model
> catches and misses. Nothing leaves the computer."

## Key files and functions

| File | Key functions | One-line purpose |
|------|---------------|------------------|
| `check_csv.py` | `main` | Stage 1: required columns, preview, row count |
| `prepare_data.py` | (main conversion loop) | NSL-KDD → 3-input CSV, counts exclusions |
| `prepare_extended.py` | | Adds the six other basic fields |
| `train_model.py` | `grouped_split`, `confusion_matrix` | Seed-42 grouped split; trains the default tree |
| `train_compare.py` | `assign_folds`, `make_model`, `validation_scores` | 5-fold grouped CV; trees and forests, 3 and 9 inputs |
| `predict_csv.py` | `read_rows`, `parse_value`, `predict`, `load_model`, `validate_model`, `decode_upload` | One shared prediction path for CLI, Streamlit and the server |
| `model_catalog.py` | `MODELS`, `EXAMPLES` | The only models and examples the server may use |
| `serve_dashboard.py` | `analyze`, `DashboardHandler.do_POST`, `LocalServer` | Local API and page server |
| `export_overview_data.py` | `build`, `attack_stats` | Writes `overview.json` for the dashboard |
| `verify_*.py` | | Recompute every saved number |
| `frontend/src/App.jsx` | | Routes between the six views and keeps their state |
| `frontend/src/useAnalyzeState.js` | | Upload, model choice and late-answer protection |
| `frontend/src/components/PredictionCube.jsx` | | The 3-D prediction field |
| `frontend/src/fieldLayout3d.js` | `layoutCube`, `makeProjector` | 3-D positions and projection maths |

---

## A. Beginner programming (1–6)

**1. What is a CSV file?**
A plain-text table: one record per line, values separated by commas, with a header line that
names the columns. Excel can open and save it.

**2. Why check the file before using it?**
A missing column or a typing mistake would otherwise crash the program or, worse, produce
wrong answers silently. `check_csv.py` and `read_rows` stop with a message that names the row
and column, and nothing is written.

**3. What is an exit code?**
A number a program returns when it ends: 0 means success, anything else means failure. Our
scripts return 1 on an input error, so other scripts and tests can detect failures.

**4. What does "standard library only" mean for Stages 1–2?**
Only modules that come with Python (such as `csv` and `hashlib`), so the first stages run on
any Python installation without installing packages.

**5. Why is the code split into many small files?**
Each file has one job (prepare, train, predict, serve), so it can be tested and explained
separately. The prediction logic exists once, in `predict_csv.py`, and everything else reuses it.

**6. What is Git used for here?**
To save checkpoints of the project with messages, see exactly what changed, and push the
history to GitHub. We never force-push or delete history.

## B. Python (7–12)

**7. What is a virtual environment and why use one?**
A private copy of Python inside the project folder (`.venv312`) with its own packages. It
keeps the exact versions we tested (`requirements.txt`) without changing the computer's main
Python.

**8. What is `joblib` used for?**
Saving a trained model to a file and loading it again. The original Stage 3 file holds the
tree itself; the Stage 6 files hold a small dictionary (format name, model name, input list,
allowed text values and the model). `validate_model` checks either kind before use.

**9. Why is loading a `.joblib` file from a stranger dangerous?**
Loading it can run code hidden in the file (it uses Python's *pickle*). That is why the
server only loads the four model files listed in `model_catalog.py` and never accepts a model
upload.

**10. What are exceptions, and how do you use them?**
Errors that stop normal flow unless caught. `predict_csv.py` raises `InputError` for problems
in the user's file and `ModelError` for a broken model file, so the server can answer
"fix your file" (400) differently from "this model is unavailable" (503).

**11. How does the program handle a file that is not UTF-8?**
`decode_upload` tries to decode the bytes as UTF-8 (allowing the BOM Excel adds) and, if that
fails, stops with "the file is not valid UTF-8 text. Save it as 'CSV UTF-8'."

**12. How do you know the scripts are correct?**
Automated tests: 32 Python `unittest` tests, three verifier scripts (22, 27 and 38 checks)
that recompute every saved number, 33 page-logic tests and 47 browser tests.

## C. Machine learning basics (13–19)

**13. What is supervised learning?**
Learning from examples that already have the right answer (here, each NSL-KDD record is
labelled normal or a named attack). The model learns a rule that maps inputs to labels.

**14. What are features and labels in this project?**
Features (inputs) are `duration_seconds`, `bytes_sent` and `bytes_received` (plus six more
in the nine-input models). The label is Normal or Suspicious.

**15. Why turn 22 attack types into one "Suspicious" label?**
To make a simple yes/no task suitable for a first project, and because many types have very
few examples. The labelled held-out set still lets us count catches per attack type.

**16. What is overfitting?**
When a model memorises training records instead of learning general patterns, so it does well
on training data and badly on new data. Limiting tree depth and leaf size, and testing on
held-out records, protects against it.

**17. What is a baseline and why include one?**
The simplest possible "model": always predict the training majority (Suspicious). Any real
model must beat it. Ours scores F1 0.115 and accuracy 6.1% on the held-out set.

**18. What is a random seed?**
A starting number for the random generator. With seed 42 the shuffle, split and forests come
out identical every run, so results can be reproduced (two training runs produced files with
identical SHA-256 hashes).

**19. What is cross-validation?**
Splitting the training data into parts (5 here), training on 4 and scoring on the 5th, five
times, then averaging. It gives a steadier estimate than one split and never touches the
held-out set.

## D. Data preparation (20–25)

**20. Where does the data come from?**
NSL-KDD, `KDDTrain+.txt`, from the Canadian Institute for Cybersecurity: 125,973 records, 43
fields. Its terms require citing NSL-KDD and Tavallaee et al. (2009). We check its SHA-256
hash before use.

**21. Why NSL-KDD and not live traffic?**
It is public, labelled and documented, and using it involves no one's private data. Capturing
real traffic would raise privacy and permission issues and would have no labels.

**22. Which source fields become your columns?**
Field 1 duration → `duration_seconds`, field 5 src_bytes → `bytes_sent`, field 6 dst_bytes →
`bytes_received`, and the label field: `normal` → Normal, any attack → Suspicious.

**23. Were any records removed?**
No. `prepare_data.py` counts exclusions by reason; the result was 125,973 considered, 0
excluded, 67,343 Normal, 58,630 Suspicious.

**24. What is one-hot encoding?**
Turning a text column into several 0/1 columns, one per value (`protocol_type` becomes
`tcp`, `udp`, `icmp`), because trees need numbers. It is used only in the nine-input models.

**25. What happens with missing data in a user's file?**
Nothing is guessed. An empty cell stops the analysis with "data row N, column 'X' is empty.",
and no partial results are produced. Filling in values would hide the problem and the model
was never trained on guessed values.

## E. Decision trees and random forests (26–32)

**26. How does a decision tree make a prediction?**
It asks a series of yes/no questions about the inputs and follows the branches to a leaf that
holds the answer. Our default tree's first question is "is bytes sent at most 28.5?"; it has
51 leaves and 6 levels.

**27. How does the tree choose its questions?**
At each step it tries possible thresholds and picks the one that best separates Normal from
Suspicious, measured by *Gini impurity* (how mixed the labels are on each side).

**28. Why `max_depth` 6 and `min_samples_leaf` 20?**
A shallow tree is easier to read and less likely to memorise; requiring 20 records per leaf
stops a decision being based on a handful of records. These were fixed in Stage 3.

**29. What is a random forest?**
100 decision trees, each trained on a random sample of the records (with repetition) and
looking at a random subset of inputs at each split. They vote, and the majority wins. It is
usually more stable than one tree.

**30. Why did the forest only slightly beat the tree on three inputs?**
With only three numbers, both models can learn about the same boundaries. The forest raised
fewer false alarms (96 vs 137) but caught exactly the same 670 attacks.

**31. What is feature importance?**
How much each input reduced impurity across the model's splits, as a share of 100%. For the
default tree: bytes sent 94.7%, bytes received 5.0%, duration 0.4%. It describes the model
overall, not one prediction.

**32. Why not use a neural network?**
Trees are explainable, fast on a laptop and work well on small tables. A neural network
would be harder to explain in a first-semester project and would not fix the real limit:
three numbers cannot describe many attacks.

## F. Metrics and results (33–41)

**33. What is a confusion matrix?**
A 2×2 table of true label versus prediction. For the default tree: 23,526 true Normal, 137
false alarms, 862 missed attacks, 670 caught attacks.

**34. Define precision and recall with your numbers.**
Precision = caught ÷ all alerts = 670 ÷ (670 + 137) = 0.83. Recall = caught ÷ all attacks =
670 ÷ 1,532 = 0.44.

**35. What is F1?**
The harmonic mean of precision and recall, 2PR ÷ (P + R): 0.57 for the default tree. It is
low if either is low.

**36. Your model is 96% accurate. Isn't that excellent?**
No. 23,663 of the 25,195 held-out records are normal, so a model that never alerts would be
93.9% accurate. Accuracy hides that we miss 862 of 1,532 attacks. That is why we lead with
recall, precision and false alarms.

**37. Which model is best?**
It depends on the goal. The nine-input forest won cross-validation (F1 0.921) and catches the
most attacks (725), but raises 678 false alarms. The three-input forest has the best held-out
F1 (0.583) and the fewest false alarms (96). The default tree stays the default because the
classroom material is built on it.

**38. Why did the validation winner do worse on the test?**
Its recall fell from 0.880 in validation to 0.473. The folds were very uneven (one held
54,895 records, 85.5% Suspicious) and the held-out set is 94% normal with different attack
types, so what helped in validation did not carry over. We did not switch winners after
seeing the test, because that would be tuning on the test set.

**39. Which attacks does the default tree miss?**
On the held-out set it caught portsweep 450 of 451 but nmap 0 of 245, guess_passwd 0 of 50
and buffer_overflow 0 of 14. Password guessing and privilege escalation look like ordinary
small connections in these three fields.

**40. Where do the false alarms come from?**
For the default tree, 78 of its 137 false alarms are `ftp_data` connections. The nine-input
forest's false alarms are mostly `eco_i` (472) and `ecr_i` (189), which are ping services.

**41. Why do rows 2 and 6 of the demo always get the same label?**
Both have duration 0, 0 bytes sent and 0 bytes received. A model only sees its inputs, so
identical inputs always give identical labels. The Alerts page can group them.

## G. Defensive cybersecurity (42–47)

**42. What is an intrusion detection system?**
Software that watches network or host activity and alerts a person to signs of attack. It
detects; it does not block (that would be an intrusion *prevention* system).

**43. Signature-based versus anomaly-based detection?**
Signature-based detection matches known attack patterns (like antivirus). Anomaly or
ML-based detection learns what normal and attack traffic look like and flags records that
resemble attacks, including variants without a written rule.

**44. Explain the four KDD attack categories.**
DoS (denial of service: overwhelm a service), Probe (scanning for hosts or ports), R2L
(remote to local: gain access from outside, e.g. password guessing) and U2R (user to root:
escalate privileges). Our tree catches Probe best (508 of 781) and U2R worst (1 of 21).

**45. What is the cost of a false alarm versus a missed attack?**
False alarms waste analysts' time and cause "alert fatigue"; missed attacks let damage
happen. A real system would set its threshold based on which cost matters more.

**46. Could an attacker evade your model?**
Yes. A model that mostly checks bytes sent can be evaded by padding or splitting traffic.
This is one reason the dashboard calls a flag "needs review", not proof.

**47. Why does the dashboard not show attack names for my file?**
The model only outputs Normal or Suspicious. Showing "this is a port scan" for an unlabelled
row would be invented. Attack names appear only for the labelled held-out set.

## H. Frontend (48–53)

**48. Why React?**
It builds the page from reusable components (a table, a chart, a card), and re-draws only
what changed when the state changes. Vite turns the source into a fast production build.

**49. How is the 3-D view drawn?**
In plain SVG with our own projection maths (`fieldLayout3d.js`): each record's position is
rotated by the view angles and scaled by distance for perspective. No 3-D library was needed,
and a flat 2-D view is kept as an alternative and automatic fallback.

**50. Why are the axes on a "ten times" (logarithmic) scale?**
Byte counts range from 0 to millions. On a normal scale almost every record would sit in one
corner. Each grid step is ten times the last, and zero gets its own shaded band because the
logarithm of zero does not exist.

**51. How did you make the dashboard accessible?**
Keyboard support everywhere (arrow keys in the 3-D field, one tab stop per toolbar), visible
focus, text labels next to colours (circles vs diamonds), reduced-motion support, and an
automated axe-core WCAG audit of 14 page states at two sizes (28 tests, all passing after two
fixes).

**52. What happens to animations if a user prefers reduced motion?**
The page reads the system setting (`prefers-reduced-motion`). Counts then show the final
value immediately, the 3-D view does not spin in, and bars and fades are skipped.

**53. Why does a refresh clear my analysis?**
Uploaded files are kept only in the page's memory, never saved, so a refresh starts clean.
The address (`#/alerts`) is kept so you land on the same view.

## I. Backend and integration (54–59)

**54. Walk us through what happens when I upload a file.** *(upload flow)*
The page reads the file and sends it with `POST /api/predict?model=dt_3` as `text/csv`. The
server checks the Host and Origin headers, content type, model ID, size (20 MB), line count
(100,000) and that at most two analyses are running. `predict_csv` decodes the bytes, checks
every value and labels each row with the saved model. The server returns JSON with the labels,
counts and two ready-made CSV files, and the page shows them. The file is never written to
disk.

**55. Why a local server instead of running the model in the browser?**
The models are scikit-learn objects that run in Python. Keeping one Python prediction path
means the dashboard, Streamlit and the command line give byte-for-byte identical results,
which our browser tests check for every model and example.

**56. What does "127.0.0.1 only" protect against?**
Other computers on the network cannot connect. The Host and Origin checks also stop a
malicious website in your browser from sending requests to the local server (*DNS
rebinding*).

**57. What if two people click Analyze at the same time?**
At most two analyses run together; a third waits up to 60 seconds and then gets a "busy"
message. On the page, an answer for an older request can never replace a newer one: each
request has an identifier, and late answers are ignored (tested).

**58. What happens if I choose a nine-input model for a three-column file?** *(model/file mismatch)*
Python refuses it with "required column 'protocol_type' is missing" and the page shows that
message. The Overview marks such models "(not for this file)".

**59. How do you know the dashboard's download equals the command line's output?**
The browser tests upload every example with every compatible model, download the results and
compare them byte for byte with `predict_csv.py`'s output. They all match.

## J. Project choices and difficult examiner questions (60–66)

**60. Two of your models disagree on row 4. Which is right?** *(model disagreements)*
We can't know: the demo rows are made up and unlabelled. Row 4 (4 s, 0 bytes sent, 15
received) is Suspicious for the tree and Normal for the three-input forest. Disagreement
means the record is near a decision boundary, which is a reason for a human to look, not a
reason to trust either model more.

**61. Your test set has only 6% attacks but training has 57%. Isn't that a flaw?**
It is a consequence of keeping identical records together: the biggest attack groups (one
triple alone has 45,449 attack records) landed in training. It makes the test hard and
honest, but its numbers describe this split only. We state this, and that four attack types
are absent from the test.

**62. Did you tune anything on the test set?**
No setting was chosen with it; cross-validation on training data chose everything. An earlier
single-split version did print held-out scores; we changed to five folds because validation
was unstable, and both methods picked the same family. So we claim "not tuned on", not
"never seen".

**63. Would this work on a real network today?** *(offline limits)*
Not as it is. The data is simulated 1998 traffic, the model misses more than half the
held-out attacks, it reads files after the fact rather than live traffic, and modern traffic
is mostly encrypted. It is a teaching tool for the method and for honest evaluation.

**64. Why not use KDDTest+, the official test file?**
We kept the project to one documented file and built a leak-free split from it. Evaluating
on KDDTest+ (which contains attack types not in training) is the first item of our future
work.

**65. What would you do differently with more time?**
Add time-window features (connections per host per second), choose an alert threshold on
validation data, explain individual predictions by showing the tree's path, and test on
newer datasets.

**66. What did you learn?**
That the evaluation design matters as much as the model: a leak-free split changed the story
from "96% accurate" to "misses more than half the attacks", and the model that won
validation was not the best on new data. Also, that saying clearly what a system cannot do
is part of building it responsibly.

---

## First practice exercise

1. Open the dashboard (`.\start_dashboard.cmd`), go to **Model Performance** and find the
   default tree's confusion matrix.
2. Without looking at this guide, calculate its precision and recall from the four numbers.
3. Then answer question 36 out loud in under 30 seconds, using your own numbers.
