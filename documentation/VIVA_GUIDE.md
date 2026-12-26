# Viva guide

A *viva* is an oral examination. Start with [Viva on one page](VIVA_ONE_PAGE.md), which has the ten
most likely questions. This longer guide has 74 questions in 15 topics. Cover each
answer, give your own explanation and then compare. If you are unsure, say which file or
test you would check. See the [report](PROJECT_REPORT.md) for the full method and the
[test summary](TEST_SUMMARY.md) for observed checks.

## The 30-second introduction

> Our project reads recorded network connections from a CSV file. A model on this laptop
> labels each row Normal or Suspicious. A simple three-input tree looked 96% accurate, but
> it missed more than half of the attacks in that example. On KDDTest+, our only clean test,
> a 16-input forest caught 80.54% of attacks at 84.66% accuracy. It flagged 962 of 9,711
> normal records by mistake. No model reached both 90% targets. Each alert needs human review.

Questions 1–65 use the original four models and the 25,195-row `KDDTrain+` holdout.
That comparison is retrospective, so use it only to explain the measures. Questions 66–71
cover the 16-input forest and the clean test, which give our main result. Questions 72–74
cover Attack Radar and the game.

## Key files and functions

| File | Where to look | What to explain |
|---|---|---|
| `check_csv.py` | `main` | Four training headers, preview and row count |
| `prepare_data.py` and `prepare_extended.py` | `parse_measurement`, `extended_record` | Raw fields, label mapping and row alignment |
| `train_model.py` | `grouped_split`, `confusion_matrix` | The seed-42 split and original tree |
| `train_compare.py` | `assign_folds`, `make_model`, `validation_scores` | Training-only model selection |
| `artifacts/stage6/evaluation.json` | `split`, `chosen_on_validation`, `heldout_results` | Exact counts, settings and scores |
| `predict_csv.py` | `decode_upload`, `read_rows`, `parse_value`, `load_model`, `validate_model`, `predict` | Shared checks and predictions |
| `model_catalog.py` | `MODELS`, `UPGRADED_MODELS`, `EXAMPLES`, `UPGRADED_EXAMPLES` | Allowed model and example IDs |
| `artifacts/ml_v1/freeze.json` | `recommended`, `selected`, `independent`, `comparison` | Fixed choices and which models ran on each set |
| `verify_ml.py` | `verify`, `measure` | Check the saved scores, true labels and confusion matrices |
| `explain_tree.py` | `explain` | The real path of one row through the default tree |
| `serve_dashboard.py` | `DashboardHandler.do_POST`, `analyze`, `LocalServer` | Local server and API |
| `export_overview_data.py` | `build`, `attack_stats` | Saved data for the dashboard |
| `verify_stage3.py`, `verify_stage6.py`, `verify_overview_data.py` | Run the [verification commands](INSTALLATION_GUIDE.md#6-run-the-tests) | Compare results, models and displayed data |
| `frontend/src/App.jsx` and `useAnalyzeState.js` | Navigation, `run` and `clearFile` | Shared analysis and late replies |
| `frontend/src/components/PredictionCube.jsx` and `frontend/src/fieldLayout3d.js` | Chart controls and projection | How a record appears in 3-D |

## Beginner programming

**1. What is a CSV file?**

A text table with comma-separated values. Our files start with column names. Quotes let a
value contain a comma or even a line break, so one record can span several lines.

**2. Why check the file before using it?**

A missing column or an invalid value can make a prediction meaningless. The training
checker looks for headers. The predictor also checks the shape of each row and the values
the model needs before it returns any predictions.

**3. What is an exit code?**

A number returned when a program ends. Our scripts use 0 for success and 1 for an input
error. In PowerShell, `$LASTEXITCODE` shows the last external program's code.

**4. What is a loop?**

A loop repeats an instruction for each item. In `check_csv.py` a loop counts every data
row and prints only the first three as a preview.

**5. Why divide the program into files?**

It lets us test and explain one task at a time. For example, the command line and the
React dashboard share the prediction rules in `predict_csv.py`.

**6. What does Git do here?**

Git records changes to source files so we can inspect earlier versions and compare edits.
The clone omits large reproducible CSVs. The submission ZIP includes those files.

## Python

**7. Why create a virtual environment?**

`.venv312` gives the project its own Python packages. The direct dependencies in
`requirements.txt` specify the versions used to train and load the models.

**8. What is `joblib` used for?**

It saves and loads trained models. The original file contains a tree. Each file in `artifacts/stage6`
contains a dictionary with the estimator, feature names and other information. The 16-input
forest (`artifacts/ml_v1/compact.joblib`) also stores its fixed threshold. We check
the loaded object with `validate_model`.

**9. Why must the model file come from a trusted source?**

Loading a `.joblib` file can execute code before validation runs. The API accepts an ID
from its six-model catalogue. It never accepts a model upload or a caller's model path.

**10. How does the program handle exceptions?**

Exceptions interrupt normal work. The predictor raises `InputError` for an invalid CSV
and `ModelError` for an unavailable model. The server handles each case separately, so a
person knows whether to fix a file or choose another model.

**11. What if a CSV is not UTF-8?**

`decode_upload` reads UTF-8 with or without a byte order mark, a short marker some
programs add at the start. If decoding fails it asks the user to save as CSV UTF-8.

**12. Which parts use only Python's standard library?**

The initial CSV check and preparation use built-in modules such as `csv`. Training needs
scikit-learn. The server uses Python's `http.server` for HTTP and the installed machine
learning packages for predictions.

## Machine learning

**13. What is supervised learning?**

The training examples include labels. A model learns a rule that maps the inputs of each
record to a predicted label for a new record.

**14. What is a feature? What is a label?**

A feature is an input such as duration or bytes sent. The label is the answer we train
the model to predict, either Normal or Suspicious. IDs and attack names are never inputs.

**15. Why combine 22 attack types into one label?**

It creates a two-class problem we can explain and test. Some types have very few examples.
We keep their original names separately so we can measure performance for each type.

**16. What is overfitting?**

A model can fit details of the training records so closely that it performs poorly on new
ones. Depth and leaf-size limits can help. A separate test measures how well it generalises.

**17. What is a baseline?**

A simple rule for comparison. Suspicious is the most common training label, so the
original baseline flags every row. On the retrospective holdout it gets F1 0.115 and
6.1% accuracy. Always predicting Normal would give 93.92% accuracy and zero recall.

**18. What does seed 42 do?**

A seed sets a repeatable starting point for a random process. Seed 42 fixes which
duration and byte-count groups go into the original holdout. A few groups are very
large, so changing this seed could change the class balance. We kept the split fixed.
For the 16-input forest we used seeds 2026 and 2027 to form validation folds within training.

**19. What is cross-validation?**

We divide training records into groups called folds. The original study used five
folds. We fitted on four and scored the fifth, rotating until each fold had been
scored. Mean F1 gave each fold equal weight. For the 16-input forest we used four folds and pooled
their predictions, giving each training record equal weight in the comparison.

## Cybersecurity fundamentals

**20. What is an intrusion detection system?**

An IDS flags signs of unwanted activity for review. Our main project labels records from CSV
files, after the connection has happened. It cannot block connections. The code also includes
an experimental Live Monitor that watches live traffic. It is still being tested, and it needs
a model file that is not in the repository.

**21. How do signature matching and anomaly detection differ from our model?**

A signature detector checks for a known pattern. An anomaly detector looks for departures
from usual behaviour. Our supervised classifier learns from examples labelled both normal
and attack. It cannot promise to recognise a new kind of attack.

**22. What are the four KDD attack categories?**

DoS means denial of service, Probe means information gathering, R2L means gaining local
access from outside, and U2R means gaining administrator privileges from a user account.
On the original holdout the tree caught the most attacks in Probe (508 of 781). DoS had the highest
fraction caught (24 of 29), with only 29 examples.

**23. Why do false alarms and misses both matter?**

False alarms take time to review. Too many can make important signals easy to overlook.
A miss leaves an attack without an alert. The acceptable balance depends on the use case.

**24. Does a Normal label mean a connection is safe?**

No. The tree labelled 862 attacks Normal on the original holdout. An analyst would need other
evidence before deciding what happened.

**25. Why are there no attack names for my uploaded rows?**

The model produces only two labels. We know the attack names for the labelled test records
because the dataset supplied them. We have no such information for an unlabelled upload.

## Dataset preparation

**26. Where did the data come from?**

We used `KDDTrain+.txt` for training and the retrospective comparison, and
`KDDTest+.txt` for the clean test. Both come from the NSL-KDD dataset described by
the University of New Brunswick. We checked the SHA-256 fingerprint of each file
and cite both the dataset and Tavallaee et al. (2009). See the
[references](PROJECT_REPORT.md#references).

**27. Why use this dataset?**

It offers documented, labelled examples without collecting anyone's private traffic.
The underlying simulation is from 1998, so these results cannot establish performance
on a modern network.

**28. Which fields become the three inputs?**

Counting from 1, raw fields 1, 5 and 6 supply duration in seconds, source bytes sent and
bytes returned. Field 42 supplies the original label. The 43rd field records difficulty
and stays out of the model.

**29. How many records did preparation remove?**

None in the supplied file. The script considered 125,973 records and wrote 67,343 Normal
and 58,630 Suspicious. It counts exclusions by reason if other input rows fail its checks.

**30. How do the nine-input models process text?**

One-hot encoding makes a 0/1 column for each learned value of protocol, service and
connection flag. For example, a TCP connection has 1 in the TCP column. The other added
inputs are `land`, `wrong_fragment` and `urgent`.

**31. How are missing or unfamiliar values handled?**

A missing required input or an unknown category in a required column stops an uploaded
file's analysis. The predictor reports the problem and gives no partial answer.
An unused extra column such as `note` may be blank.

## Decision Trees

**32. How does a decision tree predict a label?**

It follows yes/no questions until it reaches a leaf. The default tree starts by asking
whether bytes sent are at most 28.5. It has 51 leaves. Its longest path asks six questions.

**33. How does the tree choose a question?**

It tries ways to split the records and prefers a large decrease in Gini impurity.
Impurity describes how mixed the labels are. A branch with just one class has zero impurity.

**34. Why set `max_depth=6` and `min_samples_leaf=20`?**

We fixed these settings to limit complexity. A prediction follows at most six splits,
and each leaf needs at least 20 training rows. Both decision trees use these settings.

**35. What does feature importance mean?**

It measures each input’s share of the weighted reduction in impurity during training.
For the default tree, bytes sent accounts for 94.67%, bytes received 4.97% and duration
0.36%. It describes the entire tree and cannot establish what caused one alert.

## Random Forests

**36. How does a random forest work?**

Each original forest combines 100 trees. Each tree learns from a random sample of training rows
drawn with replacement, so a row can appear more than once. At each split it considers
a random subset of inputs (the square root of their number, rounded down). With three
inputs that is a single, randomly chosen input per question. For the nine-input forest it
counts the 90 encoded columns (each text value such as Service = http becomes its own
yes/no column), so each question considers 9 of them.

**37. Does each tree cast one yes/no vote?**

Scikit-learn averages the trees' estimated probabilities for each class. Our original
forests choose the class with the highest average and choose Normal on a tie. The
16-input forest raises an alert when the average Suspicious score is at least 0.20.

**38. How were the forest settings chosen?**

For each original input set, we tested depths 8, 16 and unlimited with minimum leaf sizes 1 and
10. Highest mean validation F1 won, with recall breaking a tie. Both winning forests used
depth 16. The three-input forest used leaf size 10 and the nine-input forest used 1.

**39. Did the three-input tree and forest catch the same attacks?**

They each caught 670, but only 660 were common to both. For example, the tree caught
11 of 25 `ipsweep` records and the forest caught 18. The forest also reduced false alarms
from 137 to 96. Compare `dt_3` and `rf_3` in
`artifacts/stage6/heldout_predictions.csv`.

## Evaluation metrics

**40. What is a confusion matrix?**

A table of true labels against predictions. The default tree correctly labelled 23,526
normal records and caught 670 attacks. It raised 137 false alarms and missed 862 attacks.

**41. What is precision?**

The share of alerts that corresponded to attacks. The tree raised 807 alerts. Of those,
670 were correct, giving 670 ÷ 807 = 83.0%.

**42. What is recall?**

The share of known attacks that raised an alert. The tree caught 670 of 1,532 attacks,
so recall was 43.7%. Precision and recall have different denominators.

**43. What is F1?**

The harmonic mean of precision P and recall R, calculated as 2PR ÷ (P + R).
It falls when either is low. For the default tree it is 0.573.

**44. How can a model be 96% accurate and miss most attacks?**

Of 25,195 retrospective rows, 23,663 are Normal. A rule that always says Normal would already be
93.9% accurate. The tree correctly labelled 24,196 rows overall and missed 862 attacks.
Our actual training-majority baseline always says Suspicious.

**45. Which of the original four models performed best?**

The nine-input forest won validation (mean F1 0.921) and caught the most attacks on
the retrospective holdout (725), with 678 false alarms. The three-input forest had
the highest held-out F1 (0.583) and the fewest false alarms (96) among the four.

**46. What do we know about missed attacks?**

The default tree caught 450 of 451 `portsweep` records but 0 of 245 `nmap`, 0 of 50
`guess_passwd` and 0 of 14 `buffer_overflow` records on the original holdout. We did
not test why. Both the 245 `nmap` records and the 50 `guess_passwd` records have only
three distinct input triples each. Only 3 of the 53 `guess_passwd` records were left
for training.

**47. Where did many false alarms occur?**

Among the tree's 137 false alarms, 78 had service `ftp_data`. For the nine-input forest,
472 had service `eco_i` and 189 had `ecr_i`. Grouping errors by service does not show
that the service caused the prediction.

## Frontend

**48. Why use React and Vite?**

React divides the interface into reusable components and updates them when data changes.
Vite builds the files that the local Python server sends to the browser.

*Didn't you have a Streamlit dashboard?* Yes. Earlier versions used
Streamlit, which turns a Python script into a web page. The React version replaced it so we
could build the interactive 3-D view, keyboard access and tested page logic. We then removed
the Streamlit version, so there is one dashboard to run, test and explain. Both used the same
`predict_csv.py`, so no result changed.

**49. How does the 3-D view work?**

`fieldLayout3d.js` projects the three measurements onto a flat screen. SVG draws
the marks. The chart displays bytes sent, bytes received and duration even when a
nine-input model supplies the labels. Choose **Flat** for the two-axis alternative.

**50. Why use logarithmic axes?**

Values range from zero to very large numbers. With a linear scale, many small values
would crowd together. On the positive part of a log scale, each major step multiplies by
ten. Zero needs its own band because it has no logarithm.

**51. How can someone use the chart without a mouse?**

Focus it with **Tab**. Arrow keys move between records, **Shift + arrows** turn the view,
and **0** resets it. Choose **Flat** if that is easier. The dashboard also respects reduced
motion preferences. Automated checks alone cannot establish full accessibility.

**52. Why do results survive navigation but disappear on refresh?**

React keeps the current file and results in the open page's memory. Visiting another
view keeps that state. Reloading starts a fresh page on the route in the address bar.

## Backend

**53. Why use a local Python server?**

The saved scikit-learn models run in Python. The same predictor handles the command
line and the React dashboard's API, reducing the chance of inconsistent labels.

**54. What does `127.0.0.1` mean?**

It is this computer's loopback address. The server listens there and checks the host
and the origin of prediction requests against allowed local addresses. This is a local
teaching application without a login system.

**55. What happens to an upload?**

The Python API reads the bytes in memory, decodes UTF-8, checks required fields and uses
the chosen model. It returns the answer without writing an upload file. Saving a download
creates a separate file on the user's computer.

**56. What limits does the prediction server set?**

The upload limit is 20 MiB (20 × 1,024 × 1,024 bytes) and 100,000 physical lines
including the header. Two requests can hold analysis slots at once. A third waits up to
60 seconds for a slot. Reading the body has a separate 60-second deadline.

## API integration

**57. What is an API request here?**

It is a message from the browser to Python. For the original tree the page sends
`POST /api/predict?model=dt_3` with raw CSV bytes and type `text/csv`. Python returns
JSON containing rows, labels, counts and CSV text for downloads on success.

**58. How can a request succeed but the CSV fail?**

Python can finish checking a file and reject its contents. The HTTP status is then 200,
but the JSON contains `ok: false` and a message. An unknown model ID returns 400 and an
unavailable model returns 503. The page checks the answer before showing results.

**59. How does the page handle a slow response?**

It assigns numbers to file choices and prediction requests. An old reply is ignored when
a newer choice has taken its place. Downloads stay unavailable until the result matches
the selected file and model.

**60. How do we check a download?**

The browser tests run the command-line predictor and compare its output byte for byte
with the dashboard download for compatible examples. For invalid input the tests compare
the error message. See [the journey tests](../frontend/browser/journey.spec.js).

## Project-specific

**61. Why group rows 2 and 6 in Alerts?**

Both have zero duration and zero bytes in both directions. The tree gives identical
inputs the same label. Python groups by the parsed input values, so a different ID or
different spelling of zero does not create another pattern.

**How does "Why was this flagged?" work?**

Choose **Table** in Alerts and select a row. `explain_tree.py` asks the saved tree which
questions the row passed through, using scikit-learn's `decision_path`. The page lists each
one, then the leaf's label and training counts. Only the default three-input tree has this,
because a forest combines many trees. It explains the model's rule and does not prove an attack.

**62. Which model is right about row 4?**

The row has 4 seconds, 0 bytes sent and 15 returned. The tree flags it and the three-input
forest labels it Normal. The example has no true label. Disagreement alone cannot tell
us which model is correct or how close either is to changing its answer.

**63. What if a three-input CSV is submitted to a nine-input model?**

Python reports the first missing required column, `protocol_type` for this example.
Use the nine-input classroom file or choose a compatible model. The three-feature
tree stays the classroom default so the original demonstration remains reproducible.

## Difficult examiner questions

**64. Why are 56.7% of training rows attacks but only 6.1% of the original holdout?**

The split keeps each distinct duration and byte-count triple together. The all-zero
group alone contains 45,449 attacks and 3,183 normal records. It went to training.
Four attack types have no held-out examples, so we cannot measure their detection here.

**65. Did the original held-out scores change the choice of model?**

Tree settings were fixed. Training-only validation selected the forest settings and
winning family. We kept that choice. An earlier experiment had already displayed
held-out scores, and we later studied errors on those rows before fixing the compact
inputs. That is why we report this comparison as retrospective.

**66. Would you deploy this on a modern network? What would you test next?**

No. The system reads saved CSVs and misses attacks on old simulated traffic. We
already used `KDDTest+` for the final evaluation. A new study should use more recent
data, choose settings on training records and reserve a fresh independent test.

## The 16-input forest and the clean test

**67. What did you change after the first four models?**

We kept them and added a random forest with 16 inputs (`ml_compact`). The new inputs
include recent activity, such as how many similar connections came just before.

*What is the 40-input model in the menu?* An experiment that stays in the code. We did not
include it in the planned clean test, so we have no fair result for it and do not present it.

**68. How did you choose the models without using KDDTest+?**

We ran 27 trials on 100,778 training records, including three external benchmarks.
Four-fold validation (seed 2026) kept each duration and byte-count triple in one fold.
We looked for at least 90% accuracy, 90% recall, 85% precision and 0.87 F1, with a
false-alarm rate at most 2%. Among qualifying models we preferred higher recall, then
higher F2, fewer false alarms and higher precision. The 16-input forest won.

**69. What is the threshold and how was it set?**

It is the lowest score that triggers an alert. The 16-input forest flags scores at or
above 0.20. We checked 99 cutoffs from 0.01 to 0.99 using one prediction per training row
from a model fitted on the other folds. We did not change it after the final evaluation.

**70. Did the 16-input forest really catch 99.9% of attacks?**

That figure comes from training-only validation. Reusing the same scores to choose
and measure the threshold makes it optimistic. One fold had a 5.71% false-alarm
rate even though the pooled rate was 1.75%. Seed 2027 changed only the fold assignment.

On **KDDTest+**, this forest caught 10,336 of 12,833 attacks (**80.54% recall**)
and missed 2,497. Accuracy was **84.66%**. It flagged 962 of 9,711 normal rows
(**9.91% false-alarm rate**). Compared with the original three-input tree it caught
1,364 more attacks and raised 657 more false alarms. It caught only 12 of 1,231
password-guessing records and none of the 293 `mailbomb` records.

**71. What does "frozen" mean, and why does only `KDDTest+` count?**

Before scoring, `artifacts/ml_v1/freeze.json` recorded the models, thresholds and
planned comparisons. We had checked only the fingerprint of `KDDTest+`, making its
22,544 records the **only clean test**. The 25,195 held-out `KDDTrain+` rows are
retrospective because we studied earlier errors before choosing the 16 inputs.

**No model reached both 90% recall and 90% accuracy.** Use the table to practise giving
recall first, then accuracy, then false alarms. All results are from KDDTest+. The original
trees (`dt`) and forests (`rf`) use three or nine (`ext`) inputs.

| Model | Recall | Accuracy | Precision | False alarms of 9,711 |
| --- | ---: | ---: | ---: | ---: |
| `dt_3` (default) | 69.91% | 81.52% | 96.71% | 305 (3.14%) |
| `rf_3` | 70.74% | 82.10% | 97.00% | 281 (2.89%) |
| `dt_ext` | 71.70% | 82.58% | 96.88% | 296 (3.05%) |
| `rf_ext` | 71.58% | 79.93% | 91.28% | 878 (9.04%) |
| `ml_compact` (recommended) | 80.54% | 84.66% | 91.49% | 962 (9.91%) |

The report discusses these [results on the clean test](PROJECT_REPORT.md#results-on-the-clean-test).
From the project folder, `.\.venv312\Scripts\python.exe verify_ml.py` checks the saved
scores without running the models again.

## Attack Radar and the game

**72. What is Attack Radar, and is it live?**

It is a replay of recorded traffic from the CIC-IDS2017 dataset, made in a lab in 2017. A separate
random forest with 48 trees judges each connection as it appears. It is not connected to any real
network, and it detects port scans only.

**73. How good is the radar model?**

On its own full test it caught 4,473 of 6,214 port scans (71.98% recall) and raised 47 false alarms
among 78,901 normal connections (0.06%). The short clip in the demo has 2,283 connections and is not a
test score. These numbers come from different data, so do not compare them with the KDDTest+ table.

**74. Why are Attack Radar and the game missing from the ZIP?**

We found no clear permission to share the CIC-IDS2017 recordings or files made from them. We keep them on
our own laptop and show them live. In the ZIP the dashboard hides both pages, and their tests are skipped.

## Practice exercise

1. Run `.\start_dashboard.cmd` from the project folder and open **Model Performance**.
2. Inspect the default tree's confusion matrix. Calculate precision and recall from the
   four counts without looking at this guide.
3. Answer question 44 aloud in under 30 seconds. Explain which denominator changed.
4. Repeat the calculation for the 16-input forest with the
   [worked example](VIVA_ONE_PAGE.md#one-worked-calculation).
