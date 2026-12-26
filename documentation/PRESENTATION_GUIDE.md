# Presentation guide

Use the [10 slides](NIDS_Final.pptx) with the [live demo](DEMO_SCRIPT.md). The full words for each
slide are in the speaker notes in PowerPoint. This page gives the order, the times and one key
message per slide. For questions, use [Viva on one page](VIVA_ONE_PAGE.md).

## The 30-second introduction

> Our project reads recorded network connections and labels each one Normal or Suspicious on this
> laptop. A simple tree looked 96% accurate, but it missed more than half of the attacks in that
> example. On our clean test, a bigger model caught 80.54% of attacks but flagged 9.91% of normal
> connections by mistake. Every alert needs a person to review it.

## The ten-minute plan

The slides take about seven minutes and the demo takes three.

| Slide | Start | Key message |
|---|---|---|
| 1. Title | 0:00 | Say your names and what the project does in one sentence. |
| 2. The problem | 0:20 | A connection leaves a record. We want to pick the records that a person should review. |
| 3. The data | 1:00 | NSL-KDD is public and labelled. We trained on 100,778 records and kept 22,544 for one clean test. |
| 4. Model 1, the tree | 1:45 | Three inputs, at most six questions. Read two steps of row 7's path, then its leaf. |
| 5. Why accuracy misleads | 2:35 | 96.0% accurate, but only 670 of 1,532 attacks caught. This is the most important idea in the talk. |
| 6. Model 2, the forest | 3:35 | 16 inputs and 64 trees. An alert starts at a score of 0.20. |
| 7. Clean test | 4:20 | 1,364 more attacks caught and 657 more false alarms. No model reached both 90% targets. |
| 8. How it runs | 5:20 | Everything stays on one laptop. A bad file is refused. |
| 9. Live demo | 5:50 | Switch to the dashboard. Two minutes for the main pages, then 60 seconds of Attack Radar. |
| 10. Limits | 8:50 | Old data, missed attacks and false alarms. An alert is not proof. Invite questions. |

**If you have only seven minutes,** skip slide 8 and stop the demo after its first two minutes. Show
picture 3 on slide 9 instead of playing Attack Radar.

## Numbers that must not be mixed up

| Data | Records | What it is for |
|---|---:|---|
| Classroom example | 7 | Showing the clicks. It has no true labels, so it cannot give an accuracy. |
| Held-out KDDTrain+ | 25,195 | The example of misleading accuracy on slide 5. It is retrospective, not our final test. |
| KDDTest+ | 22,544 | The only clean test. All results on slide 7 come from it. |
| Attack Radar test | 85,115 | A different dataset and model, for port scans only. Never compare it with slide 7. |

## Delivery tips

- Rehearse twice with a timer on the laptop you will use.
- Explain recall in plain words: "of all the attacks, how many did we catch?"
- Say the false alarms every time you say the recall.
- If the demo fails, stay on slide 9. Its three pictures show the same steps.
- Attack Radar needs the full project or a GitHub clone. It does not work from the ZIP.
- Plan who speaks when with [group responsibilities](GROUP_RESPONSIBILITIES.md).
