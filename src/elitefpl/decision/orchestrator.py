"""The weekly decision orchestrator (read-only with respect to FPL; nothing here authenticates, transfers or plays a chip).

    elitefpl decide run      [--event K] [--stamp S] [--no-wait-ac] [--not-after ISO] [--workers N]    full decision-selection pipeline on one frozen information set
    elitefpl decide refresh  [--event K] [--budget-min M]                                               reassess: reuse every stage whose inputs did not materially change
    elitefpl decide status   [--event K]                                                                what exists, what is stale

Standard forecast pipeline (``run`` / ``shadow run`` / ``candidates run`` / ``predeadline``) versus full decision-selection pipeline (this module): the former produces forecasts and one plan
per horizon; the latter reproduces everything that selected the GW14 Free Hit squad (chip study under control and D4 with bounds, enumeration of first actions, horizons with continuation
scenarios, robustness, automatic substitutions, captaincy and bench, late-news sensitivity, live verification, report, immutable evidence).

Every stage result is content-addressed (``decision/GW<k>/stages/<stage>-<signature>``) and read-only; a stage is recomputed only when its signature changes: frozen information, the stage's
parameters, the code and frozen-model fingerprints, and the signatures of its upstream stages. Heavy stages wait for mains power and never start after ``--not-after``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from elitefpl import config
from elitefpl.decision import PIPELINE_VERSION
from elitefpl.decision.common import (
    StageStore,
    code_fingerprint,
    decision_root,
    ensure_workdir,
    frozen_hash,
    jdump,
    pick_shadow_record,
    power_state,
    sha256_file,
    sig_of,
    stamp_now,
    wait_for_ac,
)

# stage -> (dependencies, heavy, timeout seconds, needs the frozen data directory)
STAGES: dict[str, tuple[list[str], bool, int, bool]] = {
    "frozen": ([], False, 300, False),
    "engines": (["frozen"], True, 1800, True),
    "chipstudy_control": (["engines"], True, 7200, True),
    "chipstudy_d4": (["engines"], True, 7200, True),
    "actions_control": (["engines", "chipstudy_control"], True, 5400, False),
    "actions_d4": (["engines", "chipstudy_d4"], True, 5400, False),
    "horizons": (["engines", "actions_control", "actions_d4"], False, 900, False),
    "robust": (["engines", "chipstudy_control", "actions_control", "actions_d4"], True, 3600, False),
    "autosub": (["engines", "actions_control", "actions_d4", "robust"], False, 1800, False),
    "latenews": (["engines", "actions_control", "actions_d4", "robust", "horizons"], False, 900, False),
    "decision": (["engines", "chipstudy_control", "chipstudy_d4", "actions_control", "actions_d4", "horizons", "autosub", "latenews", "robust"], False, 900, False),
}
ORDER = list(STAGES)
STALE_REUSABLE = ("chipstudy_control", "chipstudy_d4", "actions_control", "actions_d4", "robust")  # solver stages that may be reused stale when there is no time to recompute them
RUNNER = "elitefpl.decision.run_stage"


def log_line(msg: str, path: Path | None = None) -> None:
    line = f"{datetime.now(UTC).strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    if path:
        with open(path, "a") as f:
            f.write(line + "\n")


def stage_params(stage: str, event: int, horizon: int, workers: int, named) -> dict:
    p = {"horizon": horizon, "workers": workers}
    if stage.startswith("actions"):
        p["named_transfers"] = [list(x) for x in named]
    return p


def stage_code_sha(stage: str) -> str:
    """Hash of the source this stage executes (its own functions and helper modules), so that editing a later stage never invalidates expensive upstream results."""
    import inspect

    from elitefpl.decision import engines as E
    from elitefpl.decision import evalx as X
    from elitefpl.decision import solve as S
    from elitefpl.decision import stages_a as A
    from elitefpl.decision import stages_b as B

    h2 = config.PROJECT_ROOT / "scripts" / "v7" / "h2_chip_first_action.py"
    h2r = config.PROJECT_ROOT / "scripts" / "v7" / "h2_report.py"
    objs = {"frozen": [A.stage_frozen], "engines": [A.stage_engines, E.build, E._checks], "chipstudy": [A.stage_chipstudy, A.chip_horizon, h2.read_text()],
            "actions": [A.stage_actions, A.candidate_transfers, S, X.best_xi], "robust": [B.stage_robust, B.established, S, X, B.horizons], "horizons": [B.stage_horizons, B.collect_plans, B.first_week, B.family, B.horizons, X],
            "autosub": [B.stage_autosub, B.finalists, X, B.family], "latenews": [B.stage_latenews, B.finalists, X], "decision": [B.stage_decision, h2r.read_text(), X]}[stage.split("_")[0]]
    return sig_of(*[o if isinstance(o, str) else inspect.getsource(o) for o in objs])


def stage_sig(stage: str, fhash: str, params: dict, dep_sigs: dict[str, str], code: dict) -> str:
    return sig_of(PIPELINE_VERSION, stage, fhash, params, dep_sigs, {"core": code["core_sha"], "stage_code": stage_code_sha(stage), "models": code["frozen_models"]})


def chip_horizon_from_state(event: int) -> int:
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state
    from elitefpl.decision.stages_a import chip_horizon

    c = FPLClient()
    boot = c.bootstrap(force=True)
    st = load_squad_state(config.MANAGER_ID, c, boot, force=True)
    return chip_horizon([{"available_now": x.available_now, "window": [x.start_event, x.stop_event]} for x in st.chips], event)


def run(*args, **kwargs) -> dict:
    """One decision run at a time per machine (file lock shared with ``tick``, ``auto`` and ``refresh``); see ``_run`` for the parameters."""
    from elitefpl.forward.ledger import _Lock

    with _Lock(".decision.lock"):
        return _run(*args, **kwargs)


def _run(event: int | None = None, *, stamp: str | None = None, workers: int = 3, wait_ac: bool = True, not_after: datetime | None = None, horizon: int | None = None,
         named=(), only: list[str] | None = None, tag: str | None = None, rec_override: Path | None = None, stale_from: dict | None = None) -> dict:
    """Run the pipeline up to the report on one frozen information set. Returns the run manifest (also written to the ledger).

    ``stale_from`` (a baseline run manifest) is the time-pressed fallback of the scheduled reassessment: the solver stages (chip studies, first actions, robustness) are NOT recomputed; their
    sealed plans from the baseline are re-scored under the new frozen information by the light stages, and every result says so (``stale_plans``)."""
    from elitefpl.forward.ledger import read_health

    event = event or int(read_health()["next_event"])
    rec = rec_override or pick_shadow_record(event, stamp)
    fhash = frozen_hash(rec)
    store = StageStore(event)
    root = decision_root(event)
    run_id = tag or stamp_now()
    run_dir = root / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    logp = run_dir / "run.log"
    L = lambda m: log_line(m, logp)  # noqa: E731
    code = code_fingerprint()
    h = horizon or chip_horizon_from_state(event)
    workdir = ensure_workdir(event, rec.name)
    bundle = workdir.parent / "bundle.pkl"
    L(f"decision run {run_id}: GW{event}, shadow record {rec.name}, frozen hash {fhash}, horizon {h}, power {power_state()}")
    manifest = {"pipeline": PIPELINE_VERSION, "run_id": run_id, "event": event, "shadow_record": rec.name, "frozen_hash": fhash, "horizon": h, "code": code, "started": datetime.now(UTC).isoformat(),
                "stages": {}, "complete": False, "stale_plans": bool(stale_from), "baseline_run": stale_from["run_id"] if stale_from else None,
                "named": [list(x) for x in named]}
    sigs: dict[str, str] = {}
    dirs: dict[str, Path] = {}
    blocked = False
    for stage in ORDER:
        deps, heavy, timeout, frozen_env = STAGES[stage]
        if only and stage not in only and not all(d in dirs for d in deps):
            continue
        params = stage_params(stage, event, h, workers, named)
        if stale_from and stage in STALE_REUSABLE and stale_from["stages"].get(stage, {}).get("path"):
            b = stale_from["stages"][stage]
            sigs[stage], dirs[stage] = b["signature"], Path(b["path"])
            manifest["stages"][stage] = {"status": "reused_stale", "signature": b["signature"], "path": b["path"], "from_run": stale_from["run_id"]}
            L(f"{stage}: reused from baseline {stale_from['run_id']} (stale plans: re-scored under the new information by the light stages)")
            continue
        if stale_from:
            params = {**params, "stale": True}
        sig = stage_sig(stage, fhash, params, {d: sigs[d] for d in deps if d in sigs}, code)
        sigs[stage] = sig
        if blocked or any(d not in dirs for d in deps):
            manifest["stages"][stage] = {"status": "blocked", "signature": sig}
            continue
        if store.has(stage, sig):
            dirs[stage] = store.path(stage, sig)
            manifest["stages"][stage] = {"status": "reused", "signature": sig, "path": str(dirs[stage])}
            L(f"{stage}: reused {sig}")
            continue
        if heavy and wait_ac and not wait_for_ac(not_after, log=L):
            manifest["stages"][stage] = {"status": "skipped_no_mains_power", "signature": sig}
            L(f"{stage}: SKIPPED, no mains power before the cut-off; the run is incomplete")
            blocked = True
            continue
        if heavy and not_after and datetime.now(UTC) >= not_after:
            manifest["stages"][stage] = {"status": "skipped_past_cutoff", "signature": sig}
            L(f"{stage}: SKIPPED, past the cut-off")
            blocked = True
            continue
        out = store.open(stage, sig)
        ctxj = {"event": event, "rec": str(rec), "fhash": fhash, "run_dir": str(run_dir), "stage_dirs": {d: str(dirs[d]) for d in deps}, "workdir": str(workdir), "bundle": str(bundle), "params": params}
        (out / "ctx.json").write_text(json.dumps(ctxj))
        env = {**os.environ, "PYTHONWARNINGS": "ignore", "PYTHONUNBUFFERED": "1"}
        if frozen_env:
            env["ELITEFPL_DATA_DIR"] = str(workdir)
        t0 = time.time()
        L(f"{stage}: running ({'heavy' if heavy else 'light'})")
        with open(out / "stage.log", "w") as lf:
            try:
                r = subprocess.run([sys.executable, "-m", RUNNER, stage, str(out)], stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=str(config.PROJECT_ROOT), timeout=timeout, check=False)  # noqa: S603
                rc = r.returncode
            except subprocess.TimeoutExpired:
                rc = -9
        secs = round(time.time() - t0, 1)
        if rc != 0 or not (out / "result.json").exists():
            manifest["stages"][stage] = {"status": "failed", "signature": sig, "returncode": rc, "seconds": secs, "log": str(out / "stage.log")}
            L(f"{stage}: FAILED (exit {rc}, {secs}s); see {out / 'stage.log'}")
            blocked = True
            continue
        store.seal(stage, sig, {"seconds": secs, "frozen_hash": fhash, "dep_signatures": {d: sigs[d] for d in deps}})
        dirs[stage] = store.path(stage, sig)
        manifest["stages"][stage] = {"status": "ran", "signature": sig, "seconds": secs, "path": str(dirs[stage])}
        L(f"{stage}: done in {secs}s")
    manifest["complete"] = all(manifest["stages"].get(s, {}).get("status") in ("ran", "reused", "reused_stale") for s in ORDER) if not only else False
    manifest["finished"] = datetime.now(UTC).isoformat()
    manifest["power_at_end"] = dict(zip(("battery_pct", "on_mains"), power_state(), strict=True))
    jdump(manifest, run_dir / "manifest.json")
    if manifest["complete"]:
        (root / "LATEST").write_text(run_id)
    return manifest


# ---------------------------------------------------------------------------------------------- reassessment
def status(event: int) -> dict:
    root = decision_root(event)
    runs = sorted((root / "runs").glob("*/manifest.json")) if (root / "runs").exists() else []
    latest = json.loads(runs[-1].read_text()) if runs else None
    return {"event": event, "runs": [r.parent.name for r in runs], "latest": None if not latest else {k: latest[k] for k in ("run_id", "shadow_record", "frozen_hash", "complete", "started", "finished")},
            "stages": None if not latest else {s: v["status"] for s, v in latest["stages"].items()}, "latest_pointer": (root / "LATEST").read_text() if (root / "LATEST").exists() else None}


def material_change_since(event: int, baseline_run: dict) -> list[dict]:
    """Compare the live public data with the baseline's frozen information on exactly the players that matter (squad, every plan's transfers, captains, top projections)."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.decision.common import frozen_cache_dir

    c = FPLClient()
    boot = c.bootstrap(force=True)
    frozen = json.loads((frozen_cache_dir(event, baseline_run["shadow_record"]) / "bootstrap-static.json").read_text())["data"]
    fel = {e["id"]: e for e in frozen["elements"]}
    rec = pick_shadow_record(event, baseline_run["shadow_record"])
    summ = json.loads((rec / "production" / "summary.json").read_text())
    import pandas as pd

    from elitefpl.forward.predeadline import watch_set

    pr = pd.read_parquet(rec / "production" / "projections.parquet")
    top = pr.nlargest(15, f"{event}_Pts")["player_id"].tolist()
    watch = watch_set(summ, top)
    out = []
    for e in boot["elements"]:
        f = fel.get(e["id"])
        if f is None or e["id"] not in watch:
            continue
        for key in ("status", "chance_of_playing_next_round", "now_cost"):
            if e.get(key) != f.get(key):
                out.append({"player": e["web_name"], "id": e["id"], "field": key, "frozen": f.get(key), "live": e.get(key)})
    ev = next(x for x in boot["events"] if x.get("is_next"))
    fev = next(x for x in frozen["events"] if x.get("is_next"))
    if ev["deadline_time"] != fev["deadline_time"]:
        out.append({"field": "deadline", "frozen": fev["deadline_time"], "live": ev["deadline_time"]})
    return out


def refresh(event: int | None = None, *, budget_min: float | None = None, workers: int = 3, wait_ac: bool = False) -> dict:
    """Reassess close to the deadline. With no material change since the baseline's freeze every stage is reused (cache hits) and only the live state, verification and report are redone.
    With a material change a new frozen set is required (``shadow run``); the heavy stages then recompute only if enough time remains, otherwise the baseline plans are re-scored under the
    new information (cheap stages) and the report says so."""
    from elitefpl.forward.ledger import read_health

    event = event or int(read_health()["next_event"])
    root = decision_root(event)
    if not (root / "LATEST").exists():
        return {"event": event, "action": "none", "reason": "no completed decision run to refresh; run `elitefpl decide run` first"}
    base = json.loads((root / "runs" / (root / "LATEST").read_text() / "manifest.json").read_text())
    changes = material_change_since(event, base)
    if not changes:
        m = run(event, stamp=base["shadow_record"], workers=workers, wait_ac=wait_ac, horizon=base["horizon"], named=baseline_named(base), tag=stamp_now() + "_refresh")
        return {"event": event, "action": "reused_all_heavy_stages" if m["complete"] else "incomplete", "material_changes": [], "run_id": m["run_id"], "reused": [s for s, v in m["stages"].items() if v["status"] == "reused"]}
    return {"event": event, "action": "material_change", "material_changes": changes, "next_step": "run `elitefpl shadow run`, then `elitefpl decide run` (heavy stages recompute) if time remains; else re-score under the new flags",
            "budget_min": budget_min, "baseline_run": base["run_id"]}


def baseline_named(base: dict) -> tuple:
    """The exact transfers a baseline run enumerated by name (they are part of its stage signature): a reassessment must repeat them to reuse its sealed results. Runs before the field existed used Gomez to Groß."""
    return tuple(tuple(x) for x in base.get("named", [["Gomez", "Groß"]]))


def official_deadline(max_age_h: float = 2.5) -> tuple[int, datetime, str]:
    """(next event, its deadline, source). The hourly snapshot copies the official API's deadline into the ledger health file; if that copy is older than ``max_age_h`` (the Mac was asleep) the live
    API is asked instead, so the schedule always follows the official deadline, including moved ones."""
    from elitefpl.forward.ledger import read_health

    h = read_health()
    last = h.get("last_success_at")
    if last and h.get("next_deadline") and datetime.now(UTC) - datetime.fromisoformat(last) < timedelta(hours=max_age_h):
        return int(h["next_event"]), datetime.fromisoformat(h["next_deadline"]), "ledger health (hourly snapshot of the official API)"
    try:
        from elitefpl.data.fpl_client import FPLClient

        boot = FPLClient().bootstrap(force=True)
        nxt = next(e for e in boot["events"] if e.get("is_next"))
        return int(nxt["id"]), datetime.fromisoformat(nxt["deadline_time"].replace("Z", "+00:00")), "live official API"
    except Exception:  # noqa: BLE001 - fall back to the (stale) health file rather than guess
        if h.get("next_deadline"):
            return int(h["next_event"]), datetime.fromisoformat(h["next_deadline"]), "ledger health (stale; the official API was unreachable)"
        raise


MIN_FULL_MIN = 110.0  # minutes the full solver pipeline needs on this machine (two H2 studies, two enumerations, robustness); below this a full run cannot finish


def full_baseline(root, base: dict | None) -> dict | None:
    """The last run whose solver stages were computed on its own information. A stale run borrows them from an older one and seals none under its own frozen hash, so treating it as the
    baseline made "nothing changed" recompute every heavy stage (the GW15 verification failure of 2026-12-12)."""
    seen = set()
    while base is not None and base.get("stale_plans") and base.get("baseline_run") and base["run_id"] not in seen:
        seen.add(base["run_id"])
        base = json.loads((root / "runs" / base["baseline_run"] / "manifest.json").read_text())
    return base


def auto(event: int | None = None, *, deadline: datetime | None = None, cutoff: datetime | None = None, workers: int = 3, stamp: str | None = None) -> dict:
    """Scheduled reassessment (called by the pre-deadline job, never raises). Chooses the cheapest sound path: (1) a complete baseline exists and nothing material changed -> reuse every stage;
    (2) a baseline exists, something changed, and there is not time for the solvers -> re-score the baseline plans under the new frozen set (stale plans, flagged); (3) no baseline and enough
    time -> the full pipeline (heavy stages never start after ``cutoff``); (4) otherwise nothing: the standard recommendation stands alone and the result says why."""

    try:
        ev0, dl0, _ = official_deadline()
        event = event or ev0
        deadline = deadline or dl0
        cutoff = cutoff or deadline - timedelta(minutes=40)
        left = (cutoff - datetime.now(UTC)) / timedelta(minutes=1)
        root = decision_root(event)
        base = json.loads((root / "runs" / (root / "LATEST").read_text().strip() / "manifest.json").read_text()) if (root / "LATEST").exists() else None
        base = full_baseline(root, base)
        if base is not None:
            changes = material_change_since(event, base)
            if not changes:
                m = run(event, stamp=base["shadow_record"], workers=workers, wait_ac=False, horizon=base["horizon"], named=baseline_named(base), tag=stamp_now() + "_auto_reuse")
                return {"event": event, "path": "reuse_all", "material_changes": [], "run_id": m["run_id"], "complete": m["complete"]}
            if left < MIN_FULL_MIN:
                m = run(event, stamp=stamp, workers=workers, wait_ac=False, horizon=base["horizon"], named=baseline_named(base), tag=stamp_now() + "_auto_stale", stale_from=base)
                return {"event": event, "path": "stale_plans_rescored", "material_changes": changes[:10], "run_id": m["run_id"], "complete": m["complete"], "minutes_to_cutoff": round(left)}
        if left >= MIN_FULL_MIN:
            m = run(event, stamp=stamp, workers=workers, wait_ac=False, not_after=cutoff - timedelta(minutes=30), tag=stamp_now() + "_auto_full")
            return {"event": event, "path": "full", "run_id": m["run_id"], "complete": m["complete"]}
        return {"event": event, "path": "none", "reason": f"no baseline decision run and only {left:.0f} minutes to the cut-off (a full run needs about {MIN_FULL_MIN:.0f}); the standard recommendation stands alone"}
    except Exception as err:  # noqa: BLE001 - scheduled code never raises
        return {"error": f"{type(err).__name__}: {err}"}


WINDOW_MIN_H, WINDOW_MAX_H = 3.0, 30.0  # the full pipeline starts when the deadline is between these many hours away: early enough to finish, late enough for settled information


def tick(now: datetime | None = None, *, workers: int = 3, legacy: bool = False) -> dict:
    """Idempotent scheduler entry (never raises): start the weekly full pipeline when the next deadline is 3-30 hours away, no complete run exists for the latest frozen set, and the Mac
    is on mains power (or has at least ``min_battery`` percent). A fresh standard run (``shadow run`` + ``candidates run``) is made first if the latest valid shadow record is older than
    four hours. One run at a time (file lock). Heavy stages never start later than 150 minutes before the deadline, so the scheduled pre-deadline heavy phase is never contended."""
    from elitefpl.forward.ledger import SnapshotBusy

    if not legacy:  # Stage 10: the scheduled background preparation is the one-click engine; the long evidence pipeline stays available as `elitefpl decide run`
        from elitefpl.engine.tick import tick as engine_tick

        return engine_tick(now)
    try:
        now = now or datetime.now(UTC)
        try:
            event, deadline, _src = official_deadline()
        except Exception:  # noqa: BLE001
            return {"idle": "no deadline known (run `elitefpl snapshot` first)"}
        left_h = (deadline - now) / timedelta(hours=1)
        if not WINDOW_MIN_H <= left_h <= WINDOW_MAX_H:
            return {"idle": f"deadline in {left_h:.1f} h (window {WINDOW_MIN_H:.0f}-{WINDOW_MAX_H:.0f} h)", "event": event}
        pct, ac = power_state()
        if not ac:  # the full pipeline is heavy compute: mains power only (battery safeguard)
            return {"idle": f"waiting for mains power (battery {pct}%)", "event": event}
        root = decision_root(event)
        if True:
            from elitefpl.decision.common import shadow_records

            recs = shadow_records(event)
            fresh = None
            for r in reversed(recs):
                rec = json.loads((r / "record.json").read_text())
                if rec.get("identical_information"):
                    age_h = (now - datetime.fromisoformat(rec["frozen_at"])) / timedelta(hours=1)
                    if age_h <= 4.0:
                        fresh = r
                    break
            if (root / "LATEST").exists():
                last = json.loads((root / "runs" / (root / "LATEST").read_text().strip() / "manifest.json").read_text())
                if fresh is None or last["shadow_record"] == fresh.name:
                    return {"idle": "a complete decision run exists for the latest frozen information", "event": event, "run_id": last["run_id"]}
            if fresh is None:
                for sub in ("shadow", "candidates"):
                    subprocess.run([sys.executable, "-m", "elitefpl.cli", sub, "run"], cwd=str(config.PROJECT_ROOT), check=False, timeout=3600)  # noqa: S603
                fresh = pick_shadow_record(event)
            m = run(event, stamp=fresh.name, workers=workers, wait_ac=True, not_after=deadline - timedelta(minutes=150), tag=stamp_now() + "_tick")
            return {"event": event, "path": "full", "run_id": m["run_id"], "complete": m["complete"]}
    except SnapshotBusy:
        return {"skipped": "busy: another decision run is in progress"}
    except Exception as err:  # noqa: BLE001
        return {"error": f"{type(err).__name__}: {err}"}


def schedule(event: int | None = None, deadline: datetime | None = None) -> dict:
    """Every execution time for one gameweek, derived from the official deadline (nothing is a fixed weekday or clock time)."""
    ev, dl, src = official_deadline()
    event, deadline = event or ev, deadline or dl
    local = lambda d: d.astimezone().strftime("%a %d %b %H:%M %Z")  # noqa: E731
    five = lambda d: d + timedelta(minutes=(-d.minute) % 5, seconds=-d.second, microseconds=-d.microsecond)  # noqa: E731  (the launchd agents fire on the 5-minute grid)
    m = lambda x: deadline - timedelta(minutes=x)  # noqa: E731
    rows = {
        "official_deadline": deadline, "deadline_source": src,
        "day_ahead_window_opens (decide tick, mains power only)": deadline - timedelta(hours=30),
        "day_ahead_window_closes": deadline - timedelta(hours=3), "day_ahead_latest_heavy_stage_start": m(150),
        "keep_awake_day_ahead_hold (mains power, until a complete run exists)": deadline - timedelta(hours=30),
        "keep_awake_on_mains_power": f"{local(deadline - timedelta(hours=12))} to {local(deadline + timedelta(minutes=10))} (12 h before the deadline; on battery only {local(m(150))} onward and only above 25%)",
        "predeadline_heavy_phase_first_tick": five(m(125)), "predeadline_heavy_phase_last_start": m(60), "predeadline_heavy_hard_cutoff": m(40),
        "decision_reassessment_after_heavy_phase (hook, reuse or stale re-score)": "right after the standard heavy run, about 10-12 minutes after its first tick",
        "decision_verification_phase (final recommendation delivered)": f"{local(five(m(45)))} to {local(m(30))}", "final_refresh_phase (late-news alert)": f"{local(five(m(25)))} to {local(m(6))}",
        "recommendation_delivery_target": f"final recommendation at or before {local(m(30))}, never later than {local(m(20))} (20 minutes before the deadline)",
    }
    return {"event": event, **{k: (local(v) + "  (" + v.astimezone(UTC).strftime("%H:%M UTC") + ")" if isinstance(v, datetime) else v) for k, v in rows.items()}}


def coverage(event: int, run_id: str | None = None) -> dict:
    """Did the run execute every applicable GW14 methodology step, automatically? Checks the sealed results of a run, not the code."""
    import pandas as pd

    from elitefpl.decision.evalx import NATIVE

    root = decision_root(event)
    run_id = run_id or (root / "LATEST").read_text().strip()
    m = json.loads((root / "runs" / run_id / "manifest.json").read_text())
    path = lambda s: Path(m["stages"][s]["path"])  # noqa: E731
    rj = lambda s, n="result.json": json.loads((path(s) / n).read_text())  # noqa: E731
    checks: list[dict] = []

    def chk(step: str, ok: bool, detail: str = "") -> None:
        checks.append({"step": step, "ok": bool(ok), "detail": detail})

    for s in ORDER:
        chk(f"stage {s} executed or reused by signature", m["stages"].get(s, {}).get("status") in ("ran", "reused", "reused_stale"), m["stages"].get(s, {}).get("status", "missing"))
    eng = pd.read_parquet(path("engines") / "engines.parquet")
    first = eng[eng.t == event]
    chk("engine matrix has every engine with forecasts for the gameweek (control, structural, ridge, A1, D4, D5, D6)", all(c in first and first[c].notna().any() for c in NATIVE), str([c for c in NATIVE if c not in first or first[c].isna().all()]))
    for e in ("control", "d4"):
        h2 = rj(f"chipstudy_{e}", "h2.json")
        chk(f"H2 chip study ({e}) solved every available first action with bounds", "none" in h2["actions"] and all("upper_bound_of_solved_set" in v for v in h2["actions"].values()), str(sorted(h2["actions"])))
        a = rj(f"actions_{e}")
        ids = [r["id"] for r in a["results"] if "objective" in r]
        chk(f"first-action enumeration ({e}): roll, best 1-3 transfers, forced outs, exact swaps", all(f"{e}|best{i}" in ids for i in range(4)) and sum("|out:" in i for i in ids) >= 11 and any("|swap:" in i for i in ids), f"{len(ids)} solved")
    rb = rj("robust")
    rids = [r["id"] for r in rb["solves"] if "objective" in r]
    chk("consensus candidate generation (average of control and D4; control + D4 + ridge)", any(i.endswith(":avg") for i in rids) and any(i.endswith(":cons3") for i in rids), f"{len(rids)} robustness solves")
    chk("structural-only and ridge-only (fixture-driven vs form-driven) candidates", any(i.endswith(":struct") for i in rids) and any(i.endswith(":ridge") for i in rids))
    chk("retain-established and exclusion variants", any("retain-established" in i for i in rids) or not any(i.startswith("robust|wc") for i in rids), "")
    hz = rj("horizons")
    chk("cross-model evaluation (every plan under every engine, four horizons)", all(len(p["by_engine"]) >= 9 and len(p["by_engine"]["control"]) == 4 for p in hz["plans"]), f"{len(hz['plans'])} plans")
    au = rj("autosub")
    chk("auto-substitution analysis (both no-play rates, both engines, minutes shock) for every finalist", all(all(k in f["by"] for k in ("control@1.0", "d4@1.0", "control@0.5", "d4@0.5", "control@1.0,minutes-10")) for f in au["finalists"]), f"{len(au['finalists'])} finalists")
    ln = rj("latenews")
    chk("late-team-news sensitivity (each important player ruled out, per family) and the Triple Captain timing test", len(ln["scenarios"]) >= 10 and "tc_timing" in ln, f"{len(ln['scenarios'])} scenarios")
    d = rj("decision")
    chk("selection rules applied to a pool of eligible candidates, with sensitivity and uncertainty ledger", d["selection"]["pool_size"] >= 1 and "uncertainty_ledger" in d and "sensitivity_to_reference" in d["selection"], f"pool {d['selection']['pool_size']}")
    f = d["final"]
    chk("final team: legal XI, ordered bench, captain and vice differ", len(f["xi"]) == 11 and len(f["bench"]) == 4 and f["captain"] != f["vice"])
    ev = root / "evidence" / run_id
    chk("live verification and sealed evidence exist for the run", (ev / "verify.json").exists() and (ev / "evidence_index.json").exists(), str(ev))
    return {"event": event, "run_id": run_id, "checks": checks, "ok": all(c["ok"] for c in checks), "failed": [c["step"] for c in checks if not c["ok"]]}


def sha_of_stage_dir(p: Path) -> dict:
    return {f.name: sha256_file(f) for f in sorted(p.iterdir()) if f.is_file() and f.name != "DONE"}


def deadline_budget(event: int) -> float:
    from elitefpl.forward.ledger import read_health

    h = read_health()
    return (datetime.fromisoformat(h["next_deadline"]) - datetime.now(UTC)) / timedelta(minutes=1)
