"""Optimisation constraint tests: the MILP must only ever produce legal plans, and the
independent checker must reject illegal ones."""

from __future__ import annotations

import copy

import pytest

from elitefpl.data.myteam import ChipStatus, Pick, SquadState
from elitefpl.models.xp import project
from elitefpl.optimise.solver_adapter import GWPlan, PlanResult, best_xi_for_squad, run_solver
from elitefpl.optimise.validate import check_lineup, check_plan, check_squad


def _state(world, bank=5, ft=1):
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
                      chips=[ChipStatus("wildcard", "Wildcard", 1, 2, 19, None, True)], history=[])


@pytest.fixture(scope="module")
def proj(world):
    return project(world, horizon=4)


@pytest.mark.parametrize("horizon,ft", [(1, 1), (3, 2), (4, 5)])
def test_solver_plans_are_legal(world, proj, horizon, ft):
    st = _state(world, ft=ft)
    plan = run_solver(proj, st, world.bootstrap, horizon=horizon, overrides={"secs": 60, "gap": 0.0})
    v = check_plan(plan, st, world.bootstrap)
    assert v.ok, v.errors
    first = plan.first
    assert len(first.lineup) == 11 and len(first.bench) == 4
    assert first.hits >= max(0, len(first.transfers_in) - ft)


def test_wildcard_plan_is_legal(world, proj):
    st = _state(world, ft=1)
    plan = run_solver(proj, st, world.bootstrap, horizon=3, overrides={"secs": 60, "use_wc": [7]})
    assert plan.first.chip == "WC"
    assert plan.first.hits == 0
    assert check_plan(plan, st, world.bootstrap).ok


def test_banned_and_locked_players_respected(world, proj):
    st = _state(world)
    w = proj.players
    best = w.sort_values("7_Pts", ascending=False).index
    banned = int(next(p for p in best if p not in st.element_ids))
    locked_out = [int(p) for p in best if p not in st.element_ids and p != banned][:1]
    plan = run_solver(proj, st, world.bootstrap, horizon=2,
                      overrides={"banned": [banned], "locked": locked_out, "weekly_hit_limit": 2})
    for gp in plan.plans:
        assert banned not in gp.lineup + gp.bench
        assert all(lp in gp.lineup + gp.bench for lp in locked_out)


def test_budget_never_exceeded(world, proj):
    st = _state(world, bank=0)
    plan = run_solver(proj, st, world.bootstrap, horizon=3)
    assert all(gp.itb_after >= -1e-6 for gp in plan.plans)
    assert check_plan(plan, st, world.bootstrap).ok


def test_best_xi_is_legal_and_optimal_for_fixed_squad(world, proj):
    st = _state(world)
    xi, bench, cap, vc, total = best_xi_for_squad(proj, st.element_ids, 7)
    el = {e["id"]: e for e in world.bootstrap["elements"]}
    assert not check_lineup(xi, bench, st.element_ids, cap, vc, el, world.bootstrap["element_types"])
    plan = run_solver(proj, st, world.bootstrap, horizon=1, overrides={"num_transfers": 0, "ft_use_penalty": 0})
    # The MILP's lineup value equals exhaustive enumeration (solver inputs are rounded to 4 d.p.).
    assert abs(plan.first.xp_lineup - total) < 1e-3


def test_checker_rejects_illegal_plans(world):
    st = _state(world)
    el = {e["id"]: e for e in world.bootstrap["elements"]}
    types = world.bootstrap["element_types"]
    rules = world.bootstrap["game_config"]["rules"]
    squad = st.element_ids
    # four players from one club
    same_club = [e["id"] for e in world.bootstrap["elements"] if e["team"] == 1][:4]
    bad = squad[:11] + same_club
    assert any("club" in e for e in check_squad(bad, el, rules, types))
    # wrong formation: 2 defenders
    gks = [p for p in squad if el[p]["element_type"] == 1]
    defs = [p for p in squad if el[p]["element_type"] == 2]
    mids = [p for p in squad if el[p]["element_type"] == 3]
    fwds = [p for p in squad if el[p]["element_type"] == 4]
    lineup = gks[:1] + defs[:2] + mids[:5] + fwds[:3]
    errs = check_lineup(lineup, [gks[1]] + defs[2:], squad, lineup[0], lineup[1], el, types)
    assert any("formation" in e for e in errs)
    # captain on the bench
    lineup = gks[:1] + defs[:4] + mids[:4] + fwds[:2]
    errs = check_lineup(lineup, [gks[1]], squad, defs[4], lineup[1], el, types)
    assert any("captain" in e for e in errs)
    # overspend
    pricey = sorted([e for e in world.bootstrap["elements"] if e["id"] not in squad and e["element_type"] == 3],
                    key=lambda e: -e["now_cost"])[0]
    cheap_mid = min(mids, key=lambda p: el[p]["now_cost"])
    gp = GWPlan(gw=7, chip=None, transfers_in=[pricey["id"]], transfers_out=[cheap_mid],
                lineup=[p for p in squad if p != cheap_mid][:10] + [pricey["id"]],
                bench=[p for p in squad if p != cheap_mid][10:], captain=pricey["id"], vice_captain=squad[2],
                triple_captain=False, free_transfers=1, hits=0, itb_after=-1, xp_lineup=0)
    poor = copy.deepcopy(st)
    poor.bank = 0
    v = check_plan(PlanResult(1, [7], [gp], 0, 0, None, {}, 0), poor, world.bootstrap)
    assert not v.ok
