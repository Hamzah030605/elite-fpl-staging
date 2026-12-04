"""S4.3 solver time limits: objective, dual bound and gap versus the time limit for the pipeline's long solves, on the frozen GW14 information set.

Uses the frozen cache of the archived GW14 shadow run (offline client), so the problem is exactly the one both pipelines solved at 16:49 UTC on 2026-12-04.
For every problem the time limit is increased until HiGHS stops by itself (proven optimal or within the requested gap); a longer limit would repeat the result.

    ELITEFPL_DATA_DIR=<scratch> .venv/bin/python scripts/v4/s43_time_limits.py
"""

from __future__ import annotations

import json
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
LIMITS = [30, 60, 120, 240, 480]
PROBLEMS = ["h8", "nochip11", "chips_bbtc", "chips_wc"]
OUT = Path(config.PROJECT_ROOT, "docs", "v4", "stage4", "s43_time_limits.json")


def main() -> int:
    client = FPLClient(cache_dir=FROZEN, offline=True)
    snap = fetch_snapshot(client)
    state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap)
    proj = apply_ensemble(project(snap, horizon=11), snap)
    print("frozen information: next event", snap.next_event["id"], "| squad", len(state.picks), "| chips", [c.name for c in state.chips if c.available_now])
    specs = {s[0]: s for s in SOLVE_SPECS}
    rows = []
    for name in PROBLEMS:
        _, horizon, _, gap, chips, extra = specs[name]
        for secs in LIMITS:
            ov = {"secs": secs, "gap": gap, **extra}
            if chips:
                ov["chip_limits"] = {c: (1 if c in chips else 0) for c in ("bb", "wc", "fh", "tc")}
                ov["allowed_chip_gws"] = chip_allowed_gws(state, chips, proj.gws[:horizon])
            t = time.time()
            try:
                r = run_solver(proj, state, snap.bootstrap, horizon=horizon, label=f"{name}@{secs}", overrides=ov)
                row = {"problem": name, "horizon": horizon, "requested_gap": gap, "limit_s": secs, "wall_s": round(time.time() - t, 1), "objective": r.objective, "optimality": r.optimality,
                       **{k: r.diagnostics.get(k) for k in ("status", "dual_bound", "mip_gap", "bound_gap_points", "nodes")}, "ok": True}
            except Exception as err:  # noqa: BLE001
                row = {"problem": name, "limit_s": secs, "wall_s": round(time.time() - t, 1), "ok": False, "error": f"{type(err).__name__}: {err}"}
            rows.append(row)
            print(json.dumps(row, default=float), flush=True)
            if row.get("ok") and row["optimality"] in ("optimal", "within_gap"):
                break  # HiGHS stopped by itself: a longer limit would give the same plan
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=2, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
