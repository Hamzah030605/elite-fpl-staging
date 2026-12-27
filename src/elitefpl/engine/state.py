"""What the owner is allowed to believe about the recommendation on screen. One pure function, used by the dashboard and the scheduler, so the page can never show an old or partial
recommendation as if it were current.

States (in priority order):
  failed      the latest analysis failed and nothing newer than the failure exists: the recommendation (if any) is NOT current
  stale       for another gameweek, past its deadline, too old, or overtaken by a price/flag/news change
  incomplete  published, but part of the analysis did not finish (solves cut short, challenger corroboration missing): do not act on it, run again (finished solves are cached)
  provisional published with a qualification (squad not re-verified, replay, data caveat): usable only with the stated caveat
  verified    complete, legal, current and with no qualification
  none        no recommendation exists yet
"""
from __future__ import annotations

import re
from datetime import UTC, datetime

MAX_AGE_H = 6.0
CLOSE_H, CLOSE_AGE_H = 3.0, 2.0  # inside three hours of the deadline anything older than two hours is stale
INCOMPLETE = re.compile(r"did not finish|did not fit the time budget|could not be solved|incomplete|ran out of time|solves? (were|was) (cut|repeated)", re.I)
LABEL = {"verified": "FULLY VERIFIED", "provisional": "PROVISIONAL", "stale": "STALE", "failed": "FAILED ANALYSIS", "incomplete": "INCOMPLETE ANALYSIS", "none": "NO RECOMMENDATION"}


def _t(s: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(s) if s else None
    except ValueError:
        return None


def classify(rec: dict | None, status: dict | None = None, health: dict | None = None, now: datetime | None = None, *, next_event: int | None = None, changes: list[str] | None = None,
             max_age_h: float = MAX_AGE_H) -> dict:
    now = now or datetime.now(UTC)
    status, health, changes = status or {}, health or {}, changes or []
    run_state = status.get("state")
    out = {"state": "none", "label": LABEL["none"], "actionable": False, "reasons": [], "age_h": None, "hours_to_deadline": None, "event": None, "running": run_state == "running"}
    failed_at = _t(status.get("updated")) if run_state in ("failed", "cancelled") else None
    if health.get("state") == "failing" and _t(health.get("last_failed")):
        failed_at = max(filter(None, [failed_at, _t(health.get("last_failed"))]))
    if rec is None:
        if failed_at:
            return {**out, "state": "failed", "label": LABEL["failed"], "reasons": [f"The analysis failed and no recommendation exists yet: {status.get('message') or health.get('message') or 'see the run log'}."]}
        return {**out, "reasons": ["No recommendation has been published yet."]}
    gen = _t(rec.get("generated_at")) or _t(rec.get("data_fetched_at"))
    fetched = _t(rec.get("data_fetched_at")) or gen
    deadline = _t(rec.get("deadline"))
    age = (now - fetched).total_seconds() / 3600 if fetched else None
    left = (deadline - now).total_seconds() / 3600 if deadline else None
    out.update(age_h=age, hours_to_deadline=left, event=rec.get("event"))
    if failed_at and gen and failed_at > gen:
        n = int(health.get("consecutive_failures", 0))
        return {**out, "state": "failed", "label": LABEL["failed"], "reasons": [f"The latest analysis failed ({status.get('message') or health.get('message') or 'see the run log'})"
                                                                             + (f"; {n} identical failures in a row" if n > 1 else "")
                                                                             + f". The recommendation below is from {gen:%a %d %b %H:%M UTC} and is NOT current."]}
    if rec.get("status") not in ("verified", "qualified") or not rec.get("legality", {}).get("ok", True):
        return {**out, "state": "failed", "label": LABEL["failed"], "reasons": [f"The published record has status '{rec.get('status')}' or failed its legality check."]}
    stale: list[str] = []
    if next_event is not None and rec.get("event") != next_event:
        stale.append(f"It is for GW{rec.get('event')}; the next gameweek is GW{next_event}.")
    if left is not None and left <= 0:
        stale.append(f"The deadline of GW{rec.get('event')} has passed.")
    if age is not None and (age > max_age_h or (left is not None and left < CLOSE_H and age > CLOSE_AGE_H)):
        stale.append(f"The data are {age:.1f} h old.")
    if changes:
        stale.append("Since it was made: " + "; ".join(changes[:4]) + ".")
    if stale:
        return {**out, "state": "stale", "label": LABEL["stale"], "reasons": [*stale, "Run the analysis again before acting."]}
    s = rec.get("solver", {}) or {}
    warns = [w for w in rec.get("warnings", []) if INCOMPLETE.search(w)]
    if rec.get("status") == "qualified" and (s.get("errors") or s.get("skipped_deadline") or warns):
        bits = ([f"{s['errors']} solve(s) failed"] if s.get("errors") else []) + ([f"{s['skipped_deadline']} solve(s) cut by the time budget"] if s.get("skipped_deadline") else []) + warns[:2]
        return {**out, "state": "incomplete", "label": LABEL["incomplete"], "reasons": ["Part of the analysis did not finish: " + "; ".join(bits) + ". Run again: finished solves are cached, so the repeat computes only what was cut."]}
    if rec.get("status") == "qualified":
        return {**out, "state": "provisional", "label": LABEL["provisional"], "actionable": True, "reasons": rec.get("warnings", [])[:3] or ["Published with a qualification."]}
    return {**out, "state": "verified", "label": LABEL["verified"], "actionable": True, "reasons": [f"Complete, legal and current ({age:.1f} h old, {left:.1f} h to the deadline)." if age is not None and left is not None else "Complete and legal."]}
