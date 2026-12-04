"""S4.3c concurrency test: k simultaneous copies of the pipeline's 240 s Bench-Boost/Triple-Captain solve (each HiGHS process uses all cores, as in the pipeline's worker pool).

One pipeline runs up to four such solves at once; two pipelines at once (as happened on 2026-12-04 when both dashboard refresh buttons were pressed) is about eight.

    .venv/bin/python scripts/v4/s43c_concurrency.py 4 8
"""

from __future__ import annotations

import json
import subprocess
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
from elitefpl.optimise.solver_adapter import run_solver
from elitefpl.pipeline import SOLVE_SPECS, chip_allowed_gws

FROZEN = Path.home() / "elite-fpl-shadow-work" / "GW14_20261204T164905Z" / "frozen_cache"
OUT = Path(config.PROJECT_ROOT, "docs", "v4", "stage4", "s43c_concurrency.json")


def swap() -> str:
    return subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout.strip()


def job(args):
    proj, state, bootstrap, horizon, ov, tag = args
    t = time.time()
    r = run_solver(proj, state, bootstrap, horizon=horizon, label=tag, overrides=ov)
    return {"wall_s": round(time.time() - t, 1), "objective": r.objective, "optimality": r.optimality, "bound_gap_points": r.diagnostics.get("bound_gap_points"), "mip_gap": r.diagnostics.get("mip_gap")}


def main(specs: list[str]) -> int:
    """Each argument is ``k`` (concurrent solves, pipeline limit) or ``k:limit_seconds``."""
    client = FPLClient(cache_dir=FROZEN, offline=True)
    snap = fetch_snapshot(client)
    state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap)
    proj = apply_ensemble(project(snap, horizon=11), snap)
    _, horizon, secs, gap, chips, extra = {s[0]: s for s in SOLVE_SPECS}["chips_bbtc"]
    ov = {"secs": secs, "gap": gap, **extra, "chip_limits": {c: (1 if c in chips else 0) for c in ("bb", "wc", "fh", "tc")}, "allowed_chip_gws": chip_allowed_gws(state, chips, proj.gws[:horizon])}
    old = json.loads(OUT.read_text()) if OUT.exists() else []
    for spec in specs:
        k, _, lim = spec.partition(":")
        k = int(k)
        if lim:
            ov = {**ov, "secs": int(lim)}
            secs = int(lim)
        swap0 = swap()
        t = time.time()
        with ProcessPoolExecutor(max_workers=k) as ex:
            res = list(ex.map(job, [(proj, state, snap.bootstrap, horizon, ov, f"bbtc_x{k}") for _ in range(k)]))
        row = {"concurrent_solves": k, "limit_s": ov["secs"], "elapsed_s": round(time.time() - t, 1), "objectives": [round(r["objective"], 2) for r in res], "labels": [r["optimality"] for r in res],
               "wall_s": [r["wall_s"] for r in res], "swap_before": swap0, "swap_after": swap()}
        old.append(row)
        OUT.write_text(json.dumps(old, indent=2, default=float))
        print(json.dumps(row, default=float), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
