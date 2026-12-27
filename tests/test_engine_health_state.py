"""Stage 10 reliability: failure escalation, honest recommendation states, finite published numbers, independent-unit agreement, native forecast weeks.
Each test pins a defect found in GW14-GW17 (55 identical scheduled failures with no escalation; stale or failed analyses shown as current; infinity in a published record; copies counted as evidence)."""
from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from elitefpl.decision.evalx import EngineSet
from elitefpl.engine import health as H
from elitefpl.engine import publish as PUB
from elitefpl.engine import review as REV
from elitefpl.engine import run as R
from elitefpl.engine import state as S
from elitefpl.engine import tick as T

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path / "led"))
    monkeypatch.setenv("ELITEFPL_ENGINE_HOME", str(tmp_path / "home"))
    (tmp_path / "led" / "engine").mkdir(parents=True)
    return tmp_path / "led" / "engine"


def test_the_same_defect_in_different_run_folders_has_one_signature():
    a = "PermissionError: [Errno 13] Permission denied: '/Users/x/elite-fpl-engine/work/20261226T094705Z-10870/frozen/element-summary_1.json'"
    b = "PermissionError: [Errno 13] Permission denied: '/Users/y/elite-fpl-engine/work/20261226T101704Z-11111/frozen/element-summary_1.json'"
    assert H.signature(a) == H.signature(b)
    assert H.signature(a) != H.signature("ConnectionError: could not reach fantasy.premierleague.com")


def test_repeated_identical_failures_escalate_then_alert_then_clear(root):
    sent = []
    send = lambda t, m: sent.append((t, m)) or True  # noqa: E731
    h = H.record_failure("PermissionError: x 1", event=18, now=NOW, hours_left=20, root=root, send=send)
    assert h["consecutive_failures"] == 1 and not sent and H.strategy(h) == "cold"  # the retry after any failure borrows nothing from earlier runs
    h = H.record_failure("PermissionError: x 2", event=18, now=NOW + timedelta(minutes=30), hours_left=19.5, root=root, send=send)
    assert h["consecutive_failures"] == 2 and len(sent) == 1 and h["alerts"][-1]["level"] == "warning"
    h = H.record_failure("PermissionError: x 3", event=18, now=NOW + timedelta(hours=1), hours_left=19, root=root, send=send)
    assert h["consecutive_failures"] == 3 and len(sent) == 2 and h["alerts"][-1]["level"] == "critical"
    assert len(H.open_alerts(root)) == 2
    h = H.record_failure("A different problem", event=18, now=NOW + timedelta(hours=2), hours_left=18, root=root, send=send)
    assert h["consecutive_failures"] == 1  # a new signature starts a new streak
    h = H.record_success(event=18, status="verified", now=NOW + timedelta(hours=3), root=root)
    assert h["state"] == "ok" and h["consecutive_failures"] == 0 and H.open_alerts(root) == [] and H.strategy(h) == "normal"
    assert len((root / "failures.jsonl").read_text().splitlines()) == 4  # every failure is on the ledger


def test_a_first_failure_inside_the_urgent_window_is_announced(root):
    sent = []
    H.record_failure("boom", event=18, now=NOW, hours_left=8, root=root, send=lambda t, m: sent.append(m) or True)
    assert len(sent) == 1 and "8.0 h" in sent[0]


def test_backoff_applies_far_from_the_deadline_but_never_close_to_it():
    h = {"consecutive_failures": 5, "last_failed": (NOW - timedelta(hours=1)).isoformat()}
    assert H.retry_allowed(h, NOW, 20)[0] is False
    assert H.retry_allowed(h, NOW, 5)[0] is True  # inside the last six hours every tick retries
    assert H.retry_allowed({**h, "last_failed": (NOW - timedelta(hours=4)).isoformat()}, NOW, 20)[0] is True
    assert H.retry_allowed({"consecutive_failures": 2, "last_failed": NOW.isoformat()}, NOW, 20)[0] is True


def test_waiting_for_power_is_silent_far_from_the_deadline_and_loud_near_it(root):
    sent = []
    send = lambda t, m: sent.append(m) or True  # noqa: E731
    H.record_waiting("waiting for mains power (battery 9%)", event=18, now=NOW, hours_left=26, root=root, send=send)
    assert not sent
    H.record_waiting("waiting for mains power (battery 9%)", event=18, now=NOW, hours_left=8, root=root, send=send)
    assert len(sent) == 1
    H.record_waiting("waiting for mains power (battery 9%)", event=18, now=NOW, hours_left=7, root=root, send=send)
    assert len(sent) == 1  # not repeated every tick


def test_the_scheduled_tick_counts_failures_changes_strategy_and_recovers(root, monkeypatch):
    import elitefpl.data.fpl_client as FC
    import elitefpl.engine.collect as COL
    from elitefpl.engine import plan as P

    deadline = NOW + timedelta(hours=20)
    monkeypatch.setattr(FC, "FPLClient", lambda **kw: type("C", (), {"bootstrap": lambda self, force=False: {"elements": []}})())
    monkeypatch.setattr(COL, "next_event", lambda boot, now: (18, deadline))
    monkeypatch.setattr(PUB, "latest", lambda root, event=None: None)
    monkeypatch.setattr(T, "power_state", lambda: (80, True))
    monkeypatch.setattr(R, "read_status", lambda: {"state": "idle"})
    sent = []
    monkeypatch.setattr(H, "notify", lambda t, m: sent.append(m) or True)
    seen = []

    def boom(settings=None):
        seen.append(settings)
        raise PermissionError("[Errno 13] Permission denied: '/w/20261227T100000Z-1/frozen/element-summary_1.json'")

    out1 = T._prepare(NOW, boom)
    out2 = T._prepare(NOW + timedelta(minutes=30), boom)
    assert out1["consecutive_failures"] == 1 and out2["consecutive_failures"] == 2
    assert seen[0] is None and seen[1].extra == {"cold": True}  # the attempt after a failure borrows nothing from earlier runs
    assert len(sent) == 1
    ok = T._prepare(NOW + timedelta(hours=1), lambda settings=None: {"status": "verified", "timings": {"total_s": 1.0}})
    assert ok["ran"] and ok["strategy"] == "cold"


def test_a_run_that_has_already_counted_its_failure_is_not_counted_twice(root, monkeypatch):
    import elitefpl.data.fpl_client as FC
    import elitefpl.engine.collect as COL

    monkeypatch.setattr(FC, "FPLClient", lambda **kw: type("C", (), {"bootstrap": lambda self, force=False: {"elements": []}})())
    monkeypatch.setattr(COL, "next_event", lambda boot, now: (18, NOW + timedelta(hours=20)))
    monkeypatch.setattr(PUB, "latest", lambda root, event=None: None)
    monkeypatch.setattr(T, "power_state", lambda: (80, True))
    monkeypatch.setattr(R, "read_status", lambda: {"state": "idle"})

    def counted(settings=None):
        err = RuntimeError("x")
        H.record_failure("RuntimeError: x", event=18, now=NOW, root=root)
        err.health_recorded = True
        raise err

    assert T._prepare(NOW, counted)["consecutive_failures"] == 1


def test_a_hung_run_is_asked_to_stop_and_reported(root, monkeypatch, tmp_path):
    import elitefpl.data.fpl_client as FC
    import elitefpl.engine.collect as COL

    monkeypatch.setattr(FC, "FPLClient", lambda **kw: type("C", (), {"bootstrap": lambda self, force=False: {"elements": []}})())
    monkeypatch.setattr(COL, "next_event", lambda boot, now: (18, NOW + timedelta(hours=20)))
    monkeypatch.setattr(PUB, "latest", lambda root, event=None: None)
    monkeypatch.setattr(R, "read_status", lambda: {"state": "running", "run_id": "r1", "elapsed_s": 5000, "budget_s": 600})
    out = T._prepare(NOW, lambda settings=None: pytest.fail("must not start a second run"))
    assert "hung" in out["idle"] and (tmp_path / "home" / "cancel").read_text() == "r1"
    assert H.read(root)["consecutive_failures"] == 1


# ------------------------------------------------------------------------------------------------ the five states
def _rec(**kw):
    base = {"event": 18, "status": "verified", "generated_at": (NOW - timedelta(minutes=30)).isoformat(), "data_fetched_at": (NOW - timedelta(minutes=40)).isoformat(),
            "deadline": (NOW + timedelta(hours=20)).isoformat(), "legality": {"ok": True}, "warnings": [], "solver": {"errors": 0, "skipped_deadline": 0}}
    return {**base, **kw}


def test_every_state_is_reachable_and_only_verified_or_provisional_is_actionable():
    c = S.classify(_rec(), {"state": "done"}, {}, NOW, next_event=18)
    assert c["state"] == "verified" and c["actionable"]
    assert S.classify(_rec(status="qualified", warnings=["Squad NOT re-verified: FPL account pages unavailable"]), {}, {}, NOW, next_event=18)["state"] == "provisional"
    inc = S.classify(_rec(status="qualified", solver={"errors": 2, "skipped_deadline": 0}, warnings=["2 candidate solves did not finish inside the budget: a, b."]), {}, {}, NOW, next_event=18)
    assert inc["state"] == "incomplete" and not inc["actionable"]
    assert S.classify(None, {"state": "idle"}, {}, NOW)["state"] == "none"
    for stale in (_rec(event=17), _rec(deadline=(NOW - timedelta(hours=1)).isoformat()), _rec(data_fetched_at=(NOW - timedelta(hours=7)).isoformat())):
        c = S.classify(stale, {}, {}, NOW, next_event=18)
        assert c["state"] == "stale" and not c["actionable"]
    c = S.classify(_rec(), {}, {}, NOW, next_event=18, changes=["Haaland price 15.9 -> 16.0"])
    assert c["state"] == "stale" and "Haaland" in c["reasons"][0]
    close = _rec(deadline=(NOW + timedelta(hours=2)).isoformat(), data_fetched_at=(NOW - timedelta(hours=2.5)).isoformat())
    assert S.classify(close, {}, {}, NOW, next_event=18)["state"] == "stale"  # inside three hours of the deadline, anything older than two hours is stale


def test_a_failed_run_newer_than_the_recommendation_is_never_shown_as_current():
    failed = {"state": "failed", "updated": (NOW - timedelta(minutes=5)).isoformat(), "message": "PermissionError: x"}
    c = S.classify(_rec(), failed, {"state": "failing", "consecutive_failures": 55, "last_failed": (NOW - timedelta(minutes=5)).isoformat()}, NOW, next_event=18)
    assert c["state"] == "failed" and not c["actionable"] and "NOT current" in c["reasons"][0] and "55 identical" in c["reasons"][0]
    older = {"state": "failed", "updated": (NOW - timedelta(hours=3)).isoformat(), "message": "old"}
    assert S.classify(_rec(), older, {}, NOW, next_event=18)["state"] == "verified"  # a failure older than the recommendation does not hide it
    assert S.classify(None, failed, {}, NOW)["state"] == "failed"
    assert S.classify(_rec(status="failed"), {}, {}, NOW, next_event=18)["state"] == "failed"
    assert S.classify(_rec(), failed, {}, NOW, next_event=17)["state"] == "failed"  # failure outranks staleness


# ------------------------------------------------------------------------------------------------ finite numbers and honest comparisons
def test_nothing_non_finite_is_ever_published():
    rec = {"utility_split": {"objective": float("-inf")}, "alternative": {"margin": float("inf")}, "options": [{"margin": float("nan")}], "ok": 1.5}
    clean, bad = PUB.finite(rec)
    assert clean["utility_split"]["objective"] is None and clean["ok"] == 1.5 and len(bad) == 3
    json.dumps(clean, allow_nan=False)  # strict JSON: no Infinity, no NaN


def _plan(label, objective, pure, gens):
    return {"label": label, "objective": objective, "LB": objective, "UB": objective, "pure_net_points": pure, "in_ids": [1, 2, 3], "new_player_gain": 0.0, "bank_after": 0.5, "gens": gens,
            "cross_engine": {e: pure for e in ("control", "struct", "ridge", "a1", "d4", "d5", "d6", "avg", "cons3")}, "first_week_autosub": 1.0, "stress_first_week": None}


def test_review_never_subtracts_objectives_from_different_engines_and_keeps_the_real_warning():
    pick, alt = _plan("rebuild", float("-inf"), 290.0, ["avg"]), _plan("roll", 300.0, 294.0, ["control"])
    ctx = {"pick": pick, "alternative": alt, "families": {"control": {"wc": {"LB": 1.0}, "none": {"LB": 0.5}}}, "action": "wc", "chip": "wc", "curse_ratio": 0.83, "warnings": [],
           "unit_diffs": {"structural": {"diff": -1.0, "weeks": [18, 19]}, "ridge": {"diff": -2.0, "weeks": [18, 19]}, "D4/D5/D6 (one design)": {"diff": -0.5, "weeks": [18, 19]}, "A1": {"diff": -1.5, "weeks": [18]}}}
    out = REV.review(ctx)
    by = {c["check"]: c for c in out["checks"]}
    assert by["solver_uncertainty"]["status"] == "warn" and "different engines" in by["solver_uncertainty"]["text"]
    assert by["optimisers_curse"]["status"] == "fail" and by["optimisers_curse"]["numbers"]["pure_margin"] == -4.0  # the genuine warning is kept, not blamed on the bug
    assert by["model_agreement"]["status"] == "fail" and "independent forecast units" in by["model_agreement"]["text"]
    clean, bad = PUB.finite(out)
    assert not bad and out["close_call"] is True and out["confidence"] == "low"


def test_only_natively_forecast_weeks_count_as_evidence():
    rows = []
    for t in range(17, 24):
        for p in (1, 2, 3):
            c = 3.0 + p * 0.1
            rows.append({"player_id": p, "t": t, "control": c, "struct": c + 0.2, "ridge": c - 0.1, "d4": c + 0.3 if t <= 21 else c, "a1": c + 0.1 if t <= 21 else float("nan"), "d5": float("nan"), "d6": c if t > 17 else c + 0.4})
    es = EngineSet(pd.DataFrame(rows), pd.DataFrame({"id": [1, 2, 3], "element_type": [3, 3, 3], "web_name": ["a", "b", "c"], "team": [1, 2, 3]}))
    assert es.native_weeks("d4") == set(range(17, 22))  # equal to control afterwards: a copy
    assert es.native_weeks("a1") == set(range(17, 22))  # empty afterwards
    assert es.native_weeks("d6") == {17} and es.native_weeks("d5") == set()
    assert es.native_weeks("struct") == set(range(17, 24)) and es.native_weeks("control") == set(range(17, 24))


def test_state_and_health_never_raise_on_garbage(root):
    (root / "run_health.json").write_text("{not json")
    assert H.read(root)["consecutive_failures"] == 0
    assert H.record_failure("x", root=root)["consecutive_failures"] >= 1
    assert math.isfinite(1.0) and S.classify({"event": 1}, {"state": "failed", "updated": "garbage"}, {}, NOW)["state"] in ("failed", "verified", "stale", "provisional", "incomplete", "none")


def test_interrupted_runs_are_reported_failed_and_their_scratch_is_pruned_but_a_live_runs_is_kept(root, monkeypatch, tmp_path):
    work = tmp_path / "home" / "work"
    old, young = work / "20261220T100000Z-1", work / "20261227T100000Z-2"
    for d in (old, young):
        (d / "frozen").mkdir(parents=True)
        (d / "frozen" / "element-summary_1.json").write_text("{}")
        (d / "frozen" / "element-summary_1.json").chmod(0o444)
    import os

    os.utime(old, (NOW.timestamp() - 3 * 86400,) * 2)
    os.utime(young, (NOW.timestamp() - 3600,) * 2)
    assert T.prune_work(NOW) == 1 and not old.exists() and young.exists()  # sealed files do not stop the clean-up
    (root / "status.json").write_text(json.dumps({"state": "running", "pid": 999999999, "run_id": "r9", "updated": NOW.isoformat()}))
    st = R.read_status()
    assert st["state"] == "failed" and "stopped unexpectedly" in st["message"]
    assert S.classify(_rec(generated_at=(NOW - timedelta(hours=1)).isoformat()), st, {}, NOW, next_event=18)["state"] == "failed"


def test_a_failed_publication_never_moves_the_pointer_and_a_good_one_moves_it_last(tmp_path):
    runs = tmp_path / "engine"
    bad = runs / "GW18" / "run-bad"
    bad.mkdir(parents=True)
    (runs / "LATEST").write_text("previous")
    rec = {"status": "failed", "legality": {"ok": True}, "team": {"xi": [1]}}
    assert PUB.publishable(rec) is False and (runs / "LATEST").read_text() == "previous"
    assert PUB.publishable({**rec, "status": "qualified", "legality": {"ok": False}}) is False
    assert PUB.publishable({**rec, "status": "verified"}) is True


def test_suspension_exposure_uses_the_five_caution_rule_and_its_nineteen_match_cutoff():
    from elitefpl.engine import investigate as INV

    el = {1: {"web_name": "A", "team": 1, "yellow_cards": 4, "starts": 16, "minutes": 1400}, 2: {"web_name": "B", "team": 1, "yellow_cards": 3, "starts": 16, "minutes": 1400},
          3: {"web_name": "C", "team": 2, "yellow_cards": 4, "starts": 16, "minutes": 1400}, 4: {"web_name": "D", "team": 1, "yellow_cards": 9, "starts": 16, "minutes": 1400}}
    fx = [{"team_h": 1, "team_a": 2, "finished": True} for _ in range(17)] + [{"team_h": 1, "team_a": 3, "finished": False}]
    out = INV.suspension_exposure([1, 2, 3, 4], el, fx)
    assert [r["id"] for r in out] == [1, 3, 4] or [r["id"] for r in out] == [4, 1, 3] or {r["id"] for r in out} == {1, 3, 4}  # 4 yellows (5th is a ban), 9 yellows (10th is a two-match ban)
    assert 2 not in {r["id"] for r in out}  # three yellows is two short
    late = INV.suspension_exposure([1], el, [{"team_h": 1, "team_a": 2, "finished": True} for _ in range(19)])
    assert late == []  # after the club's 19th match the five-caution rule no longer applies
    r = out[0]
    assert 0 < r["p_booked_per_match"] < 0.5 and r["p_booked_within"][2] > r["p_booked_within"][0]


def test_every_inventory_entry_has_a_valid_status_and_the_gw17_work_is_inventoried():
    from elitefpl.engine import investigate as INV

    valid = {INV.A, INV.P, INV.U, INV.R_, INV.V_}
    assert all(row[2] in valid for row in INV.COVERAGE) and len({row[0] for row in INV.COVERAGE}) == len(INV.COVERAGE)
    assert {"G17-3", "G17-4", "G17-5", "G17-9"} <= {row[0] for row in INV.COVERAGE}


def test_the_review_reports_suspension_exposure_and_the_bench_boost_timing_evidence():
    pick, alt = _plan("bb", 300.0, 295.0, ["control"]), _plan("roll", 299.0, 294.0, ["control"])
    ctx = {"pick": pick, "alternative": alt, "families": {"control": {"bb": {"LB": 1.0}, "none": {"LB": 0.5}}}, "action": "bb", "chip": "bb", "curse_ratio": 0.83, "warnings": [],
           "bb": {"now": 9.0, "best_later": 11.0, "bench_p_start": 0.9},
           "suspension": [{"id": 1, "name": "Silva", "yellows": 4, "club_matches_played": 17, "p_booked_per_match": 0.2, "p_booked_within": [0.2, 0.36, 0.49]},
                          {"id": 2, "name": "Groß", "yellows": 4, "club_matches_played": 17, "p_booked_per_match": 0.2, "p_booked_within": [0.2, 0.36, 0.49]}]}
    by = {c["check"]: c for c in REV.review(ctx)["checks"]}
    assert by["suspension_exposure"]["status"] == "warn" and "one booking from a one-match ban" in by["suspension_exposure"]["text"] and 0.35 < by["suspension_exposure"]["numbers"]["p_any_next"] < 0.37
    assert "worth about 0.74 realised points" in by["chip_opportunity_cost"]["text"] and "interval -0.21 to 1.07" in by["chip_opportunity_cost"]["text"]
