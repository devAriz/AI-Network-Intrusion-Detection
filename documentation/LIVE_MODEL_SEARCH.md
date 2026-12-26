# Is there a better live model? Plan and winning rule

Written and committed on 25 December 2026, **before any candidate was trained**. Results are added below the plan afterwards. The plan itself is not changed.

`artifacts/live_v1/` stays untouched and stays the default. This search can only produce a **candidate**. The detector is not switched to it.

## What may be used

- Every choice uses CICIDS2017 **Monday to Thursday only**. `live_search.py` cannot open Friday.
- Friday's results for the current model were already known (39 of 40 floods, 28 of 36 scans, 20 false alarms). They play no part in any choice here.
- Rows, labels and 30-second windows are the same as for the current model (`live_train.py`).

## The two halves

Every attack is cut into an **early half** and a **late half**, at the moment when half of its attack windows are over. Attacks that overlap in time count as one. The time between attacks, and all of Monday, is cut in the middle. Then all windows of all devices in that time go to the same half.

- A window is never in both halves, and the **2 windows after every border are left out**, so neighbouring near-copies cannot leak from one half into the other.
- Counted before the search, without any model:

| Windows | Scans | Floods | Guessing | Slow DoS | Heartbleed | Web attacks | Infiltration | Normal | Hours |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Early halves | 46 | 22 | 119 | 34 | 4 | 45 | 22 | 155,481 | 16.0 |
| Late halves | 60 | 24 | 121 | 33 | 5 | 45 | 9 | 137,827 | 16.0 |

"Floods" are DoS Hulk and GoldenEye. Slowloris and Slowhttptest are listed as slow DoS, because they keep a few connections open instead of opening many.

## Step 1: search (60 settings, early halves)

Train on the **late** halves, score the **early** halves, seed 42. This step never scores a late half, so step 2 is a fresh comparison.

- **60 settings:** 4 logistic regressions, 10 random forests, 8 extra trees and 8 histogram gradient boostings, each with the current seven numbers and with ten. The full list is `planned_settings()` in `live_search.py`.
- **The three extra numbers** (`live_features.py` calculates them from live traffic with the same code):
  - `same_size_share`: the share of connections that sent the most common number of bytes, because attack tools repeat themselves.
  - `empty_share`: the share of connections that carried no data in either direction.
  - `ports_per_connection`: different ports tried, divided by the number of connections.
- IP addresses, port numbers and times of day are never inputs.
- **Two checks for each setting:** the time check above, and the **left-out check**, where every attack window of one whole family is removed from training and then scored. In step 1 only scans and floods are left out, one at a time. In step 2 all seven families are.
- **Search score:** the average of four shares: scans caught and floods caught, in the time check and in the left-out check.
- **Alert level:** from 0.05 to 0.95 in steps of 0.05. Each setting gets the level with the best search score among the levels with **no more false alarms than the current model** has on the same early halves. With equal scores, fewer false alarms win, then the lower level.
- The best three settings go to step 2. With equal scores, fewer false alarms win, then the simpler one.

## Step 2: decide (late halves, 10 repeats)

Train on the **early** halves, score the **late** halves: a later-time check within each attack. The current model (level 0.30) and the best three are each trained 10 times, with 10 different row orders and seeds (1 to 10). Levels from step 1 are fixed.

**A candidate wins only if all of this holds, on average over the 10 repeats:**

1. **Clearly more:** it catches at least **3 more scan windows or 3 more flood windows** than the current model, the gain is more than **twice the normal variation** (the larger standard deviation of the two models over the repeats), and it is ahead in at least **9 of 10** repeats.
2. **Neither gets worse:** for scans and for floods, it is not behind by more than **0.5 windows** in the time check, nor by more than **1 window** in the left-out check.
3. **False alarms do not rise:** its average number is not higher than the current model's.

If several win, those within 1 window of the best total gain count as equal, and the simplest is taken: fewer input numbers first, then logistic regression, then forests, then boosting, then fewer trees. If none wins, **we keep live_v1** and Friday is not opened again.

## Step 3: only if a candidate wins

1. Train it on all of Monday to Thursday with seed 42 and its fixed level, save it in `artifacts/live_v2_candidate/`, and commit it.
2. Then score Friday **once**, for the current model and the winner. This is a **re-used check**, not a clean test, because Friday has been seen before. Nothing is changed afterwards.

## What this cannot show

- The two halves of one attack come from the same tool and the same machines, so the time check is optimistic. The left-out check is hard on purpose.
- 46 to 60 scan windows and 22 to 24 flood windows are few. One window is about 2% of the scans and 4% of the floods.
- Nothing here measures our own hotspot. Only the day-two recordings do that.

---

# Results (25 December 2026)

**Nothing wins. We keep `live_v1`.** There is no `live_v2_candidate`, and Friday was not opened again. All counts are in `documentation/live_model_search.json`.

## Step 1: search

47 of the 60 settings had an alert level with no more than the current model's 48 false alarms on the early halves. The other 13 (11 boosting settings, 2 logistic regressions) had none. An extra check of two of them, not saved in the JSON file, showed that this is real and not a mistake in our script. "Boosting 100, rate 0.1, 15 leaves" gave 148 normal windows a score of 0.95 or more, and "logistic regression, C=1, balanced" gave that to 1,845. Both even did so for normal windows that they were trained on (100 and 1,782).

| Setting | Level | Search score | Scans (46) | Floods (22) | Scans, left out | Floods, left out | False alarms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Extra trees 200, depth 20, leaf 3 | 0.15 | 0.785 | 45 | 20 | 20 | 18 | 13 |
| Extra trees 200, depth 12, leaf 3 | 0.10 | 0.785 | 44 | 20 | 21 | 18 | 27 |
| Extra trees 60, depth 12, leaf 3 | 0.10 | 0.774 | 44 | 20 | 21 | 17 | 27 |
| Best with ten numbers: logistic regression, C=0.01 | 0.20 | 0.584 | 28 | 19 | 0 | 19 | 38 |
| Current model | 0.30 | 0.521 | 45 | 20 | 7 | 1 | 48 |

All of the best four use the seven numbers. **The three extra numbers did not help.**

## Step 2: decide

Averages of 10 repeats on the late halves. Step 1 never scored them, but it did train on them, so its choice of the best three is not fully independent. That can only help the candidates. "Current" is a copy with the settings of `live_v1`, trained on the early halves only, not the saved model itself. "±" is the standard deviation. The late halves cover 16.0 hours and 137,827 normal windows of a whole company network, not of one laptop.

| Windows caught | Current, 0.30 | Extra 200, depth 20 | Extra 200, depth 12 | Extra 60, depth 12 |
|---|---:|---:|---:|---:|
| **Scans** (60) | 52.8 ± 0.4 | 52.2 ± 0.4 | 53.1 ± 0.3 | 52.8 ± 0.8 |
| **Floods** (24) | **23.0** ± 0.0 | 22.0 ± 0.0 | 22.0 ± 0.0 | 22.0 ± 0.0 |
| Password guessing (121) | 115.0 ± 0.8 | 111.3 ± 2.2 | 4.9 ± 7.5 | 14.9 ± 14.4 |
| Slow DoS (33) | 26.5 | 26.0 | 26.0 | 25.9 |
| Heartbleed (5) | 3.0 | 0.0 | 0.0 | 0.0 |
| Web attacks (45) | 42.0 | 43.0 | 43.0 | 43.0 |
| Infiltration (9) | 0.1 | 0.0 | 0.0 | 0.0 |
| **False alarms** | **11.2** (0.70 an hour) | 12.0 (0.75) | 19.3 (1.21) | 20.2 (1.26) |

| Left-out check: that family was never in training | Current | Extra 200, depth 20 | Extra 200, depth 12 | Extra 60, depth 12 |
|---|---:|---:|---:|---:|
| Scans (60) | 5.4 ± 1.9 | 22.3 ± 5.7 | 28.5 ± 1.6 | 28.2 ± 2.5 |
| Floods (24) | 5.0 ± 6.6 | 17.9 ± 0.3 | 18.4 ± 0.5 | 18.3 ± 0.5 |
| Password guessing (121) | 0.0 | 0.0 | 0.0 | 0.0 |
| Slow DoS (33) | 13.0 ± 9.5 | 1.0 | 4.1 | 3.6 |
| Heartbleed, web attacks, infiltration (59) | 0.0 | 0.7 | 2.3 | 2.2 |

**Why none wins**

- None catches 3 more scan or flood windows in the time check. The largest gain is 0.3 scans.
- All three catch 1 flood window fewer in every repeat. The rule allows 0.5.
- All three have more false alarms on average.

## What we learned

- **None of the three finalists beat the current settings.** The other 57 settings were compared only in step 1, so we cannot say that no better model exists.
- **Extra trees were much better at a kind of attack that was left out of training** (22 to 28 scans instead of 5, and 18 floods instead of 5). For the one with depth 20 this came with about the same number of false alarms. Our rule was written before the search and asks for more in the time check, so this does not make them a winner. Changing the rule now would be choosing the result. It is a good question for future work.
- **No model recognised password guessing without having seen it in training.** That supports not claiming it.

## Limits that the reviews added

- **Few independent examples.** All flood windows come from one attacker and one server. All scan windows come from two machines on one afternoon. The "±" shows only how much the training varies, not how other attacks would turn out.
- **The halves are not fully separate.** Both belong to the same attack run, so they look alike. A connection can also last 120 seconds, which is longer than our 60-second gap. Both make the time check too easy, for all models in the same way.
- **False alarms are counted per pair of devices** in a whole company network. They cannot be compared with the hotspot rule.
