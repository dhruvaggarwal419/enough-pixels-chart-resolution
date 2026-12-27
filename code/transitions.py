"""Transition structure and subset balance.

Reviewer 5 objected, correctly, that "35.6% of solvable items get worse" is
computed on items selected by the whole sweep, and asked for the full
transition structure instead.  Reviewer 7 asked whether the 400 items swept
are a balanced subset of the 1280-item factorial.  Both are answered here.
"""
import json, random, collections, sys

TOL = 0.05
B = 5000
RND = random.Random(0)


def ci(v, n=B):
    if not v:
        return float("nan"), float("nan")
    m = len(v)
    o = sorted(sum(v[RND.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return o[int(.025 * n)], o[int(.975 * n)]


def main(path, bench=None):
    R = [json.loads(l) for l in open(path)]
    ks = sorted({r["res"] for r in R})
    by = collections.defaultdict(dict)
    meta = {}
    for r in R:
        e = r.get("err_fix")
        by[r["id"]][r["res"]] = 1 if (e is not None and e <= TOL) else 0
        meta[r["id"]] = r
    ids = sorted(by)

    print("=" * 74)
    print("TRANSITIONS between adjacent resolutions, all items (no selection)")
    print("=" * 74)
    print(f"  {'rungs':>14}  {'0->0':>6} {'0->1':>6} {'1->0':>6} {'1->1':>6}"
          f"   {'P(1->0)':>18}")
    for a, b in zip(ks, ks[1:]):
        c = collections.Counter((by[i].get(a, 0), by[i].get(b, 0)) for i in ids)
        n1 = c[(1, 0)] + c[(1, 1)]
        drop = [1 if (by[i].get(a, 0) == 1 and by[i].get(b, 0) == 0) else 0
                for i in ids if by[i].get(a, 0) == 1]
        lo, hi = ci(drop) if drop else (float("nan"),) * 2
        print(f"  {a:5d} -> {b:5d}  {c[(0,0)]:6d} {c[(0,1)]:6d} "
              f"{c[(1,0)]:6d} {c[(1,1)]:6d}   "
              f"{(c[(1,0)]/n1 if n1 else float('nan')):.3f} [{lo:.3f},{hi:.3f}]")

    print("\n  Net movement per rung (gained - lost), as a fraction of all items")
    for a, b in zip(ks, ks[1:]):
        g = sum(1 for i in ids if by[i].get(a, 0) == 0 and by[i].get(b, 0) == 1)
        l = sum(1 for i in ids if by[i].get(a, 0) == 1 and by[i].get(b, 0) == 0)
        print(f"    {a:5d} -> {b:5d}  gained {g:4d}  lost {l:4d}  "
              f"net {(g-l)/len(ids):+.4f}")

    print("\n" + "=" * 74)
    print("TRAJECTORIES over all nine resolutions")
    print("=" * 74)
    pat = collections.Counter("".join(str(by[i].get(k, 0)) for k in ks) for i in ids)
    mono = sum(v for p, v in pat.items() if "10" not in p)
    print(f"  items: {len(ids)}")
    print(f"  never correct            : {pat.get('0'*len(ks),0)}")
    print(f"  monotone (never 1 then 0): {mono}  ({mono/len(ids):.1%})")
    nonmono = len(ids) - mono
    v = [0 if "10" not in "".join(str(by[i].get(k, 0)) for k in ks) else 1 for i in ids]
    lo, hi = ci(v)
    print(f"  non-monotone (any 1->0)  : {nonmono}  ({nonmono/len(ids):.1%}) "
          f"[{lo:.3f},{hi:.3f}]   <- over ALL items, not just solvable ones")
    ever = sum(1 for i in ids if any(by[i].get(k, 0) for k in ks))
    v2 = [0 if "10" not in "".join(str(by[i].get(k, 0)) for k in ks) else 1
          for i in ids if any(by[i].get(k, 0) for k in ks)]
    lo2, hi2 = ci(v2)
    print(f"  of the {ever} ever-correct: {sum(v2)} ({sum(v2)/ever:.1%}) "
          f"[{lo2:.3f},{hi2:.3f}]   <- the selected statistic, reported for comparison")
    print("\n  ten most common trajectories (resolution order "
          + ",".join(str(k) for k in ks) + ")")
    for p, c in pat.most_common(10):
        print(f"    {p}  {c:4d}")

    if bench:
        print("\n" + "=" * 74)
        print("SUBSET BALANCE: are the swept items a fair slice of the design?")
        print("=" * 74)
        allit = [json.loads(l) for l in open(bench)]
        swept = set(ids)
        facs = ["family", "scale", "n_marks", "gridlines", "origin", "unit_prefixed"]
        for f in facs:
            if f not in allit[0]:
                continue
            ca = collections.Counter(str(x.get(f)) for x in allit)
            cs = collections.Counter(str(x.get(f)) for x in allit
                                     if x["id"] in swept)
            ns, na = sum(cs.values()), sum(ca.values())
            print(f"  {f}")
            for lvl in sorted(ca):
                print(f"    {lvl:12s} full {ca[lvl]/na:.3f}   swept {cs.get(lvl,0)/ns:.3f}"
                      f"   {'OK' if abs(ca[lvl]/na - cs.get(lvl,0)/ns) < 0.05 else 'SKEWED'}")


if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "sweep_hi_res_sweep_rescored.jsonl"
    b = sys.argv[2] if len(sys.argv) > 2 else None
    main(p, b)
