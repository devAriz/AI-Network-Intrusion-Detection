# AI-Based Network Intrusion Detection System

This first-semester project reads a CSV of recorded network connections and predicts
**Normal** or **Suspicious** for each row. It runs on one computer. A flag is a prompt
for human review. The project cannot confirm an intrusion or protect a live network.

## Start here

1. For a new installation, follow the [Windows installation guide](INSTALLATION_GUIDE.md).
   The ZIP opens into `NIDS`. A Git clone also runs the dashboard with the saved models.
   To repeat the full evaluation from a clone, follow the guide's
   [training instructions](INSTALLATION_GUIDE.md#5-reproduce-the-training).
2. After setup, open PowerShell in the folder containing `start_dashboard.cmd` and run
   `.\start_dashboard.cmd`. Open [the dashboard](http://127.0.0.1:8765/) if it does
   not open automatically. Stop the server with **Ctrl+C**.
3. Use the [three-minute demonstration](DEMO_SCRIPT.md). The classroom tree flags
   four of seven rows. The three-input forest flags three. These rows have no true labels.

## Choose a document

| Goal | Resource |
|---|---|
| Understand the question, dataset, methods, scores and limitations | [Project report](PROJECT_REPORT.md) |
| Trace a CSV from the web page to the model and back | [System architecture and API](SYSTEM_ARCHITECTURE.md) |
| Set up Python and Node, try the command line or repeat training safely | [Installation guide](INSTALLATION_GUIDE.md) |
| Check observed results, test coverage and limitations | [Final test report](FINAL_TEST_REPORT.md) |
| Rehearse the clicks and recover from an invalid file | [Demo script](DEMO_SCRIPT.md) |
| Present the 14 slides | [Editable PowerPoint](AI_Network_Intrusion_Detection.pptx) and [speaker guide](PRESENTATION_GUIDE.md) |
| Prepare for the oral exam | [Viva questions and practice exercise](VIVA_GUIDE.md) |
| Divide the talk and record each person's work | [Suggested group responsibilities](GROUP_RESPONSIBILITIES.md) |
| See how each stage was built and checked, with the commands and outputs of the time | [Development history](DEVELOPMENT_HISTORY.md) |

## Check a result

On **Model Performance**, inspect the three-feature decision tree. Find its **670**
correct alerts and **862** missed attacks. Dividing 670 by their sum gives **43.7% recall**.
Its **96.0% accuracy** includes the many normal rows. These figures come from the
25,195 labelled test records held out of `KDDTrain+.txt`.

The [saved comparison](../artifacts/stage6/evaluation.json) contains the exact counts.
The [project README](../README.md) covers the application and source files.
See the [dataset references](PROJECT_REPORT.md#references) for NSL-KDD and the
Tavallaee et al. paper that must accompany use or redistribution of the data.
