"""Universe-leakage robustness: re-run the raw H=5 exact optimiser with NEW candidates restricted to players with >=270 minutes strictly BEFORE gameweek k
(information plainly known at the deadline), same start squads/budgets as search_experiment.py. Compares realisation ratio with the unrestricted universe.
Rationale: P(player in the backtest forecast universe | <270 prior minutes, plays >=270 in the next 5 weeks) = 0.72 vs 0.13 for those who do not (pooled 24 decision weeks), so universe membership correlates with the future."""
from __future__ import annotations
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
sys.argv = ["x", "."]
import search_experiment as se
from clib import *
D = se.D
prior = {}
for s in SEASONS:
    g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False, usecols=["element", "GW", "minutes"])
    g["GW"] = g.GW.astype(int)
    prior[s] = g.groupby(["element", "GW"]).minutes.sum().unstack(fill_value=0)
rows = []
t0 = time.time()
for (s, k), d in sorted(D.items()):
    if k < 12 or k > 34: continue
    pm = prior[s].loc[:, [c for c in prior[s].columns if c < k]].sum(axis=1)
    est = set(pm[pm >= 270].index) & set(d.index)
    F5, A5 = se.Fh(d, 5), se.Ah(d, 5)
    for typ in ("R", "L"):
        if typ == "L": start, B = se.start_L(s, k)
        else: start, B = se.start_R(d, np.random.default_rng(int(s[:4]) * 1000 + k * 10 + 0))
        if start is None: continue
        xi0 = xi_members(d, start, F5)
        bp, br = F5.loc[xi0].sum(), A5.loc[xi0].sum()
        for T in (1, 2, 3, 5, 15):
            for flt, pool in (("all", None), ("prior270", est)):
                r = solve_squad(d, F5, start=start, T=T, budget=B, pool=pool)
                if r is None: continue
                sq, xi = r
                rows.append(dict(season=s, k=k, typ=typ, T=T, flt=flt, nin=len(set(sq) - set(start)), gp=F5.loc[xi].sum() - bp, gr=A5.loc[xi].sum() - br,
                                 new_low_prior=sum(1 for i in set(sq) - set(start) if i not in est)))
    if len(rows) % 50 == 0: print(len(rows), time.time() - t0, flush=True)
R = pd.DataFrame(rows); R.to_csv(Path(__file__).parent / "robust_prior_minutes.csv", index=False)
R["blk"] = R.season + "|" + R.k.astype(str)
rng = np.random.default_rng(5)
def ratio_ci(x):
    g = x.groupby("blk"); n = g.gr.sum().values; dd = g.gp.sum().values; v = []
    for _ in range(1500):
        ix = rng.integers(0, len(n), len(n)); v.append(n[ix].sum() / dd[ix].sum())
    return n.sum() / dd.sum(), *np.percentile(v, [2.5, 97.5])
out = ["Universe-leakage robustness (H=5, raw forecast, exact optimiser; gross gain; types R+L pooled)", f"{'T':>3s} {'universe':9s} {'n':>4s} {'nin':>5s} {'pred':>7s} {'real':>7s} ratio [95% block CI]   new players with <270 prior mins/decision"]
for T in (1, 2, 3, 5, 15):
    for flt in ("all", "prior270"):
        x = R[(R["T"] == T) & (R.flt == flt)]
        r = ratio_ci(x)
        out.append(f"{T:3d} {flt:9s} {len(x):4d} {x.nin.mean():5.1f} {x.gp.mean():+7.2f} {x.gr.mean():+7.2f} {r[0]:.2f} [{r[1]:.2f},{r[2]:.2f}]   {x.new_low_prior.mean():.2f}")
for typ in ("L", "R"):
    for T in (2, 5):
        for flt in ("all", "prior270"):
            x = R[(R["T"] == T) & (R.flt == flt) & (R.typ == typ)]
            r = ratio_ci(x); out.append(f"  {typ} T={T} {flt:9s} n={len(x)} pred {x.gp.mean():+.2f} real {x.gr.mean():+.2f} ratio {r[0]:.2f} [{r[1]:.2f},{r[2]:.2f}]")
Path(__file__).parent.joinpath("robust_prior_minutes.txt").write_text("\n".join(out)); print("\n".join(out))
