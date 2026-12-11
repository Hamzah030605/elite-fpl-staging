"""Deadline orchestration: phase windows, last-good retention, fallbacks, material changes, locking, timeouts."""

from __future__ import annotations

import os
import stat
import time
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from elitefpl.forward import ledger, shadow
from elitefpl.forward import predeadline as P


def _summary(event=13, captain="Haaland", ok=True, challenger=True):
    gw = {"gw": event, "chip": None, "lineup": [1, 2, 3], "bench": [4], "captain": 1, "vice_captain": 2, "transfers_in": [9], "transfers_out": [3], "hits": 0, "xp_lineup": 50.0,
          "transfers_in_names": ["Barnes"], "transfers_out_names": ["Rice"], "captain_name": captain, "vice_captain_name": "Wirtz"}
    s = {"next_event": {"id": event, "deadline": "2026-12-01T18:30:00+00:00"}, "generated_at": "t", "squad_state": {"bank": 5, "free_transfers": 1, "picks": [{"element": i} for i in (1, 2, 3, 4)]},
         "plans": {"recommended": {"gw_plans": [gw]}, "h1": {"gw_plans": [gw]}}, "validation": {"recommended": {"ok": ok, "errors": []}}, "solve_failures": []}
    if challenger:
        s["challenger"] = {"version": "D4-ens-v1", "plans": {"recommended": {"gw_plans": [{**gw, "captain_name": "Palmer"}]}}}
    return s


def _players(status3="a", cost9=60):
    return pd.DataFrame({"id": [1, 2, 3, 4, 9, 50], "web_name": list("abcdef"), "status": ["a", "a", status3, "a", "a", "a"], "chance_of_playing_next_round": [None] * 6,
                         "news": [""] * 6, "now_cost": [100, 90, 50, 45, cost9, 55]})


class FakeShadow:
    def __init__(self, event=13, production_ok=True, staging_ok=True, fast_ok=True):
        self.calls, self.event = [], event
        self.production_ok, self.staging_ok, self.fast_ok = production_ok, staging_ok, fast_ok

    def __call__(self, only=("production", "staging"), end_by=None, fast=False, challenger="D4", on_side_done=None, **kw):
        self.calls.append({"only": only, "fast": fast, "end_by": end_by})
        for name in only:
            ok = (self.fast_ok if fast else (self.production_ok if name == "production" else self.staging_ok))
            run = {"side": name, "returncode": 0 if ok else None, "timed_out": not ok, "seconds": 1.0, "valid": ok, "fast": fast, "generated_at": "t",
                   "validity_note": "ok" if ok else "timed out", "archive_dir": None}
            if on_side_done:
                on_side_done(name, _summary(self.event) if ok else None, run)
        return {"stamp": "S", "frozen_at": "F", "identical_information": True}


@pytest.fixture()
def led(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path))
    monkeypatch.setattr(P, "_default_deps", lambda: pytest.fail("default dependencies must not be used in tests"))
    return tmp_path


def _arm(deadline):
    ledger._write_health({"next_event": 13, "next_deadline": deadline.isoformat()})


def test_phase_windows_follow_the_clock():
    st = {"heavy": {"status": "pending", "attempts": 0}, "refresh": {"status": "pending"}}
    assert P.decide(300, st) is None and P.decide(126, st) is None
    assert P.decide(120, st) == "heavy" and P.decide(61, st) == "heavy"
    assert P.decide(50, st) is None  # too late to start the heavy run; the refresh window has not opened
    assert P.decide(20, st) == "refresh" and P.decide(5, st) is None
    st["heavy"] = {"status": "done", "attempts": 1}
    assert P.decide(100, st) is None
    st["heavy"] = {"status": "failed", "attempts": 1}
    assert P.decide(100, st) == "heavy"  # one retry allowed
    st["heavy"] = {"status": "failed", "attempts": 2}
    assert P.decide(100, st) is None


def test_heavy_phase_keeps_the_last_validated_recommendation_and_is_idempotent(led):
    now = datetime.now(UTC)
    deadline = now + timedelta(minutes=100)
    _arm(deadline)
    fake = FakeShadow()
    deps = P.Deps(run_shadow=fake, run_candidates=lambda: {"event": 13}, awake=lambda s: P._null(), production_latest=lambda: None)
    out = P.tick(now, deps)
    assert out["heavy"] == "done" and len(fake.calls) == 1
    cutoff = fake.calls[0]["end_by"]
    assert abs((deadline - cutoff).total_seconds() - P.HEAVY_CUTOFF_MIN * 60) < 1  # hard stop 40 minutes before the deadline
    assert P.last_good(13, "production")["summary"]["plans"]["recommended"]["gw_plans"][0]["captain_name"] == "Haaland"
    text = (ledger.ledger_dir() / "LATEST_RECOMMENDATION.md").read_text()
    assert "Haaland" in text and "Rice -> Barnes" in text and "Challenger D4-ens-v1" in text
    again = P.tick(now + timedelta(minutes=5), deps)
    assert "idle" in again and len(fake.calls) == 1  # nothing runs twice


def test_a_failed_production_run_is_retried_fast_then_falls_back_without_losing_the_old_recommendation(led):
    now = datetime.now(UTC)
    _arm(now + timedelta(minutes=100))
    P.store_last_good(13, "production", _summary(captain="Salah"), {"side": "production", "generated_at": "earlier"})  # an earlier validated result
    fake = FakeShadow(production_ok=False, fast_ok=False)
    deps = P.Deps(run_shadow=fake, awake=lambda s: P._null(), production_latest=lambda: None)
    P.tick(now, deps)
    assert [c["fast"] for c in fake.calls] == [False, True]  # the retry ran in fast mode and only for production
    assert fake.calls[1]["only"] == ("production",)
    lg = P.last_good(13, "production")
    assert lg["summary"]["plans"]["recommended"]["gw_plans"][0]["captain_name"] == "Salah"  # the earlier validated plan is still there
    st = P.load_state(13)
    assert st["heavy"]["status"] == "done"  # a validated recommendation exists


def test_with_nothing_validated_the_fallback_is_productions_own_summary_or_an_explicit_alarm(led):
    now = datetime.now(UTC)
    _arm(now + timedelta(minutes=100))
    fake = FakeShadow(production_ok=False, fast_ok=False)
    P.tick(now, P.Deps(run_shadow=fake, awake=lambda s: P._null(), production_latest=lambda: _summary()))
    assert P.load_state(13)["fallback"]["source"] == "production's own latest summary"
    assert "FALLBACK" in (ledger.ledger_dir() / "LATEST_RECOMMENDATION.md").read_text()
    # a different gameweek in production's own file must not be offered
    led2 = ledger.ledger_dir() / "predeadline"
    import shutil
    shutil.rmtree(led2)
    P.tick(now, P.Deps(run_shadow=FakeShadow(production_ok=False, fast_ok=False), awake=lambda s: P._null(), production_latest=lambda: _summary(event=12)))
    assert P.load_state(13)["fallback"]["source"] == "none"
    assert "NO validated recommendation" in "".join(e["detail"] for e in P.load_state(13)["log"])


def test_staging_failure_never_displaces_the_production_recommendation(led):
    now = datetime.now(UTC)
    _arm(now + timedelta(minutes=100))
    P.tick(now, P.Deps(run_shadow=FakeShadow(staging_ok=False), awake=lambda s: P._null(), production_latest=lambda: None))
    assert P.last_good(13, "production") is not None and P.last_good(13, "staging") is None
    assert P.load_state(13)["heavy"]["partial"] is True


def _prepare_refresh(led, now, left=20, players=None):
    _arm(now + timedelta(minutes=left))
    base = P.store_last_good(13, "production", _summary(), {"side": "production", "generated_at": "g"})
    (players if players is not None else _players()).to_parquet(base / "players.parquet")
    st = P.load_state(13)
    st["heavy"] = {"status": "done", "attempts": 1}
    P.save_state(13, st)


def _light(players, squad="5|1|1,2,3,4", deadline="2026-12-01T18:30:00+00:00"):
    return lambda: {"players": players, "squad_hash": squad, "deadline": deadline, "kickoffs": {}, "fetched_at": "now"}


def test_final_refresh_reoptimises_only_for_material_changes_and_only_with_time(led):
    now = datetime.now(UTC)
    _prepare_refresh(led, now)
    fake = FakeShadow()
    # no change: nothing is re-run and the last good plan is retained
    P.tick(now, P.Deps(run_shadow=fake, fetch_light=_light(_players()), awake=lambda s: P._null()))
    assert fake.calls == [] and P.load_state(13)["refresh"]["status"] == "no_material_change"
    # a squad player ruled out: re-optimise in fast mode, production first
    P.tick(now + timedelta(minutes=1), P.Deps(run_shadow=fake, fetch_light=_light(_players(status3="i")), awake=lambda s: P._null()))
    assert len(fake.calls) == 1 and fake.calls[0]["fast"] and fake.calls[0]["only"][0] == "production"
    assert P.load_state(13)["refresh"]["status"] == "reoptimised"
    # an unwatched player's price move is not material
    _prepare_refresh(led, now + timedelta(minutes=2))
    p = _players()
    p.loc[p["id"] == 50, "now_cost"] = 99
    fake2 = FakeShadow()
    st = P.load_state(13)
    st["refresh"] = {"status": "pending"}
    P.save_state(13, st)
    P.tick(now + timedelta(minutes=2), P.Deps(run_shadow=fake2, fetch_light=_light(p), awake=lambda s: P._null()))
    assert fake2.calls == []


def test_a_material_change_too_close_to_the_deadline_keeps_the_last_good_plan(led):
    now = datetime.now(UTC)
    _prepare_refresh(led, now, left=9)
    fake = FakeShadow()
    P.tick(now, P.Deps(run_shadow=fake, fetch_light=_light(_players(status3="i")), awake=lambda s: P._null()))
    assert fake.calls == [] and P.load_state(13)["refresh"]["status"] == "material_change_no_time"
    assert P.last_good(13, "production") is not None


def test_material_change_rules():
    prev, cur = _players(), _players(cost9=62)
    watch = {1, 2, 3, 4, 9}
    kinds = [c["kind"] for c in P.material_changes(prev, cur, watch, "a", "a", "d", "d")]
    assert kinds == ["price_changed"]
    assert [c["kind"] for c in P.material_changes(prev, cur, {1}, "a", "a", "d", "d")] == []  # not a watched player
    cur2 = _players()
    cur2.loc[cur2["id"] == 1, "chance_of_playing_next_round"] = 25.0
    assert [c["kind"] for c in P.material_changes(prev, cur2, watch, "a", "a", "d", "d")] == ["chance_of_playing_changed"]
    assert {c["kind"] for c in P.material_changes(prev, prev, watch, "a", "b", "d", "e")} == {"squad_changed", "deadline_changed"}


def test_overlapping_runs_are_refused(led):
    now = datetime.now(UTC)
    _arm(now + timedelta(minutes=100))
    fake = FakeShadow()
    with ledger._Lock(P.LOCK):
        out = P.tick(now, P.Deps(run_shadow=fake, awake=lambda s: P._null()))
    assert "busy" in out["skipped"] and fake.calls == []


def test_a_hung_side_is_killed_with_its_children_at_the_time_limit(tmp_path):
    repo = tmp_path / "repo"
    (repo / ".venv" / "bin").mkdir(parents=True)
    py = repo / ".venv" / "bin" / "python"
    py.write_text("#!/bin/sh\nsleep 60 &\nwait\n")
    py.chmod(py.stat().st_mode | stat.S_IEXEC)
    t0 = time.time()
    run = shadow._run_side("production", repo, tmp_path / "data", {}, tmp_path / "log.txt", timeout=2)
    assert run["timed_out"] and run["returncode"] is None and time.time() - t0 < 10
    time.sleep(0.3)
    left = os.popen("pgrep -f 'sleep 60'").read().split()
    assert left == []  # the child sleep was killed with the group


def test_side_validity_requires_a_validated_plan_for_this_gameweek():
    assert shadow.side_is_valid(_summary(), 13)[0]
    assert not shadow.side_is_valid(_summary(ok=False), 13)[0]
    assert not shadow.side_is_valid(_summary(event=12), 13)[0]
    assert not shadow.side_is_valid(None, 13)[0]


def test_decision_layer_hook_runs_after_the_standard_result_and_its_failure_changes_nothing(led):
    now = datetime.now(UTC)
    _arm(now + timedelta(minutes=100))
    calls = []

    def boom(event, stamp, timeout_s):
        calls.append((event, stamp, timeout_s))
        raise RuntimeError("decision layer exploded")

    deps = P.Deps(run_shadow=FakeShadow(), run_candidates=lambda: {"event": 13}, awake=lambda s: P._null(), production_latest=lambda: None, run_decision=boom)
    out = P.tick(now, deps)
    assert out["heavy"] == "done" and len(calls) == 1 and calls[0][1] == "S" and calls[0][2] > 240  # receives the fresh shadow stamp and a time budget
    assert "Haaland" in (ledger.ledger_dir() / "LATEST_RECOMMENDATION.md").read_text()  # the standard recommendation is stored regardless
    st = P.load_state(13)
    assert any(e["kind"] == "decision_layer_error" for e in st["log"])


def test_nothing_runs_between_the_heavy_phase_and_the_verification_phase(led):
    now = datetime.now(UTC)
    _arm(now + timedelta(minutes=50))  # after the heavy window (60 min) and before the verification window (45 min)
    called = []
    deps = P.Deps(run_shadow=FakeShadow(), run_candidates=lambda: {"event": 13}, awake=lambda s: P._null(), production_latest=lambda: None, run_decision=lambda *a: called.append(a) or {})
    assert "idle" in P.tick(now, deps) and called == []


def test_phase_windows_include_the_decision_verification_phase():
    st = {"heavy": {"status": "done", "attempts": 1}, "refresh": {"status": "pending"}, "verify": {"status": "pending"}}
    assert P.decide(40, st) == "verify" and P.decide(31, st) == "verify" and P.decide(46, st) is None and P.decide(29, st) is None
    assert P.decide(24, st) == "refresh"
    assert P.decide(40, {**st, "verify": {"status": "done"}}) is None
    assert P.decide(40, {**st, "verify": {"status": "failed", "attempts": 2}}) is None  # two attempts at most


def test_verification_phase_delivers_the_decision_at_least_twenty_minutes_before_the_deadline(led):
    now = datetime.now(UTC)
    deadline = now + timedelta(minutes=40)
    _arm(deadline)
    calls = []

    def hook(event, stamp, timeout_s, notify=False):
        calls.append((event, stamp, timeout_s, notify))
        return {"path": "reuse_all", "run_id": "r1", "complete": True, "summary": {"chip": "tc", "captain": "Haaland", "vice": "Gabriel", "xi": "x", "bench": "b", "confidence": "low", "report": "/r.md", "verify_all_ok": True, "minutes_before_deadline": 39}}

    deps = P.Deps(run_shadow=FakeShadow(), awake=lambda s: P._null(), production_latest=lambda: None, fetch_light=_light(_players()), run_decision=hook)
    out = P.tick(now, deps)
    assert out["phase"] == "verify"
    st = P.load_state(13)
    assert st["verify"]["status"] == "done" and st["verify"]["delivered_in_time"] is True and calls[0][3] is True  # notify requested
    assert calls[0][2] <= (40 - P.DELIVERY_DEADLINE_MIN) * 60 + 1  # the hook may not run past deadline - 20 minutes
    text = (ledger.ledger_dir() / "LATEST_RECOMMENDATION.md").read_text()
    assert "Decision layer" in text and "Haaland" in text and "all checks pass" in text


def test_a_late_verification_is_flagged(led):
    t0 = datetime.now(UTC)
    deadline = t0 + timedelta(minutes=40)
    clock = iter([t0, t0 + timedelta(minutes=1)] + [t0 + timedelta(minutes=22)] * 40)  # the decision layer finishes 18 minutes before the deadline
    st = P.load_state(13)
    deps = P.Deps(run_shadow=FakeShadow(), awake=lambda s: P._null(), production_latest=lambda: None, fetch_light=_light(_players()), run_decision=lambda *a: {"path": "reuse_all", "complete": True})
    P.run_verify(13, deadline, st, deps, lambda: next(clock))
    assert st["verify"]["delivered_in_time"] is False and any(e["kind"] == "verify_late" for e in st["log"])


def test_the_decision_layer_is_bounded_by_the_delivery_deadline_in_the_verification_phase(led):
    now = datetime.now(UTC)
    deadline = now + timedelta(minutes=40)
    _arm(deadline)
    timeouts = []
    deps = P.Deps(run_shadow=FakeShadow(), awake=lambda s: P._null(), production_latest=lambda: None, fetch_light=_light(_players()), run_decision=lambda e, s, t, notify=False: timeouts.append(t) or {"path": "reuse_all", "complete": True})
    P.tick(now, deps)
    assert timeouts and all(t <= (40 - P.DELIVERY_DEADLINE_MIN) * 60 + 1 for t in timeouts)  # no hook call may outlive deadline - 20 minutes
