"""Stability across seasons of (i) calibration slope of A5 on F5 (within season-k-position), (ii) excess forecast-minus-realised gap of the top-10% / best-per-price-band selection."""
import pickle
from pathlib import Path
import numpy as np, pandas as pd
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/C")
D = pickle.load(open(SC / "D.pkl", "rb"))
rows = []
for (s, k), d in D.items():
    if k + 4 > 38: continue
    F5 = d[[f"F{h}" for h in range(5)]].sum(axis=1); A5 = d[[f"A{h}" for h in range(5)]].sum(axis=1)
    rows.append(pd.DataFrame({"s": s, "k": k, "pos": d.pos, "price": d.price, "xm": d.xm, "F5": F5, "A5": A5}))
W = pd.concat(rows)
W["Fd"] = W.F5 - W.groupby(["s", "k", "pos"]).F5.transform("mean"); W["Ad"] = W.A5 - W.groupby(["s", "k", "pos"]).A5.transform("mean")
rng = np.random.default_rng(8)
out = ["season-wise calibration (A5 on F5 slope, within season-k-position) and excess gap (F5-A5) of the top-10% by F5 within position, vs population; blocks = (season,k)"]
for s in ("2023-24", "2024-25", "2025-26", "all"):
    x = W if s == "all" else W[W.s == s]
    sl = np.polyfit(x.Fd, x.Ad, 1)[0]
    blocks = {k_: g for k_, g in x.groupby(["s", "k"])}; keys = list(blocks); v = []; vg = []
    top = {k_: g.groupby("pos", group_keys=False).apply(lambda q: q.nlargest(max(1, int(round(len(q) * 0.1))), "F5")) for k_, g in blocks.items()}
    for _ in range(300):
        ix = rng.integers(0, len(keys), len(keys)); g = pd.concat([blocks[keys[i]] for i in ix]); v.append(np.polyfit(g.Fd, g.Ad, 1)[0])
        t = pd.concat([top[keys[i]] for i in ix]); vg.append((t.F5 - t.A5).mean() - (g.F5 - g.A5).mean())
    t = pd.concat(top.values())
    out.append(f"  {s:8s}: slope {sl:.3f} [{np.percentile(v,2.5):.3f},{np.percentile(v,97.5):.3f}]; top-10% excess gap {(t.F5-t.A5).mean()-(x.F5-x.A5).mean():+.2f} [{np.percentile(vg,2.5):+.2f},{np.percentile(vg,97.5):+.2f}]  (n players {len(x):,}, top {len(t):,})")
Path("calib_by_season.txt").write_text("\n".join(out)); print("\n".join(out))
