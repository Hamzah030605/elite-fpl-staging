#!/usr/bin/env python3
"""Stage 10 remediation, phases 3-7 on three seasons of walk-forward history (2023-24, 2024-25, 2025-26; 190,685 forecasts, each made with data before its deadline).

Read-only: nothing here changes a forecast, a ledger or a model. Challengers are fitted only on data that precede the gameweek they predict (expanding window across seasons) and are scored
on the 2025-26 season, which no fit has seen. Nothing is chosen with GW17 of 2026-27.

    PYTHONPATH=src python scripts/v10/calibration_history.py --out <dir>
"""
from __future__ import annotations

import argparse
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path.home() / "elite-fpl-staging-2" / "data"
SEASONS = ["2023-24", "2024-25", "2025-26"]
TEST = "2025-26"
FIRST_TEST_GW = 8


def metrics(y, p, nb=10):
    from sklearn.metrics import roc_auc_score

    y, p = np.asarray(y, float), np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    q = pd.qcut(pd.Series(p).rank(method="first"), nb, labels=False)
    ece = float(sum(abs(y[q == b].mean() - p[q == b].mean()) * (q == b).mean() for b in range(nb) if (q == b).any()))
    return {"n": len(y), "brier": float(np.mean((p - y) ** 2)), "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), "ece": ece, "pred": float(p.mean()), "actual": float(y.mean()),
            "auc": float(roc_auc_score(y, p)) if 0 < y.mean() < 1 else float("nan")}


def rel(y, p, bins):
    d = pd.DataFrame({"y": y, "p": p})
    d["bin"] = pd.cut(d.p, list(bins), right=False)
    return d.groupby("bin", observed=True).agg(n=("y", "size"), predicted=("p", "mean"), actual=("y", "mean")).round(3)


def load():
    f = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
    f = f[(f.lead == 0) & (f.nfix == 1)].copy()
    rows = []
    for s in SEASONS:
        g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
        g["GW"] = g["GW"].astype(int)
        agg = g.groupby(["element", "GW"]).agg(minutes=("minutes", "sum"), starts=("starts", "sum"), cs=("clean_sheets", "sum"), n=("minutes", "size"), team=("team", "first"), home=("was_home", "first"),
                                               th=("team_h_score", "first"), ta=("team_a_score", "first"), pts=("total_points", "sum")).reset_index()
        agg["season"] = s
        rows.append(agg.rename(columns={"element": "player_id", "GW": "t"}))
    o = pd.concat(rows)
    d = f.merge(o, on=["season", "player_id", "t"], how="inner")
    d = d[d.n == 1]
    d["y_start"] = (d.starts > 0).astype(float)
    d["y_60"] = (d.minutes >= 60).astype(float)
    d["y_cs"] = (d.cs > 0).astype(float)
    d["conceded"] = np.where(d.home.astype(bool), d.ta, d.th)
    d["team_cs"] = (d.conceded == 0).astype(float)
    d["pos"] = d.element_type.map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"})
    return d


def forward(d, y, fit_predict, first=FIRST_TEST_GW):
    """Fit on everything strictly before (season, gameweek) in blocks of 3 gameweeks, predict the 2025-26 block."""
    d = d.sort_values(["season", "t"]).copy()
    d["ord"] = d.season.map({s: i * 100 for i, s in enumerate(SEASONS)}) + d.t
    out = []
    te_all = d[(d.season == TEST) & (d.t >= first)]
    for lo in range(first, 39, 3):
        te = te_all[(te_all.t >= lo) & (te_all.t < lo + 3)]
        if te.empty:
            continue
        tr = d[d.ord < (SEASONS.index(TEST) * 100 + lo)]
        out.append(te.assign(pred=fit_predict(tr, te)))
    return pd.concat(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    log = []
    P = lambda *s: (print(*s, flush=True), log.append(" ".join(str(x) for x in s)))  # noqa: E731
    d = load()
    P(f"joined forecasts and outcomes: {len(d)} single-fixture player-gameweeks, {d.season.nunique()} seasons, {d.player_id.nunique()} players")
    lg = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))  # noqa: E731

    # =================================================== PHASE 4: start probability on three seasons
    S = d[(d.c_p_start_fx > 0.05)].copy()
    S["p"] = S.c_p_start_fx.clip(0, 1)
    P(f"\n== START PROBABILITY: n={len(S)} player-gameweeks with model start probability > 0.05; {(S.c_p_start_fx > 0.95).mean():.1%} of rows above 0.95")
    P("reliability, all three seasons:\n" + rel(S.y_start, S.p, (0, .1, .3, .5, .7, .8, .9, .95, 1.0001)).to_string())
    reg = S[S.p >= 0.9]
    P(f"regular starters (p>=0.9): n={len(reg)}; predicted {reg.p.mean():.3f}, actual start {reg.y_start.mean():.3f}; model expected minutes {reg.c_xmins.mean():.1f}, actual {reg.minutes.mean():.1f}; actual 60+ {reg.y_60.mean():.3f} vs model p60 {reg.c_p60.mean():.3f}")
    t = reg.groupby("season").agg(n=("y_start", "size"), predicted=("p", "mean"), actual=("y_start", "mean")).round(3); P("regulars by season:\n" + t.to_string())
    t = reg.groupby("pos").agg(n=("y_start", "size"), predicted=("p", "mean"), actual=("y_start", "mean")).round(3); P("regulars by position:\n" + t.to_string())
    reg = reg.assign(pb=pd.cut(reg.price, [0, 4.5, 5.5, 7, 9, 20]))
    t = reg.groupby("pb", observed=True).agg(n=("y_start", "size"), predicted=("p", "mean"), actual=("y_start", "mean")).round(3); P("regulars by price:\n" + t.to_string())
    reg = reg.assign(missed=(reg.f_last3_min.fillna(90) < 30).astype(int))
    t = reg.groupby("missed").agg(n=("y_start", "size"), predicted=("p", "mean"), actual=("y_start", "mean")).round(3); P("regulars by recent minutes (missed = under 30 minutes in the last three matches):\n" + t.to_string())
    gw = reg.groupby(pd.cut(reg.t, [0, 8, 16, 24, 32, 38])).agg(n=("y_start", "size"), predicted=("p", "mean"), actual=("y_start", "mean")).round(3); P("regulars by point in the season:\n" + gw.to_string())

    feats = lambda x: np.column_stack([lg(x.c_p_start_fx), x.f_last5_min.fillna(60) / 90, x.f_last3_min.fillna(60) / 90, x.f_season_min.fillna(0) / (90 * x.f_n_matches.clip(lower=1)), x.f_prev_min.fillna(45) / 90,
                                       (x.f_last3_min.fillna(60) < 30) * 1.0, (x.element_type == 1) * 1.0, (x.element_type == 2) * 1.0, (x.element_type == 4) * 1.0, x.price / 10, x.selected.fillna(0).clip(upper=60) / 60])

    def sfit(kind):
        def fp(tr, te):
            tr = tr[tr.c_p_start_fx > 0.05]
            p0 = te.c_p_start_fx.clip(0, 1).values
            if kind == "current":
                return p0
            if kind == "minus10.5":
                return np.clip(p0 - 0.105, 0.01, 0.99)
            if kind == "isotonic":
                return IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds="clip").fit(tr.c_p_start_fx.clip(0, 1), tr.y_start).predict(p0)
            if kind == "platt":
                return LogisticRegression(C=100).fit(lg(tr.c_p_start_fx.clip(0, 1)).values.reshape(-1, 1), tr.y_start).predict_proba(lg(te.c_p_start_fx.clip(0, 1)).values.reshape(-1, 1))[:, 1]
            sc = StandardScaler().fit(feats(tr))
            if kind == "logistic":
                return LogisticRegression(C=1.0, max_iter=400).fit(sc.transform(feats(tr)), tr.y_start).predict_proba(sc.transform(feats(te)))[:, 1]
            return HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=200, l2_regularization=1.0).fit(feats(tr), tr.y_start).predict_proba(feats(te))[:, 1]
        return fp

    rows, keep = [], {}
    for k, name in (("current", "current model"), ("minus10.5", "subtract 10.5pp from everyone"), ("isotonic", "isotonic on model p"), ("platt", "Platt (logistic on logit p)"), ("logistic", "logistic + as-of features"), ("gbm", "gradient boosting + as-of features")):
        R = forward(S, "y_start", sfit(k))
        keep[k] = R
        m = metrics(R.y_start, R.pred)
        rg = R[R.c_p_start_fx >= 0.9]
        rows.append({"method": name, **{x: round(m[x], 4) for x in ("n", "brier", "logloss", "ece", "auc")}, "regulars_pred": round(rg.pred.mean(), 3), "regulars_actual": round(rg.y_start.mean(), 3)})
    T = pd.DataFrame(rows)
    P(f"\nforward out-of-sample, {TEST} GW{FIRST_TEST_GW}-38 (fitted only on earlier data):\n" + T.to_string(index=False))
    base = keep["current"]
    for k in ("isotonic", "platt", "logistic", "gbm"):
        diff = (keep[k].pred.values - base.y_start.values) ** 2 - (base.pred.values - base.y_start.values) ** 2
        byg = pd.Series(diff).groupby(base.t.values).mean()
        P(f"  paired Brier vs current, {k}: {diff.mean():+.5f}; better in {int((byg < 0).sum())} of {len(byg)} gameweeks")
    T.to_csv(a.out / "history_start_probability.csv", index=False)
    P("calibrated (logistic+features) reliability by band, forward:\n" + pd.concat({"current": rel(base.y_start, base.pred, (0, .1, .3, .5, .7, .8, .9, .95, 1.0001)), "logistic+features": rel(keep["logistic"].y_start, keep["logistic"].pred, (0, .1, .3, .5, .7, .8, .9, .95, 1.0001))}, axis=1).to_string())
    # does the calibration change expected points, rankings, captaincy, autosubs?
    cal = keep["logistic"].pred.values / base.c_p_start_fx.clip(0.01, 1).values
    P(f"effect on expected points: calibrated/model start probability: all {np.mean(cal):.3f}, regulars {np.mean(cal[base.c_p_start_fx.values >= .9]):.3f}; bench-type players (0.3-0.7) {np.mean(cal[(base.c_p_start_fx.values >= .3) & (base.c_p_start_fx.values < .7)]):.3f}")
    prem = keep["logistic"][(keep["logistic"].price >= 10)]
    P(f"captain candidates (price >= 10m, n={len(prem)}): model start prob {prem.c_p_start_fx.mean():.3f}, calibrated {prem.pred.mean():.3f}, actual {prem.y_start.mean():.3f}")
    bench = keep["logistic"][(keep["logistic"].c_p_start_fx >= .3) & (keep["logistic"].c_p_start_fx < .7)]
    P(f"autosub-relevant players (model start prob 0.3-0.7, n={len(bench)}): model {bench.c_p_start_fx.mean():.3f}, calibrated {bench.pred.mean():.3f}, actual {bench.y_start.mean():.3f}")

    # =================================================== PHASE 5: clean sheets on three seasons
    C = d.copy()
    C["lam"] = C.c_lam_against.clip(lower=0.05)
    team = C.groupby(["season", "t", "team"]).agg(lam=("lam", "first"), lamf=("c_lam_for", "first"), y=("team_cs", "first"), home=("home", "first")).reset_index().dropna()
    team["p"] = np.exp(-team.lam)
    mt = metrics(team.y, team.p, 5)
    P(f"\n== CLEAN SHEETS, team level: {len(team)} team-matches over three seasons: realised rate {mt['actual']:.3f}, model mean {mt['pred']:.3f}; Brier {mt['brier']:.4f}, AUC {mt['auc']:.3f}")
    P("reliability:\n" + rel(team.y, team.p, (0, .1, .15, .2, .25, .3, .35, .4, .5, 1.0001)).to_string())
    fit = LogisticRegression(C=1e6).fit(lg(team.p).values.reshape(-1, 1), team.y)
    P(f"calibration slope on the logit scale {fit.coef_[0][0]:.3f} (1 = calibrated); AUC of the model probability {mt['auc']:.3f}; by season AUC: " + ", ".join(f"{s} {metrics(g.y, g.p, 5)['auc']:.3f}" for s, g in team.groupby('season')))
    P("by home/away: " + "; ".join(f"{'home' if h else 'away'} predicted {g.p.mean():.3f} actual {g.y.mean():.3f}" for h, g in team.groupby(team.home.astype(bool))))
    G = C[(C.element_type.isin([1, 2])) & (C.c_xmins >= 30)].copy()
    G["pp"] = (G.c_p60 * G.c_p_cs).clip(0, 1)
    P(f"player level (GK/DEF, expected minutes >= 30, n={len(G)}): model p60 x p_cs predicted {G.pp.mean():.3f}, realised clean sheets {G.y_cs.mean():.3f}; AUC {metrics(G.y_cs, G.pp)['auc']:.3f}")
    P("player-level reliability:\n" + rel(G.y_cs, G.pp, (0, .1, .15, .2, .25, .3, .35, .4, .5, 1.0001)).to_string())
    lp = LogisticRegression(C=1e6).fit(lg(G.pp).values.reshape(-1, 1), G.y_cs)
    P(f"player-level calibration slope {lp.coef_[0][0]:.3f}")

    def tfit(kind):
        def fp(tr, te):
            base_p = np.exp(-te.lam.values)
            if kind == "current":
                return base_p
            if kind == "base rate":
                return np.full(len(te), tr.y.mean())
            if kind == "platt":
                return LogisticRegression(C=100).fit(np.asarray(lg(np.exp(-tr.lam))).reshape(-1, 1), tr.y).predict_proba(np.asarray(lg(base_p)).reshape(-1, 1))[:, 1]
            if kind == "shrink":
                mean = np.log(tr.lam).mean()
                best = min(np.linspace(0.1, 1.5, 29), key=lambda w: -np.mean(tr.y * np.log(np.exp(-np.exp(mean + w * (np.log(tr.lam) - mean)))) + (1 - tr.y) * np.log(1 - np.exp(-np.exp(mean + w * (np.log(tr.lam) - mean))))))
                return np.exp(-np.exp(mean + best * (np.log(te.lam) - mean)))
            X = lambda x: np.column_stack([np.log(x.lam), np.log(x.lamf.clip(lower=0.05)), x.home.astype(float)])
            sc = StandardScaler().fit(X(tr))
            return LogisticRegression(C=1.0).fit(sc.transform(X(tr)), tr.y).predict_proba(sc.transform(X(te)))[:, 1]
        return fp

    team["tt"] = team.t
    rows, tk = [], {}
    for k, name in (("current", "current Poisson exp(-lambda)"), ("base rate", "league base rate only"), ("platt", "Platt on the model probability"), ("shrink", "shrink lambda toward its mean (fitted)"), ("feat", "logistic on lambda, opponent attack, home")):
        R = forward(team.assign(season=team.season), "y", tfit(k))
        tk[k] = R
        m = metrics(R.y, R.pred, 5)
        rows.append({"method": name, **{x: round(m[x], 4) for x in ("n", "brier", "logloss", "ece", "auc")}})
    T5 = pd.DataFrame(rows)
    P(f"\nteam clean-sheet challengers, forward on {TEST}:\n" + T5.to_string(index=False))
    for k in ("platt", "shrink", "feat", "base rate"):
        diff = (tk[k].pred.values - tk["current"].y.values) ** 2 - (tk["current"].pred.values - tk["current"].y.values) ** 2
        byg = pd.Series(diff).groupby(tk["current"].t.values).mean()
        P(f"  paired Brier vs current, {k}: {diff.mean():+.5f}; better in {int((byg < 0).sum())} of {len(byg)} gameweek blocks")
    T5.to_csv(a.out / "history_cleansheet_challengers.csv", index=False)

    # =================================================== PHASE 6: engines, ensemble weights, ranking, near-ties
    F = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
    F = F[(F.lead == 0) & F.structural.notna() & F.ridge.notna()].copy()
    P(f"\n== ENGINES on three seasons (lead 0), rows with both structural and ridge: {len(F)}")
    F["pos"] = F.element_type.map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"})
    models = [m for m in ("structural", "ridge", "ensemble", "ridge_plus", "hybrid", "ensemble_plus", "ensemble_mkt", "ppg") if m in F.columns]
    F["ppg"] = F.ppg
    from scipy.stats import spearmanr

    def table(x, title):
        r = []
        for m in models:
            e = x.actual - x[m]
            r.append({"model": m, "n": int(e.notna().sum()), "bias": round(e.mean(), 3), "MAE": round(e.abs().mean(), 4), "RMSE": round(np.sqrt((e ** 2).mean()), 4), "spearman": round(spearmanr(x[m], x.actual, nan_policy="omit").correlation, 4)})
        P(title + "\n" + pd.DataFrame(r).to_string(index=False))
    table(F[F.season == TEST], f"{TEST} (out-of-sample season):")
    table(F, "all three seasons:")
    for pos in ("GK", "DEF", "MID", "FWD"):
        x = F[(F.season == TEST) & (F.pos == pos)]
        P(f"  {pos}: " + ", ".join(f"{m} RMSE {np.sqrt(((x.actual - x[m]) ** 2).mean()):.3f}" for m in ("structural", "ridge", "ensemble", "ridge_plus", "ppg") if m in x.columns))
    # ensemble weights: fitted only on earlier data, scored on the test season, by position
    P("\nhistorically validated blend weight w (forecast = w x structural + (1-w) x ridge), fitted on seasons before the test season only (all positions, then by position):")
    tr, te = F[F.season != TEST], F[F.season == TEST]
    grid = np.linspace(0, 1, 21)
    mse = lambda x, w: np.mean((x.actual - (w * x.structural + (1 - w) * x.ridge)) ** 2)  # noqa: E731
    wb = min(grid, key=lambda w: mse(tr, w))
    P(f"  all positions: best w on training seasons {wb:.2f}; test RMSE at w={wb:.2f}: {np.sqrt(mse(te, wb)):.4f}; at 0.50 (control): {np.sqrt(mse(te, .5)):.4f}; structural only {np.sqrt(mse(te, 1)):.4f}; ridge only {np.sqrt(mse(te, 0)):.4f}")
    for pos in ("GK", "DEF", "MID", "FWD"):
        a_, b_ = tr[tr.pos == pos], te[te.pos == pos]
        w = min(grid, key=lambda w: mse(a_, w))
        P(f"  {pos}: best w {w:.2f}; test RMSE {np.sqrt(mse(b_, w)):.4f} vs 0.50 {np.sqrt(mse(b_, .5)):.4f} (n={len(b_)})")
    # calibrated structural: linear then isotonic, forward in time
    def calfit(tr_, te_):
        return IsotonicRegression(out_of_bounds="clip").fit(tr_.structural, tr_.actual).predict(te_.structural)
    Fk = F.assign(y=F.actual, t=F.t, season=F.season)
    Rk = forward(Fk, "y", calfit)
    P(f"  calibrated structural (isotonic, forward): RMSE {np.sqrt(((Rk.actual - Rk.pred) ** 2).mean()):.4f} vs structural {np.sqrt(((Rk.actual - Rk.structural) ** 2).mean()):.4f} vs control-type ensemble {np.sqrt(((Rk.actual - Rk.ensemble) ** 2).mean()):.4f}")
    # pairwise ranking accuracy, same position, same gameweek, as a function of the forecast gap: the empirical meaning of a near-tie
    P("\npairwise ranking accuracy on the test season (same position and gameweek, both expected to play >=45 minutes): how often does the higher forecast score MORE?")
    X = F[(F.season == TEST) & (F.c_xmins >= 45) & F.ensemble.notna()]
    rng = np.random.default_rng(3)
    recs = []
    for (t_, pos), g in X.groupby(["t", "pos"]):
        if len(g) < 4:
            continue
        v, y = g.ensemble.values, g.actual.values
        idx = rng.choice(len(g), (min(400, len(g) * 4), 2))
        idx = idx[idx[:, 0] != idx[:, 1]]
        gap = np.abs(v[idx[:, 0]] - v[idx[:, 1]])
        win = np.where(v[idx[:, 0]] > v[idx[:, 1]], y[idx[:, 0]] - y[idx[:, 1]], y[idx[:, 1]] - y[idx[:, 0]])
        recs.append(pd.DataFrame({"gap": gap, "win": (win > 0) + 0.5 * (win == 0), "pos": pos}))
    Rp = pd.concat(recs)
    Rp["bin"] = pd.cut(Rp.gap, [0, .25, .5, 1.0, 1.5, 2.5, 20])
    pr = Rp.groupby("bin", observed=True).agg(n=("win", "size"), higher_forecast_wins=("win", "mean")).round(3)
    pr["se"] = (np.sqrt(pr.higher_forecast_wins * (1 - pr.higher_forecast_wins) / pr.n)).round(3)
    P(pr.to_string())
    P("by position, gap < 0.5: " + "; ".join(f"{p}: {g[g.gap < .5].win.mean():.3f} (n={int((g.gap < .5).sum())})" for p, g in Rp.groupby("pos")))
    pr.to_csv(a.out / "history_pairwise_by_gap.csv")
    (a.out / "calibration_history_log.txt").write_text("\n".join(log))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
