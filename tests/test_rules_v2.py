"""Rule-level tests (Stage 1): free-transfer banking, hits, selling prices, chip restrictions, automatic
substitutions, captaincy and vice-captaincy. Everything here encodes the official 2026/27 rules, except that the
Wildcard/Free Hit free-transfer behaviour (banked count unchanged, no +1) is *empirically supported by public manager
histories, not officially confirmed* (docs/v2/rule_verification.json).
"""

from __future__ import annotations

import random
from types import SimpleNamespace

import pytest

from elitefpl.backtest.policy import realised_points
from elitefpl.data.myteam import ChipStatus, Pick, SquadState, replay_free_transfers, selling_price
from elitefpl.models.xp import project
from elitefpl.optimise.solver_adapter import SolverError, run_solver
from elitefpl.optimise.validate import check_chips_and_hits, check_plan


# ----------------------------------------------------------------------------------------------- helpers
def chips(first_available=True, second_available=False, used: dict | None = None):
    used = used or {}
    out, cid = [], 1
    for name, lo1 in (("wildcard", 2), ("freehit", 2), ("bboost", 1), ("3xc", 1)):
        for (lo, hi), avail in (((lo1, 19), first_available), ((20, 38), second_available)):
            u = used.get((name, lo))
            out.append(ChipStatus(name, name, cid, lo, hi, u, avail and u is None))
            cid += 1
    return out


def plan_of(*gws):
    """gws: tuples (gw, chip, n_transfers_in, free_transfers_reported, hits_reported, triple_captain)."""
    return SimpleNamespace(plans=[
        SimpleNamespace(gw=g, chip=c, transfers_in=list(range(n)), free_transfers=ft, hits=h, triple_captain=tc)
        for (g, c, n, ft, h, tc) in gws])


def state_with(ft=1, chips_=None, picks=None):
    return SimpleNamespace(free_transfers=ft, chips=chips_ or chips(), picks=picks or [1])


# ---------------------------------------------------------------------------------- free-transfer replay
def test_banked_transfers_carry_unchanged_through_a_wildcard_week():
    # GW2..GW4 roll (1 -> 2 -> 3 -> 4 available), Wildcard in GW5: still 4 available in GW6 (no +1, nothing used).
    no_chip = replay_free_transfers([], 1, 5, set(), set())
    assert no_chip == 4
    assert replay_free_transfers([], 1, 6, {5}, set()) == no_chip


def test_banked_transfers_carry_unchanged_through_a_free_hit_week():
    assert replay_free_transfers([], 1, 6, set(), {5}) == replay_free_transfers([], 1, 5, set(), set())


def test_chip_week_transfers_do_not_consume_banked_transfers():
    wc_week_moves = [{"event": 5}] * 7  # seven free changes inside the Wildcard week
    assert replay_free_transfers(wc_week_moves, 1, 6, {5}, set()) == 4


def test_regular_transfers_consume_then_floor_then_accrue():
    three = [{"event": 2}] * 3  # three moves with one available: two hits, bank empty, +1 next week
    assert replay_free_transfers(three, 1, 3, set(), set()) == 1
    assert replay_free_transfers([{"event": 2}], 1, 3, set(), set()) == 1


def test_free_transfer_cap_is_five():
    assert replay_free_transfers([], 1, 20, set(), set()) == 5


# ------------------------------------------------------------------------------------------ selling prices
@pytest.mark.parametrize("purchase,now,expected", [
    (50, 54, 52),  # profit 0.4 -> keep half = 0.2
    (50, 53, 51),  # profit 0.3 -> 0.15 rounded DOWN to 0.1
    (50, 51, 50),  # profit 0.1 -> 0.05 rounded down to 0
    (50, 50, 50),
    (50, 48, 48),  # losses are taken in full
    (155, 158, 156),
    (40, 39, 39),
])
def test_selling_price_rule(purchase, now, expected):
    assert selling_price(purchase, now) == expected


def test_selling_price_never_exceeds_current_price():
    for purchase in range(39, 160):
        for now in range(39, 160):
            assert selling_price(purchase, now) <= max(now, purchase)
            assert selling_price(purchase, now) <= now


# --------------------------------------------------------------------------- chip, hit and FT-state audit
def test_legal_plan_with_hits_and_wildcard_passes():
    # FT 2: GW10 makes 3 moves (1 hit) -> FT 1 +... GW11 Wildcard keeps the banked count -> GW12 sees the same count.
    plan = plan_of((10, None, 3, 2, 1, False), (11, "WC", 9, 1, 0, False), (12, None, 1, 1, 0, False))
    assert check_chips_and_hits(plan, state_with(ft=2)) == []


def test_wrong_hit_count_is_flagged():
    plan = plan_of((10, None, 3, 1, 0, False))  # three moves with one FT must cost two hits
    errs = check_chips_and_hits(plan, state_with(ft=1))
    assert any("hit" in e for e in errs)


def test_wrong_free_transfer_state_after_chip_is_flagged():
    # After a Wildcard the banked count must be unchanged (1), not 2 and not reset.
    plan = plan_of((10, "WC", 8, 1, 0, False), (11, None, 0, 2, 0, False))
    assert any("free transfers" in e for e in check_chips_and_hits(plan, state_with(ft=1)))
    plan_ok = plan_of((10, "WC", 8, 1, 0, False), (11, None, 0, 1, 0, False))
    assert check_chips_and_hits(plan_ok, state_with(ft=1)) == []


def test_free_hit_week_never_costs_hits():
    plan = plan_of((10, "FH", 11, 1, 0, False), (11, None, 1, 1, 0, False))
    assert check_chips_and_hits(plan, state_with(ft=1)) == []


def test_chip_restrictions():
    base = state_with(ft=1)
    # triple captain together with another chip
    assert any("combined" in e for e in check_chips_and_hits(plan_of((10, "WC", 8, 1, 0, True)), base))
    # a chip already used this half
    used = state_with(chips_=chips(used={("wildcard", 2): 5}))
    assert any("already used" in e or "not available" in e for e in check_chips_and_hits(plan_of((10, "WC", 8, 1, 0, False)), used))
    # the same chip twice in one half-season window
    twice = plan_of((10, "WC", 8, 1, 0, False), (12, "WC", 8, 1, 0, False))
    assert any("twice" in e for e in check_chips_and_hits(twice, base))
    # Free Hit in GW1; chip outside any open window
    assert any("GW1" in e or "not available" in e for e in check_chips_and_hits(plan_of((1, "FH", 11, 1, 0, False)), base))
    assert any("not available" in e for e in check_chips_and_hits(plan_of((40, "BB", 0, 1, 0, False)), base))


def test_free_hit_in_gw19_blocks_free_hit_in_gw20():
    both_open = state_with(chips_=chips(second_available=True))
    plan = plan_of((19, "FH", 11, 1, 0, False), (20, "FH", 11, 1, 0, False))
    assert any("GW19" in e for e in check_chips_and_hits(plan, both_open))
    ok = plan_of((18, "FH", 11, 1, 0, False), (20, "FH", 11, 1, 0, False))
    assert not any("GW19" in e for e in check_chips_and_hits(ok, both_open))


def test_second_set_is_usable_after_the_first_window():
    plan = plan_of((20, "BB", 0, 1, 0, False))
    assert check_chips_and_hits(plan, state_with(chips_=chips(second_available=True))) == []


# ------------------------------------------------------------------------- automatic substitutions etc.
ET = {1: 1, 2: 2, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 3, 10: 4, 11: 4, 12: 1, 13: 2, 14: 3, 15: 4}
XI, BENCH = list(range(1, 12)), [12, 13, 14, 15]


def _flat(pts=2, mins=90):
    return {p: pts for p in ET}, {p: mins for p in ET}


def test_bench_order_decides_who_comes_on():
    pts, mins = _flat()
    mins[10], pts[10] = 0, 0  # a forward does not play
    pts[13], pts[14], pts[15] = 9, 5, 7  # bench DEF, MID, FWD
    # ten players on 2 (captain 9 doubled) + first legal bench player in order
    assert realised_points(XI, [12, 13, 14, 15], 9, 8, ET, pts, mins) == 20 + 9 + 2
    assert realised_points(XI, [12, 15, 13, 14], 9, 8, ET, pts, mins) == 20 + 7 + 2


def test_bench_player_who_did_not_play_is_skipped():
    pts, mins = _flat()
    mins[10], pts[10] = 0, 0
    mins[13], pts[13] = 0, 0  # first outfield sub did not play
    pts[14], pts[15] = 6, 4
    assert realised_points(XI, BENCH, 9, 8, ET, pts, mins) == 20 + 6 + 2  # second sub comes on instead


def test_formation_minimums_count_non_playing_starters_until_replaced():
    """With all four defenders missing, the bench DEF comes on, a MID may take a second empty defender slot (three
    defenders remain in the formation) but the bench FWD may not (that would leave two)."""
    pts, mins = _flat(pts=1)
    for p in (2, 3, 4, 5):
        mins[p], pts[p] = 0, 0
    pts[13], pts[14], pts[15] = 5, 1, 9
    assert realised_points(XI, BENCH, 9, 8, ET, pts, mins) == 7 + 5 + 1 + 1  # XI 7 + DEF + MID + captain extra


def test_captain_vice_and_multipliers():
    pts, mins = _flat()
    pts[10], pts[6] = 10, 4  # captain (FWD) 10, vice (MID) 4, everyone else 2
    base = realised_points(XI, BENCH, 10, 6, ET, pts, mins)
    assert base == 32 + 10  # XI total 32, captain doubled
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins, captain_multiplier=3) == base + 10  # Triple Captain
    mins[10], pts[10] = 0, 0  # captain does not play -> bench DEF (2) comes on, vice takes the multiplier
    cap_out = realised_points(XI, BENCH, 10, 6, ET, pts, mins)
    assert cap_out == (32 - 10 + 2) + 4
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins, captain_multiplier=3) == cap_out + 4  # vice tripled too
    mins[6], pts[6] = 0, 0  # vice also absent -> nobody is multiplied
    both_out = realised_points(XI, BENCH, 10, 6, ET, pts, mins)
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins, captain_multiplier=3) == both_out


def test_bench_boost_counts_all_fifteen_without_substitutions():
    pts, mins = _flat()
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins, bench_boost=True) == 15 * 2 + 2
    mins[1], pts[1] = 0, 0
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins, bench_boost=True) == 14 * 2 + 2


def test_lineup_order_never_changes_realised_points():
    """The FPL slot order of the XI does not matter: fuzzed over 3,000 random weeks (the production result was 0 of 20,000)."""
    rng = random.Random(7)
    forms = [(3, 4, 3), (3, 5, 2), (4, 3, 3), (4, 4, 2), (4, 5, 1), (5, 2, 3), (5, 3, 2), (5, 4, 1)]
    for _ in range(3000):
        d, m, f = rng.choice(forms)
        et, xi, pid = {1: 1}, [1], 2
        for t, n in ((2, d), (3, m), (4, f)):
            for _ in range(n):
                et[pid] = t
                xi.append(pid)
                pid += 1
        need = [t for t, n in ((2, 5 - d), (3, 5 - m), (4, 3 - f)) for _ in range(n)]
        rng.shuffle(need)
        bench = [pid]
        et[pid] = 1
        pid += 1
        for t in need:
            bench.append(pid)
            et[pid] = t
            pid += 1
        squad = xi + bench
        mins = {p: 0 if rng.random() < 0.25 else 90 for p in squad}
        pts = {p: (rng.randint(0, 9) if mins[p] else 0) for p in squad}
        cap, vice = rng.sample(xi, 2)
        shuffled = xi[:]
        rng.shuffle(shuffled)
        canon = sorted(xi, key=lambda p: et[p])
        assert realised_points(canon, bench, cap, vice, et, pts, mins) == realised_points(shuffled, bench, cap, vice, et, pts, mins)


# --------------------------------------------------------------------------- solver-level FT / chips / hits
def _squad_state(world, bank=60, ft=3, chips_=None):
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
    picks = [Pick(element=e["id"], element_type=e["element_type"], purchase_price=e["now_cost"] - 1, selling_price=e["now_cost"],
                  now_cost=e["now_cost"], position=k + 1, multiplier=1, is_captain=k == 0, is_vice_captain=k == 1)
             for k, e in enumerate(chosen)]
    return SquadState(entry_id=1, team_name="T", manager_name="M", next_event=7, based_on_event=6, picks=picks, bank=bank,
                      bank_replayed=bank, squad_value_sell=0, free_transfers=ft, free_transfers_derived=True, overall_points=0,
                      overall_rank=1, event_points=0, event_rank=1, chips=chips_ or chips(), history=[])


@pytest.fixture(scope="module")
def proj(world):
    return project(world, horizon=4)


@pytest.mark.parametrize("chip", ["wc", "fh"])
def test_solver_keeps_banked_transfers_through_a_chip_week(world, proj, chip):
    st = _squad_state(world, ft=3)
    gw = proj.gws[1]
    ov = {"secs": 40, "gap": 0.0, "chip_limits": {c: int(c == chip) for c in ("wc", "fh", "bb", "tc")},
          "forced_chip_gws": {c: ([gw] if c == chip else []) for c in ("wc", "fh", "bb", "tc")}}
    plan = run_solver(proj, st, world.bootstrap, horizon=4, overrides=ov)
    pl = plan.plans
    assert pl[1].chip == chip.upper()
    assert pl[2].free_transfers == pl[1].free_transfers  # carried over unchanged: no +1, nothing consumed
    assert check_chips_and_hits(plan, st) == []
    assert check_plan(plan, st, world.bootstrap).ok


def test_solver_charges_exactly_one_hit_per_transfer_beyond_the_banked_count(world, proj):
    st = _squad_state(world, ft=1)
    plan = run_solver(proj, st, world.bootstrap, horizon=2, overrides={"secs": 40, "num_transfers": 3, "weekly_hit_limit": 5})
    assert len(plan.first.transfers_in) == 3
    assert plan.first.hits == 2
    assert check_chips_and_hits(plan, st) == []


def test_solver_never_places_two_chips_in_one_gameweek(world, proj):
    st = _squad_state(world)
    gw = proj.gws[1]
    ov = {"secs": 20, "chip_limits": {"wc": 1, "fh": 1, "bb": 0, "tc": 0},
          "forced_chip_gws": {"wc": [gw], "fh": [gw], "bb": [], "tc": []}}
    with pytest.raises(SolverError):
        run_solver(proj, st, world.bootstrap, horizon=4, overrides=ov)
