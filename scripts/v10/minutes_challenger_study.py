#!/usr/bin/env python3
"""Part C: verify the minutes challenger M1 before it is registered, and test whether better start probabilities make better FPL decisions.

Evaluation design (fixed before any result): lead-0 walk-forward forecasts of three seasons joined to realised starts. M1 is fitted ONLY on rows before each block of 3 gameweeks of 2025-26 (expanding window across
seasons, GW8-GW38 of 2025-26 held out block by block) and scored on that block. No 2026-27 data are used. All features are columns that exist in the forecast frame, i.e. were known before the deadline.
Reports Brier, log loss, ECE, AUC; calibration by club-type, position, role, congestion, promoted clubs and newly transferred players; then decision-level paired tests (XI, captain, autosub, Bench Boost).
    PYTHONPATH=src python scripts/v10/minutes_challenger_study.py --out <dir> [--freeze]
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl.models import minutes_challenger as M1

warnings.filterwarnings("ignore")
ROOT = Path.home() / "elite-fpl-staging-2/data"
SEASONS = ["2023-24", "2024-25", "2025-26"]
TEST = "2025-26"
FIRST = 8


def metrics(y, p, nb=10):
    from sklearn.metrics import roc_auc_score

    y, p = np.asarray(y, float), np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    q = pd.qcut(pd.Series(p).rank(method="first"), nb, labels=False)
    ece = float(sum(abs(y[q == b].mean() - p[q == b].mean()) * (q == b).mean() for b in range(nb) if (q == b).any()))
    return {"n": len(y), "brier": float(np.mean((p - y) ** 2)), "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), "ece": ece, "pred": float(p.mean()), "actual": float(y.mean()), "auc": float(roc_auc_score(y, p))}


def load():
    f = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
    f = f[(f.lead == 0)].copy()
    rows = []
    for s in SEASONS:
        g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
        g["GW"] = g["GW"].astype(int)
        a = g.groupby(["element", "GW"]).agg(minutes=("minutes", "sum"), starts=("starts", "sum"), pts=("total_points", "sum"), n=("minutes", "size"), team=("team", "first"), kick=("kickoff_time", "min")).reset_index()
        a["season"] = s
        rows.append(a.rename(columns={"element": "player_id", "GW": "t"}))
    d = f.merge(pd.concat(rows), on=["season", "player_id", "t"], how="inner")
    d = d[(d.n == 1) & (d.nfix == 1)].copy()
    d["p_start"] = d.c_p_start_fx.clip(0, 1)
    d["y"] = (d.starts > 0).astype(float)
    d["pos"] = d.element_type.map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"})
    d["kick"] = pd.to_datetime(d.kick, utc=True, errors="coerce")
    return d[d.p_start > 0.05].reset_index(drop=True)


def forward(d):
    d = d.copy()
    d["ord"] = d.season.map({s: i * 100 for i, s in enumerate(SEASONS)}) + d.t
    out = []
    te_all = d[(d.season == TEST) & (d.t >= FIRST)]
    for lo in range(FIRST, 39, 3):
        te = te_all[(te_all.t >= lo) & (te_all.t < lo + 3)]
        if te.empty:
            continue
        tr = d[d.ord < (SEASONS.index(TEST) * 100 + lo)]
        assert tr.ord.max() < te.assign(o=te.season.map({s: i * 100 for i, s in enumerate(SEASONS)}) + te.t).o.min()  # strict separation in time
        out.append(te.assign(m1=M1.predict(M1.fit(tr, tr.y.values), te), block=lo, train_n=len(tr), train_end=int(tr.ord.max())))
    return pd.concat(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", type=Path, required=True); ap.add_argument("--freeze", action="store_true"); a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    log = []
    P = lambda *s: (print(*s, flush=True), log.append(" ".join(str(x) for x in s)))  # noqa: E731
    d = load()
    P(f"sample: {len(d)} single-fixture player-gameweeks with model start probability > 0.05; seasons {d.groupby('season').size().to_dict()}")
    R = forward(d)
    P(f"evaluation: {TEST} GW{FIRST}-38 in {R.block.nunique()} blocks of 3 gameweeks; n={len(R)}; training rows before each block {R.groupby('block').train_n.first().min()}..{R.groupby('block').train_n.first().max()}; "
      f"every block's training data end before its first gameweek (asserted)")
    m0, m1 = metrics(R.y, R.p_start), metrics(R.y, R.m1)
    P("current model:", {k: round(v, 4) for k, v in m0.items()}); P("M1 challenger:", {k: round(v, 4) for k, v in m1.items()})
    diff = (R.m1 - R.y) ** 2 - (R.p_start - R.y) ** 2
    byb = diff.groupby(R.block.values).mean(); byt = diff.groupby(R.t.values).mean()
    rng = np.random.default_rng(1)
    bs = [diff.groupby(R.t.values).mean().sample(len(byt), replace=True, random_state=int(i)).mean() for i in range(500)]
    P(f"paired Brier difference (M1 - current): {diff.mean():+.5f}, 95% interval over gameweeks [{np.percentile(bs, 2.5):+.5f}, {np.percentile(bs, 97.5):+.5f}]; better in {int((byt < 0).sum())} of {len(byt)} gameweeks")
    ll = lambda y, p: -(y * np.log(np.clip(p, 1e-4, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-4, 1)))  # noqa: E731
    dl = pd.Series(ll(R.y, R.m1) - ll(R.y, R.p_start)); P(f"paired log-loss difference {dl.mean():+.4f}; better in {int((dl.groupby(R.t.values).mean() < 0).sum())} of {len(byt)} gameweeks")
    # slices
    def slice_table(col, title, bins=None):
        x = R.assign(g=pd.cut(R[col], bins) if bins is not None else R[col])
        t = x.groupby("g", observed=True).apply(lambda g: pd.Series({"n": len(g), "actual": g.y.mean(), "model": g.p_start.mean(), "M1": g.m1.mean(), "brier_model": ((g.p_start - g.y) ** 2).mean(), "brier_M1": ((g.m1 - g.y) ** 2).mean()}))
        P(f"\n{title}\n" + t.round(3).to_string())
    slice_table("pos", "BY POSITION")
    R["role"] = np.where(R.p_start >= 0.9, "regular (model p>=0.9)", np.where(R.p_start >= 0.5, "rotation (0.5-0.9)", "fringe (<0.5)")); slice_table("role", "BY ROLE")
    R["price_band"] = pd.cut(R.price, [0, 4.5, 5.5, 7, 9, 20]); slice_table("price_band", "BY PRICE")
    R["rest"] = R.groupby("player_id").kick.diff().dt.total_seconds() / 86400
    R["congested"] = np.where(R.rest.isna(), "unknown", np.where(R.rest <= 4.5, "short rest (<=4.5 days: congestion)", "normal rest")); slice_table("congested", "FIXTURE CONGESTION (days since the player's previous gameweek match)")
    R["tenure"] = np.where(R.f_n_matches < 6, "new to the data (<6 matches: promoted club or new signing)", "established"); slice_table("tenure", "NEWLY TRANSFERRED / PROMOTED PROXY (fewer than six matches in this season's data)")
    club = R.groupby("team").apply(lambda g: pd.Series({"n": len(g), "gap_model": g.y.mean() - g.p_start.mean(), "gap_M1": g.y.mean() - g.m1.mean()})); club = club[club.n >= 60]
    P(f"\nBY CLUB (n>=60 rows, {len(club)} clubs): mean |actual - predicted| model {club.gap_model.abs().mean():.3f}, M1 {club.gap_M1.abs().mean():.3f}; clubs where M1 is closer: {int((club.gap_M1.abs() < club.gap_model.abs()).sum())} of {len(club)}")
    # ---- decision level, paired: random plausible squads per gameweek, XI and captain from xP with and without the challenger's minutes
    P("\nDECISIONS (random plausible squads, forecast xP scaled by challenger/model start probability for minutes-driven value):")
    F = R.assign(ratio=(R.m1 / R.p_start.clip(0.05, 1)).clip(0.3, 1.6)); F["xp"] = F.ensemble.fillna(F.structural).fillna(0); F["xp_m1"] = F.xp * F.ratio
    FORMS = [(dd, m, f) for dd in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if dd + m + f == 10]
    def choose(pos, v):
        by = {k: sorted([i for i in range(15) if pos[i] == k], key=lambda i: -v[i]) for k in (1, 2, 3, 4)}
        best = None
        for dd, m, f in FORMS:
            xi = by[1][:1] + by[2][:dd] + by[3][:m] + by[4][:f]; val = sum(v[i] for i in xi) + max(v[i] for i in xi if pos[i] != 1)
            if best is None or val > best[0]: best = (val, xi)
        return best[1]
    def realised(pos, pts, mins, xi, v):
        bench = [i for i in range(15) if i not in xi]; xi = list(xi); cap = max((i for i in xi if pos[i] != 1), key=lambda i: v[i]); capv = pts[cap]
        for s_ in list(xi):
            if mins[s_] > 0: continue
            for b in sorted(bench, key=lambda i: (pos[i] != 1, -v[i])):
                if mins[b] <= 0 or (pos[s_] == 1) != (pos[b] == 1): continue
                cand = [x for x in xi if x != s_] + [b]; c = {k: sum(pos[x] == k for x in cand) for k in (1, 2, 3, 4)}
                if c[1] == 1 and c[2] >= 3 and c[3] >= 2 and c[4] >= 1: xi.remove(s_); xi.append(b); bench.remove(b); break
        return sum(pts[x] for x in xi) + (capv if cap in xi else 0), cap
    recs = []
    for (t_), w in F.groupby("t"):
        w = w.set_index("player_id")
        pool = {k: w[(w.element_type == k) & (w.price >= 4.0) & (w.minutes.notna())].sort_values("xp", ascending=False) for k in (1, 2, 3, 4)}
        pool = {k: v.iloc[: int(len(v) * 0.6)] for k, v in pool.items()}
        if any(len(v) < 6 for v in pool.values()): continue
        for q in range(200):
            for _ in range(100):
                ids = [*rng.choice(pool[1].index, 2, replace=False), *rng.choice(pool[2].index, 5, replace=False), *rng.choice(pool[3].index, 5, replace=False), *rng.choice(pool[4].index, 3, replace=False)]
                if w.loc[ids, "price"].sum() <= 100: break
            else: continue
            sub = w.loc[ids]; pos, pts, mins = sub.element_type.tolist(), sub.pts.tolist(), sub.minutes.tolist()
            v0, v1 = sub.xp.tolist(), sub.xp_m1.tolist()
            xi0, xi1 = choose(pos, v0), choose(pos, v1)
            r0, c0 = realised(pos, pts, mins, xi0, v0); r1, c1 = realised(pos, pts, mins, xi1, v1)
            bench0 = [i for i in range(15) if i not in xi0]; bench1 = [i for i in range(15) if i not in xi1]
            # autosub estimate: predicted chance that at least one of the XI does not start vs actual share
            p_miss0 = 1 - np.prod([min(1, sub.p_start.iloc[i]) for i in xi0]); p_miss1 = 1 - np.prod([min(1, sub.m1.iloc[i]) for i in xi0]); act_miss = float(any(sub.y.iloc[i] == 0 for i in xi0))
            # Bench Boost value: forecast bench total (xP) vs realised bench points
            bb0, bb1 = sum(v0[i] for i in bench0), sum(v1[i] for i in bench0)
            recs.append({"t": t_, "r0": r0, "r1": r1, "same_xi": set(xi0) == set(xi1), "same_cap": c0 == c1, "p_miss0": p_miss0, "p_miss1": p_miss1, "act_miss": act_miss, "bb_f0": bb0, "bb_f1": bb1, "bb_act": sum(pts[i] for i in bench0)})
    D = pd.DataFrame(recs)
    byg = (D.r1 - D.r0).groupby(D.t).mean(); bs = [byg.sample(len(byg), replace=True, random_state=int(i)).mean() for i in range(500)]
    P(f"{len(D)} squad-weeks; XI differs in {1 - D.same_xi.mean():.1%} and captain in {1 - D.same_cap.mean():.1%} of squads")
    P(f"realised XI+captain points: existing minutes {D.r0.mean():.3f}, challenger minutes {D.r1.mean():.3f}; paired difference {(D.r1 - D.r0).mean():+.4f}, 95% interval over gameweeks [{np.percentile(bs, 2.5):+.4f}, {np.percentile(bs, 97.5):+.4f}] (n gameweeks={len(byg)})")
    ch = D[~D.same_xi]
    P(f"squads where the XI changes (n={len(ch)}): paired difference {(ch.r1 - ch.r0).mean():+.3f}")
    P(f"autosub risk (chance at least one XI player does not start): model {D.p_miss0.mean():.3f}, challenger {D.p_miss1.mean():.3f}, actual {D.act_miss.mean():.3f}; Brier model {((D.p_miss0 - D.act_miss) ** 2).mean():.4f} vs challenger {((D.p_miss1 - D.act_miss) ** 2).mean():.4f}")
    cor = lambda a_, b_: float(np.corrcoef(a_, b_)[0, 1])  # noqa: E731
    P(f"Bench Boost: forecast bench total vs realised bench points: correlation model {cor(D.bb_f0, D.bb_act):.3f}, challenger {cor(D.bb_f1, D.bb_act):.3f}; mean forecast {D.bb_f0.mean():.2f} -> {D.bb_f1.mean():.2f} vs actual {D.bb_act.mean():.2f}")
    (a.out / "minutes_challenger_study.txt").write_text("\n".join(log))
    if a.freeze:  # final model: trained on ALL three seasons, frozen once
        from sklearn.metrics import roc_auc_score  # noqa: F401
        pipe = M1.fit(d, d.y.values)
        path = M1.freeze(pipe, {"trained_on": "2023-24, 2024-25, 2025-26 walk-forward backtest forecasts (lead 0) joined to realised starts", "n_rows": int(len(d)), "trained_through": "2025-26 GW38", "created": pd.Timestamp.utcnow().isoformat(),
                                "status": "SHADOW ONLY: never changes a forecast; promotion needs the pre-registered criteria in docs/v10/MINUTES_CHALLENGER_PREREGISTRATION.md",
                                "forward_validation": {"brier_current": m0["brier"], "brier_M1": m1["brier"], "logloss_current": m0["logloss"], "logloss_M1": m1["logloss"], "auc_current": m0["auc"], "auc_M1": m1["auc"], "n": m1["n"]}}, ROOT / "processed/models")
        P("frozen:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
