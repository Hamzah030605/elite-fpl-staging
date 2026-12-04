"""Experiment L: optimisation regret on identical forecasts (noise-free), plus realised check.

For each decision state s (squad, bank, free transfers; every third gameweek of the default policy's path, three seasons) and horizon H in {3, 5}:
  A  incumbent plan (decay 0.9, heuristic free-transfer / bank / transfer terms, last-two-weeks rule)  -> first move m_inc
  B  pure expected-points plan (undiscounted, exact -4 hits, no heuristic terms)                        -> value V*(s), first move m_pure
  C  pure objective with the first move forced to m_inc                                                  -> value V(m_inc)
regret_heuristic(s, H) = V* - V(m_inc) >= 0 (up to the solver bound gap): the expected points, over the same H weeks and on the same forecasts, that the incumbent's objective gives up in its first move.
Bound gaps are recorded; a regret below the larger of the pure solve's bound gap and 0.5 points is a tie. Realised check: points actually scored in the next gameweek by the first week of plans A and B (underpowered).

    .venv/bin/python scripts/v5/l_regret.py states      # decision states of the three seasons (cached)
    .venv/bin/python scripts/v5/l_regret.py run [--workers 2]
    .venv/bin/python scripts/v5/l_regret.py analyse
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for, realised_points
from elitefpl.evaluation.bootstrap import cluster_bootstrap
from elitefpl.experiments import policy_sim as PS
from elitefpl.optimise.solver_adapter import run_solver

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
STATES = config.PROCESSED_DIR / "v5" / "l_states.pkl"
OUT = Path(config.PROJECT_ROOT, "docs", "v5", "stage5")
SEASONS = ["2023-24", "2024-25", "2025-26"]
KS = list(range(6, 34, 3))
HS = (3, 5)
PURE = {"objective": "regular", "ft_value": 0.0, "ft_value_list": {}, "ft_use_penalty": 0.0, "itb_value": 0.0, "no_transfer_last_gws": 0, "weekly_hit_limit": 1, "threads": 2}
INC = {"threads": 2}


def build_states() -> dict:
    if STATES.exists():
        return pickle.loads(STATES.read_bytes())  # noqa: S301 - own cache
    fc = pd.read_parquet(FC)
    out = {}
    for s in SEASONS:
        fcs = fc[fc["season"] == s]
        squad0 = PS.initial_squad(s, fcs, "ensemble", 3)
        log: list = []
        PS.simulate_config(s, fc, "ensemble", squad0, 3, 33, 3, {}, secs=10, label="path", state_log=log)
        for e in log:
            if e["k"] in KS:
                out[(s, e["k"])] = e["state"]
        print(s, "states", sum(1 for k in out if k[0] == s), flush=True)
    STATES.parent.mkdir(parents=True, exist_ok=True)
    STATES.write_bytes(pickle.dumps(out))
    return out


_C: dict = {}


def job(args):
    season, k, H = args
    if "fc" not in _C:
        _C["fc"] = pd.read_parquet(FC)
        _C["states"] = pickle.loads(STATES.read_bytes())  # noqa: S301
    state = _C["states"][(season, k)]
    sd = _C.setdefault(season, SeasonData(season))
    snap = sd.snapshot(k)
    el = snap.players.set_index("id")
    fcs = _C["fc"][_C["fc"]["season"] == season]
    proj = _projection_for(fcs, k, H, "ensemble", state.element_ids, el["price"])
    proj.players["element_type"] = el["element_type"].reindex(proj.players.index)
    boot = snap.bootstrap
    base = {"secs": 25, "gap": 0.001}

    def move(plan):
        g = plan.first
        return sorted(g.transfers_out), sorted(g.transfers_in)

    t0 = time.time()
    a = run_solver(proj, state, boot, horizon=len(proj.gws), label="inc", overrides={**base, **INC, "weekly_hit_limit": 1})
    b = run_solver(proj, state, boot, horizon=len(proj.gws), label="pure", overrides={**base, **PURE})
    m_inc, m_pure = move(a), move(b)
    booked = [{"gw": proj.gws[0], "transfer_out": o, "transfer_in": i} for o, i in zip(*m_inc, strict=False)]
    c = run_solver(proj, state, boot, horizon=len(proj.gws), label="pure_forced", overrides={**base, **PURE, "only_booked_transfers": True, "booked_transfers": booked})
    act = sd.actual_points()
    act = act[act["event"] == k].set_index("player_id")
    pts, mins = act["points"].to_dict(), act["minutes"].to_dict()
    et = el["element_type"].to_dict()

    def real(plan):
        g = plan.first
        return realised_points(g.lineup, g.bench, g.captain, g.vice_captain, et, pts, mins) - 4 * g.hits

    return {"season": season, "k": k, "H": H, "V_pure": float(b.objective), "V_inc_move": float(c.objective), "regret": float(b.objective - c.objective), "J_inc": float(a.objective),
            "same_first_move": m_inc == m_pure, "n_transfers_inc": len(m_inc[1]), "n_transfers_pure": len(m_pure[1]), "hits_inc": a.first.hits, "hits_pure": b.first.hits,
            "gap_pure": b.diagnostics.get("bound_gap_points"), "gap_forced": c.diagnostics.get("bound_gap_points"), "opt_pure": b.optimality, "real_inc": float(real(a)), "real_pure": float(real(b)),
            "seconds": round(time.time() - t0, 1)}


def analyse() -> None:
    rows = [json.loads(line) for line in (OUT / "l_regret.jsonl").read_text().splitlines()]
    d = pd.DataFrame(rows)
    d["gap"] = d[["gap_pure", "gap_forced"]].max(axis=1)
    d["tie_threshold"] = np.maximum(d["gap"].fillna(0.5), 0.5)
    d["material"] = d["regret"] > d["tie_threshold"]
    res: dict = {"states": int(d[["season", "k"]].drop_duplicates().shape[0]), "solves": int(len(d))}
    for H, g in d.groupby("H"):
        r = {"n": int(len(g)), "mean_regret": float(g["regret"].mean()), "median_regret": float(g["regret"].median()), "q90": float(g["regret"].quantile(0.9)), "max": float(g["regret"].max()),
             "share_same_first_move": float(g["same_first_move"].mean()), "share_material_regret": float(g["material"].mean()), "mean_bound_gap": float(g["gap"].mean()),
             "mean_transfers": {"incumbent": float(g["n_transfers_inc"].mean()), "pure": float(g["n_transfers_pure"].mean())}, "hits": {"incumbent": int(g["hits_inc"].sum()), "pure": int(g["hits_pure"].sum())}}
        r["mean_regret_ci95"] = cluster_bootstrap(g["regret"].to_numpy(), (g["season"] + g["k"].astype(str)).to_numpy(), n_boot=3000).as_dict()["ci95"]
        diff = (g["real_pure"] - g["real_inc"]).to_numpy()
        r["realised_next_gw_pure_minus_incumbent"] = cluster_bootstrap(diff, (g["season"] + g["k"].astype(str)).to_numpy(), n_boot=3000).as_dict() | {"note": "one gameweek, underpowered"}
        r["by_season"] = {s: float(x["regret"].mean()) for s, x in g.groupby("season")}
        res[f"H{H}"] = r
    res["per_season_points_at_stake"] = {f"H{H}": float(g["regret"].mean() * 38) for H, g in d.groupby("H")}
    (OUT / "l_regret.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps(res, indent=1, default=float))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["states", "run", "analyse"])
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.cmd == "states":
        s = build_states()
        print(len(s), "states")
    elif a.cmd == "run":
        build_states()
        out = OUT / "l_regret.jsonl"
        done = {(r["season"], r["k"], r["H"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
        st = pickle.loads(STATES.read_bytes())  # noqa: S301
        jobs = [(s, k, H) for (s, k) in sorted(st) for H in HS if (s, k, H) not in done]
        print(len(jobs), "jobs", flush=True)
        with ProcessPoolExecutor(max_workers=a.workers) as ex, out.open("a") as fh:
            for n, r in enumerate(ex.map(job, jobs, chunksize=1), 1):
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                if n % 10 == 0:
                    print(n, len(jobs), flush=True)
    else:
        analyse()
    return 0


if __name__ == "__main__":
    sys.exit(main())
