"""Paper 3 analysis: where does resolution stop buying accuracy?

Reads the re-scored sweep (rescore.py output) and produces every number the
paper quotes.  Stdlib only.  Bootstrap resamples ITEMS, not records, because
the nine resolutions of one item are the same figure measured nine times.
"""
import json, math, random, collections, statistics as st

TOL = 0.05
B = 5000
F = "sweep_hi_res_sweep_rescored.jsonl"


def load(path=F):
    R = [json.loads(l) for l in open(path)]
    by = collections.defaultdict(dict)
    meta = {}
    for r in R:
        by[r["id"]][r["res"]] = r
        meta[r["id"]] = (r["family"], r["scale"], r["n_marks"])
    ks = sorted(set(r["res"] for r in R))
    return by, meta, ks


def ok(r, tol=TOL):
    return r is not None and r["err_fix"] is not None and r["err_fix"] <= tol


def boot_mean(vals, seed=0, B=B):
    n = len(vals)
    rng = random.Random(seed)
    bs = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return bs[int(.025 * B)], bs[int(.975 * B)]


def boot_diff(a, b, seed=1, B=B):
    """paired difference a-b over the same items"""
    n = len(a)
    rng = random.Random(seed)
    d = [a[i] - b[i] for i in range(n)]
    bs = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))
    m = sum(d) / n
    p = 2 * min(sum(1 for x in bs if x <= 0), sum(1 for x in bs if x >= 0)) / B
    return m, bs[int(.025 * B)], bs[int(.975 * B)], max(p, 1.0 / B)


def curve(by, ids, ks, tol=TOL):
    out = []
    for k in ks:
        v = [1.0 if ok(by[i].get(k), tol) else 0.0 for i in ids]
        lo, hi = boot_mean(v)
        tok = st.mean([by[i][k]["n_tok"] for i in ids if k in by[i]])
        out.append((k, sum(v) / len(v), lo, hi, tok))
    return out


def knee(by, ids, ks, tol=TOL):
    """smallest resolution not significantly worse than the best one"""
    best = max(ks, key=lambda k: sum(ok(by[i].get(k), tol) for i in ids))
    vb = [1.0 if ok(by[i].get(best), tol) else 0.0 for i in ids]
    for k in ks:
        v = [1.0 if ok(by[i].get(k), tol) else 0.0 for i in ids]
        m, lo, hi, p = boot_diff(vb, v)
        if p >= 0.05:
            return k, best, m, lo, hi, p
    return best, best, 0.0, 0.0, 0.0, 1.0


def main():
    by, meta, ks = load()
    ids = sorted(by)
    print("=" * 76)
    print(f"PAPER 3   {len(ids)} items x {len(ks)} resolutions   tolerance {TOL:.0%}")
    print("=" * 76)

    for name, sel in (("ALL", lambda i: True),
                      ("linear", lambda i: meta[i][1] == "linear"),
                      ("log", lambda i: meta[i][1] == "log")):
        sub = [i for i in ids if sel(i)]
        print(f"\n[{name}]  n={len(sub)}")
        print(f"  {'res':>5} {'acc':>7} {'95% CI':>17} {'tokens':>8} {'acc/1k tok':>11}")
        for k, a, lo, hi, tok in curve(by, sub, ks):
            print(f"  {k:5d} {a:7.3f} [{lo:.3f},{hi:.3f}] {tok:8.1f} {1000*a/tok:11.2f}")
        kk, best, m, lo, hi, p = knee(by, sub, ks)
        tk = st.mean([by[i][kk]["n_tok"] for i in sub])
        tb = st.mean([by[i][best]["n_tok"] for i in sub])
        print(f"  knee: {kk}px is the smallest resolution not significantly worse "
              f"than {best}px")
        print(f"        gap {m:+.4f} [{lo:+.4f},{hi:+.4f}] p={p:.3f}; "
              f"tokens {tk:.0f} vs {tb:.0f} ({tb/tk:.1f}x saved)")

    # tolerance sensitivity: does the knee move if you need more precision?
    print("\n[knee vs required precision]  (all items)")
    for tol in (0.10, 0.05, 0.02, 0.01):
        kk, best, m, lo, hi, p = knee(by, ids, ks, tol)
        acc = sum(ok(by[i].get(best), tol) for i in ids) / len(ids)
        print(f"  tolerance {tol:5.0%}: knee {kk:5d}px   best {best:5d}px "
              f"(acc {acc:.3f})")

    # family
    print("\n[by family, linear only]")
    lin = [i for i in ids if meta[i][1] == "linear"]
    print(f"  {'family':9s}" + "".join(f"{k:>7d}" for k in ks) + "    knee")
    for fam in sorted(set(meta[i][0] for i in lin)):
        sub = [i for i in lin if meta[i][0] == fam]
        row = "".join(f"{sum(ok(by[i].get(k)) for i in sub)/len(sub):7.3f}" for k in ks)
        kk, *_ = knee(by, sub, ks)
        print(f"  {fam:9s}{row}  {kk:6d}")

    # non-monotonicity
    print("\n[non-monotonicity]")
    ever = flips = 0
    flipped = []
    for i in ids:
        seq = [ok(by[i].get(k)) for k in ks]
        if any(seq):
            ever += 1
            j = seq.index(True)
            if not all(seq[j:]):
                flips += 1; flipped.append(i)
    v = [1.0 if i in set(flipped) else 0.0 for i in ids if any(ok(by[i].get(k)) for k in ks)]
    lo, hi = boot_mean(v)
    print(f"  items ever correct: {ever}/{len(ids)}")
    print(f"  of those, correct-then-wrong at a HIGHER resolution: {flips} "
          f"({flips/ever:.1%}) [{lo:.1%},{hi:.1%}]")
    print(f"  by scale: " + ", ".join(
        f"{sc} {sum(1 for i in flipped if meta[i][1]==sc)}" for sc in ("linear", "log")))

    # oracle allocation: cheapest resolution that is correct, per item
    print("\n[oracle per-item allocation]")
    tot_max = sum(by[i][ks[-1]]["n_tok"] for i in ids)
    tot_knee = sum(by[i][672]["n_tok"] for i in ids if 672 in by[i])
    cheap = 0; soln = 0
    for i in ids:
        got = [k for k in ks if ok(by[i].get(k))]
        if got:
            soln += 1; cheap += by[i][got[0]]["n_tok"]
        else:
            cheap += by[i][ks[0]]["n_tok"]        # no resolution helps: spend least
    print(f"  always {ks[-1]}px:            {tot_max:8.0f} tokens, "
          f"acc {sum(ok(by[i].get(ks[-1])) for i in ids)/len(ids):.3f}")
    print(f"  always 672px:             {tot_knee:8.0f} tokens, "
          f"acc {sum(ok(by[i].get(672)) for i in ids)/len(ids):.3f}")
    print(f"  oracle per-item:          {cheap:8.0f} tokens, "
          f"acc {soln/len(ids):.3f}   "
          f"({tot_max/cheap:.1f}x cheaper than always-max)")
    print("  NOTE: the oracle is an upper bound on what any router could save;")
    print("        it is not achievable without knowing the answer.")

    # does the model's own stated range know it is under-resolved?
    print("\n[does stated uncertainty track correctness?]")
    print(f"  {'res':>5} {'n w/ range':>11} {'width|ok':>9} {'width|wrong':>12}")
    for k in ks:
        wok, wbad = [], []
        for i in ids:
            r = by[i].get(k)
            if not r or r.get("lo") is None or r.get("hi") is None: continue
            try: w = abs(float(r["hi"]) - float(r["lo"]))
            except Exception: continue
            v = abs(r["value"]) or 1.0
            (wok if ok(r) else wbad).append(w / v)
        n = len(wok) + len(wbad)
        mo = st.median(wok) if wok else float("nan")
        mb = st.median(wbad) if wbad else float("nan")
        print(f"  {k:5d} {n:11d} {mo:9.3f} {mb:12.3f}")


if __name__ == "__main__":
    main()
