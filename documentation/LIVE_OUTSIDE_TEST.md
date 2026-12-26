# Outside test on CSE-CIC-IDS2018

The method below was written on 25 December 2026 **before** the model saw any of this data. Results are added at the end.

**Question:** does the finished live model still find port scans and floods in another network, one year later?

Nothing is trained, tuned or changed because of this test. A bad result is reported like a good one. The 3 January decision does not depend on it.

## The data

| | |
|---|---|
| Dataset | CSE-CIC-IDS2018, corrected version by Liu, Engelen, Lynar, Essam and Joosen |
| Page | https://intrusion-detection.distrinet-research.be/CNS2022/Dataset_Download.html |
| File | https://intrusion-detection.distrinet-research.be/CNS2022/Datasets/CSECICIDS2018_improved.zip |
| Size | 10,426,851,729 bytes (10.4 GB), 36.0 GB unpacked. We never unpack it |
| SHA-256 | `7f7b6f8065a88527bcb6e1579f088e1d0480a49903c5fd7e4e907ab238344f6e` (our own calculation; the site gives none to compare with) |
| Downloaded | 25 December 2026, once |
| Stored | Outside the project. It is not in this repository |

**Terms.** The University of New Brunswick, which publishes the original, writes: "You may redistribute, republish, and mirror the CSE-CIC-IDS2018 dataset in any form. However, any use or redistribution of the data must include a citation to the CSE-CIC-IDS2018 dataset and a link to this page in AWS" ([licence](https://www.unb.ca/cic/datasets/ids-2018.html), [AWS page](https://registry.opendata.aws/cse-cic-ids2018/)). The page of the corrected version offers the file for download, asks for its paper to be cited, and gives no separate licence. We use the data only on this laptop and share only the counts below.

**Cite:** I. Sharafaldin, A. Habibi Lashkari and A. A. Ghorbani, *ICISSP*, 2018, and L. Liu et al., *IEEE CNS*, 2022.

## The method

- Script: `live_outside_test.py`. It uses the same functions as training (`live_train.py`): TCP and UDP only, 30-second windows for each pair of devices, the same numbers, and "Attempted" attacks left out.
- Model: `artifacts/live_v1/` at its fixed level of 0.30. The model search had no winner, so this is the only model.
- All ten days are used. Each attack type in the file is reported separately, under the name the dataset gives it.
- False alarms are reported as a count, as a share of normal windows, and per hour.
- It is run once. The script refuses to run again when results exist.

## What to keep in mind

- This is a large network of several hundred machines, not two laptops. More device pairs mean more chances for a false alarm, so **false alarms per hour cannot be compared** with our hotspot. The share of windows can.
- The machines had public internet addresses, so real scanners from the internet may appear among the rows called normal.
- Some attack types here do not appear in our training data.
- The tool that cut this traffic into connections is the dataset's, not our live capture.

## Results

Run once on 25 December 2026, all ten days, 131.4 hours of traffic. The counts per day are in `documentation/live_outside_test.json`. The model and its level of 0.30 were not changed.

| Attack type (name in the dataset) | Windows caught | Share |
|---|---:|---:|
| **Port scans** (Infiltration - NMAP Portscan) | **315 of 444** | **71%** |
| **Floods from one attacker:** DoS Hulk | **27 of 27** | **100%** |
| DoS GoldenEye | 27 of 33 | 82% |
| **Floods from ten attackers at once:** DDoS-LOIC-UDP | 317 of 330 | 96% |
| DDoS-HOIC | **385 of 1,096** | **35%** |
| DDoS-LOIC-HTTP | **10 of 891** | **1%** |
| Slow DoS: DoS Slowloris | 84 of 85 | 99% |
| Password guessing: SSH-BruteForce | **0 of 183** | 0% |
| Botnet Ares | **0 of 5,945** | 0% |
| Web attacks (Brute Force, SQL, XSS) | 0 of 266 | 0% |
| Infiltration (download, contact with the attacker) | 0 of 257 | 0% |

**False alarms:** 5,047 of 24,401,395 normal windows (0.02%). On Friday of CICIDS2017 it was 0.03%. In this large network that means about 38 an hour, which would be too many for one person to check.

## What it means

- **Port scans carry over.** The model caught 71% in a different network with a different scan. On Friday it was 28 of 36 (78%).
- **Floods from one attacker carry over.** Hulk and GoldenEye were in the training data too, from another network.
- **Web floods shared by ten attackers are mostly missed.** The model judges one device at a time. We looked at the missed windows afterwards: each LOIC-HTTP attacker made about 330 connections in 30 seconds and each HOIC attacker about 930. The caught HOIC windows had about 1,200. This fits the 1,100 to 1,500 that a flood needs (see the plan). It is a real limit of our design.
- **Password guessing was missed completely.** The scores were around 0.26, just below the level. We did not lower the level, because that would be tuning on test data. It confirms that we should not claim password guessing.
- **Botnets are missed**, as on Friday.
- Counting everything, it caught 1,165 of 9,557 attack windows (12%). That number mostly shows how many windows are botnet, so we report each type.
- Windows of one attack are alike, so hundreds of windows are still only a few independent examples.
