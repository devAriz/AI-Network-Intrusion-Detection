# AI-Based Network Intrusion Detection System

This first-semester project reads a CSV of recorded network connections and predicts
**Normal** or **Suspicious** for each row. It runs on one computer. A flag is a prompt
for human review. The project cannot confirm an intrusion or protect a live network.

## Start here

1. For a new installation, follow the [Windows installation guide](INSTALLATION_GUIDE.md).
   The ZIP opens into `NIDS`. Both the ZIP and a Git clone include six saved models.
   After setup the dashboard runs offline. For the full checks in a fresh clone,
   first [restore the missing data files](INSTALLATION_GUIDE.md#5-reproduce-the-training).
2. After setup, open PowerShell in the folder containing `start_dashboard.cmd` and run
   `.\start_dashboard.cmd`. Open [the dashboard](http://127.0.0.1:8765/) if it does
   not open automatically. Stop the server with **Ctrl+C**.
3. Use the [three-minute demonstration](DEMO_SCRIPT.md). **Analyze CSV** offers five
   examples. The three-input tree flags four of seven classroom rows and the three-input
   forest flags three. These rows have no true labels. Use the 40-column training
   example to try the compact and expanded models.

## Choose a document

| Goal | Resource |
|---|---|
| Understand the question, dataset, methods, scores and limitations | [Project report](PROJECT_REPORT.md) |
| Trace a CSV from the web page to the model and back | [System architecture and API](SYSTEM_ARCHITECTURE.md) |
| Set up Python and Node, check saved scores or reproduce the original four models | [Installation guide](INSTALLATION_GUIDE.md) |
| Check observed results, test coverage and limitations | [Final test report](FINAL_TEST_REPORT.md) |
| Read the four independent release-candidate reviews | [Phase 10 final review](FINAL_REVIEW.md) |
| Explore the 16- and 40-feature schemas and examples | [Feature guide](FEATURE_GUIDE.md) |
| Inspect the historical Stage 3/6 split and leakage audit | [Historical ML audit](ML_HISTORICAL_AUDIT.md) |
| Rehearse the clicks and recover from an invalid file | [Demo script](DEMO_SCRIPT.md) |
| Present the 14 slides | [Editable PowerPoint](AI_Network_Intrusion_Detection.pptx) and [speaker guide](PRESENTATION_GUIDE.md) |
| Prepare for the oral exam | [Viva questions and practice exercise](VIVA_GUIDE.md) |
| Divide the talk and record each person's work | [Suggested group responsibilities](GROUP_RESPONSIBILITIES.md) |
| See how each stage was built and checked, with the commands and outputs of the time | [Development history](DEVELOPMENT_HISTORY.md) |

## Check the results

Open **Model Performance**. The two tables use different records.

- **KDDTest+ is the only clean test.** On 22,544 records, the 16-input compact model
  caught 10,336 of 12,833 attacks (**80.54% recall**) with **84.66% accuracy**.
  It raised 962 false alarms among 9,711 normal rows (**9.91%**). The four original
  models also took this test. None reached both 90% targets. The 40-input expanded
  model was excluded by the plan fixed before testing.
- **KDDTrain+ is a retrospective comparison.** All six models have results on
  25,195 held-out rows. Earlier errors on these rows informed the compact input list.
  The original three-input tree caught 670 of 1,532 attacks (**43.73% recall**)
  with **96.03% accuracy** and 137 false alarms among 23,663 normal rows (**0.58%**).

The [saved evaluation](../artifacts/ml_v1/evaluation.json) contains both sets of results.
The final scoring run is complete. Use the [verification commands](INSTALLATION_GUIDE.md#6-run-the-tests)
to check the saved scores without repeating it.
The [project README](../README.md) covers the application and source files.
See the [dataset references](PROJECT_REPORT.md#references) for NSL-KDD and the
Tavallaee et al. paper that must accompany use or redistribution of the data.
