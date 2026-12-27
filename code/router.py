"""A stopping rule that uses the model's own stated range.

The sweep shows two things that together make a router possible:
  * accuracy saturates at a resolution well below the maximum, and
  * the width of the range the model states is ~5x larger when it is wrong.

So: feed the figure at the cheapest resolution, read the stated range, and stop
if it is tight enough; otherwise escalate.  This file evaluates that rule
against fixed-resolution baselines and against the per-item oracle, on exactly
the records already collected -- no new forward passes, because every
(item, resolution) answer is in the sweep.

Cost accounting is honest: an escalation pays for every resolution it visited,
not only the one it stopped at.
"""
import json, collections, random, statistics as st

TOL = 0.05
F = "sweep_hi_res_sweep_rescored.jsonl"


def load():
    R = [json.loads(l) for l in open(F)]
    by = collections.defaultdict(dict)
    meta = {}
    for r in R:
        by[r["id"]][r["res"]] = r
        meta[r["id"]] = (r["family"], r["scale"])
    return by, meta, sorted(set(r["res"] for r in R))


def ok(r):
    return r is not None and r["err_fix"] is not None and r["err_fix"] <= TOL


def relwidth(r):
    if r is None or r.get("lo") is None or r.get("hi") is None:
        return None
    try:
        w = abs(float(r["hi"]) - float(r["lo"]))
    except Exception:
        return None
    v = abs(r.get("value") or 0) or 1.0
    return w / v


def route(by, ids, ladder, thresh):
    """climb the ladder; stop at the first rung whose stated range is tight."""
    acc = cost = 0
    stopped = collections.Counter()
    for i in ids:
        spent = 0
        ans = None
        for k in ladder:
            r = by[i].get(k)
            if r is None:
                continue
            spent += r["n_tok"]
            ans = r
            w = relwidth(r)
            if w is not None and w <= thresh:
                stopped[k] += 1
                break
        else:
            stopped[ladder[-1]] += 1
        acc += 1 if ok(ans) else 0
        cost += spent
    return acc / len(ids), cost / len(ids), stopped


def main():
    by, meta, ks = load()
    ids = sorted(by)
    n = len(ids)

    print("=" * 74)
    print("ROUTER: stop when the model's stated range is tight enough")
    print("=" * 74)

    print("\n[fixed-resolution baselines]")
    print(f"  {'res':>6} {'acc':>7} {'tok/item':>9}")
    base = {}
    for k in ks:
        a = sum(ok(by[i].get(k)) for i in ids) / n
        c = st.mean([by[i][k]["n_tok"] for i in ids if k in by[i]])
        base[k] = (a, c)
        print(f"  {k:6d} {a:7.3f} {c:9.1f}")

    ladder = [224, 448, 672, 1344]
    print(f"\n[router over ladder {ladder}]")
    print(f"  {'thresh':>7} {'acc':>7} {'tok/item':>9} {'vs 1344px':>10}  stops")
    a_max, c_max = base[1344]
    rows = []
    for t in (0.02, 0.05, 0.08, 0.10, 0.15, 0.20, 0.30, 0.50):
        a, c, s = route(by, ids, ladder, t)
        rows.append((t, a, c))
        stops = " ".join(f"{k}:{s[k]}" for k in ladder if s[k])
        print(f"  {t:7.2f} {a:7.3f} {c:9.1f} {c_max/c:9.1f}x  {stops}")

    print("\n[oracle and floors, for reference]")
    cheap = 0; solv = 0
    for i in ids:
        got = [k for k in ks if ok(by[i].get(k))]
        if got:
            solv += 1; cheap += by[i][got[0]]["n_tok"]
        else:
            cheap += by[i][ks[0]]["n_tok"]
    print(f"  always 1344px   acc {a_max:.3f}   {c_max:7.1f} tok/item")
    print(f"  always  672px   acc {base[672][0]:.3f}   {base[672][1]:7.1f} tok/item")
    print(f"  oracle per-item acc {solv/n:.3f}   {cheap/n:7.1f} tok/item  "
          f"({c_max/(cheap/n):.1f}x)")

    print("\n[best router points: at least as accurate as a baseline, cheaper]")
    for k in (672, 1344):
        ak, ck = base[k]
        cands = [(t, a, c) for t, a, c in rows if a >= ak - 1e-9]
        if cands:
            t, a, c = min(cands, key=lambda x: x[2])
            print(f"  matches always-{k}px (acc {ak:.3f}) at threshold {t:.2f}: "
                  f"acc {a:.3f}, {c:.1f} tok/item ({ck/c:.1f}x cheaper)")
        else:
            print(f"  no router point reaches always-{k}px accuracy ({ak:.3f})")

    print("\n[router by scale, threshold 0.10]")
    for sc in ("linear", "log"):
        sub = [i for i in ids if meta[i][1] == sc]
        a, c, _ = route(by, sub, ladder, 0.10)
        ak = sum(ok(by[i].get(1344)) for i in sub) / len(sub)
        ck = st.mean([by[i][1344]["n_tok"] for i in sub])
        print(f"  {sc:7s} router acc {a:.3f} @ {c:6.1f} tok   vs  "
              f"always-1344 acc {ak:.3f} @ {ck:6.1f} tok")


if __name__ == "__main__":
    main()
