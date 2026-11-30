"""Experiment E, step 1: run the *production* Monte Carlo (structural, independent goals) on historical gameweeks.

For every forecast gameweek k (lead 0) the candidate set is the 40 best players by the control ensemble plus the 20 most-owned
players. Per player we keep the simulated mean/sd, quantiles, P(haul), P(blank), a randomised PIT value against the realised
points, and P(best) within the 20-most-owned pool. Output: data/processed/v2/expE_oldmc.parquet.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.experiments import common as C
from elitefpl.models.simulate import simulate_players
from elitefpl.models.xp import project

N = 20000
QS = [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]


def job(args):
    season, ks, cands = args
    sd = SeasonData(season)
    rng = np.random.default_rng(11)
    rows = []
    for k in ks:
        snap = sd.snapshot(k)
        pr = project(snap, gws=[k], as_of_event=k)
        ids = cands[k]
        sims = simulate_players(pr, ids, k, snap.bootstrap["game_config"]["scoring"], n=N, seed=7)
        act = sd.actual_points().set_index(["player_id", "event"])["points"]
        pool = cands[(k, "pool")]
        best_pool = sims[pool].to_numpy()
        mx = best_pool.max(axis=1, keepdims=True)
        tie = (best_pool == mx)
        pbest = (tie / tie.sum(axis=1, keepdims=True)).mean(axis=0)
        pbest = dict(zip(pool, pbest, strict=True))
        for pid in sims.columns:
            s = sims[pid].to_numpy()
            y = float(act.get((pid, k), 0.0))
            lo, hi = float((s < y).mean()), float((s <= y).mean())
            rows.append({"season": season, "k": k, "player_id": pid, "sim_mean": s.mean(), "sim_sd": s.std(), **{f"q{int(q * 100):02d}": float(np.quantile(s, q)) for q in QS},
                         "p_haul": float((s >= 10).mean()), "p_blank": float((s <= 2).mean()), "pit_lo": lo, "pit_hi": hi, "pit_u": lo + rng.random() * (hi - lo),
                         "p_best_pool": float(pbest.get(pid, np.nan)), "actual": y})
    return pd.DataFrame(rows)


def main() -> int:
    t0 = time.time()
    df = C.load()
    d = df[(df["lead"] == 0) & df["ensemble"].notna() & (df["nfix"] >= 1)]
    tasks = []
    for season, g in d.groupby("season"):
        cands, ks = {}, []
        for k, gg in g.groupby("k"):
            top = gg.nlargest(40, "ensemble")["player_id"].tolist()
            pool = gg.nlargest(20, "selected")["player_id"].tolist()
            cands[k] = list(dict.fromkeys(top + pool))
            cands[(k, "pool")] = pool
            ks.append(int(k))
        tasks.append((season, ks, cands))
    with ProcessPoolExecutor(max_workers=4) as ex:
        out = pd.concat(list(ex.map(job, tasks)), ignore_index=True)
    out.to_parquet(config.PROCESSED_DIR / "v2" / "expE_oldmc.parquet")
    print("rows", len(out), "seconds", round(time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
