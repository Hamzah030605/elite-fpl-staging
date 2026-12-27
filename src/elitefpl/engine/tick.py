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
        from elitefpl.engine import shadow as SH

        out = {"recorded_actual": PR.finalize(root, client, config.MANAGER_ID, now), "scored": PR.score(root, client), "shadow_scored": SH.score(root, client), "candidates_scored": PR.score_candidates(root, client)}
        return {**out, **({"horizon_scored": hz} if (hz := PR.score_horizon(root, client)) else {})}
    except Exception as err:  # noqa: BLE001 - scheduled code never raises
        return {"record_error": f"{type(err).__name__}: {err}"}


def prune_work(now: datetime, max_age_h: float = 36.0) -> int:
    """Remove scratch folders left behind by interrupted runs (a finished run deletes its own). Never touches the folder of a run that is alive."""
    import shutil
    import stat

    try:
        work = R.engine_home() / "work"
        live = R.read_status()
        keep = {live.get("run_id")} if live.get("state") == "running" else set()
        n = 0
        for d in work.glob("20*Z-*"):
            if d.name in keep or (now.timestamp() - d.stat().st_mtime) / 3600 < max_age_h:
                continue
            for p in [d, *d.rglob("*")]:
                try:
                    p.chmod(p.stat().st_mode | stat.S_IWUSR | (stat.S_IXUSR if p.is_dir() else 0))
                except OSError:
                    pass
            shutil.rmtree(d, ignore_errors=True)
            n += 1
        return n
    except Exception:  # noqa: BLE001 - scheduled code never raises
        return 0


def tick(now: datetime | None = None, execute=None) -> dict:
    now = now or datetime.now(UTC)
    done = {k: v for k, v in housekeeping(now).items() if v}
    if (pruned := prune_work(now)):
        done["pruned_scratch_runs"] = pruned
    return {**_prepare(now, execute), **done}


HUNG_FACTOR = 3.0  # a run alive for this many times its budget is hung: ask it to stop (it exits at its next checkpoint) and say so


def _prepare(now: datetime, execute=None) -> dict:
    event, hours_left = None, None
    try:
        from elitefpl.data.fpl_client import FPLClient
        from elitefpl.engine import health as H
        from elitefpl.engine import plan as P
        from elitefpl.engine.collect import next_event

        boot = FPLClient(cache_dir=R.engine_home() / "work" / "live").bootstrap(force=True)
        event, deadline = next_event(boot, now)
        hours_left = (deadline - now) / timedelta(hours=1)
        rec = PUB.latest(R.engine_root(), event=event)
        health = H.read()
        go, why = due(now, deadline, rec, material_changes(rec, boot) if rec else [])
        if not go and health.get("state") == "failing" and WINDOW_H[0] <= hours_left <= WINDOW_H[1]:
            go, why = True, f"the last run failed ({health.get('consecutive_failures')} in a row): the recommendation on screen is not current"
        if not go:
            return {"idle": why, "event": event}
        status = R.read_status()
        if status.get("state") == "running":
            if float(status.get("elapsed_s", 0)) > HUNG_FACTOR * float(status.get("budget_s", 600)):
                (R.engine_home() / "cancel").write_text(str(status.get("run_id")))
                H.record_failure(f"the run {status.get('run_id')} was still running after {status.get('elapsed_s')} s (budget {status.get('budget_s')} s): asked it to stop", event=event, now=now, hours_left=hours_left)
                return {"idle": "a hung run was asked to stop", "event": event}
            return {"idle": "a run is already in progress", "event": event}
        pct, ac = power_state()
        if not ac and (pct is None or pct < MIN_BATTERY):
            reason = f"due ({why}) but waiting for mains power (battery {pct}%)"
            H.record_waiting(reason, event=event, now=now, hours_left=hours_left)
            return {"idle": reason, "event": event}
        H.clear_waiting()
        ok, why_not = H.retry_allowed(health, now, hours_left)
        if not ok:
            return {"idle": why_not, "event": event}
        cold = H.strategy(health) == "cold"
        rec = (execute or R.execute)(P.Settings(extra={"cold": True})) if cold else (execute or R.execute)()
        return {"ran": why, "event": event, "status": rec["status"], "seconds": rec["timings"]["total_s"], **({"strategy": "cold"} if cold else {})}
    except Exception as err:  # noqa: BLE001 - scheduled code never raises
        if getattr(err, "health_recorded", False):  # execute() has already counted it
            from elitefpl.engine import health as H

            n = H.read().get("consecutive_failures")
        else:
            from elitefpl.engine import health as H

            n = H.record_failure(f"{type(err).__name__}: {err}", event=event, now=now, hours_left=hours_left).get("consecutive_failures")
        return {"error": f"{type(err).__name__}: {err}", "consecutive_failures": n, "event": event}
