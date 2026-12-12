#!/usr/bin/env python3
"""Stage 10 wall-clock benchmark and scenario tests on archived GW15 inputs (never live data, never the live ledger).

    PYTHONPATH=src .venv/bin/python scripts/v10/benchmark.py --home <scratch dir> cold_dec12 warm_dec12 ...
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

H = Path.home()
DEC11 = H / "elite-fpl-shadow-work/GW15_20261211T171200Z/frozen_cache"
DEC12 = H / "elite-fpl-shadow-work/GW15_20261212T112505Z/frozen_cache"
GROSS, HAALAND = 124, 411
SCENARIOS: dict[str, dict] = {
    "cold_dec12": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00", "fresh_cache": True},
    "warm_dec12": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00"},
    "cold_dec11": {"replay": DEC11, "now": "2026-12-11T18:00:00+00:00", "fresh_cache": True},
    "price_gross_up": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00", "overrides": {"elements": {str(GROSS): {"now_cost": 65}}}},
    "injury_haaland": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00", "overrides": {"elements": {str(HAALAND): {"status": "i", "chance_of_playing_next_round": 0, "news": "Hamstring injury - 0% chance"}}}},
    "freehit_ft4": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00", "overrides": {"state": {"free_transfers": 4, "chips": {"freehit": True}}}},
    "bench_boost_only": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00", "overrides": {"state": {"chips": {"wildcard": False, "3xc": False}}}},
    "no_chips": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00", "overrides": {"state": {"chips": {"wildcard": False, "3xc": False, "bboost": False}}}},
    "deadline_moved": {"replay": DEC12, "now": "2026-12-12T11:30:00+00:00", "overrides": {"events": {"15": {"deadline_time": "2026-12-12T11:00:00Z"}}}, "expect": "failed"},
}
RUNNER = """
import json, sys
from datetime import datetime
from pathlib import Path
from elitefpl.engine import plan as P, run as R
a = json.loads(sys.argv[1])
try:
    rec = R.execute(P.Settings(workers=a["workers"], budget_s=a["budget"]), replay=Path(a["replay"]), now=datetime.fromisoformat(a["now"]), overrides_boot=a.get("overrides"))
    out = {"state": "done", "status": rec["status"], "chip": rec["action"]["chip"], "transfers": [m["out"] + ">" + m["in"] for m in rec["action"]["transfers"]], "captain": next(p["name"] for p in rec["team"]["xi"] if p["id"] == rec["team"]["captain"]),
           "bank_after": rec["bank_after"], "confidence": rec["confidence"], "close_call": rec["close_call"], "timings": rec["timings"], "solver": rec["solver"], "warnings": rec["warnings"],
           "families": {a_: (f["LB"], f["UB"], f["schedule"]) for a_, f in rec["families"]["control"].items()}, "alternative": rec["alternative"] and rec["alternative"]["label"], "run_dir": rec["run_dir"]}
except Exception as err:
    out = {"state": "failed", "message": f"{type(err).__name__}: {err}"}
print("BENCH " + json.dumps(out))
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--budget", type=float, default=600.0)
    ap.add_argument("names", nargs="+")
    a = ap.parse_args()
    a.home.mkdir(parents=True, exist_ok=True)
    out_path = a.home / "benchmark.json"
    results = json.loads(out_path.read_text()) if out_path.exists() else []
    for name in a.names:
        sc = SCENARIOS[name]
        env = {**os.environ, "ELITEFPL_LEDGER_DIR": str(a.home / "ledger"), "ELITEFPL_ENGINE_HOME": str(a.home / "engine"), "PYTHONWARNINGS": "ignore"}
        if sc.get("fresh_cache"):
            subprocess.run(["rm", "-rf", str(a.home / "engine" / "cache")], check=True)  # noqa: S603, S607
        arg = {"workers": a.workers, "budget": a.budget, "replay": str(sc["replay"]), "now": sc["now"], "overrides": sc.get("overrides")}
        t0 = time.time()
        p = subprocess.run([sys.executable, "-c", RUNNER, json.dumps(arg)], env=env, capture_output=True, text=True, timeout=a.budget + 600)  # noqa: S603
        wall = round(time.time() - t0, 1)
        line = next((x for x in reversed(p.stdout.splitlines()) if x.startswith("BENCH ")), None)
        res = json.loads(line[6:]) if line else {"state": "crashed", "tail": p.stdout[-800:] + p.stderr[-800:]}
        res.update(scenario=name, wall_s=wall)
        results.append(res)
        out_path.write_text(json.dumps(results, indent=1))
        print(name, wall, res.get("state"), res.get("status"), res.get("chip"), res.get("captain"), flush=True)


if __name__ == "__main__":
    main()
