"""Shared helpers for workstream C (optimiser's curse / transfer-activity audit). Read-only on data; no engine imports.

Data semantics (verified): forecasts_all.parquet row = (season, player, k, lead) with t = k + lead; forecast made at the
deadline of gameweek k for the target week t; `actual` = realised points in week t. Universe at (season,k) is the same at
every lead (~350-400 players, defined at k). 2023-24 `ensemble` is NaN for k<=7, so every analysis uses k>=8.
"""
from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import LinearConstraint, Bounds, milp
from scipy.sparse import lil_matrix

ROOT = Path.home() / "elite-fpl-staging-2/data"
SEASONS = ["2023-24", "2024-25", "2025-26"]
QUOTA = {1: 2, 2: 5, 3: 5, 4: 3}
XI_MIN = {1: 1, 2: 3, 3: 2, 4: 1}
XI_MAX = {1: 1, 2: 5, 3: 5, 4: 3}
FORMATIONS = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]


def load_all():
    f = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet", columns=["player_id", "season", "k", "t", "lead", "ensemble", "structural", "ridge", "price", "element_type", "selected", "actual", "c_xmins"])
    teams = []
    for s in SEASONS:
        g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False, usecols=["element", "GW", "team"])
        g["GW"] = g["GW"].astype(int)
        g = g.rename(columns={"element": "player_id", "GW": "t"}).drop_duplicates(["player_id", "t"])
        g["season"] = s
        teams.append(g)
    teams = pd.concat(teams)
    return f, teams


def decision_tables(f, teams, kmin=8, kmax=34):
    """dict[(season,k)] -> DataFrame indexed by player with columns pos, price, own, xm, team, F0..F4 (ensemble), A0..A4 (actual)."""
    out = {}
    tm = teams.set_index(["season", "player_id", "t"]).team
    for s in SEASONS:
        fs = f[f.season == s]
        # team of a player at k: use the team in gameweek k (or the latest <= k)
        for k in range(kmin, kmax + 1):
            w = fs[(fs.k == k)]
            if w.lead.nunique() < 5:
                continue
            piv_f = w.pivot(index="player_id", columns="lead", values="ensemble")
            piv_a = w.pivot(index="player_id", columns="lead", values="actual")
            base = w[w.lead == 0].drop_duplicates("player_id").set_index("player_id")
            d = pd.DataFrame({"pos": base.element_type.astype(int), "price": base.price, "own": base.selected, "xm": base.c_xmins})
            for h in range(5):
                d[f"F{h}"] = piv_f[h]
                d[f"A{h}"] = piv_a[h]
            d["team"] = [tm.get((s, p, k), tm.get((s, p, k - 1), np.nan)) for p in d.index]
            d = d.dropna(subset=["F0", "F1", "F2", "F3", "F4", "A0", "A1", "A2", "A3", "A4", "team"])
            d["team"] = d.team.astype(str)
            out[(s, k)] = d
    return out


def best_xi(ids, score, pos):
    """best formation-valid XI from `ids` by `score` (array aligned with ids); returns (indices into ids, total)."""
    ids = np.asarray(ids)
    by = {p: ids[np.asarray(pos) == p] for p in (1, 2, 3, 4)}
    sc = {p: np.sort(np.asarray(score)[np.where(np.asarray(pos) == p)[0]])[::-1] for p in (1, 2, 3, 4)}
    best, bf = -1e18, None
    for d, m, fw in FORMATIONS:
        if len(sc[2]) < d or len(sc[3]) < m or len(sc[4]) < fw or len(sc[1]) < 1:
            continue
        tot = sc[1][0] + sc[2][:d].sum() + sc[3][:m].sum() + sc[4][:fw].sum()
        if tot > best:
            best, bf = tot, (d, m, fw)
    return best, bf


def xi_members(d, squad, score):
    """members of best XI in `squad` (list of player ids) under `score` (Series indexed by player id)."""
    pos = d.loc[squad, "pos"]
    bestv, bf = best_xi(squad, score.loc[squad].values, pos.values)
    d_, m_, f_ = bf
    take = {1: 1, 2: d_, 3: m_, 4: f_}
    xi = []
    for p in (1, 2, 3, 4):
        grp = [i for i in squad if pos[i] == p]
        grp.sort(key=lambda i: -score[i])
        xi += grp[: take[p]]
    return xi


def solve_squad(d, score, start=None, T=None, budget=100.0, pool=None, secs=8.0, bench_eps=0.002, mip_gap=1e-4):
    """Exact (HiGHS MILP) best 15-man squad + XI maximising sum(score over XI) + bench_eps*sum(score over bench).
    start: list of ids of the current squad (needed when T is given); T: max number of players changed (|squad \\ start| <= T);
    pool: set of ids allowed as *new* players (start-squad players are always allowed); returns (squad ids, XI ids) or None."""
    allowed = set(d.index) if pool is None else set(pool)
    if start is not None:
        allowed |= set(start)
    ids = [i for i in d.index if i in allowed]
    n = len(ids)
    pos = d.loc[ids, "pos"].values
    price = d.loc[ids, "price"].values
    team = d.loc[ids, "team"].values
    sc = score.loc[ids].values
    # variables: x_0..x_{n-1}, y_0..y_{n-1}
    c = -np.concatenate([bench_eps * sc, (1 - bench_eps) * sc])
    rows, lo, hi = [], [], []
    A = lil_matrix((0, 2 * n))
    cons = []

    def add(coefs, l, u):
        cons.append((coefs, l, u))

    for p in (1, 2, 3, 4):
        m = (pos == p).astype(float)
        add(np.concatenate([m, np.zeros(n)]), QUOTA[p], QUOTA[p])
        add(np.concatenate([np.zeros(n), m]), XI_MIN[p], XI_MAX[p])
    add(np.concatenate([np.zeros(n), np.ones(n)]), 11, 11)
    add(np.concatenate([price, np.zeros(n)]), 0, budget + 1e-9)
    for tm in np.unique(team):
        m = (team == tm).astype(float)
        add(np.concatenate([m, np.zeros(n)]), 0, 3)
    for j in range(n):  # y <= x
        v = np.zeros(2 * n); v[j] = -1; v[n + j] = 1
        add(v, -np.inf, 0)
    if start is not None and T is not None:
        sm = np.array([1.0 if i in set(start) else 0.0 for i in ids])
        add(np.concatenate([sm, np.zeros(n)]), 15 - T, 15)
    Am = np.vstack([c_[0] for c_ in cons])
    lo = np.array([c_[1] for c_ in cons]); hi = np.array([c_[2] for c_ in cons])
    res = milp(c, constraints=LinearConstraint(Am, lo, hi), integrality=np.ones(2 * n), bounds=Bounds(0, 1), options={"time_limit": secs, "mip_rel_gap": mip_gap})
    if res.x is None:
        return None
    x = np.round(res.x[:n]).astype(int)
    y = np.round(res.x[n:]).astype(int)
    return [ids[j] for j in range(n) if x[j] == 1], [ids[j] for j in range(n) if y[j] == 1]


def gb_ci(vals_by_block, stat=np.mean, B=2000, seed=1, alpha=0.05):
    """Gameweek-block bootstrap over a dict/Series {block: array of values}. Returns (point, lo, hi)."""
    rng = np.random.default_rng(seed)
    keys = list(vals_by_block.keys())
    arrs = [np.asarray(vals_by_block[k]) for k in keys]
    point = stat(np.concatenate(arrs))
    out = []
    for _ in range(B):
        pick = rng.integers(0, len(keys), len(keys))
        out.append(stat(np.concatenate([arrs[i] for i in pick])))
    lo, hi = np.percentile(out, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return point, lo, hi
