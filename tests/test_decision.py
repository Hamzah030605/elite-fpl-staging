"""Tests for the weekly decision pipeline (synthetic data; no network, no FPL account)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from elitefpl.decision import orchestrator as O
from elitefpl.decision.common import StageStore, sig_of
from elitefpl.decision.evalx import AutoSub, EngineSet, best_xi, horizon_table, plan_values, week_value
from elitefpl.decision.stages_b import collect_plans, family, horizons

POS = {i: 1 if i < 2 else 2 if i < 7 else 3 if i < 12 else 4 for i in range(15)}  # 2 GK, 5 DEF, 5 MID, 3 FWD


def make_es(weeks=(15, 16, 17), n=40, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for t in weeks:
        c = rng.uniform(0.5, 6.0, n)
        rows.append(pd.DataFrame({"player_id": range(n), "t": t, "control": c, "struct": c * 1.05, "ridge": c * 0.95, "d4": c + 0.1, "a1": np.nan, "d5": np.nan, "d6": np.nan,
                                  "xmins": rng.uniform(60, 90, n), "xmins_d4": np.nan, "sd": 2.0}))
    players = pd.DataFrame({"id": range(n), "web_name": [f"p{i}" for i in range(n)], "element_type": [POS.get(i, 3) for i in range(n)], "team": [i % 10 for i in range(n)]})
    # make the first 15 ids a legal squad shape and keep the rest outfield
    return EngineSet(pd.concat(rows, ignore_index=True), players)


def test_best_xi_is_legal_and_captain_doubles():
    es = make_es()
    v = es.vec("control", 15)
    val, xi, form, cap, vice = best_xi(list(range(15)), v, es.pos)
    assert len(xi) == 11 and es.pos[xi[0]] == 1 and sum(form) == 10 and form[0] >= 3 and form[1] >= 2 and form[2] >= 1
    assert val == pytest.approx(sum(v[i] for i in xi) + v[cap])
    assert cap != vice and cap in xi[1:] and vice in xi[1:]


def test_chip_values_tc_bb_and_case_insensitive():
    es = make_es()
    v = es.vec("control", 15)
    ids = list(range(15))
    plain = week_value(ids, v, es.pos)
    _, xi, _, cap, _ = best_xi(ids, v, es.pos)
    assert week_value(ids, v, es.pos, "tc") == pytest.approx(plain + v[cap])
    assert week_value(ids, v, es.pos, "TC") == pytest.approx(plain + v[cap])  # the solver labels chips in upper case
    assert week_value(ids, v, es.pos, "bb") == pytest.approx(plain + sum(v[i] for i in ids if i not in xi))
    assert week_value(ids, v, es.pos, "WC") == pytest.approx(plain)


def test_plan_values_charges_hits_and_horizon_holds_squad():
    es = make_es()
    ids = list(range(15))
    weeks = [{"gw": 15, "chip": None, "hits": 1, "xi_ids": ids[:11], "bench_ids": ids[11:]}, {"gw": 16, "chip": "tc", "hits": 0, "xi_ids": ids[:11], "bench_ids": ids[11:]}]
    pv = plan_values(weeks, es, "control")
    assert pv["net"] == pytest.approx(pv["gross"] - 4)
    ht = horizon_table(weeks, es, "control", 15, {"A": 15, "B": 16, "C": 17}, 17)
    assert ht["B"]["net"] == pytest.approx(pv["net"]) and ht["C"]["n_weeks"] == 3
    assert ht["C"]["net"] == pytest.approx(pv["net"] + week_value(ids, es.vec("control", 17), es.pos))


def test_derived_engines_are_means():
    es = make_es()
    assert es.vec("avg", 15).iloc[3] == pytest.approx((es.vec("control", 15).iloc[3] + es.vec("d4", 15).iloc[3]) / 2)
    # a challenger without a forecast carries the control value
    assert es.vec("d6", 15).iloc[3] == pytest.approx(es.vec("control", 15).iloc[3])


def test_autosub_gain_grows_with_risk_and_chip_effects(tmp_path):
    es = make_es()
    arch = tmp_path / "frame.parquet"
    rng = np.random.default_rng(1)
    m = rng.uniform(0, 90, 4000)
    pd.DataFrame({"k": 10, "t": 10, "c_xmins": m, "actual_minutes": np.where(rng.random(4000) < np.clip(m / 90, 0.02, 0.98), 60, 0), "element_type": rng.integers(1, 5, 4000)}).to_parquet(arch)
    a = AutoSub(es, archive=arch, seed=3, n=600)
    ids = list(range(15))
    full = a.full(ids, "control", 15, 1.0)
    half = a.full(ids, "control", 15, 0.5)
    assert full["gain"] >= half["gain"] - 0.3  # more no-play risk means more substitutions and a larger substitution gain (GW14: 60.20 at the archive rate against 58.40 at half)
    assert full["gain"] >= -1e-9  # substitutions never reduce the expected total relative to no substitutions
    assert 0.0 <= full["p_all_xi_play"] <= 1.0 and len(full["bench"]) == 4 and len(full["xi"]) == 11
    tc = a.full(ids, "control", 15, 1.0, chip="tc")
    assert tc["autosub_xp"] >= full["autosub_xp"] - 1e-9  # tripling the captain cannot lower the expectation


def test_stage_store_seal_and_interrupted_attempt(tmp_path, monkeypatch):
    monkeypatch.setattr("elitefpl.decision.common.decision_root", lambda e: tmp_path)
    s = StageStore(15)
    assert not s.has("x", "abc")
    out = s.open("x", "abc")
    (out / "result.json").write_text("{}")
    assert not s.has("x", "abc")  # not sealed yet: an interrupted attempt is invisible
    out2 = s.open("x", "abc")  # reopening discards the interrupted attempt
    assert not (out2 / "result.json").exists()
    (out2 / "result.json").write_text('{"a": 1}')
    s.seal("x", "abc", {"seconds": 1})
    assert s.has("x", "abc") and s.result("x", "abc") == {"a": 1}
    with pytest.raises(PermissionError):
        (s.path("x", "abc") / "result.json").write_text("changed")  # sealed results are read-only


def test_signatures_track_inputs_but_not_irrelevant_code():
    code = {"core_sha": "c1", "frozen_models": {}, "staging_head": "h1", "staging_src_diff_sha": "d1"}
    a = O.stage_sig("actions_control", "f1", {"horizon": 5}, {"engines": "e1"}, code)
    assert a == O.stage_sig("actions_control", "f1", {"horizon": 5}, {"engines": "e1"}, {**code, "staging_head": "h2", "staging_src_diff_sha": "d2"})  # a commit does not invalidate results
    assert a != O.stage_sig("actions_control", "f2", {"horizon": 5}, {"engines": "e1"}, code)  # a new frozen set does
    assert a != O.stage_sig("actions_control", "f1", {"horizon": 6}, {"engines": "e1"}, code)
    assert a != O.stage_sig("actions_control", "f1", {"horizon": 5}, {"engines": "e2"}, code)  # an upstream change does
    assert a != O.stage_sig("actions_control", "f1", {"horizon": 5}, {"engines": "e1"}, {**code, "core_sha": "c2"})  # changed forecasting/optimisation code does
    assert sig_of(1, 2) == sig_of(1, 2) != sig_of(2, 1)


def test_family_labels_and_horizons():
    assert family("control|best0") == "roll" and family("control|best2") == "2 transfers (-4)" and family("d4|first:tc") == "Triple Captain"
    assert family("control|swap:Gomez>Groß") == "1 transfer (exact swap)" and family("control|out:Gomez") == "1 transfer (forced out)"
    assert horizons(15) == {"GW15": 15, "GW15-17": 17, "GW15-19": 19, "GW15-24": 24}


def test_collect_plans_keeps_chip_first_actions():
    wk = [{"gw": 15, "chip": None, "hits": 0, "free_transfers": 1, "itb_after": 2.4, "xp_lineup": 54.0, "captain": 1, "vice": 2, "in": [], "out": [], "in_names": [], "out_names": [], "xi_ids": [], "bench_ids": []}]
    res = {"results": [{"id": "control|best0", "job": {"forced": {"tc": 16}}, "objective": 300.0, "weeks": wk}, {"id": "control|bad", "error": "x", "job": {}}],
           "chip_first_actions": {"tc": {"id": "control|first:tc", "objective": 301.0, "weeks": wk, "schedule": {"tc": 15}}}}
    plans = collect_plans(res, "control")
    assert [p["label"] for p in plans] == ["best0", "first:tc"] and plans[1]["family"] == "Triple Captain"


# ---------------------------------------------------------------------------------------------- automation: auto() branching and tick() gates
def _auto_env(monkeypatch, tmp_path, *, baseline: bool, changes: list, minutes_left: float):
    from datetime import UTC, datetime, timedelta

    import elitefpl.forward.ledger as L

    deadline = datetime.now(UTC) + timedelta(minutes=minutes_left + 40)
    monkeypatch.setattr(L, "read_health", lambda: {"next_event": 15, "next_deadline": deadline.isoformat(), "last_success_at": datetime.now(UTC).isoformat()})
    root = tmp_path / "decision" / "GW15"
    (root / "runs" / "base").mkdir(parents=True, exist_ok=True)
    if baseline:
        (root / "LATEST").write_text("base")
        (root / "runs" / "base" / "manifest.json").write_text('{"run_id": "base", "shadow_record": "S0", "horizon": 5, "stages": {}}')
    monkeypatch.setattr(O, "decision_root", lambda e: root)
    monkeypatch.setattr(O, "material_change_since", lambda e, b: changes)
    calls = []
    monkeypatch.setattr(O, "run", lambda *a, **kw: calls.append(kw) or {"run_id": "new", "complete": True, "stages": {}})
    return calls


def test_auto_reuses_everything_when_nothing_changed(monkeypatch, tmp_path):
    calls = _auto_env(monkeypatch, tmp_path, baseline=True, changes=[], minutes_left=60)
    r = O.auto()
    assert r["path"] == "reuse_all" and calls[0]["stamp"] == "S0" and "stale_from" not in calls[0]  # same frozen set: every stage is a cache hit


def test_auto_rescores_stale_plans_when_something_changed_and_time_is_short(monkeypatch, tmp_path):
    calls = _auto_env(monkeypatch, tmp_path, baseline=True, changes=[{"player": "x", "field": "status"}], minutes_left=60)
    r = O.auto()
    assert r["path"] == "stale_plans_rescored" and calls[0]["stale_from"]["run_id"] == "base"  # solver stages are not recomputed


def test_auto_full_run_needs_time_and_nothing_without_it(monkeypatch, tmp_path):
    calls = _auto_env(monkeypatch, tmp_path, baseline=False, changes=[], minutes_left=300)
    assert O.auto()["path"] == "full" and calls[0]["wait_ac"] is False and calls[0]["not_after"] is not None
    calls = _auto_env(monkeypatch, tmp_path, baseline=False, changes=[], minutes_left=60)
    r = O.auto()
    assert r["path"] == "none" and calls == [] and "standard recommendation stands alone" in r["reason"]


def test_auto_never_raises(monkeypatch, tmp_path):
    _auto_env(monkeypatch, tmp_path, baseline=True, changes=[], minutes_left=60)
    monkeypatch.setattr(O, "run", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
    assert "error" in O.auto()


def test_tick_is_idle_outside_the_window_and_without_mains_power(monkeypatch, tmp_path):
    from datetime import UTC, datetime, timedelta

    import elitefpl.forward.ledger as L

    now = datetime.now(UTC)
    fresh = now.isoformat()
    monkeypatch.setattr(L, "read_health", lambda: {"next_event": 15, "next_deadline": (now + timedelta(hours=50)).isoformat(), "last_success_at": fresh})
    assert "idle" in O.tick(now, legacy=True)  # deadline too far away
    monkeypatch.setattr(L, "read_health", lambda: {"next_event": 15, "next_deadline": (now + timedelta(hours=20)).isoformat(), "last_success_at": fresh})
    monkeypatch.setattr(O, "power_state", lambda: (12, False))
    assert "waiting for mains power" in O.tick(now, legacy=True)["idle"]  # the battery safeguard
    monkeypatch.setattr(L, "read_health", lambda: {"next_event": 15, "next_deadline": (now + timedelta(hours=1)).isoformat(), "last_success_at": fresh})
    assert "idle" in O.tick(now, legacy=True)  # too close: the scheduled pre-deadline job owns the last hours


# ---------------------------------------------------------------------------------------------- keep-awake decision (pure function)
def _hold(minutes_to_deadline, **kw):
    from datetime import UTC, datetime, timedelta

    from elitefpl.decision import keepawake as K

    now = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
    args = {"have_complete_run": True, "on_ac": True, "battery_pct": 80, "job_running": False, **kw}
    return K.decide_hold(now, now + timedelta(minutes=minutes_to_deadline), **args)


def test_keep_awake_follows_the_deadline_window_only():
    assert _hold(150)[0] and _hold(60)[0] and _hold(0)[0] and _hold(-10)[0]  # from 150 minutes before to 10 minutes after the official deadline
    assert not _hold(-11)[0] and not _hold(60 * 13)[0]  # nothing due after the window or more than 12 h before
    assert _hold(151)[0] and _hold(60 * 12)[0] and not _hold(60 * 12 + 1)[0]  # on mains power the Mac is kept reachable from 12 h before the deadline
    assert not _hold(151, on_ac=False)[0] and not _hold(60 * 12, on_ac=False)[0]  # on battery the extended hold does not apply
    assert _hold(-20)[0] is False


def test_keep_awake_for_the_day_ahead_run_only_until_a_complete_run_exists():
    assert _hold(60 * 20, have_complete_run=False)[0]
    assert not _hold(60 * 20, have_complete_run=True)[0]
    assert not _hold(60 * 31, have_complete_run=False)[0]  # the day-ahead window is 30 h to 3 h before
    assert _hold(175, have_complete_run=False)[0]  # inside the 12 h mains-reachability hold, though outside the 150-minute deadline window


def test_keep_awake_holds_while_a_job_is_running():
    assert _hold(60 * 40, job_running=True)[0]


def test_keep_awake_respects_the_battery_safeguards():
    assert not _hold(60, on_ac=False, battery_pct=15)[0]  # at or below 15% on battery: always released
    assert not _hold(60, on_ac=False, battery_pct=24)[0] and _hold(60, on_ac=False, battery_pct=26)[0]  # on battery the deadline window holds only above 25%
    assert not _hold(60 * 20, have_complete_run=False, on_ac=False, battery_pct=90)[0]  # the day-ahead run needs mains power
    assert _hold(60 * 20, have_complete_run=False, on_ac=True, battery_pct=12)[0]  # on mains, a low battery is being charged
    assert not _hold(0, job_running=True, on_ac=False, battery_pct=14)[0]


# ---------------------------------------------------------------------------------------------- the schedule follows the OFFICIAL deadline
def test_official_deadline_uses_the_fresh_ledger_copy_else_the_live_api_else_the_stale_copy(monkeypatch):
    from datetime import UTC, datetime, timedelta

    import elitefpl.data.fpl_client as FC
    import elitefpl.forward.ledger as L

    now = datetime.now(UTC)
    dl = (now + timedelta(hours=20)).isoformat()
    monkeypatch.setattr(L, "read_health", lambda: {"next_event": 15, "next_deadline": dl, "last_success_at": now.isoformat()})
    ev, d, src = O.official_deadline()
    assert ev == 15 and d == datetime.fromisoformat(dl) and "ledger" in src

    moved = (now + timedelta(hours=26)).replace(microsecond=0)  # FPL moved the deadline; the ledger copy is old (the Mac slept)
    monkeypatch.setattr(L, "read_health", lambda: {"next_event": 15, "next_deadline": dl, "last_success_at": (now - timedelta(hours=9)).isoformat()})

    class Live:
        def bootstrap(self, force=False):
            return {"events": [{"id": 14, "is_next": False, "deadline_time": "2026-12-05T11:00:00Z"}, {"id": 15, "is_next": True, "deadline_time": moved.strftime("%Y-%m-%dT%H:%M:%SZ")}]}

    monkeypatch.setattr(FC, "FPLClient", Live)
    ev, d, src = O.official_deadline()
    assert d == moved and "live" in src  # the moved deadline wins over the stale copy

    class Down:
        def bootstrap(self, force=False):
            raise ConnectionError("offline")

    monkeypatch.setattr(FC, "FPLClient", Down)
    ev, d, src = O.official_deadline()
    assert d == datetime.fromisoformat(dl) and "stale" in src  # offline: the stale copy, labelled as such, never a guess


def test_schedule_is_derived_from_the_deadline_with_delivery_before_the_twenty_minute_mark(monkeypatch):
    from datetime import UTC, datetime, timedelta

    for hours in (20, 70):  # any deadline: nothing is a fixed weekday or clock time
        dl = datetime(2026, 12, 12, 13, 30, tzinfo=UTC) + timedelta(hours=hours)
        monkeypatch.setattr(O, "official_deadline", lambda dl=dl: (16, dl, "test"))
        s = O.schedule()
        assert "recommendation_delivery_target" in s and "(20 minutes before the deadline)" in s["recommendation_delivery_target"]
        assert s["predeadline_heavy_phase_first_tick"].endswith(f"({(dl - timedelta(minutes=125)).strftime('%H:%M')} UTC)")


def test_auto_after_a_stale_run_compares_against_the_last_full_run(tmp_path, monkeypatch):
    """GW15 verification failure: a stale run became the baseline, "nothing changed" then recomputed every heavy stage."""
    import json as J

    from elitefpl.decision import orchestrator as O

    root = tmp_path / "decision" / "GW15"
    full = {"run_id": "full1", "stale_plans": False, "baseline_run": None, "shadow_record": "A", "horizon": 5, "named": []}
    stale = {"run_id": "stale1", "stale_plans": True, "baseline_run": "full1", "shadow_record": "B", "horizon": 5, "named": []}
    for m in (full, stale):
        (root / "runs" / m["run_id"]).mkdir(parents=True)
        (root / "runs" / m["run_id"] / "manifest.json").write_text(J.dumps(m))
    (root / "LATEST").write_text("stale1")
    assert O.full_baseline(root, stale)["run_id"] == "full1" and O.full_baseline(root, full)["run_id"] == "full1"
    seen = {}
    now = datetime.now(UTC)
    monkeypatch.setattr(O, "official_deadline", lambda max_age_h=2.5: (15, now + timedelta(minutes=45), "test"))
    monkeypatch.setattr(O, "decision_root", lambda event: root)
    monkeypatch.setattr(O, "material_change_since", lambda event, base: seen.setdefault("base", base["run_id"]) and [{"player": "x"}])
    monkeypatch.setattr(O, "run", lambda *a, **k: seen.update(stale_from=(k.get("stale_from") or {}).get("run_id")) or {"run_id": "new", "complete": True})
    out = O.auto(15)
    assert seen["base"] == "full1" and out["path"] == "stale_plans_rescored" and seen["stale_from"] == "full1"
