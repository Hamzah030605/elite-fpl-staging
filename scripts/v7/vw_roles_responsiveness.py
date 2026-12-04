#!/usr/bin/env python3
"""Stage 7, Experiments V (tactical role change detection) and W (responsiveness of the ensemble). Pre-registered; run once; hyperparameters fixed a priori.

V  Bayesian online change-point detection (Adams-MacKay, Gaussian observations with conjugate normal prior on the mean, constant hazard 1/30) on per-90 expected goal
   involvement (matches of at least 45 minutes). Flag after match t: P(run length <= 3) > 0.8 and the change-weighted mean shifts by more than one between-player standard deviation of
   the position. Position variances come from 2023-24 only; tests on 2024-25 and 2025-26.
   Test: realised minus incumbent-forecast points over the next three gameweeks (the forecasts made at the flag time), flagged against price- and forecast-matched unflagged players.
W  Responsiveness: slope of the next-gameweek residual (actual - ensemble, lead 0) on the player's mean residual over the previous three gameweeks (known at the deadline), by decision
   set. Gameweek-block bootstrap.
Output docs/v7/stage7/vw_roles_responsiveness.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.evaluation.bootstrap import circular_block_bootstrap

OUT = Path(config.PROJECT_ROOT, "docs", "v7", "stage7")
SEASONS = ("2023-24", "2024-25", "2025-26")
HAZARD = 1 / 30
P_CP, MIN_MIN, RUN_MAX = 0.8, 45, 3


def series(season: str) -> pd.DataFrame:
    g = SeasonData(season).gw
    g = g[g["minutes"] >= MIN_MIN].copy()
    g["x"] = g["expected_goal_involvements"].astype(float) / g["minutes"] * 90
    g = g.sort_values(["player_id", "kickoff_time"])
    g["season"] = season
    return g[["season", "player_id", "event", "kickoff_time", "x", "element_type"]]


def priors(df: pd.DataFrame) -> dict:
    """Per position: observation variance (within player), prior mean and variance of player means; from the reference season only."""
    out = {}
    for pos, g in df.groupby("element_type"):
        within = g.groupby("player_id")["x"].agg(["var", "mean", "count"]).query("count >= 8")
        out[int(pos)] = {"obs_var": float(within["var"].mean()), "m0": float(within["mean"].mean()), "tau2": float(max(within["mean"].var() - within["var"].mean() / within["count"].mean(), 1e-4))}
    return out


def bocpd(x: np.ndarray, m0: float, tau2: float, s2: float) -> list[tuple[float, float]]:
    """After each observation: (P(run length <= RUN_MAX), change-weighted posterior mean minus the no-change posterior mean)."""
    T = len(x)
    out = []
    logR = np.array([0.0])  # run-length posterior over [0..t]
    n = np.array([0.0])
    s = np.array([0.0])
    for t in range(T):
        post_var = 1.0 / (1.0 / tau2 + n / s2)
        post_mean = post_var * (m0 / tau2 + s / s2)
        pred_var = post_var + s2
        ll = -0.5 * (np.log(2 * np.pi * pred_var) + (x[t] - post_mean) ** 2 / pred_var)
        growth = logR + ll + np.log(1 - HAZARD)
        cp = np.logaddexp.reduce(logR + ll) + np.log(HAZARD)
        newlog = np.concatenate([[cp], growth])
        newlog -= np.logaddexp.reduce(newlog)
        n = np.concatenate([[0.0], n + 1])
        s = np.concatenate([[0.0], s + x[t]])
        logR = newlog
        pv = 1.0 / (1.0 / tau2 + n / s2)
        pm = pv * (m0 / tau2 + s / s2)
        p = np.exp(logR)
        out.append((float(p[: RUN_MAX + 1].sum()), float((p * pm).sum() - pm[-1])))  # pm[-1]: run length t+1 = no change at all
    return out


def flags(df: pd.DataFrame, pri: dict) -> pd.DataFrame:
    rows = []
    for (season, pid), g in df.groupby(["season", "player_id"]):
        if len(g) < 8:
            continue
        pos = int(g["element_type"].iloc[0])
        p = pri[pos]
        res = bocpd(g["x"].to_numpy(), p["m0"], p["tau2"], p["obs_var"])
        for (pc, dl), ev in zip(res, g["event"].to_numpy(), strict=True):
            rows.append((season, pid, int(ev), pc, dl, np.sqrt(p["tau2"])))
    f = pd.DataFrame(rows, columns=["season", "player_id", "event", "p_cp", "delta", "tau"])
    f["up"] = (f["p_cp"] > P_CP) & (f["delta"] > f["tau"])
    f["down"] = (f["p_cp"] > P_CP) & (f["delta"] < -f["tau"])
    return f


def block_ratio(df: pd.DataFrame, num: str, den: str, gw: str) -> dict:
    s = df.groupby(gw)[[num, den]].sum().sort_index()
    est = s[num].sum() / s[den].sum()
    iv = circular_block_bootstrap(np.arange(len(s)), block=4, n_boot=1, seed=0)  # only to reuse the interval object type
    rng = np.random.default_rng(0)
    n = len(s)
    nb = int(np.ceil(n / 4))
    boots = []
    for _ in range(3000):
        idx = ((rng.integers(0, n, size=nb)[:, None] + np.arange(4)[None, :]) % n).ravel()[:n]
        boots.append(s[num].to_numpy()[idx].sum() / max(s[den].to_numpy()[idx].sum(), 1e-9))
    return {"mean": float(est), "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))], "n_gw": int(n), "n_flagged": float(s[den].sum()), "_": iv.n}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    all_s = pd.concat([series(s) for s in SEASONS], ignore_index=True)
    pri = priors(all_s[all_s["season"] == "2023-24"])
    fl = flags(all_s, pri)
    fl["k"] = fl["event"] + 1  # flag known at the deadline of the next gameweek
    fl = fl.sort_values(["season", "player_id", "k"]).drop_duplicates(["season", "player_id", "k"], keep="last")
    fc = pd.read_parquet(config.PROCESSED_DIR / "v2" / "forecasts_s2.parquet", columns=["season", "k", "t", "lead", "player_id", "element_type", "ensemble", "actual", "price", "f_n_matches"])
    fc = fc[fc["ensemble"].notna() & (fc["lead"] <= 2)].copy()
    fc["resid"] = fc["actual"] - fc["ensemble"]
    fc["gwkey"] = fc["season"] + "-" + fc["k"].astype(int).astype(str).str.zfill(2)
    res: dict = {"priors": pri, "flag_counts": {s: {"up": int(fl[(fl.season == s)]["up"].sum()), "down": int(fl[(fl.season == s)]["down"].sum()), "player_weeks": int((fl.season == s).sum())} for s in SEASONS}}
    # ---- V
    base = fc[fc["lead"] == 0][["season", "k", "player_id", "element_type", "ensemble", "price", "gwkey"]].rename(columns={"ensemble": "e0"})
    mean3 = fc.groupby(["season", "k", "player_id"])["resid"].mean().rename("resid3").reset_index()
    d = base.merge(mean3, on=["season", "k", "player_id"]).merge(fl[["season", "player_id", "k", "up", "down"]], on=["season", "player_id", "k"], how="left")
    d[["up", "down"]] = d[["up", "down"]].fillna(False).astype(bool)
    d["pb"] = (d["price"] / 0.5).round()
    d["eb"] = (d["e0"] / 0.5).round()
    res["V"] = {}
    for test in ("2024-25", "2025-26"):
        t = d[d["season"] == test]
        out = {}
        for kind in ("up", "down"):
            rows = []
            for (gw, _pos, _pb, _eb), g in t.groupby(["gwkey", "element_type", "pb", "eb"]):
                f, c = g[g[kind]], g[~g["up"] & ~g["down"]]
                if len(f) and len(c) >= 3:
                    rows.append((gw, len(f) * (f["resid3"].mean() - c["resid3"].mean()), len(f)))
            m = pd.DataFrame(rows, columns=["gw", "num", "den"])
            out[kind] = block_ratio(m, "num", "den", "gw") if len(m) else {"n_flagged": 0}
        res["V"][test] = out
    # ---- W: residual at lead 0 against the previous-three-gameweek mean residual
    L0 = fc[fc["lead"] == 0].sort_values(["season", "player_id", "k"]).copy()
    L0["lag3"] = L0.groupby(["season", "player_id"])["resid"].transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
    ret = pd.read_parquet(config.PROCESSED_DIR / "v5" / "d5_frame_probs.parquet", columns=["season", "k", "lead", "player_id", "r_gap_before", "r_block_len", "r_last_start", "r_recent5_start"])
    ret = ret[ret["lead"] == 0].drop(columns="lead")
    L0 = L0.merge(ret, on=["season", "k", "player_id"], how="left").dropna(subset=["lag3"])
    L0["cap"] = L0.groupby("gwkey")["ensemble"].rank(ascending=False) <= 10
    L0["ret"] = (L0["r_gap_before"] >= 3) & L0["r_block_len"].between(1, 3)
    L0["newstart"] = (L0["r_last_start"] == 1) & (L0["r_recent5_start"] <= 0.4)
    qe = L0.groupby(["gwkey", "element_type"])["ensemble"].transform(lambda s: s.rank(pct=True))
    qp = L0.groupby(["gwkey", "element_type"])["price"].transform(lambda s: s.rank(pct=True))
    L0["under"] = (qe >= 0.75) & (qp <= 0.25)
    L0["flag_up"] = L0.merge(fl[["season", "player_id", "k", "up"]], on=["season", "player_id", "k"], how="left")["up"].fillna(False).to_numpy()
    sets = {"all": L0["ensemble"].notna(), "captain_top10": L0["cap"], "returners": L0["ret"], "new_starters": L0["newstart"], "underpriced": L0["under"], "flagged_role_up": L0["flag_up"]}
    res["W"] = {}
    for test in ("2024-25", "2025-26"):
        res["W"][test] = {}
        for name, mask in sets.items():
            g = L0[(L0["season"] == test) & mask]
            if len(g) < 100:
                res["W"][test][name] = {"n": int(len(g)), "note": "too few rows"}
                continue
            x, y = g["lag3"].to_numpy(), g["resid"].to_numpy()
            slope = float(np.cov(x, y, ddof=0)[0, 1] / np.var(x))
            gw = sorted(g["gwkey"].unique())
            rng = np.random.default_rng(1)
            gsum = {k: (v["lag3"].to_numpy(), v["resid"].to_numpy()) for k, v in g.groupby("gwkey")}
            boots = []
            for _ in range(2000):
                pick = [gw[i] for i in ((rng.integers(0, len(gw), size=int(np.ceil(len(gw) / 4)))[:, None] + np.arange(4)[None, :]) % len(gw)).ravel()[: len(gw)]]
                xs = np.concatenate([gsum[p][0] for p in pick])
                ys = np.concatenate([gsum[p][1] for p in pick])
                boots.append(np.cov(xs, ys, ddof=0)[0, 1] / max(np.var(xs), 1e-9))
            res["W"][test][name] = {"n": int(len(g)), "slope": slope, "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))], "mean_resid": float(y.mean())}
    # ---- W follow-up (pre-registered consequence of a "too slow" finding): corrective challenger = forecast + slope x lagged residual, slope fitted on earlier seasons only
    full = L0.copy()
    full["lag3"] = full["lag3"].fillna(0.0)
    res["W_corrective"] = {}
    for sp, (trs, tes) in {"A": (["2023-24"], "2024-25"), "B": (["2023-24", "2024-25"], "2025-26")}.items():
        tr, te = full[full["season"].isin(trs)], full[full["season"] == tes].copy()
        b_all = float((tr["lag3"] * tr["resid"]).sum() / (tr["lag3"] ** 2).sum())
        trc = tr[tr["cap"]]
        b_cap = float((trc["lag3"] * trc["resid"]).sum() / (trc["lag3"] ** 2).sum())
        te["f_all"] = te["ensemble"] + b_all * te["lag3"]
        te["f_cap"] = te["ensemble"] + np.where(te["cap"], b_cap * te["lag3"], 0.0)
        out = {"beta_all": b_all, "beta_captain_set": b_cap, "rmse_raw": float(np.sqrt(((te["ensemble"] - te["actual"]) ** 2).mean())), "rmse_f_all": float(np.sqrt(((te["f_all"] - te["actual"]) ** 2).mean()))}
        for name in ("f_all", "f_cap"):
            c1, c3 = [], []
            for _, g in te.groupby("gwkey"):
                r, x = g.nlargest(3, "ensemble"), g.nlargest(3, name)
                c1.append(x["actual"].iloc[0] - r["actual"].iloc[0])
                c3.append(x["actual"].mean() - r["actual"].mean())
            for lab, v in (("captain_top1", c1), ("captain_top3", c3)):
                iv = circular_block_bootstrap(np.asarray(v), block=4, n_boot=4000)
                out[f"{name}_{lab}_minus_raw"] = {"mean": iv.mean, "ci95": [iv.lo, iv.hi], "n_gw": iv.n}
        res["W_corrective"][sp] = out
    (OUT / "vw_roles_responsiveness.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({"priors": res["priors"], "flag_counts": res["flag_counts"]}, default=float))
    for sp in ("2024-25", "2025-26"):
        print("V", sp, {k: ({kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items() if kk != '_'}) for k, v in res["V"][sp].items()})
        for name, v in res["W"][sp].items():
            print("W", sp, name, {k: (np.round(x, 3).tolist() if isinstance(x, (float, list)) else x) for k, x in v.items()})
    for sp, v in res["W_corrective"].items():
        print("W_corrective", sp, {k: (round(x, 3) if isinstance(x, float) else {kk: (np.round(vv, 3).tolist() if isinstance(vv, (float, list)) else vv) for kk, vv in x.items()}) for k, x in v.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
