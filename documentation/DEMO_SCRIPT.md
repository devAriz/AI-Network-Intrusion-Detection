# Three-minute demo

The demo has two parts: two minutes on the main dashboard, then 60 seconds of Attack Radar.
Attack Radar works only from the full project on our own laptop. It is not in the ZIP.
If you present from the ZIP, stop after two minutes and use the [backup plan](#backup-plan-if-radar-fails).

## Before you start

1. From the project folder run `.\start_dashboard.cmd` and keep its window open.
2. Open **Attack Radar** once so the model loads. Choose **5x**, then press **Reset**.
   Check that the replay clock shows 0:00.
3. In **Analyze CSV**, load **Try an example CSV → Classroom demo, 3 columns** once. The first
   analysis is slower because Python has to load its libraries.
4. Go to [Overview](http://127.0.0.1:8765/#/overview) and press **F5**. This clears the practice run.
5. Open [the slides](NIDS_Final.pptx) at **slide 9**. It is your backup.

## Part 1: the main dashboard (2 minutes)

| Time | Do this | The audience sees | Say this |
|---|---|---|---|
| 0:00 | Start on **Overview**. | **4 of 7** Suspicious. | "These are seven made-up connections. Amber means the model wants a person to look at it. Blue means Normal." |
| 0:20 | Click **Analyze your CSV**. Choose **Try an example CSV → A file with a mistake**. | An error naming **data row 2**, **bytes_sent** and **-20**. No results. | "You cannot send minus 20 bytes. The program refuses the file and tells us where the mistake is." |
| 0:40 | Choose **Try an example CSV → Classroom demo, 3 columns**. | **4** Suspicious and **3** Normal. | "Now the file is valid. Python on this laptop labels each row with our decision tree." |
| 1:00 | Open **Alerts**, choose **Table**, then select row **7**. Point to **Why was this flagged?** | Six steps, starting with **Bytes sent 1,032 is more than 28.5**. | "This is the real path through the tree. At the end, all 1,999 training records were attacks. This explains the model's rule. It does not prove an attack." |
| 1:30 | Open **Model Performance**. Stay on **KDDTest+ · clean test**. Point to the first row, then to **Compact · 16 inputs**. | Tree: **69.91%** recall, **305** false alarms. Compact: **80.54%** recall, **962** false alarms. | "On our clean test the bigger model caught 1,364 more attacks, but it raised 657 more false alarms. No model reached both 90% recall and 90% accuracy." |

## Part 2: Attack Radar (60 seconds)

At 5x the whole recording takes about 36 seconds.

| Time | Do this | The audience sees | Say this |
|---|---|---|---|
| 2:00 | Open **Attack Radar**. Check that **5x** is chosen. Press **Start replay**. | The clock starts and flows appear. | "This is a separate model. It replays recorded traffic from a 2017 lab and looks for port scans only. It is not a live network." |
| 2:10 | Wait for the amber message. | **Port-scan burst detected!** | "A port scan tries many ports to see which ones answer. The first scans have just arrived." |
| 2:20 | Point to **Caught** and **Missed port scans**. | Both numbers rise. | "It catches many scans, but it misses some too." |
| 2:40 | Wait for **Status: finished**. | **949** caught, **293** missed, **0** false alarms. | "This short clip is only a demonstration." |
| 2:50 | Point to **Full held-out Friday test**. | **71.98%** recall, **47** of 78,901 false alarms. | "On the full test it caught about 72% of the scans, with very few false alarms. Thank you." |

## Backup plan if Radar fails

Do not repair it in front of the class. If nothing moves within **10 seconds**, do this:

1. Switch to **slide 9** and point to picture 3. It shows the finished replay.
2. Say: "This is the same replay, run on our laptop before the talk. It caught 949 of 1,242
   port scans in the clip. On the full test it caught 4,473 of 6,214, with 47 false alarms."
3. Go on to slide 10, the limits.


| What you see | Why | What to do |
|---|---|---|
| No **Attack Radar** tab | You started the ZIP copy, which leaves Radar out. | Use slide 9. |
| The clock does not move | The replay is paused or finished. | Press **Reset**, then **Start replay**, once. |
| **5x** is not chosen | At normal speed the recording takes three minutes. | Choose **5x**. It works during the replay. |
| "Prediction server unreachable" | The server window was closed. | Use slide 9. Restart it after the talk. |

If the main dashboard fails too, slide 9 also shows the CSV result and the alert explanation,
and slide 7 has the clean test results.

## If they ask to see more

These views are not part of the three minutes. All of them are in the ZIP.

- **Do your models always agree?** On **Overview**, choose **Random forest · 3 features**. It flags
  **3 of 7**, and row 4 is now Normal. The example has no true labels, so we cannot say which is right.
- **What does the model really read?** In **Alerts**, choose **Group by inputs**. Rows 2 and 6 share a
  group because their three numbers are the same. In **Table**, the filter **Nothing received** keeps
  **3 of 4 alerts**.
- **Which attacks are missed?** Open **Attack Statistics**. On the older KDDTrain+ rows the tree caught
  **670 of 1,532** attacks: **450 of 451** `portsweep` records, but **0 of 245** `nmap` records.
- **Why not just show accuracy?** In **Model Performance**, scroll to the original models. On those
  same rows the tree has **96.0%** accuracy but only **43.7%** recall.
- **Why does the 40-input model say "Not evaluated on KDDTest+"?** We planned the clean test before
  running it, and that model was not in the plan. We do not present it as a result.

The [browser test](../frontend/browser/demo-script.spec.js) follows this page and checks every number
above on the real dashboard.
