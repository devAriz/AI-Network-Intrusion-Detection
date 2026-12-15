# Demo script (3 minutes)

A click-by-click live demonstration of the dashboard. Each step says what to **do**, what
the audience should **see** (checked on the real dashboard) and what to **say**. Rehearse it
at least twice with a timer.

## Before you start (not timed)

1. In PowerShell, in the project folder: `.\start_dashboard.cmd`. Wait for
   `Dashboard and API running at http://127.0.0.1:8765/`. The browser opens by itself.
2. Make the browser full screen (F11) and zoom to 100% (Ctrl+0). On a projector, 125%
   (Ctrl and +) is easier to read.
3. Have `data\example_invalid.csv` ready to drag in (it is in the project's `data` folder).
4. If anything goes wrong during the demo, press **F5**: the page returns to its starting
   state, and the files are untouched.

## The script

| Time | Do | See | Say |
|------|----|-----|-----|
| 0:00 | Stay on **Overview**. | "Classroom demo, 3 columns", "Decision tree · 3 features"; breakdown **4 of 7** Suspicious (57.1%); the 3-D field turns into place. | "These are seven made-up connections. Each dot sits where the model sees it: bytes sent across, bytes received up, duration in depth. Amber diamonds are Suspicious, blue circles Normal." |
| 0:25 | Drag the 3-D field to turn it, then press **Reset view**. Click the amber diamond labelled **c07**. | The inspector shows Row 7: 0 s, 1,032 bytes sent, 0 received, Suspicious. | "Row 7 sent a thousand bytes and got nothing back. The tree's first question is about bytes sent, so this pattern is flagged." |
| 0:45 | Change **Model** to **Random forest · 3 features**. | The count becomes **3 of 7**; one mark pulses; a note says row 4 changed to Normal. | "A second model disagrees about row 4. Disagreement tells us the record is near a boundary: a person should look at it." |
| 1:05 | Click **Analyze your CSV**. Drag `example_invalid.csv` onto the page. | A clear error: *Data row 2, column 'bytes_sent' has '-20'…* and "Nothing was labelled". | "Python checks every value. A negative byte count is impossible, so it refuses the whole file and names the row, rather than guessing." |
| 1:25 | Open **Try an example CSV** → **Classroom demo, 3 columns**. | Results: 7 records, **4** Suspicious, **3** Normal; the table of rows. | "The file went to a Python server on this computer, which ran the same code as our command-line tool. It was never saved." |
| 1:40 | Click **Alerts** (the tab shows a **4**). Click **Group by inputs**. | 4 alerts; rows 2 and 6 grouped together (identical inputs). | "Rows 2 and 6 are identical: zero seconds, zero bytes. A model can only ever give identical inputs the same answer." |
| 2:00 | Click **Table**, then the **Nothing received** filter. | 3 of 4 alerts; select row 7 to see its details. | "Filters describe values only, never causes. We never invent an attack name for your data." |
| 2:15 | Click **Attack Statistics**. Scroll to the labelled test section. | Original tree: caught **670 of 1,532**; portsweep **450 of 451**; nmap **0 of 245**. | "On 25,195 labelled test records it catches port sweeps almost perfectly but misses every nmap scan." |
| 2:35 | Click **Model Performance**. Point at the default tree's row. | Accuracy **96.0%**, recall **43.7%**; baseline recall 100%. | "Ninety-six percent accurate, yet it misses more than half the attacks, because 94% of the test is normal traffic. That is why we report recall." |
| 2:55 | Stop. | | "So: a working, honest pipeline, and a clear picture of what it can and cannot do." |

## If something goes wrong

| Problem | What to do |
|---------|-----------|
| The page shows **The prediction server isn't reachable** | The PowerShell window was closed. Run `.\start_dashboard.cmd` again, then press **Try again**. |
| `port 8765 is already in use` | The dashboard is already running: just open http://127.0.0.1:8765. |
| The 3-D view looks crowded on a small projector | Press **Flat** next to "Prediction field" for the 2-D chart. |
| You lose your place | Click the tab names; every page keeps its results while you move around. |

## A shorter, 1-minute version

Overview (4 of 7, switch model to 3 of 7) → Analyze CSV with the classroom example →
Alerts grouped (rows 2 and 6) → Model Performance (96% accuracy, 44% recall).
