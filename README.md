# Enough Pixels: Resolution Saturates Long Before Accuracy Does in Chart Measurement

Data and analysis code for the paper. Every number and both figures in the
paper are produced by the scripts here from the readings in `readings/`.

## What is here

```
readings/   one JSON record per (chart item, resolution) answer
code/       the scoring fix and the five analysis passes
results/    the text output each pass produces, as used in the paper
SHA256SUMS  checksums for everything above
```

## The readings

`readings/sweep_hi_res_sweep.jsonl` is the main sweep: 400 generated chart
items answered by Qwen2.5-VL at 9 resolutions, 3600 records. Each record is

| field | meaning |
|---|---|
| `id` | chart item identifier, stable across resolutions |
| `family` | `bar`, `line`, `area` or `scatter` |
| `scale` | `linear` or `log` |
| `n_marks` | number of marks on the plot (5 or 20) |
| `res` | the long side of the rendered image, in pixels |
| `px` | the actual rendered `[width, height]` |
| `n_tok` | visual tokens the model consumed for this image |
| `sec` | wall-clock seconds for this answer |
| `value` | the true value, known exactly because the figure is generated |
| `raw` | the model's unedited output text |
| `lo`, `hi` | the range the model stated, when it stated one |
| `y_hat`, `err` | the original scorer's parse and relative error |
| `y_fix`, `err_fix` | the corrected parse and relative error (see below) |

`readings/pilot1_res_sweep.jsonl` is an earlier, smaller sweep kept for
reference. The paper's numbers come from the main sweep.

## The scoring fix

The scorer shipped with the sweep applied a bare float regex to the `ANSWER`
line. On logarithmic charts the model often writes a value as a power, and
`10^6` parsed as `6.0`. Where the true value happened to sit near 6, a wrong
answer scored as correct.

`code/rescore.py` parses powers, exponent notation and plain decimals the way
a reader would, and rewrites both the parse and the error into the `_rescored`
file. The change moved **30 of 3600 verdicts (0.8%)** and no conclusion in the
paper depends on it. We report it because a scorer that silently rewards a
wrong answer is the kind of thing that should be in the open, not because it
changed the result.

## Reproducing the paper

Run from the repository root with Python 3.9 or later; no third-party packages
are needed except `matplotlib` for the figures.

```sh
cd readings
python3 ../code/rescore.py      # regenerates the _rescored file
python3 ../code/analyze_p3.py   # knee, tolerance sweep, families, oracle
python3 ../code/decompose.py    # decade vs within-decade split
python3 ../code/router.py       # the escalating router (a negative result)
python3 ../code/router2.py      # selective prediction (a positive one)
```

Each prints the corresponding file in `results/`.

## A note on what this benchmark is and is not

The figures are generated, so the true value of every element is known exactly
rather than annotated, and the question is numeric, so a wrong answer is wrong
by a measurable amount. That is the whole point: it makes the quantity
resolution should move into something you can put an error bar on. The cost is
naturalness, and the paper says so in its limitations. This is not a
replacement for ChartQA, PlotQA or DVQA and is not meant to be compared with
them.

## Where the figures come from

The charts are not new to this paper. They are the benchmark introduced in a
companion manuscript by the same authors, *Beyond Predicted Groups:
Distribution-Free Measurement Guarantees for Chart Understanding*, whose code
and data are at
<https://github.com/dhruvaggarwal419/sscm-chart-intervals>. That paper uses the
figures at a single resolution to study intervals around a reading; this one
reuses the generator and its ground truth unchanged and adds the dimension it
holds fixed, resolution. The 400 items swept here are a subset of that
benchmark's 1280. Nothing in this repository claims the benchmark as a
contribution.

The generator and the rendered images live in that repository and on the
cluster used for the sweep; the readings here carry every field the analyses
use. We will add them here.
