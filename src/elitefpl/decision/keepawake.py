"""Dynamic keep-awake for the decision pipeline (a sleeping Mac cannot run any scheduled job). Follows the OFFICIAL deadline; respects the battery safeguards.

The Mac is held awake (``caffeinate``) only
  * from 150 minutes before the next official deadline until 10 minutes after it (the pre-deadline heavy phase, the decision verification and the final refresh), and, ON MAINS POWER ONLY, from 12 hours
    before it (a sleeping Mac cannot run any scheduled job and nothing can wake it without root, so on mains power it is kept reachable through the deadline morning; this costs no battery), and
  * from 30 hours to 3 hours before it while no complete decision run exists for the gameweek (so the day-ahead run can start and finish), and
  * while a decision or pre-deadline job holds its lock (so a run in progress is never cut short).
Battery safeguards: nothing is held when the battery is at or below 15% and unplugged (the Mac sleeps and keeps its charge); on battery only the deadline window and a running job are held, and only above 25%;
the day-ahead hold needs mains power. ``caffeinate -s`` (system sleep) only has an effect on mains power; on battery ``-i`` (idle sleep) is used.
The decision is a pure function (``decide_hold``) so that it is tested; the daemon only polls and applies it. Read-only with respect to FPL.
"""

from __future__ import annotations

import fcntl
import json
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

HARD_RELEASE_PCT, BATTERY_HOLD_PCT = 15, 25
DEADLINE_HOLD_BEFORE_MIN, DEADLINE_HOLD_AFTER_MIN = 150, 10
DAY_AHEAD_FROM_H, DAY_AHEAD_UNTIL_H = 30.0, 3.0
MAINS_REACHABLE_BEFORE_H = 12.0


def decide_hold(now: datetime, deadline: datetime, *, have_complete_run: bool, on_ac: bool, battery_pct: int | None, job_running: bool) -> tuple[bool, str]:
    """(hold the Mac awake?, reason). Pure."""
    if not on_ac and battery_pct is not None and battery_pct <= HARD_RELEASE_PCT:
        return False, f"battery {battery_pct}% on battery: released so the Mac can sleep and keep its charge"
    left = (deadline - now) / timedelta(minutes=1)
    in_deadline_window = -DEADLINE_HOLD_AFTER_MIN <= left <= DEADLINE_HOLD_BEFORE_MIN
    in_day_ahead = DAY_AHEAD_UNTIL_H * 60 <= left <= DAY_AHEAD_FROM_H * 60 and not have_complete_run
    want = []
    if on_ac and -DEADLINE_HOLD_AFTER_MIN <= left <= MAINS_REACHABLE_BEFORE_H * 60 and not in_deadline_window:
        want.append("mains power: kept reachable for the deadline-day jobs (12 h before the deadline)")
    if in_deadline_window:
        want.append("pre-deadline window (heavy phase, decision verification, final refresh)")
    if job_running:
        want.append("a decision or pre-deadline job is running")
    if in_day_ahead:
        want.append("day-ahead decision run pending")
    if not want:
        return False, "no decision work due"
    if not on_ac:
        if battery_pct is not None and battery_pct < BATTERY_HOLD_PCT:
            return False, f"battery {battery_pct}% on battery (below {BATTERY_HOLD_PCT}%): not holding"
        want = [w for w in want if not w.startswith(("day-ahead", "mains power"))]  # both need mains power
        if not want:
            return False, "day-ahead run waits for mains power: not holding on battery"
    return True, "; ".join(want)


def _lock_held(path: Path) -> bool:
    """True if another process holds this lock file (a non-blocking attempt; released immediately)."""
    if not path.exists():
        return False
    try:
        with open(path, "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fh, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True


def observe() -> dict:
    """Current inputs for ``decide_hold`` from the official deadline, the decision ledger, the power state and the job locks."""
    from elitefpl.decision.common import decision_root, power_state
    from elitefpl.decision.orchestrator import official_deadline
    from elitefpl.forward.ledger import ledger_dir

    event, deadline, src = official_deadline()
    root = decision_root(event)
    complete = False
    if (root / "LATEST").exists():
        try:
            complete = json.loads((root / "runs" / (root / "LATEST").read_text().strip() / "manifest.json").read_text()).get("complete", False)
        except (OSError, ValueError):
            complete = False
    pct, ac = power_state()
    d = ledger_dir()
    # Stage 10: a published one-click recommendation counts as a complete run, and a running engine holds the Mac awake
    from elitefpl.engine import publish as PUB
    from elitefpl.engine.run import engine_root, read_status

    if PUB.latest(engine_root(), event=event) is not None:
        complete = True
    return {"event": event, "deadline": deadline, "source": src, "have_complete_run": complete, "on_ac": ac, "battery_pct": pct,
            "job_running": _lock_held(d / ".decision.lock") or _lock_held(d / ".predeadline.lock") or read_status().get("state") == "running"}


def run_daemon(poll_s: float = 60.0, log_path: Path | None = None) -> None:
    """Poll forever (launchd KeepAlive restarts it). Holds/releases a caffeinate child; logs only transitions."""
    from elitefpl.forward.ledger import ledger_dir

    log_path = log_path or ledger_dir() / "logs" / "keepawake.log"
    proc: subprocess.Popen | None = None
    mode = None
    last = None
    cache: tuple[float, dict] | None = None
    while True:
        try:
            if cache is None or time.time() - cache[0] > 120 or cache[1]["event"] is None:
                cache = (time.time(), observe())
            o = {**cache[1]}
            from elitefpl.decision.common import power_state

            o["battery_pct"], o["on_ac"] = power_state()  # power changes quickly; the rest is cached
            hold, why = decide_hold(datetime.now(UTC), o["deadline"], have_complete_run=o["have_complete_run"], on_ac=o["on_ac"], battery_pct=o["battery_pct"], job_running=o["job_running"])
        except Exception as err:  # noqa: BLE001 - never die; fall back to not holding
            hold, why, o = False, f"observation failed: {type(err).__name__}: {err}", {"on_ac": True}
        want_mode = ("ac" if o.get("on_ac") else "battery") if hold else None
        if want_mode != mode:
            if proc is not None:
                proc.terminate()
                proc = None
            if want_mode:
                proc = subprocess.Popen(["caffeinate", "-i", "-m", *(["-s"] if want_mode == "ac" else [])])  # noqa: S603, S607
            mode = want_mode
        if (hold, why) != last:
            with open(log_path, "a") as fh:
                fh.write(f"{datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')} hold={hold} mode={mode} {why}\n")
            last = (hold, why)
        time.sleep(poll_s)
