"""S4.1 team-goal model: walk-forward comparison of decay / xG-weight / ridge settings and a Dixon-Coles correction.

Phase 1 (``fit``): for every variant and every forecast origin k, fit the production team model on information before GW k and record
the predicted goal rate of every team in every match of GW k.  Phase 2 (``analyse``): metrics, selection (2023-24 + 2024-25 only), test
(2025-26 + 2026-27), paired cluster-bootstrap intervals, clean-sheet calibration, Dixon-Coles rho.

    .venv/bin/python scripts/v4/s41_team_model.py fit        # about 3-6 minutes on 4 cores
    .venv/bin/python scripts/v4/s41_team_model.py analyse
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
from elitefpl.backtest.agent import prior_matches
from elitefpl.backtest.history import SeasonData
from elitefpl.evaluation.bootstrap import cluster_bootstrap
from elitefpl.features.team_strength import fit_team_model, match_table

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
SELECT, TEST = ["2023-24", "2024-25"], ["2025-26", "2026-27"]
LAST_K = {"2026-27": 13}
PROD = (0.7, 0.02, 20.0)  # xG weight, ridge alpha, decay half-life (gameweek units, as implemented)
HL = [4.0, 8.0, 12.0, 20.0, 40.0, 1e6]
XW = [0.0, 0.3, 0.5, 0.7, 0.9, 1.0]
AL = [0.005, 0.02, 0.08, 0.3]
OUT_DIR = Path("docs/v4/stage4")
PRED = config.PROCESSED_DIR / "v4" / "s41_predictions.parquet"
_CACHE: dict = {}


def season_data(season: str):
    if season not in _CACHE:
        sd = SeasonData(season)
        M = match_table(sd.gw, sd.fixtures)
        M = M[M["event"] >= 1]
        _CACHE[season] = (M, sorted(sd.teams["id"].astype(int).tolist()), prior_matches(season, sd.teams))
    return _CACHE[season]


def matches_before(M, prior, k):
    mk = M[M["event"] < k]
    taper = max(0.0, 1 - (k - 1) / 8)  # exactly as models.xp.project
    if prior is not None and len(prior) and (taper > 0 or mk.empty):
        pm = prior.copy()
        pm["w_extra"] = max(taper, 0.05)
        return pd.concat([pm, mk.assign(w_extra=1.0)], ignore_index=True)
    return mk


def run_variant(args):
    xw, alpha, hl = args
    rows = []
    for season in SEASONS:
        M, teams, prior = season_data(season)
        for k in range(2, LAST_K.get(season, 38) + 1):
            ev = M[M["event"] == k]
            if ev.empty:
                continue
            tm = fit_team_model(matches_before(M, prior, k), teams, xg_weight=xw, alpha=alpha, half_life_matches=hl, as_of_event=k)
            for r in ev.itertuples():
                rows.append((xw, alpha, hl, season, k, r.fixture, r.team, r.opp, r.is_home, tm.rate(r.team, r.opp, bool(r.is_home)), r.goals_for, r.goals_against, r.xg_for))
    return rows


def fit():
    grid = sorted(set(itertools.product(XW, AL, HL)) | {PROD})
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(run_variant, grid, chunksize=2))
    df = pd.DataFrame([r for rr in res for r in rr], columns=["xw", "alpha", "hl", "season", "k", "fixture", "team", "opp", "is_home", "lam", "gf", "ga", "xgf"])
    PRED.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PRED)
    print(f"{len(grid)} variants, {len(df)} predictions in {time.time() - t0:.0f}s -> {PRED}")


def poisson_ll(y, lam):
    lam = np.clip(lam, 1e-9, None)
    return y * np.log(lam) - lam - gammaln(y + 1)


def dc_p_cs_and_ll(lam_h, lam_a, gh, ga, rho):
    """Per match under Dixon-Coles: log-likelihood of the observed score, P(home clean sheet)=P(away 0), P(away clean sheet)=P(home 0)."""
    from scipy.stats import poisson
    n = 12
    x = np.arange(n)
    ph = poisson.pmf(x[None, :], lam_h[:, None])  # (N, n)
    pa = poisson.pmf(x[None, :], lam_a[:, None])
    joint = ph[:, :, None] * pa[:, None, :]
    tau = np.ones_like(joint)
    tau[:, 0, 0] = 1 - lam_h * lam_a * rho
    tau[:, 0, 1] = 1 + lam_h * rho
    tau[:, 1, 0] = 1 + lam_a * rho
    tau[:, 1, 1] = 1 - rho
    J = np.clip(joint * tau, 1e-300, None)
    J = J / J.sum(axis=(1, 2), keepdims=True)
    idx = np.arange(len(lam_h))
    ll = np.log(J[idx, np.clip(gh, 0, n - 1).astype(int), np.clip(ga, 0, n - 1).astype(int)])
    return ll, J[:, :, 0].sum(axis=1), J[:, 0, :].sum(axis=1)  # P(away=0), P(home=0)


def analyse():
    df = pd.read_parquet(PRED)
    df["ll"] = poisson_ll(df["gf"].to_numpy(float), df["lam"].to_numpy())
    df["cluster"] = df["season"] + "_" + df["k"].astype(str)
    key = ["xw", "alpha", "hl"]
    sel = df[df["season"].isin(SELECT)].groupby(key)["ll"].mean().rename("ll_select")
    tst = df[df["season"].isin(TEST)].groupby(key)["ll"].mean().rename("ll_test")
    tab = pd.concat([sel, tst], axis=1).reset_index()
    prod = tab[(tab.xw == PROD[0]) & (tab.alpha == PROD[1]) & (tab.hl == PROD[2])].iloc[0]
    tab["d_select"], tab["d_test"] = tab["ll_select"] - prod["ll_select"], tab["ll_test"] - prod["ll_test"]
    best = tab.sort_values("ll_select", ascending=False).iloc[0]
    res: dict = {"production": {"xw": PROD[0], "alpha": PROD[1], "hl": PROD[2], "ll_select": float(prod.ll_select), "ll_test": float(prod.ll_test)},
                 "selected": {k: float(best[k]) for k in ("xw", "alpha", "hl", "ll_select", "ll_test", "d_select", "d_test")},
                 "n_variants": int(len(tab)), "top10_by_selection": tab.sort_values("ll_select", ascending=False).head(10).round(5).to_dict("records"),
                 "one_at_a_time": {}}
    for name, mask in (("half_life", (tab.xw == PROD[0]) & (tab.alpha == PROD[1])), ("xg_weight", (tab.alpha == PROD[1]) & (tab.hl == PROD[2])),
                       ("alpha", (tab.xw == PROD[0]) & (tab.hl == PROD[2]))):
        res["one_at_a_time"][name] = tab[mask].round(5).to_dict("records")

    def paired(var, seasons):
        a = df[(df.xw == var[0]) & (df.alpha == var[1]) & (df.hl == var[2]) & df.season.isin(seasons)].set_index(["season", "k", "fixture", "team"])["ll"]
        b = df[(df.xw == PROD[0]) & (df.alpha == PROD[1]) & (df.hl == PROD[2]) & df.season.isin(seasons)].set_index(["season", "k", "fixture", "team"])["ll"]
        d = (a - b).dropna()
        cl = d.index.get_level_values(0).astype(str) + "_" + d.index.get_level_values(1).astype(str)
        return cluster_bootstrap(d.to_numpy(), cl.to_numpy(), n_boot=4000).as_dict()

    sv = (best.xw, best.alpha, best.hl)
    res["paired_selected_vs_production"] = {"select": paired(sv, SELECT), "test": paired(sv, TEST), "test_2025-26": paired(sv, ["2025-26"]), "test_2026-27": paired(sv, ["2026-27"])}
    # best of each one-at-a-time axis also reported on test (selection on SELECT only)
    # --- clean-sheet calibration and Dixon-Coles on fixtures
    out_cs = {}
    for label, var in (("production", PROD), ("selected", sv)):
        d = df[(df.xw == var[0]) & (df.alpha == var[1]) & (df.hl == var[2])]
        h = d[d.is_home == 1].set_index("fixture")
        a = d[d.is_home == 0].set_index("fixture")
        f = h.join(a, lsuffix="_h", rsuffix="_a", how="inner")
        out_cs[label] = f.reset_index()
    rho_grid = np.round(np.arange(-0.25, 0.2501, 0.01), 3)
    f = out_cs["production"]
    fs = f[f.season_h.isin(SELECT)]
    ll_r = [dc_p_cs_and_ll(fs.lam_h.to_numpy(), fs.lam_a.to_numpy(), fs.gf_h.to_numpy(), fs.gf_a.to_numpy(), r)[0].sum() for r in rho_grid]
    rho_hat = float(rho_grid[int(np.argmax(ll_r))])
    res["dixon_coles"] = {"rho_hat_select": rho_hat, "ll_curve_select": {str(r): float(v) for r, v in zip(rho_grid[::5], np.array(ll_r)[::5], strict=True)}}
    for label in ("production", "selected"):
        f = out_cs[label]
        for part, seasons in (("select", SELECT), ("test", TEST)):
            g = f[f.season_h.isin(seasons)]
            lh, la, gh, ga = (g.lam_h.to_numpy(), g.lam_a.to_numpy(), g.gf_h.to_numpy(), g.gf_a.to_numpy())
            ll0, cs_h0, cs_a0 = dc_p_cs_and_ll(lh, la, gh, ga, 0.0)
            ll1, cs_h1, cs_a1 = dc_p_cs_and_ll(lh, la, gh, ga, rho_hat)
            y_h, y_a = (ga == 0).astype(float), (gh == 0).astype(float)
            brier0 = float(np.mean(np.r_[(cs_h0 - y_h) ** 2, (cs_a0 - y_a) ** 2]))
            brier1 = float(np.mean(np.r_[(cs_h1 - y_h) ** 2, (cs_a1 - y_a) ** 2]))
            p0 = np.r_[cs_h0, cs_a0]
            y0 = np.r_[y_h, y_a]
            bins = pd.qcut(p0, 5, duplicates="drop")
            rel = pd.DataFrame({"p": p0, "y": y0, "b": bins}).groupby("b", observed=True).agg(pred=("p", "mean"), freq=("y", "mean"), n=("y", "size")).round(4)
            res["dixon_coles"][f"{label}_{part}"] = {"n_matches": int(len(g)), "score_ll_per_match_indep": float(ll0.mean()), "score_ll_per_match_dc": float(ll1.mean()),
                                                      "cs_brier_indep": brier0, "cs_brier_dc": brier1, "mean_pred_cs": float(p0.mean()), "freq_cs": float(y0.mean()),
                                                      "reliability_quintiles": rel.reset_index(drop=True).to_dict("records")}
    # effective decay of the production setting (weight of a match 12 gameweeks old)
    res["production_decay_weight_12_gw_old"] = float(0.5 ** (12 / PROD[2]))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "s41_team_model.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps({k: res[k] for k in ("production", "selected", "paired_selected_vs_production", "production_decay_weight_12_gw_old")}, indent=1, default=float))
    print(json.dumps(res["dixon_coles"], indent=1, default=float)[:3000])


if __name__ == "__main__":
    {"fit": fit, "analyse": analyse}[sys.argv[1]]()
