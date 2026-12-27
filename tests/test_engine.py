"""Stage 10 one-click engine: pruning, enumeration, selection rules, caching, deadlines, locking, publication and isolation."""
from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from elitefpl.engine import collect as COL
from elitefpl.engine import plan as P
from elitefpl.engine import publish as PUB
from elitefpl.engine import review as REV
from elitefpl.engine import run as R
from elitefpl.engine.pool import dominated_players
from elitefpl.engine.solver import SolveCache, Solver

GWS = [15, 16, 17, 18, 19]


def _players(rows):
    df = pd.DataFrame(rows).set_index("id")
    for g in GWS:
        df[f"{g}_Pts"] = df["p"]
    return df


def test_dominance_needs_distinct_club_dominators_and_never_drops_owned():
    rows = [{"id": i, "element_type": 3, "team": i, "p": 5.0} for i in range(1, 21)] + [{"id": 100, "element_type": 3, "team": 1, "p": 1.0}]
    pl = _players(rows)
    price = {i: 50 for i in pl.index}
    drop = dominated_players(pl, GWS, keep=set(), price=price, need={1: 8, 2: 14, 3: 14, 4: 10})
    assert 100 in drop
    assert 100 not in dominated_players(pl, GWS, keep={100}, price=price)
    # the same number of dominators from too few clubs is not enough
    few = _players([{"id": i, "element_type": 3, "team": 1 + i % 2, "p": 5.0} for i in range(1, 8)] + [{"id": 100, "element_type": 3, "team": 9, "p": 1.0}])
    assert dominated_players(few, GWS, set(), {i: 50 for i in few.index}) == []


def test_dominance_requires_every_week_and_price_and_breaks_ties():
    rows = [{"id": i, "element_type": 2, "team": i, "p": 3.0} for i in range(1, 31)]
    pl = _players(rows)
    price = {i: 40 for i in pl.index}
    drop = dominated_players(pl, GWS, set(), price, need={2: 14, 1: 8, 3: 14, 4: 10})
    assert len(drop) == 30 - 14  # identical players: only those with at least 14 earlier ids can go
    pl.loc[1, "19_Pts"] = 9.0  # better in one week: no longer dominated
    assert 1 not in dominated_players(pl, GWS, set(), price)
    cheap = dict(price)
    cheap[30] = 39
    assert 30 not in dominated_players(pl, GWS, set(), cheap)  # nobody is as cheap


def test_first_half_enumeration_counts_every_legal_schedule():
    sched, info = P.schedules({"wc": (2, 19), "tc": (1, 19), "bb": (1, 19)}, GWS)
    assert len(sched) == 80 and info["wc"]["optional"] and not info["tc"]["optional"]
    assert all(len(set(s.values())) == len(s) for s in sched)
    later, info2 = P.schedules({"tc": (20, 38), "bb": (20, 38)}, [20, 21, 22, 23, 24])
    assert info2["tc"]["optional"] and info2["tc"]["window_extends_beyond_horizon"] and {} in later  # second-half chips may be kept
    assert P.first_action({"tc": 15, "wc": 16}, GWS) == "tc" and P.first_action({"wc": 16}, GWS) == "none"


def _fam(lb_by_action, ub_none):
    fam = {a: {"LB": v, "UB": v + 0.1} for a, v in lb_by_action.items()}
    fam["none"]["UB"] = ub_none
    return fam


def test_incumbent_chip_rule_reproduces_both_gw15_outcomes():
    early = _fam({"none": 312.38, "tc": 312.79, "wc": 313.07, "bb": 311.65}, 312.54)
    assert P.chip_pick(early)[0] == "tc"  # within 0.3: least restructuring
    late = _fam({"none": 312.46, "tc": 312.87, "wc": 313.56, "bb": 311.84}, 312.60)
    assert P.chip_pick(late)[0] == "wc"  # 0.69 apart: the rule picks the Wildcard, which the review then challenges


def test_full_pool_results_override_the_screen():
    res = [{"id": "control|x", "objective": 10.0, "dual_bound": 10.01, "tier": "screen", "tags": {"first": "tc"}},
           {"id": "control|x", "objective": 10.2, "dual_bound": 10.25, "tier": "full", "tags": {"first": "tc"}}]
    m = P.merge_best(res)
    assert m["control|x"]["LB"] == 10.2 and m["control|x"]["UB"] == 10.25
    rows = [{"id": f"control|{i}", "engine": "control", "objective": v, "dual_bound": v + 0.05, "tags": {"first": "tc"}} for i, v in enumerate([100.0, 99.5, 97.0])]
    assert set(P.contenders(rows, 1.0)) == {"control|0", "control|1"}


def test_squad_rule_ties_then_fewer_hits_and_broader_consensus():
    c = lambda s, h, g, e=True: {"score": s, "hits": h, "n_in": 0, "gens": g, "retained": 1, "eligible": e}  # noqa: E731
    pick, tied = P.select_squad([c(10.0, 1, ["control"]), c(9.8, 0, ["control", "avg"]), c(12.0, 0, ["d4"], False)], rebuild=False)
    assert pick["gens"] == ["control", "avg"] and len(tied) == 2


def test_cache_reuses_only_equal_or_tighter_solutions(tmp_path):
    c = SolveCache(tmp_path)
    c.put("ab" + "0" * 62, {"objective": 100.0, "mip_gap": 0.004})
    assert c.get("ab" + "0" * 62, 0.005) is not None
    assert c.get("ab" + "0" * 62, 0.0005) is None  # looser than asked: solve again
    c.put("ab" + "0" * 62, {"objective": 100.0, "mip_gap": 0.0001})
    assert c.get("ab" + "0" * 62, 0.0005) is not None


def test_nothing_starts_after_the_deadline(tmp_path):
    s = Solver(tmp_path / "b.pkl", tmp_path, None, workers=2)
    out = s.run([{"id": "a", "engine": "control", "forced": {}}], deadline=time.monotonic() - 1)
    assert out[0]["error"].startswith("skipped") and s.stats["skipped_deadline"] == 1


def test_one_run_at_a_time_and_stale_locks_are_cleared(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_ENGINE_HOME", str(tmp_path / "home"))
    with R.Lock():
        holder = (tmp_path / "home" / "run.lock").read_text()
        assert holder == str(os.getpid())
        (tmp_path / "home" / "run.lock").write_text(str(os.getppid()))  # another live process holds it
        with pytest.raises(R.AlreadyRunning):
            R.Lock().__enter__()
        (tmp_path / "home" / "run.lock").write_text(str(os.getpid()))
    (tmp_path / "home" / "run.lock").write_text("999999")  # a dead process
    with R.Lock():
        pass


def test_failed_or_illegal_runs_never_replace_the_published_recommendation(tmp_path):
    root = tmp_path / "engine"
    base = {"event": 16, "status": "verified", "legality": {"ok": True}, "team": {"xi": [1], "bench": [], "captain": 1, "vice": 2}}
    good = {**base}
    bad = {**base, "status": "failed"}
    illegal = {**base, "legality": {"ok": False}}
    assert PUB.publishable(good) and not PUB.publishable(bad) and not PUB.publishable(illegal)
    (root).mkdir(parents=True)
    PUB.atomic_write(root / "LATEST", str(tmp_path / "r1"))
    (tmp_path / "r1").mkdir()
    (tmp_path / "r1" / "recommendation.json").write_text(json.dumps({"event": 16, "marker": "good"}))
    assert PUB.latest(root)["marker"] == "good" and PUB.latest(root, event=17) is None


def test_next_event_is_by_deadline_not_by_flag():
    boot = {"events": [{"id": 15, "deadline_time": "2026-12-12T13:30:00Z", "is_next": True}, {"id": 16, "deadline_time": "2026-12-19T11:00:00Z", "is_next": False}]}
    assert COL.next_event(boot, datetime(2026, 12, 12, 12, 0, tzinfo=UTC))[0] == 15
    assert COL.next_event(boot, datetime(2026, 12, 12, 13, 40, tzinfo=UTC))[0] == 16
    with pytest.raises(COL.CollectError):
        COL.next_event(boot, datetime(2027, 6, 1, tzinfo=UTC))


def test_review_challenges_a_curse_fragile_rebuild():
    mk = lambda obj, pure, gain, first, stress: {"objective": obj, "LB": obj, "UB": obj + 0.05, "pure_net_points": pure, "new_player_gain": gain, "cross_engine": {e: obj for e in "abcdefghi"},  # noqa: E731
                                                  "first_week_autosub": first, "stress_first_week": stress, "in_ids": list(range(8)), "label": "x", "bank_after": 0.1}
    pick = mk(313.56, 298.7, 10.0, 58.0, 62.0)
    alt = {**mk(312.87, 297.9, 0.0, 63.0, 67.0), "label": "Triple Captain", "in_ids": []}
    rv = REV.review({"action": "wc", "chip": "wc", "pick": pick, "alternative": alt, "families": {"control": {"wc": {"LB": 313.56}, "none": {"LB": 312.46}}}, "curse_ratio": 0.83, "warnings": []})
    by = {c["check"]: c for c in rv["checks"]}
    assert by["optimisers_curse"]["status"] == "fail" and rv["confidence"] == "low" and rv["close_call"]
    assert by["price_knife_edge"]["status"] == "warn" and by["value_of_waiting"]["status"] in ("warn", "ok")
    assert "historically only 83%" in rv["counterargument"] or "Pure-points lead" in rv["counterargument"]


def test_funding_moves_are_reported():
    outs = [{"name": "A", "pos": "GK", "xp_window": 18.0}, {"name": "B", "pos": "MID", "xp_window": 22.0}]
    ins = [{"name": "C", "pos": "GK", "xp_window": 17.9}, {"name": "D", "pos": "MID", "xp_window": 27.0}]
    assert REV.funding_moves(outs, ins) == ["A (18.0) for C (17.9)"]


def test_engine_areas_are_protected_from_tests(monkeypatch):
    from elitefpl.safety import LiveStateProtected

    monkeypatch.setenv("ELITEFPL_ENGINE_HOME", str(Path.home() / "elite-fpl-engine"))
    with pytest.raises(LiveStateProtected):
        R.engine_home()


def test_unknown_engine_is_refused():
    from elitefpl.engine import solver as S

    with pytest.raises(ValueError, match="unknown engine"):
        S._projection({"engine": "control|H15x0.95"})


def test_scheduled_tick_only_runs_when_due():
    from elitefpl.engine import tick as T

    dl = datetime(2026, 12, 19, 11, 0, tzinfo=UTC)
    rec = {"data_fetched_at": (dl - timedelta(hours=10)).isoformat()}
    assert not T.due(dl - timedelta(hours=40), dl, None, [])[0]  # too early
    assert T.due(dl - timedelta(hours=20), dl, None, [])[0]  # nothing published yet
    assert not T.due(dl - timedelta(hours=5), dl, rec, [])[0]  # current
    assert T.due(dl - timedelta(hours=5), dl, rec, ["X price 5.0 -> 5.1"])[0]  # material change
    assert T.due(dl - timedelta(hours=2), dl, rec, [])[0]  # close to the deadline, older than 2 h
    assert not T.due(dl - timedelta(minutes=30), dl, rec, [])[0]  # too late: the button and verification own the last minutes
    cut_short = {**rec, "solver": {"skipped_deadline": 13}}
    assert T.due(dl - timedelta(hours=5), dl, cut_short, [])[0]  # current, but the time budget cut solves: finish them from the cache
    assert not T.due(dl - timedelta(hours=5), dl, {**rec, "solver": {"skipped_deadline": 0}}, [])[0]


class _Client:
    def __init__(self, fail_boot=False, boot=None):
        self.fail_boot, self.boot = fail_boot, boot or {"events": [{"id": 16, "deadline_time": "2026-12-19T11:00:00Z", "is_next": True}], "elements": [], "teams": []}

    def bootstrap(self, force=False):
        from elitefpl.data.fpl_client import FPLAPIError

        if self.fail_boot:
            raise FPLAPIError("network down")
        return self.boot

    def fixtures(self, force=False):
        return []

    def element_summaries(self, ids, force=False):
        return {}


def test_network_failure_stops_before_anything_is_published(tmp_path):
    with pytest.raises(COL.CollectError, match="unavailable"):
        COL.collect(tmp_path / "f", client=_Client(fail_boot=True), now=datetime(2026, 12, 15, tzinfo=UTC))


def test_account_page_outage_reuses_the_previous_squad_and_says_so(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from elitefpl.data.fpl_client import FPLAPIError

    prev = tmp_path / "prev"
    prev.mkdir()
    (prev / "entry_5804101.json").write_text("{}")
    calls = []

    def load(entry, client, bootstrap=None, force=False):
        calls.append(force)
        if force:
            raise FPLAPIError("503 updating")
        return SimpleNamespace(free_transfers=1, bank=24, element_ids=[1])

    monkeypatch.setattr(COL, "load_squad_state", load)
    monkeypatch.setattr(COL, "players_frame", lambda b: pd.DataFrame({"id": []}))
    rec = COL.collect(tmp_path / "f", previous=prev, client=_Client(), now=datetime(2026, 12, 15, tzinfo=UTC))
    assert rec["squad_verified"] is False and "NOT re-verified" in rec["warnings"][0] and calls == [True, False]
    with pytest.raises(COL.CollectError, match="no previous squad"):
        COL.collect(tmp_path / "g", previous=None, client=_Client(), now=datetime(2026, 12, 15, tzinfo=UTC))


def test_a_later_run_can_borrow_from_a_sealed_earlier_run(tmp_path, monkeypatch):
    """Found by pressing the button twice on live data: published runs are read-only, and copying their permissions made the next run fail."""
    from types import SimpleNamespace

    from elitefpl.data.fpl_client import FPLAPIError
    from elitefpl.engine import publish as PUB

    boot = {"events": [{"id": 16, "deadline_time": "2026-12-19T11:00:00Z", "is_next": True}], "teams": [],
            "elements": [{"id": 1, "team": 1, "minutes": 90, "total_points": 5, "event_points": 5, "starts": 1}]}
    prev = tmp_path / "prev"
    prev.mkdir()
    (prev / "_freeze.json").write_text(json.dumps({"captured_at": "2026-12-14T09:00:00+00:00"}))
    (prev / "bootstrap-static.json").write_text(json.dumps({"data": boot}))
    (prev / "element-summary_1.json").write_text(json.dumps({"data": {"history": []}, "fetched_at": time.time()}))
    (prev / "entry_5804101.json").write_text("{}")

    def load(entry, client, bootstrap=None, force=False):
        if force:
            raise FPLAPIError("503 updating")  # the account-page fallback copies the earlier squad files too
        return SimpleNamespace(free_transfers=1, bank=24, element_ids=[1])

    class Client(_Client):
        def element_summaries(self, ids, force=False):
            return {i: {} for i in ids}

    monkeypatch.setattr(COL, "load_squad_state", load)
    monkeypatch.setattr(COL, "players_frame", lambda b: pd.DataFrame({"id": [1]}))
    for name, source in (("second", prev), ("third", tmp_path / "second")):
        PUB.seal(source)
        rec = COL.collect(tmp_path / name, previous=source, client=Client(boot=boot), now=datetime(2026, 12, 15, tzinfo=UTC))
        assert rec["summaries_reused"] == 1
        assert all(os.access(p, os.W_OK) for p in (tmp_path / name).glob("*.json"))
        (tmp_path / name / "bootstrap-static.json").write_text(json.dumps({"data": boot}))  # the real client saves it here


def test_flat_battery_refuses_a_heavy_run_and_keeps_the_last_recommendation(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path / "led"))
    monkeypatch.setenv("ELITEFPL_ENGINE_HOME", str(tmp_path / "home"))
    (tmp_path / "led" / "engine").mkdir(parents=True)
    (tmp_path / "led" / "engine" / "LATEST").write_text("previous")
    monkeypatch.setattr(R, "power_state", lambda: (9, False))
    with pytest.raises(RuntimeError, match="battery"):
        R.execute(replay=tmp_path / "nothing")
    assert (tmp_path / "led" / "engine" / "LATEST").read_text() == "previous"
    assert R.read_status()["state"] == "failed" and "unchanged" in R.read_status()["message"]


def test_cancel_stops_at_the_next_step(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path / "led"))
    monkeypatch.setenv("ELITEFPL_ENGINE_HOME", str(tmp_path / "home"))
    pr = R.Progress("run1", time.monotonic(), 600, tmp_path / "log")
    assert R.read_status()["state"] == "running" and R.cancel()
    with pytest.raises(R.Cancelled):
        pr.within(1, 2, "x")


def test_four_chip_weeks_use_the_additive_screen_and_keep_the_best_families():
    sched, info = P.schedules({"wc": (2, 19), "fh": (2, 19), "tc": (1, 19), "bb": (1, 19)}, GWS)
    assert len(sched) == 260 > P.MAX_EXHAUSTIVE
    singles = {P.schedule_id(s): 100.0 + sum({"wc": 2.0, "fh": 1.0, "tc": 6.0, "bb": 10.0}[c] - (w - 15) * 0.2 for c, w in s.items()) for s in P.single_chip_schedules(info)}
    kept = P.additive_screen(sched, singles, GWS)
    assert 40 <= len(kept) < 200
    fams = {P.first_action(s, GWS) for s in kept}
    assert fams == {"none", "wc", "fh", "tc", "bb"}
    best = max(sched, key=lambda s: sum(singles.get(f"{c.upper()}{w}", 100.0) - 100.0 for c, w in s.items()))
    assert best in kept


def test_candidates_carry_the_transfer_count_the_tie_rule_needs():
    """Regression: the squad tie rule crashed (KeyError n_in) on a non-rebuild decision because the engine never set it."""
    from types import SimpleNamespace

    es = SimpleNamespace()
    state = SimpleNamespace(picks=[SimpleNamespace(element=i) for i in range(1, 16)])
    rec = {"objective": 10.0, "dual_bound": 10.1, "forced": {"tc": 15}, "weeks": [{"gw": 15, "chip": "TC", "hits": 0, "xi_ids": list(range(1, 12)), "bench_ids": [12, 13, 14, 99]}]}
    merged = {"control|TC15": {**rec, "LB": 10.0, "UB": 10.1, "tier": "full"}}
    fam = {"tc": {"best": {"id": "control|TC15", "forced": {"tc": 15}}}}
    out = R._candidates([], merged, fam, {}, GWS, es, [p.element for p in state.picks], {}, state)
    assert out[0]["n_in"] == 1 and out[0]["in_ids"] == [99]
    pick, _ = P.select_squad([{**out[0], "score": 1.0, "hits": 0, "retained": 0}], rebuild=False)
    assert pick["n_in"] == 1


def test_one_unsolved_schedule_does_not_cost_the_run_but_a_missing_family_does():
    warnings = []
    pr = type("P", (), {"warn": lambda self, m: warnings.append(m)})()
    ok = [{"id": "control|TC15-BB16", "forced": {"tc": 15, "bb": 16}, "objective": 1.0}, {"id": "control|BB17-TC16", "forced": {"tc": 16, "bb": 17}, "objective": 1.0}]
    hard = {"id": "control|WC15-TC17-BB19", "forced": {"wc": 15, "tc": 17, "bb": 19}, "error": "SolverError: no feasible solution"}
    other = {"id": "control|WC15-TC16-BB19", "forced": {"wc": 15, "tc": 16, "bb": 19}, "objective": 1.0}
    assert R._unsolved([*ok, hard, other], GWS, pr) == [] and "not covered" in warnings[0]
    with pytest.raises(RuntimeError, match="cannot be made"):
        R._unsolved([*ok, hard], GWS, pr)  # no Wildcard-now schedule solved at all


def test_a_worse_full_pool_solve_never_replaces_a_better_screened_plan():
    screen = {"id": "d4|x", "tier": "screen", "objective": 310.16, "dual_bound": 310.28, "weeks": "screen plan"}
    cut_short = {"id": "d4|x", "tier": "full", "objective": 306.16, "dual_bound": 310.30, "weeks": "poor plan"}
    for order in ([screen, cut_short], [cut_short, screen]):
        m = P.merge_best(order)["d4|x"]
        assert m["LB"] == 310.16 and m["UB"] == 310.30 and m["weeks"] == "screen plan" and m["tier"] == "full"
    better = {"id": "d4|x", "tier": "full", "objective": 310.20, "dual_bound": 310.21, "weeks": "full plan"}
    assert P.merge_best([screen, better])["d4|x"]["weeks"] == "full plan" and P.merge_best([screen, better])["d4|x"]["UB"] == 310.21


def test_a_hit_that_buys_nothing_is_removed():
    from elitefpl.engine.solver import drop_wasted_hits

    weeks = [{"chip": None, "in": [], "free_transfers": 1, "hits": 1}, {"chip": "WC", "in": [1, 2, 3], "free_transfers": 1, "hits": 0}, {"chip": None, "in": [1, 2], "free_transfers": 1, "hits": 1}]
    r = drop_wasted_hits({"objective": 306.0, "bound_gap_points": 4.1, "weeks": weeks})
    assert r["objective"] == 310.0 and r["wasted_hits_removed"] == 1 and [w["hits"] for w in r["weeks"]] == [0, 0, 1] and abs(r["bound_gap_points"] - 0.1) < 1e-9


def test_a_nearly_empty_battery_on_mains_uses_fewer_workers(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ELITEFPL_ENGINE_HOME", str(tmp_path / "engine"))
    monkeypatch.setattr(R, "power_state", lambda: (5, True))
    with pytest.raises(Exception):  # noqa: B017 - the archived data directory is empty; only the power handling is under test
        R.execute(replay=tmp_path / "nothing")
    assert any("charger" in w for w in R.read_status()["warnings"])


@pytest.mark.parametrize(("asleep", "first_gap", "calls"), [(0, 0.2, 1), (900, 0.2, 2), (900, 0.001, 1)])
def test_a_solve_frozen_by_sleep_is_repeated_once(monkeypatch, asleep, first_gap, calls):
    from types import SimpleNamespace

    from elitefpl.engine import solver as S

    clock = {"wall": 0.0, "mono": 0.0}
    monkeypatch.setattr(S, "time", SimpleNamespace(time=lambda: clock["wall"], monotonic=lambda: clock["mono"]))
    seen = []

    def solve():
        clock["mono"] += 10
        clock["wall"] += 10 + (asleep if not seen else 0)  # the first attempt is the one the Mac sleeps through
        seen.append(1)
        return SimpleNamespace(diagnostics={"mip_gap": first_gap if len(seen) == 1 else 0.001})

    res, repeats = S.solve_through_sleep(solve, 0.005)
    assert len(seen) == calls and repeats == calls - 1
    assert res.diagnostics["mip_gap"] <= 0.2


def test_a_solve_that_found_nothing_because_the_mac_slept_is_repeated(monkeypatch):
    from types import SimpleNamespace

    from elitefpl.engine import solver as S

    clock = {"wall": 0.0}
    monkeypatch.setattr(S, "time", SimpleNamespace(time=lambda: clock["wall"], monotonic=lambda: 0.0))
    seen = []

    def solve():
        seen.append(1)
        if len(seen) == 1:
            clock["wall"] += 900
            raise RuntimeError("no feasible solution within 25s")
        return SimpleNamespace(diagnostics={"mip_gap": 0.0})

    assert S.solve_through_sleep(solve, 0.005)[1] == 1
    with pytest.raises(RuntimeError):  # without sleep a failure is a failure
        seen.clear()
        S.solve_through_sleep(lambda: (_ for _ in ()).throw(RuntimeError("infeasible")), 0.005)


@pytest.mark.parametrize(("power", "held"), [((80, True), True), ((60, False), True), ((10, False), False), ((5, True), True)])
def test_a_run_holds_the_mac_awake_only_for_its_own_lifetime(monkeypatch, power, held):
    from elitefpl.engine import run as R

    started = []
    monkeypatch.setattr(R, "power_state", lambda: power)
    monkeypatch.setattr(R.subprocess, "Popen", lambda cmd, **_: started.append(cmd) or "proc")
    assert (R.hold_awake() == "proc") is held
    if held:
        assert started[0] == ["caffeinate", "-i", "-s", "-w", str(os.getpid())]
