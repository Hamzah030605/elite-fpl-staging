"""The one-click run: collect -> forecast -> screen -> confirm -> candidates -> evaluate -> review -> publish, inside one wall-clock budget.

Nothing here talks to the FPL account: public endpoints only, output is a recommendation the owner applies by hand.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time
import traceback
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from elitefpl import config
from elitefpl.decision.common import power_state
from elitefpl.engine import ENGINE_VERSION
from elitefpl.engine import collect as COL
from elitefpl.engine import evaluate as EV
from elitefpl.engine import health as HEALTH
from elitefpl.engine import investigate as INV
from elitefpl.engine import news as NEWS
from elitefpl.engine import plan as P
from elitefpl.engine import prospective as PR
from elitefpl.engine import publish as PUB
from elitefpl.engine import review as REV
from elitefpl.engine import shadow as SHADOW
from elitefpl.engine import sufficiency as SUFF
from elitefpl.engine import suspension_tree as STREE
from elitefpl.engine import verify as VER
from elitefpl.engine.solver import Solver, code_sha
from elitefpl.safety import check_state_dir, under_test

LOW_ON_MAINS_PCT = 20  # below this a 30 W charger cannot be relied on to feed six solvers and keep the Mac up
AFTER_SOLVES_S = 75  # held back for candidate evaluation, investigations and headlines (measured 19 s on three workers, plus at most 20 s of news)
CURSE_RATIO_DEFAULT = 0.83  # forecast-advantage realisation of top-ranked selections, archive 2023-26 (95% CI 0.54-1.12), computed 2026-12-12
STAGES = [("collect", 0.03), ("forecast", 0.04), ("screen", 0.40), ("confirm", 0.25), ("candidates", 0.13), ("evaluate", 0.10), ("review", 0.02), ("publish", 0.03)]
CHIP_LABEL = {None: "No chip", "tc": "Triple Captain", "bb": "Bench Boost", "wc": "Wildcard", "fh": "Free Hit"}


class Cancelled(RuntimeError):
    pass


class AlreadyRunning(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ locations
def ledger_root() -> Path:
    """The live ledger when it exists (dashboard runs write where the scheduled jobs write), else the repository default; test processes never resolve the live one."""
    live = Path.home() / "elite-fpl-ledger"
    if "ELITEFPL_LEDGER_DIR" not in os.environ and not under_test() and live.is_dir():
        os.environ["ELITEFPL_LEDGER_DIR"] = str(live)
    from elitefpl.forward.ledger import ledger_dir

    return ledger_dir()


def engine_root() -> Path:
    d = ledger_root() / "engine"
    d.mkdir(parents=True, exist_ok=True)
    return d


def record_root() -> Path:
    """Prospective records (publications, the owner's choices, what was played, scores)."""
    return engine_root() / "prospective"


def engine_home() -> Path:
    """Scratch and cache (derived data, safe to delete)."""
    d = Path(os.environ.get("ELITEFPL_ENGINE_HOME", Path.home() / "elite-fpl-engine"))
    check_state_dir(d, "engine work area")
    d.mkdir(parents=True, exist_ok=True)
    return d


def status_path() -> Path:
    return engine_root() / "status.json"


# ------------------------------------------------------------------------------------------------ lock and status
def _alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    return True


def read_status() -> dict:
    try:
        s = json.loads(status_path().read_text())
    except (OSError, ValueError):
        return {"state": "idle"}
    if s.get("state") == "running" and not _alive(s.get("pid")):
        s["state"] = "failed"
        s["message"] = "the run stopped unexpectedly (process gone); the last published recommendation is unchanged"
    return s


def cancel() -> bool:
    s = read_status()
    if s.get("state") != "running":
        return False
    (engine_home() / "cancel").write_text(s.get("run_id", ""))
    return True


class Lock:
    def __init__(self):
        self.path = engine_home() / "run.lock"

    def __enter__(self):
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                holder = int(self.path.read_text().strip() or 0)
            except (OSError, ValueError):
                holder = 0
            if _alive(holder) and holder != os.getpid():
                raise AlreadyRunning(f"an analysis is already running (process {holder})") from None
            self.path.unlink(missing_ok=True)  # stale lock of a dead process
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return self

    def __exit__(self, *a):
        self.path.unlink(missing_ok=True)


class Progress:
    def __init__(self, run_id: str, t0: float, budget: float, log_path: Path):
        self.run_id, self.t0, self.budget, self.log_path = run_id, t0, budget, log_path
        self.base = {"run_id": run_id, "pid": os.getpid(), "state": "running", "started": PUB.now_iso(), "warnings": [], "stage": "starting", "progress": 0.0, "budget_s": budget}
        self.done: dict[str, float] = {}
        self._write()

    def log(self, msg: str) -> None:
        line = f"{datetime.now(UTC):%H:%M:%S} +{time.monotonic() - self.t0:6.1f}s {msg}"
        print(line, flush=True)
        with open(self.log_path, "a") as fh:
            fh.write(line + "\n")

    def stage(self, name: str, message: str = "") -> None:
        before = 0.0
        for s, w in STAGES:
            if s == name:
                break
            before += w
        self.base.update(stage=name, message=message, progress=round(before, 3))
        self._write()
        self.log(f"stage {name}: {message}")

    def within(self, i: int, n: int, message: str) -> None:
        name = self.base["stage"]
        before, width = 0.0, 0.0
        for s, w in STAGES:
            if s == name:
                width = w
                break
            before += w
        self.base.update(progress=round(before + width * i / max(n, 1), 3), message=message)
        self._write()
        if (engine_home() / "cancel").exists() and (engine_home() / "cancel").read_text().strip() == self.run_id:
            raise Cancelled("cancelled from the dashboard")

    def warn(self, msg: str) -> None:
        self.base["warnings"].append(msg)
        self.log(f"WARNING: {msg}")
        self._write()

    def set(self, **kw) -> None:
        self.base.update(kw)
        self._write()

    def _write(self) -> None:
        el = time.monotonic() - self.t0
        p = self.base.get("progress", 0.0)
        eta = max(0.0, min(self.budget - el, el / p - el if p > 0.08 else self.budget - el))
        PUB.atomic_write(status_path(), json.dumps({**self.base, "elapsed_s": round(el, 1), "eta_s": round(eta, 1), "updated": PUB.now_iso()}, default=str))


# ------------------------------------------------------------------------------------------------ inputs
def _previous_freeze() -> Path | None:
    root = engine_root()
    cands = sorted(root.glob("GW*/*/frozen/_freeze.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if cands:
        return cands[0].parent
    shadow = Path.home() / "elite-fpl-shadow-work"
    if not under_test() and shadow.is_dir():
        for d in sorted(shadow.glob("GW*_*/frozen_cache"), reverse=True):
            return d
    return None


def _replay_freeze(src: Path, dst: Path, now: datetime, overrides: dict | None = None) -> dict:
    """Use an archived frozen cache instead of the network (benchmarks and tests)."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state

    shutil.copytree(src, dst, dirs_exist_ok=True)
    for p in dst.glob("*.json"):
        p.chmod(0o600)
    if overrides:
        _apply_overrides(dst, overrides)
    client = FPLClient(cache_dir=dst, offline=True)
    boot = client.bootstrap()
    flagged = next((e["id"] for e in boot["events"] if e.get("is_next")), None)
    event_, _ = COL.next_event(boot, now)
    if flagged != event_:
        raise COL.CollectError(f"FPL is still rolling over (marks GW{flagged} as next, but GW{event_} is the next open deadline): retry in a few minutes")
    event, deadline = COL.next_event(boot, now)
    state = load_squad_state(config.MANAGER_ID, client, bootstrap=boot, force=False)
    rec = {"captured_at": now.isoformat(), "event": event, "deadline": deadline.isoformat(), "entry": config.MANAGER_ID, "squad_verified": True,
           "warnings": ["REPLAY of archived inputs: not live data."] + (["SCENARIO: frozen data modified for testing."] if overrides else []),
           "players": len(boot["elements"]), "data_hash": "replay", "seconds": 0.0, "free_transfers": state.free_transfers, "bank": state.bank / 10, "squad": state.element_ids, "replay": str(src)}
    (dst / "_freeze.json").write_text(json.dumps(rec, indent=1))
    return rec


# ------------------------------------------------------------------------------------------------ the run
NO_HOLD_PCT = 15  # on battery at or below this the Mac is left free to sleep and keep its charge (the keep-awake daemon's own limit)


def hold_awake() -> subprocess.Popen | None:
    """Keep the Mac from sleeping while this run is alive. ``-s`` takes effect on mains power only and also covers a closed lid; ``-i`` (idle sleep) is what applies on battery.
    ``-w`` ends the hold with the run however it ends, so nothing is left behind after a kill."""
    pct, ac = power_state()
    if not ac and pct is not None and pct <= NO_HOLD_PCT:
        return None
    try:
        return subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # noqa: S603, S607
    except OSError:
        return None


def _schedule_of(job_forced: dict) -> str:
    return P.schedule_id(job_forced)


def execute(settings: P.Settings | None = None, *, replay: Path | None = None, now: datetime | None = None, mode: str = "full", cache: bool = True, overrides_boot: dict | None = None) -> dict:
    """Run the whole analysis. ``replay`` uses an archived frozen cache; ``overrides_boot`` mutates the frozen bootstrap (scenario benchmarks: price changes, injuries)."""
    st = settings or P.Settings()
    if replay and ledger_root().resolve() == (Path.home() / "elite-fpl-ledger").resolve():
        raise RuntimeError("a replay of archived data must not publish into the live ledger: set ELITEFPL_LEDGER_DIR to a scratch directory")
    t0 = time.monotonic()
    now = now or datetime.now(UTC)
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + f"-{os.getpid()}"
    with Lock():
        (engine_home() / "cancel").unlink(missing_ok=True)
        tmp_log = engine_home() / "logs"
        tmp_log.mkdir(exist_ok=True)
        pr = Progress(run_id, t0, st.budget_s, tmp_log / f"{run_id}.log")
        awake = hold_awake()
        try:
            rec = _run(st, pr, run_id, t0, now, replay=replay, mode=mode, cache=cache, overrides_boot=overrides_boot)
            pr.set(state="done", stage="done", progress=1.0, message=f"{rec['status']} recommendation published", result=rec["run_dir"], event=rec["event"])
            if not replay:
                HEALTH.record_success(event=rec["event"], status=rec["status"], now=now)
            return rec
        except Cancelled as err:
            pr.set(state="cancelled", message=str(err))
            raise
        except Exception as err:  # noqa: BLE001 - recorded, then re-raised to the caller
            pr.log(traceback.format_exc())
            pr.set(state="failed", message=f"{type(err).__name__}: {err} - the last published recommendation is unchanged")
            if not replay:
                err.health_recorded = True  # the scheduler must not count the same failure twice
                HEALTH.record_failure(f"{type(err).__name__}: {err}", event=pr.base.get("event"), now=now)
            raise
        finally:
            if awake is not None:
                awake.terminate()


def _run(st: P.Settings, pr: Progress, run_id: str, t0: float, now: datetime, *, replay, mode, cache, overrides_boot) -> dict:
    timings: dict[str, float] = {}
    mark = time.monotonic()

    def lap(name: str) -> None:
        nonlocal mark
        timings[name] = round(time.monotonic() - mark, 1)
        mark = time.monotonic()

    pct, ac = power_state()
    workers = st.workers
    if not ac and pct is not None:
        if pct <= 15:
            raise RuntimeError(f"battery {pct}% and unplugged: not starting a heavy run (plug in). The last published recommendation is unchanged.")
        workers = max(2, min(workers, 3))
        pr.warn(f"Running on battery ({pct}%): {workers} workers to protect the charge.")
    elif pct is not None and pct < LOW_ON_MAINS_PCT:
        workers = max(2, min(workers, 3))
        pr.warn(f"Battery {pct}% and charging: {workers} workers so the charger can keep up.")

    # ---- collect
    pr.stage("collect", "fetching live data" if not replay else "replaying archived data")
    tmp_run = engine_home() / "work" / run_id
    frozen = tmp_run / "frozen"
    if replay:  # scenario overrides are applied before anything (gameweek, deadline) is derived from the data
        freeze = _replay_freeze(Path(replay), frozen, now, overrides_boot)
    else:
        cold = bool(st.extra.get("cold"))
        if cold:
            pr.warn("Cold collection after repeated identical failures: nothing is borrowed from earlier runs, every summary is fetched fresh.")
        freeze = COL.collect(frozen, previous=None if cold else _previous_freeze(), now=now)
    for w in freeze.get("warnings", []):
        pr.warn(w)
    event, deadline = freeze["event"], datetime.fromisoformat(freeze["deadline"])
    pr.set(event=event, deadline=freeze["deadline"], data_fetched_at=freeze["captured_at"])
    previous = PUB.latest(engine_root(), event=event)
    run_dir = engine_root() / f"GW{event}" / run_id
    run_dir.mkdir(parents=True)
    lap("collect")

    # ---- forecast
    pr.stage("forecast", "building the forecasting engines")
    from elitefpl.engine import forecast as FC

    work_data = tmp_run / "data"
    odds_info = FC.prepare_work(work_data, frozen, refresh_odds=not replay)
    fdir = tmp_run / "forecasts"
    env = {**os.environ, "ELITEFPL_DATA_DIR": str(work_data), "PYTHONWARNINGS": "ignore"}
    r = subprocess.run([sys.executable, "-m", "elitefpl.engine.forecast", str(fdir)], env=env, capture_output=True, text=True, timeout=240, cwd=str(config.PROJECT_ROOT))  # noqa: S603
    if r.returncode != 0:
        raise RuntimeError(f"forecast step failed: {r.stderr[-600:]}")
    lap("forecast")

    from elitefpl.decision import engines as E
    from elitefpl.decision.stages_b import established
    from elitefpl.optimise.chips import available_chip_windows

    bundle_path = fdir / "bundle.pkl"
    if overrides_boot and overrides_boot.get("state"):
        _apply_state_override(bundle_path, overrides_boot["state"])
    bundle = E.load_bundle(bundle_path)
    es = EV.load_engines(fdir)
    boot, state = bundle["bootstrap"], bundle["state"]
    proj = bundle["control"]
    if proj.gws[0] != event:
        raise RuntimeError(f"forecasts start at GW{proj.gws[0]} but the next deadline is GW{event}")
    horizon = min(st.horizon, len(proj.gws))
    gws = list(proj.gws[:horizon])
    el = {e["id"]: e for e in boot["elements"]}
    squad_now = [p.element for p in state.picks]
    sched, sched_info = P.schedules(available_chip_windows(state), gws)
    reserve_needed = any(v["window_extends_beyond_horizon"] for v in sched_info.values())
    if reserve_needed:  # single-chip schedules are needed to value keeping a chip
        extra = [{}] + [{c: w} for c, v in sched_info.items() for w in v["weeks"]]
        have = {P.schedule_id(s) for s in sched}
        sched += [s for s in extra if P.schedule_id(s) not in have]

    sched_total = len(sched)
    cache_dir = (engine_home() / "cache" / "solves") if cache else None
    solve_deadline = t0 + st.budget_s - AFTER_SOLVES_S - st.reserve_report_s
    solver = Solver(bundle_path, fdir, cache_dir, workers)
    results: list[dict] = []
    try:
        # ---- screen (control: every schedule; D4 only corroborates, so it is screened later on the schedules that could matter)
        engines = list(st.engines)
        screen = []
        if len(sched) > P.MAX_EXHAUSTIVE:  # four chips available: the validated additive screen (singles first, then the completions that can still matter)
            pr.stage("screen", f"{len(sched)} schedules: solving single chips to screen them")
            singles = P.single_chip_schedules(sched_info)
            screen = solver.run(P.chip_jobs(singles, ("control",), gws, "screen", st.screen_secs, st.screen_gap, horizon), deadline=solve_deadline, on_result=lambda r, i, n: pr.within(i, n, f"single chip {i}/{n}"))
            vals = {r["id"].split("|", 1)[1]: r["objective"] for r in screen if "objective" in r}
            if "nochips" not in vals:
                raise RuntimeError("the no-chip baseline could not be solved; keeping the last recommendation")
            selected = P.additive_screen(sched, vals, gws)
            have = {r["id"].split("|", 1)[1] for r in screen}
            pr.log(f"additive screen: {len(selected)} of {len(sched)} schedules kept (allowance {P.ALLOWANCE} points)")
            sched_total, sched = len(sched), [x for x in selected if P.schedule_id(x) not in have]
        screen_jobs = P.chip_jobs(sched, ("control",), gws, "screen", st.screen_secs, st.screen_gap, horizon)
        pr.stage("screen", f"screening {len(sched)} chip schedules (control)")
        screen += solver.run(screen_jobs, deadline=solve_deadline, on_result=lambda r, i, n: pr.within(i, n, f"screened {i}/{n}: {r['id']}"))
        failed = [r for r in screen if "error" in r]
        if failed:  # one hard or unlucky solve must not cost the recommendation: retry once with three times the limit
            pr.log(f"retrying {len(failed)} unsolved schedule(s): {', '.join(r['id'] for r in failed[:4])}")
            retry = P.chip_jobs([r["forced"] for r in failed], ("control",), gws, "screen", st.screen_secs * 3, st.screen_gap, horizon)
            screen = [r for r in screen if "error" not in r] + solver.run(retry, deadline=solve_deadline)
        results += screen
        screen = [r for r in screen if "objective" in r] + _unsolved(screen, gws, pr)
        lap("screen")

        # ---- confirm on the full pool
        ids = set(P.contenders(screen, st.contend))
        conf = [{**P.chip_jobs([r["forced"]], ("control",), gws, "full", st.full_secs, st.full_gap, horizon)[0]} for r in sorted((x for x in screen if x["id"] in ids), key=lambda x: -x["objective"])]
        pr.stage("confirm", f"re-solving {len(conf)} contending schedules on the full player pool")
        results += solver.run(conf, deadline=solve_deadline, on_result=lambda r, i, n: pr.within(i, n, f"confirmed {i}/{n}: {r['id']}"))
        merged = P.merge_best(results)
        lap("confirm")

        reserve = P.reservation_values(merged, "control", sched_info, gws)
        fam_c = P.families(merged, "control", gws, reserve)
        action, tied_c, margins = P.chip_pick(fam_c)

        # ---- candidates: squads and simpler alternatives for the decision
        pr.stage("candidates", "alternative squads, simpler moves and consensus optima")
        cand_jobs: list[dict] = []
        def cj(jid, engine, forced, **kw):
            cand_jobs.append({"id": jid, "engine": engine, "forced": forced, "horizon": horizon, "secs": st.cand_secs, "gap": st.cand_gap, "tier": "full", "tags": {"kind": "candidate", "family": P.first_action(forced, gws)}, **kw})

        best_of = {a: f["best"]["forced"] for a, f in fam_c.items()}
        none_s = best_of.get("none", {})
        rebuild_excluded: list[int] = []
        for a in ("wc", "fh"):
            if a not in best_of:
                continue
            s = best_of[a]
            for eng in ("avg", "cons3"):
                cj(f"{eng}|{a}:consensus", eng, s)
            est = established(bundle, es, gws[0])
            cj(f"control|{a}:retain-established", "control", s, locked=est)
            w0 = merged[fam_c[a]["best"]["id"]]["weeks"][0]
            incoming = sorted((x for x in w0["xi_ids"] + w0["bench_ids"] if x not in squad_now), key=lambda i: -float(es.vec("control", gws[0]).get(i, 0)))[:3]
            rebuild_excluded = incoming
            for i in incoming:
                cj(f"control|{a}:exclude:{el[i]['web_name']}", "control", s, banned=[i])
        for k in (0, 1, 2, 3):
            cj(f"control|moves{k}:none", "control", none_s, num_transfers=k, weekly_hit_limit=max(1, k - 1))
        for a in ("tc", "bb"):
            if a in best_of:
                for k in (0, 1, 2, 3):
                    cj(f"control|moves{k}:{a}", "control", best_of[a], num_transfers=k, **({'weekly_hit_limit': max(1, k - 1)} if k >= 2 else {}))
                for eng in ("avg", "cons3"):
                    for k in (0, 1):
                        cj(f"{eng}|moves{k}:{a}", eng, best_of[a], num_transfers=k)
        for eng in ("avg", "cons3"):
            cj(f"{eng}|moves1:none", eng, none_s, num_transfers=1)
        results += solver.run(cand_jobs, deadline=solve_deadline, on_result=lambda r, i, n: pr.within(i, n, f"candidate {i}/{n}: {r['id']}"))
        lap("candidates")

        # ---- D4 corroboration, last: a squeeze can only cost corroboration, never the deciding solves
        if "d4" in engines:
            d4_sched = _d4_schedules(screen, sched, gws)
            d4_screen = solver.run(P.chip_jobs(d4_sched, ("d4",), gws, "screen", st.screen_secs, st.screen_gap, horizon), deadline=solve_deadline, on_result=lambda r, i, n: pr.within(i, n, f"D4 screen {i}/{n}"))
            results += d4_screen
            top2 = []
            for a in {r["tags"]["first"] for r in d4_screen if "objective" in r}:
                rows = sorted((r for r in d4_screen if "objective" in r and r["tags"]["first"] == a), key=lambda r: -r["objective"])
                top2 += [r["id"] for r in rows[:2]]
            d4_conf = [dict(j, tier="full", secs=st.full_secs, gap=st.full_gap) for j in P.chip_jobs(d4_sched, ("d4",), gws, "full", st.full_secs, st.full_gap, horizon) if j["id"] in top2]
            results += solver.run(d4_conf, deadline=solve_deadline, on_result=lambda r, i, n: pr.within(i, n, f"D4 confirm {i}/{n}: {r['id']}"))
            d4_missed = sum("error" in r for r in results if r.get("engine") == "d4")
            if d4_missed:
                pr.warn(f"D4 corroboration incomplete: {d4_missed} D4 solves did not fit the time budget. Running the analysis again finishes it.")
        missed = [r for r in results if "error" in r and r.get("engine") != "d4"]
        if missed:
            pr.warn(f"{len(missed)} candidate solves did not finish inside the budget: {', '.join(r['id'] for r in missed[:4])}.")
        lap("d4")
    finally:
        solver.close()

    merged = P.merge_best(results)
    fam_c = P.families(merged, "control", gws, reserve)
    fam_d = P.families(merged, "d4", gws, P.reservation_values(merged, "d4", sched_info, gws)) if "d4" in engines else {}
    action, tied_c, margins = P.chip_pick(fam_c)
    d4_action, tied_d, _ = P.chip_pick(fam_d) if fam_d and "none" in fam_d else (None, [], {})
    d4_text = "D4 picks the same action." if d4_action == action else (f"D4 treats {CHIP_LABEL.get(action if action != 'none' else None)} as tied with its own first choice, {CHIP_LABEL.get(d4_action if d4_action != 'none' else None)}." if action in tied_d
              else (f"D4 does NOT agree: it picks {CHIP_LABEL.get(d4_action if d4_action != 'none' else None)}." if d4_action else "No D4 corroboration was available."))

    # ---- evaluate candidates
    pr.stage("evaluate", "substitution-aware evaluation of the finalists")
    cands = _candidates(results, merged, fam_c, fam_d, gws, es, squad_now, el, state)
    if not cands:
        raise RuntimeError("no candidate squads were solved")
    auto_pool = EV.AutoSubPool(fdir, workers=max(2, workers - 1), n=2000)
    try:
        auto = auto_pool.full_many(EV.auto_requests(cands, gws[0]), timeout=max(20.0, t0 + st.budget_s - st.reserve_report_s - time.monotonic()))
    finally:
        auto_pool.close()
    est = set(established(bundle, es, gws[0]))
    for c in cands:
        EV.score_candidate(c, es, auto, gws[0])
        c["retained"] = len(est & set(c["ids"]) & set(squad_now))
        c["pure_net_points"] = EV.pure_points(c["weeks"])
        c["cross_engine"] = EV.cross_engine(c["weeks"], es)
        c["new_player_gain"] = max(0.0, EV.chip_neutral_gain(c["weeks"], es, squad_now))

    # incumbent: chip rule first (with the Triple Captain timing withdrawal), then the squad rule inside that family
    tc_timing = _tc_timing(es, cands, gws)
    if action == "tc" and tc_timing and tc_timing["best_later"] > tc_timing["now"] + P.TIE:
        pr.warn(f"Triple Captain withdrawn: worth {tc_timing['now']:.2f} now against {tc_timing['best_later']:.2f} in GW{tc_timing['later_gw']}.")
        action = "none"
    fam_pool = [c for c in cands if c["family"] == action]
    if not any(c["eligible"] for c in fam_pool):
        raise RuntimeError(f"no eligible squad for the chosen action {action}")
    pick, ties = P.select_squad(fam_pool, rebuild=action in ("wc", "fh"))

    # alternatives: the best eligible squad of another action, and the best squad needing at most one transfer
    others = [c for c in cands if c["family"] != action and c["eligible"]]
    alt = max(others, key=lambda c: c["objective"]) if others else None
    simple = [c for c in cands if c["eligible"] and len(c["in_ids"]) <= 1 and c["family"] not in ("wc", "fh") and c is not pick]
    simpler = max(simple, key=lambda c: c["objective"]) if simple else None
    without = None
    if action in ("wc", "fh") and rebuild_excluded:
        top = el[rebuild_excluded[0]]["web_name"]
        x = next((c for c in cands if c["label"].endswith(f"exclude:{top}")), None)
        without = {**x, "banned": top} if x else None
    lap("evaluate")

    # ---- team sheet, legality, live re-check, review
    pr.stage("review", "building the team sheet, checking legality, challenging the recommendation")
    sheet = EV.team_sheet(pick["ids"], es, gws[0], pick["chip_play"])
    legal = EV.legality(pick["ids"], pick["out_ids"], pick["in_ids"], boot, state, pick["chip"], pick["hits"], state.free_transfers)
    live_notes = [] if replay else _live_recheck(boot, pick, squad_now, event)
    for n_ in live_notes:
        pr.warn(n_)
    fx = json.loads((frozen / "fixtures.json").read_text())["data"]
    rows_out = EV.player_rows(pick["out_ids"], es, boot, proj.detail, gws[0], gws[-1], frozen, fx)
    rows_in = EV.player_rows(pick["in_ids"], es, boot, proj.detail, gws[0], gws[-1], frozen, fx)
    pick["funding_moves"] = REV.funding_moves(rows_out, rows_in)
    pick["bank_after"] = legal["bank_after"]
    bb = _bb_context(es, pick, gws, proj.detail, merged, gws)
    from elitefpl.decision.evalx import best_xi as _bx

    xi_ver = VER.verify_xi(pick["ids"], sheet["xi"], sheet["captain"], {"control": es.vec("control", gws[0]), "d4": es.vec("d4", gws[0])}, es.pos, "bb" if pick["chip_play"] == "bb" else None)
    var = {(int(i), int(g)): float(v) for (i, g), v in proj.detail.groupby(["player_id", "event"]).xp_var.sum().items()}
    others_ = sorted((c for c in cands if c is not pick and c["eligible"] and c["pure_net_points"] == c["pure_net_points"]), key=lambda c: -c["pure_net_points"])[:6]
    suff = SUFF.assess(pick, others_, es, var, _bx, label=_label)
    susp = INV.suspension_exposure(pick["ids"], el, fx)
    stree = _suspension_tree(pick, susp, es, el, state, gws) if susp else None
    ctx = {"xi_check": xi_ver, "sufficiency": suff, "suspension_tree": stree, "action": action, "chip": pick["chip"], "pick": pick, "alternative": alt, "unit_diffs": EV.unit_diffs(pick["weeks"], alt["weeks"], es) if alt else None, "families": {"control": fam_c, "d4": fam_d}, "curse_ratio": CURSE_RATIO_DEFAULT,
           "simpler": simpler if len(pick["in_ids"]) >= 2 else None, "without_top_incoming": without, "tc_timing": tc_timing, "bb": bb, "suspension": susp, "warnings": list(pr.base["warnings"])}
    rv = REV.review(ctx)
    strategy_reviews = _strategy_reviews(cands, pick, es, boot, state, gws, fx, proj, frozen, var, ctx, _bx)
    v2, v2_pick = _policy_v2(cands, pick, action)
    challenger = _challenger(v2, v2_pick, pick, sheet, es, gws, el, state, boot)
    extras = _investigations(boot, state, proj, es, gws, cands, merged, fam_c, sched_info, pick, sheet, tc_timing, rows_in, fx, tmp_run / "data", previous)
    if not replay:
        try:
            teams = {t["id"]: t["short_name"] for t in boot["teams"]}
            extras["news"] = NEWS.watch([{"name": el[i]["web_name"], "club": teams[el[i]["team"]]} for i in sorted(set(pick["ids"]) | set(pick["out_ids"]))], boot)
        except Exception as err:  # noqa: BLE001 - optional information
            extras["news"] = {"headlines": [], "feeds_read": 0, "feeds_failed": [f"{type(err).__name__}: {err}"]}
    extras.update(xi_verification=xi_ver, statistical_resolution=suff, suspension_tree=stree, strategy_reviews=strategy_reviews)
    extras["shadow_minutes"] = _shadow_minutes(fdir, run_dir, pick, es, gws, _bx)
    lap("review")

    # ---- publish
    pr.stage("publish", "writing the recommendation")
    rec = _record(st, pr, run_id, run_dir, freeze, gws, es, boot, state, proj, cands, pick, ties, alt, sheet, legal, rv, v2, fam_c, fam_d, action, tied_c, margins, d4_text,
                  tc_timing, merged, results, solver.stats, sched_total, sched_info, reserve, rows_out, rows_in, live_notes, odds_info, mode, deadline)
    rec.update(extras, challenger=challenger)
    rec["timings"] = {**timings, "total_s": round(time.monotonic() - t0, 1)}
    _archive(run_dir, frozen, fdir, results, bundle_path)
    if PUB.publish(run_dir, engine_root(), rec) and not replay:
        try:
            PR.record_publication(record_root(), rec, run_dir)
            if (run_dir / SHADOW.FILE).exists():  # kept per run so the scorer can use the file of the last run before the deadline
                shutil.copyfile(run_dir / SHADOW.FILE, record_root() / f"GW{rec['event']}" / f"shadow_minutes_M1__{rec['run_id']}.parquet")
        except OSError as err:  # the recommendation is already published: say so rather than report the whole run as failed
            pr.warn(f"Published, but the prospective record could not be written: {err}. Run again.")
    lap("publish")
    shutil.rmtree(tmp_run, ignore_errors=True)
    return rec


# ------------------------------------------------------------------------------------------------ helpers of the run
def _apply_overrides(frozen: Path, overrides: dict) -> None:
    """Scenario testing: {"elements": {player_id: {field: value}}, "events": {...}} applied to the frozen bootstrap, {"fixtures": {fixture_id: {...}}} to the frozen fixtures (blank/double weeks)."""
    if overrides.get("fixtures"):
        f = frozen / "fixtures.json"
        j = json.loads(f.read_text())
        for row in j["data"]:
            row.update(overrides["fixtures"].get(str(row["id"]), {}))
        f.write_text(json.dumps(j))
    p = frozen / "bootstrap-static.json"
    j = json.loads(p.read_text())
    for e in j["data"]["elements"]:
        for k, v in overrides.get("elements", {}).get(str(e["id"]), {}).items():
            e[k] = v
    for e in j["data"]["events"]:
        for k, v in overrides.get("events", {}).get(str(e["id"]), {}).items():
            e[k] = v
    p.write_text(json.dumps(j))


def _unsolved(screen: list[dict], gws: list[int], pr) -> list[dict]:
    """Stop only if the decision cannot be made (no no-chip baseline, or a first action with no solved schedule); otherwise carry on and say which schedules are missing."""
    failed = [r for r in screen if "objective" not in r]
    if not failed:
        return []
    solved = {P.first_action(r["forced"], gws) for r in screen if "objective" in r}
    wanted = {P.first_action(r["forced"], gws) for r in screen}
    if "none" not in solved or wanted - solved:
        raise RuntimeError(f"{len(failed)} control schedules could not be solved in time ({failed[0]['error']}) and the decision cannot be made without them; keeping the last recommendation")
    pr.warn(f"{len(failed)} chip schedule(s) could not be solved and are not covered: {', '.join(r['id'].split('|')[1] for r in failed[:5])}.")
    return []


def _d4_schedules(screen: list[dict], sched: list[dict], gws: list[int]) -> list[dict]:
    """Schedules worth a D4 look: per first action, control's three best and everything within 0.8 of control's best."""
    fam: dict = {}
    for r in screen:
        if "objective" in r:
            fam.setdefault(r["tags"]["first"], []).append(r)
    keep: set[str] = set()
    for rows in fam.values():
        rows.sort(key=lambda r: -r["objective"])
        keep |= {r["id"].split("|", 1)[1] for r in rows[:3]} | {r["id"].split("|", 1)[1] for r in rows if r["objective"] >= rows[0]["objective"] - 0.8}
    return [f for f in sched if P.schedule_id(f) in keep]


def _apply_state_override(bundle_path: Path, ov: dict) -> None:
    """Scenario testing only: {"free_transfers": n, "chips": {"freehit": True, "wildcard": False, ...}} applied to the frozen squad state."""
    import pickle

    from elitefpl.decision import engines as E

    b = E.load_bundle(bundle_path)
    st_ = b["state"]
    if "free_transfers" in ov:
        st_.free_transfers = int(ov["free_transfers"])
    for name, avail in ov.get("chips", {}).items():
        for c in st_.chips:
            if c.name == name and c.start_event <= b["event"] <= c.stop_event:
                c.available_now = bool(avail)
                if avail:
                    c.used_event = None
    with open(bundle_path, "wb") as fh:
        pickle.dump(b, fh)


def _candidates(results, merged, fam_c, fam_d, gws, es, squad_now, el, state) -> list[dict]:
    """Distinct (first-week squad, chip) plans with the generators that produced each; a squad generated on control or a control consensus is eligible."""
    plans: list[tuple[str, str, dict]] = []  # (label, engine, record)
    for a, f in fam_c.items():
        plans.append((f"control:best {a}", "control", merged[f["best"]["id"]]))
    for a, f in fam_d.items():
        plans.append((f"d4:best {a}", "d4", merged[f["best"]["id"]]))
    for r in results:
        if r.get("tags", {}) and r["tags"].get("kind") == "candidate" and "objective" in r:
            plans.append((r["id"], r["engine"], r))
    uniq: dict[tuple, dict] = {}
    sell = {p.element for p in state.picks}
    for label, eng, r in plans:
        w = r["weeks"][0]
        chip = (w["chip"] or "").lower() or None
        chip = {"wildcard": "wc", "freehit": "fh", "3xc": "tc", "bboost": "bb"}.get(chip, chip)
        ids = sorted(w["xi_ids"] + w["bench_ids"])
        key = (tuple(ids), chip, int(w["hits"]))
        c = uniq.get(key)
        if c is None:
            out_ids = [i for i in squad_now if i not in ids]
            in_ids = [i for i in ids if i not in sell]
            fam = P.first_action(r["forced"], gws)
            c = uniq[key] = {"ids": ids, "chip": chip, "chip_play": chip if chip in ("tc", "bb") else None, "family": fam, "gens": [], "labels": [], "eligible": False, "weeks": r["weeks"],
                             "objective": float(r["objective"]), "LB": float(r.get("LB", r["objective"])), "UB": float(r.get("UB", P.upper(r))), "out_ids": out_ids, "in_ids": in_ids, "n_in": len(in_ids),
                             "label": label, "schedule": P.schedule_id(r["forced"])}
        elif eng == "control" and r["objective"] > c["objective"] and "control" not in c["gens"]:
            c.update(weeks=r["weeks"], objective=float(r["objective"]), LB=float(r.get("LB", r["objective"])), UB=float(r.get("UB", P.upper(r))), schedule=P.schedule_id(r["forced"]))
        c["gens"] = sorted(set(c["gens"]) | {eng})
        c["labels"].append(label)
        c["eligible"] = c["eligible"] or eng in ("control", "avg", "cons3")
    # objectives are compared across families, so every candidate is valued on the control objective: plans solved on another engine keep their squads but are not used as alternatives by objective
    out = list(uniq.values())
    for c in out:
        if "control" not in c["gens"]:
            c["objective_engine"] = c["gens"][0]
            c["objective_own"] = c["objective"]  # finite, on the generating engine's own scale; never compared with a control objective
            c["objective"] = c["LB"] = c["UB"] = float("-inf")  # internal sentinel only: it keeps these plans out of objective-based choices and is never published (see _finite)
    return out


def _suspension_tree(pick: dict, susp: list[dict], es, el: dict, state, gws: list[int]) -> dict | None:
    """Best response to every combination of bans in the gameweek after the first (a booking in the first gameweek bans a player in the second), with the plan's own free transfers and bank."""
    if len(gws) < 2 or len(susp) > 6:
        return None
    w1 = pick["weeks"][1] if len(pick["weeks"]) > 1 else None
    if w1 is None:
        return None
    ids = w1["xi_ids"] + w1["bench_ids"]
    sell_now = {p.element: p.selling_price for p in state.picks}
    price = {i: e["now_cost"] for i, e in el.items()}
    sell = {i: sell_now.get(i, price[i]) for i in ids}
    vec = es.vec("control", gws[1])
    pool = [i for i, e in el.items() if e["status"] in ("a", "d") and float(vec.get(i, 0.0)) > 1.0]
    chip = "bb" if str(w1.get("chip") or "").lower() == "bb" else None
    free = max(0, int(w1.get("free_transfers", 1)))
    risk = [r for r in susp if r["id"] in ids]
    if not risk:
        return None
    t = STREE.tree(ids, risk, vec, es.pos, {i: e["team"] for i, e in el.items()}, price, sell, int(round(float(pick["weeks"][0]["itb_after"]) * 10)), free, pool, chip, {i: el[i]["web_name"] for i in ids})
    t["scenarios"] = t["scenarios"][:12]
    for sc in t["scenarios"]:
        sc["move_names"] = [[el[o]["web_name"], el[i]["web_name"]] for o, i in sc["moves"]]
    t.update(week=gws[1], chip=chip, free_transfers=free, at_risk=[{"name": r["name"], "p": r["p_booked_within"][0]} for r in risk])
    return t


def _strategy_reviews(cands, pick, es, boot, state, gws, fx, proj, frozen, var, ctx, best_xi) -> list[dict]:
    """The same adversarial review, run on every leading strategy (not only the recommendation): legality, funding moves, curse, independent units, minutes stress, price knife-edge, suspension exposure,
    independent XI check and statistical resolution against the others."""
    el = {e["id"]: e for e in boot["elements"]}
    ranked = [pick] + sorted((c for c in cands if c is not pick and c["eligible"] and c["pure_net_points"] == c["pure_net_points"]), key=lambda c: -c["pure_net_points"])
    top, seen = [], set()
    for c in ranked:
        key = (c.get("chip"), tuple(sorted(c["ids"])))
        if key not in seen:
            seen.add(key)
            top.append(c)
        if len(top) == 5:
            break
    out = []
    for c in top:
        try:
            others = [x for x in top if x is not c]
            alt = max(others, key=lambda x: x["pure_net_points"]) if others else None
            legal = EV.legality(c["ids"], c["out_ids"], c["in_ids"], boot, state, c["chip"], c["hits"], state.free_transfers)
            ro = EV.player_rows(c["out_ids"], es, boot, proj.detail, gws[0], gws[-1], frozen, fx)
            ri = EV.player_rows(c["in_ids"], es, boot, proj.detail, gws[0], gws[-1], frozen, fx)
            c2 = {**c, "funding_moves": REV.funding_moves(ro, ri), "bank_after": legal["bank_after"]}
            xi0, bench0 = EV.split_xi(c["weeks"][0], es)
            ver = VER.verify_xi(c["ids"], xi0, best_xi(c["ids"], es.vec("control", gws[0]), es.pos)[3], {"control": es.vec("control", gws[0])}, es.pos, "bb" if c["chip"] == "bb" else None)
            sres = SUFF.assess(c, [x for x in others], es, var, best_xi, label=_label)["rows"]
            cx = {**ctx, "pick": c2, "alternative": alt, "unit_diffs": EV.unit_diffs(c["weeks"], alt["weeks"], es) if alt else None, "simpler": None, "without_top_incoming": None, "action": c["family"], "chip": c["chip"],
                  "suspension": INV.suspension_exposure(c["ids"], el, fx), "xi_check": ver, "sufficiency": {"rows": sres, "stop": False}, "suspension_tree": None}
            rv = REV.review(cx)
            out.append({"label": _label(c), "recommended": c is pick, "family": c["family"], "chip": c["chip"], "transfers": len(c["in_ids"]), "hits": c["hits"], "legal": bool(legal["ok"]), "bank_after": legal["bank_after"],
                        "pure_net_points": round(float(c["pure_net_points"]), 3), "xi_ok": ver["ok"], "xi_gap": ver["max_gap"], "checks": {k["check"]: k["status"] for k in rv["checks"]}, "confidence": rv["confidence"], "close_call": rv["close_call"],
                        "vs_others": [{k: r[k] for k in ("alternative", "delta_pure", "p_pick_better", "category")} for r in sres[:4]]})
        except Exception as err:  # noqa: BLE001 - one strategy's review must not cost the run
            out.append({"label": _label(c), "recommended": c is pick, "error": f"{type(err).__name__}: {str(err)[:160]}"})
    return out


def _shadow_minutes(fdir: Path, run_dir: Path, pick: dict, es, gws: list[int], best_xi) -> dict:
    """Challenger start probabilities recorded beside the model's (shadow only: nothing here changes the recommendation)."""
    try:  # a shadow model must NEVER cost a run: any failure here is recorded as 'not recorded' and the run goes on
        f = fdir / SHADOW.FILE
        if not f.exists():
            err = fdir / "shadow_minutes_M1.error.json"
            return {"ok": False, "error": json.loads(err.read_text())["error"] if err.exists() else "not produced"}
        import shutil

        import pandas as pd

        shutil.copyfile(f, run_dir / SHADOW.FILE)
        s = pd.read_parquet(f)
        from elitefpl.models import minutes_challenger as M1

        try:
            man = json.loads((SHADOW.models_dir() / f"challenger_{M1.VERSION}.pkl.frozen.json").read_text())
        except OSError:
            man = {}
        imp = SHADOW.impact(s, pick, pick["ids"], {i: float(v) for i, v in es.vec("control", gws[0]).items()}, es.pos, best_xi)
        return {"ok": True, "model": M1.VERSION, "sha256": man.get("sha256"), "rows": int(len(s)), "impact": imp, "note": "shadow only: no forecast, XI or recommendation uses it"}
    except Exception as err:  # noqa: BLE001
        return {"ok": False, "error": f"{type(err).__name__}: {str(err)[:200]}"}


def _tc_timing(es, cands, gws) -> dict | None:
    """Expected points of the best captain each week in the plan that keeps the Triple Captain for later."""
    base = next((c for c in cands if c["family"] == "none" and "control" in c["gens"]), None)
    if base is None:
        return None
    rows = []
    for w in base["weeks"]:
        v = es.vec("control", w["gw"])
        ids = w["xi_ids"] + w["bench_ids"]
        best = max(ids, key=lambda i: float(v.get(i, 0)))
        rows.append((w["gw"], float(v.get(best, 0)), es.name[best]))
    now = rows[0]
    later = max(rows[1:], key=lambda r: r[1]) if len(rows) > 1 else None
    if later is None:
        return None
    return {"now": now[1], "captain_now": now[2], "best_later": later[1], "later_gw": later[0], "captain_later": later[2], "by_week": [{"gw": g, "value": v, "captain": c} for g, v, c in rows]}


def _bb_context(es, pick, gws, detail, merged, _g) -> dict:
    """Bench value this week versus later weeks of the same plan."""
    rows = []
    for w in pick["weeks"]:
        v = es.vec("control", w["gw"])
        from elitefpl.decision.evalx import best_xi

        ids = w["xi_ids"] + w["bench_ids"]
        xi = best_xi(ids, v, es.pos)[1]
        bench = [i for i in ids if i not in xi]
        d = detail[(detail.event == w["gw"]) & (detail.player_id.isin(bench))]
        rows.append((float(sum(v.get(i, 0) for i in bench)), float(d.p_start_fx.clip(upper=1).mean()) if len(d) else 0.0))
    return {"now": rows[0][0], "bench_p_start": rows[0][1], "best_later": max((r[0] for r in rows[1:]), default=0.0)}


def _policy_v2(cands, pick, action) -> tuple[dict, dict | None]:
    """Shadow curse-adjusted policy (docs/v10/PREREG_POLICY_BACKTEST.md): recorded for prospective evaluation, decides only if promoted.
    As pre-registered it is never more willing to rebuild than the incumbent: unless the incumbent plays a Wildcard or Free Hit, v2 has nothing to say and agrees."""
    r = CURSE_RATIO_DEFAULT
    adj = lambda c: c["pure_net_points"] - (1 - r) * c["new_player_gain"]  # noqa: E731
    if action not in ("wc", "fh"):
        return {"agrees_with_incumbent": True, "applies": False, "summary": "The curse-adjusted policy only questions Wildcard and Free Hit rebuilds; this week it has no separate view."}, None
    others = [c for c in cands if c["family"] not in ("wc", "fh") and "control" in c["gens"] and c["eligible"]]
    if not others:
        return {}, None
    best = max(others, key=adj)
    lead, other = adj(pick), adj(best)
    agrees = lead > other
    return {"agrees_with_incumbent": bool(agrees), "applies": True, "choice": pick["family"] if agrees else best["family"], "choice_label": pick["label"] if agrees else best["label"],
            "adjusted_points": round(max(lead, other), 2), "incumbent_adjusted_points": round(lead, 2), "best_without_rebuild": round(other, 2), "realisation_ratio": r,
            "summary": f"Curse-adjusted pure points: the rebuild scores {lead:.2f}, the best plan without one {other:.2f}. "
                       + ("The rebuild still pays: the two agree." if agrees else "The rebuild's edge does not survive the adjustment: the challenger keeps the squad.")}, None if agrees else best


def _moves(out_ids, in_ids, el, es, gw, state) -> list[dict]:
    v = es.vec("control", gw)
    order = lambda ids: sorted(ids, key=lambda i: (el[i]["element_type"], -float(v.get(i, 0))))  # noqa: E731
    sell = {p.element: p.selling_price for p in state.picks}
    return [{"out": el[o]["web_name"], "in": el[i]["web_name"], "out_price": sell[o] / 10, "in_price": el[i]["now_cost"] / 10, "out_id": o, "in_id": i} for o, i in zip(order(out_ids), order(in_ids), strict=False)]


def _person(i, el, teams, mu) -> dict:
    return {"id": int(i), "name": el[i]["web_name"], "pos": EV.POS[el[i]["element_type"]], "club": teams[el[i]["team"]], "xp": round(float(mu.get(i, 0)), 2), "price": el[i]["now_cost"] / 10,
            "status": el[i]["status"], "news": el[i].get("news") or ""}


def _action_label(chip, n_moves: int, hits: int) -> str:
    moves = f"{n_moves} transfer{'s' if n_moves != 1 else ''}" if n_moves else "roll the transfer"
    return f"{CHIP_LABEL[chip]}, {moves}" + (f" (-{4 * hits})" if hits else "")


def _challenger(v2, v2_pick, pick, sheet, es, gws, el, state, boot) -> dict:
    """The uncertainty-aware view beside the mechanical recommendation, always with a complete team (identical to the recommendation when it has no different view)."""
    teams = {t["id"]: t["short_name"] for t in boot["teams"]}
    mu = es.vec("control", gws[0])
    c = v2_pick or pick
    s = EV.team_sheet(c["ids"], es, gws[0], c["chip_play"]) if v2_pick else sheet
    moves = _moves(c["out_ids"], c["in_ids"], el, es, gws[0], state)
    legal = EV.legality(c["ids"], c["out_ids"], c["in_ids"], boot, state, c["chip"], c["hits"], state.free_transfers)
    return {"agrees": v2_pick is None, "source": "curse-adjusted policy v2 (shadow: recorded, never decides)", "summary": v2.get("summary", ""), "chip": c["chip"], "hits": c["hits"], "transfers": moves,
            "label": _action_label(c["chip"], len(moves), c["hits"]), "bank_after": legal["bank_after"], "legal": legal["ok"],
            "team": {"xi": [_person(i, el, teams, mu) for i in s["xi"]], "bench": [_person(i, el, teams, mu) for i in s["bench"]], "captain": s["captain"], "vice": s["vice"], "formation": s["formation"]},
            "expected_gw_points": s["expected_points_no_autosub"], "cumulative": EV.horizons(c["weeks"], es, "control", gws[0], gws[-1])}


def _baseline_weeks(fam_c: dict, merged: dict, pick: dict) -> list:
    """Weeks of the no-chip plan when a no-chip schedule family exists; otherwise the picked family's best plan. When the only chip expires THIS week (GW19's Bench Boost), there is no no-chip schedule and the
    old lookup `fam_c["none"]` raised KeyError at the review stage (found 31 Dec 2026, before the scheduler's GW19 window opened)."""
    fam = fam_c.get("none") or fam_c.get(pick.get("family")) or next(iter(fam_c.values()))
    return merged[fam["best"]["id"]]["weeks"]


def _investigations(boot, state, proj, es, gws, cands, merged, fam_c, sched_info, pick, sheet, tc_timing, rows_in, fixtures, work_data, previous) -> dict:
    """The questions the manual GW14/GW15 reviews asked, answered from this run's own solves (engine/investigate.py)."""
    el = {e["id"]: e for e in boot["elements"]}
    sell = {p.element: p.selling_price for p in state.picks}
    base = _baseline_weeks(fam_c, merged, pick)
    ids = set(pick["ids"])
    for c in cands:
        ids |= set(c["weeks"][0]["xi_ids"]) | set(c["weeks"][0]["bench_ids"])
    v = es.vec("control", gws[0])
    ids |= set(sorted(el, key=lambda i: -float(v.get(i, 0)))[:3])
    scoring = boot["game_config"]["scoring"]
    sims = INV.simulate(proj, list(ids), gws[0], scoring)
    by_week = {gws[0]: sims}
    for w in base:
        if w["gw"] != gws[0]:
            vv = es.vec("control", w["gw"])
            by_week[w["gw"]] = INV.simulate(proj, sorted(w["xi_ids"] + w["bench_ids"], key=lambda i: -float(vv.get(i, 0)))[:2], w["gw"], scoring)
    options = INV.options_table(cands, pick, es, gws, el, sell, sims, gws[-1])
    captains = INV.captain_table(pick["ids"], es, gws[0], boot, fixtures, sims, INV.market_goals(work_data, boot, fixtures, gws[0]))
    return {"options": options, "recovery": INV.recovery(options), "chip_weeks": INV.chip_weeks(merged, sched_info, gws), "week_table": INV.captain_weeks(base, es, proj, boot, fixtures, by_week),
            "captains": captains, "thresholds": INV.thresholds(sheet, pick["chip"], captains, tc_timing, options, rows_in, boot),
            "since_last": INV.since_last(previous, boot, state, pick, sheet, es, gws[0]), "news": None}


def _live_recheck(boot, pick, squad_now, event) -> list[str]:
    """One last look at bootstrap just before publishing."""
    from elitefpl.data.fpl_client import FPLClient

    notes: list[str] = []
    try:
        live = FPLClient(cache_dir=engine_home() / "work" / "live").bootstrap(force=True)
    except Exception as err:  # noqa: BLE001
        return [f"Final live check failed ({str(err)[:80]}): prices and news are as of the freeze."]
    a = {e["id"]: e for e in boot["elements"]}
    b = {e["id"]: e for e in live["elements"]}
    for i in sorted(set(pick["ids"]) | set(pick["out_ids"])):
        o, n = a.get(i), b.get(i)
        if not n:
            continue
        if o["status"] != n["status"] or o.get("news") != n.get("news"):
            notes.append(f"NEWS changed since the analysis started: {n['web_name']}: {n.get('news') or n['status']}. Run again.")
        if o["now_cost"] != n["now_cost"]:
            notes.append(f"PRICE changed since the analysis started: {n['web_name']} {o['now_cost'] / 10:.1f} -> {n['now_cost'] / 10:.1f}. Run again.")
    return notes


def _archive(run_dir: Path, frozen: Path, fdir: Path, results: list[dict], bundle_path: Path) -> None:
    shutil.copytree(frozen, run_dir / "frozen", dirs_exist_ok=True)
    for f in ("engines.parquet", "players.parquet", "engines_meta.json"):
        if (fdir / f).exists():
            shutil.copy2(fdir / f, run_dir / f)
    (run_dir / "solves.json").write_text(json.dumps(results, separators=(",", ":"), default=str))
    (run_dir / "code.json").write_text(json.dumps({"engine": ENGINE_VERSION, "solver_code": code_sha()}))


def _record(st, pr, run_id, run_dir, freeze, gws, es, boot, state, proj, cands, pick, ties, alt, sheet, legal, rv, v2, fam_c, fam_d, action, tied_c, margins, d4_text,
            tc_timing, merged, results, stats, sched_total, sched_info, reserve, rows_out, rows_in, live_notes, odds_info, mode, deadline) -> dict:
    el = {e["id"]: e for e in boot["elements"]}
    teams = {t["id"]: t["short_name"] for t in boot["teams"]}
    mu = es.vec("control", gws[0])
    person = lambda i: _person(i, el, teams, mu)  # noqa: E731
    pos_sorted = lambda ids: sorted(ids, key=lambda i: (el[i]["element_type"], -float(mu.get(i, 0))))  # noqa: E731
    moves = _moves(pick["out_ids"], pick["in_ids"], el, es, gws[0], state)
    ft_next = pick["weeks"][1]["free_transfers"] if len(pick["weeks"]) > 1 else None
    comparable = "control" in pick["gens"]
    obj = pick["objective"] if comparable else pick.get("objective_own")
    u = {"objective": obj, "objective_engine": "control" if comparable else pick.get("objective_engine"), "comparable": comparable, "pure_net_points": pick["pure_net_points"],
         "heuristic_utility": (obj - pick["pure_net_points"]) if obj is not None else None}
    cum = EV.horizons(pick["weeks"], es, "control", gws[0], gws[-1])
    alt_rec = None
    if alt is not None:
        alt_rec = {"label": _label(alt), "chip": alt["chip"], "margin": round(alt["objective"] - pick["objective"], 3) if math.isfinite(alt["objective"] - pick["objective"]) else None, "margin_pure": round(alt["pure_net_points"] - pick["pure_net_points"], 3), "transfers": [f"{el[o]['web_name']} -> {el[i]['web_name']}" for o, i in zip(pos_sorted(alt["out_ids"]), pos_sorted(alt["in_ids"]), strict=False)],
                   "cumulative": EV.horizons(alt["weeks"], es, "control", gws[0], gws[-1]), "team": {"xi": [person(i) for i in EV.split_xi(alt["weeks"][0], es)[0]], "bench": [person(i) for i in EV.split_xi(alt["weeks"][0], es)[1]], "captain": alt["weeks"][0]["captain"], "vice": alt["weeks"][0]["vice"]}}
    sched_text = "; ".join(f"{CHIP_LABEL[(w['chip'] or '').lower() or None] if (w['chip'] or '').lower() in CHIP_LABEL else w['chip']} GW{w['gw']}" + (f" ({el[w['captain']]['web_name']})" if (w['chip'] or '').upper() == 'TC' else "") for w in pick["weeks"] if w["chip"]) or "no chip in the optimisation window"
    chip_word = CHIP_LABEL[pick["chip"]]
    reasons = [f"{'Chip rule: ' + CHIP_LABEL[action if action != 'none' else None] + ' clears the no-chip bound' if action != 'none' else 'Chip rule: no chip beats the no-chip plans beyond the solver bounds'}"
               + (f"; tied within {P.TIE}: {', '.join(CHIP_LABEL[t] for t in tied_c)}, least restructuring chosen" if len(tied_c) > 1 else "") + ".",
               d4_text,
               f"Squad rule: best substitution-aware cross-engine score among {sum(c['eligible'] and c['family'] == action for c in cands)} eligible squads ({len(ties)} within {P.SQUAD_TIE}); generated by {', '.join(pick['gens'])}."]
    reverse_if = []
    if pick["chip"] == "tc":
        reverse_if.append(f"{el[sheet['captain']]['web_name']} flagged or expected to miss out: do not play the Triple Captain; rerun.")
    reverse_if.append("Any new flag on a starter or an incoming player, or a price change on a player in the moves: press the button again (cached work is reused, affected solves are redone).")
    if legal["bank_after"] < 0.15:
        reverse_if.append("A £0.1m price move makes these transfers unaffordable or changes the optimum: check the live price before confirming.")
    checklist = []
    if pick["chip"] in ("wc", "fh"):
        checklist.append(f"Activate {chip_word} BEFORE confirming any transfer.")
    for m in moves:
        checklist.append(f"Transfer out {m['out']} (sells £{m['out_price']:.1f}m), in {m['in']} (£{m['in_price']:.1f}m).")
    if not moves:
        checklist.append("Make no transfer (roll).")
    if pick["chip"] in ("tc", "bb"):
        checklist.append(f"Activate {chip_word}.")
    checklist += [f"Starting XI as shown; captain {el[sheet['captain']]['web_name']}, vice-captain {el[sheet['vice']]['web_name']}.",
                  f"Bench order: {', '.join(el[i]['web_name'] for i in sheet['bench'])}.", f"Check bank shows £{legal['bank_after']:.1f}m, then save and confirm before the deadline."]
    deciding = [merged[f["best"]["id"]] for f in fam_c.values()]
    screened = {r["id"]: r for r in results if r.get("tier") == "screen" and "objective" in r}
    losses = [max(0.0, r["objective"] - P.upper(screened[r["id"]])) for r in results if r.get("tier") == "full" and r.get("id") in screened and "objective" in r]  # proven pruning loss: beyond the screened bound
    warnings = list(pr.base["warnings"])
    if stats.get("repeated_after_sleep"):
        warnings.append(f"The Mac slept during this run; {stats['repeated_after_sleep']} solve(s) were repeated. Keep the lid open while a run is in progress.")
    status = "verified"
    if not freeze.get("squad_verified", True) or any("Run again" in n for n in live_notes) or any("error" in r for r in results) or freeze.get("replay"):
        status = "qualified"
    if not legal["ok"]:
        status = "failed"
        warnings.append("Legality check failed: " + "; ".join(legal["problems"]))
    return {"run_id": run_id, "run_dir": str(run_dir), "engine_version": ENGINE_VERSION, "mode": mode, "generated_at": PUB.now_iso(), "data_fetched_at": freeze["captured_at"], "event": freeze["event"],
            "deadline": freeze["deadline"], "status": status, "warnings": warnings,
            "squad_now": [person(i) for i in state.element_ids], "bank_now": state.bank / 10, "free_transfers_now": state.free_transfers,
            "chips_available": sorted(sched_info), "mechanical_label": _action_label(pick["chip"], len(moves), pick["hits"]), "action": {"chip": pick["chip"], "family": action, "transfers": moves, "hits": pick["hits"], "points_deduction": 4 * pick["hits"]},
            "team": {"xi": [person(i) for i in sheet["xi"]], "bench": [person(i) for i in sheet["bench"]], "captain": sheet["captain"], "vice": sheet["vice"], "formation": sheet["formation"]},
            "bank_after": legal["bank_after"], "free_transfers_next": ft_next, "expected_gw_points": sheet["expected_points_no_autosub"], "expected_gw_autosub": sheet["autosub_value"],
            "cumulative": cum, "utility_split": u, "chip_plan": sched_text + (f". Reservation values charged for chips that outlast the window: {reserve}" if reserve else ""),
            "confidence": rv["confidence"], "close_call": rv["close_call"], "counterargument": rv["counterargument"], "checks": rv["checks"], "reasons": reasons, "reverse_if": reverse_if,
            "alternative": alt_rec, "policy_v2": v2, "tc_timing": tc_timing, "legality": legal, "checklist": checklist, "players_out": rows_out, "players_in": rows_in,
            "families": {e: {a: {"LB": round(f["LB"], 4), "UB": round(f["UB"], 4), "schedule": P.schedule_id(f["best"]["forced"]), "n": f["n"], "n_full": f["n_full"]} for a, f in fam.items()} for e, fam in (("control", fam_c), ("d4", fam_d))},
            "candidates": [{"label": c["label"], "family": c["family"], "gens": c["gens"], "eligible": c["eligible"], "score": round(c["score"], 3), "pure": round(c["pure_net_points"], 3),
                            "in": [el[i]["web_name"] for i in c["in_ids"]], "cross_engine": c["cross_engine"]} for c in sorted(cands, key=lambda c: -c["score"])],
            "solver": {"solves": stats["jobs"], "cache_hits": stats["cache_hits"], "errors": stats["errors"], "skipped_deadline": stats["skipped_deadline"], "schedules": sched_total, "schedules_screened_out": sched_total - len({r["id"] for r in results if r.get("tags") and r["tags"].get("kind") == "schedule" and r["engine"] == "control"}),
                       "full_solves": sum(r.get("tier") == "full" and "objective" in r for r in results), "max_deciding_gap": max(r["UB"] - r["LB"] for r in deciding), "max_prune_loss": round(max(losses), 4) if losses else 0.0},
            "odds": odds_info, "sched_info": sched_info, "settings": asdict(st)}


def _label(c: dict) -> str:
    chip = CHIP_LABEL[c["chip"]]
    n = len(c["in_ids"])
    return f"{chip} with {n} transfer{'s' if n != 1 else ''} ({c['schedule']})" if c["chip"] else (f"no chip, {n} transfer{'s' if n != 1 else ''}" if n else "roll the transfer, no chip")
