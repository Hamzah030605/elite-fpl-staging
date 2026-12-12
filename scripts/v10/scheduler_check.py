#!/usr/bin/env python3
"""Will the existing scheduler prepare the next gameweek before its deadline? Simulated ticks against the live official deadline (the engine itself is replaced by a stub) plus the state of
the launchd jobs. Scratch ledger only.

    PYTHONPATH=src .venv/bin/python scripts/v10/scheduler_check.py --home <scratch dir>
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

JOBS = ["com.elitefpl.decision.tick", "com.elitefpl.ledger.predeadline", "com.elitefpl.keepawake.dynamic", "com.elitefpl.ledger.snapshot", "com.elitefpl.ledger.deadline-watch"]


def job_state(label: str) -> dict:
    p = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{label}"], capture_output=True, text=True)  # noqa: S603, S607
    if p.returncode:
        return {"job": label, "loaded": False}
    want = {}
    for line in p.stdout.splitlines():
        k, _, v = line.strip().partition(" = ")
        if k in ("state", "runs", "last exit code", "working directory") and k not in want:
            want[k] = v
    return {"job": label, "loaded": True, **want}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    a = ap.parse_args()
    a.home.mkdir(parents=True, exist_ok=True)
    os.environ["ELITEFPL_LEDGER_DIR"] = str(a.home / "ledger")
    os.environ["ELITEFPL_ENGINE_HOME"] = str(a.home / "engine")

    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.decision import keepawake as K
    from elitefpl.engine import tick as T
    from elitefpl.engine.collect import next_event

    now = datetime.now(UTC)
    event, deadline = next_event(FPLClient(cache_dir=a.home / "boot").bootstrap(force=True), now)
    out: dict = {"checked_at": now.isoformat(), "next_event": event, "deadline": deadline.isoformat(), "jobs": [job_state(j) for j in JOBS], "ticks": []}
    ran: list[float] = []

    def stub():
        ran.append(1)
        return {"status": "stub", "timings": {"total_s": 0}}

    real_power = T.power_state
    for label, hours, power in (("a week before", 100, (80, True)), ("day before, on mains", 29, (80, True)), ("day before, battery 55%", 20, (55, False)), ("day before, battery 30%", 20, (30, False)),
                                ("morning of deadline, on mains", 4, (90, True)), ("20 minutes before", 0.33, (90, True))):
        T.power_state = lambda p=power: p
        before = len(ran)
        r = T.tick(deadline - timedelta(hours=hours), execute=stub)
        hold, why = K.decide_hold(deadline - timedelta(hours=hours), deadline, have_complete_run=False, on_ac=power[1], battery_pct=power[0], job_running=False)
        out["ticks"].append({"case": label, "hours_before": hours, "battery_pct": power[0], "mains": power[1], "engine_would_run": len(ran) > before, "tick": r, "keep_awake": hold, "keep_awake_reason": why})
    T.power_state = real_power
    (a.home / "scheduler.json").write_text(json.dumps(out, indent=1, default=str))
    print(f"next: GW{event} deadline {deadline.isoformat()}")
    for j in out["jobs"]:
        print(f"  {j['job']}: loaded={j['loaded']} state={j.get('state')} runs={j.get('runs')} last exit={j.get('last exit code')}")
    for t in out["ticks"]:
        print(f"  {t['case']:32s} run={t['engine_would_run']!s:5s} awake={t['keep_awake']!s:5s} {t['tick'].get('ran') or t['tick'].get('idle') or t['tick'].get('error')}")
    expect = [False, True, True, False, True, False]
    ok = [t["engine_would_run"] for t in out["ticks"]] == expect and all(j["loaded"] for j in out["jobs"])
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
