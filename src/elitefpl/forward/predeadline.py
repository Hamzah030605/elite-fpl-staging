"""Opt-in pre-deadline job: one shadow run (production + staging) and one candidate-forecast archive per gameweek.

Runs only when the next deadline is between ``min_hours`` and ``max_hours`` away and nothing was recorded for that gameweek in
the window, so it is idempotent when scheduled hourly. It is heavy (about 20-40 minutes of CPU) and therefore NOT part of the
approved hourly snapshot schedule; the plist in ``ops/`` is provided but not loaded.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from elitefpl.forward.ledger import SnapshotBusy, _Lock, _logger, ledger_dir, read_health
from elitefpl.forward.shadow import shadow_root


def due(now: datetime, min_hours: float = 3.0, max_hours: float = 8.0) -> dict:
    h = read_health()
    nd, ev = h.get("next_deadline"), h.get("next_event")
    if not nd:
        return {"due": False, "reason": "no deadline known (run `elitefpl snapshot` first)"}
    left = (datetime.fromisoformat(nd) - now).total_seconds() / 3600
    if not (min_hours < left <= max_hours):
        return {"due": False, "reason": f"deadline in {left:.1f} h", "event": ev}
    recent = [p for p in (shadow_root() / f"GW{ev}").glob("2*/record.json") if now - datetime.fromtimestamp(p.stat().st_mtime, UTC) < timedelta(hours=max_hours)]
    if recent:
        return {"due": False, "reason": "shadow record already exists in this window", "event": ev}
    return {"due": True, "event": ev, "hours_to_deadline": left}


def run_if_due(now: datetime | None = None) -> dict:
    from elitefpl.forward import candidates, shadow

    now = now or datetime.now(UTC)
    log = _logger()
    try:
        with _Lock():
            d = due(now)
            if not d["due"]:
                return d
            log.info("pre-deadline job starting for GW%s (%.1f h to deadline)", d["event"], d["hours_to_deadline"])
            res = {"shadow": shadow.run_shadow(), "candidates": candidates.run_candidates()}
            log.info("pre-deadline job done: %s", json.dumps({k: v.get("stamp") for k, v in res.items()}))
            return {**d, "done": True}
    except SnapshotBusy:
        return {"skipped": "busy"}
    except Exception as err:  # noqa: BLE001 - recorded, never raised into launchd
        log.error("pre-deadline job failed: %s: %s", type(err).__name__, err)
        return {"error": f"{type(err).__name__}: {err}"}


__all__ = ["due", "run_if_due", "ledger_dir"]
