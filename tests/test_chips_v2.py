"""Regression: the chip-schedule search must only ever force chips into gameweeks that exist and are open."""

from __future__ import annotations

from elitefpl.data.myteam import ChipStatus, Pick, SquadState
from elitefpl.models.xp import project
from elitefpl.optimise.chips import chip_schedule_search


def _state(world):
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
    picks = [Pick(element=e["id"], element_type=e["element_type"], purchase_price=e["now_cost"], selling_price=e["now_cost"], now_cost=e["now_cost"],
                  position=k + 1, multiplier=1, is_captain=k == 0, is_vice_captain=k == 1) for k, e in enumerate(chosen)]
    return SquadState(entry_id=1, team_name="T", manager_name="M", next_event=7, based_on_event=6, picks=picks, bank=5, bank_replayed=5,
                      squad_value_sell=0, free_transfers=1, free_transfers_derived=True, overall_points=0, overall_rank=1, event_points=0,
                      event_rank=1, chips=[ChipStatus("wildcard", "Wildcard", 1, 2, 19, None, True), ChipStatus("bboost", "Bench Boost", 4, 1, 19, None, True)],
                      history=[])


def test_extra_wildcard_weeks_outside_the_horizon_do_not_cause_failures(world):
    proj = project(world, horizon=4)
    res = chip_schedule_search(proj, _state(world), world.bootstrap, horizon=4, top_k=2, extra_wc_weeks=(1, 3, proj.gws[1], 12, 99), workers=1, secs=30)
    assert res["n_failed"] == 0, res["failures"]
    assert res["n_solved"] > 0
    weeks_tried = {s["weeks_by_chip"]["wc"] for s in res["schedules"]}
    assert weeks_tried <= set(proj.gws[:4])


def test_pipeline_derives_wildcard_weeks_from_the_live_horizon():
    import inspect

    from elitefpl import pipeline

    src = inspect.getsource(pipeline.run)
    assert "extra_wc_weeks=(12" not in src and "proj.gws[:5]" in src


def test_wildcard_and_free_hit_rebuilds_use_the_unrestricted_player_pool(world, monkeypatch):
    """Pruned pools are validated only for ordinary transfer optimisation; full-squad rebuilds must see every player."""
    from elitefpl.optimise import chips

    seen = []

    def fake_run_solver(proj, state, bootstrap, horizon, label, overrides=None):
        seen.append((label, dict(overrides or {})))
        raise chips.SolverError("stop after capturing the overrides")

    monkeypatch.setattr(chips, "run_solver", fake_run_solver)
    proj = project(world, horizon=3)
    state = _state(world)
    chips.free_hit_scan(proj, state, world.bootstrap, gws=[proj.gws[0]])
    try:
        chips.solve_fixed_schedule(proj, state, world.bootstrap, {"wc": proj.gws[1]}, horizon=3)
    except chips.SolverError:
        pass
    assert len(seen) == 2
    for label, ov in seen:
        assert ov["ev_per_price_cutoff"] == 0 and ov["keep_top_ev_percent"] == 100 and ov["xmin_lb"] == -1, label
    seen.clear()
    try:  # an explicit pool is respected (used for the pruning audit)
        chips.solve_fixed_schedule(proj, state, world.bootstrap, {"wc": proj.gws[1]}, horizon=3, pool={"keep_top_ev_percent": 5})
    except chips.SolverError:
        pass
    assert seen[0][1]["keep_top_ev_percent"] == 5 and "xmin_lb" not in seen[0][1]
    seen.clear()
    try:  # long horizons (the 11-week Wildcard solve) keep the pruned pool: the unrestricted problem does not converge in the time limit
        chips.solve_fixed_schedule(proj, state, world.bootstrap, {"wc": proj.gws[1]}, horizon=chips.UNRESTRICTED_MAX_HORIZON + 3)
    except (chips.SolverError, IndexError):
        pass
    assert chips.pool_for_horizon(11) == {} and chips.pool_for_horizon(7) == chips.REBUILD_POOL
    assert not seen or "keep_top_ev_percent" not in seen[0][1]
