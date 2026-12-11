"""Fail-closed isolation: no test process can resolve (and so write to) the live ledger or shadow work area, however its environment was inherited. Regression for the 2026-12-11 ledger contamination."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from elitefpl import safety
from elitefpl.forward import ledger, shadow

REPO = Path(__file__).resolve().parents[1]


def _live(tmp_path: Path) -> Path:
    d = tmp_path / "pretend-live-ledger"
    d.mkdir()
    (d / ".LIVE_LEDGER").write_text("live")
    return d


def test_inherited_env_pointing_at_a_marked_live_ledger_is_refused_and_writes_nothing(tmp_path, monkeypatch):
    live = _live(tmp_path)
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(live))  # the exact failure: the variable is inherited / exported
    before = sorted(p.name for p in live.rglob("*"))
    with pytest.raises(safety.LiveStateProtected):
        ledger.ledger_dir()
    assert sorted(p.name for p in live.rglob("*")) == before  # nothing created


def test_marker_applies_to_subdirectories_of_a_live_ledger(tmp_path, monkeypatch):
    live = _live(tmp_path)
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(live / "decision" / "GW99"))
    with pytest.raises(safety.LiveStateProtected):
        ledger.ledger_dir()
    assert not (live / "decision").exists()


def test_the_real_live_locations_are_refused_without_being_touched(monkeypatch):
    home = Path.home()
    for name, env in (("elite-fpl-ledger", "ELITEFPL_LEDGER_DIR"), ("elite-fpl-shadow-work", "ELITEFPL_SHADOW_WORK")):
        live = home / name
        mtime = live.stat().st_mtime if live.exists() else None
        monkeypatch.setenv(env, str(live))
        with pytest.raises(safety.LiveStateProtected):
            (ledger.ledger_dir if env == "ELITEFPL_LEDGER_DIR" else shadow.shadow_work)()
        assert (live.stat().st_mtime if live.exists() else None) == mtime


def test_unknown_locations_are_refused_under_test(tmp_path, monkeypatch):
    elsewhere = Path.home() / "some-unmarked-directory-that-does-not-exist"
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(elsewhere))
    with pytest.raises(safety.LiveStateProtected):
        ledger.ledger_dir()
    assert not elsewhere.exists()  # fail closed: not even created


def test_temp_locations_still_work_under_test(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path / "ok"))
    assert ledger.ledger_dir() == tmp_path / "ok" and (tmp_path / "ok").is_dir()


def _child(code: str, env_extra: dict, drop: tuple = ()) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update(env_extra)
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=REPO, timeout=120, check=False)  # noqa: S603


def test_child_process_of_a_test_inherits_the_protection(tmp_path):
    live = _live(tmp_path)
    r = _child("from elitefpl.forward import ledger; ledger.ledger_dir()", {"ELITEFPL_LEDGER_DIR": str(live), "PYTEST_CURRENT_TEST": "x (call)"})
    assert r.returncode != 0 and "LiveStateProtected" in r.stderr
    assert sorted(p.name for p in live.iterdir()) == [".LIVE_LEDGER"]


def test_the_cli_snapshot_command_in_a_test_child_cannot_write_to_a_live_ledger(tmp_path):
    live = _live(tmp_path)
    r = _child("from elitefpl.cli import main; raise SystemExit(main(['snapshot']))", {"ELITEFPL_LEDGER_DIR": str(live), "ELITEFPL_UNDER_TEST": "1"})
    assert r.returncode != 0
    assert sorted(p.name for p in live.iterdir()) == [".LIVE_LEDGER"]


def test_production_processes_are_not_affected(tmp_path):
    live = _live(tmp_path)  # a marked ledger is exactly what the scheduled jobs use: outside test processes it must work
    r = _child("from elitefpl.forward import ledger; import sys; assert 'pytest' not in sys.modules; print(ledger.ledger_dir())", {"ELITEFPL_LEDGER_DIR": str(live)},
               drop=("PYTEST_CURRENT_TEST", "ELITEFPL_UNDER_TEST"))
    assert r.returncode == 0 and r.stdout.strip() == str(live)


def test_conftest_removes_inherited_variables():
    assert "ELITEFPL_LEDGER_DIR" not in os.environ and "ELITEFPL_SHADOW_WORK" not in os.environ


def test_the_live_ledger_and_shadow_work_carry_markers():
    for d, m in ((Path.home() / "elite-fpl-ledger", ".LIVE_LEDGER"), (Path.home() / "elite-fpl-shadow-work", ".LIVE_STATE")):
        if d.exists():  # on a machine without them (CI, another Mac before restore) there is nothing to protect
            assert (d / m).exists(), f"{d} must carry {m}; recreate it (see docs/v8/LEDGER_INCIDENT_2026-12-11.md)"
