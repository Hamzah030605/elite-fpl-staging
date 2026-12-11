"""Command line interface.

    elitefpl run        # refresh data, project, optimise, validate, write report
    elitefpl report     # rebuild the Markdown report from the latest run
    elitefpl alerts     # diff the latest two runs (injuries, prices, fixtures)
    elitefpl backtest   # walk-forward backtest (multi-season)
    elitefpl dashboard  # launch the Streamlit app
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys

from elitefpl import config


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(level=logging.INFO if verbose else logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def cmd_run(args) -> int:
    from elitefpl.alerts import detect_changes
    from elitefpl.pipeline import run
    from elitefpl.reports.report import write_report

    summary = run(entry_id=args.entry, horizon=args.horizon, force=args.force, parallel=not args.serial,
                  chip_search=not args.no_chip_schedule, challenger=args.challenger or None)
    alerts = detect_changes()
    sens = None
    stale = config.PROCESSED_DIR / "latest" / "sensitivity.json"
    if args.sensitivity:
        try:
            sens = _run_sensitivity(args.sensitivity)
        except Exception as err:  # noqa: BLE001 - the report must still be written next to the new summary
            print(f"robustness analysis failed ({type(err).__name__}: {err}); report written without it")
            if stale.exists():
                stale.unlink()
    elif stale.exists():
        stale.unlink()  # never show robustness results from an earlier run next to new plans
    path = write_report(alerts=alerts, sensitivity=sens)
    bad = {k: v for k, v in summary["validation"].items() if not v["ok"]}
    print(f"report written to {path}")
    if bad:
        print("VALIDATION FAILURES:", json.dumps(bad, indent=2))
        return 2
    return 0


def _run_sensitivity(n: int) -> dict:
    from elitefpl.data.ingest import fetch_snapshot
    from elitefpl.data.myteam import load_squad_state
    from elitefpl.models.learned import apply_ensemble
    from elitefpl.models.xp import project
    from elitefpl.optimise.sensitivity import run_sensitivity

    snap = fetch_snapshot()
    state = load_squad_state(config.MANAGER_ID, bootstrap=snap.bootstrap)
    proj = apply_ensemble(project(snap, horizon=11), snap)
    r = run_sensitivity(proj, state, snap.bootstrap, horizon=5, n=n)
    out = {"n": r.n, "n_requested": r.n_requested, "n_failed": r.n_failed, "failures": r.failures or [],
           "in_freq": r.in_freq.to_dict(), "out_freq": r.out_freq.to_dict(),
           "captain_freq": r.captain_freq.to_dict(), "moves": r.move_freq.to_dict(orient="records")}
    (config.PROCESSED_DIR / "latest" / "sensitivity.json").write_text(json.dumps(out, indent=2))
    return out


def cmd_report(args) -> int:
    from elitefpl.reports.report import write_report

    sens_path = config.PROCESSED_DIR / "latest" / "sensitivity.json"
    sens = json.loads(sens_path.read_text()) if sens_path.exists() else None
    print(write_report(sensitivity=sens))
    return 0


def cmd_alerts(args) -> int:
    from elitefpl.alerts import detect_changes

    for a in detect_changes():
        print("-", a)
    return 0


def cmd_backtest(args) -> int:
    from elitefpl.backtest.engine import main as bt_main

    return bt_main(seasons=args.seasons, quick=args.quick)


def cmd_dashboard(args) -> int:
    app = config.PROJECT_ROOT / "src" / "elitefpl" / "app" / "dashboard.py"
    return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app), "--server.port", str(args.port)])


def cmd_snapshot(args) -> int:
    """Idempotent scheduled snapshot: news, availability, prices, fixtures, squad state; deadline-time snapshots near a deadline."""
    from elitefpl.forward.ledger import snapshot_job

    res = snapshot_job(watch_only=args.deadline_watch)
    print(json.dumps(res, default=str))
    return 1 if "error" in res else 0


def cmd_shadow(args) -> int:
    from elitefpl.forward import shadow

    if args.action == "run":
        res = shadow.run_shadow(only=tuple(args.only.split(",")))
        print(json.dumps({k: v for k, v in res.items() if k != "staging_provenance"}, indent=2, default=str))
        return 0 if all(s["returncode"] == 0 for s in res["sides"].values()) else 1
    if args.action == "score":
        print(json.dumps(shadow.score_shadow(args.event), indent=2, default=str))
        print(json.dumps(shadow.cumulative(), indent=2, default=str))
        return 0
    print(json.dumps(shadow.cumulative(), indent=2, default=str))
    return 0


def cmd_decide(args) -> int:
    """Full decision-selection pipeline (read-only): ``elitefpl decide run|refresh|report|status``; see elitefpl/decision/orchestrator.py."""
    from elitefpl.decision.__main__ import main as decide_main

    return decide_main(args)


def cmd_candidates(args) -> int:
    from elitefpl.forward import candidates

    if args.action == "run":
        print(json.dumps(candidates.run_candidates(), indent=2, default=str))
    elif args.action == "score":
        print(json.dumps(candidates.score_candidates(args.event), indent=2, default=str))
        print(json.dumps(candidates.cumulative_candidates(), indent=2, default=str))
    else:
        print(json.dumps(candidates.cumulative_candidates(), indent=2, default=str))
    return 0


def cmd_predeadline(args) -> int:
    from elitefpl.forward.predeadline import run_if_due

    res = run_if_due()
    print(json.dumps(res, default=str))
    return 1 if "error" in res else 0


def cmd_challenger(args) -> int:
    from elitefpl.experiments import challenger as CH

    if args.action == "train":
        t0 = __import__("time").time()
        b = CH.fit()
        print(json.dumps({"saved": CH.save(b), "version": b.version, "definition_hash": b.definition_hash, "training_rows": b.training_rows, "trained_through_event": b.trained_through_event,
                          "seconds": round(__import__("time").time() - t0)}, indent=2))
    else:
        b = CH.load()
        print(json.dumps({"version": b.version, "definition_hash": b.definition_hash, "trained_at": b.trained_at, "training_rows": b.training_rows, "trained_through_event": b.trained_through_event}, indent=2))
    return 0


def cmd_confidence(args) -> int:
    from elitefpl.forward import confidence_report as cr

    print(json.dumps(cr.train_confidence() if args.action == "train" else cr.report(args.event or None), indent=2, default=str))
    return 0


def cmd_ledger(args) -> int:
    from elitefpl.forward.ledger import list_runs, read_health, score_event, storage_report, verify_ledger

    if args.verify:
        print(json.dumps(verify_ledger(), indent=2))
    elif args.health:
        print(json.dumps({**read_health(), "storage": storage_report()}, indent=2, default=str))
    elif args.event:
        print(json.dumps(score_event(args.event), indent=2))
    else:
        for r in list_runs():
            print(r)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="elitefpl")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="refresh + project + optimise + report")
    r.add_argument("--entry", type=int, default=config.MANAGER_ID)
    r.add_argument("--horizon", type=int, default=11)
    r.add_argument("--force", action="store_true", help="bypass HTTP cache")
    r.add_argument("--serial", action="store_true", help="solve sequentially")
    r.add_argument("--sensitivity", type=int, default=0, help="number of perturbed re-solves (0 = skip)")
    r.add_argument("--challenger", default="", help="also solve the plans for a versioned challenger forecast (D4); recorded under summary['challenger']")
    r.add_argument("--no-chip-schedule", action="store_true", help="skip the fixed-week chip schedule search (~5 min)")
    r.set_defaults(func=cmd_run)
    sub.add_parser("report").set_defaults(func=cmd_report)
    sub.add_parser("alerts").set_defaults(func=cmd_alerts)
    b = sub.add_parser("backtest")
    b.add_argument("--seasons", nargs="*", default=None)
    b.add_argument("--quick", action="store_true")
    b.set_defaults(func=cmd_backtest)
    sh = sub.add_parser("shadow", help="run production and staging side by side from one frozen information set; score and compare")
    sh.add_argument("action", choices=["run", "score", "report"])
    sh.add_argument("--event", type=int, default=0)
    sh.add_argument("--only", default="production,staging")
    sh.set_defaults(func=cmd_shadow)
    sub.add_parser("predeadline", help="opt-in: shadow run + candidate archive when the next deadline is 3-8 hours away (idempotent)").set_defaults(func=cmd_predeadline)
    ch = sub.add_parser("challenger", help="train or inspect the frozen, versioned challenger bundle (staging only)")
    ch.add_argument("action", choices=["train", "info"])
    ch.set_defaults(func=cmd_challenger)
    cf = sub.add_parser("confidence", help="decision confidence (train the model once; then report for the current gameweek from archived artefacts)")
    cf.add_argument("action", choices=["train", "report"])
    cf.add_argument("--event", type=int, default=0)
    cf.set_defaults(func=cmd_confidence)
    cd = sub.add_parser("candidates", help="archive the Stage 2 candidate forecasts for the next gameweek (forecasts only); score them later")
    cd.add_argument("action", choices=["run", "score", "report"])
    cd.add_argument("--event", type=int, default=0)
    cd.set_defaults(func=cmd_candidates)
    dc = sub.add_parser("decide", help="full decision-selection pipeline for the next gameweek (read-only): chip study, first actions, horizons, robustness, report")
    from elitefpl.decision.__main__ import add_arguments as _decide_args

    _decide_args(dc)
    dc.set_defaults(func=cmd_decide)
    sn = sub.add_parser("snapshot", help="archive news/prices/fixtures/squad state to the forward-test ledger (schedulable)")
    sn.add_argument("--deadline-watch", action="store_true", help="cheap 5-minute check; captures only within 20 minutes of a deadline")
    sn.set_defaults(func=cmd_snapshot)
    lg = sub.add_parser("ledger", help="list archived runs, or score one finished gameweek")
    lg.add_argument("--event", type=int, default=0)
    lg.add_argument("--verify", action="store_true", help="re-hash all archives against their manifests")
    lg.add_argument("--health", action="store_true", help="last success/failure and storage report")
    lg.set_defaults(func=cmd_ledger)
    d = sub.add_parser("dashboard")
    d.add_argument("--port", type=int, default=8501)
    d.set_defaults(func=cmd_dashboard)
    args = p.parse_args(argv)
    _setup_logging(args.verbose)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
