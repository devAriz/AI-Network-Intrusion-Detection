# Presentation guide

Use the [14-slide PowerPoint](AI_Network_Intrusion_Detection.pptx) with the
[live demonstration](DEMO_SCRIPT.md) and the [viva questions](VIVA_GUIDE.md).
Introduce the presenters using your group's confirmed contribution record.

## The 30-second introduction

> Our dashboard labels recorded connections Normal or Suspicious on this laptop.
> We wanted to catch at least 90% of attacks and classify at least 90% of all rows
> correctly. On KDDTest+, our only clean test, the compact forest caught about 81%
> of attacks and flagged about one in ten normal connections. Every alert needs
> human review.

## The three-minute demo

Follow the [timed demo](DEMO_SCRIPT.md). Start the server before the talk. Keep
three sets distinct. The seven-row classroom example has no labels. The 25,195 KDDTrain+ rows
are retrospective. Only the 22,544 KDDTest+ rows give a clean test.
The [browser test](../frontend/browser/demo-script.spec.js) checks the
main actions and displayed results. Rehearse the timing on the presentation laptop.

## The seven-minute talk

Use the times as starting cues. The full live demonstration takes three extra minutes.

| Slide | Start | Speaking notes |
|---|---|---|
| 1. Title | 0:00 | Introduce the group, course and date. “We label recorded network connections locally and show how often the model gets them wrong.” |
| 2. Problem | 0:20 | One row gives duration, bytes sent and bytes received. Can those three numbers help us decide which connections to review? |
| 3. Objectives | 0:50 | Summarise the six aims. Check the data, document its source, train a model, evaluate it, label new files and explain the results. |
| 4. NSL-KDD | 1:15 | The data came from a simulated network in 1998. KDDTrain+ has 125,973 records and 22 attack types. We kept KDDTest+ separate. |
| 5. Grouped split | 1:40 | We kept matching durations and byte counts together. One group has 48,632 all-zero triples. Seed 42 gave 100,778 training rows and 25,195 retrospective rows. Only 6.1% of the latter are attacks. |
| 6. Original models | 2:10 | We tried a tree and a forest with three inputs, then with nine. The baseline predicts the most common training label, Suspicious, for every row. |
| 7. Retrospective results | 2:35 | The nine-input forest won training validation. On the retrospective rows, the three-input forest had the highest original F1 (0.583) and 96 false alarms. F1 combines precision and recall. |
| 8. Default tree | 3:00 | Of 1,532 attacks, the tree caught 670 and missed 862. It cleared 23,526 normal rows and flagged 137. Accuracy was 96.0%, but even always predicting Normal would score 93.9%. |
| 9. Attack types | 3:35 | On these same rows the tree caught 450 of 451 portsweep records and 0 of 245 nmap records. The counts alone cannot explain why. |
| 10. Original pipeline | 4:00 | We prepared the data, trained the models and exported verified results. For new CSVs, the dashboard and command line both use `predict_csv.py` locally. |
| 11. Dashboard | 4:25 | Start on Overview, then follow a file through Analyze CSV and Alerts. Attack Statistics and Model Performance show measured results. About explains the system. |
| 12. Safety and tests | 4:50 | The local server uses six trusted model files. We ran 72 Python tests, 87 original verifier checks, 47 Node tests and 60 browser tests, including 28 accessibility checks. Separately, `verify_ml.py` checked all 11 saved results (six retrospective and five clean). |
| 13. Clean test | 5:25 | We fixed the models and thresholds before scoring KDDTest+ once. The four originals and the 16-input compact forest took this test. Compact caught 10,336 of 12,833 attacks (80.54% recall) at 84.66% accuracy. It flagged 962 of 9,711 normal rows (9.91%). The 40-input forest has retrospective results only. |
| 14. Conclusion | 6:15 | No model reached both 90% targets. On KDDTest+, compact caught 1,364 more attacks than the default tree and raised 657 more false alarms. We analysed old simulated records offline. Performance on live networks remains unknown. Invite questions. |

### If the demonstration must fit inside the seven minutes

Ask the module leader whether the three-minute demonstration counts as part of the seven
minutes. If it does, use this shorter plan. Hide the other slides (right-click a slide →
**Hide Slide**) instead of deleting them, so they are still there for questions.

| Part | Start | Notes |
|---|---|---|
| 1. Title | 0:00 | As above, in one sentence. |
| 2. Problem | 0:20 | As above. |
| 5. Grouped split | 0:50 | As above. |
| Live demonstration | 1:30 | Follow the [demo script](DEMO_SCRIPT.md). It covers the tree’s mistakes and attack types. |
| 13. Clean test | 4:30 | Explain why only five models have clean results. Give the compact forest’s recall, accuracy and false alarms. |
| 14. Conclusion | 5:20 | Compare compact with the default tree. Leave the final minute for a question or a slow step. |

## Delivery tips

- Rehearse with a timer twice. If time is short, compress slides 3 and 11. Leave time
  for the confusion matrix on slide 8.
- Use [group responsibilities](GROUP_RESPONSIBILITIES.md) to plan handovers. Give each
  speaker a question that the next person can answer.
- If the demo stops, show slide 11, then slides 7–9 for the original retrospective
  results and 13–14 for the clean test and its trade-off.
- For questions, check the [saved results](../artifacts/ml_v1/evaluation.json)
  and [test report](FINAL_TEST_REPORT.md). Rehearse [viva questions 67–71](VIVA_GUIDE.md).
