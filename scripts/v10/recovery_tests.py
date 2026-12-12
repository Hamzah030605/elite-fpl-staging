#!/usr/bin/env python3
"""Recovery checks of the one-click workflow, with evidence written to <home>/recovery.json. Scratch ledger and engine home only; never live state.

    PYTHONPATH=src .venv/bin/python scripts/v10/recovery_tests.py --home <scratch dir> --seed <ledger dir holding a published recommendation> [--replay <frozen cache>] [--now <iso>]

Cases: dashboard renders; stale and past-deadline banners; browser/launcher closure during a run; duplicate button press; cancel; engine process killed mid-run; network failure.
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
from datetime import UTC, datetime, timedelta
from pathlib import Path

PANEL = "import streamlit as st\nfrom elitefpl.app import oneclick_panel\noneclick_panel.render()\n"


def render(env: dict) -> dict:
    code = ("import json,sys\nfrom streamlit.testing.v1 import AppTest\nat=AppTest.from_file(sys.argv[1], default_timeout=60).run()\n"
            "print('APP '+json.dumps({'exceptions':[str(e.value)[:300] for e in at.exception],'errors':[e.value for e in at.error],'warnings':[w.value for w in at.warning],"
            "'success':[s.value for s in at.success],'buttons':[b.label for b in at.button],'tabs':[t.label for t in at.tabs],'expanders':[e.label for e in at.expander]}))\n")
    p = subprocess.run([sys.executable, "-c", code, env["PANEL"]], env=env, capture_output=True, text=True, timeout=180)  # noqa: S603
    line = next((x for x in p.stdout.splitlines() if x.startswith("APP ")), None)
    return json.loads(line[4:]) if line else {"exceptions": [p.stderr[-600:] or p.stdout[-600:]]}


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def children(pid: int) -> list[int]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout  # noqa: S603, S607
    rows = [tuple(map(int, line.split())) for line in out.split("\n") if line.strip()]
    found, frontier = [], [pid]
    while frontier:
        kids = [c for c, parent in rows if parent in frontier]
        found += kids
        frontier = kids
    return found


def status(home: Path) -> dict:
    try:
        return json.loads((home / "ledger" / "engine" / "status.json").read_text())
    except (OSError, ValueError):
        return {}


def wait(cond, secs: float) -> bool:
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.2)
    return False


def latest(home: Path) -> str:
    p = home / "ledger" / "engine" / "LATEST"
    return p.read_text().strip() if p.exists() else ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--seed", type=Path, required=True)
    ap.add_argument("--replay", type=Path, default=Path.home() / "elite-fpl-shadow-work/GW15_20261212T112505Z/frozen_cache")
    ap.add_argument("--now", default="2026-12-12T11:30:00+00:00")
    a = ap.parse_args()
    home = a.home.resolve()
    if home.exists():
        shutil.rmtree(home)
    (home / "ledger").mkdir(parents=True)
    shutil.copytree(a.seed / "engine", home / "ledger" / "engine", ignore=shutil.ignore_patterns("status.json", "prospective"))
    panel = home / "panel.py"
    panel.write_text(PANEL)
    env = {**os.environ, "ELITEFPL_LEDGER_DIR": str(home / "ledger"), "ELITEFPL_ENGINE_HOME": str(home / "engine"), "PYTHONWARNINGS": "ignore", "PANEL": str(panel)}
    engine = [sys.executable, "-m", "elitefpl.engine"]
    replay = [*engine, "run", "--replay", str(a.replay), "--now", a.now, "--workers", "2", "--no-cache"]
    results: list[dict] = []

    def record(name: str, ok: bool, **evidence) -> None:
        results.append({"case": name, "ok": bool(ok), **evidence})
        (home / "recovery.json").write_text(json.dumps(results, indent=1, default=str))
        print(f"{'PASS' if ok else 'FAIL'} {name} {json.dumps(evidence, default=str)[:240]}", flush=True)

    seeded = latest(home)
    r = render(env)
    record("dashboard_renders_the_published_recommendation", not r["exceptions"] and any("Run Full Gameweek Analysis" in b for b in r["buttons"]) and len(r.get("tabs", [])) == 3,
           tabs=r.get("tabs"), expanders=r.get("expanders"), exceptions=r["exceptions"])

    # stale data and passed deadline must be impossible to miss
    original = Path(seeded) / "recommendation.json"
    base = json.loads(original.read_text())
    for name, deadline_h, age_h, want in (("stale_data_banner", 20, 10, "STALE"), ("passed_deadline_banner", -1, 30, "deadline has passed")):
        run = home / "ledger" / "engine" / "GWx" / name
        run.mkdir(parents=True)
        rec = {**base, "deadline": (datetime.now(UTC) + timedelta(hours=deadline_h)).isoformat(), "data_fetched_at": (datetime.now(UTC) - timedelta(hours=age_h)).isoformat()}
        (run / "recommendation.json").write_text(json.dumps(rec))
        (home / "ledger" / "engine" / "LATEST").write_text(str(run))
        r = render(env)
        shown = [x for x in r["warnings"] + r["errors"] if want in x]
        record(name, not r["exceptions"] and shown, banner=shown[:1], exceptions=r["exceptions"])
    (home / "ledger" / "engine" / "LATEST").write_text(seeded)

    # the launcher (browser tab / dashboard session) goes away while the run continues
    launcher = subprocess.run([*replay[:1], "-c", "import subprocess,sys; p=subprocess.Popen(sys.argv[1:], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); print(p.pid)", *replay], env=env, capture_output=True, text=True, timeout=60)  # noqa: S603
    pid = int(launcher.stdout.strip())
    running = wait(lambda: status(home).get("state") == "running" and status(home).get("stage") in ("screen", "confirm"), 90)
    record("run_survives_the_launcher_closing", running and alive(pid) and launcher.returncode == 0, pid=pid, stage=status(home).get("stage"))
    second = subprocess.run(replay, env=env, capture_output=True, text=True, timeout=120)  # noqa: S603
    record("second_press_is_refused_while_running", "already_running" in second.stdout and second.returncode == 2, stdout=second.stdout.strip()[-200:])
    t0 = time.time()
    subprocess.run([*engine, "cancel"], env=env, capture_output=True, text=True, timeout=60)  # noqa: S603
    stopped = wait(lambda: status(home).get("state") == "cancelled", 180)
    gone = wait(lambda: not alive(pid), 30)
    record("cancel_stops_the_run_and_keeps_the_recommendation", stopped and latest(home) == seeded, seconds_to_stop=round(time.time() - t0, 1), process_gone=gone, latest_unchanged=latest(home) == seeded)

    # the engine process is killed outright (crash, forced quit, power loss of the process)
    proc = subprocess.Popen(replay, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)  # noqa: S603
    started = wait(lambda: status(home).get("pid") == proc.pid and status(home).get("stage") in ("screen", "confirm"), 90)
    wait(lambda: len(children(proc.pid)) >= 2, 30)
    kids = children(proc.pid)
    proc.send_signal(signal.SIGKILL)
    proc.wait(timeout=30)
    orphans_gone = wait(lambda: not any(alive(k) for k in kids), 30)
    shown = subprocess.run([*engine, "status"], env=env, capture_output=True, text=True, timeout=60).stdout  # noqa: S603
    st = json.loads(shown) if shown.strip().startswith("{") else {}
    record("killed_run_is_reported_failed_and_leaves_no_workers", started and st.get("state") == "failed" and orphans_gone and latest(home) == seeded,
           state=st.get("state"), message=st.get("message"), workers=len(kids), workers_gone=orphans_gone, latest_unchanged=latest(home) == seeded)
    r = render(env)
    record("dashboard_shows_the_failure_and_the_last_good_result", not r["exceptions"] and any("failed" in x for x in r["errors"]) and len(r.get("tabs", [])) == 3, errors=r["errors"][:2])
    proc = subprocess.Popen(replay, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)  # noqa: S603
    reclaimed = wait(lambda: status(home).get("pid") == proc.pid and status(home).get("state") == "running" and status(home).get("stage") in ("screen", "confirm"), 90)
    subprocess.run([*engine, "cancel"], env=env, capture_output=True, text=True, timeout=60)  # noqa: S603
    wait(lambda: not alive(proc.pid) or proc.poll() is not None, 180)
    record("next_run_reclaims_the_stale_lock", reclaimed, state_after=status(home).get("state"))

    # no network (every HTTPS request refused): nothing published
    offline = {**env, "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "NO_PROXY": "", "no_proxy": ""}
    t0 = time.time()
    p = subprocess.run([*engine, "run", "--workers", "2"], env=offline, capture_output=True, text=True, timeout=400)  # noqa: S603
    st = status(home)
    record("network_failure_publishes_nothing", p.returncode == 1 and st.get("state") == "failed" and latest(home) == seeded, seconds=round(time.time() - t0, 1), message=st.get("message"), latest_unchanged=latest(home) == seeded)
    r = render(offline)
    record("dashboard_works_offline_with_the_last_result", not r["exceptions"] and len(r.get("tabs", [])) == 3 and any("failed" in x for x in r["errors"]), errors=r["errors"][:2])

    print(f"{sum(x['ok'] for x in results)}/{len(results)} passed -> {home / 'recovery.json'}")
    return 0 if all(x["ok"] for x in results) else 1


if __name__ == "__main__":
    sys.exit(main())
