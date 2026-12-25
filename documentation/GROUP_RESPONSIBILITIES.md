# Suggested group responsibilities

This is a rehearsal and work plan for the AI-Based Network Intrusion Detection System. It makes no claim about who built any part of the project. Use each person's actual work and supporting evidence when preparing a contribution statement.

## Divide the demonstration by question

| Suggested role | Question to answer | Prepare and demonstrate | Evidence to show |
|---|---|---|---|
| Data preparation | What does one row describe? | Explain seconds and byte direction. Trace one source record to the prepared CSV. Show how the checker names a missing column. | `prepare_data.py`, `prepare_extended.py`, `check_csv.py`, the first rows of both prepared files and the source hash in the [README](../README.md). |
| Machine learning and evaluation | How does the model learn, and what does it miss? | Draw the seed-42 grouped split. Explain why 96.03% accuracy hid 862 missed attacks. Do the [worked calculation](VIVA_ONE_PAGE.md#one-worked-calculation) for the 16-input forest. | `train_model.py`, `train_compare.py`, `artifacts/stage6/evaluation.json`, `heldout_predictions.csv`, `artifacts/ml_v1/evaluation.json`, and `verify_ml.py`. |
| Python and local API | What happens when a file is submitted? | Trace the request from the model ID to the saved estimator. Use the negative byte count example, recover with a valid CSV and compare the download with the command-line output. | `model_catalog.py`, `serve_dashboard.py`, `predict_csv.py`, `tests/test_api.py` and `tests/test_prediction.py`. |
| Dashboard and presentation | How does a reader interpret an alert? | Explain one alert with "Why was this flagged?", then distinguish the current file from labelled test results. Run the 60-second Attack Radar part from the full project. Demonstrate keyboard navigation and explain the page titles. | `frontend/src/App.jsx`, `frontend/src/useAnalyzeState.js`, `frontend/src/components/`, `serve_dashboard.py` and the [project report](PROJECT_REPORT.md). |

For a smaller group, combine data preparation with evaluation or the API with the dashboard. A larger group can assign a separate reproducibility reviewer to run the verifiers, compare the slides with the saved results and record any discrepancies.

## Changing speakers during a short demonstration

1. **Data to model.** Point to `duration_seconds`, `bytes_sent` and `bytes_received`. Ask why two records with different IDs could receive the same prediction.
2. **Model to API.** Explain how the three-input decision tree was trained. Ask what happens if a file lacks `bytes_received`.
3. **API to dashboard.** Show that the file is rejected. Load the seven-row classroom example, then open **Alerts** and explain row 7.
4. **Dashboard to evaluation.** Ask what four flags among seven unlabelled rows tell us about accuracy. Switch to **Attack Statistics** for a labelled retrospective comparison (the original tree caught 670 of 1,532 attacks and missed 862), then open **Model Performance** for the clean `KDDTest+` result (`ml_compact` 80.54% recall, 84.66% accuracy, 9.91% false alarms).

## Shared checks before presenting

- Each speaker should be able to give the [30-second introduction](PRESENTATION_GUIDE.md#the-30-second-introduction), launch the application from the project folder and explain why a flag needs human review.
- Have a second person check each reported number against its source. Record the command, environment, observed outcome and any remaining issue. Keep expected results separate from what was actually run.
- Rehearse one change of speaker in reverse order. A useful test is whether the person presenting the dashboard can explain the split, and the person presenting evaluation can recover from an invalid upload.
- Use the supplied teaching files for the demonstration. Keep private traffic and downloaded predictions out of shared presentation materials.

## Record actual contributions separately

For each member, record their name, the work they personally completed, the relevant file or test, and how another member verified it. Credit shared work explicitly. If a contribution remains unverified, leave it out of the completed-work statement until the group can confirm it.

### Contribution table (to be completed by the group)

The [project report](PROJECT_REPORT.md) points here. Replace the example row with one row per
member before submission. Include work done with AI assistants, and say how it was checked
(see [Use of AI tools in the report](PROJECT_REPORT.md#use-of-ai-tools)).

| Member | Work they did themselves | Files, tests or slides | Checked by |
|---|---|---|---|
| *(name)* | *(for example: ran and checked the data preparation, explained the data on slide 3)* | *(for example: `prepare_data.py`, slide 3)* | *(name)* |