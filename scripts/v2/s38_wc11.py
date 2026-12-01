"""S3.8 (fourth part): the eleven-week Wildcard solve is the one that hits the 240 s limit in the pipeline. On the live GW13 state, full pool versus
top-k pools (k = 60, 80) versus production's pruned pool, with a 600 s limit, to see what the time limit costs and what a pool shortcut saves."""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

from elitefpl import config
from elitefpl.optimise.solver_adapter import _player_pool, run_solver

_spec = importlib.util.spec_from_file_location("s38p", str(Path(__file__).parent / "s38_profile_solver.py"))
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
POOLS = {"full": P.REBUILD_POOL, "production_pruned": {}, "top60": {"topk_per_position": 60}, "top80": {"topk_per_position": 80}}


def main() -> int:
    c = P.context()
    proj, state, boot = c["proj"], c["state"], c["snap"].bootstrap
    rows = []
    for gap in (0.01,):
        for name, pool in POOLS.items():
            ov = {"objective": "regular", "secs": 600, "gap": gap, **pool, "chip_limits": {"bb": 0, "wc": 1, "fh": 0, "tc": 0}, "allowed_chip_gws": {"bb": [], "wc": [g for g in proj.gws if g <= 19], "fh": [], "tc": []}}
            t = time.time()
            try:
                res = run_solver(proj, state, boot, horizon=11, label=f"wc11{name}", overrides=ov)
                rows.append({"pool": name, "gap": gap, "objective": float(res.objective), "seconds": round(time.time() - t, 1), "pool_size": len(_player_pool(proj, state, proj.gws[:11], ov)), "ok": True})
            except Exception as err:  # noqa: BLE001
                rows.append({"pool": name, "gap": gap, "ok": False, "error": f"{type(err).__name__}: {err}", "seconds": round(time.time() - t, 1)})
            print(rows[-1], flush=True)
    best = max(r["objective"] for r in rows if r["ok"])
    for r in rows:
        if r["ok"]:
            r["loss_pct"] = 100 * (best - r["objective"]) / best
    Path(config.PROJECT_ROOT, "docs", "v2", "stage3", "s38_wc11.json").write_text(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
