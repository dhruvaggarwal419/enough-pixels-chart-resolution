"""Knee by equivalence testing, not by failure to reject.

The first version of this analysis called a resolution the knee when its
deficit from the best resolution was not significant.  That is wrong, and a
reviewer was right to say so: p >= 0.05 is not evidence of equivalence, it is
absence of evidence of difference.  With 400 items the interval around a
deficit is wide enough to contain differences a deployer would care about.

This script replaces that criterion with two-one-sided tests (TOST).  A
resolution k is declared NON-INFERIOR to the best resolution at margin delta
when the upper end of a (1-2*alpha) interval on (acc_best - acc_k) lies below
delta.  That is a positive claim: the loss from stopping at k is smaller than
delta, with the stated confidence.  We report it at delta = 0.01 and 0.02 and
let the reader pick.

Multiplicity: eight resolutions are tested against the best, so the
per-comparison alpha is Holm-corrected across them.  Adjacent-rung differences
are reported too, with intervals, because a reviewer asked for them and
because they show where the curve is actually still moving.
"""
import json, random, sys, collections

TOL = 0.05          # relative error below which an answer counts as correct
ALPHA = 0.05
MARGINS = (0.01, 0.02)
B = 10000


def load(path, scale=None):
    R = [json.loads(l) for l in open(path)]
    if scale:
        R = [r for r in R if r["scale"] == scale]
    by = collections.defaultdict(dict)
    for r in R:
        ok = r.get("err_fix")
        by[r["id"]][r["res"]] = 1 if (ok is not None and ok <= TOL) else 0
    ks = sorted({r["res"] for r in R})
    ids = sorted(by)
    return ids, ks, by


def boot_diff(ids, by, ka, kb, conf, seed=0):
    """Paired bootstrap over items of acc(ka) - acc(kb), at a given confidence."""
    rnd = random.Random(seed)
    n = len(ids)
    d = [by[i].get(ka, 0) - by[i].get(kb, 0) for i in ids]
    pt = sum(d) / n
    out = []
    for _ in range(B):
        out.append(sum(d[rnd.randrange(n)] for _ in range(n)) / n)
    out.sort()
    lo_q = (1 - conf) / 2
    return pt, out[int(lo_q * B)], out[int((1 - lo_q) * B) - 1]


def holm_alphas(m, alpha=ALPHA):
    """Holm step-down alphas for m ordered comparisons (most significant first)."""
    return [alpha / (m - i) for i in range(m)]


def main(path, scale):
    ids, ks, by = load(path, scale)
    n = len(ids)
    acc = {k: sum(by[i].get(k, 0) for i in ids) / n for k in ks}
    best = max(acc, key=lambda k: acc[k])
    print("=" * 74)
    print(f"{path}   scale={scale}   n={n} items")
    print("=" * 74)
    print("  accuracy:", "  ".join(f"{k}:{acc[k]:.3f}" for k in ks))
    print(f"  best resolution = {best} (acc {acc[best]:.3f})\n")

    print("  Adjacent rungs: acc(k+1) - acc(k), 95% paired bootstrap CI")
    for a, b in zip(ks, ks[1:]):
        pt, lo, hi = boot_diff(ids, by, b, a, 0.95)
        flag = "still rising" if lo > 0 else ("falling" if hi < 0 else "flat")
        print(f"    {a:5d} -> {b:5d}   {pt:+.4f}  [{lo:+.4f}, {hi:+.4f}]  {flag}")

    cand = [k for k in ks if k < best]
    print(f"\n  Non-inferiority to {best} by TOST, Holm-corrected over "
          f"{len(cand)} comparisons")
    # deficit = acc(best) - acc(k); need upper bound < margin
    rows = []
    for k in cand:
        pt, lo, hi = boot_diff(ids, by, best, k, 1 - 2 * ALPHA)   # 90% for TOST
        rows.append((k, pt, lo, hi))
    for margin in MARGINS:
        print(f"\n    margin delta = {margin:.2f}")
        # Holm: order by how easily each passes (smallest deficit first)
        order = sorted(range(len(rows)), key=lambda i: rows[i][1])
        alphas = holm_alphas(len(rows))
        passed = {}
        for rank, i in enumerate(order):
            k, pt, lo, hi = rows[i]
            conf = 1 - 2 * alphas[rank]
            _, _, hi_c = boot_diff(ids, by, best, k, conf)
            ok = hi_c < margin
            passed[k] = ok
            print(f"      {k:5d}  deficit {pt:+.4f}  "
                  f"{int(conf*100)}% upper {hi_c:+.4f}  "
                  f"{'NON-INFERIOR' if ok else 'not established'}")
        knee = None
        for k in cand:                      # smallest resolution that passes
            if passed.get(k):
                knee = k
                break
        if knee is None:
            print(f"      => no resolution below {best} is non-inferior at "
                  f"delta={margin:.2f}; the knee is {best}")
        else:
            print(f"      => KNEE = {knee}  (tokens saved vs {best}: see table)")


if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "sweep_hi_res_sweep_rescored.jsonl"
    for sc in ("linear", "log"):
        main(p, sc)
        print()
