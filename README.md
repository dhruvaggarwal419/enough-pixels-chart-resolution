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

## Update: five readers and the full benchmark

**The full 1,280-item sweep.** `readings/qwen7b_all.jsonl` is Qwen2.5-VL-7B over
every item at all nine resolutions (11,520 scored passes, 640 items per arm).
It was run to see whether 3.2x the evidence would let the knee be certified by
equivalence testing. It did not. Every interval narrowed — the 98% upper bound
on the deficit from stopping at 672 px went from +0.0867 to +0.0797, at 896 px
from +0.0663 to +0.0547, at 1120 px from +0.0408 to +0.0328 — and none crossed
a 0.02 margin. Full output in `results/tost_1280.txt`. The shape replicated:
non-monotonicity 36.1% on 1,280 items against 35.6% on the 400-item subset.

**Three more architectures.** `readings/qwen2vl7b.jsonl`,
`readings/llavaov7b.jsonl` and `readings/smolvlm2_res_sweep.jsonl` sweep
Qwen2-VL-7B, LLaVA-OneVision-7B and SmolVLM2-2.2B over the same 400 items.
`code/crossarch.py` produces the comparison. The visual tokens actually spent
do not respond to resolution the same way across stacks:

| reader | tokens at 112 px | at 1344 px | range |
|---|---|---|---|
| Qwen2-VL-7B | 14 | 1586 | 113x |
| LLaVA-OneVision-7B | 1262 | 7296 | 5.8x |
| SmolVLM2-2.2B | 1083 | 1083 | 1.0x |

SmolVLM2 normalises every input to a fixed token budget, so on that
architecture resolution is not a cost knob at all. LLaVA-OneVision has a floor:
below 448 px it pays 1262 tokens regardless, so downscaling past that point
buys nothing.

Two of the four stacks have an interior maximum — Qwen2-VL peaks at 896 px
(0.770) and falls to 0.730 at 1344 px; LLaVA-OneVision peaks at 672 px (0.265)
and at 1344 px spends 5.8x its 224 px token cost to score below what it scored
there (0.219 vs 0.245).

Caveat, recorded here as in the paper: LLaVA-OneVision and SmolVLM2 are weak at
this task overall (0.265 and 0.071 against Qwen2.5-VL-7B's 0.893). A flat curve
near a floor is not evidence about saturation. What those two readers establish
is about the token axis, not the accuracy axis.
