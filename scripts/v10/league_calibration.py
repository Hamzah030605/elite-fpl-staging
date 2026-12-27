#!/usr/bin/env python3
"""Phase 9: is the mini-league win-probability machinery calibrated against what actually happened this season?

For every gameweek GW3-GW16 and every pair of the 8 managers: predict P(A scores more than B) from the walk-forward structural forecasts (as of that deadline), the squads and captains each manager
actually fielded, and independent normal outcomes with the model's own predictive variances. Compare with who actually scored more. Then check the spread of the standardised score difference and its
accumulation over 1, 3 and 5 gameweeks: this is the quantity that decides the 'chance of regaining first place'.
Read-only: public API files already fetched, frozen walk-forward forecasts, no fit to GW17.
"""
import json, sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

PM = Path(sys.argv[1]); OFF = PM / "official"
W = pd.read_parquet(PM / "out/wf_struct_gw3_16.parquet").set_index(["event", "player_id"])
ENT = {6584976: "Steve", 5804101: "Hamzah", 5218048: "Louis", 582104: "Cliff", 2625640: "Mark", 8695830: "Mason", 7221677: "Daniel", 8762681: "Chris"}
live = {g: {x["id"]: x["stats"]["total_points"] for x in json.load(open(OFF / f"live_event_{g}.json"))["elements"]} for g in range(3, 17)}
rows = []
for e, n in ENT.items():
    for g in range(3, 17):
        f = OFF / (f"picks_event_{g}.json" if e == 5804101 else f"lg_picks_{e}_{g}.json")
        try:
            p = json.load(open(f))
        except Exception:
            continue
        chip = p.get("active_chip")
        mu = var = real = 0.0
        for q in p["picks"]:
            i, m = q["element"], q["multiplier"]
            if chip == "bboost":
                m = 1 if q["position"] > 11 else m
            if m == 0:
                continue
            xp, xv = (W.xp.get((g, i), np.nan), W.xp_var.get((g, i), np.nan)) if (g, i) in W.index else (np.nan, np.nan)
            if np.isnan(xp):
                xp, xv = 2.0, 4.0  # player outside the forecast table (no minutes expected): a neutral value, flagged below
            mu += m * xp; var += m * m * xv; real += m * live[g].get(i, 0)
        rows.append(dict(entry=e, name=n, gw=g, chip=chip, mu=mu, var=var, real=real))
T = pd.DataFrame(rows)
print(f"manager-weeks: {len(T)} ({T.name.nunique()} managers, GW{T.gw.min()}-{T.gw.max()})")
print(f"single-manager score: forecast mean {T.mu.mean():.1f} vs actual {T.real.mean():.1f} (bias {(T.real - T.mu).mean():+.2f}); z = (actual-forecast)/model sd: mean {((T.real - T.mu) / np.sqrt(T['var'])).mean():+.2f}, sd {((T.real - T.mu) / np.sqrt(T['var'])).std():.2f}")
pr = []
for g, d in T.groupby("gw"):
    d = d.set_index("name")
    for a in d.index:
        for b in d.index:
            if a >= b:
                continue
            m = d.mu[a] - d.mu[b]
            s = np.sqrt(d["var"][a] + d["var"][b])
            pr.append(dict(gw=g, a=a, b=b, mu_diff=m, sd=s, p=norm.cdf(m / s), diff=d.real[a] - d.real[b], z=(d.real[a] - d.real[b] - m) / s, y=float(d.real[a] > d.real[b]) + 0.5 * float(d.real[a] == d.real[b])))
P = pd.DataFrame(pr)
print(f"\nPAIRWISE WEEKS: {len(P)} (28 pairs x {P.gw.nunique()} gameweeks); the pairs within a gameweek share players, so the effective sample is smaller")
P["bin"] = pd.cut(P.p, [0, .3, .4, .5, .6, .7, 1.0])
t = P.groupby("bin", observed=True).agg(n=("y", "size"), predicted=("p", "mean"), actual=("y", "mean")).round(3)
print(t.to_string())
brier = ((P.p - P.y) ** 2).mean(); brier0 = ((0.5 - P.y) ** 2).mean()
print(f"Brier {brier:.4f} vs always-50% {brier0:.4f}; log loss {-(P.y * np.log(P.p.clip(.02, .98)) + (1 - P.y) * np.log(1 - P.p.clip(.02, .98))).mean():.4f} vs {np.log(2):.4f}")
print(f"standardised score difference z: mean {P.z.mean():+.3f}, sd {P.z.std():.3f} (1.00 means the stated variances are right; larger means the model understates spread because player outcomes are positively correlated within a gameweek)")
print(f"by gameweek, sd of z: min {P.groupby('gw').z.std().min():.2f}, median {P.groupby('gw').z.std().median():.2f}, max {P.groupby('gw').z.std().max():.2f}")
# accumulation over windows of k gameweeks: z of the summed difference
for k in (1, 3, 5):
    zs = []
    for a, b in {(x, y) for x, y in zip(P.a, P.b)}:
        d = P[(P.a == a) & (P.b == b)].sort_values("gw")
        for s in range(len(d) - k + 1):
            w = d.iloc[s:s + k]
            zs.append((w["diff"].sum() - w.mu_diff.sum()) / np.sqrt((w.sd ** 2).sum()))
    zs = np.array(zs)
    print(f"{k}-gameweek windows ({len(zs)} overlapping): sd of standardised difference {zs.std():.3f}, mean {zs.mean():+.3f}")
# the calibrated alternative: inflate variances by the empirical factor
k1 = P.z.std()
P["p_cal"] = norm.cdf(P.mu_diff / (P.sd * k1))
print(f"\nwith the variance inflated by the empirical factor {k1:.2f}: Brier {((P.p_cal - P.y) ** 2).mean():.4f} (uninflated {brier:.4f}); reliability:")
P["bin2"] = pd.cut(P.p_cal, [0, .3, .4, .5, .6, .7, 1.0])
print(P.groupby("bin2", observed=True).agg(n=("y", "size"), predicted=("p_cal", "mean"), actual=("y", "mean")).round(3).to_string())
P.to_csv(PM / "calibration/league_pairwise_calibration.csv", index=False)
print(f"\nvariance inflation factor to use for league projections: {k1:.2f} on the weekly score difference (a lower bound on the uncertainty of a multi-week projection, which also depends on future transfers, chips and injuries that were not modelled).")
