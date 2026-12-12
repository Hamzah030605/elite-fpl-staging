"""python -m elitefpl.engine run|status|cancel|precompute  (read-only; never submits anything to FPL)."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from elitefpl.engine import plan as P
from elitefpl.engine import run as R


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="elitefpl.engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "precompute"):
        p = sub.add_parser(name)
        p.add_argument("--replay", type=Path, help="use an archived frozen cache instead of the network")
        p.add_argument("--now", help="pretend this is the current time (ISO), for replays")
        p.add_argument("--workers", type=int, default=6)
        p.add_argument("--budget", type=float, default=600.0)
        p.add_argument("--no-cache", action="store_true")
        p.add_argument("--quiet", action="store_true")
    sub.add_parser("status")
    sub.add_parser("tick", help="scheduled background preparation")
    sub.add_parser("cancel")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        print(json.dumps(R.read_status(), indent=1))
        return 0
    if a.cmd == "tick":
        from elitefpl.engine.tick import tick

        print(json.dumps(tick(), default=str))
        return 0
    if a.cmd == "cancel":
        print(json.dumps({"cancel_requested": R.cancel()}))
        return 0
    st = P.Settings(workers=a.workers, budget_s=a.budget)
    mode = "full" if a.cmd == "run" else "precompute"
    if a.cmd == "precompute":
        st = P.Settings(workers=a.workers, budget_s=max(a.budget, 3600.0), contend=1e9)  # audit: every schedule on the full pool too, filling the cache
    try:
        rec = R.execute(st, replay=a.replay, now=datetime.fromisoformat(a.now) if a.now else None, mode=mode, cache=not a.no_cache)
    except R.AlreadyRunning as err:
        print(json.dumps({"state": "already_running", "message": str(err)}))
        return 2
    except R.Cancelled as err:
        print(json.dumps({"state": "cancelled", "message": str(err)}))
        return 3
    except Exception as err:  # noqa: BLE001
        print(json.dumps({"state": "failed", "message": f"{type(err).__name__}: {err}"}))
        return 1
    summary = {k: rec[k] for k in ("status", "event", "action", "confidence", "close_call", "expected_gw_points", "bank_after", "run_dir", "timings")}
    summary["team"] = {"xi": [p["name"] for p in rec["team"]["xi"]], "bench": [p["name"] for p in rec["team"]["bench"]], "captain": next(p["name"] for p in rec["team"]["xi"] if p["id"] == rec["team"]["captain"])}
    print(json.dumps(summary, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
