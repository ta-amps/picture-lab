# Picture Lab

A polished still can hide a frozen shot. This is the measurement and recovery code from the Aftershift render experiments. It compares two consecutive frames with denser samples at identical times, then checks another group of shots before accepting a change.

## Try to fool the score

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python tests/test_lab.py
```

The tests construct image pairs in memory, substitute a frozen frame, introduce blur, clip the exposure and add noise. One test gives the candidate a four-point gain on the training score and freezes the held-out picture. The candidate still fails. The recovery tests use disposable directories. No source footage, reference images, GPU, accounts or network calls are needed after installation.

## A quick motion check

```python
from metrics import motion, rgb

measured = motion(rgb("take-1.png"), rgb("take-2.png"),
                  rgb("reference-1.png"), rgb("reference-2.png"))
print(measured["delta"], measured["expected"], measured["temporal"])
```

Keep resolution, framing and time aligned. `delta` is mean absolute change in luma, measured on the 0–255 scale. `expected` does the same for the reference. `temporal` measures how closely those changes match pixel by pixel. An unrelated photograph can supply broad color statistics but cannot serve as a pixel reference.

[The validation rules](metrics.py) flag a possible freeze when motion drops below 0.3 from a baseline above 1. The [promotion decision](lab.py) requires the following conditions together.

| Check | Boundary |
|---|---:|
| Training improvement | At least 0.12 |
| Held-out change | At least −0.38 |
| 60% training plus 40% held-out change | At least 0.13 |
| Shot or motion regressions | None |

These are settings for the included experiments. Adjust them to the source before using them on another production.

## Recovering interrupted work

[journal.py](journal.py) keeps a SQLite ledger, a receipt and digests of the evidence for each configuration. A restart can reuse a completed result after verifying its files. If a process stops before its files are complete, the job returns to the waiting list. The [tests](tests/test_lab.py) exercise both moments, including abrupt process exit. This module needs macOS or Linux for its file lock.

The scene renderer and production databases are separate. [Aftershift Cutroom](https://github.com/ta-amps/aftershift-cutroom) covers the subsequent edit.

## Review six measured scene trials

Open [the offline dashboard](studies/index.html) from the downloaded repository. [Frame trials](studies/README.md) compares six pairs of real render runs. At the example limits of 5 points of gain, 0.960 structural similarity and 15% extra time, two qualify for review. [The shutter study](studies/METHOD.md) shows why reading a moving sign matters even when the score improves.
