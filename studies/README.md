# Frame trials

Which render changes deserve another look on the target machine? This offline dashboard separates structural similarity, motion error, render time and a composite score. Open `index.html` in a browser or rebuild it with Python 3.9 or later. Everything runs locally.

```sh
python3 -m unittest -v
python3 trials.py
```

Six paired trials cover Switchyard, Rain Market, Lantern Reach and Undertow. A row identifies a scene, a render width and the first test frame. The other frames appear when you select it. All six studies used four tuning frames, three validation frames and five final test frames plus their immediate neighbors. Results describe those samples only. The two Undertow trials used different shots.

## Try a decision

Start with a score gain of at least 5 points, a structural similarity index (SSIM) of at least 0.960 and no more than 15% extra time for the native render batch. Two of six trials qualify for human review. Increasing the time allowance to 160% admits two more. These are illustrative limits chosen after the studies. Fix limits before testing a new change.

| Final sample | Baseline | Candidate |
| --- | ---: | ---: |
| Switchyard score | 72.50 | 80.29 |
| Switchyard SSIM | 0.9337 | 0.9740 |
| Switchyard temporal error | 11.00 | 5.34 |
| Switchyard native pass | 15.041 s | 16.305 s |
| Rain Market at 1280 px, native pass | 1.672 s | 3.762 s |

The Switchyard time rose 8.4%. The Rain Market example gained 15.13 points and took 2.25 times as long. Repeat timings in alternating order with the same device, geometry, resolution and warmup. These batch measurements include overhead. Use a frame profiler for gameplay.

SSIM here compares a native image to a more densely sampled rendering of the same pose. Motion error measures the root mean square difference between the native and dense changes in brightness over two frames. The composite score combines several measurements, including motion and structure. None can establish whether the art direction works. A lower validation score, worse temporal error, a probable freeze or an existing warning blocks review even when the sliders would allow it.

## Bring another study

Run `python3 trials.py path/to/report.json --export my-study.json --output review.html`. Supply multiple report paths to compare several experiments. Use fresh output names. A report contains these fields.

- `scene` and `width` identify the view and image width. `frames` holds disjoint lists called `train`, `validation` and `test`. Each listed index also reserves its following frame.
- `baseline`, `winner`, `baselineValidation` and `winnerValidation` each contain `mean.score`.
- `test.before` and `test.after` each contain `cost.native_seconds`, `cost.count` and means for `score`, `ssim`, `temporal`, `clip`, `delta` and `expected`. Count both images in each test pair. `test.flags` is a list of outstanding problems.

The importer checks numeric ranges and rejects overlapping pairs. It exports only the measurements, frame indices, count of warnings and scene labels. Check those labels before sharing. [The working method](METHOD.md) explains how to choose references and turn the result into a follow-up experiment.
