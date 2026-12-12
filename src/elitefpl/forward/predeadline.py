"""Deadline-aware orchestration of the pre-deadline recommendation (read-only with respect to FPL).

Called every five minutes by launchd; each call decides from the clock alone what, if anything, is due, so it is idempotent.

  heavy phase    deadline - 125 min ... - 60 min: one full run, production first (normal priority), then staging with the challenger
                 (low priority). Hard cut-off 40 minutes before the deadline; every side is killed (whole process group) when it
                 runs out of time. If production fails it is retried once in fast mode; if that fails too, the fallback is the last
                 validated recommendation (never an empty answer).
  refresh phase  deadline - 25 ... - 6 min: a lightweight data refresh (about 6 public requests). Only if something material changed
                 (injury/availability news or price of a player that matters to the plan, a changed squad, moved fixture or deadline)
                 and at least 12 minutes remain is the plan re-optimised, in fast mode (about a minute), production first.
  always         the last *validated* recommendation per side is retained and written to LATEST_RECOMMENDATION.md together with
                 its data freshness, the phase outcomes and any failure; one run at a time (file lock); a caffeinate assertion
                 keeps the Mac awake while a run is in progress.
Nothing here authenticates, transfers or plays a chip; a human applies every move.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.forward.ledger import SnapshotBusy, _Lock, _logger, _stamp, ledger_dir, read_health

HEAVY_START_MIN, HEAVY_LATEST_START_MIN, HEAVY_CUTOFF_MIN = 125, 60, 40
REFRESH_FIRST_MIN, REFRESH_LAST_MIN, REOPT_MIN_LEFT, REOPT_CUTOFF_MIN = 25, 6, 12, 3
VERIFY_FIRST_MIN, VERIFY_LAST_MIN, DELIVERY_DEADLINE_MIN = 45, 30, 20  # decision verification phase; the final recommendation must be delivered at least DELIVERY_DEADLINE_MIN before the deadline
WATCH_CHANCE_DELTA = 25
LOCK = ".predeadline.lock"


# ---------------------------------------------------------------------------------------------- state
def pd_root(event: int) -> Path:
    d = ledger_dir() / "predeadline" / f"GW{event}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_state(event: int) -> dict:
    p = pd_root(event) / "state.json"
    return json.loads(p.read_text()) if p.exists() else {"event": event, "heavy": {"status": "pending", "attempts": 0}, "verify": {"status": "pending"}, "refresh": {"status": "pending"}, "log": [], "fallback": None}


def save_state(event: int, st: dict) -> None:
    p = pd_root(event) / "state.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=2, default=str))
    tmp.replace(p)


def note(st: dict, kind: str, detail: str, now: datetime) -> None:
    st["log"].append({"at": now.isoformat(), "kind": kind, "detail": detail})
    _logger().info("predeadline GW%s %s: %s", st["event"], kind, detail)


def store_last_good(event: int, side: str, summary: dict, meta: dict, shadow_dir: Path | None = None) -> Path:
    """Atomically replace the retained recommendation of one side; every version is also kept under history/ (append-only)."""
    base = pd_root(event)
    tmp = base / f".tmp_{side}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    (tmp / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    (tmp / "meta.json").write_text(json.dumps({**meta, "stored_at": datetime.now(UTC).isoformat()}, indent=2, default=str))
    if shadow_dir is not None:
        for f in ("players.parquet", "projections.parquet"):
            if (shadow_dir / f).exists():
                shutil.copy2(shadow_dir / f, tmp / f)
    dest = base / "last_good" / side
    dest.parent.mkdir(exist_ok=True)
    hist = base / "history" / f"{_stamp()}{datetime.now(UTC).microsecond:06d}_{side}"
    hist.parent.mkdir(exist_ok=True)
    shutil.copytree(tmp, hist)
    shutil.rmtree(dest, ignore_errors=True)
    tmp.replace(dest)
    return dest


def last_good(event: int, side: str) -> dict | None:
    d = pd_root(event) / "last_good" / side
    if not (d / "summary.json").exists():
        return None
    return {"summary": json.loads((d / "summary.json").read_text()), "meta": json.loads((d / "meta.json").read_text()), "dir": d}


# ---------------------------------------------------------------------------------------------- material change
def watch_set(summary: dict, top_projected: list[int] | None = None) -> set[int]:
    """Players whose news or price can change the recommendation: the squad, every first-week transfer, captains, top projections."""
    ids: set[int] = set()
    for p in summary.get("squad_state", {}).get("picks", []):
        ids.add(int(p["element"]))
    for plan in summary.get("plans", {}).values():
        gp = plan["gw_plans"][0]
        for k in ("transfers_in", "transfers_out", "lineup", "bench"):
            ids.update(int(i) for i in gp.get(k, []))
        for k in ("captain", "vice_captain"):
            if gp.get(k) is not None:
                ids.add(int(gp[k]))
    ids.update(int(i) for i in (top_projected or []))
    return ids


def squad_hash(summary_or_state: dict) -> str:
    st = summary_or_state.get("squad_state", summary_or_state)
    picks = sorted(int(p["element"]) for p in st.get("picks", []))
    return f"{st.get('bank')}|{st.get('free_transfers')}|" + ",".join(map(str, picks))


def material_changes(prev_players: pd.DataFrame, cur_players: pd.DataFrame, watch: set[int], prev_squad: str, cur_squad: str, prev_deadline: str | None, cur_deadline: str | None,
                     prev_kickoffs: dict | None = None, cur_kickoffs: dict | None = None) -> list[dict]:
    out: list[dict] = []
    if prev_squad != cur_squad:
        out.append({"kind": "squad_changed", "before": prev_squad, "after": cur_squad})
    if prev_deadline and cur_deadline and prev_deadline != cur_deadline:
        out.append({"kind": "deadline_changed", "before": prev_deadline, "after": cur_deadline})
    if prev_kickoffs is not None and cur_kickoffs is not None and prev_kickoffs != cur_kickoffs:
        moved = sorted(k for k in set(prev_kickoffs) | set(cur_kickoffs) if prev_kickoffs.get(k) != cur_kickoffs.get(k))
        out.append({"kind": "fixtures_changed", "fixtures": moved[:10], "count": len(moved)})
    a = prev_players.set_index("id") if "id" in prev_players.columns else prev_players
    b = cur_players.set_index("id") if "id" in cur_players.columns else cur_players
    for pid in sorted(watch & set(a.index) & set(b.index)):
        x, y = a.loc[pid], b.loc[pid]
        cx = 100.0 if pd.isna(x.get("chance_of_playing_next_round")) else float(x["chance_of_playing_next_round"])
        cy = 100.0 if pd.isna(y.get("chance_of_playing_next_round")) else float(y["chance_of_playing_next_round"])
        if x.get("status") != y.get("status"):
            out.append({"kind": "status_changed", "player": int(pid), "name": y.get("web_name"), "before": x.get("status"), "after": y.get("status")})
        elif abs(cx - cy) >= WATCH_CHANCE_DELTA:
            out.append({"kind": "chance_of_playing_changed", "player": int(pid), "name": y.get("web_name"), "before": cx, "after": cy})
        elif (x.get("news") or "") != (y.get("news") or "") and y.get("status") != "a":
            out.append({"kind": "news_changed", "player": int(pid), "name": y.get("web_name"), "before": x.get("news"), "after": y.get("news")})
        if int(x.get("now_cost", 0)) != int(y.get("now_cost", 0)):
            out.append({"kind": "price_changed", "player": int(pid), "name": y.get("web_name"), "before": int(x["now_cost"]), "after": int(y["now_cost"])})
    return out


# ---------------------------------------------------------------------------------------------- dependencies (injectable for tests)
@dataclass
class Deps:
    run_shadow: Callable[..., dict] | None = None
    run_candidates: Callable[[], dict] | None = None
    fetch_light: Callable[[], dict] | None = None
    production_latest: Callable[[], dict | None] | None = None
    awake: Callable[[float], object] | None = None
    run_decision: Callable[..., dict] | None = None  # Stage 9: the decision-selection pipeline's scheduled reassessment (optional; failure-isolated; never changes the standard result)
    extra: dict = field(default_factory=dict)


class _caffeinate:
    """Hold an idle-sleep assertion while a run is in progress. A sleeping Mac cannot run the job at all, so this only protects a run
    that has started; it cannot wake a sleeping machine (see docs/v2/FORWARD_TEST.md for how to keep the machine awake)."""

    def __init__(self, seconds: float):
        self.seconds = max(int(seconds), 60)
        self.proc = None

    def __enter__(self):
        try:
            self.proc = subprocess.Popen(["caffeinate", "-i", "-m", "-t", str(self.seconds)])  # noqa: S603, S607
        except OSError:
            self.proc = None
        return self

    def __exit__(self, *a):
        if self.proc:
            self.proc.terminate()


def _run_module(cmd: list[str], timeout_s: float) -> dict:
    """``python -m <cmd>`` in its own process group with a hard timeout (the whole group is killed); the last JSON object it prints is returned."""
    import os
    import signal
    import sys

    proc = subprocess.Popen([sys.executable, *cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=str(config.PROJECT_ROOT), start_new_session=True)  # noqa: S603
    try:
        out, _ = proc.communicate(timeout=max(60.0, timeout_s))
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        return {"error": "decision reassessment timed out and was killed"}
    try:
        return json.loads(out[out.rindex("\n{") + 1 :] if "\n{" in out else out[out.index("{") :])
    except (ValueError, json.JSONDecodeError):
        return {"returncode": proc.returncode, "tail": out[-300:], "error": "no result from the reassessment"}


def _decision_hook(event: int, stamp: str | None, timeout_s: float, notify: bool = False) -> dict:
    """Reassess the decision: the one-click engine (cached, inside its own time budget) when at least four minutes remain, else or on failure the legacy reassessment
    (``decision auto``: reuse or stale re-score). Writes only to the ledger's engine/ and decision/ areas, never the standard recommendation files."""
    import time as _time

    t0 = _time.monotonic()
    if timeout_s >= 240:
        r = _run_module(["-m", "elitefpl.engine", "run", "--budget", str(int(min(600, timeout_s - 30)))], timeout_s)
        if r.get("status") in ("verified", "qualified"):
            return {"event": event, "path": "engine", "run_dir": r.get("run_dir"), "action": r.get("action"), "confidence": r.get("confidence")}
        if r.get("state") == "already_running":
            return {"event": event, "path": "engine_already_running"}
    left = timeout_s - (_time.monotonic() - t0)
    cmd = ["-m", "elitefpl.decision", "auto", "--event", str(event), *(["--stamp", stamp] if stamp else []), *(["--notify"] if notify else [])]
    return _run_module(cmd, left)


def _default_deps() -> Deps:
    from elitefpl.forward import candidates, shadow

    def fetch_light() -> dict:
        from elitefpl.data.fpl_client import FPLClient
        from elitefpl.data.ingest import players_frame
        from elitefpl.data.myteam import load_squad_state

        c = FPLClient()
        boot = c.bootstrap(force=True)
        fx = c.fixtures(force=True)
        state = load_squad_state(config.MANAGER_ID, c, bootstrap=boot, force=True)
        nxt = next((e for e in boot["events"] if e.get("is_next")), None)
        return {"players": players_frame(boot), "squad_hash": squad_hash(state.to_dict()), "deadline": pd.Timestamp(nxt["deadline_time"]).isoformat() if nxt else None,
                "kickoffs": {int(f["id"]): f.get("kickoff_time") for f in fx if nxt and f.get("event") == nxt["id"]}, "fetched_at": datetime.now(UTC).isoformat()}

    def production_latest() -> dict | None:
        p = shadow.PROD_REPO / "data" / "processed" / "latest" / "summary.json"
        return json.loads(p.read_text()) if p.exists() else None

    return Deps(run_shadow=shadow.run_shadow, run_candidates=candidates.run_candidates, fetch_light=fetch_light, production_latest=production_latest, awake=_caffeinate, run_decision=_decision_hook)


class _null:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


# ---------------------------------------------------------------------------------------------- phases
def _on_side_factory(event: int, st: dict, now_fn: Callable[[], datetime], holder: dict):
    def cb(name: str, summary: dict | None, run: dict) -> None:
        t = now_fn()
        st.setdefault("sides", {})[name] = {k: run.get(k) for k in ("returncode", "timed_out", "seconds", "valid", "validity_note", "skipped", "generated_at", "fast")}
        if summary is not None and run.get("valid"):
            holder[name] = summary
            store_last_good(event, name, summary, {"side": name, "generated_at": run.get("generated_at"), "frozen_at": run.get("frozen_at") or holder.get("frozen_at"), "fast": run.get("fast"),
                                                   "seconds": run.get("seconds")}, shadow_dir=run.get("archive_dir"))
            note(st, f"{name}_valid", f"validated recommendation stored ({run.get('seconds')} s, fast={run.get('fast')})", t)
        else:
            note(st, f"{name}_failed", run.get("validity_note") or run.get("skipped") or "no valid summary", t)
        save_state(event, st)
    return cb


def run_heavy(event: int, deadline: datetime, st: dict, deps: Deps, now_fn: Callable[[], datetime]) -> None:
    now = now_fn()
    st["heavy"].update({"status": "running", "started": now.isoformat(), "attempts": st["heavy"].get("attempts", 0) + 1})
    save_state(event, st)
    cutoff = deadline - timedelta(minutes=HEAVY_CUTOFF_MIN)
    holder: dict = {}
    with deps.awake((cutoff - now).total_seconds() + 600) if deps.awake else _null():
        try:
            res = deps.run_shadow(end_by=cutoff, fast=False, challenger="D4", on_side_done=_on_side_factory(event, st, now_fn, holder))
            st["heavy"]["shadow_stamp"], holder["frozen_at"] = res.get("stamp"), res.get("frozen_at")
            st["heavy"]["identical_information"] = res.get("identical_information")
        except Exception as err:  # noqa: BLE001 - recorded; the fallbacks below keep a recommendation available
            note(st, "heavy_error", f"{type(err).__name__}: {err}", now_fn())
        if "production" not in holder and (cutoff - now_fn()).total_seconds() > 600:
            note(st, "production_retry", "re-running production in fast mode", now_fn())
            try:
                deps.run_shadow(only=("production",), end_by=cutoff, fast=True, challenger=None, on_side_done=_on_side_factory(event, st, now_fn, holder))
            except Exception as err:  # noqa: BLE001
                note(st, "production_retry_error", f"{type(err).__name__}: {err}", now_fn())
        if (cutoff - now_fn()).total_seconds() > 240 and deps.run_candidates:
            try:
                st["heavy"]["candidates"] = deps.run_candidates()
            except Exception as err:  # noqa: BLE001
                note(st, "candidates_error", f"{type(err).__name__}: {err}", now_fn())
    if deps.run_decision and (cutoff - now_fn()).total_seconds() > 240:  # the decision layer reuses sealed evidence; it cannot delay or alter the standard recommendation stored above
        try:
            st["heavy"]["decision"] = deps.run_decision(event, st["heavy"].get("shadow_stamp"), (cutoff - now_fn()).total_seconds())
            note(st, "decision_layer", json.dumps({k: v for k, v in st["heavy"]["decision"].items() if k in ("path", "complete", "run_id", "error", "reason")}), now_fn())
        except Exception as err:  # noqa: BLE001
            note(st, "decision_layer_error", f"{type(err).__name__}: {err}", now_fn())
    have = last_good(event, "production")
    if have is None:
        latest = deps.production_latest() if deps.production_latest else None
        if latest and (latest.get("next_event") or {}).get("id") == event:
            st["fallback"] = {"source": "production's own latest summary", "generated_at": latest.get("generated_at")}
            note(st, "fallback", "no validated production recommendation from this job; using production's own latest summary", now_fn())
        else:
            st["fallback"] = {"source": "none"}
            note(st, "no_recommendation", "NO validated recommendation available for this gameweek", now_fn())
    st["heavy"]["status"] = "done" if have is not None else "failed"
    st["heavy"]["finished"] = now_fn().isoformat()
    st["heavy"]["partial"] = "staging" not in holder
    save_state(event, st)


def run_refresh(event: int, deadline: datetime, st: dict, deps: Deps, now_fn: Callable[[], datetime], hook_until: datetime | None = None) -> None:
    now = now_fn()
    left = (deadline - now).total_seconds() / 60
    hook_until = hook_until or deadline - timedelta(minutes=2)  # the decision layer may never run past this instant (the verification phase passes deadline - 20 minutes)
    base = last_good(event, "production")
    try:
        cur = deps.fetch_light()
    except Exception as err:  # noqa: BLE001
        st["refresh"].update({"status": "fetch_failed", "checked_at": now.isoformat(), "error": f"{type(err).__name__}: {err}"})
        note(st, "refresh_fetch_failed", st["refresh"]["error"], now)
        save_state(event, st)
        return
    if base is None or not (base["dir"] / "players.parquet").exists():
        st["refresh"].update({"status": "no_baseline", "checked_at": now.isoformat(), "data_fetched_at": cur["fetched_at"]})
        note(st, "refresh_no_baseline", "no stored production baseline to compare with", now)
        save_state(event, st)
        return
    summary = base["summary"]
    prev_players = pd.read_parquet(base["dir"] / "players.parquet")
    top: list[int] = []
    p_path = base["dir"] / "projections.parquet"
    if p_path.exists():
        pr = pd.read_parquet(p_path)
        col = f"{event}_Pts"
        if col in pr.columns:
            top = pr.nlargest(8, col)["player_id"].tolist()
    changes = material_changes(prev_players, cur["players"], watch_set(summary, top), squad_hash(summary), cur["squad_hash"], (summary.get("next_event") or {}).get("deadline"), cur["deadline"])
    sig = json.dumps(changes, sort_keys=True, default=str)
    st["refresh"].update({"checked_at": now.isoformat(), "data_fetched_at": cur["fetched_at"], "minutes_left": round(left, 1), "material_changes": changes})
    if not changes:
        st["refresh"]["status"] = "no_material_change"
        note(st, "refresh_ok", "no material change since the last validated recommendation", now)
        if deps.run_decision:  # reassess the decision evidence against the same data: every sealed stage is reused, only the live state and verification are redone (about a minute)
            try:
                st["refresh"]["decision"] = deps.run_decision(event, None, max(60.0, (hook_until - now_fn()).total_seconds()))
            except Exception as err:  # noqa: BLE001
                note(st, "decision_layer_error", f"{type(err).__name__}: {err}", now)
        save_state(event, st)
        return
    if st["refresh"].get("reoptimised_for") == sig:
        st["refresh"]["status"] = "already_reoptimised"
        save_state(event, st)
        return
    if left < REOPT_MIN_LEFT:
        st["refresh"]["status"] = "material_change_no_time"
        note(st, "refresh_no_time", f"{len(changes)} material change(s) but only {left:.0f} min left; keeping the last validated recommendation", now)
        save_state(event, st)
        return
    note(st, "refresh_reopt", f"{len(changes)} material change(s); re-optimising in fast mode ({left:.0f} min left)", now)
    st["refresh"]["status"] = "reoptimising"
    save_state(event, st)
    holder: dict = {}
    end_by = deadline - timedelta(minutes=REOPT_CUTOFF_MIN)
    with deps.awake((end_by - now).total_seconds() + 300) if deps.awake else _null():
        try:
            res = deps.run_shadow(end_by=end_by, fast=True, challenger="D4", on_side_done=_on_side_factory(event, st, now_fn, holder))
            holder["frozen_at"] = res.get("frozen_at")
        except Exception as err:  # noqa: BLE001
            note(st, "refresh_reopt_error", f"{type(err).__name__}: {err}", now_fn())
    st["refresh"]["reoptimised_for"] = sig
    st["refresh"]["status"] = "reoptimised" if "production" in holder else "reopt_failed_kept_last_good"
    if st["refresh"]["status"] == "reoptimised" and deps.run_decision:  # re-score the decision under the new information (also re-tests the Triple Captain's timing); an alert if it changed
        try:
            st["refresh"]["decision"] = deps.run_decision(event, None, max(60.0, (hook_until - now_fn()).total_seconds()), True)
        except Exception as err:  # noqa: BLE001
            note(st, "decision_layer_error", f"{type(err).__name__}: {err}", now_fn())
    save_state(event, st)


def run_verify(event: int, deadline: datetime, st: dict, deps: Deps, now_fn: Callable[[], datetime]) -> None:
    """Decision verification (45-30 minutes before the deadline), so that the FINAL recommendation exists at least 20 minutes before it. It repeats the final refresh's material-change check against the
    freshest public data (and re-optimises in fast mode if something changed), then reassesses the decision layer (reuse the sealed evidence, or re-score the plans under the new information, which also
    re-tests the Triple Captain's timing) and delivers the result. The final refresh phase that follows is then only a last-minute alert."""
    import copy

    now = now_fn()
    v = st.setdefault("verify", {"status": "pending"})
    v.update({"status": "running", "started": now.isoformat(), "attempts": v.get("attempts", 0) + 1})
    save_state(event, st)
    saved = copy.deepcopy(st["refresh"])
    st["refresh"] = {"status": "pending"}
    try:
        run_refresh(event, deadline, st, deps, now_fn, hook_until=deadline - timedelta(minutes=DELIVERY_DEADLINE_MIN))  # material-change detection and, if needed, fast re-optimisation + re-scoring
    except Exception as err:  # noqa: BLE001
        note(st, "verify_refresh_error", f"{type(err).__name__}: {err}", now_fn())
    vr = st["refresh"]
    st["refresh"] = saved  # the real final-refresh phase still runs later against the (possibly newer) last-good baseline
    decision = vr.get("decision") if vr.get("status") == "reoptimised" else None  # after a re-optimisation the hook already re-scored and notified; otherwise deliver (and notify) now
    if decision is None and deps.run_decision:
        try:
            decision = deps.run_decision(event, None, max(60.0, (deadline - now_fn()).total_seconds() - DELIVERY_DEADLINE_MIN * 60), True)
        except Exception as err:  # noqa: BLE001
            note(st, "decision_layer_error", f"{type(err).__name__}: {err}", now_fn())
    done = now_fn()
    mins_left = (deadline - done).total_seconds() / 60
    ok = bool(decision) and "error" not in (decision or {}) and (decision or {}).get("path") != "none"
    v.update({"status": "done" if ok or not deps.run_decision else "failed", "finished": done.isoformat(), "refresh_outcome": {k: vr.get(k) for k in ("status", "material_changes")}, "decision": decision,
              "minutes_before_deadline_at_finish": round(mins_left, 1), "delivered_in_time": mins_left >= DELIVERY_DEADLINE_MIN})
    if not v["delivered_in_time"]:
        note(st, "verify_late", f"the final recommendation finished {mins_left:.0f} min before the deadline (target at least {DELIVERY_DEADLINE_MIN})", done)
    save_state(event, st)


# ---------------------------------------------------------------------------------------------- the clock-driven entry point
def decide(left_min: float, st: dict) -> str | None:
    """Which phase (if any) is due at this moment."""
    h, r = st["heavy"], st["refresh"]
    v = st.get("verify", {"status": "pending"})
    if h["status"] in ("pending", "failed") and HEAVY_LATEST_START_MIN < left_min <= HEAVY_START_MIN and h.get("attempts", 0) < 2:
        return "heavy"
    if VERIFY_LAST_MIN <= left_min <= VERIFY_FIRST_MIN and v["status"] in ("pending", "failed") and v.get("attempts", 0) < 2:
        return "verify"
    if REFRESH_LAST_MIN <= left_min <= REFRESH_FIRST_MIN and r["status"] not in ("reoptimised", "already_reoptimised"):
        return "refresh"
    return None


def tick(now: datetime | None = None, deps: Deps | None = None) -> dict:
    now_fn = (lambda: now) if now is not None else (lambda: datetime.now(UTC))
    h = read_health()
    if not h.get("next_deadline"):
        return {"idle": "no deadline known (run `elitefpl snapshot` first)"}
    event, deadline = int(h["next_event"]), datetime.fromisoformat(h["next_deadline"])
    left = (deadline - now_fn()).total_seconds() / 60
    if left < 0 or left > HEAVY_START_MIN:
        return {"idle": f"deadline in {left:.0f} min", "event": event}
    try:
        with _Lock(LOCK):
            st = load_state(event)
            if st["heavy"]["status"] == "running":  # a previous run died without cleaning up (the lock proves nobody holds it)
                note(st, "stale_running", "previous run did not finish; treated as failed", now_fn())
                st["heavy"]["status"] = "failed"
            phase = decide(left, st)
            if phase is None:
                return {"idle": f"nothing due ({left:.0f} min to deadline)", "event": event, "heavy": st["heavy"]["status"], "refresh": st["refresh"]["status"]}
            deps = deps or _default_deps()
            {"heavy": run_heavy, "verify": run_verify, "refresh": run_refresh}[phase](event, deadline, st, deps, now_fn)
            write_latest(event, st, deadline, now_fn())
            return {"event": event, "phase": phase, "heavy": st["heavy"]["status"], "refresh": st["refresh"]["status"], "fallback": st.get("fallback")}
    except SnapshotBusy:
        return {"skipped": "busy: another pre-deadline run is in progress"}
    except Exception as err:  # noqa: BLE001 - never raised into launchd; recorded
        _logger().error("predeadline tick failed: %s: %s", type(err).__name__, err)
        return {"error": f"{type(err).__name__}: {err}"}


# ---------------------------------------------------------------------------------------------- the human-readable result
def _plan_lines(summary: dict | None, label: str) -> list[str]:
    if not summary or "recommended" not in summary.get("plans", {}):
        return [f"- {label}: none"]
    g = summary["plans"]["recommended"]["gw_plans"][0]
    moves = ", ".join(f"{o} -> {i}" for o, i in zip(g.get("transfers_out_names", []), g.get("transfers_in_names", []), strict=False)) or "no transfer (roll)"
    return [f"- **{label}**: {moves}; hits {g.get('hits', 0)}; captain **{g.get('captain_name')}**, vice {g.get('vice_captain_name')}; chip: {g.get('chip') or 'none'}; expected XI points {g.get('xp_lineup', 0):.1f}"]


def write_latest(event: int, st: dict, deadline: datetime, now: datetime) -> Path:
    prod, stg = last_good(event, "production"), last_good(event, "staging")
    lines = [f"# Latest validated recommendation: GW{event}", "",
             f"Deadline {deadline.isoformat()} ({(deadline - now).total_seconds() / 60:.0f} min away at {now.strftime('%H:%M')} UTC). Read-only: apply every move yourself.", ""]
    src = "production job"
    if prod is None and (st.get("fallback") or {}).get("source") == "production's own latest summary":
        src = "FALLBACK: production's own latest summary (no validated run from this job)"
    lines += [f"Source: {src}", ""]
    lines += _plan_lines(prod["summary"] if prod else None, "Production (control)")
    if stg:
        lines += _plan_lines(stg["summary"], "Staging (control engine, unrestricted pools)")
        ch = stg["summary"].get("challenger")
        if ch and "plans" in ch:
            lines += _plan_lines({"plans": ch["plans"]}, f"Challenger {ch.get('version')}")
        elif ch:
            lines.append(f"- Challenger: failed ({ch.get('error')})")
    lines += ["", "## Freshness and phases"]
    for name, rec in (("production", prod), ("staging", stg)):
        if rec:
            lines.append(f"- {name}: generated {rec['meta'].get('generated_at')}, information frozen {rec['meta'].get('frozen_at')}, fast={rec['meta'].get('fast')}")
    lines.append(f"- heavy phase: {st['heavy']['status']} (attempts {st['heavy'].get('attempts', 0)}, partial={st['heavy'].get('partial')})")
    dec = (st.get("verify") or {}).get("decision") or (st["refresh"].get("decision")) or st["heavy"].get("decision")
    vst = st.get("verify") or {}
    if dec and dec.get("summary"):
        s = dec["summary"]
        lines += ["", "## Decision layer (full GW14 methodology: chip study, candidates, auto-substitutions, captaincy, live verification)", f"- path: {dec.get('path')}; run {dec.get('run_id')}; report: {s.get('report')}",
                  f"- **chip: {s.get('chip') or 'none'}; transfers: {s.get('transfers') or 'roll'}; captain {s.get('captain')}, vice {s.get('vice')}**; confidence: {s.get('confidence')}",
                  f"- XI: {s.get('xi')}; bench: {s.get('bench')}", f"- live verification: {'all checks pass' if s.get('verify_all_ok') else 'SOME CHECKS FAIL: read the report'}; late: {s.get('minutes_before_deadline')} min before the deadline"]
        if vst:
            lines.append(f"- decision verification phase: {vst.get('status')}, finished {vst.get('minutes_before_deadline_at_finish')} min before the deadline (delivered in time: {vst.get('delivered_in_time')})")
    elif dec:
        lines += ["", f"## Decision layer: {dec.get('path') or dec.get('error') or dec.get('reason') or 'no result'}"]
    r = st["refresh"]
    lines.append(f"- final refresh: {r['status']} (checked {r.get('checked_at')}, data fetched {r.get('data_fetched_at')})")
    if r.get("material_changes"):
        lines += ["", "## Material changes found at the final refresh"] + [f"- {c}" for c in r["material_changes"]]
    bad = [e for e in st["log"] if "failed" in e["kind"] or "error" in e["kind"] or e["kind"] in ("no_recommendation", "fallback", "refresh_no_time")]
    if bad:
        lines += ["", "## Problems"] + [f"- {e['at'][11:19]} {e['kind']}: {e['detail']}" for e in bad[-10:]]
    out = pd_root(event) / "LATEST_RECOMMENDATION.md"
    out.write_text("\n".join(lines) + "\n")
    (ledger_dir() / "LATEST_RECOMMENDATION.md").write_text("\n".join(lines) + "\n")
    return out


def run_if_due(now: datetime | None = None) -> dict:
    return tick(now)
