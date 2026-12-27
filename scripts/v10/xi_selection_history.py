#!/usr/bin/env python3
"""Phase 3: does the forecast-driven XI choice systematically pick the wrong players from a strong squad? Three seasons, 400 random plausible squads per gameweek.
Rules choose the XI and captain from the same fifteen using information available at the deadline; realised points follow FPL rules (automatic substitutions, captain doubled).
Reports mean realised XI points per rule, regret against the hindsight-best XI, paired differences, goalkeeper/defender selection accuracy, and the starter-versus-bench bias of the chosen XI."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.home() / "elite-fpl-staging-2/data"
SEASONS = ["2023-24", "2024-25", "2025-26"]
rng = np.random.default_rng(21)
F = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
F = F[(F.lead == 0) & (F.nfix == 1)].copy()
o = []
for s in SEASONS:
    g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
    g["GW"] = g["GW"].astype(int)
    a = g.groupby(["element", "GW"]).agg(minutes=("minutes", "sum"), pts=("total_points", "sum"), n=("minutes", "size")).reset_index().rename(columns={"element": "player_id", "GW": "t"})
    a["season"] = s
    o.append(a)
F = F.merge(pd.concat(o), on=["season", "player_id", "t"], how="inner")
F = F[F.n == 1]
FORMS = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]
RULES = {"ensemble (control-type)": "ensemble", "structural only": "structural", "ridge only": "ridge", "season points per game (shrunk)": "f_ppg_shrunk", "points in the last 5": "f_last5_pts", "expected minutes only": "c_xmins"}


def choose(pos, v):
    by = {k: sorted([i for i in range(15) if pos[i] == k], key=lambda i: -v[i]) for k in (1, 2, 3, 4)}
    best = None
    for d, m, f in FORMS:
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
        val = sum(v[i] for i in xi) + max(v[i] for i in xi)
        if best is None or val > best[0]:
            best = (val, xi)
    return best[1]


def realised(pos, pts, mins, xi):
    bench = [i for i in range(15) if i not in xi]
    xi = list(xi)
    for s in list(xi):
        if mins[s] > 0:
            continue
        for b in sorted(bench, key=lambda i: (pos[i] != 1, 0)):
            if mins[b] <= 0 or (pos[s] == 1) != (pos[b] == 1):
                continue
            cand = [x for x in xi if x != s] + [b]
            c = {k: sum(pos[x] == k for x in cand) for k in (1, 2, 3, 4)}
            if c[1] == 1 and c[2] >= 3 and c[3] >= 2 and c[4] >= 1:
                xi.remove(s); xi.append(b); bench.remove(b)
                break
    return sum(pts[x] for x in xi) + max(pts[x] for x in xi)


def hindsight(pos, pts, mins):
    return realised(pos, pts, mins, choose(pos, pts))


recs, starter_bias = [], []
for (s, t), w in F.groupby(["season", "t"]):
    w = w.set_index("player_id")
    pool = {k: w[(w.element_type == k) & (w.price >= 4.0) & (w.c_xmins >= 30)].sort_values("ensemble", ascending=False) for k in (1, 2, 3, 4)}
    pool = {k: v.iloc[: int(len(v) * 0.6)] for k, v in pool.items()}
    if any(len(v) < 6 for v in pool.values()):
        continue
    for q in range(150):
        for _ in range(100):
            ids = [*rng.choice(pool[1].index, 2, replace=False), *rng.choice(pool[2].index, 5, replace=False), *rng.choice(pool[3].index, 5, replace=False), *rng.choice(pool[4].index, 3, replace=False)]
            if w.loc[ids, "price"].sum() <= 100.0:
                break
        else:
            continue
        sub = w.loc[ids]
        pos, pts, mins = sub.element_type.tolist(), sub.pts.tolist(), sub.minutes.tolist()
        row = {"season": s, "t": t, "q": q, "hind": hindsight(pos, pts, mins)}
        for name, col in RULES.items():
            v = sub[col].fillna(0).tolist()
            xi = choose(pos, v)
            row[name] = realised(pos, pts, mins, xi)
            if name.startswith("ensemble"):
                fc = sub.ensemble.fillna(sub.structural).fillna(0).values
                starter_bias.append((np.mean([pts[i] - fc[i] for i in xi]), np.mean([pts[i] - fc[i] for i in range(15) if i not in xi])))
        row["random"] = realised(pos, pts, mins, choose(pos, list(rng.random(15))))
        recs.append(row)
R = pd.DataFrame(recs)
print(f"{len(R)} squad-weeks (150 random plausible squads per gameweek, three seasons, {R.groupby('season').t.nunique().to_dict()} gameweeks)")
rows = []
for name in [*RULES, "random"]:
    d = R[name] - R["ensemble (control-type)"]
    cl = R.assign(d=d).groupby(["season", "t"]).d.mean()
    bs = [cl.sample(len(cl), replace=True, random_state=i).mean() for i in range(400)]
    rows.append({"rule": name, "mean XI points": round(R[name].mean(), 2), "regret vs hindsight XI": round((R.hind - R[name]).mean(), 2), "paired vs ensemble": f"{d.mean():+.2f} [{np.percentile(bs, 2.5):+.2f}, {np.percentile(bs, 97.5):+.2f}]"})
print(pd.DataFrame(rows).to_string(index=False))
print("(intervals are bootstrap over gameweeks, the real unit of independence)")
sb = np.array(starter_bias)
print(f"chosen XI: mean (actual - forecast) per starter {sb[:, 0].mean():+.3f}, per bench player {sb[:, 1].mean():+.3f}: selection on the forecast leaves starters {sb[:, 1].mean() - sb[:, 0].mean():+.3f} points per player worse than their forecast relative to the bench")
# pairwise accuracy by position over all gaps (same position, same gameweek, both expected to play 45+ minutes)
X = F[(F.c_xmins >= 45) & F.ensemble.notna()]
for pos, nm in ((1, "goalkeepers"), (2, "defenders"), (3, "midfielders"), (4, "forwards")):
    wins = []
    for (s, t), g in X[X.element_type == pos].groupby(["season", "t"]):
        if len(g) < 4:
            continue
        v, y = g.ensemble.values, g.pts.values
        idx = rng.choice(len(g), (min(300, len(g) * 4), 2)); idx = idx[idx[:, 0] != idx[:, 1]]
        gap = np.abs(v[idx[:, 0]] - v[idx[:, 1]]); win = np.where(v[idx[:, 0]] > v[idx[:, 1]], y[idx[:, 0]] - y[idx[:, 1]], y[idx[:, 1]] - y[idx[:, 0]])
        wins.append(pd.DataFrame({"gap": gap, "w": (win > 0) + 0.5 * (win == 0)}))
    W = pd.concat(wins)
    print(f"  {nm}: higher forecast scores more in {W.w.mean():.3f} of pairs overall; gap<0.5: {W[W.gap < .5].w.mean():.3f}; gap 0.5-1.5: {W[(W.gap >= .5) & (W.gap < 1.5)].w.mean():.3f}; gap>=1.5: {W[W.gap >= 1.5].w.mean():.3f} (n={len(W)})")
