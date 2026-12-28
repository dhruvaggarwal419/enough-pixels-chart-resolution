"""Cross-architecture view: accuracy and visual-token cost at each resolution.

A reviewer asked for at least three genuinely distinct architectures and for
resolution to be separated from visual-token expenditure.  This script answers
both from the same records: for each reader it reports acc@5% on the linear
arm at each input resolution, and the median number of visual tokens that
reader actually spent at that resolution.
"""
import json, collections, random, sys

TOL = 0.05
FILES = [
    ("Qwen2.5-VL-7B",  "sweep_hi_res_sweep_rescored.jsonl"),
    ("Qwen2.5-VL-3B",  "qwen3b_res_sweep_rescored.jsonl"),
    ("Qwen2-VL-7B",    "qwen2vl7b_rescored.jsonl"),
    ("LLaVA-OV-7B",    "llavaov7b_rescored.jsonl"),
    ("SmolVLM2-2.2B",  "smolvlm2_res_sweep_rescored.jsonl"),
]

def load(p):
    return [json.loads(l) for l in open(p)]

def med(v):
    v = sorted(x for x in v if x is not None)
    return v[len(v)//2] if v else None

def boot(flags, B=2000):
    n = len(flags)
    if n == 0: return (0.0, 0.0)
    rng = random.Random(0)
    s = sorted(sum(flags[rng.randrange(n)] for _ in range(n))/n for _ in range(B))
    return s[int(.025*B)], s[int(.975*B)]

print(f"{'reader':16s} {'res':>5s} {'n':>5s} {'acc@5%':>8s} {'95% CI':>18s} {'vis_tok':>8s} {'tok/pt':>8s}")
summary = {}
for name, path in FILES:
    try:
        R = load(path)
    except FileNotFoundError:
        print(f"{name:16s}  MISSING {path}"); continue
    lin = [r for r in R if r.get("scale") == "linear"]
    ks = sorted(set(r["res"] for r in lin))
    rows = []
    for k in ks:
        s = [r for r in lin if r["res"] == k]
        fl = [1 if (r.get("err_fix") is not None and r["err_fix"] <= TOL) else 0 for r in s]
        a = sum(fl)/len(fl)
        lo, hi = boot(fl)
        vt = med([r.get("n_vis_tok") for r in s])
        rows.append((k, len(s), a, lo, hi, vt))
        print(f"{name:16s} {k:5d} {len(s):5d} {a:8.3f}  [{lo:6.3f},{hi:6.3f}] {str(vt):>8s} "
              f"{(vt/a if (vt and a>0) else float('nan')):8.0f}")
    summary[name] = rows
    print()

print("\n=== visual-token response to resolution ===")
for name, rows in summary.items():
    v = [r[5] for r in rows if r[5] is not None]
    if not v: continue
    print(f"{name:16s} min={min(v):6d} max={max(v):6d} ratio={max(v)/max(min(v),1):6.1f}x  "
          f"series={v}")

print("\n=== best resolution and accuracy at the cheapest token cost ===")
for name, rows in summary.items():
    best = max(rows, key=lambda r: r[2])
    print(f"{name:16s} best res={best[0]:5d} acc={best[2]:.3f} vis_tok={best[5]}")
