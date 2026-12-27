import json, collections, statistics as st, random, sys, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = os.path.expanduser("~/Desktop/P3_anytime")
OUT = os.path.join(D, "paper", "figs")
TOL = 0.05
BLUE, RED, GREY, GREEN = "#2a5d9f", "#c0392b", "#7f8c8d", "#1e8449"

by = collections.defaultdict(dict); meta = {}
for l in open(os.path.join(D, "sweep_hi_res_sweep_rescored.jsonl")):
    r = json.loads(l); by[r["id"]][r["res"]] = r; meta[r["id"]] = r["scale"]
ids = sorted(by); ks = sorted({k for d in by.values() for k in d})

def ok(r): return r is not None and r["err_fix"] is not None and r["err_fix"] <= TOL
def rw(r):
    if r is None or r.get("lo") is None or r.get("hi") is None: return None
    try: w = abs(float(r["hi"]) - float(r["lo"]))
    except Exception: return None
    return w / (abs(r.get("value") or 0) or 1.0)

def band(sub, seed=0, B=2000):
    m, lo, hi = [], [], []
    for k in ks:
        v = [1.0 if ok(by[i].get(k)) else 0.0 for i in sub]
        m.append(sum(v)/len(v))
        rng = random.Random(seed)
        bs = sorted(sum(v[rng.randrange(len(v))] for _ in range(len(v)))/len(v)
                    for _ in range(B))
        lo.append(bs[int(.025*B)]); hi.append(bs[int(.975*B)])
    return m, lo, hi

tok = [st.mean([by[i][k]["n_tok"] for i in ids if k in by[i]]) for k in ks]
lin = [i for i in ids if meta[i] == "linear"]
log = [i for i in ids if meta[i] == "log"]

# ---------------------------------------------------------------- figure 1
fig, ax = plt.subplots(1, 2, figsize=(7.1, 2.75))
a = ax[0]
for sub, c, lab in ((lin, BLUE, "linear axis"), (log, RED, "log axis")):
    m, lo, hi = band(sub)
    a.plot(ks, m, "o-", color=c, ms=4, lw=1.6, label=lab)
    a.fill_between(ks, lo, hi, color=c, alpha=.15, lw=0)
a.axvline(672, color=GREY, ls="--", lw=1.1)
a.text(690, .05, "knee\n672 px", fontsize=7, color=GREY)
a.set_xscale("log"); a.set_xticks(ks)
a.set_xticklabels([str(k) for k in ks], fontsize=6, rotation=45)
a.set_xlabel("resolution (px, long side)", fontsize=8)
a.set_ylabel("accuracy at 5% tolerance", fontsize=8)
a.set_ylim(0, 1); a.tick_params(labelsize=7)
a.legend(fontsize=7, frameon=False, loc="upper left")
a.set_title("(a) more pixels stop helping", fontsize=8.5)
a.grid(alpha=.25, lw=.5)

b = ax[1]
m, _, _ = band(lin)
b.plot(tok, m, "o-", color=BLUE, ms=4, lw=1.6, label="linear axis")
ml, _, _ = band(log)
b.plot(tok, ml, "o-", color=RED, ms=4, lw=1.6, label="log axis")
j = ks.index(672)
b.annotate("672 px\n472 tok", (tok[j], m[j]), textcoords="offset points",
           xytext=(6, -26), fontsize=7, color=GREY,
           arrowprops=dict(arrowstyle="->", color=GREY, lw=.8))
b.annotate("1344 px\n1648 tok\n(+0.036, n.s.)", (tok[-1], m[-1]),
           textcoords="offset points", xytext=(-52, -34), fontsize=7, color=GREY,
           arrowprops=dict(arrowstyle="->", color=GREY, lw=.8))
b.set_xlabel("visual tokens actually spent", fontsize=8)
b.set_ylabel("accuracy", fontsize=8)
b.set_ylim(0, 1); b.tick_params(labelsize=7)
b.legend(fontsize=7, frameon=False, loc="lower right")
b.set_title("(b) the last 3.5x buys nothing", fontsize=8.5)
b.grid(alpha=.25, lw=.5)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig1_knee.pdf"))
fig.savefig(os.path.join(OUT, "fig1_knee.png"), dpi=190)
print("fig1 written")

# ---------------------------------------------------------------- figure 2
fig, ax = plt.subplots(1, 2, figsize=(7.1, 2.75))
a = ax[0]
for res, c in ((448, GREY), (672, BLUE), (1344, GREEN)):
    pts = []
    for t in [.02,.04,.06,.08,.10,.15,.20,.30,.40,.60,1.0,2.0,1e9]:
        kept = [i for i in ids if (rw(by[i].get(res)) is not None
                                   and rw(by[i][res]) <= t)]
        if len(kept) < 10: continue
        pts.append((len(kept)/len(ids),
                    sum(ok(by[i][res]) for i in kept)/len(kept)))
    pts.sort()
    a.plot([p[0] for p in pts], [p[1] for p in pts], "o-", color=c, ms=3.4,
           lw=1.5, label=f"{res} px")
a.set_xlabel("coverage (fraction answered)", fontsize=8)
a.set_ylabel("accuracy on answered items", fontsize=8)
a.set_ylim(.4, 1.02); a.tick_params(labelsize=7)
a.legend(fontsize=7, frameon=False, loc="lower left", title="read at",
         title_fontsize=7)
a.set_title("(a) abstention works, and is free", fontsize=8.5)
a.grid(alpha=.25, lw=.5)

b = ax[1]
# escalating router operating points vs fixed baselines
lad = [224, 448, 672, 1344]
rx, ry = [], []
for t in (.02,.05,.08,.10,.15,.20,.30,.50):
    acc = cost = 0
    for i in ids:
        spent = 0; ans = None
        for k in lad:
            r = by[i].get(k)
            if r is None: continue
            spent += r["n_tok"]; ans = r
            w = rw(r)
            if w is not None and w <= t: break
        acc += ok(ans); cost += spent
    rx.append(cost/len(ids)); ry.append(acc/len(ids))
b.plot(rx, ry, "s--", color=RED, ms=4, lw=1.4, label="escalating router")
m_all, _, _ = band(ids)
b.plot(tok, m_all, "o-", color=BLUE, ms=4, lw=1.6, label="fixed resolution")
b.scatter([472], [m_all[ks.index(672)]], s=70, facecolors="none",
          edgecolors=GREEN, lw=1.6, zorder=5)
b.annotate("always 672 px\nbeats every\nrouter point", (472, m_all[ks.index(672)]),
           textcoords="offset points", xytext=(14, -30), fontsize=7, color=GREEN,
           arrowprops=dict(arrowstyle="->", color=GREEN, lw=.8))
b.set_xlabel("visual tokens per item", fontsize=8)
b.set_ylabel("accuracy", fontsize=8)
b.set_xscale("log"); b.tick_params(labelsize=7)
b.legend(fontsize=7, frameon=False, loc="lower right")
b.set_title("(b) escalation does not", fontsize=8.5)
b.grid(alpha=.25, lw=.5)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "fig2_policy.pdf"))
fig.savefig(os.path.join(OUT, "fig2_policy.png"), dpi=190)
print("fig2 written")
