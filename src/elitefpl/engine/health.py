"""Engine health: a durable failure ledger with escalation, so a failure that repeats is never silent.

Why this exists: from 18 to 26 December the scheduled background run failed 55 times with the same PermissionError. The tick returned ``{"error": ...}`` and exited 0, nothing counted the repeats,
nothing changed strategy, nothing told the owner, and the dashboard went on showing an older recommendation. Here every failure is recorded with a normalised signature; the retry after any failure is a cold collection that borrows nothing from earlier runs; the second identical
failure in a row raises a warning; the third raises a critical alert; alerts are written where the dashboard
reads them and sent as a macOS notification. A success closes the open alerts. Nothing here ever raises: health reporting must not be able to break a run.
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

COLD_AT = 1  # after any failure the next attempt collects everything fresh (about a minute dearer, and it removes the whole class of bugs that come from reusing earlier runs)
ESCALATE_AT = 2  # identical failures in a row: warn the owner
CRITICAL_AT = 3  # identical failures in a row: critical alert
NOTIFY_EVERY = 6  # after that, remind on every sixth repeat (about three hours at two ticks an hour)
BACKOFF_AFTER = 4  # after this many identical failures retry only every BACKOFF_H hours ...
BACKOFF_H = 3.0
CLOSE_H = 6.0  # ... unless the deadline is this close, when every tick retries
URGENT_H = 12.0  # inside this window the very first failure is announced


def _root(root: Path | None) -> Path:
    if root is not None:
        return root
    from elitefpl.engine import run as R

    return R.engine_root()


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UTC)


def signature(message: str) -> str:
    """The same defect repeated in different run folders or at different times must hash to the same signature."""
    s = re.sub(r"\d{8}T\d{6}Z-\d+", "<run>", message or "")
    s = re.sub(r"/Users/[^/ ]+", "~", s)
    s = re.sub(r"\d+(\.\d+)?", "#", s)
    return s.strip()[:240]


def read(root: Path | None = None) -> dict:
    try:
        return json.loads((_root(root) / "run_health.json").read_text())
    except (OSError, ValueError):
        return {"state": "ok", "consecutive_failures": 0, "alerts": []}


def _write(h: dict, root: Path | None) -> None:
    from elitefpl.engine.publish import atomic_write

    atomic_write(_root(root) / "run_health.json", json.dumps(h, indent=1, default=str))


def notify(title: str, text: str) -> bool:
    """A local macOS notification (no network). Returns whether one was sent; never raises."""
    try:
        from elitefpl.safety import under_test

        if under_test():
            return False
        safe = lambda s: s.replace("\\", " ").replace('"', "'")[:200]  # noqa: E731
        r = subprocess.run(["osascript", "-e", f'display notification "{safe(text)}" with title "{safe(title)}"'], capture_output=True, timeout=10, check=False)  # noqa: S603, S607
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def strategy(h: dict | None = None, root: Path | None = None) -> str:
    """``cold`` after a failure: collect everything fresh and borrow nothing from earlier runs."""
    h = h if h is not None else read(root)
    return "cold" if int(h.get("consecutive_failures", 0)) >= COLD_AT else "normal"


def retry_allowed(h: dict, now: datetime, hours_left: float | None) -> tuple[bool, str]:
    n = int(h.get("consecutive_failures", 0))
    if n < BACKOFF_AFTER or (hours_left is not None and hours_left <= CLOSE_H):
        return True, "retrying"
    last = h.get("last_failed")
    if last:
        waited = (now - datetime.fromisoformat(last)).total_seconds() / 3600
        if waited < BACKOFF_H:
            return False, f"{n} identical failures in a row: next retry in {BACKOFF_H - waited:.1f} h (every tick inside the last {CLOSE_H:.0f} h before the deadline)"
    return True, "retrying"


def _alert(h: dict, level: str, title: str, text: str, now: datetime, send=None) -> None:
    h.setdefault("alerts", []).append({"level": level, "title": title, "text": text, "at": now.isoformat(timespec="seconds"), "open": True})
    h["alerts"] = h["alerts"][-20:]
    h["notified"] = bool((send or notify)(title, text))


def record_failure(message: str, *, event: int | None = None, now: datetime | None = None, hours_left: float | None = None, root: Path | None = None, send=None) -> dict:
    """Count this failure against the current streak, escalate if due, persist, and return the health record. Never raises."""
    try:
        now = _now(now)
        h = read(root)
        sig = signature(message)
        n = int(h.get("consecutive_failures", 0)) + 1 if h.get("signature") == sig and h.get("state") == "failing" else 1
        if n == 1:
            h["first_failed"] = now.isoformat(timespec="seconds")
        h.update(state="failing", consecutive_failures=n, signature=sig, message=message[:400], last_failed=now.isoformat(timespec="seconds"), event=event)
        urgent = hours_left is not None and 0 < hours_left <= URGENT_H
        announce = (n == ESCALATE_AT) or (n == 1 and urgent) or (n == CRITICAL_AT) or (n > CRITICAL_AT and (n - CRITICAL_AT) % NOTIFY_EVERY == 0)
        if announce:
            level = "critical" if n >= CRITICAL_AT or urgent else "warning"
            when = f" The deadline is in {hours_left:.1f} h." if hours_left is not None and hours_left > 0 else ""
            _alert(h, level, f"elite-fpl: analysis failing ({n} in a row)", f"{message[:120]}.{when} The next attempt collects everything fresh; the recommendation on screen is not current.", now, send)
        _write(h, root)
        with open(_root(root) / "failures.jsonl", "a") as fh:
            fh.write(json.dumps({"at": now.isoformat(timespec="seconds"), "n": n, "event": event, "message": message[:300], "signature": sig}) + "\n")
        return h
    except Exception:  # noqa: BLE001 - reporting must never break the caller
        return {"state": "failing", "consecutive_failures": 1}


def record_success(*, event: int | None = None, status: str | None = None, now: datetime | None = None, root: Path | None = None) -> dict:
    try:
        now = _now(now)
        h = read(root)
        for a in h.get("alerts", []):
            if a.get("open"):
                a["open"], a["resolved"] = False, now.isoformat(timespec="seconds")
        h.update(state="ok", consecutive_failures=0, signature=None, message=None, last_success=now.isoformat(timespec="seconds"), event=event, last_status=status)
        _write(h, root)
        return h
    except Exception:  # noqa: BLE001
        return {"state": "ok", "consecutive_failures": 0}


def record_waiting(reason: str, *, event: int | None = None, now: datetime | None = None, hours_left: float | None = None, root: Path | None = None, send=None) -> dict:
    """A due run that cannot start (unplugged, low battery) is not a failure, but it must not be silent when the deadline is near. One alert per waiting episode."""
    try:
        now = _now(now)
        h = read(root)
        same = h.get("waiting_reason") == reason
        h.update(waiting_reason=reason, waiting_since=h.get("waiting_since") if same else now.isoformat(timespec="seconds"), event=event)
        if not same:
            h["waiting_alerted"] = False
        if hours_left is not None and 0 < hours_left <= URGENT_H and not h.get("waiting_alerted"):
            _alert(h, "warning", "elite-fpl: analysis waiting", f"{reason}. The deadline is in {hours_left:.1f} h: plug in so the run can start.", now, send)
            h["waiting_alerted"] = True
        _write(h, root)
        return h
    except Exception:  # noqa: BLE001
        return {}


def clear_waiting(root: Path | None = None) -> None:
    try:
        h = read(root)
        if h.pop("waiting_reason", None) is not None:
            h.pop("waiting_since", None)
            h.pop("waiting_alerted", None)
            _write(h, root)
    except Exception:  # noqa: BLE001
        pass


def open_alerts(root: Path | None = None) -> list[dict]:
    return [a for a in read(root).get("alerts", []) if a.get("open")]
