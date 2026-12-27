"""Scheduled background preparation (the existing hourly decision agent calls this): run the engine when the next deadline is near and the published recommendation is missing, old or overtaken
by a material change, so that pressing the button on deadline day mostly hits the solve cache. Never raises; never runs unplugged below MIN_BATTERY."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elitefpl import config
from elitefpl.decision.common import power_state
from elitefpl.engine import publish as PUB
from elitefpl.engine import run as R

WINDOW_H = (0.75, 30.0)  # run between 30 hours and 45 minutes before a deadline
MAX_AGE_H = 6.0  # refresh an older recommendation even without a detected change
MIN_BATTERY = 40


def material_changes(rec: dict, live_boot: dict) -> list[str]:
    """Price, status or news changes for any player in the published squads since its data were fetched."""
    el = {e["id"]: e for e in live_boot["elements"]}
    seen = {p["id"]: p for p in rec["team"]["xi"] + rec["team"]["bench"] + rec["squad_now"]}
    out = []
    for i, p in seen.items():
        e = el.get(i)
        if not e:
            continue
        if abs(e["now_cost"] / 10 - p["price"]) > 1e-9:
            out.append(f"{e['web_name']} price {p['price']:.1f} -> {e['now_cost'] / 10:.1f}")
        if e["status"] != "a" and e["status"] != p.get("status", "a"):
            out.append(f"{e['web_name']} {e.get('news') or e['status']}")
    return out


def due(now: datetime, deadline: datetime, rec: dict | None, changes: list[str]) -> tuple[bool, str]:
    left_h = (deadline - now) / timedelta(hours=1)
    if not WINDOW_H[0] <= left_h <= WINDOW_H[1]:
        return False, f"deadline in {left_h:.1f} h (window {WINDOW_H[0]}-{WINDOW_H[1]:.0f} h)"
    if rec is None:
        return True, "no published recommendation for this gameweek"
    age = (now - datetime.fromisoformat(rec["data_fetched_at"])) / timedelta(hours=1)
    if changes:
        return True, "material change: " + "; ".join(changes[:4])
    if rec.get("solver", {}).get("skipped_deadline"):  # finished solves are cached, so the repeat computes only what was cut
        return True, "the last run ran out of time before every solve finished"
    if age > MAX_AGE_H or (left_h < 3 and age > 2):
        return True, f"recommendation is {age:.1f} h old"
    return False, f"recommendation is current ({age:.1f} h old, no material change)"


def housekeeping(now: datetime, client=None) -> dict:
    """After a deadline: record what was actually played. Once a gameweek is final: score every recorded plan. Never raises."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.engine import prospective as PR

    try:
        root = R.record_root()
        if not root.exists():
            return {}
        client = client or FPLClient(cache_dir=R.engine_home() / "work" / "record")
        out = {"recorded_actual": PR.finalize(root, client, config.MANAGER_ID, now), "scored": PR.score(root, client)}
        return {**out, **({"horizon_scored": hz} if (hz := PR.score_horizon(root, client)) else {})}
    except Exception as err:  # noqa: BLE001 - scheduled code never raises
        return {"record_error": f"{type(err).__name__}: {err}"}


def tick(now: datetime | None = None, execute=None) -> dict:
    now = now or datetime.now(UTC)
    done = {k: v for k, v in housekeeping(now).items() if v}
    return {**_prepare(now, execute), **done}


def _prepare(now: datetime, execute=None) -> dict:
    try:
        from elitefpl.data.fpl_client import FPLClient
        from elitefpl.engine.collect import next_event

        boot = FPLClient(cache_dir=R.engine_home() / "work" / "live").bootstrap(force=True)
        event, deadline = next_event(boot, now)
        rec = PUB.latest(R.engine_root(), event=event)
        go, why = due(now, deadline, rec, material_changes(rec, boot) if rec else [])
        if not go:
            return {"idle": why, "event": event}
        pct, ac = power_state()
        if not ac and (pct is None or pct < MIN_BATTERY):
            return {"idle": f"due ({why}) but waiting for mains power (battery {pct}%)", "event": event}
        if R.read_status().get("state") == "running":
            return {"idle": "a run is already in progress", "event": event}
        rec = (execute or R.execute)()
        return {"ran": why, "event": event, "status": rec["status"], "seconds": rec["timings"]["total_s"]}
    except Exception as err:  # noqa: BLE001 - scheduled code never raises
        return {"error": f"{type(err).__name__}: {err}"}
