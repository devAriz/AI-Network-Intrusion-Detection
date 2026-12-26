# Documentation

This first-semester project reads a CSV of recorded network connections and labels each row
**Normal** or **Suspicious**. It runs on one computer. A flag asks a person to look more closely.
It does not prove an attack.

## The project in seven steps

1. **Problem.** A person cannot read thousands of connection records by hand.
2. **Data.** NSL-KDD is public and labelled. It was simulated in 1998.
3. **Three-input tree.** Our first model asks at most six yes/no questions.
4. **Why accuracy misleads.** The tree was 96.03% accurate on held-out training rows but caught only
   670 of 1,532 attacks.
5. **16-input forest.** On KDDTest+, our only clean test, it caught 80.54% of attacks with 84.66%
   accuracy. It flagged 962 of 9,711 normal records (9.91%).
6. **Live demo.** Label a file, explain an alert and replay recorded port scans.
7. **Limits.** The data is old, attacks are missed, and no model reached both 90% recall and 90%
   accuracy.

## Choose a document

| I want to… | Open |
|---|---|
| Install and start the dashboard | [Installation guide](INSTALLATION_GUIDE.md) |
| Read the full story with results and limits | [Project report](PROJECT_REPORT.md) |
| Present | [Slides](NIDS_Final.pptx), [presentation guide](PRESENTATION_GUIDE.md) and [three-minute demo](DEMO_SCRIPT.md) |
| Prepare for the viva | [Viva on one page](VIVA_ONE_PAGE.md), then the [long viva guide](VIVA_GUIDE.md) |
| Understand how the program works | [System architecture](SYSTEM_ARCHITECTURE.md) |
| See what was tested | [Test summary](TEST_SUMMARY.md) |
| Record who did what | [Group responsibilities](GROUP_RESPONSIBILITIES.md) |
| Try the experimental Live Monitor | [Installation guide, step 7](INSTALLATION_GUIDE.md#7-optional-try-live-monitor) |
| Learn about Attack Radar | [Radar demo guide](RADAR_DEMO.md) and [radar data notes](RADAR_DATA.md) |

Attack Radar and the classroom game work from the full project or a GitHub clone. They are hidden in
the submission ZIP. Live Monitor is experimental and still being tested. NSL-KDD and the paper by Tavallaee et al. must be cited wherever the data is used.
See the [references](PROJECT_REPORT.md#references).

The [project README](../README.md) lists the source files.
