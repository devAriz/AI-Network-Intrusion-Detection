# Viva on one page

Learn these ten answers in your own words. The [long viva guide](VIVA_GUIDE.md) has more detail.

**1. What does your project do?**
It reads recorded network connections from a CSV file and labels each one Normal or Suspicious. It runs
offline on one laptop. A person must review every alert, because a label is not proof of an attack.

**2. What data did you use?**
We used NSL-KDD, a public dataset of simulated traffic from 1998. We trained on 100,778 records from the
KDDTrain+ file. We kept the separate KDDTest+ file, with 22,544 records, for one final test.

**3. How does your decision tree work?**
It asks at most six yes/no questions about duration, bytes sent and bytes received. The first is "is
bytes sent at most 28.5?". The last answer leads to a leaf, which gives the label.

**4. How do you know why a row was flagged?**
For the default tree, the Alerts page shows the real questions that the row passed through. We read them
from the saved model with scikit-learn's `decision_path`. This explains the model's rule, but it does not
prove an attack.

**5. Why is accuracy not enough?**
On our held-out training rows the tree was 96.03% accurate but caught only 43.73% of attacks. Most of
those rows were normal, so always answering Normal would score 93.92% and catch nothing. That is why we
also report recall and false alarms.

**6. What is the 16-input forest, and why did you add it?**
It averages the scores of 64 trees and raises an alert at 0.20 or higher. Its 16 inputs also describe
recent activity, such as how many similar connections came just before. We added it to catch attacks that
the three-input tree missed.

**7. What is your main result?**
On the clean test the forest caught 80.54% of attacks with 84.66% accuracy, and it flagged 9.91% of normal
records by mistake. The tree caught 69.91% and flagged 3.14%. No model reached both 90% recall and 90%
accuracy.

**8. Why do you call KDDTest+ the only clean test?**
We did not use it to train or choose any model, and we scored it once. We studied mistakes on the held-out
KDDTrain+ rows before we chose the 16 inputs. Those rows are therefore only an example, not a fair final
test.

**9. What is Attack Radar?**
It replays recorded port scans from a 2017 lab dataset through a separate model. On its full test it caught
4,473 of 6,214 scans (71.98%), with 47 false alarms among 78,901 normal connections (0.06%). It finds port
scans only, it is not live traffic, and it is not in our ZIP.

**10. Would you use this on a real network?**
No. The data is old and simulated, and the forest still missed 2,497 attacks. We would first need a new
test on newer data.

## One worked calculation

These are the counts for the 16-input forest on KDDTest+.

| | Predicted Normal | Predicted Suspicious |
|---|---:|---:|
| Really normal | 8,749 (TN) | 962 (FP, false alarms) |
| Really an attack | 2,497 (FN, missed) | 10,336 (TP, caught) |

| Measure | Question | Calculation | Result |
|---|---|---|---:|
| Accuracy | How many of all records were right? | (10,336 + 8,749) ÷ 22,544 = 19,085 ÷ 22,544 | **84.66%** |
| Precision | How many alerts were attacks? | 10,336 ÷ (10,336 + 962) = 10,336 ÷ 11,298 | **91.49%** |
| Recall | How many attacks were caught? | 10,336 ÷ (10,336 + 2,497) = 10,336 ÷ 12,833 | **80.54%** |
| False-alarm rate | How many normal records were flagged? | 962 ÷ (962 + 8,749) = 962 ÷ 9,711 | **9.91%** |

Remember the bottom number: **all records**, **all alerts**, **all attacks**, **all normal records**.
