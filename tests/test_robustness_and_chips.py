"""Regression tests for two production failures seen on 2026-11-20:

* a single robustness re-solve that found no incumbent ("sens4: no feasible solution within 45s") aborted the
  whole ``elitefpl run`` after the new summary was written but before the report, leaving a stale report;
* the joint 11-GW Free Hit solve never produced a plan; Free Hit weeks are now scored one single-period solve each.
"""

from __future__ import annotations

import pytest

from elitefpl.data.myteam import ChipStatus, Pick, SquadState
from elitefpl.models.xp import project
from elitefpl.optimise import sensitivity
from elitefpl.optimise.chips import free_hit_scan
from elitefpl.optimise.solver_adapter import SolverError, best_xi_for_squad


def _state(world, bank=5, ft=1):
    """Cheapest legal 15 (max 2 per club), same construction as tests/test_optimiser.py."""
    el = world.bootstrap["elements"]
    chosen, per_team = [], {}
    for et, need in ((1, 2), (2, 5), (3, 5), (4, 3)):
        for e in sorted([x for x in el if x["element_type"] == et], key=lambda x: x["now_cost"]):
            if need == 0:
                break
            if per_team.get(e["team"], 0) >= 2:
                continue
            chosen.append(e)
            per_team[e["team"]] = per_team.get(e["team"], 0) + 1
            need -= 1
    picks = [Pick(element=e["id"], element_type=e["element_type"], purchase_price=e["now_cost"] - 1,
                  selling_price=e["now_cost"], now_cost=e["now_cost"], position=k + 1, multiplier=1,
                  is_captain=k == 0, is_vice_captain=k == 1) for k, e in enumerate(chosen)]
    return SquadState(entry_id=1, team_name="T", manager_name="M", next_event=7, based_on_event=6, picks=picks, bank=bank,
                      bank_replayed=bank, squad_value_sell=0, free_transfers=ft, free_transfers_derived=True,
                      overall_points=0, overall_rank=1, event_points=0, event_rank=1,
                      chips=[ChipStatus("freehit", "Free Hit", 3, 2, 19, None, True)], history=[])


@pytest.fixture(scope="module")
def proj(world):
    return project(world, horizon=4)


def test_failed_resolve_is_counted_not_fatal(world, proj, monkeypatch):
    real = sensitivity.run_solver

    def flaky(pp, state, bootstrap, horizon, label="", overrides=None):
        if label in {"sens1", "sens3"}:
            raise SolverError(f"{label}: no feasible solution within 45s")
        return real(pp, state, bootstrap, horizon=horizon, label=label, overrides=overrides)

    monkeypatch.setattr(sensitivity, "run_solver", flaky)
    # one worker per job in-process: patch ProcessPoolExecutor with a serial stand-in so the monkeypatch applies
    class _Serial:
        def __init__(self, *a, **k): ...
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def map(self, fn, it): return [fn(x) for x in it]

    monkeypatch.setattr(sensitivity, "ProcessPoolExecutor", _Serial)
    st = _state(world)
    r = sensitivity.run_sensitivity(proj, st, world.bootstrap, horizon=2, n=4, overrides={"secs": 20})
    assert r.n_requested == 4 and r.n_failed == 2 and r.n == 2  # the retry fails again here: flaky() always raises
    assert all("no feasible solution" in f for f in r.failures)
    # shares are fractions of the solves that returned a plan, so they can still reach 1.0
    assert abs(sum(r.n_transfers_freq) - 1.0) < 1e-9


def test_all_resolves_failing_raises_clearly(world, proj, monkeypatch):
    def always(*a, **k):
        raise SolverError("boom")

    monkeypatch.setattr(sensitivity, "run_solver", always)

    class _Serial:
        def __init__(self, *a, **k): ...
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def map(self, fn, it): return [fn(x) for x in it]

    monkeypatch.setattr(sensitivity, "ProcessPoolExecutor", _Serial)
    with pytest.raises(RuntimeError, match="every robustness re-solve failed"):
        sensitivity.run_sensitivity(proj, _state(world), world.bootstrap, horizon=2, n=2)


def test_free_hit_scan_is_exact_single_week_and_never_negative(world, proj):
    st = _state(world)
    weeks, failures = free_hit_scan(proj, st, world.bootstrap, gws=proj.gws[:3], secs=30)
    assert not failures and len(weeks) == 3
    for w in weeks:
        # the current squad is always a feasible Free Hit squad, so a Free Hit can never score less than keeping it
        assert w.gain >= -1e-6
        assert w.chip == "FH"
        _, _, _, _, keep = best_xi_for_squad(proj, st.element_ids, w.gw)
        assert w.keep_xp == pytest.approx(keep)
        assert w.fh_xp == pytest.approx(w.keep_xp + w.gain)


def test_free_hit_scan_reports_failures_instead_of_raising(world, proj, monkeypatch):
    from elitefpl.optimise import chips

    def boom(*a, **k):
        raise SolverError("fh: no feasible solution within 1s")

    monkeypatch.setattr(chips, "run_solver", boom)
    weeks, failures = free_hit_scan(proj, _state(world), world.bootstrap, gws=proj.gws[:2], secs=1)
    assert weeks == [] and len(failures) == 2


def test_chip_allowed_gws_never_extends_past_the_chip_window(world):
    from elitefpl.pipeline import chip_allowed_gws

    st = _state(world)
    st.chips = [ChipStatus("bboost", "Bench Boost", 4, 1, 19, None, True),
                ChipStatus("bboost", "Bench Boost", 8, 20, 38, None, False),
                ChipStatus("3xc", "Triple Captain", 5, 1, 19, 12, False),  # first-half TC already used
                ChipStatus("wildcard", "Wildcard", 1, 2, 19, None, True)]
    gws = list(range(11, 22))  # the 11-GW chip solves run GW11-21
    allowed = chip_allowed_gws(st, ("bb", "tc", "wc"), gws)
    assert allowed["bb"] == list(range(11, 20))  # GW20/21 would need the second-half chip: excluded
    assert allowed["wc"] == list(range(11, 20))
    assert allowed["tc"] == [-1]  # not available now -> can never be placed


def test_solve_job_passes_the_chip_window_to_the_solver(world, proj, monkeypatch):
    from elitefpl import pipeline

    seen = {}

    def spy(proj_, state, bootstrap, horizon, label="", overrides=None):
        seen.update(overrides or {})
        raise SolverError("stop")

    monkeypatch.setattr(pipeline, "run_solver", spy)
    st = _state(world)
    st.chips = [ChipStatus("bboost", "Bench Boost", 4, 1, 8, None, True)]
    out = pipeline._solve_job((proj, st, world.bootstrap, "chips_bb", 4, 10, 0.01, ("bb",), {}))
    assert isinstance(out, str)  # failure returned, not raised
    assert seen["allowed_chip_gws"]["bb"] == [g for g in proj.gws[:4] if g <= 8]
    assert seen["chip_limits"]["bb"] == 1


def test_perturb_correlates_players_of_the_same_club_but_not_across_clubs(world, proj):
    """Defensive correlation: draws must move a club's GK/DEF together (and its MID/FWD together)."""
    import numpy as np

    g = proj.gws[0]
    w = proj.players
    base = w[f"{g}_Pts"].to_numpy()
    same, diff = [], []
    team = w["team"].to_numpy()
    et = w["element_type"].to_numpy()
    defs = np.where(et <= 2)[0]
    for seed in range(250):
        pp = sensitivity.perturb(proj, seed).players[f"{g}_Pts"].to_numpy()
        r = np.log((pp + 1e-9) / (base + 1e-9))
        for a in defs[:12]:
            for b in defs[:12]:
                if a < b and base[a] > 0 and base[b] > 0:
                    (same if team[a] == team[b] else diff).append((r[a], r[b]))
    s, d = np.array(same), np.array(diff)
    corr_same = np.corrcoef(s[:, 0], s[:, 1])[0, 1]
    corr_diff = np.corrcoef(d[:, 0], d[:, 1])[0, 1]
    assert corr_same > corr_diff + 0.1  # teammates co-move; strangers do not
    assert abs(corr_diff) < 0.15


def test_perturb_is_mean_preserving(world, proj):
    import numpy as np

    g = proj.gws[0]
    base = proj.players[f"{g}_Pts"].to_numpy()
    acc = np.zeros_like(base)
    n = 300
    for seed in range(n):
        acc += sensitivity.perturb(proj, seed).players[f"{g}_Pts"].to_numpy()
    assert abs(acc.sum() / n / base.sum() - 1) < 0.03


def test_transient_timeouts_are_recovered_by_one_retry(world, proj, monkeypatch):
    """The 2026-11-21 run lost 11 of 48 re-solves that solve in 1-4 s on their own: a retry must recover them."""
    real = sensitivity.run_solver
    calls = {}

    def stalls_once(pp, state, bootstrap, horizon, label="", overrides=None):
        calls[label] = calls.get(label, 0) + 1
        if label in {"sens0", "sens2"} and calls[label] == 1:
            raise SolverError(f"{label}: no feasible solution within 45s")
        return real(pp, state, bootstrap, horizon=horizon, label=label, overrides=overrides)

    class _Serial:
        def __init__(self, *a, **k): ...
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def map(self, fn, it): return [fn(x) for x in it]

    monkeypatch.setattr(sensitivity, "run_solver", stalls_once)
    monkeypatch.setattr(sensitivity, "ProcessPoolExecutor", _Serial)
    r = sensitivity.run_sensitivity(proj, _state(world), world.bootstrap, horizon=2, n=4, overrides={"secs": 20})
    assert r.n == 4 and r.n_failed == 0
    assert calls["sens0"] == 2 and calls["sens2"] == 2 and calls["sens1"] == 1


def test_chip_schedule_search_uses_every_available_chip_once_in_distinct_weeks(world, proj):
    from elitefpl.optimise.chips import available_chip_windows, chip_schedule_search

    st = _state(world)
    st.chips = [ChipStatus("wildcard", "Wildcard", 1, 2, 19, None, True),
                ChipStatus("freehit", "Free Hit", 3, 2, 19, None, True),
                ChipStatus("bboost", "Bench Boost", 4, 1, 19, None, True),
                ChipStatus("3xc", "Triple Captain", 5, 1, 19, 8, False)]  # TC already used: must be left out
    assert set(available_chip_windows(st)) == {"wc", "fh", "bb"}
    res = chip_schedule_search(proj, st, world.bootstrap, horizon=4, top_k=2, workers=1, secs=30)
    assert res["n_solved"] > 0 and res["schedules"], res
    for s in res["schedules"]:
        wk = s["weeks_by_chip"]
        assert set(wk) == {"wc", "fh", "bb"}  # every available chip used exactly once
        assert len(set(wk.values())) == 3  # one chip per gameweek
        assert all(w in proj.gws[:4] for w in wk.values())
        got = {x["chip"]: x["gw"] for x in s["weeks"] if x["chip"]}
        assert got == {"WC": wk["wc"], "FH": wk["fh"], "BB": wk["bb"]}
        assert s["gain"] > -0.5  # forcing a chip can never be materially worse than not playing it


def test_chip_schedule_search_reports_when_no_chip_is_available(world, proj):
    from elitefpl.optimise.chips import chip_schedule_search

    st = _state(world)
    st.chips = []
    assert chip_schedule_search(proj, st, world.bootstrap, workers=1)["chips"] == []
