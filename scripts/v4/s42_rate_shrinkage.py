"""S4.2 attacking-rate shrinkage: walk-forward out-of-sample Poisson log-likelihood of goals and assists.

For every forecast origin k (information before GW k) and every constant setting the production estimator ``models.xp.player_rates`` is evaluated, then
scored against the goals / assists each player actually produced in GW k (rate x actual minutes / 90). Constants: pseudo-minutes k of the price prior,
recency half-life, previous-season weight, and phi = share of the *actual-goals* (finishing) rate blended into the xG rate (production: phi = 0).

    .venv/bin/python scripts/v4/s42_rate_shrinkage.py fit
    .venv/bin/python scripts/v4/s42_rate_shrinkage.py analyse
"""

from __future__ import annotations

import itertools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import gammaln

from elitefpl import config
from elitefpl.backtest.history import SeasonData, label, prev_season
from elitefpl.evaluation.bootstrap import cluster_bootstrap
from elitefpl.models import xp

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
SELECT, TEST = ["2023-24", "2024-25"], ["2025-26", "2026-27"]
LAST_K = {"2026-27": 13}
KMIN = [180, 360, 540, 900, 1500, 3000]
HLS = [4.0, 8.0, 16.0, 1e6]
PWS = [0.0, 0.5, 1.0]
PHIS = [0.0, 0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 1.0]
PROD = (540, 8.0, 0.5, 0.0)  # pseudo-minutes, half-life, previous-season weight, phi
OUT_DIR = Path("docs/v4/stage4")
PRED = config.PROCESSED_DIR / "v4" / "s42_ll.parquet"
_C: dict = {}


def pll(y, mu):
    mu = np.clip(mu, 1e-9, None)
    return y * np.log(mu) - mu - gammaln(y + 1)


def origin(task):
    season, k = task
    xp.RATE_STATS.clear()
    xp.RATE_STATS.update({"xg": "expected_goals", "xa": "expected_assists", "g": "goals_scored", "a": "assists"})
    if season not in _C:
        sd = SeasonData(season)
        _C[season] = (sd, sd.gw, sd.past)
    sd, gw, past = _C[season]
    snap = sd.snapshot(k)
    act = gw[gw["event"] == k].groupby("player_id").agg(goals=("goals_scored", "sum"), assists=("assists", "sum"), minutes=("minutes", "sum"))
    act = act[act["minutes"] > 0]
    if act.empty:
        return []
    et = snap.players.set_index("id")["element_type"]
    act["pos"] = et.reindex(act.index).to_numpy()
    act = act.dropna(subset=["pos"])
    rows = []
    for kmin, hl, pw in itertools.product(KMIN, HLS, PWS):
        for key in ("xg", "xa", "g", "a"):
            xp.PSEUDO_MIN[key] = kmin
        params = xp.ModelParams(recency_half_life=hl, prev_season_weight=pw)
        r = xp.player_rates(snap.player_gw, snap.players, snap.player_past, params, as_of_event=k, prev_season=label(prev_season(season))).reindex(act.index)
        m90 = act["minutes"].to_numpy() / 90.0
        res = {"season": season, "k": k, "kmin": kmin, "hl": hl, "pw": pw}
        for tgt, a_col, g_col, y in (("goals", "xg90", "g90", act["goals"].to_numpy(float)), ("assists", "xa90", "a90", act["assists"].to_numpy(float))):
            for phi in PHIS:
                rate = (1 - phi) * r[a_col].to_numpy() + phi * r[g_col].to_numpy()
                res[f"{tgt}_{phi}"] = pll(y, rate * m90)
        for pos in (1, 2, 3, 4):
            mk = (act["pos"].to_numpy() == pos)
            if mk.any():
                rows.append({**{c: res[c] for c in ("season", "k", "kmin", "hl", "pw")}, "pos": pos, "n": int(mk.sum()),
                             **{c: float(v[mk].sum()) for c, v in res.items() if c.startswith(("goals_", "assists_"))}})
    return rows


def fit():
    tasks = [(s, k) for s in SEASONS for k in range(2, LAST_K.get(s, 38) + 1)]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=4) as ex:
        out = list(ex.map(origin, tasks, chunksize=2))
    df = pd.DataFrame([r for rr in out for r in rr])
    PRED.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PRED)
    print(f"{len(tasks)} origins, {len(df)} rows in {time.time() - t0:.0f}s -> {PRED}")


def analyse():
    df = pd.read_parquet(PRED)
    df["cluster"] = df["season"] + "_" + df["k"].astype(str)
    res: dict = {"production": {"kmin": PROD[0], "hl": PROD[1], "pw": PROD[2], "phi": PROD[3]}}
    cfg = ["kmin", "hl", "pw"]

    def score(sub, tgt, phi):
        g = sub.groupby(cfg)[[f"{tgt}_{phi}", "n"]].sum()
        return g[f"{tgt}_{phi}"] / g["n"]

    for tgt in ("goals", "assists"):
        out = {}
        sel, tst = df[df.season.isin(SELECT)], df[df.season.isin(TEST)]
        ps_sel, ps_tst = score(sel, tgt, 0.0), score(tst, tgt, 0.0)
        base_idx = (PROD[0], PROD[1], PROD[2])
        out["production_ll_select"], out["production_ll_test"] = float(ps_sel[base_idx]), float(ps_tst[base_idx])
        # (a) constants only, phi = 0 : global and per position
        best = ps_sel.idxmax()
        out["best_constants_global"] = {"kmin": best[0], "hl": best[1], "pw": best[2], "d_select": float(ps_sel[best] - ps_sel[base_idx]), "d_test": float(ps_tst[best] - ps_tst[base_idx])}
        out["by_position"] = {}
        for pos in (1, 2, 3, 4):
            sp, tp = df[(df.pos == pos) & df.season.isin(SELECT)], df[(df.pos == pos) & df.season.isin(TEST)]
            s_s, s_t = score(sp, tgt, 0.0), score(tp, tgt, 0.0)
            b = s_s.idxmax()
            out["by_position"][int(pos)] = {"prod_select": float(s_s[base_idx]), "best": [float(x) for x in b], "d_select": float(s_s[b] - s_s[base_idx]), "d_test": float(s_t[b] - s_t[base_idx]), "n_test": int(tp[(tp.kmin == PROD[0]) & (tp.hl == PROD[1]) & (tp.pw == PROD[2])]["n"].sum())}
        # (b) finishing blend at production constants
        out["phi_at_production_constants"] = {}
        for phi in PHIS:
            ds, dt = score(sel, tgt, phi)[base_idx] - ps_sel[base_idx], score(tst, tgt, phi)[base_idx] - ps_tst[base_idx]
            out["phi_at_production_constants"][str(phi)] = {"d_select": float(ds), "d_test": float(dt)}
        # (c) joint selection on SELECT over constants x phi
        cand = {(c, phi): score(sel, tgt, phi)[c] for c in ps_sel.index for phi in PHIS}
        (cb, phib) = max(cand, key=cand.get)
        d_sel = cand[(cb, phib)] - ps_sel[base_idx]
        d_tst = score(tst, tgt, phib)[cb] - ps_tst[base_idx]
        out["joint_best"] = {"kmin": cb[0], "hl": cb[1], "pw": cb[2], "phi": phib, "d_select": float(d_sel), "d_test": float(d_tst)}
        # paired interval of the joint choice on TEST (per-gameweek mean difference)
        def per_gw(sub, c, phi, tgt=tgt):
            s = sub[(sub.kmin == c[0]) & (sub.hl == c[1]) & (sub.pw == c[2])].groupby("cluster")[[f"{tgt}_{phi}", "n"]].sum()
            return s[f"{tgt}_{phi}"] / s["n"]
        diff = (per_gw(tst, cb, phib) - per_gw(tst, base_idx, 0.0)).dropna()
        out["joint_best_paired_test"] = cluster_bootstrap(diff.to_numpy(), diff.index.to_numpy(), n_boot=4000).as_dict()
        out["sensitivity_one_axis_test"] = {
            "kmin": {int(k): float(ps_tst[(k, PROD[1], PROD[2])] - ps_tst[base_idx]) for k in KMIN},
            "hl": {str(h): float(ps_tst[(PROD[0], h, PROD[2])] - ps_tst[base_idx]) for h in HLS},
            "pw": {str(p): float(ps_tst[(PROD[0], PROD[1], p)] - ps_tst[base_idx]) for p in PWS}}
        # stability of the finishing blend at production constants: per season and per position (paired per-gameweek intervals on every season)
        out["phi_by_season"], out["phi_by_position_test"] = {}, {}
        for season in SEASONS:
            sub = df[(df.season == season)]
            b = sub[(sub.kmin == PROD[0]) & (sub.hl == PROD[1]) & (sub.pw == PROD[2])]
            out["phi_by_season"][season] = {str(phi): float(b[f"{tgt}_{phi}"].sum() / b["n"].sum() - b[f"{tgt}_0.0"].sum() / b["n"].sum()) for phi in PHIS}
        for pos in (1, 2, 3, 4):
            b = tst[(tst.pos == pos) & (tst.kmin == PROD[0]) & (tst.hl == PROD[1]) & (tst.pw == PROD[2])]
            out["phi_by_position_test"][int(pos)] = {str(phi): float(b[f"{tgt}_{phi}"].sum() / b["n"].sum() - b[f"{tgt}_0.0"].sum() / b["n"].sum()) for phi in PHIS}
        res[tgt] = out
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "s42_rate_shrinkage.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    {"fit": fit, "analyse": analyse}[sys.argv[1]]()
