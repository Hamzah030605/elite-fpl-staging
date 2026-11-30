"""Decision-relevant evaluation of forecasts: accuracy, top-end calibration, captaincy and lineup selection.

Every function works on the one-row-per-(player, forecast gameweek k, target gameweek t) frame and compares models on the *same*
rows. Uncertainty comes from resampling whole gameweeks (clusters) or, for ordered per-gameweek series, circular blocks, never
from treating the ~500 players of one gameweek as independent observations.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from elitefpl.backtest.policy import realised_points
from elitefpl.evaluation.bootstrap import paired_difference, summarise_power

FORMATIONS = [(3, 4, 3), (3, 5, 2), (4, 3, 3), (4, 4, 2), (4, 5, 1), (5, 2, 3), (5, 3, 2), (5, 4, 1)]
QUOTA = {1: 2, 2: 5, 3: 5, 4: 3}


def gw_key(df: pd.DataFrame) -> np.ndarray:
    return (df["season"].astype(str) + "|" + df["k"].astype(int).astype(str).str.zfill(2)).to_numpy()


def _boot_ratio(num: np.ndarray, den: np.ndarray, ids: np.ndarray, f, n_boot: int = 3000, seed: int = 0) -> list[float]:
    """Cluster bootstrap of f(sum num / sum den) over the clusters in ``ids`` (rows of num/den are per cluster)."""
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    return [float(v) for v in np.quantile(f(num[pick].sum(1), den[pick].sum(1)), [0.025, 0.975])]


# ------------------------------------------------------------------------------------------------ forecast accuracy
def accuracy(df: pd.DataFrame, models: list[str], control: str = "ensemble", lead: int = 0, horizon: int = 1, seed: int = 0) -> pd.DataFrame:
    """One-gameweek (horizon=1, at lead 0) or multi-gameweek-sum (horizon=h) accuracy on rows where every model has a forecast."""
    if horizon == 1:
        d = df[df["lead"] == lead].dropna(subset=models + ["actual"]).copy()
        d["gw"] = gw_key(d)
        agg = d
    else:
        d = df[df["lead"] < horizon].dropna(subset=models + ["actual"]).copy()
        full = d.groupby(["season", "k", "player_id"]).filter(lambda g: len(g) == horizon)
        agg = full.groupby(["season", "k", "player_id"], as_index=False)[[*models, "actual"]].sum()
        agg["gw"] = gw_key(agg)
    ids = np.sort(agg["gw"].unique())
    pos = {g: i for i, g in enumerate(ids)}
    gi = agg["gw"].map(pos).to_numpy()
    n = np.bincount(gi, minlength=len(ids)).astype(float)
    sse = {m: np.bincount(gi, weights=(agg[m] - agg["actual"]).to_numpy() ** 2, minlength=len(ids)) for m in models}
    out = []
    sp = {m: np.nanmean([spearmanr(g[m], g["actual"]).statistic for _, g in agg.groupby("gw") if len(g) > 20]) for m in models}
    for m in models:
        e = (agg[m] - agg["actual"]).to_numpy()
        row = {"model": m, "n": len(agg), "gameweeks": len(ids), "rmse": float(np.sqrt((e ** 2).mean())), "mae": float(np.abs(e).mean()), "bias": float(-e.mean()), "spearman": float(sp[m])}
        if m != control and control in sse:
            f = lambda s, c: np.sqrt(s / c)  # noqa: E731
            rm_m, rm_c = np.sqrt(sse[m].sum() / n.sum()), np.sqrt(sse[control].sum() / n.sum())
            rng = np.random.default_rng(seed)
            pick = rng.integers(0, len(ids), size=(3000, len(ids)))
            diff = f(sse[m][pick].sum(1), n[pick].sum(1)) - f(sse[control][pick].sum(1), n[pick].sum(1))
            row.update({"rmse_minus_control": float(rm_m - rm_c), "rmse_diff_ci95": [float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))]})
        out.append(row)
    return pd.DataFrame(out)


# ------------------------------------------------------------------------------------------------ top-end calibration
def topn_calibration(df: pd.DataFrame, models: list[str], ns=(5, 10, 20, 50), lead: int = 0, premium_price: float = 10.0) -> pd.DataFrame:
    """Per gameweek take each model's top-N players *by that model*; compare mean forecast with mean realised points."""
    d = df[df["lead"] == lead].dropna(subset=models + ["actual"])
    rows = []
    for m in models:
        for n_ in ns:
            per = d.groupby(["season", "k"]).apply(lambda g, m=m, n_=n_: g.nlargest(n_, m)[[m, "actual"]].mean(), include_groups=False)
            gap = (per["actual"] - per[m]).to_numpy()
            lo, hi = np.quantile(np.random.default_rng(0).choice(gap, (3000, len(gap))).mean(1), [0.025, 0.975])
            rows.append({"model": m, "group": f"top{n_}", "forecast": float(per[m].mean()), "actual": float(per["actual"].mean()), "bias_actual_minus_forecast": float(gap.mean()),
                         "ci95": [float(lo), float(hi)], "gameweeks": len(per)})
        prem = d[d["price"] >= premium_price]
        if len(prem):
            per = prem.groupby(["season", "k"])[[m, "actual"]].mean()
            gap = (per["actual"] - per[m]).to_numpy()
            lo, hi = np.quantile(np.random.default_rng(0).choice(gap, (3000, len(gap))).mean(1), [0.025, 0.975])
            rows.append({"model": m, "group": f"price>={premium_price:g}", "forecast": float(per[m].mean()), "actual": float(per["actual"].mean()),
                         "bias_actual_minus_forecast": float(gap.mean()), "ci95": [float(lo), float(hi)], "gameweeks": len(per)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ captaincy
def captain_table(df: pd.DataFrame, models: list[str], pool: str = "selected20", lead: int = 0) -> pd.DataFrame:
    """Per gameweek: realised points of each model's captain pick among the candidate pool, the pool's oracle, and rank diagnostics."""
    d = df[df["lead"] == lead].dropna(subset=models + ["actual"])
    rows = []
    for (s, k), g in d.groupby(["season", "k"]):
        cand = g.nlargest(20, "selected") if pool == "selected20" else g.loc[g.nlargest(8, "selected").index.union(g.nlargest(8, "ensemble").index)]
        if len(cand) < 5:
            continue
        r = {"season": s, "k": k, "pool_size": len(cand), "oracle": cand["actual"].max(), "pool_mean": cand["actual"].mean(), "most_selected": cand.nlargest(1, "selected")["actual"].iloc[0]}
        best_rank = cand["actual"].rank(ascending=False, method="min")
        for m in models:
            i = cand[m].idxmax()
            r[m] = cand.at[i, "actual"]
            r[f"{m}__hit1"] = float(best_rank.loc[i] == 1)
            r[f"{m}__hit3"] = float(best_rank.loc[i] <= 3)
            r[f"{m}__rho"] = spearmanr(cand[m], cand["actual"]).statistic
        rows.append(r)
    return pd.DataFrame(rows)


def captain_summary(tab: pd.DataFrame, models: list[str], control: str = "ensemble", effect_of_interest: float = 0.3) -> pd.DataFrame:
    out = []
    for m in models:
        row = {"model": m, "gameweeks": len(tab), "mean_pts": tab[m].mean(), "regret_vs_pool_oracle": (tab["oracle"] - tab[m]).mean(),
               "hit1": tab[f"{m}__hit1"].mean(), "hit3": tab[f"{m}__hit3"].mean(), "mean_rank_corr": tab[f"{m}__rho"].mean(), "hauls_ge10": int((tab[m] >= 10).sum()), "blanks_le2": int((tab[m] <= 2).sum())}
        if m != control and control in tab:
            iv = paired_difference(tab[m], tab[control], block=4)
            row.update({"minus_control": iv.mean, "ci95": [iv.lo, iv.hi], **{f"power_{k}": v for k, v in summarise_power((tab[m] - tab[control]).to_numpy(), effect_of_interest=effect_of_interest).items() if k in ("effective_n", "mde_80pct_power")}})
        out.append(row)
    return pd.DataFrame(out)


# ------------------------------------------------------------------------------------------------ lineup selection
def template_squad(g: pd.DataFrame) -> list:
    """A realistic 15-man squad: the most-owned players that satisfy 2/5/5/3 and the three-per-club limit."""
    chosen, per_team, need = [], Counter(), dict(QUOTA)
    for idx, r in g.sort_values("selected", ascending=False).iterrows():
        et, tm = int(r["element_type"]), r["team"]
        if need[et] > 0 and per_team[tm] < 3:
            chosen.append(idx)
            need[et] -= 1
            per_team[tm] += 1
        if not any(need.values()):
            break
    return chosen


def choose_xi(scores: np.ndarray, et: np.ndarray, captain_weight: float = 1.0):
    """Best legal XI by summed score (+ the captain's score once more), bench ordered by score with the spare goalkeeper first.
    Equivalent to enumerating all 550 XIs because, within a formation, taking each position's top scorers is optimal."""
    gk = np.where(et == 1)[0]
    gk = gk[np.argsort(-scores[gk])]
    best = None
    pos_idx = {p: (lambda v: v[np.argsort(-scores[v])])(np.where(et == p)[0]) for p in (2, 3, 4)}
    for d, m, f in FORMATIONS:
        xi = [gk[0], *pos_idx[2][:d], *pos_idx[3][:m], *pos_idx[4][:f]]
        tot = scores[xi].sum() + captain_weight * scores[xi].max()
        if best is None or tot > best[0]:
            best = (tot, xi)
    xi = best[1]
    rest = [i for i in range(len(scores)) if i not in xi and et[i] != 1]
    rest.sort(key=lambda i: -scores[i])
    bench = [gk[1], *rest]
    order = sorted(xi, key=lambda i: -scores[i])
    return xi, bench, order[0], order[1]


def lineup_table(df: pd.DataFrame, models: list[str], lead: int = 0) -> pd.DataFrame:
    """Realised points (auto-subs, captain doubled) of the XI each model would field from the same template squad."""
    d = df[df["lead"] == lead].dropna(subset=models + ["actual"])
    rows = []
    for (s, k), g in d.groupby(["season", "k"]):
        sq = template_squad(g)
        if len(sq) < 15:
            continue
        sub = g.loc[sq]
        et = sub["element_type"].astype(int).to_numpy()
        ids = np.arange(15)
        pts = dict(zip(ids, sub["actual"].to_numpy(), strict=True))
        mins = dict(zip(ids, sub["actual_minutes"].to_numpy(), strict=True))
        etd = dict(zip(ids, et, strict=True))
        r = {"season": s, "k": k}
        xi, bench, cap, vice = choose_xi(sub["actual"].to_numpy(), et)  # hindsight reference
        r["oracle"] = realised_points([int(i) for i in xi], [int(i) for i in bench], int(cap), int(vice), etd, pts, mins)
        for m in models:
            xi, bench, cap, vice = choose_xi(sub[m].to_numpy(), et)
            r[m] = realised_points([int(i) for i in xi], [int(i) for i in bench], int(cap), int(vice), etd, pts, mins)
        rows.append(r)
    return pd.DataFrame(rows)


def lineup_summary(tab: pd.DataFrame, models: list[str], control: str = "ensemble") -> pd.DataFrame:
    out = []
    for m in models:
        row = {"model": m, "gameweeks": len(tab), "mean_pts": tab[m].mean(), "regret_vs_hindsight": (tab["oracle"] - tab[m]).mean()}
        if m != control:
            iv = paired_difference(tab[m], tab[control], block=4)
            row.update({"minus_control": iv.mean, "ci95": [iv.lo, iv.hi]})
        out.append(row)
    return pd.DataFrame(out)
