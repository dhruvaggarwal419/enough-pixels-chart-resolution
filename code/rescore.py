"""Re-score the resolution sweep from the raw model text.

The shipped scorer used a bare float regex on the ANSWER line.  On log-scale
charts the model often writes the value as a power ("10^6") or in exponent form
("1e+06"), and a bare regex turns "10^6" into 6.0 -- which, when the true value
happens to be near 6, is scored CORRECT for the wrong reason.  This file parses
the answer the way a person would read it and re-scores both arms.
"""
import json, re, math, statistics as st, collections, sys

NUMRE = r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?"

def parse_answer(raw):
    if not raw: return None
    m = re.search(r"ANSWER:\s*(.*)", raw)
    s = (m.group(1) if m else raw).strip()
    s = s.split("\n")[0].strip()
    # 10^6  /  10**6  /  10 ^ 6
    p = re.search(r"(?<![\d.])10\s*(?:\^|\*\*)\s*([-+]?\d+(?:\.\d+)?)", s)
    if p: return 10.0 ** float(p.group(1))
    # 1e+06, 1.2E5
    e = re.search(r"(?<![\d.])([-+]?\d*\.?\d+)\s*[eE]\s*([-+]?\d+)(?![\d.])", s)
    if e:
        try: return float(e.group(1)) * 10.0 ** float(e.group(2))
        except Exception: pass
    n = re.findall(NUMRE, s)
    if not n: return None
    try: return float(n[0])
    except Exception: return None

def main(path, tag):
    R = [json.loads(l) for l in open(path)]
    for r in R:
        y = parse_answer(r.get("raw"))
        r["y_fix"] = y
        v = r["value"]
        r["err_fix"] = None if (y is None or v in (None, 0)) else abs(y - v) / abs(v)
    ks = sorted(set(r["res"] for r in R))

    def acc(s, key, t):
        e = [r[key] for r in s if r[key] is not None]
        return sum(1 for x in e if x <= t) / len(s) if s else float("nan")

    print("=" * 74)
    print(f"{tag}: {len(R)} records, {len(set(r['id'] for r in R))} items")
    print("=" * 74)
    chg = sum(1 for r in R if (r["err"] is not None and r["err"] <= .05) !=
              (r["err_fix"] is not None and r["err_fix"] <= .05))
    print(f"verdict changes after re-parsing: {chg}/{len(R)} ({chg/len(R):.1%})\n")
    for sc in ("ALL", "linear", "log"):
        sub = R if sc == "ALL" else [r for r in R if r["scale"] == sc]
        print(f"  [{sc}]  {'res':>5} {'old@5%':>8} {'new@5%':>8} {'new@1%':>8} {'tok':>7}")
        for k in ks:
            s = [r for r in sub if r["res"] == k]
            print(f"  {'':6} {k:5d} {acc(s,'err',.05):8.3f} {acc(s,'err_fix',.05):8.3f} "
                  f"{acc(s,'err_fix',.01):8.3f} {st.mean([r['n_tok'] for r in s]):7.1f}")
        print()
    print("  acc@5% (re-parsed) by FAMILY, linear only")
    lin = [r for r in R if r["scale"] == "linear"]
    print(f"  {'family':9s}" + "".join(f"{k:>7d}" for k in ks))
    for fam in sorted(set(r["family"] for r in lin)):
        print(f"  {fam:9s}" + "".join(
            f"{acc([r for r in lin if r['res']==k and r['family']==fam],'err_fix',.05):7.3f}"
            for k in ks))
    # non-monotonicity, re-parsed
    byid = collections.defaultdict(dict)
    for r in R: byid[r["id"]][r["res"]] = (r["err_fix"] is not None and r["err_fix"] <= .05)
    ever = flip = 0
    for i, d in byid.items():
        seq = [d.get(k) for k in ks]
        if any(seq):
            ever += 1
            if not all(seq[seq.index(True):]): flip += 1
    print(f"\n  items ever correct: {ever}/{len(byid)};  "
          f"correct-then-wrong at higher res: {flip} ({flip/max(ever,1):.1%})")
    with open(path.replace(".jsonl", "_rescored.jsonl"), "w") as fh:
        for r in R: fh.write(json.dumps(r) + "\n")

if __name__ == "__main__":
    import sys
    p = sys.argv[1] if len(sys.argv)>1 else "sweep_hi_res_sweep.jsonl"
    t = sys.argv[2] if len(sys.argv)>2 else p
    main(p, t)
