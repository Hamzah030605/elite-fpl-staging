"""S3.8 (second part): objective loss of candidate-pool shortcuts across many states, not just the live one.

For each of the states on the historical policy paths (2024-25, 2025-26; every second one of the 22 sampled) solve a seven-week Wildcard rebuild (Wildcard in
the second week, undiscounted) and a single-week Free Hit rebuild over each pool; report the objective loss against the full pool and the time.
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for
from elitefpl.optimise.solver_adapter import run_solver

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
POOLS = {"full": {"ev_per_price_cutoff": 0, "keep_top_ev_percent": 100, "xmin_lb": -1}, "production_pruned": {}, "top45": {"topk_per_position": 45}, "top60": {"topk_per_position": 60}, "top80": {"topk_per_position": 80}}


def solve(args):
    season, k, state, problem, pool = args
    fc = pd.read_parquet(FC)
    fcs = fc[fc["season"] == season]
    sd = SeasonData(season)
    snap = sd.snapshot(k)
    el = snap.players.set_index("id")
    H = 7 if problem == "WC7" else 1
    proj = _projection_for(fcs, k, H, "ensemble", state.element_ids, el["price"])
    proj.players["element_type"] = el["element_type"].reindex(proj.players.index)
    gws = proj.gws
    if len(gws) < H:
        return None
    chip, g = ("wc", gws[min(1, len(gws) - 1)]) if problem == "WC7" else ("fh", gws[0])
    limits = {c: (1 if c == chip else 0) for c in ("bb", "wc", "fh", "tc")}
    ov = {"secs": 120, "gap": 0.005, "objective": "regular", **POOLS[pool], "chip_limits": limits, "forced_chip_gws": {c: ([g] if c == chip else []) for c in limits},
          "allowed_chip_gws": {c: ([g] if c == chip else []) for c in limits}, "weekly_hit_limit": None}
    t = time.time()
    try:
        res = run_solver(proj, state, snap.bootstrap, horizon=len(gws), label=f"{problem}{pool}", overrides=ov)
        return {"season": season, "k": k, "problem": problem, "pool": pool, "objective": float(res.objective), "seconds": round(time.time() - t, 2)}
    except Exception as err:  # noqa: BLE001
        return {"season": season, "k": k, "problem": problem, "pool": pool, "error": f"{type(err).__name__}: {err}"}


def main() -> int:
    t0 = time.time()
    states = pickle.loads((config.PROCESSED_DIR / "v2" / "s3_states.pkl").read_bytes())[::2]
    jobs = [(s, k, st, pr, pool) for s, k, st in states for pr in ("WC7", "FH") for pool in POOLS]
    with ProcessPoolExecutor(max_workers=4) as ex:
        rows = [r for r in ex.map(solve, jobs) if r]
    df = pd.DataFrame(rows)
    ok = df[df["error"].isna()] if "error" in df else df
    ok = ok.copy()
    best = ok.groupby(["season", "k", "problem"])["objective"].transform("max")
    ok["loss_pct"] = 100 * (best - ok["objective"]) / best.abs()
    summ = ok.groupby(["problem", "pool"]).agg(states=("loss_pct", "size"), mean_loss_pct=("loss_pct", "mean"), max_loss_pct=("loss_pct", "max"), states_over_0_1pct=("loss_pct", lambda x: int((x > 0.1).sum())),
                                              mean_seconds=("seconds", "mean"), max_seconds=("seconds", "max")).reset_index()
    p = Path(config.PROJECT_ROOT, "docs", "v2", "stage3")
    p.mkdir(exist_ok=True)
    (p / "s38_pool_loss.json").write_text(json.dumps({"summary": json.loads(summ.to_json(orient="records")), "errors": int(len(df) - len(ok)), "seconds": round(time.time() - t0)}, indent=2))
    print(summ.round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
