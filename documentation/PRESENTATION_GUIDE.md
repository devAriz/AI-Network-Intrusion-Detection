# Presentation guide

Use the [14-slide PowerPoint](AI_Network_Intrusion_Detection.pptx) with the
[live demonstration](DEMO_SCRIPT.md) and the [viva questions](VIVA_GUIDE.md).
Introduce the presenters using your group's confirmed contribution record.

## The 30-second introduction

> Our project reads recorded network connections from a CSV file. A model on this laptop
> labels each row Normal or Suspicious. We compared decision trees and random forests
> using the public NSL-KDD dataset. Our starting tree was 96% accurate, yet it missed
> more than half the attacks on our test set. The dashboard shows both the alerts and
> the mistakes. Each flag needs human review.

## The three-minute demo

Follow the [timed demo](DEMO_SCRIPT.md). Start the server before the talk. Keep
the difference between the seven unlabelled examples and the 25,195 labelled test
records clear. The [browser test](../frontend/browser/demo-script.spec.js) checks the
main actions and displayed results. Rehearse the timing on the presentation laptop.

## The seven-minute talk

Use the times as starting cues. The full live demonstration takes three extra minutes.

| Slide | Start | Speaking notes |
|---|---|---|
| 1. Title | 0:00 | Introduce the group, course and date. “We label recorded network connections locally and show how often the model gets them wrong.” |
| 2. Problem | 0:20 | One row gives duration, bytes sent and bytes received. Can those three numbers help us decide which connections to review? |
| 3. Objectives | 0:50 | Summarise the six aims. Check the data, document its source, train a model, evaluate it, label new files and explain the results. |
| 4. Dataset | 1:15 | NSL-KDD’s `KDDTrain+.txt` has 125,973 records and 22 attack types. The source was a simulated network in 1998. Mention the dataset and Tavallaee et al. (2009). |
| 5. Grouped split | 1:45 | One triple of zeros covers 48,632 records. All copies of each triple stay on one side. Seed 42 gives 100,778 training and 25,195 test rows. Only 6.1% of test rows are attacks. |
| 6. Models | 2:20 | The baseline predicts the training majority. The default tree asks first whether bytes sent are at most 28.5. Forests average 100 trees’ class probabilities. Tree settings were fixed. Five training folds chose forest settings and the winning model family. |
| 7. Results | 2:55 | Read the default tree’s row. The nine-input forest won validation (F1 0.921). On the test, the three-input forest had the highest F1 (0.583) and 96 false alarms. The nine-input forest had 678 false alarms. |
| 8. Accuracy | 3:30 | **The tree missed 862 of 1,532 attacks despite 96.0% accuracy.** Always predicting Normal would score 93.9% accuracy. Contrast that with the actual baseline, which flags everyone. |
| 9. Attack types | 4:05 | On this test the tree caught 450 of 451 portsweep, 0 of 245 nmap and 0 of 50 guess_passwd records. A row’s three measurements omit details such as login attempts; we did not test whether that is why these attacks were missed. |
| 10. Architecture | 4:40 | Prepare and train once. Verify the saved results, export the dashboard data and check the export. New CSVs go to local Python. The command line, Streamlit and React server all use `predict_csv.py`. |
| 11. Dashboard | 5:10 | Show where to inspect examples, analyse a file, review alerts, distinguish predictions from known attacks, compare models and explore the architecture. |
| 12. Safety and tests | 5:40 | The server listens on this computer and uses only its catalogued models. Give one concrete test, such as a rejected negative byte count followed by a valid upload. Use the [test report](FINAL_TEST_REPORT.md) for exact counts and coverage. |
| 13. Limitations | 6:15 | Old simulated data, missed attacks, one split and offline files only. Future experiments could use `KDDTest+`, additional time-based inputs, a threshold chosen on validation data or explanations for one row. |
| 14. Conclusion | 6:45 | “Knowing which mistakes the model makes matters as much as knowing its accuracy.” Thank the audience and invite questions. |

### If the demonstration must fit inside the seven minutes

Ask the module leader whether the three-minute demonstration counts as part of the seven
minutes. If it does, use this shorter plan. Hide the other slides (right-click a slide →
**Hide Slide**) instead of deleting them, so they are still there for questions.

| Part | Start | Notes |
|---|---|---|
| 1. Title | 0:00 | As above, in one sentence. |
| 2. Problem | 0:20 | As above. |
| 5. Grouped split | 0:50 | As above. |
| Live demonstration | 1:30 | Follow the [demo script](DEMO_SCRIPT.md) from 0:00 to 3:00. It ends on the numbers of slide 8, so skip that slide. |
| 9. Attack types | 4:30 | As above. |
| 13. Limitations | 5:10 | As above. |
| 14. Conclusion | 5:50 | Leaves about a minute for a slow step or a handover. |

## Delivery tips

- Rehearse with a timer twice. If time is short, compress slides 3 and 11. Leave time
  for the confusion matrix on slide 8.
- Use [group responsibilities](GROUP_RESPONSIBILITIES.md) to plan handovers. Give each
  speaker a question that the next person can answer.
- If the live demo stops, use the results on slides 7–9 and the dashboard images on slide 11.
- If you are unsure of a number, explain how to check it in
  [evaluation.json](../artifacts/stage6/evaluation.json). Avoid guessing.
