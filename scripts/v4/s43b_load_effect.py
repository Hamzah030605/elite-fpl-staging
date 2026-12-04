"""S4.3b controlled load test: the pipeline's 240 s Bench-Boost/Triple-Captain solve on the frozen GW14 problem, quiet versus with N busy CPU processes.

Reproduces the 2026-12-04 observation (632.09 under the load of two simultaneous pipelines versus 644.19 on a quiet machine) under controlled conditions.

    .venv/bin/python scripts/v4/s43b_load_effect.py 8      # 8 CPU burners (the machine has 8 cores)
"""

from __future__ import annotations

import json
import multiprocessing as mp
import sys
import time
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
OUT = Path(config.PROJECT_ROOT, "docs", "v4", "stage4", "s43b_load_effect.json")


def burn(stop):
    x = 0
    while not stop.is_set():
        x = (x * 1103515245 + 12345) % 2**31


def main(n_burners: int) -> int:
    client = FPLClient(cache_dir=FROZEN, offline=True)
    snap = fetch_snapshot(client)
    state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap)
    proj = apply_ensemble(project(snap, horizon=11), snap)
    spec = {s[0]: s for s in SOLVE_SPECS}["chips_bbtc"]
    _, horizon, secs, gap, chips, extra = spec
    ov = {"secs": secs, "gap": gap, **extra, "chip_limits": {c: (1 if c in chips else 0) for c in ("bb", "wc", "fh", "tc")}, "allowed_chip_gws": chip_allowed_gws(state, chips, proj.gws[:horizon])}
    stop = mp.Event()
    procs = [mp.Process(target=burn, args=(stop,)) for _ in range(n_burners)]
    for p in procs:
        p.start()
    time.sleep(2)
    t = time.time()
    r = run_solver(proj, state, snap.bootstrap, horizon=horizon, label=f"bbtc_load{n_burners}", overrides=ov)
    row = {"burners": n_burners, "limit_s": secs, "wall_s": round(time.time() - t, 1), "objective": r.objective, "optimality": r.optimality,
           **{k: r.diagnostics.get(k) for k in ("status", "dual_bound", "mip_gap", "bound_gap_points")}}
    stop.set()
    for p in procs:
        p.join()
    old = json.loads(OUT.read_text()) if OUT.exists() else []
    OUT.write_text(json.dumps(old + [row], indent=2, default=float))
    print(json.dumps(row, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1])))
