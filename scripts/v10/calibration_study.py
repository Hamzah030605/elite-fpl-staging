#!/usr/bin/env python3
"""Phases 4 and 5 of the Stage 10 remediation: starting-probability / minutes calibration and clean-sheet calibration, with rolling-origin challengers.

Read-only. Never touches a ledger, the FPL account or any production forecast: challengers are evaluated on out-of-sample walk-forward data and stay in shadow.
Inputs: a rebuilt frozen data directory (ELITEFPL_DATA_DIR) and, for the prospective check, the live ledger's frozen pre-deadline shadow records (read only).

    ELITEFPL_DATA_DIR=<rebuilt data dir> PYTHONPATH=src python scripts/v10/calibration_study.py --out <dir> [--ledger ~/elite-fpl-ledger]

Evaluation protocol (fixed before looking at GW17): expanding-window rolling origin, train on gameweeks < k, predict k, for k = FIRST..16; pooled out-of-sample Brier score, log loss,
expected calibration error (10 equal-count bins) and AUC; 95% intervals by bootstrap over gameweeks x players. Nothing is chosen by GW17 outcomes (GW17 is excluded from every fit).
"""
from __future__ import annotations

import argparse
import json
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
FIRST = 8  # first evaluated gameweek (needs history to train on)


def metrics(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> dict:
    from sklearn.metrics import roc_auc_score

    p = np.clip(p, 1e-4, 1 - 1e-4)
    q = pd.qcut(pd.Series(p).rank(method="first"), n_bins, labels=False)
    ece = float(sum(abs(y[q == b].mean() - p[q == b].mean()) * (q == b).mean() for b in range(n_bins) if (q == b).any()))
    return {"n": int(len(y)), "brier": float(np.mean((p - y) ** 2)), "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), "ece": ece, "mean_pred": float(p.mean()), "mean_actual": float(y.mean()),
            "auc": float(roc_auc_score(y, p)) if 0 < y.mean() < 1 else float("nan")}


def reliability(y, p, bins=(0, .1, .3, .5, .7, .8, .9, .95, 1.0001)) -> pd.DataFrame:
    d = pd.DataFrame({"y": y, "p": p})
    d["bin"] = pd.cut(d.p, list(bins), right=False)
    return d.groupby("bin", observed=True).agg(n=("y", "size"), predicted=("p", "mean"), actual=("y", "mean")).round(3)


def boot_ci(y, p, key, fn, B=300, seed=0):
    rng = np.random.default_rng(seed)
    ks = np.unique(key)
    vals = []
    for _ in range(B):
        pick = rng.choice(ks, len(ks))
        idx = np.concatenate([np.where(key == k)[0] for k in pick])
        vals.append(fn(y[idx], p[idx]))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def build(snap):
    """Walk-forward frame with the model's own start probability and clean-sheet quantities, plus as-of features and realised outcomes."""
    from elitefpl.models.xp import project

    pg = snap.player_gw.copy()
    fx = snap.fixtures.copy()
    fx["kickoff"] = pd.to_datetime(fx["kickoff_time"], utc=True)
    rows = []
    for _, f in fx[fx.event.notna()].iterrows():
        for t, o, h, gf, ga in ((f.team_h, f.team_a, 1, f.team_h_score, f.team_a_score), (f.team_a, f.team_h, 0, f.team_a_score, f.team_h_score)):
            rows.append(dict(fixture=f.id, event=int(f.event), team=int(t), opp=int(o), home=h, gf=gf, ga=ga, kickoff=f.kickoff, finished=bool(f.finished)))
    tm = pd.DataFrame(rows).sort_values(["team", "kickoff"])
    tm["prev_kick"] = tm.groupby("team").kickoff.shift(1)
    tm["rest_days"] = (tm.kickoff - tm.prev_kick).dt.total_seconds() / 86400
    tm["rest_days"] = tm.rest_days.fillna(7.0).clip(upper=14)
    tm["m14"] = [int(((tm.team == r.team) & (tm.kickoff < r.kickoff) & (tm.kickoff >= r.kickoff - pd.Timedelta(days=14))).sum()) for r in tm.itertuples()]
    tm["cs"] = np.where(tm.finished, (tm.ga == 0).astype(float), np.nan)
    tm = tm.sort_values(["team", "kickoff"])
    tm["cs_last5"] = tm.groupby("team").cs.transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    tm["ga_last5"] = tm.groupby("team").ga.transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    pgs = pg.sort_values(["player_id", "event"]).copy()
    pgs["st"] = (pgs.starts > 0).astype(float)
    g = pgs.groupby("player_id")
    for n in (3, 5, 10):
        pgs[f"starts_last{n}"] = g.st.transform(lambda s, n=n: s.shift(1).rolling(n, min_periods=1).mean())
    pgs["mins_last3"] = g.minutes.transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    pgs["missed_prev"] = g.minutes.transform(lambda s: (s.shift(1) == 0).astype(float))
    feat = pgs.groupby(["player_id", "event"]).agg(starts_last3=("starts_last3", "first"), starts_last5=("starts_last5", "first"), starts_last10=("starts_last10", "first"), mins_last3=("mins_last3", "first"),
                                                     missed_prev=("missed_prev", "first"), minutes=("minutes", "sum"), starts=("starts", "sum"), n=("fixture", "count"), cs=("clean_sheets", "sum")).reset_index()
    out = []
    for k in range(3, 17):
        pr = project(snap, gws=[k], as_of_event=k)
        d = pr.detail[pr.detail.event == k]
        d = d.groupby("player_id").agg(element_type=("element_type", "first"), team=("team", "first"), price=("price", "first"), fixture=("fixture", "first"), opp=("opp", "first"), is_home=("is_home", "first"), nfix=("fixture", "count"),
                                       p_start=("p_start_fx", "first"), p60=("p60", "first"), p_cs=("p_cs", "first"), xmins=("xmins", "sum"), lam_against=("lam_against", "first"), lam_for=("lam_for", "first"), m_start=("m_start", "first")).reset_index()
        d["event"] = k
        out.append(d)
    D = pd.concat(out, ignore_index=True).merge(feat, on=["player_id", "event"], how="left")
    D = D.merge(tm[["fixture", "team", "rest_days", "m14", "cs_last5", "ga_last5", "cs", "ga", "gf"]].rename(columns={"cs": "team_cs", "ga": "team_ga", "gf": "team_gf"}), on=["fixture", "team"], how="left")
    D[["minutes", "starts", "n", "cs"]] = D[["minutes", "starts", "n", "cs"]].fillna(0)
    return D, tm


def rolling(D, y_col, base_col, feats, make, first=FIRST):
    """Expanding-window rolling origin: fit on events < k, predict event k. ``make`` returns a fitted-model factory."""
    preds = []
    for k in range(first, 17):
        tr, te = D[(D.event < k)], D[D.event == k]
        if len(tr) < 200 or len(te) == 0:
            continue
        pk = make(tr, te)
        preds.append(te.assign(pred=pk))
    return pd.concat(preds)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ledger", type=Path, default=Path.home() / "elite-fpl-ledger")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression

    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.ingest import fetch_snapshot

    snap = fetch_snapshot(FPLClient(), force=False)
    D, tm = build(snap)
    D.to_parquet(a.out / "calibration_frame.parquet")
    log = []
    P = lambda *s: (print(*s, flush=True), log.append(" ".join(str(x) for x in s)))  # noqa: E731

    # ============================================================== PHASE 4: starting probability and minutes
    S = D[(D.nfix == 1) & (D.event >= 6) & (D.p_start > 0.05)].copy()
    S["y"] = (S.starts > 0).astype(float)
    P(f"PHASE 4  sample: {len(S)} player-gameweeks, GW{int(S.event.min())}-{int(S.event.max())}, {S.player_id.nunique()} players (single-fixture gameweeks, model start probability > 0.05)")
    reg = S[S.p_start >= 0.9]
    P(f"regular starter (as-of definition): model start probability >= 0.90: n={len(reg)} ({len(reg) / len(S):.1%} of rows); {(S.p_start.round(3) == 0.95).mean():.1%} of all rows sit exactly on the model's 0.95 cap")
    P(f"definition B: started >= 4 of the previous 5 matches: n={int((S.starts_last5 >= 0.8).sum())}; predicted {S[S.starts_last5 >= .8].p_start.mean():.3f}, actual {S[S.starts_last5 >= .8].y.mean():.3f}")
    m0 = metrics(S.y.values, S.p_start.values)
    P("current model, all:", {k: round(v, 4) for k, v in m0.items()})
    P("reliability (current):\n" + reliability(S.y, S.p_start).to_string())
    P(f"regulars (>=0.9): predicted {reg.p_start.mean():.3f} actual {(reg.starts > 0).mean():.3f}; expected minutes {reg.xmins.mean():.1f} actual {reg.minutes.mean():.1f}; "
      f"started-and-60+: actual {((reg.minutes >= 60)).mean():.3f} vs model p60 {reg.p60.mean():.3f}")
    # slices
    S["pos"] = S.element_type.map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"})
    S["pb"] = pd.cut(S.price, [0, 4.5, 5.5, 7, 9, 20])
    S["cong"] = pd.cut(S.m14, [-1, 1, 2, 10], labels=["<=1 match in 14d", "2 matches", "3+ matches"])
    reg = S[S.p_start >= 0.9]
    for col, lab in (("pos", "position"), ("pb", "price"), ("cong", "congestion (matches in previous 14 days)"), ("missed_prev", "missed previous match")):
        t = reg.groupby(col, observed=True).agg(n=("y", "size"), predicted=("p_start", "mean"), actual=("y", "mean")).round(3)
        t["gap"] = (t.actual - t.predicted).round(3)
        P(f"regulars by {lab}:\n" + t.to_string())
    byteam = reg.groupby("team").agg(n=("y", "size"), predicted=("p_start", "mean"), actual=("y", "mean")); byteam = byteam[byteam.n >= 15]
    P(f"regulars by club (n>=15): {len(byteam)} clubs; gap actual-predicted mean {(byteam.actual - byteam.predicted).mean():+.3f}, sd {(byteam.actual - byteam.predicted).std():.3f}, clubs with gap <= -0.05: {(byteam.actual - byteam.predicted <= -0.05).sum()}")
    byev = reg.groupby("event").agg(n=("y", "size"), predicted=("p_start", "mean"), actual=("y", "mean")); P("regulars by gameweek:\n" + byev.round(3).T.to_string())
    # prospective check on the live frozen shadow records (genuinely pre-deadline, with the availability matrix)
    pro = []
    for ev in (13, 14, 15, 16):
        for d in sorted((a.ledger / "shadow" / f"GW{ev}").glob("*/staging/projections.parquet")):
            pr = pd.read_parquet(d)
            pr = pr[["player_id", "p_start", f"{ev}_xMins", f"{ev}_nfix"]].rename(columns={f"{ev}_xMins": "xmins", f"{ev}_nfix": "nfix"})
            pr["event"] = ev
            pro.append(pr)
            break
    if pro:
        Pr = pd.concat(pro).merge(D[["player_id", "event", "starts", "minutes"]], on=["player_id", "event"], how="left")
        Pr = Pr[(Pr.nfix == 1) & (Pr.p_start > 0.05)].dropna(subset=["starts"])
        Pr["y"] = (Pr.starts > 0).astype(float)
        rg = Pr[Pr.p_start >= 0.9]
        P(f"PROSPECTIVE (frozen pre-deadline shadow records GW13-16, live availability matrix on): n={len(Pr)}; regulars n={len(rg)}: predicted {rg.p_start.mean():.3f} actual {rg.y.mean():.3f}; expected minutes {rg.xmins.mean():.1f} actual {rg.minutes.mean():.1f}")
        P("prospective metrics:", {k: round(v, 4) for k, v in metrics(Pr.y.values, Pr.p_start.values).items()})
    # challengers (rolling origin on as-of walk-forward data)
    lg = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))  # noqa: E731
    X = lambda d: np.column_stack([lg(d.p_start), d.starts_last5.fillna(d.p_start), d.starts_last10.fillna(d.p_start), d.mins_last3.fillna(60) / 90, d.missed_prev.fillna(0), d.rest_days.fillna(7), d.m14.fillna(1),
                                   (d.element_type == 1) * 1.0, (d.element_type == 2) * 1.0, (d.element_type == 4) * 1.0, d.price / 10])
    def iso(tr, te):
        m = IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds="clip").fit(tr.p_start, tr.y)
        return m.predict(te.p_start)

    def platt(tr, te):
        m = LogisticRegression(C=100).fit(lg(tr.p_start).values.reshape(-1, 1), tr.y)
        return m.predict_proba(lg(te.p_start).values.reshape(-1, 1))[:, 1]

    def logit_feat(tr, te):
        from sklearn.preprocessing import StandardScaler

        sc = StandardScaler().fit(X(tr))
        m = LogisticRegression(C=1.0, max_iter=500).fit(sc.transform(X(tr)), tr.y)
        return m.predict_proba(sc.transform(X(te)))[:, 1]

    def gbm(tr, te):
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=150, l2_regularization=1.0).fit(X(tr), tr.y)
        return m.predict_proba(X(te))[:, 1]

    methods = {"current model": lambda tr, te: te.p_start.values, "subtract 10.5pp from everyone (the shortcut we were told not to take)": lambda tr, te: np.clip(te.p_start.values - 0.105, 0.01, 0.99),
               "isotonic on model p": iso, "Platt (logistic on logit p)": platt, "logistic + as-of features": logit_feat, "gradient boosting + as-of features": gbm}
    rows, keep = [], {}
    for name, fn in methods.items():
        R_ = rolling(S, "y", "p_start", None, fn)
        keep[name] = R_
        y, p = R_.y.values, R_.pred.values
        m = metrics(y, p)
        lo, hi = boot_ci(y, p, R_.event.values, lambda yy, pp: float(np.mean((pp - yy) ** 2)))
        rg = R_[R_.p_start >= 0.9]
        rows.append({"method": name, **{k: round(m[k], 4) for k in ("n", "brier", "logloss", "ece", "auc")}, "brier_95%": f"[{lo:.4f}, {hi:.4f}]", "regulars_pred": round(float(rg.pred.mean()), 3), "regulars_actual": round(float(rg.y.mean()), 3)})
    T4 = pd.DataFrame(rows)
    P(f"rolling-origin out-of-sample (GW{FIRST}-16, n={len(keep['current model'])}):\n" + T4.to_string(index=False))
    base = keep["current model"]
    for name in ("isotonic on model p", "Platt (logistic on logit p)", "logistic + as-of features", "gradient boosting + as-of features"):
        d = (keep[name].pred.values - base.y.values) ** 2 - (base.pred.values - base.y.values) ** 2
        ev = base.event.values
        gw = pd.Series(d).groupby(ev).mean()
        P(f"  paired Brier difference vs current: {name}: {d.mean():+.5f}; improves in {int((gw < 0).sum())} of {len(gw)} gameweeks")
    T4.to_csv(a.out / "phase4_start_probability_challengers.csv", index=False)
    reliability(base.y, base.pred).to_csv(a.out / "phase4_reliability_current.csv")
    best = keep["logistic + as-of features"]
    reliability(best.y, best.pred).to_csv(a.out / "phase4_reliability_logistic.csv")
    P("reliability, current vs logistic+features (regular and non-regular bands), out of sample:\n" + pd.concat({"current": reliability(base.y, base.pred), "logistic+features": reliability(best.y, best.pred)}, axis=1).to_string())
    # what it does to expected points: scale minutes-driven value by calibrated/modelled start probability
    sc_ = (best.pred.values / base.p_start.values)
    P(f"effect on expected points: the calibrated start probability is on average {np.mean(sc_):.3f} x the model's; for regulars {np.mean(sc_[base.p_start.values >= .9]):.3f} x; a regular forecast at 4.5 xP becomes about {4.5 * np.mean(sc_[base.p_start.values >= .9]):.2f} (minutes-driven components scale with it)")
    P(f"ranking effect: Spearman correlation between model and calibrated start probability among players with p_start>0.05: {pd.Series(base.p_start.values).corr(pd.Series(best.pred.values), method='spearman'):.3f}")

    # ============================================================== PHASE 5: clean sheets
    C = D[(D.nfix == 1) & (D.event >= 3)].drop_duplicates(["fixture", "team"]).copy()
    C = C[C.team_cs.notna()]
    C["y"] = C.team_cs.astype(float)
    C["p"] = np.exp(-C.lam_against)
    P(f"\nPHASE 5  team clean-sheet sample: {len(C)} team-matches, GW{int(C.event.min())}-{int(C.event.max())}; realised rate {C.y.mean():.3f}; model mean {C.p.mean():.3f}")
    P("team clean-sheet reliability (model exp(-lambda_against)):\n" + reliability(C.y, C.p, bins=(0, .15, .2, .25, .3, .35, .4, .5, 1.0001)).to_string())
    m = metrics(C.y.values, C.p.values, 5)
    P("metrics (current):", {k: round(v, 4) for k, v in m.items()})
    lgc = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))  # noqa: E731
    fit = LogisticRegression(C=1e6).fit(lgc(C.p).values.reshape(-1, 1), C.y)
    P(f"calibration slope on logit scale (1.0 = calibrated, <1 = over-dispersed): {fit.coef_[0][0]:.3f}, intercept {fit.intercept_[0]:+.3f}")
    # the earlier player-level comparison mixed the minutes condition: redo with the model's own player-level probability p60 * p_cs
    G = D[(D.element_type.isin([1, 2])) & (D.nfix == 1) & (D.event >= 6) & (D.xmins >= 30)].copy()
    G["y"] = (G.cs > 0).astype(float)
    G["p_player"] = G.p60 * G.p_cs
    P(f"player-level clean sheets (GK/DEF, xmins>=30, n={len(G)}):\n  comparing realised CS with the TEAM probability only (what I did before: wrong, ignores the 60-minute rule): predicted {G.p_cs.mean():.3f}, actual {G.y.mean():.3f}"
      f"\n  comparing with the model's PLAYER probability p60 x p_cs: predicted {G.p_player.mean():.3f}, actual {G.y.mean():.3f}")
    P("player-level reliability (p60 x p_cs):\n" + reliability(G.y, G.p_player, bins=(0, .1, .15, .2, .25, .3, .4, 1.0001)).to_string())
    lp = LogisticRegression(C=1e6).fit(lgc(G.p_player).values.reshape(-1, 1), G.y)
    P(f"player-level calibration slope {lp.coef_[0][0]:.3f}, intercept {lp.intercept_[0]:+.3f}")
    # challengers, rolling origin on team-matches
    CS = C.sort_values("event")
    def fx_features(d):
        return np.column_stack([np.log(d.lam_against), np.log(d.lam_for), d.is_home, d.rest_days.fillna(7), d.cs_last5.fillna(d.cs_last5.mean()), d.ga_last5.fillna(1.2)])

    def shrink(tr, te):
        grid = np.linspace(0.2, 1.4, 25)
        mean = np.log(tr.lam_against).mean()
        best = min(grid, key=lambda w: -np.mean(tr.y * np.log(np.exp(-np.exp(mean + w * (np.log(tr.lam_against) - mean)))) + (1 - tr.y) * np.log(1 - np.exp(-np.exp(mean + w * (np.log(tr.lam_against) - mean))))))
        return np.exp(-np.exp(mean + best * (np.log(te.lam_against) - mean)))

    def platt_t(tr, te):
        mm = LogisticRegression(C=100).fit(lgc(np.exp(-tr.lam_against)).values.reshape(-1, 1), tr.y)
        return mm.predict_proba(lgc(np.exp(-te.lam_against)).values.reshape(-1, 1))[:, 1]

    def logit_t(tr, te):
        from sklearn.preprocessing import StandardScaler

        sc = StandardScaler().fit(fx_features(tr))
        mm = LogisticRegression(C=0.5, max_iter=500).fit(sc.transform(fx_features(tr)), tr.y)
        return mm.predict_proba(sc.transform(fx_features(te)))[:, 1]

    def league_mean(tr, te):
        return np.full(len(te), tr.y.mean())

    cm = {"current Poisson exp(-lambda)": lambda tr, te: np.exp(-te.lam_against.values), "shrink lambda toward its mean (fitted)": shrink, "Platt on the model probability": platt_t, "logistic on fixture features": logit_t, "league base rate only": league_mean}
    rows, ck = [], {}
    for name, fn in cm.items():
        R_ = rolling(CS.assign(p_start=CS.p), "y", "p", None, fn, first=6)
        ck[name] = R_
        y, p = R_.y.values, R_.pred.values
        mm = metrics(y, p, 5)
        lo, hi = boot_ci(y, p, R_.event.values, lambda yy, pp: float(np.mean((pp - yy) ** 2)), B=300)
        rows.append({"method": name, **{k: round(mm[k], 4) for k in ("n", "brier", "logloss", "ece", "auc")}, "brier_95%": f"[{lo:.4f}, {hi:.4f}]"})
    T5 = pd.DataFrame(rows)
    P(f"team clean-sheet challengers, rolling origin (GW6-16):\n" + T5.to_string(index=False))
    T5.to_csv(a.out / "phase5_cleansheet_challengers.csv", index=False)
    # which fixture ingredient carries information about clean sheets
    for col in ("is_home", "rest_days", "cs_last5", "ga_last5", "m14"):
        c = C[[col, "y"]].dropna()
        P(f"  clean-sheet rate by {col}: correlation with outcome {c[col].corr(c.y):+.3f} (model lambda_against correlation {np.corrcoef(-C.lam_against, C.y)[0, 1]:+.3f})")
    (a.out / "calibration_study_log.txt").write_text("\n".join(log))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
