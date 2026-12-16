# Three-minute dashboard demonstration

## Before the clock starts

1. Complete the [Windows setup](INSTALLATION_GUIDE.md). From the project folder run
   `.\start_dashboard.cmd`. Keep its PowerShell window open.
2. Try the three-column classroom example once in **Analyze CSV** so the first Python
   import finishes before the talk. Open [Overview](http://127.0.0.1:8765/#/overview)
   and press **F5** for a fresh start. A refresh clears the current analysis.
3. Have [example_invalid.csv](../data/example_invalid.csv) ready in the `data` folder.
   Set browser zoom with **Ctrl+0**. Try **F11** on a projector. Rehearse twice.

## What to show and say

| Time | Action | What to look for | Suggested words |
|---|---|---|---|
| 0:00 | Start on **Overview** with **Classroom demo, 3 columns** and **Decision tree · 3 features**. | **4 of 7** Suspicious (57.1%). | “These are seven made-up connections. Each mark shows bytes sent across, bytes received up and duration in depth. Amber diamonds mean Suspicious. Blue circles mean Normal.” |
| 0:25 | Drag the 3-D chart, choose **Reset view** and select **c07**. | Row 7 shows 0 seconds, 1,032 bytes sent and 0 received. | “This row sent 1,032 bytes and received none. The tree flagged it. We’d need more evidence to say what happened.” |
| 0:45 | Choose **Random forest · 3 features** on Overview. | **3 of 7**. The note says row 4 (c04) is now Normal. | “The models disagree about row 4. We have no true label for this example, so we can’t say which one is right.” |
| 1:05 | Click **Analyze your CSV**. Leave this page’s own model menu on **Decision tree · 3 features**. Use **Upload a CSV** to select `data\example_invalid.csv`. | The error names **data row 2**, **bytes_sent** and **-20**. No results appear. | “A byte count can’t be negative. Python stops the whole analysis and tells us where to look.” |
| 1:25 | Choose **Try an example CSV → Classroom demo, 3 columns**. | **4 Suspicious**, **3 Normal**. | “Overview used saved answers. Here the local Python server checks the CSV and runs the same model as the command line. It keeps the upload in memory.” |
| 1:40 | Open **Alerts**, then **Group by inputs**. | Four alerts. Rows 2 and 6 share a group. | “Both have zero seconds and zero bytes in either direction. Their IDs differ, but this tree reads only those three numbers.” |
| 2:00 | Choose **Table**, **Nothing received**, then the details for row 7. | **3 of 4 alerts** match. Row 7 sent 1,032 bytes. | “The filter describes a measured value. It can’t tell us the cause.” |
| 2:15 | Open **Attack Statistics**. Scroll to **Known attack types in labelled test data**. Use the three-feature tree. | **670 of 1,532** attacks caught. **portsweep 450 of 451**, **nmap 0 of 245**. | “These 25,195 KDDTrain+ records are a retrospective comparison. The tree caught almost every portsweep record and missed every nmap record here.” |
| 2:30 | Open **Model Performance**. Scroll to **Original models · KDDTrain+ retrospective**. Point to the three-feature tree and the majority baseline. | Accuracy **96.0%**, recall **43.7%**. Baseline recall **100%**. | “Almost 94% of these rows were normal. The tree missed 862 attacks. The baseline flagged every row.” |
| 2:42 | Scroll back to **Frozen model results → KDDTest+ · clean test**. Point to **Compact · 16 inputs**. | Recall **80.54%**, accuracy **84.66%**. **962 of 9,711** normal rows flagged (9.91%). | “On our only clean test, compact caught 1,364 more attacks than the default tree and raised 657 more false alarms. No model reached both 90% recall and 90% accuracy.” |

The model menu in **Analyze CSV** controls **Alerts** too. Changing only the **Overview**
menu leaves that choice alone. With reduced motion enabled the chart and counts settle
immediately. The results are the same.

## If something goes wrong

| Problem | Recovery |
|---|---|
| The invalid file is hard to find | Choose **Try an example CSV → A file with a mistake**. |
| Alerts shows three rows before filtering | Return to **Analyze CSV**, choose **Decision tree · 3 features**, wait for four flags and clear any alert filters. |
| The server is unreachable | Restart `.\start_dashboard.cmd` if stopped. Click **Try again**. If your copy is already running, use its existing address. |
| The 3-D field is crowded | Choose **Flat**, or focus the chart and use **End** to select the last row of the seven-record demo. |
| No time to restart | Show [slide 11](AI_Network_Intrusion_Detection.pptx) for the dashboard. Use slides 7–9 for the retrospective results and 13–14 for the clean test and extra false alarms. |

## Likely questions

- **Why is the KDDTrain+ comparison retrospective?** We studied earlier mistakes on those rows
  before choosing the compact inputs. Only KDDTest+ remained unseen during selection.
- **Why does Expanded say “Not evaluated on KDDTest+”?** The clean test plan included
  the original four and the compact forest. Choose **KDDTrain+ · retrospective**
  to show the 40-input forest’s only result. The thresholds stayed fixed at 0.20
  for Compact and 0.17 for Expanded.

## One-minute version

Show four flags on Overview, switch to the three-feature forest for three flags, then
use the **three-feature tree** in Analyze CSV to load the classroom example. Group
rows 2 and 6 in Alerts. End on the compact model’s clean recall and false alarms.

**Optional practice.** Load the nine-input classroom example in Analyze CSV. Open
**Attack Statistics → Predictions in your data** and choose **Compare all four models
on this file**. Expect 4, 3, 4 and 4 flags in model order. Explain why agreement
between models cannot establish whether a prediction is correct.
