"""S3.8 (third part): HiGHS threads per solve when several solves run in parallel. The default is every core for every process, i.e. 4 workers x 8 threads
on this 8-core Mac. Eight fixed-schedule solves (all four chips forced, seven weeks, full pool) on 4 workers with 1, 2, 4 threads and the default."""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from elitefpl import config
from elitefpl.optimise.chips import REBUILD_POOL, solve_fixed_schedule

_spec = importlib.util.spec_from_file_location("s38p", str(Path(__file__).parent / "s38_profile_solver.py"))
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
ORDERS = [(1, 0, 2, 3), (0, 1, 2, 3), (2, 1, 0, 3), (3, 1, 2, 0), (1, 2, 3, 0), (2, 3, 1, 0), (0, 2, 1, 3), (3, 0, 1, 2)]


def one(args):
    variant, threads = args
    c = P.context()
    gws = c["proj"].gws
    forced = {c_: gws[i] for c_, i in zip(("wc", "fh", "tc", "bb"), ORDERS[variant], strict=True)}
    pool = {**REBUILD_POOL, **({"threads": threads} if threads else {})}
    t = time.time()
    res = solve_fixed_schedule(c["proj"], c["state"], c["snap"].bootstrap, forced, horizon=7, secs=300, gap=0.01, pool=pool)
    return {"variant": variant, "threads": threads, "objective": float(res.objective), "seconds": round(time.time() - t, 2)}


def main() -> int:
    out = []
    for threads in (1, 2, 4, None):
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=4) as ex:
            rows = list(ex.map(one, [(v, threads) for v in range(8)]))
        out.append({"threads": threads or "default (all cores)", "wall_seconds": round(time.time() - t0, 1), "sum_solve_seconds": round(sum(r["seconds"] for r in rows), 1), "objectives": [round(r["objective"], 4) for r in rows]})
        print(out[-1], flush=True)
    Path(config.PROJECT_ROOT, "docs", "v2", "stage3", "s38_threads.json").write_text(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
