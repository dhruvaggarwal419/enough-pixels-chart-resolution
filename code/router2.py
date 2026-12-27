"""Two honest uses of the stated range, after the escalation router failed.

The escalating router loses because at a low resolution the model almost always
states a wide range, so nearly every item climbs the whole ladder and pays for
every rung.  That is a real negative result.  Two other uses remain:

  1. SELECTIVE PREDICTION at a fixed resolution -- answer when the stated range
     is tight, abstain otherwise.  No escalation, so no cumulative cost.
  2. A TWO-RUNG ladder starting at the knee, which is the only escalation whose
     first rung is already a good answer.
"""
import json, collections, statistics as st

TOL = 0.05
by = collections.defaultdict(dict); meta = {}
for l in open("sweep_hi_res_sweep_rescored.jsonl"):
    r = json.loads(l); by[r["id"]][r["res"]] = r; meta[r["id"]] = r["scale"]
ids = sorted(by); ks = sorted({k for d in by.values() for k in d}); n = len(ids)

def ok(r): return r is not None and r["err_fix"] is not None and r["err_fix"] <= TOL
def rw(r):
    if r is None or r.get("lo") is None or r.get("hi") is None: return None
    try: w = abs(float(r["hi"]) - float(r["lo"]))
    except Exception: return None
    return w / (abs(r.get("value") or 0) or 1.0)

print("="*74); print("1. SELECTIVE PREDICTION at a fixed resolution"); print("="*74)
for res in (448, 672, 1344):
    print(f"\n  resolution {res}px  (answer-all accuracy "
          f"{sum(ok(by[i].get(res)) for i in ids)/n:.3f})")
    print(f"  {'max width':>10} {'coverage':>9} {'acc|answered':>13} {'tok/answer':>11}")
    for t in (0.05, 0.10, 0.20, 0.50, 1e9):
        kept = [i for i in ids if (rw(by[i].get(res)) is not None and rw(by[i][res]) <= t)]
        if not kept: continue
        a = sum(ok(by[i][res]) for i in kept)/len(kept)
        tok = st.mean([by[i][res]["n_tok"] for i in kept])
        lab = "answer all" if t > 1e8 else f"{t:.2f}"
        print(f"  {lab:>10} {len(kept)/n:9.3f} {a:13.3f} {tok:11.1f}")

print("\n"+"="*74); print("2. TWO-RUNG LADDER: 672px, escalate to 1344px only if wide")
print("="*74)
print(f"  {'thresh':>7} {'acc':>7} {'tok/item':>9} {'escalated':>10} {'vs always-1344':>15}")
c_max = st.mean([by[i][1344]["n_tok"] for i in ids]); a_max = sum(ok(by[i].get(1344)) for i in ids)/n
for t in (0.05, 0.10, 0.20, 0.30, 0.50):
    acc = cost = esc = 0
    for i in ids:
        r = by[i].get(672); spent = r["n_tok"]; ans = r; w = rw(r)
        if w is None or w > t:
            r2 = by[i].get(1344)
            if r2 is not None: spent += r2["n_tok"]; ans = r2; esc += 1
        acc += ok(ans); cost += spent
    print(f"  {t:7.2f} {acc/n:7.3f} {cost/n:9.1f} {esc/n:10.1%} {c_max/(cost/n):14.2f}x")
print(f"  reference: always-672px acc "
      f"{sum(ok(by[i].get(672)) for i in ids)/n:.3f} @ 472.0 tok; "
      f"always-1344px acc {a_max:.3f} @ {c_max:.1f} tok")

print("\n"+"="*74); print("3. IS THE WIDTH INFORMATIVE AT ALL?  (AUC, width vs wrongness)")
print("="*74)
for res in (448, 672, 1344):
    pairs = [(rw(by[i].get(res)), ok(by[i].get(res))) for i in ids]
    pairs = [(w, c) for w, c in pairs if w is not None]
    pos = [w for w, c in pairs if not c]; neg = [w for w, c in pairs if c]
    if not pos or not neg: continue
    # P(width_wrong > width_correct), ties at .5
    tot = gt = 0
    for a in pos:
        for b in neg:
            tot += 1; gt += 1 if a > b else (0.5 if a == b else 0)
    print(f"  {res:5d}px  AUC {gt/tot:.3f}  (n_wrong {len(pos)}, n_right {len(neg)})")
