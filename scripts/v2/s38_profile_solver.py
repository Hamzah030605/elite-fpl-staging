"""S3.8 Runtime: profile the unrestricted rebuild solves on the live GW13 state, quantify the objective cost of every shortcut.

Problems (all with the production ensemble projection and the real squad):
  FH   single-week Free Hit rebuild             WC7  7-week horizon, Wildcard in week 2         ALL4  7-week horizon, all four chips forced
Pool rules: full (REBUILD_POOL), production's pruned pool, top-k per position by EV and by EV per price (k = 30, 45, 60).
Gaps: 0.25%, 0.5%, 1%, 2% on the full pool. Parallel scaling: eight ALL4 variants on 1, 2, 4, 8 worker processes.
Objective loss is relative to the best objective found for the same problem. Timings need a quiet machine.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.data.myteam import load_squad_state
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.xp import project
from elitefpl.optimise.chips import REBUILD_POOL, single_gw_projection, solve_fixed_schedule
from elitefpl.optimise.solver_adapter import _player_pool, run_solver

POOLS = {"full": REBUILD_POOL, "production_pruned": {}, "top30": {"topk_per_position": 30}, "top45": {"topk_per_position": 45}, "top60": {"topk_per_position": 60}}
_CTX: dict = {}


def context():
    if not _CTX:
        client = FPLClient()
        snap = fetch_snapshot(client)
        state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap)
        proj = apply_ensemble(project(snap, horizon=11), snap)
        _CTX.update(snap=snap, state=state, proj=proj)
    return _CTX


def solve(job):
    problem, pool_name, gap, secs, variant = job
    c = context()
    proj, state, boot = c["proj"], c["state"], c["snap"].bootstrap
    gws = proj.gws
    pool = POOLS[pool_name]
    t0 = time.time()
    try:
        if problem == "FH":
            ov = {"secs": secs, "gap": gap, "objective": "regular", **pool, "chip_limits": {"bb": 0, "wc": 0, "fh": 1, "tc": 0}, "forced_chip_gws": {"bb": [], "wc": [], "fh": [gws[0]], "tc": []}}
            res = run_solver(single_gw_projection(proj, gws[0]), state, boot, horizon=1, label="fh", overrides=ov)
            n_pool = len(_player_pool(single_gw_projection(proj, gws[0]), state, [gws[0]], ov))
        else:
            if problem == "WC7":
                forced = {"wc": gws[1]}
            else:  # ALL4 variants differ in the week each chip is forced into
                order = [(1, 0, 2, 3), (0, 1, 2, 3), (2, 1, 0, 3), (3, 1, 2, 0), (1, 2, 3, 0), (2, 3, 1, 0), (0, 2, 1, 3), (3, 0, 1, 2)][variant]
                forced = {c_: gws[i] for c_, i in zip(("wc", "fh", "tc", "bb"), order, strict=True)}
            res = solve_fixed_schedule(proj, state, boot, forced, horizon=7, secs=secs, gap=gap, pool=pool)
            n_pool = len(_player_pool(proj, state, gws[:7], {**pool}))
        return {"problem": problem, "variant": variant, "pool": pool_name, "gap": gap, "objective": float(res.objective), "seconds": round(time.time() - t0, 2), "pool_size": int(n_pool), "ok": True}
    except Exception as err:  # noqa: BLE001
        return {"problem": problem, "variant": variant, "pool": pool_name, "gap": gap, "ok": False, "error": f"{type(err).__name__}: {err}", "seconds": round(time.time() - t0, 2)}


def main() -> int:
    t_all = time.time()
    results = []
    jobs = [("FH", p, 0.0, 120, 0) for p in POOLS] + [("WC7", p, 0.01, 300, 0) for p in POOLS] + [("ALL4", p, 0.01, 300, 0) for p in POOLS]
    jobs += [("WC7", "full", g, 300, 0) for g in (0.0025, 0.005, 0.02)] + [("ALL4", "full", g, 300, 0) for g in (0.0025, 0.005, 0.02)]
    for j in jobs:
        r = solve(j)
        results.append(r)
        print(r, flush=True)
    scaling = []
    sc_jobs = [("ALL4", "full", 0.01, 300, v) for v in range(8)]
    for workers in (1, 2, 4, 8):
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=workers) as ex:
            out = list(ex.map(solve, sc_jobs))
        scaling.append({"workers": workers, "wall_seconds": round(time.time() - t0, 1), "solves": len(out), "sum_solve_seconds": round(sum(o["seconds"] for o in out), 1), "failed": sum(not o["ok"] for o in out)})
        print(scaling[-1], flush=True)
    best = {}
    for r in results:
        if r["ok"]:
            k = (r["problem"], r["variant"])
            best[k] = max(best.get(k, -1e9), r["objective"])
    for r in results:
        if r["ok"]:
            r["objective_loss"] = best[(r["problem"], r["variant"])] - r["objective"]
            r["objective_loss_pct"] = 100 * r["objective_loss"] / abs(best[(r["problem"], r["variant"])])
    Path(config.PROJECT_ROOT, "docs", "v2", "stage3").mkdir(exist_ok=True)
    Path(config.PROJECT_ROOT, "docs", "v2", "stage3", "s38_runtime.json").write_text(json.dumps({"results": results, "scaling": scaling, "seconds": round(time.time() - t_all)}, indent=2))
    print("done", round(time.time() - t_all), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
