#!/usr/bin/env python3
"""Phase 8: is waiting for a better Bench Boost week better than playing it early? Historical policy comparison on three seasons of walk-forward forecasts (information available at each deadline only).

Design (fixed in advance):
  * 400 random plausible 15-player squads PER GAMEWEEK (legal formation counts, budget <= 100.0, players drawn from the top 60% of their position by that week's forecast): a manager who renews the squad
    every week, so that squad decay cannot favour early or late play. Squad number q is followed across the window as one 'manager'. The XI of every gameweek is the best formation by the ensemble forecast; the bench is the other four.
  * Net Bench Boost value of a week = points of all fifteen minus points of the same squad's normal XI with automatic substitutions (so the bench points that autosubs would have scored anyway are not counted).
  * Policies choose ONE week in the window using the forecasts of that week and earlier only (the future-week forecasts used by 'wait for the highest' are the lead-0 forecasts of those weeks, which flatters waiting).
  * The comparison is paired (same squad, same window); uncertainty is by bootstrap over (season, gameweek) clusters because squads in one gameweek share outcomes.
It is a stylised test of TIMING, not of squad building, funding or transfers; those are listed as unsupported in the report.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.home() / "elite-fpl-staging-2/data"
SEASONS = ["2023-24", "2024-25", "2025-26"]
rng = np.random.default_rng(5)
F = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
F = F[(F.lead == 0)].copy()
rows = []
for s in SEASONS:
    g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
    g["GW"] = g["GW"].astype(int)
    a = g.groupby(["element", "GW"]).agg(minutes=("minutes", "sum"), pts=("total_points", "sum")).reset_index().rename(columns={"element": "player_id", "GW": "t"})
    a["season"] = s
    rows.append(a)
O = pd.concat(rows)
F = F.merge(O, on=["season", "player_id", "t"], how="left")
F["pts"] = F.pts.fillna(F.actual).fillna(0)
F["minutes"] = F.minutes.fillna(0)
F["fc"] = F.ensemble.fillna(F.structural).fillna(0)
FORMS = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]


def xi_of(pos, fc):
    best = None
    by = {k: sorted([i for i in range(15) if pos[i] == k], key=lambda i: -fc[i]) for k in (1, 2, 3, 4)}
    for d, m, f in FORMS:
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
        v = sum(fc[i] for i in xi) + max(fc[i] for i in xi)
        if best is None or v > best[0]:
            best = (v, xi)
    xi = best[1]
    return xi, [i for i in range(15) if i not in xi]


def normal_with_autosub(pos, pts, mins, xi, bench):
    xi, used = list(xi), []
    order = [b for b in bench if pos[b] == 1] + sorted([b for b in bench if pos[b] != 1], key=lambda b: -0)  # bench order: GK first, outfield in squad order
    for s in list(xi):
        if mins[s] > 0:
            continue
        for b in order:
            if b in used or mins[b] <= 0 or (pos[s] == 1) != (pos[b] == 1):
                continue
            cand = [x for x in xi if x != s] + [b]
            c = {k: sum(pos[x] == k for x in cand) for k in (1, 2, 3, 4)}
            if c[1] == 1 and c[2] >= 3 and c[3] >= 2 and c[4] >= 1:
                xi = cand
                used.append(b)
                break
    return sum(pts[x] for x in xi) + max(pts[x] for x in xi)


def week_arrays(season):
    return {t: g.set_index("player_id") for t, g in F[F.season == season].groupby("t")}


records = []
for s in SEASONS:
    W = week_arrays(s)
    for t in range(3, 20):
        if t not in W:
            continue
        w = W[t]
        pool = {k: w[(w.element_type == k) & (w.price >= 4.0) & (w.c_xmins >= 30)].sort_values("fc", ascending=False) for k in (1, 2, 3, 4)}
        pool = {k: v.iloc[: int(len(v) * 0.6)] for k, v in pool.items()}
        for q in range(400):  # a manager who renews the squad every week: no decay of squad quality across the window
            for _ in range(200):
                pick = [*rng.choice(pool[1].index, 2, replace=False), *rng.choice(pool[2].index, 5, replace=False), *rng.choice(pool[3].index, 5, replace=False), *rng.choice(pool[4].index, 3, replace=False)]
                if sum(w.loc[i, "price"] for i in pick) <= 100.0:
                    break
            else:
                continue
            pos = [w.loc[i, "element_type"] for i in pick]
            fc = [float(w.fc.get(i, 0.0)) for i in pick]
            pts = [float(w.pts.get(i, 0.0)) for i in pick]
            mins = [float(w.minutes.get(i, 0.0)) for i in pick]
            ps = [float(w.c_p_start_fx.get(i, 0.0)) for i in pick]
            xi, bench = xi_of(pos, fc)
            net = sum(pts) + max(pts[x] for x in xi) - normal_with_autosub(pos, pts, mins, xi, bench)
            records.append(dict(season=s, q=q, t=t, f_net=sum(fc[b] for b in bench), f_min_ps=min(ps[b] for b in bench), net=net, gross=sum(pts[b] for b in bench)))
R = pd.DataFrame(records)
print(f"{len(R)} squad-weeks: {R.q.nunique()} squads x {R.groupby('season').t.nunique().to_dict()} weeks per season")
print(f"weekly net Bench Boost value (realised): mean {R.net.mean():.2f}, sd {R.net.std():.2f}; gross bench points mean {R.gross.mean():.2f}; forecast bench total mean {R.f_net.mean():.2f}")
cor = R.groupby(["season", "q"]).apply(lambda g: np.corrcoef(g.f_net, g.net)[0, 1] if g.f_net.std() > 0 and g.net.std() > 0 else np.nan).dropna()
print(f"within-squad correlation across weeks between forecast bench total and realised net Bench Boost value: mean {cor.mean():.3f} (sd across squads {cor.std():.3f}); across all squad-weeks {np.corrcoef(R.f_net, R.net)[0, 1]:.3f}")
byw = R.groupby(["season", "t"]).agg(f=("f_net", "mean"), a=("net", "mean")).reset_index()
print(f"week-level (average over squads): correlation of forecast and realised {np.corrcoef(byw.f, byw.a)[0, 1]:.3f} over {len(byw)} gameweeks; sd of weekly realised mean {byw.a.std():.2f}")


def run_policy(g, start, end, kind):
    w = g[(g.t >= start) & (g.t <= end)].sort_values("t")
    f, v, ts = w.f_net.values, w.net.values, w.t.values
    if kind == "play immediately (first week of window)":
        return v[0]
    if kind == "play in the last eligible week (GW19)":
        return v[-1]
    if kind == "wait for the highest forecast bench total (whole window known)":
        return v[int(np.argmax(f))]
    if kind == "first week whose forecast beats the window's median forecast":
        return v[int(np.argmax(f >= np.median(f)))]
    if kind == "first week with forecast bench total >= 7 (about the 75th percentile)":
        ok = np.where(f >= 7)[0]
        return v[ok[0]] if len(ok) else v[-1]
    if kind == "adaptive: observe the first third, then take the first week beating all seen":
        k = max(1, len(f) // 3)
        best = f[:k].max()
        ok = np.where(f[k:] > best)[0]
        return v[k + ok[0]] if len(ok) else v[-1]
    if kind == "minutes-aware: highest forecast among weeks where every bench player has start probability >= 0.4":
        mask = w.f_min_ps.values >= 0.4
        return v[int(np.argmax(np.where(mask, f, -1e9)))] if mask.any() else v[int(np.argmax(f))]
    if kind == "oracle (best realised week; not available)":
        return v.max()
    raise KeyError(kind)


POL = ["play immediately (first week of window)", "play in the last eligible week (GW19)", "wait for the highest forecast bench total (whole window known)", "first week whose forecast beats the window's median forecast",
       "first week with forecast bench total >= 7 (about the 75th percentile)", "adaptive: observe the first third, then take the first week beating all seen", "minutes-aware: highest forecast among weeks where every bench player has start probability >= 0.4",
       "oracle (best realised week; not available)"]
out = []
for start in (4, 6, 8, 10, 12):
    sub = R[(R.t >= start) & (R.t <= 19)]
    res = {p: [] for p in POL}
    keys = []
    for (s, q), g in sub.groupby(["season", "q"]):
        keys.append((s, q))
        for p in POL:
            res[p].append(run_policy(g, start, 19, p))
    for p in POL:
        out.append({"window start": start, "policy": p, "mean realised net BB points": round(float(np.mean(res[p])), 2), "n squads": len(keys), "first": res[POL[0]], "this": res[p]})
T = pd.DataFrame(out)
rng2 = np.random.default_rng(9)
print("\nmean realised net Bench Boost points by policy and window start (window end GW19):")
piv = T.pivot(index="policy", columns="window start", values="mean realised net BB points").loc[POL]
print(piv.to_string())
print("\npaired difference vs 'play immediately' with 95% bootstrap interval over squads (note: squads in the same gameweek share outcomes, so the interval is optimistic; the 3-season, ~16-week windows are the real sample):")
for start in (4, 8):
    for p in POL[1:-1]:
        r = T[(T["window start"] == start) & (T.policy == p)].iloc[0]
        d = np.array(r["this"]) - np.array(r["first"])
        bs = [rng2.choice(d, len(d)).mean() for _ in range(300)]
        print(f"  start GW{start}: {p[:78]:78s} {d.mean():+.2f} [{np.percentile(bs, 2.5):+.2f}, {np.percentile(bs, 97.5):+.2f}]")
# by season consistency
print("\nby season, window start GW4: mean realised net BB points")
for s in SEASONS:
    sub = R[(R.season == s) & (R.t >= 4)]
    row = {p[:40]: np.mean([run_policy(g, 4, 19, p) for _, g in sub.groupby("q")]).round(2) for p in POL}
    print(" ", s, row)

# how much of a forecast difference BETWEEN WEEKS is real? within-squad regression of realised net value on the forecast bench total (squad fixed effects)
R["f_dm"] = R.f_net - R.groupby(["season", "q"]).f_net.transform("mean")
R["n_dm"] = R.net - R.groupby(["season", "q"]).net.transform("mean")
slope = float((R.f_dm * R.n_dm).sum() / (R.f_dm ** 2).sum())
rng3 = np.random.default_rng(1)
cl = R.groupby(["season", "t"])
keys = list(cl.groups)
bs = []
for _ in range(300):
    pick = [keys[i] for i in rng3.integers(0, len(keys), len(keys))]
    d = pd.concat([cl.get_group(k) for k in pick])
    bs.append(float((d.f_dm * d.n_dm).sum() / (d.f_dm ** 2).sum()))
print(f"\nwithin-squad slope of realised net Bench Boost value on forecast bench total: {slope:.3f} (95% bootstrap over season-gameweek clusters [{np.percentile(bs, 2.5):.3f}, {np.percentile(bs, 97.5):.3f}]): a forecast gap of 2 points between two weeks is worth about {2 * slope:.2f} realised points")
R.to_parquet(sys.argv[1] + "/history_bench_boost_squad_weeks.parquet") if len(sys.argv) > 1 else None
