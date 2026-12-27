"""Split a chart reading into (a) landing in the right decade and (b) precision
within it.

Motivation: the logarithmic arm of the sweep saturates far below the linear
arm.  A single accuracy number cannot say whether that is a precision failure
(which more pixels could fix) or a coarse misreading (which they cannot).  This
script separates the two and bootstraps the decade rate, which is the quantity
that turns out not to respond to resolution at all.

Reads sweep_hi_res_sweep_rescored.jsonl (produced by rescore.py).
"""
import json, math, random, collections

PATH = "sweep_hi_res_sweep_rescored.jsonl"
SAME_DECADE = 0.3   # |log10(yhat/y)| below this counts as the right decade
DECADE_ERR  = 0.7   # at or above this counts as a full order-of-magnitude miss
TOL         = 0.05  # relative-error tolerance for "correct"
RND = random.Random(0)


def ci(vals, n=5000):
    if not vals:
        return float("nan"), float("nan")
    m = len(vals)
    out = sorted(sum(vals[RND.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return out[int(.025 * n)], out[int(.975 * n)]


def usable(r):
    return (r.get("y_fix") not in (None, 0) and r["y_fix"] > 0
            and r.get("value") not in (None, 0) and r["value"] > 0)


def main():
    R = [json.loads(l) for l in open(PATH)]
    ks = sorted({r["res"] for r in R})

    print("=" * 70)
    print("acc@%d%% = P(right decade) x P(within %d%% | right decade)"
          % (TOL * 100, TOL * 100))
    print("=" * 70)
    for sc in ("linear", "log"):
        print("\n[%s]" % sc)
        print("%6s %11s %12s %9s" % ("res", "P(decade)", "P(tol|dec)", "acc"))
        for k in ks:
            sub = [r for r in R if r["scale"] == sc and r["res"] == k and usable(r)]
            if not sub:
                continue
            d = [1 if abs(math.log10(r["y_fix"] / r["value"])) < SAME_DECADE else 0
                 for r in sub]
            inside = [r for r in sub
                      if abs(math.log10(r["y_fix"] / r["value"])) < SAME_DECADE]
            prec = [1 if r["err_fix"] <= TOL else 0 for r in inside]
            acc = sum(1 for r in sub if r["err_fix"] <= TOL) / len(sub)
            print("%6d %11.3f %12.3f %9.3f"
                  % (k, sum(d) / len(d), sum(prec) / max(len(prec), 1), acc))

    print("\n" + "=" * 70)
    print("Does the decade rate respond to resolution?  (log arm)")
    print("=" * 70)
    for k in ks:
        sub = [r for r in R if r["scale"] == "log" and r["res"] == k and usable(r)]
        d = [1 if abs(math.log10(r["y_fix"] / r["value"])) < SAME_DECADE else 0
             for r in sub]
        lo, hi = ci(d)
        print("  P(right decade) @%5d = %.3f  [%.3f, %.3f]"
              % (k, sum(d) / len(d), lo, hi))

    by = collections.defaultdict(dict)
    for r in R:
        if r["scale"] == "log" and usable(r):
            by[r["id"]][r["res"]] = (
                1 if abs(math.log10(r["y_fix"] / r["value"])) < SAME_DECADE else 0)
    ids = [i for i, d in by.items() if 672 in d and 1344 in d]
    diff = [by[i][1344] - by[i][672] for i in ids]
    lo, hi = ci(diff)
    print("\n  paired 1344 - 672 over %d items: %+.4f  [%+.4f, %+.4f]"
          % (len(ids), sum(diff) / len(diff), lo, hi))

    print("\n" + "=" * 70)
    print("Direction of the decade errors (res >= 672)")
    print("=" * 70)
    s = [r for r in R if r["scale"] == "log" and r["res"] >= 672 and usable(r)]
    e = [math.log10(r["y_fix"] / r["value"]) for r in s]
    e = [x for x in e if abs(x) >= DECADE_ERR]
    print("  n = %d decade errors;  over-reads = %.1f%%"
          % (len(e), 100 * sum(1 for x in e if x > 0) / len(e)))
    hist = collections.Counter(int(round(x)) for x in e)
    print("  rounded log10(answer/truth):", dict(sorted(hist.items())))

    print("\n  (linear arm, same test)")
    s = [r for r in R if r["scale"] == "linear" and r["res"] >= 672 and usable(r)]
    e = [x for x in (math.log10(r["y_fix"] / r["value"]) for r in s)
         if abs(x) >= DECADE_ERR]
    print("  n = %d decade errors out of %d readings" % (len(e), len(s)))


if __name__ == "__main__":
    main()
