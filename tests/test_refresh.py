"""Dashboard refresh (Stage 4, S4.5): detached, locked, validated, atomically published, last validated result preserved on failure."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from elitefpl import config
from elitefpl.app import refresh as R


@pytest.fixture()
def data(tmp_path, monkeypatch):
    d = tmp_path / "data"
    for sub in ("cache", "processed/latest", "reports", "raw"):
        (d / sub).mkdir(parents=True)
    monkeypatch.setattr(config, "DATA_DIR", d)
    monkeypatch.setattr(config, "CACHE_DIR", d / "cache")
    monkeypatch.setattr(config, "PROCESSED_DIR", d / "processed")
    monkeypatch.setattr(config, "REPORTS_DIR", d / "reports")
    (d / "processed/latest/summary.json").write_text(json.dumps({"marker": "previous validated result", "next_event": {"id": 14}}))
    return d


def summary(event=14, ok=True, challenger=True):
    s = {"next_event": {"id": event}, "generated_at": "2026-12-04T17:00:00+00:00", "plans": {"recommended": {}},
         "validation": {"recommended": {"ok": ok, "errors": []}}, "solve_failures": []}
    if challenger:
        s["challenger"] = {"name": "D4"}
    return s


def fake_runner(summ=None, rc=0, timed_out=False, write=True):
    def runner(cmd, env, cwd, log_path, timeout_s):
        wd = Path(env["ELITEFPL_DATA_DIR"])
        log_path.write_text("fake pipeline log\n")
        if write:
            (wd / "processed/latest").mkdir(parents=True, exist_ok=True)
            (wd / "processed/latest/summary.json").write_text(json.dumps(summ if summ is not None else summary()))
            (wd / "reports").mkdir(parents=True, exist_ok=True)
            (wd / "reports/gw14_report.md").write_text("# report from the new run\n")
        return {"returncode": rc, "timed_out": timed_out, "seconds": 1.0}
    return runner


def freezer(event=14):
    def f(frozen):
        frozen.mkdir(parents=True, exist_ok=True)
        return {"captured_at": "2026-12-04T17:00:00+00:00", "next_event": event, "files": {}}
    return f


def latest_marker(d):
    return json.loads((d / "processed/latest/summary.json").read_text()).get("marker", "new")


def test_valid_run_is_published_and_previous_result_kept(data):
    st = R.run_refresh(runner=fake_runner(), freezer=freezer())
    assert st["state"] == "ok" and st["challenger_published"] is True
    assert latest_marker(data) == "new"
    assert json.loads((data / "processed/latest.prev/summary.json").read_text())["marker"] == "previous validated result"
    assert (data / "reports/gw14_report.md").read_text().startswith("# report from the new run")
    assert not (data / ".refresh.lock").exists()
    assert R.read_status()["state"] == "ok"


def test_failed_run_leaves_last_validated_result(data):
    st = R.run_refresh(runner=fake_runner(rc=1, write=False), freezer=freezer())
    assert st["state"] == "failed" and "exited with code 1" in st["reason"] and st["kept_last_validated"] is True
    assert latest_marker(data) == "previous validated result"
    assert not (data / ".refresh.lock").exists()


def test_timeout_is_a_failure_and_keeps_last_result(data):
    st = R.run_refresh(runner=fake_runner(rc=None, timed_out=True, write=False), freezer=freezer(), timeout_s=5)
    assert st["state"] == "failed" and "did not finish" in st["reason"]
    assert latest_marker(data) == "previous validated result"


def test_wrong_gameweek_is_rejected(data):
    st = R.run_refresh(runner=fake_runner(summ=summary(event=13)), freezer=freezer(event=14))
    assert st["state"] == "failed" and "another gameweek" in st["reason"]
    assert latest_marker(data) == "previous validated result"


def test_recommended_plan_failing_validation_is_rejected(data):
    st = R.run_refresh(runner=fake_runner(summ=summary(ok=False), rc=2), freezer=freezer())
    assert st["state"] == "failed" and "failed validation" in st["reason"]
    assert latest_marker(data) == "previous validated result"


def test_return_code_two_with_valid_recommended_plan_is_published_with_warning(data):
    s = summary()
    s["validation"]["h5"] = {"ok": False, "errors": ["x"]}
    st = R.run_refresh(runner=fake_runner(summ=s, rc=2), freezer=freezer())
    assert st["state"] == "ok" and any("legality" in w for w in st["warnings"])


def test_missing_challenger_published_with_warning_not_silently(data):
    st = R.run_refresh(runner=fake_runner(summ=summary(challenger=False)), freezer=freezer())
    assert st["state"] == "ok" and st["challenger_published"] is False and any("challenger" in w for w in st["warnings"])


def test_no_summary_written_is_rejected(data):
    st = R.run_refresh(runner=fake_runner(write=False), freezer=freezer())
    assert st["state"] == "failed" and "no summary" in st["reason"]
    assert latest_marker(data) == "previous validated result"


def test_overlapping_refresh_is_refused(data):
    (data / ".refresh.lock").write_text(str(os.getppid()))  # a live process that is not us
    called = []
    st = R.run_refresh(runner=lambda *a, **k: called.append(1), freezer=freezer())
    assert st["state"] == "already_running" and not called
    assert (data / ".refresh.lock").exists()  # not ours: left alone


def test_stale_lock_of_dead_process_is_cleared(data):
    (data / ".refresh.lock").write_text("999999999")
    st = R.run_refresh(runner=fake_runner(), freezer=freezer())
    assert st["state"] == "ok"


def test_running_status_with_dead_process_is_reported_interrupted(data):
    (data / "refresh_status.json").write_text(json.dumps({"state": "running", "pid": 999999999, "started_at": "2026-12-04T17:00:00+00:00"}))
    st = R.read_status()
    assert st["state"] == "failed" and "interrupted" in st["reason"]
    assert not R.is_running()


def test_freezer_failure_is_recorded_not_raised(data):
    def boom(_):
        raise ConnectionError("network down")
    st = R.run_refresh(runner=fake_runner(), freezer=boom)
    assert st["state"] == "failed" and "network down" in st["reason"]
    assert latest_marker(data) == "previous validated result"


def test_zombie_owner_is_not_alive(data):
    """A refresh killed while its parent keeps running leaves an unreaped zombie; it must not look alive (found by real failure injection)."""
    import subprocess
    import sys
    import time

    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"])
    time.sleep(0.8)  # exited, not yet reaped by us
    assert R._pid_alive(p.pid) is False
    p.wait()
    (data / "refresh_status.json").write_text(json.dumps({"state": "running", "pid": p.pid, "started_at": "2026-12-04T17:00:00+00:00", "timeout_s": 2700}))
    assert R.read_status()["state"] == "failed"


def test_running_status_that_outlives_its_timeout_is_failed(data):
    import datetime as dt

    old = (dt.datetime.now(dt.UTC) - dt.timedelta(hours=3)).isoformat()
    (data / "refresh_status.json").write_text(json.dumps({"state": "running", "pid": os.getpid(), "started_at": old, "timeout_s": 600}))
    st = R.read_status()
    assert st["state"] == "failed" and "outlived" in st["reason"]
