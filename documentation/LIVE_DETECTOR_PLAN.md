# Live attack detector: plan

> This is our own planning record for the experimental Live Monitor, which is still being tested. The
> branch `feature/live-detector` and the tag `stable-backup` named below exist only in our own copy.

## Context

The project labels recorded traffic only. We want one small model a beginner can explain that watches live traffic and alerts on **noisy connection patterns: port scans and connection floods**. It judges how one device behaves towards another over 30 seconds. It does **not** detect hidden malware or botnets, and the page, report and presentation must say so.

**What we claim (narrowed after the review on 24 December):** it can flag port scans and floods made of short, new IPv4 connections that reach this laptop. Password guessing is shown only as a scripted example of repeated logins, not as something the detector is claimed to find.

It is used in the presentation only if it passes the rule on 3 January. The presentation is on 6 January. Otherwise we present `stable-backup`.

**Your decisions (24 December):** attacks come from a second laptop; day-one recordings are for fixing bugs only; recordings and presentation use our own hotspot (a group member's Jazz 5G hotspot); if it passes, it takes the 60-second Attack Radar slot.

**Status:** approved on 24 December. Dates moved the same day to fit the 6 January presentation. An engineering review the same day changed the claim, the decision rule and the hotspot check. See "Engineering review" at the end.

**Until the 3 January decision, `stable-backup` is the presentation version.**

## What I measured in the dataset

TCP and UDP only, using your window rule. No model was trained.

| Day | Attack windows | What they are |
|---|---:|---|
| Monday | 0 | none |
| Tuesday | 248 | FTP and SSH password guessing |
| Wednesday | 139 | floods and slow DoS, Heartbleed |
| Thursday | 240 | 110 port scan, 98 web attack, 32 infiltration |
| **Friday (test)** | **355** | **279 Botnet, 40 DDoS, 36 port scan** |

1. **Most Friday attack windows are Botnet**, which we do not claim to detect. One overall recall figure would mislead, so we report each attack type separately.
2. **Friday has no password guessing.** Only our own recordings test it on unseen data.
3. **About 24% of normal connections pause for over 5 seconds**, and the dataset keeps them whole for up to 120 seconds. The live idle rule must not count them again (see "When a connection ends").
4. Friday's scans and DDoS each come from one source address, so they are few independent examples.

## The model (exactly as you specified)

- **Rows:** protocols 6 and 17; one row per source IP, destination IP and 30-second window; window = floor((Timestamp + Flow Duration) / 30 s).
- **Features:** `connections, ports, same_port, no_reply_share, avg_sent, avg_received, avg_seconds`.
- **Labels:** attack if the window has any attack flow not marked "Attempted". Drop windows whose only attack flows are "Attempted".
- **Model:** `RandomForestClassifier(n_estimators=60, max_depth=12, min_samples_leaf=3, random_state=42)`, alert at probability >= 0.30.
- **Split:** train Monday-Thursday, test Friday. IP addresses only group rows and are never inputs.
- **Units:** `Flow Duration` is in microseconds, so divide by 1,000,000 for `avg_seconds`.

## Files

| File | Job |
|---|---|
| `live_features.py` | The feature list, the window rule and **one** function that turns a table of finished connections into the seven features. Training and live use both call it. |
| `live_train.py` | Reads the zip by path, one day at a time, needed columns only (this laptop had 2 GB of free memory). Checks the zip with `radar_data.sha256` and `ARCHIVE_SHA256`. Trains, reports per attack type, saves `artifacts/live_v1/`. Also scores our recordings. |
| `live_capture.py` | Scapy capture and connection tracking. Split from `live_detector.py` to keep both short. |
| `live_detector.py` | Windows, alerts, `--record` and the command line. |
| `live_records.py` | Status file, recordings, and the names that replace addresses. |
| `live_test_attacks.py` | Safe test traffic and the small practice server it targets. |
| `live_decision.py` | Scores the day-two recordings with the 3 January rule. It only reads files. |
| `start_live_demo.cmd` | Starts the dashboard, the detector and the practice server in minimised windows and opens the Live Monitor page. `loopback` practises on one laptop. It refuses to start if a detector is already watching another adapter. |
| `requirements-live.txt` | `scapy==2.8.0`. Already in `.venv312`; no other version changes, because the Radar model checks them. |
| `tests/test_live_features.py`, `test_live_detector.py`, `test_live_api.py` | Python tests. |
| `frontend/src/components/LiveMonitorPage.jsx`, `frontend/src/useLiveState.js` | The new tab. |

**Edited:** `serve_dashboard.py`, `frontend/src/views.js`, `App.jsx`, `Masthead.jsx`, `radarApi.js` (export `requestJson`), `package_submission.py`, `.gitignore`, and the tests named below. `serve_dashboard.py` is not hash-locked. **No locked file changes.**

## How live packets become the seven features

```
packet -> connection -> finished connection -> 30-second window -> 7 numbers -> model -> alert
```

1. Capture IPv4 TCP and UDP on the hotspot adapter. IPv6 is left out because the dataset is IPv4; we state this limit.
2. Group packets by the two addresses, two ports and protocol. **Whoever sends first is the source.** For TCP that is the sender of the SYN, the packet that opens a connection.
3. For each connection keep: start, last packet, bytes sent, bytes received.
4. Count **data bytes only**, worked out from the header lengths. This matches the dataset: a bare refusal (RST) is "no reply", and Ethernet padding is not counted.
5. When it ends, write one row: end time, source, destination, destination port, protocol, sent, received, seconds.
6. `live_features.py` groups the rows with the same code as in training. **The rows themselves are only approximately the same**, because CICFlowMeter, the tool that made the dataset, splits traffic into connections by other rules.

### When a connection ends

| Event | Rule |
|---|---|
| RST | Ends now. |
| FIN | Ends when both sides have sent one. If only one does, the idle rule ends it. |
| No packets for 5 seconds | Ends. Its end time is its **last packet**, matching Timestamp + Duration. |
| Open for 120 seconds | Ends, because the dataset cuts there too. |

- **A new TCP connection needs a SYN.** Late packets after an idle end are ignored, so a paused connection is counted once. A repeated SYN on an open connection is not a new one. Windows also retries a refused connection from the same port, and each of those tries counts, as in the dataset (fix 2).
- UDP has no SYN, so a paused UDP conversation can count twice. Both rows keep the first speaker as the source, for up to 120 quiet seconds (fix 3). We watch this in the normal-use recording.

**Known differences from the dataset,** checked in the CICFlowMeter source on 24 December:

| Situation | Dataset | Live | Decision |
|---|---|---|---|
| TCP pause over 5 seconds | Same connection | Ends, and the rest is **never seen** | Keep. An alert cannot wait 120 seconds. State it as a limit |
| Over 120 seconds, still busy | A new row, same direction | The same | Done, fix 1 |
| New SYN soon after a refusal | A new connection | The same | Done, fix 2 |
| First packet seen is the SYN-ACK | Direction worked out | Ignored | Keep. Rare, and only at the start |
| After both FINs | Waits for the last ACK | Ends at once | Keep. The ACK carries no data |

So the detector does **not** watch all network activity. It misses the rest of paused downloads, videos and calls, connections opened before it started, and all IPv6 traffic.

### Alert timing

A window is scored 6 seconds after it closes: 5 for idle connections, 1 spare. An attack that fills a window alerts about 36 seconds after it starts. In the worst case, when only the second window is strong enough, it takes about 66 seconds and **misses the 60-second limit**. We keep the rule and do not tune the start time.

Replaying one loopback recording with 30 start moments gave first alerts after 7 to 54 seconds. The hotspot may differ.

Back-to-back alerts for the same source and destination, with no gap over 60 seconds, show as one alert.

## Slow or dropped capture

- The capture callback only reads headers and updates a connection. Scoring runs in a separate thread. Packets are never stored.
- The page shows **lag** (time now minus packet time) and **dropped packets**, counted by Npcap. Any dropped packet, lag over 5 seconds, or over 20,000 open connections marks the window "capture unreliable". It is never shown as "all clear".
- **Count check, done 24 December on this laptop's loopback:** 1,000 answered, 100 refused and 100 UDP connections were all counted, quiet and with up to about 35,000 other packets a second. The first version lost connections at about 22,000 a second while lag stayed at 0.31 seconds, so lag alone is not a safe warning. That is why drops are counted and Npcap gets a 32 MB buffer.
- These are loopback results. We do not claim any packets-per-second capacity for Wi-Fi.
- **Zero dropped packets does not prove that everything was seen.** We read only Npcap's buffer counter. Losses in the network card or over the air do not appear there. The hotspot count check below is therefore required.
- While the detector is behind, idle connections must be judged by the time of the packets already read, not by the clock.
- If no update arrives for 5 seconds, the page says "Detector stopped". If the adapter disappears, the detector says so and exits.

## Windows permissions

- Npcap 1.90 allows non-administrators on this laptop. Loopback capture works in a normal PowerShell window, and the Wi-Fi adapter opens there too. Capture over the hotspot is not tested yet.
- The practice server needs **one inbound firewall rule**, added once as administrator, limited to its two ports, the Wi-Fi adapter and the second laptop's address, and removed after the presentation. The scan's own probes need no rule, but **the test tool first contacts the practice server, so without the rule no test starts**. If the hotspot gives the second laptop a new address, change the rule too.
- With the firewall on, Windows usually **drops** a probe to an unused port without answering. The dataset's scans were mostly **refused**: 25,604 of the 29,089 Thursday scan rows have a reset and no data, and 2,423 have no answer at all. For made-up windows of 500 ports, the saved model scores refused probes 0.74 and silent ones 0.59 to 0.74, so both should alert. Only the hotspot check can show it.
- Windows sees the hotspot as a Public network. We leave the firewall on.

## Hotspot check (27-28 December)

All of these must hold on the real laptops, with Windows Firewall on. If one fails and cannot be fixed by 31 December, we present `stable-backup`.

1. Capture works in a normal, non-administrator PowerShell window.
2. The detector prints the hotspot address of the Wi-Fi adapter, and any VPN is off.
3. A known exchange with the practice server appears in the recording in both directions, with data sent and received.
4. Each laptop can reach the other.
5. **Count check:** the page visits the practice server accepted equal the finished connections to port 8900 in the recording, leaving out the START and END messages. Do it once quiet and once during a large download. An unexplained difference fails the check.
6. The scan appears in the recording with about 500 ports, and we note whether the ports refused or stayed silent.

## Privacy

- Capture only on our own hotspot, with everyone connected to it told first.
- Never save packet contents, website names or packet files. `--record` saves one line per finished connection, with addresses replaced by `this-laptop`, `device-1`, `internet-1`.
- The page shows local addresses but replaces internet ones with "internet device 1". The audience needs the local address to see that the alert names the second laptop. `status.json` therefore holds local addresses too. It stays on this laptop and is not a recording.
- Status and recordings go in `%LOCALAPPDATA%\NIDS-live\`, outside the project, because the project folder is in OneDrive.
- The dashboard stays on `127.0.0.1`. The classroom server uses an allowlist, so it blocks the new route already; a test will confirm it.

## Test traffic (`live_test_attacks.py`)

Runs on the second laptop. `--serve` on this laptop starts a practice server that says "wrong password" to everything and has no real accounts.

| Test | Starting settings |
|---|---|
| Port scan | 500 ports, ordinary connections |
| Flood | about 100 connections per second for 40 seconds, to the practice server only |
| Password guessing | 10 guessers at once for 45 seconds, 3 made-up passwords per login, about 3 a second |

**Password guessing changed on 24 December, before any recording.** The first plan was about one login a second. The saved model gives that a score of 0.00, so it would never alert. The model learned from a tool that keeps about 10 logins open at once against an FTP server that waits 3 seconds after a wrong password and hangs up after 3. Our test now behaves like that. The model and the 0.30 level did not change.

What this means, and what we must say:

- **We do not claim password guessing detection.** The detector never sees passwords or failed logins, only connection counts, sizes and times. We call this test "a scripted example of repeated logins, similar to the training data". Slow guessing, one guess per login and guessing on web forms scored below 0.30.
- It needs about 20 finished logins from one device in a window. Logins to one other port in the same window can hide it.
- Our test was designed after seeing what the model recognises, so passing it is weaker evidence than for scans and floods. The test is now fixed and will not be changed again.
- Floods need roughly 1,100 to 1,500 connections in a window. The default 100 a second is well above that.

**Safety limits:** private addresses only, fixed caps on speed and time, and it refuses to start unless the target's practice server answers. That server writes each run's start time, so two different laptop clocks cannot spoil the 60-second measurement.

## Live Monitor tab

- `live_detector.py` runs in its own window and replaces a small `status.json` every second. `GET /api/live/status` in `serve_dashboard.py` only reads that file, so the web server never captures traffic or imports Scapy.
- Detector off returns HTTP 200 with `running: false`, because the browser tests fail on console errors.
- The page shows running/stopped, lag, connections in this window, and alerts with their seven numbers in plain words ("tried 498 different ports in 30 seconds"). It gives no attack name, because the model only says attack or normal.
- A fixed banner: it finds noisy patterns such as port scans and floods, it can miss long, paused and IPv6 connections, it does not find hidden malware or botnets, and an alert is an estimate, not proof.
- A window with no finished connections shows "No traffic seen", not "No alert", because the wrong adapter also looks quiet.
- `no_reply_share` is shown as "No data came back". A refused connection does get a reply, but one without data.
- Reuse `SpotlightCard`, `.scope-banner`, `.burst-banner`, `.stream-table` and `CopyCommand`. Copy the polling pattern in `useRadarState.js`, once per second and only while the tab is open.
- The tab hides if the model file is missing, as Radar does. The model stays out of the student ZIP (`DEVELOPMENT_ONLY`). The code goes in `SOURCE_FILES`.

## Pages to hide from the presentation

Add `hiddenInPresentation: true` in `views.js` and filter it in `Masthead.jsx:20`. Nothing is deleted, and direct links still work.

| Page | Presentation |
|---|---|
| Overview, Analyze CSV, Alerts, Model Performance | Show; the script uses them |
| Live Monitor | Show, last |
| Attack Statistics | Keep; Model Performance links to it and it answers questions |
| Sneak Past AI, About the Model | Hide |
| Attack Radar | Hide only if live passes. `#/radar` stays as the first backup |

**Only after a pass**, correct the text that says "offline" or "recorded traffic only": `Masthead.jsx:16`, `App.jsx:84`, `AboutPage.jsx:17,117`, `architecture.js:17`, `README.md`, `PROJECT_REPORT.md`, `VIVA_ONE_PAGE.md`, `DEMO_SCRIPT.md` and the slides.

## Tests

**Python**
- Features: a small hand-worked table gives the expected seven numbers; the 30-second boundary; "Attempted" windows dropped; no IP in the inputs.
- **Same answer both ways, for short connections:** made-up packets passed through the tracker give the same seven numbers as the matching dataset-style rows.
- Endings: RST, both FINs, one FIN, idle, 120 seconds, repeated SYN, late packets, padding.
- Lag, overload, dropped packets, a sleeping laptop and a part-way start mark a window unreliable. Recordings contain no real addresses.
- API: running, stopped, old, missing and damaged status files. Add the route to `blocked_gets` in `tests/test_radar_game.py:221`.
- `live_test_attacks.py` refuses public addresses and targets with no practice server.

**Browser:** new `live.spec.js` with a mocked endpoint (stopped, quiet, alert, unreliable). Add the page to `a11y.spec.js`. Update `routes.spec.js:8`, which clicks About.

**Existing checks:** every check in the [installation guide](INSTALLATION_GUIDE.md#6-run-the-tests) still runs in full. Independent checks run side by side, at most three at once because of memory. `ml_evaluate.py` and `radar_evaluate.py` are not run.

## Decision rule for 3 January

Use the live version only if **both** hold on unseen second-day recordings:

- at least **13 of 15** attack runs alert within 60 seconds of starting;
- at most **1 false alarm per hour** of normal use.

Fixed before day two, so we cannot adjust them afterwards:

- 5 port scans, 5 floods, 5 password-guessing runs, on a written run sheet with varied speeds and at least 2 quiet minutes between runs. With 13 of 15, every type must succeed at least 3 times out of 5.
- **All 15 runs stay in the count.** None is left out or repeated because of its result.
- A run succeeds only if a **reliable** window alerts from the attacking laptop to this laptop, that window overlaps the attack, and the alert comes within 60 seconds of the start. An alert from an unreliable window counts as a miss.
- **Who attacked:** `device-1` is only the first device seen, not necessarily the attacker. The attacker is the one device that contacted the practice server when the run started. If that is unclear, the run is a miss.
- **At least 360 complete, reliable normal-use windows** (3 hours) of browsing, video, a download and a call. Windows cut by starting, stopping, sleep or lost packets do not count towards the 360, so record about 3 hours 15 minutes.
- At most 3 alerts in those 3 hours. **An alert in an unreliable normal-use window still counts as a false alarm**, so bad capture can never help us.
- Report scans, floods and scripted logins separately. The five login runs were built to match the model, so say so next to the total.
- Code, model and settings are committed before day two. **Any later change means recording a new unseen day.**

**How `live_decision.py` applies the rule** (written on 25 December, before any recording). It changes nothing above. It only settles details the rule left open, always on the strict side:

- Attack runs and normal use are **two separate recordings**, because the script cannot tell browsing from a quiet minute between two runs. An attack during the normal recording means the rule is not met.
- Every START in `runs.csv` during the attack recording counts. There must be exactly 5 of each kind, with at least 2 quiet minutes between runs. A sixth scan is not allowed to replace a failed one.
- A run started while the detector was off is a miss.
- "The device that contacted the practice server when the run started" means a recorded connection to port 8900 or 8901 that was open within 1 second of the START time. Guessing has no END note, so it ends with its last connection to the practice server.
- False alarms are counted as the page shows them: alerts about the same two devices with no gap over 60 seconds are one. The script also prints the number of alerting windows.
- The limit stays at 3 false alarms, even if more than 3 hours are recorded.

```powershell
.\.venv312\Scripts\python.exe live_decision.py --attacks day-two-attacks --normal day-two-normal
```

## Fixes before day one (31 December)

Found or confirmed by the review. Each gets a test. The model, the 0.30 level and the attack settings do not change.

**All nine were done on 25 December**, each with a test that failed first. Two details:

- Fix 6: Ctrl+C now only sets a flag, so it cannot cut the scoring of a window in half. Connections still open at that moment end at their last packet.
- While testing fix 4 we found that the loss counter was read twice in one check, so a loss counted between the two reads was forgotten. It is now read once.

1. After 120 seconds, a busy TCP connection continues as a new row in the same direction, as in the dataset.
2. A new SYN after a refusal starts a new connection, as in the dataset. Windows retries a refused port, so a scan will show more connections. This also raises the score of a refused scan (0.74 to 0.99 for made-up windows). We do it because it matches the training data, and it is decided before any recording.
3. A UDP reply that arrives after 5 idle seconds is stored with sent and received swapped. Confirmed bug.
4. A packet loss noticed late can mark only the next window. Confirmed: a loss at 59.95 seconds left its own window "reliable". Mark the window before it too.
5. Alerts must say when their window was unreliable, on the page and in `alerts.csv`.
6. Stopping the detector throws away the last windows. Score them and mark them "stopped part-way through".
7. Refuse an adapter that does not use Ethernet-style packets. Some VPNs do not, and would look like a quiet network.
8. The practice server counts the page visits it accepted and writes the number in `runs.csv`, for the count check.
9. Correct the comment in `live_features.py` that says live numbers are made "in exactly the same way" as training.

After fixes 1 to 4, repeat the count check and the full loopback run. **Repeated on 25 December, both passed on loopback:** 1,200 of 1,200 connections at up to about 46,000 packets a second, and 500 rows for the 500 SYNs that Windows sent for 100 refused connections. In the full run the practice server accepted 4,000 page visits and the recording held 4,000, plus the 4 START and END messages. A 130-second connection became two rows with all of its 1,310 bytes. The real Wi-Fi and hotspot are still untested.

## Timetable

| Date | Work | Stop if |
|---|---|---|
| 25-26 Dec | Features, training, Friday results per type. Capture count check. | The Friday check below fails, or connection counts are wrong |
| 27-28 Dec | Detector, test tool, Python tests. Fixes 1 to 9. Hotspot check with both laptops. | A hotspot check item fails and cannot be fixed by 31 Dec |
| 29-30 Dec | Live Monitor tab and browser tests. | |
| 31 Dec | **Day-one recordings**, for fixing bugs only. | |
| 1 Jan | Last fixes, full checks, commit. No changes to the detector after this. | Checks still fail |
| 2 Jan | **Day-two recordings**: 15 attack runs and 3 hours of normal use. | |
| 3 Jan | Score day two and **decide**: live version or `stable-backup`. | The decision rule is not met |
| 4 Jan | Update the text and slides, record the backup video, practise the fallback, build the final ZIP. | |
| 5 Jan | Rehearse twice with a timer. No code changes. | |
| **6 Jan** | **Presentation** | |

**Friday check.** "Friday" is the dataset's Friday recording, which the model never sees in training. There is no earlier result to compare with, so we set the pass mark now, before training: at least 27 of the 36 port scan windows and 30 of the 40 DDoS windows must alert. False alarms are reported as a count and a rate. Botnet is reported separately and has no pass mark. Passing only means it is worth building the rest; our own day-two recordings make the decision.

## Falling back to `stable-backup`

The tag is commit `449a796`, where this branch started. All live work stays on `feature/live-detector`.

```powershell
git status -sb                          # commit any live work first
git switch --detach stable-backup
.\.venv312\Scripts\python.exe serve_dashboard.py
```

- The built page (`frontend/dist`) is not in Git. A normal start rebuilds it with npm, so do this at home, **not** in the classroom, and do not use `--no-build`.
- `git switch feature/live-detector` returns to the live work.
- **Presentation order:** show **one** attack, the port scan. Start it about 40 seconds before the live slot, while the previous page is still on screen, because an alert can take up to about 66 seconds. Explain its seven numbers and the limits. Floods and logins stay in the report.
- **During the presentation:** if no alert is on screen 60 seconds after the scan started, or live fails in any other way, open `#/radar`, then use a screen recording made on 4 January. Say clearly that it is a recording.

## Risks

| Risk | What we do |
|---|---|
| Our traffic differs from the 2017 dataset | Day-two recordings decide, not the Friday score |
| Password guessing is untested on Friday, and our test was fitted to the model | Not claimed; report our 5 runs separately |
| Live connections are cut differently from the dataset | Known differences listed; fixes 1 and 2; claim only short, new connections |
| Too much to explain in a first-semester viva | Show one alert; everyone practises packet, connection, window, seven numbers, score |
| Botnet lowers the overall Friday score | Report by type and state the limit |
| Friday may already have shaped the method | Call Friday a check, not a clean final test |
| Ordinary busy browsing looks like an attack | 3 hours of normal use; no change to the 0.30 level |
| Scapy drops packets | Count check by 26 Dec; "unreliable" label |
| Hotspot blocks device-to-device traffic | Check by 28 Dec; a second phone or a small router as backup |
| 15 runs from our own tool is a small sample | Say "13 of 15 of our tests", never "87% of attacks" |
| Work runs late | A missed stop point means `stable-backup`. 4 and 5 January are for slides and rehearsal, not new code |

## Answers and open points

- **Presentation:** 6 January.
- **Network and devices:** a group member's Jazz 5G hotspot and our own laptops.
- **Second laptop:** a group member will install Python 3.12.
- **Still open:** ask the teacher whether a live capture and test attack demo between our own two laptops is allowed.

## How we will know it works

1. `live_train.py` run twice gives the same Friday results, listed by attack type.
2. The detector counts exactly the number of connections the test tool sent.
3. With the dashboard at `http://127.0.0.1:8765/#/live`, each of the three tests from the second laptop raises an alert, and stopping the detector shows "Detector stopped".
4. All new and existing checks pass, and a trial ZIP builds without the live model and hides the tab.
5. The fallback has been practised once from start to finish.

## Engineering review, 24 December

Ten findings were checked against the code, the dataset and the CICFlowMeter source. All ten were at least partly right.

| # | Finding | Result |
|---|---|---|
| 1 | Live connections differ from training | Accepted. Differences listed; fixes 1, 2 and 9; claim narrowed |
| 2 | Firewalled ports act differently from closed ones | Accepted. Hotspot check item 6; new label |
| 3 | The rule can reward bad capture | Accepted. Rule tightened; fixes 5 and 6 |
| 4 | Zero drops does not prove complete capture | Accepted. Count check required; fixes 4 and 8 |
| 5 | Downloads, video and calls can disappear | Accepted. Stated as a limit; fix 1 |
| 6 | Password guessing is an overclaim | Accepted. Removed from the claim |
| 7 | Loopback does not prove Wi-Fi | Accepted. Hotspot check; fix 7; narrower firewall rule |
| 8 | UDP, broadcast and multicast | Bug accepted, fix 3. UDP stays in the model |
| 9 | Recordings do not prove who attacked | Accepted, except aliases in `status.json` |
| 10 | Too ambitious for the viva | Accepted. One attack shown, started early |

**Not accepted:**

- **Aliases in `status.json`:** the page needs the local address, so the audience can match it to the second laptop.
- **Removing UDP from a future model:** that is a new model and a new evaluation. There is no time before 6 January.
- **Network-card offloading distorts the sizes:** it changes how many packets we see, not the total data. We add up bytes and never count packets.
- **The 20,000 limit must also cap memory:** half-open connections end after 5 quiet seconds, which limits the build-up in our tests.
- **"The dataset ZIP is missing":** it is kept outside the project on purpose, and training checked its SHA-256.

## Reviews, 25 December

Three read-only reviews: bugs and threads, an examiner's view, and data leakage and numbers. Only problems that we could confirm were fixed. Each code fix got a test, except the brackets and comments.

| Finding | Result |
|---|---|
| One broken UDP packet could stop the detector | Confirmed and fixed. Such packets are ignored |
| The page said "Watching" during the first, incomplete window. A test started then would count as a miss | Confirmed and fixed. It says "Starting" until a test can count |
| The last status could get lost if the page read the file at that moment | Fixed. It is written again |
| `live_decision.py` counted a recording twice if it was named twice | Confirmed and fixed. The rule is then not met |
| A run on the same day that no recording covers was not mentioned | Fixed. The script lists it, and the group must explain it |
| Packet times and the Windows clock could drift apart | Measured on loopback for 65 seconds: about 0.04 seconds in 3 hours 15 minutes. No change |
| Empty windows count towards the 360 | Kept, because the rule asks for complete and reliable windows. The script prints how many were empty |
| Repeated alerts about the same two devices count as one false alarm | Kept, as the page shows them. The script also prints all alerting windows |
| Examiner: do the numbers match, and is every claim supported? | All numbers matched. Unclear sentences in the drafts, this plan and code comments were corrected |
| Leakage: did test data or Friday reach the model search? | No leak that changes the result. "No winner" was confirmed |
| Some sentences about the model search claimed too much | Corrected. A section with its limits was added to `LIVE_MODEL_SEARCH.md` |
| Final browser run: one page load failed with "connection refused" | The likely cause is that the dashboard let only 5 new connections wait. It now lets 64 wait, with a test. The full browser run then passed |

**One more reason not to claim password guessing.** In a real loopback recording, a single other connection between the same two addresses fell into the login run's first window. The score dropped below 0.30 there, and the alert came only after 65 seconds.
