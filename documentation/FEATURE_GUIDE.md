# Choosing the right CSV for a model

Each row describes **one recorded connection**. A feature is a value the model reads from that row, such as the number of bytes sent. A schema is the list of features it requires. Start with the measurements you actually have. A zero means something was measured as zero. Leave a model out of the comparison if its measurements are unavailable.

## Try a file

In **Analyze CSV**, choose a model, then open its column list or select **Download a template**. The template has an optional ID and one example row. Replace that row with your records before analyzing. To try the 16- or 40-input model with the supplied data, select **Training example, 40 columns** (`data/example_ml_training.csv`). Both models learned from these 400 records, so use them only to practise.

**Model Performance** opens on KDDTest+, the only clean test. It includes the compact model and the original four. Choose **KDDTrain+ · retrospective** to see the 40-input model alongside the others. **Export both datasets** downloads aggregate scores for the eleven evaluated combinations.

| File or template | Model input counts it supports |
| --- | --- |
| `data/example_unlabeled.csv` | 3 |
| `data/example_extended.csv` | 3 and 9 |
| `data/demo_heldout_sample.csv` | 3 and 9 |
| 16-input template | 3 and 16 |
| 40-input template or `data/example_ml_training.csv` | 3, 9, 16 and 40 |

The count refers to required features. A 40-input template with an ID has **41 CSV columns**. The ID is for matching rows and never enters the classifier.

A model can use a **superset** of its inputs, meaning a file with all its required columns plus extras. More columns alone do not guarantee compatibility. The 16-input schema leaves out `land`, `wrong_fragment` and `urgent`, which the nine-input models need. A file with the 16 required fields plus those three can serve the 3-, 9- and 16-input models.

## Required headers

Use the names below in any order. They are case-sensitive. The tables later in this guide explain every field.

**3 inputs** for the original tree and forest

```csv
duration_seconds,bytes_sent,bytes_received
```

**9 inputs** for the original extended tree and forest

```csv
duration_seconds,bytes_sent,bytes_received,protocol_type,service,flag,land,wrong_fragment,urgent
```

**16 inputs** for the compact model

```csv
duration_seconds,bytes_sent,bytes_received,protocol_type,service,flag,hot,logged_in,count,srv_count,serror_rate,same_srv_rate,dst_host_srv_count,dst_host_same_src_port_rate,dst_host_diff_srv_rate,dst_host_rerror_rate
```

**40 inputs** for the expanded model

```csv
duration_seconds,bytes_sent,bytes_received,protocol_type,service,flag,land,wrong_fragment,urgent,hot,num_failed_logins,logged_in,num_compromised,root_shell,su_attempted,num_root,num_file_creations,num_shells,num_access_files,is_host_login,is_guest_login,count,srv_count,serror_rate,srv_serror_rate,rerror_rate,srv_rerror_rate,same_srv_rate,diff_srv_rate,srv_diff_host_rate,dst_host_count,dst_host_srv_count,dst_host_same_srv_rate,dst_host_diff_srv_rate,dst_host_same_src_port_rate,dst_host_srv_diff_host_rate,dst_host_serror_rate,dst_host_srv_serror_rate,dst_host_rerror_rate,dst_host_srv_rerror_rate
```

### How to enter values

- Save a comma-separated UTF-8 file with one header and at least one data row. Give every column a unique, nonempty name. Keep the number of fields consistent. Surround notes containing commas with double quotes.
- The reader trims spaces around required names and values for matching. A blank required cell fails validation. A fully blank line is skipped. In an error message, data row 1 means the first record after the header.
- **Seconds** allow zero or a positive whole or decimal value such as `0.5`. **Counts** use whole numbers starting at zero. Use ordinary digits without signs, thousands separators, units or exponents. Very large values outside the model's numeric range are rejected.
- **Binary** means exactly `0` or `1`. A value of `1` means the condition in the table is present. Keep `su_attempted` as its supplied code, which can also be `2`.
- **Rates** use fractions from `0` through `1` inclusive. If 5 out of 20 recent connections share a service, their rate is `0.25`. Entering `25` or `25%` fails the check.
- **Codes** must match a value known to the chosen model, including capitalization. For example, use `tcp` and `SF`. An unknown value produces an error with that model's allowed codes. Keep the source code or investigate the mismatch before using the record.
- Optional columns such as `record_id`, `connection_id` or `note` are copied into the prediction CSV. Only required values affect the result. Remove sensitive extras you do not need. Remove or rename an existing `prediction` column first, even if it has different capitalization.

### What stays out of the model

The raw `KDDTrain+.txt` contains 43 fields per row and no CSV header. Fields 1–41 are observations. Field 42 names the recorded class or attack type. Field 43 is a difficulty score supplied by the dataset authors. The project maps `normal` to `Normal` and the recorded attack names to `Suspicious` for training and evaluation. Giving a model the answer or a score based on it would make a performance check misleading.

The raw attack name, derived label, difficulty, row number, ID and previous predictions never enter the feature lists. The example generator also leaves out field 20, `num_outbound_cmds`, because its value was zero throughout the training partition. That leaves 40 usable observations. The raw names `duration`, `src_bytes` and `dst_bytes` correspond to `duration_seconds`, `bytes_sent` and `bytes_received` in this project's input files.

## Field dictionary

Numbers below are positions in the raw NSL-KDD file, counting from 1. The **Used by** column lists the sizes of the schemas that require each field. CSV column order can differ from these positions.

### 1–9 · One connection

The source is the side that started the connection. The destination is the other end. A service describes what the destination provides. The flag records the connection's status.

| No. | Header | Format | Used by | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `duration_seconds` | Seconds | 3, 9, 16, 40 | Elapsed time for this connection. |
| 2 | `protocol_type` | Code | 9, 16, 40 | Network protocol, such as `tcp`, `udp` or `icmp`. |
| 3 | `service` | Code | 9, 16, 40 | Destination service, such as `http` or `ftp_data`. |
| 4 | `flag` | Code | 9, 16, 40 | Recorded status, such as `SF` for a completed connection or `REJ` for a rejection. |
| 5 | `bytes_sent` | Count | 3, 9, 16, 40 | Data bytes from source to destination. |
| 6 | `bytes_received` | Count | 3, 9, 16, 40 | Data bytes sent back from destination to source. |
| 7 | `land` | Binary | 9, 40 | Both the address and port match at the two ends. |
| 8 | `wrong_fragment` | Count | 9, 40 | Packet fragments marked incorrect in this connection. |
| 9 | `urgent` | Count | 9, 40 | Packets marked urgent. |

### 10–22 · Activity recorded inside the connection

These fields summarize events the dataset recorded. The word *root* refers to an administrator account on a Unix-like system. A shell is a command interface. The indicators describe the record and cannot establish that an intrusion occurred.

| No. | Header | Format | Used by | Meaning |
| --- | --- | --- | --- | --- |
| 10 | `hot` | Count | 16, 40 | Events the dataset marked as potentially sensitive. |
| 11 | `num_failed_logins` | Count | 40 | Unsuccessful login attempts. |
| 12 | `logged_in` | Binary | 16, 40 | A login succeeded. |
| 13 | `num_compromised` | Count | 40 | Conditions the dataset marked as possible signs of compromise. |
| 14 | `root_shell` | Binary | 40 | The record indicates an administrator shell. |
| 15 | `su_attempted` | `0`, `1` or `2` | 40 | Recorded code for an attempt to switch to root. Preserve code `2` when supplied. |
| 16 | `num_root` | Count | 40 | Accesses recorded with root privileges. |
| 17 | `num_file_creations` | Count | 40 | File creation operations. |
| 18 | `num_shells` | Count | 40 | Shell prompts observed in this connection. |
| 19 | `num_access_files` | Count | 40 | Operations on files that control access. |
| 20 | `num_outbound_cmds` | Count | None | Outgoing file transfer protocol (FTP) commands. Constant in training. |
| 21 | `is_host_login` | Binary | 40 | The dataset marked this as a host login. Preserve the recorded flag. |
| 22 | `is_guest_login` | Binary | 40 | The dataset marked this as a guest login. |

### 23–31 · Activity in the previous two seconds

A host here means a destination computer. For a host rate, consider recent connections to this host. For a service rate, consider recent connections using this service. A SYN error is a recorded connection setup error. REJ denotes a rejected connection.

| No. | Header | Format | Used by | Meaning |
| --- | --- | --- | --- | --- |
| 23 | `count` | Count | 16, 40 | Recent connections to this destination host. |
| 24 | `srv_count` | Count | 16, 40 | Recent connections using this service. |
| 25 | `serror_rate` | Rate | 16, 40 | Share of this host's recent connections with a SYN error. |
| 26 | `srv_serror_rate` | Rate | 40 | Share of this service's recent connections with a SYN error. |
| 27 | `rerror_rate` | Rate | 40 | Share of this host's recent connections marked REJ. |
| 28 | `srv_rerror_rate` | Rate | 40 | Share of this service's recent connections marked REJ. |
| 29 | `same_srv_rate` | Rate | 16, 40 | Share of this host's recent connections using this service. |
| 30 | `diff_srv_rate` | Rate | 40 | Share of this host's recent connections using other services. |
| 31 | `srv_diff_host_rate` | Rate | 40 | Share of this service's recent connections going to other hosts. |

### 32–41 · Connection history

These summaries use recorded connection history extending beyond a single row. The history is grouped by host or service. The two-second rule from the previous table does not define it. A source port is the numbered communication endpoint on the originating side.

| No. | Header | Format | Used by | Meaning |
| --- | --- | --- | --- | --- |
| 32 | `dst_host_count` | Count | 40 | Connections to this destination in the recorded history. |
| 33 | `dst_host_srv_count` | Count | 16, 40 | Connections using this service in the recorded history. |
| 34 | `dst_host_same_srv_rate` | Rate | 40 | Share of this host's history using this service. |
| 35 | `dst_host_diff_srv_rate` | Rate | 16, 40 | Share of this host's history using other services. |
| 36 | `dst_host_same_src_port_rate` | Rate | 16, 40 | Share of this host's history using the same source port as this connection. |
| 37 | `dst_host_srv_diff_host_rate` | Rate | 40 | Share of this service's history going to other hosts. |
| 38 | `dst_host_serror_rate` | Rate | 40 | Share of this host's history with a SYN error. |
| 39 | `dst_host_srv_serror_rate` | Rate | 40 | Share of this service's history with a SYN error. |
| 40 | `dst_host_rerror_rate` | Rate | 16, 40 | Share of this host's history marked REJ. |
| 41 | `dst_host_srv_rerror_rate` | Rate | 40 | Share of this service's history marked REJ. |

The dashboard reads these summaries as supplied. It cannot reconstruct them from the duration and two byte counts, or from the order of rows in an uploaded sample. Keep the supplied history values when sorting or filtering an example.

## Reproduce a classroom example

Run the following in PowerShell from the project folder after [setting up Python](INSTALLATION_GUIDE.md). Each `--write` command needs a **new** folder. Use `--verify` to recheck one that already exists. The script reads the local `data/raw/KDDTrain+.txt`, checks its fingerprint and reconstructs the seed-42 grouped split. Rows with the same duration and byte counts stay together.

### Practice with training records

```powershell
$py = '.\.venv312\Scripts\python.exe'
& $py ml_examples.py --write .verification\feature-practice --templates
& $py ml_examples.py --verify .verification\feature-practice --templates
```

The default selects 400 training records without replacement. The new folder contains `example_ml.csv` and, with `--templates`, two single-row files named `nids_template_16_columns.csv` and `nids_template_40_columns.csv`. Both templates use the first selected record. Every sample keeps its original one-based source row number in an ID like `nslkdd-123`. The script loads no fitted model and makes no predictions. The dashboard's `data/example_ml_training.csv` was made this way. (`data/example_ml.csv` is different: it holds 400 original held-out records with 40 columns, so it remains excluded from the dashboard and the submission ZIP because it draws from the retrospective holdout split.)

To try the compact model locally, use the trusted project bundle and choose a fresh prediction filename. The predictor replaces an existing output at that path.

```powershell
& $py predict_csv.py .verification\feature-practice\nids_template_16_columns.csv .verification\feature-practice\compact-result.csv --model artifacts\ml_v1\compact.joblib
Import-Csv .verification\feature-practice\compact-result.csv | Select-Object connection_id, prediction
```

**Optional exercise.** Choose the nine-input model in **Analyze CSV** and try the 16-input template. Find the first missing column in the error, then check the first dictionary table for the other two. Switch to the compact model or use the 40-input template to supply the missing observations.

### Check the historical example after model selection and evaluation

The historical option reproduces the original dashboard sample. It takes the held-out portion of `KDDTrain+` in source order, selects 400 positions with a separate seed-42 draw and sorts those positions. It checks every ID and all nine common measurements against `data/demo_heldout_sample.csv` before comparing or writing the expanded file.

```powershell
$py = '.\.venv312\Scripts\python.exe'
& $py ml_examples.py --source historical --write .verification\feature-history --templates
& $py ml_examples.py --source historical --verify .verification\feature-history --templates
```

In a Git checkout where `data\example_ml.csv` is present, `& $py ml_examples.py --source historical --verify data` also verifies that file (omitted from the submission ZIP). Verification checks the headers, IDs, row order, row count and feature values. Equivalent decimal spellings such as `0.5` and `0.50` count as the same measurement. A mismatched file produces an error and a nonzero exit code. A write always goes into a new folder, leaving the supplied examples intact.

### What the demonstration can tell you

A prediction is an estimate of **Normal** or **Suspicious** for a recorded connection. It gives neither a verified attack type nor proof of an intrusion. The sample contains no answers, so the fraction flagged cannot tell you accuracy, recall or the false-alarm rate. The training sample reuses records seen during fitting. The historical sample reuses an earlier evaluation population. Neither is a new independent test.

The project uses historical, simulated network data. Results may change on modern traffic, on records collected differently or when the mix of normal and suspicious connections changes. Use the examples for offline classroom analysis only.

## Where the definitions come from

- [`ml_features.py`](../ml_features.py) defines the raw field order, aliases, value types and required feature lists. [`ml_reference.py`](../ml_reference.py) provides short descriptions for the dashboard.
- [`predict_csv.py`](../predict_csv.py) validates input and uses the chosen model's training categories. [`ml_examples.py`](../ml_examples.py) reproduces the sample selection from [`make_demo_data.py`](../make_demo_data.py).
- Canadian Institute for Cybersecurity, University of New Brunswick, [NSL-KDD dataset](https://www.unb.ca/cic/datasets/nsl.html). Field terminology follows the [KDD Cup 1999 task description](http://kdd.ics.uci.edu/databases/kddcup99/task.html) and the NSL-KDD field order.
- M. Tavallaee, E. Bagheri, W. Lu and A. A. Ghorbani, “A Detailed Analysis of the KDD CUP 99 Data Set,” IEEE CISDA, 2009.
