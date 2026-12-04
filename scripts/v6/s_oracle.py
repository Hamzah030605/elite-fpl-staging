#!/usr/bin/env python3
"""Stage 6, Experiments S (value of perfect information) and R (policy benchmark). Pre-registered in docs/v4/EXPERIMENT_REGISTRY.md.

    .venv/bin/python scripts/v6/s_oracle.py build        # oracle forecast columns -> data/processed/v6/fc_oracle.parquet
    .venv/bin/python scripts/v6/s_oracle.py run [--workers 2] [--models ...]
    .venv/bin/python scripts/v6/s_oracle.py analyse

Oracle forecast = E[points | information set, ensemble forecast, position], least squares on lead-0 rows (in-sample diagnostic), applied to
all leads; the last oracle is the realised points. Paths: incumbent policy (H=3, decay 0.9, 15 s solves) from a common start squad.
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.evaluation.bootstrap import circular_block_bootstrap
from elitefpl.experiments.policy_sim import churn, initial_squad, simulate_config

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
V6 = config.PROCESSED_DIR / "v6"
PATHS = V6 / "s_paths"
DOCS = Path(config.PROJECT_ROOT, "docs", "v6", "stage6")
SEASONS = ("2024-25", "2025-26")
STARTS = (3, 14, 25)
OVR = {"objective": "decay", "decay_base": 0.9}
ORACLES = ["o_A", "o_M", "o_T", "o_MT", "o_MTP", "o_ALL"]
BASE_MODELS = ["ensemble", "structural", "ridge"]
# Experiment R: (forecast column, planning horizon); the S baseline is ("ensemble", 3)
R_SPECS = [("ensemble", 1), ("ensemble", 5), ("fixture_ppg", 3), ("shrunk_ppg", 3)]


def realised(season: str) -> pd.DataFrame:
    g = SeasonData(season).gw.copy()
    g["tgf"] = np.where(g["was_home"], g["team_h_score"], g["team_a_score"])
    g["tga"] = np.where(g["was_home"], g["team_a_score"], g["team_h_score"])
    r = g.groupby(["player_id", "event"]).agg(minutes=("minutes", "sum"), goals=("goals_scored", "sum"), assists=("assists", "sum"), tgf=("tgf", "sum"),
                                              tga=("tga", "sum"), pts=("total_points", "sum"), n=("fixture", "size")).reset_index()
    r["season"] = season
    return r.rename(columns={"event": "t"})


def classes(d: pd.DataFrame) -> pd.DataFrame:
    n = d["n"].clip(lower=1)
    d["A"] = (d["minutes"] > 0).astype(int)
    d["M"] = np.select([d["minutes"] <= 0, d["minutes"] / n < 60], [0, 1], 2)
    d["Tga"] = d["tga"].clip(upper=2).astype(int)
    d["Tgf"] = d["tgf"].clip(upper=3).astype(int)
    d["Pg"] = d["goals"].clip(upper=2).astype(int)
    d["Pa"] = d["assists"].clip(upper=1).astype(int)
    return d


def fit_map(df: pd.DataFrame, keys: list[str], fallback: list[list[str]], min_n: int = 60) -> dict:
    """Per (position, key) least squares y ~ a + b e; a thin cell falls back to a coarser key (first with enough rows)."""
    out: dict = {}
    for ks in [keys, *fallback]:
        for gk, g in df.groupby(["element_type", *ks]):
            if len(g) < min_n or (("ks", gk, tuple(ks)) in out):
                continue
            x, y = g["e"].to_numpy(), g["y"].to_numpy()
            b = np.cov(x, y, ddof=0)[0, 1] / max(np.var(x), 1e-9)
            out[(tuple(ks), gk)] = (float(y.mean() - b * x.mean()), float(b))
    return out


def apply_map(df: pd.DataFrame, keys: list[str], fallback: list[list[str]], m: dict) -> np.ndarray:
    res = np.full(len(df), np.nan)
    e = df["e"].to_numpy()
    for ks in [keys, *fallback]:
        gk = list(zip(df["element_type"], *[df[c] for c in ks], strict=True))
        for i, k in enumerate(gk):
            if np.isnan(res[i]) and (tuple(ks), k) in m:
                a, b = m[(tuple(ks), k)]
                res[i] = a + b * e[i]
    # last resort: the ensemble forecast itself
    return np.where(np.isnan(res), e, res)


def build() -> None:
    V6.mkdir(parents=True, exist_ok=True)
    fc = pd.read_parquet(FC)
    fc = fc[fc["season"].isin(SEASONS)].copy()
    real = pd.concat([classes(realised(s)) for s in SEASONS], ignore_index=True)
    d = fc.merge(real, on=["season", "player_id", "t"], how="left")
    miss = d["minutes"].isna()
    d.loc[miss, ["minutes", "goals", "assists", "tgf", "tga", "pts"]] = 0
    d.loc[miss, "n"] = d.loc[miss, "nfix"].clip(lower=1)
    d = classes(d)
    chk = (d["pts"] - d["actual"]).abs()
    print("rows", len(d), "unmatched realised", int(miss.sum()), "| max |pts - actual|", float(chk.max()), "| rows differing", int((chk > 1e-9).sum()), flush=True)
    d["e"] = d["ensemble"].fillna(d["structural"])
    d["y"] = d["actual"]
    train = d[(d["lead"] == 0) & d["e"].notna()]
    specs = {"o_A": (["A"], [[]]), "o_M": (["M"], [[]]), "o_T": (["Tga", "Tgf"], [["Tga"], []]),
             "o_MT": (["M", "Tga", "Tgf"], [["M", "Tga"], ["M"]]), "o_MTP": (["M", "Tga", "Tgf", "Pg", "Pa"], [["M", "Tga", "Tgf", "Pg"], ["M", "Tga", "Tgf"], ["M", "Tga"], ["M"]])}
    for name, (keys, fb) in specs.items():
        m = fit_map(train, keys, fb)
        d[name] = apply_map(d, keys, fb, m)
        # thin cells use a coarser fit, which loses their rare high-scoring rows: add the lead-0 mean residual of every (position, full key) cell, shrunk n/(n+10)
        cell = [d["element_type"], *[d[c] for c in keys]]
        res0 = (d["y"] - d[name]).where(d["lead"] == 0)
        n0 = d["lead"].eq(0).astype(float).groupby(cell).transform("sum")
        d[name] = d[name] + res0.groupby(cell).transform("mean").fillna(0.0) * n0 / (n0 + 10)
        r2 = 1 - ((d.loc[d.lead == 0, "y"] - d.loc[d.lead == 0, name]) ** 2).sum() / ((d.loc[d.lead == 0, "y"] - d.loc[d.lead == 0, "y"].mean()) ** 2).sum()
        print(f"{name}: cells {len(m)}, in-sample R2 at lead 0 = {r2:.3f}, mean {d[name].mean():.3f} vs actual {d['y'].mean():.3f}", flush=True)
    d["o_ALL"] = d["y"]
    # exploratory (defined after the first S results, labelled as such): partial information, f = (1 - lam) e + lam x oracle
    for name in ("o_M", "o_T", "o_MT"):
        for lam in (0.1, 0.25, 0.5):
            d[f"{name}_l{int(lam * 100)}"] = (1 - lam) * d["e"] + lam * d[name]
    e0 = d.loc[(d.lead == 0) & d.e.notna()]
    print("R2 of the ensemble itself (lead 0):", round(1 - ((e0.y - e0.e) ** 2).sum() / ((e0.y - e0.y.mean()) ** 2).sum(), 3))
    keep = [c for c in fc.columns] + ORACLES + [c for c in d.columns if "_l" in c and c.startswith("o_")]
    d[keep].to_parquet(V6 / "fc_oracle.parquet", index=False)


_C: dict = {}


def squad_for(season: str, start: int, fc: pd.DataFrame) -> list[int]:
    f = V6 / "s_squads.pkl"
    cache = pickle.loads(f.read_bytes()) if f.exists() else {}  # noqa: S301
    if (season, start) not in cache:
        cache[(season, start)] = initial_squad(season, fc[fc["season"] == season], "ensemble", start, secs=60)
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(pickle.dumps(cache))
        tmp.replace(f)
    return cache[(season, start)]


def path_job(args):
    season, start, model = args
    out = PATHS / f"{season}__{start}__{model}.json"
    if out.exists():
        return str(out), 0
    col, _, h = model.partition("@H")
    horizon = int(h) if h else 3
    if "fc" not in _C:
        fc = pd.read_parquet(V6 / "fc_oracle.parquet")
        s2 = pd.read_parquet(config.PROCESSED_DIR / "v2" / "forecasts_s2.parquet", columns=["season", "k", "t", "player_id", "fixture_ppg", "shrunk_ppg"])
        _C["fc"] = fc.merge(s2.drop_duplicates(["season", "k", "t", "player_id"]), on=["season", "k", "t", "player_id"], how="left")
        _C["sq"] = pickle.loads((V6 / "s_squads.pkl").read_bytes())  # noqa: S301
    t0 = time.time()
    r = simulate_config(season, _C["fc"], col, _C["sq"][(season, start)], start_gw=start, end_gw=38, horizon=horizon, overrides=OVR, secs=15 if horizon <= 3 else 25, gap=0.01, label=model)
    r["model"], r["start"] = model, start
    r["churn"] = churn(r)
    PATHS.mkdir(parents=True, exist_ok=True)
    r.assign(ins=r["ins"].map(list), outs=r["outs"].map(list)).to_json(out, orient="records")
    return str(out), round(time.time() - t0)


def run(args) -> None:
    fc = pd.read_parquet(V6 / "fc_oracle.parquet")
    for s in SEASONS:
        for st in STARTS:
            squad_for(s, st, fc)
    print("start squads ready", flush=True)
    if args.specs == "R":
        models = [f"{c}@H{h}" for c, h in R_SPECS]
    elif args.specs == "L":
        models = [f"{n}_l{x}" for n in ("o_M", "o_T", "o_MT") for x in (10, 25, 50)]
    else:
        models = args.models.split(",") if args.models else BASE_MODELS + ORACLES
    jobs = [(s, st, m) for m in models for s in SEASONS for st in STARTS]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for i, (p, sec) in enumerate(ex.map(path_job, jobs, chunksize=1), 1):
            print(f"{i}/{len(jobs)} {Path(p).name} {sec}s ({time.time() - t0:.0f}s elapsed)", flush=True)


def analyse(_args) -> None:
    rows = []
    for f in sorted(PATHS.glob("*.json")):
        d = pd.read_json(f)
        d["path"] = f.stem
        rows.append(d)
    df = pd.concat(rows, ignore_index=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    piv = df.pivot_table(index=["season", "start", "gw"], columns="model", values="points")
    res: dict = {"paths_per_model": df.groupby("model")["path"].nunique().to_dict()}
    per = df.groupby(["model", "season", "start"]).agg(points=("points", "sum"), hits=("hits", "sum"), transfers=("transfers", "sum"), gws=("gw", "size"), captain=("captain_pts", "sum"),
                                                       solve_s=("solve_s", "mean"), failures=("solve_failure", lambda s: int((s != "").sum()))).reset_index()
    per["ppg"] = per["points"] / per["gws"]
    res["per_path"] = per.to_dict(orient="records")
    summ = {}
    for m in sorted(df["model"].unique()):
        if m == "ensemble":
            continue
        d = (piv[m] - piv["ensemble"]).dropna()
        by_path = d.groupby(level=["season", "start"])
        # one pooled interval: paths are concatenated in a fixed order; block bootstrap keeps within-path dependence (block 4)
        vals = np.concatenate([g.to_numpy() for _, g in by_path])
        iv = circular_block_bootstrap(vals, block=4, n_boot=4000)
        per_path = {f"{k[0]}/{k[1]}": float(g.mean()) for k, g in by_path}
        summ[m] = {"mean_pts_per_gw_vs_ensemble": iv.mean, "ci95": [iv.lo, iv.hi], "n_gw_obs": iv.n, "per_path_mean": per_path,
                   "paths_positive": int(sum(v > 0 for v in per_path.values())), "paths": len(per_path)}
    res["paired_vs_ensemble"] = summ
    (DOCS / "s_oracle.json").write_text(json.dumps(res, indent=1, default=float))
    print(per.groupby("model")[["ppg", "points", "hits", "transfers", "captain", "solve_s", "failures"]].mean().round(2).to_string())
    print()
    for m, v in summ.items():
        print(f"{m:10s} {v['mean_pts_per_gw_vs_ensemble']:+7.2f} pts/GW  95% [{v['ci95'][0]:+6.2f}, {v['ci95'][1]:+6.2f}]  paths better {v['paths_positive']}/{v['paths']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "run", "analyse"])
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--models", default="")
    ap.add_argument("--specs", default="", help="R = the Experiment R policy ladder (horizons and simple forecasts)")
    a = ap.parse_args()
    {"build": lambda: build(), "run": lambda: run(a), "analyse": lambda: analyse(a)}[a.cmd]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
