"""Reliable refresh for the staging dashboard (Stage 4, S4.5).

Why this exists. The dashboard's old refresh button ran ``subprocess.run`` inside Streamlit's script thread for 6-10 minutes. Streamlit interrupts that thread
whenever the browser session reruns or disconnects, and ``subprocess.run`` kills its child when interrupted, so a refresh could die silently with its output
lost (observed 2026-12-04: the STAGING refresh died at 16:16 UTC, no summary written, no log). Here the refresh is a **detached process** that

  1. takes an exclusive lock (no overlapping refreshes) and writes a status file the page can poll;
  2. freezes the public data once and runs the staging pipeline (control engine, the D4 challenger and the robustness re-solves) in an **isolated work
     directory**, with an explicit timeout and a process-group kill;
  3. validates the output (right gameweek, recommended plan present and legal) and only then **publishes atomically** over ``processed/latest``;
  4. on any failure leaves the last validated result untouched and records why (status file + log).

Read-only with respect to FPL: only public endpoints are read; no authentication, no transfers.

    python -m elitefpl.app.refresh run [--challenger D4] [--sensitivity 16] [--timeout 2700]
    python -m elitefpl.app.refresh status
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from elitefpl import config
from elitefpl.forward.shadow import _kill_tree, freeze_information, seed_work_dir, side_is_valid

KEEP_FAILED_WORK_DIRS = 3


def paths() -> dict[str, Path]:
    """Resolved at call time so that tests (and ``ELITEFPL_DATA_DIR``) can relocate everything."""
    d = config.DATA_DIR
    return {"status": d / "refresh_status.json", "lock": d / ".refresh.lock", "work": d / "refresh_work", "logs": d / "refresh_logs",
            "latest": config.PROCESSED_DIR / "latest", "processed": config.PROCESSED_DIR, "reports": config.REPORTS_DIR, "cache": config.CACHE_DIR, "data": d}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str))
    tmp.replace(path)


def _pid_alive(pid: int | None) -> bool:
    """True only for a live process. An exited but unreaped child (a zombie) still answers ``kill(pid, 0)``; it is not alive: otherwise a refresh killed while its parent (the dashboard) keeps
    running would look 'running' forever and block every later refresh (found by failure injection, Stage 5)."""
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except (ProcessLookupError, ValueError):
        return False
    except PermissionError:
        return True
    try:
        stat = subprocess.run(["ps", "-o", "stat=", "-p", str(int(pid))], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return True
    return bool(stat) and not stat.startswith("Z")


def _kill_group(pgid: int | None) -> None:
    if not pgid:
        return
    try:
        os.killpg(int(pgid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError, ValueError):
        pass


def read_status() -> dict:
    """The last recorded refresh outcome. A 'running' state whose process is gone is reported as interrupted, never as still running."""
    p = paths()["status"]
    if not p.exists():
        return {"state": "never"}
    try:
        st = json.loads(p.read_text())
    except (OSError, ValueError):
        return {"state": "unknown", "reason": "status file unreadable"}
    if st.get("state") == "running":
        too_old = False
        try:
            too_old = (datetime.now(UTC) - datetime.fromisoformat(st["started_at"])).total_seconds() > float(st.get("timeout_s", 2700.0)) + 900.0
        except (KeyError, ValueError):
            pass
        alive = _pid_alive(st.get("pid"))
        if not alive or too_old:
            st = {**st, "state": "failed", "reason": "the refresh process ended without recording a result (interrupted)" if not alive else "the refresh outlived its time limit (treated as failed)",
                  "finished_at": st.get("finished_at")}
    return st


def is_running() -> bool:
    return read_status().get("state") == "running"


def _acquire(lock: Path) -> bool:
    lock.parent.mkdir(parents=True, exist_ok=True)
    if lock.exists():
        try:
            holder = int(lock.read_text().strip() or 0)
        except ValueError:
            holder = 0
        if _pid_alive(holder) and holder != os.getpid():
            return False
        lock.unlink(missing_ok=True)  # stale lock of a dead process
    lock.write_text(str(os.getpid()))
    return True


def _default_runner(cmd: list[str], env: dict, cwd: Path, log_path: Path, timeout_s: float, on_start=None) -> dict:
    t0 = time.time()
    timed_out = False
    with open(log_path, "w") as fh:
        proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)  # noqa: S603
        if on_start:
            on_start(proc.pid)  # the pipeline's own process group: recorded so that an interrupted refresh can be cleaned up
        try:
            rc = proc.wait(timeout=max(timeout_s, 1))
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(proc)
            proc.wait()
            rc = None
    return {"returncode": rc, "timed_out": timed_out, "seconds": round(time.time() - t0, 1)}


def _default_freezer(frozen: Path, entry_id: int, reuse_cache: Path) -> dict:
    """Fetch the public data once into ``frozen`` and read the next gameweek from it."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.ingest import fetch_snapshot

    info = freeze_information(frozen, entry_id, reuse=[reuse_cache])
    info["next_event"] = int(fetch_snapshot(FPLClient(cache_dir=frozen, offline=True), with_summaries=False).next_event["id"])
    return info


def validate_output(latest: Path, expected_event: int, challenger: str | None) -> tuple[bool, str, list[str]]:
    """(ok, reason, warnings). Publishing requires a readable summary for the expected gameweek whose recommended plan passed the legality checker."""
    sp = latest / "summary.json"
    if not sp.exists():
        return False, "the run wrote no summary.json", []
    try:
        summary = json.loads(sp.read_text())
    except ValueError:
        return False, "summary.json is unreadable", []
    ok, why = side_is_valid(summary, expected_event)
    if not ok:
        return False, why, []
    warnings = []
    bad = [k for k, v in (summary.get("validation") or {}).items() if not v.get("ok")]
    if bad:
        warnings.append("plans failing the legality check (not used for the recommendation): " + ", ".join(bad))
    if summary.get("solve_failures"):
        warnings.append(f"{len(summary['solve_failures'])} solve(s) failed and are omitted")
    if challenger and "challenger" not in summary:
        warnings.append(f"challenger {challenger} produced no plans (control result published without it)")
    return True, "ok", warnings


def publish(work_latest: Path, work_reports: Path, work_runs: Path | None, stamp: str) -> None:
    """Replace ``processed/latest`` by the validated directory (two renames; the previous result is kept as ``latest.prev``) and copy the reports."""
    p = paths()
    incoming = p["processed"] / f"latest.incoming-{stamp}"
    shutil.copytree(work_latest, incoming)
    if p["latest"].exists():
        prev = p["processed"] / "latest.prev"
        shutil.rmtree(prev, ignore_errors=True)
        os.replace(p["latest"], prev)
    os.replace(incoming, p["latest"])
    p["reports"].mkdir(parents=True, exist_ok=True)
    for rep in work_reports.glob("*.md"):
        shutil.copy2(rep, p["reports"] / rep.name)
    if work_runs is not None and work_runs.exists():
        shutil.copytree(work_runs, p["processed"] / "runs", dirs_exist_ok=True)


def _prune(work_root: Path) -> None:
    dirs = sorted((d for d in work_root.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime) if work_root.exists() else []
    for d in dirs[:-KEEP_FAILED_WORK_DIRS]:
        shutil.rmtree(d, ignore_errors=True)


def run_refresh(challenger: str | None = "D4", sensitivity: int = 16, timeout_s: float = 2700.0, runner=None, freezer=None, entry_id: int | None = None) -> dict:
    """Run one refresh to completion. ``runner`` and ``freezer`` are injectable for tests. Never raises: every outcome is recorded in the status file."""
    p = paths()
    runner = runner or _default_runner
    entry_id = entry_id or config.MANAGER_ID
    prev = read_status()
    if prev.get("state") == "failed" and prev.get("pipeline_pid") and not prev.get("finished_at") and not _pid_alive(prev.get("pid")):
        _kill_group(prev["pipeline_pid"])  # the refresh process of an earlier run died abruptly: stop the pipeline it left behind
    if not _acquire(p["lock"]):
        return {"state": "already_running", **{k: v for k, v in read_status().items() if k in ("started_at", "pid")}}
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    started = _now()
    status = {"state": "running", "pid": os.getpid(), "started_at": started, "challenger": challenger, "sensitivity": sensitivity, "stamp": stamp, "timeout_s": timeout_s}
    _write_json(p["status"], status)
    work = p["work"] / stamp
    log_path = p["logs"] / f"{stamp}.log"
    try:
        p["logs"].mkdir(parents=True, exist_ok=True)
        frozen = work / "frozen_cache"
        info = (freezer or (lambda f: _default_freezer(f, entry_id, p["cache"])))(frozen)
        status["data_fetched_at"] = info.get("captured_at")
        expected_event = int(info["next_event"])
        work_data = work / "data"
        seed_work_dir(work_data, frozen, p["data"])
        cmd = [sys.executable, "-m", "elitefpl.cli", "run", *(["--challenger", challenger] if challenger else []), "--sensitivity", str(int(sensitivity))]
        env = {**os.environ, "ELITEFPL_DATA_DIR": str(work_data), "PYTHONWARNINGS": "ignore"}
        env.pop("ELITEFPL_LEDGER_DIR", None)  # a dashboard refresh is not a forward-test record
        def note_pipeline(pid: int) -> None:
            status["pipeline_pid"] = pid
            _write_json(p["status"], status)

        run = runner(cmd, env, config.PROJECT_ROOT, log_path, timeout_s, on_start=note_pipeline) if runner is _default_runner else runner(cmd, env, config.PROJECT_ROOT, log_path, timeout_s)
        status.update(run)
        latest = work_data / "processed" / "latest"
        if run.get("timed_out"):
            raise RuntimeError(f"the pipeline did not finish within {timeout_s:.0f} s and was stopped")
        if run.get("returncode") not in (0, 2):  # 2 = ran to completion but some plan failed the legality checker (judged below)
            raise RuntimeError(f"the pipeline exited with code {run.get('returncode')}")
        ok, why, warnings = validate_output(latest, expected_event, challenger)
        if not ok:
            raise RuntimeError(f"output rejected: {why}")
        publish(latest, work_data / "reports", work_data / "processed" / "runs", stamp)
        summary = json.loads((p["latest"] / "summary.json").read_text())
        status.update({"state": "ok", "finished_at": _now(), "event": expected_event, "generated_at": summary.get("generated_at"), "warnings": warnings,
                       "challenger_published": "challenger" in summary, "log": str(log_path)})
        shutil.rmtree(work, ignore_errors=True)
    except Exception as err:  # noqa: BLE001 - recorded, never raised: the last validated result stays in place
        tail = ""
        try:
            tail = "\n".join(log_path.read_text(errors="replace").splitlines()[-12:])
        except OSError:
            pass
        status.update({"state": "failed", "finished_at": _now(), "reason": f"{type(err).__name__}: {err}", "log": str(log_path), "log_tail": tail,
                       "kept_last_validated": p["latest"].exists()})
        _prune(p["work"])
    finally:
        p["lock"].unlink(missing_ok=True)
        _write_json(p["status"], status)
    return status


def start_detached(challenger: str | None = "D4", sensitivity: int = 16, timeout_s: float = 2700.0) -> dict:
    """Start ``run_refresh`` in its own session so that closing the page or rerunning Streamlit cannot kill it. Returns immediately."""
    if is_running():
        return {**read_status(), "note": "a refresh is already running"}
    p = paths()
    p["logs"].mkdir(parents=True, exist_ok=True)
    out = open(p["logs"] / "launcher.log", "ab")  # noqa: SIM115 - handed to the child
    cmd = [sys.executable, "-m", "elitefpl.app.refresh", "run", "--sensitivity", str(int(sensitivity)), "--timeout", str(int(timeout_s)), *(["--challenger", challenger] if challenger else [])]
    proc = subprocess.Popen(cmd, cwd=config.PROJECT_ROOT, stdout=out, stderr=out, start_new_session=True, env={**os.environ, "PYTHONWARNINGS": "ignore"})  # noqa: S603
    _write_json(p["status"], {"state": "running", "pid": proc.pid, "started_at": _now(), "challenger": challenger, "sensitivity": sensitivity, "stamp": None})
    return read_status()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m elitefpl.app.refresh")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--challenger", default="D4")
    r.add_argument("--sensitivity", type=int, default=16)
    r.add_argument("--timeout", type=float, default=2700.0)
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        print(json.dumps(read_status(), indent=2, default=str))
        return 0
    res = run_refresh(challenger=a.challenger or None, sensitivity=a.sensitivity, timeout_s=a.timeout)
    print(json.dumps({k: v for k, v in res.items() if k != "log_tail"}, indent=2, default=str))
    return 0 if res.get("state") == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
