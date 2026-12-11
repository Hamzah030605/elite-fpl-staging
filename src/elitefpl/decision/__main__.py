"""``python -m elitefpl.decision run|refresh|status`` (also wired as ``elitefpl decide``)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime

from elitefpl.decision import orchestrator as O


def add_arguments(ap: argparse.ArgumentParser) -> None:
    sub = ap.add_subparsers(dest="action", required=True)
    r = sub.add_parser("run", help="full decision-selection pipeline on one frozen information set")
    r.add_argument("--event", type=int, default=None)
    r.add_argument("--stamp", default=None, help="shadow record to use (default: the latest valid one)")
    r.add_argument("--workers", type=int, default=3)
    r.add_argument("--no-wait-ac", action="store_true", help="do not wait for mains power before heavy stages")
    r.add_argument("--not-after", default=None, help="ISO time (UTC) after which no heavy stage starts")
    r.add_argument("--horizon", type=int, default=None)
    r.add_argument("--named", action="append", default=[], metavar="OUT:IN", help="exact transfers to evaluate, e.g. Gomez:Groß (repeatable)")
    f = sub.add_parser("refresh", help="reassess near the deadline, reusing every stage whose inputs did not materially change")
    f.add_argument("--event", type=int, default=None)
    f.add_argument("--budget-min", type=float, default=None)
    tk = sub.add_parser("tick", help="idempotent scheduler entry: start the weekly full pipeline when the deadline is 3-30 h away, on mains power, if no complete run exists")
    tk.add_argument("--workers", type=int, default=3)
    au = sub.add_parser("auto", help="scheduled reassessment: reuse, re-score stale plans, or run in full, whichever is sound in the time left; writes the report into the ledger only")
    au.add_argument("--event", type=int, default=None)
    au.add_argument("--workers", type=int, default=3)
    au.add_argument("--stamp", default=None, help="shadow record holding the freshest frozen information")
    au.add_argument("--notify", action="store_true", help="post a desktop notification when the recommendation is ready (best effort)")
    q = sub.add_parser("report", help="live verification, final report (docs/v8/GW<k>_FINAL_RECOMMENDATION.md) and sealed evidence for the latest complete run")
    q.add_argument("--event", type=int, default=None)
    q.add_argument("--run-id", default=None)
    vv = sub.add_parser("verify", help="re-hash the sealed stage files and the report of a run against its evidence index")
    vv.add_argument("--event", type=int, default=None)
    vv.add_argument("--run-id", default=None)
    sc = sub.add_parser("schedule", help="every execution time for the next gameweek, derived from the official deadline")
    sc.add_argument("--event", type=int, default=None)
    ka = sub.add_parser("keepawake", help="the dynamic keep-awake daemon (launchd KeepAlive); --once prints the current decision")
    ka.add_argument("--once", action="store_true")
    cv = sub.add_parser("coverage", help="did the latest run execute every applicable GW14 methodology step? (reads the sealed results)")
    cv.add_argument("--event", type=int, default=None)
    cv.add_argument("--run-id", default=None)
    s = sub.add_parser("status", help="what exists for a gameweek")
    s.add_argument("--event", type=int, default=None)


def _notify(s: dict, event: int) -> None:
    """Best-effort desktop notification (the scheduled agent runs in the user's session). Never raises."""
    import subprocess

    chg = "CHANGED: " if s.get("changed_since_previous") else ""
    msg = f"{chg}{('chip ' + s['chip'].upper()) if s['chip'] else 'no chip'}, {s['transfers'] or 'roll'}, captain {s['captain']} (vice {s['vice']}); {s['minutes_before_deadline']:.0f} min to the deadline; checks {'pass' if s['verify_all_ok'] else 'FAIL'}"
    try:
        subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "FPL GW{event} recommendation ready"'], timeout=15, check=False, capture_output=True)  # noqa: S603, S607
    except Exception:  # noqa: BLE001, S110
        pass


def main(args) -> int:
    from elitefpl.forward.ledger import read_health

    event = getattr(args, "event", None) or int(read_health().get("next_event") or 0)
    if not event and args.action in ("run", "refresh", "auto", "report", "verify", "status", "coverage"):
        event = O.official_deadline()[0]
    if args.action == "run":
        named = tuple(tuple(x.split(":", 1)) for x in args.named)
        from elitefpl.forward.ledger import SnapshotBusy

        try:
            m = O.run(event, stamp=args.stamp, workers=args.workers, wait_ac=not args.no_wait_ac, horizon=args.horizon, named=named,
                      not_after=datetime.fromisoformat(args.not_after) if args.not_after else None)
        except SnapshotBusy:
            print(json.dumps({"skipped": "busy: another decision run is in progress"}))
            return 3
        print(json.dumps({k: v for k, v in m.items() if k in ("run_id", "complete", "shadow_record")} | {"stages": {s: v["status"] for s, v in m["stages"].items()}}, indent=1))
        return 0 if m["complete"] else 1
    if args.action == "refresh":
        print(json.dumps(O.refresh(event, budget_min=args.budget_min), indent=1, default=str))
        return 0
    if args.action == "keepawake":
        from datetime import UTC

        from elitefpl.decision import keepawake as K

        if args.once:
            o = K.observe()
            hold, why = K.decide_hold(datetime.now(UTC), o["deadline"], have_complete_run=o["have_complete_run"], on_ac=o["on_ac"], battery_pct=o["battery_pct"], job_running=o["job_running"])
            print(json.dumps({"hold": hold, "reason": why, **{k: str(v) for k, v in o.items()}}, indent=1))
            return 0
        K.run_daemon()
        return 0
    if args.action == "schedule":
        print(json.dumps(O.schedule(args.event or None), indent=1, ensure_ascii=False))
        return 0
    if args.action == "coverage":
        r = O.coverage(event, args.run_id)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    if args.action == "tick":
        print(json.dumps(O.tick(workers=args.workers), indent=1, default=str))
        return 0
    if args.action == "auto":
        from elitefpl.decision.common import decision_root
        from elitefpl.decision.report import finalize

        res = O.auto(event, workers=args.workers, stamp=args.stamp)
        if res.get("complete"):
            try:
                res["report"] = finalize(event, res["run_id"], doc=decision_root(event) / "runs" / res["run_id"] / f"GW{event}_FINAL_RECOMMENDATION.md")
                res["summary"] = res["report"]["summary"]
                if args.notify:
                    _notify(res["summary"], event)
            except Exception as err:  # noqa: BLE001 - the report is best effort here; the evidence is already sealed
                res["report_error"] = f"{type(err).__name__}: {err}"
        print(json.dumps(res, indent=1, default=str))
        return 0
    if args.action == "verify":
        from elitefpl.decision.report import verify_evidence

        r = verify_evidence(event, args.run_id)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    if args.action == "report":
        from elitefpl.decision.report import finalize

        print(json.dumps(finalize(event, args.run_id), indent=1))
        return 0
    print(json.dumps(O.status(event), indent=1))
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(prog="elitefpl.decision")
    add_arguments(p)
    raise SystemExit(main(p.parse_args()))
