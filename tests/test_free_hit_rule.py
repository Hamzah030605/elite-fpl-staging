"""Official 2026/27 rule: a Free Hit played in GW19 (first set) blocks the second-set Free Hit in GW20.
The rule must be enforced by the solver itself, not only flagged by the validator."""

from __future__ import annotations

import pytest
from conftest import make_world

from elitefpl.data.myteam import ChipStatus, Pick, SquadState
from elitefpl.models.xp import project
from elitefpl.optimise.solver_adapter import SolverError, run_solver
from elitefpl.optimise.validate import check_chips_and_hits


@pytest.fixture(scope="module")
def late_world():
    return make_world(n_played=17, n_future=6)  # next gameweek is 18; horizon of 5 covers GW18-22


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
    chips = [ChipStatus("freehit", "Free Hit", 3, 2, 19, None, True), ChipStatus("freehit", "Free Hit", 7, 20, 38, None, False)]
    return SquadState(entry_id=1, team_name="T", manager_name="M", next_event=18, based_on_event=17, picks=picks, bank=20, bank_replayed=20,
                      squad_value_sell=0, free_transfers=1, free_transfers_derived=True, overall_points=0, overall_rank=1, event_points=0,
                      event_rank=1, chips=chips, history=[])


def _solve(world, use_fh):
    proj = project(world, horizon=5)
    assert 19 in proj.gws and 20 in proj.gws
    return run_solver(proj, _state(world), world.bootstrap, horizon=5, overrides={"secs": 40, "use_fh": use_fh}), proj


def test_solver_refuses_free_hit_in_gw19_and_gw20(late_world):
    with pytest.raises(SolverError):
        _solve(late_world, [19, 20])


@pytest.mark.parametrize("weeks", [[19], [20], [18, 20], [18, 21]])
def test_other_free_hit_placements_remain_legal(late_world, weeks):
    plan, _ = _solve(late_world, weeks)
    assert [p.gw for p in plan.plans if p.chip == "FH"] == weeks
    assert check_chips_and_hits(plan, _state(late_world)) == []
