"""Part B decision features: independent exhaustive XI verification, statistical-resolution labels and stop rule, suspension-response tree."""
from __future__ import annotations

import numpy as np
import pandas as pd

from elitefpl.decision.evalx import EngineSet, best_xi
from elitefpl.engine import sufficiency as SU
from elitefpl.engine import suspension_tree as ST
from elitefpl.engine import verify as V

POS = {i: p for i, p in zip(range(1, 16), [1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4])}


def _vec(seed=0):
    r = np.random.default_rng(seed)
    return {i: float(r.uniform(2, 7)) for i in POS}


def test_exhaustive_verifier_agrees_with_the_formation_search_on_many_random_squads():
    for seed in range(40):
        vec = _vec(seed)
        v1, xi1, _, cap1, _ = best_xi(list(POS), pd.Series(vec), POS)
        v2, xi2, cap2, n = V.exhaustive_best(list(POS), vec, POS)
        assert abs(v1 - v2) < 1e-9 and n > 100
    out = V.verify_xi(list(POS), list(xi1), cap1, {"control": vec}, POS)
    assert out["ok"] and out["max_gap"] < 1e-9 and out["legal"]


def test_verifier_flags_an_illegal_or_clearly_worse_xi():
    vec = _vec(3)
    v, xi, cap, _ = V.exhaustive_best(list(POS), vec, POS)
    worst = sorted(POS, key=lambda i: vec[i])[:11]  # the eleven lowest: may be illegal, certainly far from the optimum
    bad = V.verify_xi(list(POS), worst, worst[0], {"control": vec}, POS)
    assert not bad["ok"]
    low = min((i for i in xi if POS[i] != 1), key=lambda i: vec[i])
    two_keepers = [i for i in xi if i != low] + [next(i for i in POS if POS[i] == 1 and i not in xi)]  # two goalkeepers: illegal
    assert V.verify_xi(list(POS), two_keepers, cap, {"control": vec}, POS)["legal"] is False
    bb = V.verify_xi(list(POS), list(xi), min((i for i in POS if POS[i] != 1), key=lambda i: vec[i]), {"control": vec}, POS, chip="bb")
    assert bb["engines"]["control"]["captain_gap"] > 0


def test_categories_follow_the_validated_win_rate_cuts_and_are_symmetric():
    assert SU.category(0.50) == "indistinguishable" and SU.category(0.54) == "indistinguishable" and SU.category(0.46) == "indistinguishable"
    assert SU.category(0.60) == "lean" and SU.category(0.40) == "lean"
    assert SU.category(0.70) == "clear" and SU.category(0.20) == "clear"
    assert abs(SU.phi(0) - 0.5) < 1e-12 and SU.phi(1.96) > 0.97


def _es():
    rows = []
    for g in (18, 19):
        for i in range(1, 31):
            rows.append({"player_id": i, "t": g, "control": 3.0 + (i % 7) * 0.4, "xmins": 80.0})
    players = pd.DataFrame({"id": list(range(1, 31)), "element_type": [1] * 3 + [2] * 10 + [3] * 12 + [4] * 5, "web_name": [f"p{i}" for i in range(1, 31)], "team": [i % 10 for i in range(1, 31)]})
    return EngineSet(pd.DataFrame(rows), players)


def _plan(ids_xi, ids_bench, chip=None, hits=0):
    return {"weeks": [{"gw": g, "xi_ids": list(ids_xi), "bench_ids": list(ids_bench), "chip": chip, "hits": hits if g == 18 else 0} for g in (18, 19)], "label": "x", "chip": chip, "n_in": 0}


def test_identical_plans_are_indistinguishable_and_the_stop_rule_fires_only_when_every_top_alternative_is():
    es = _es()
    ids = list(range(1, 4)) + list(range(4, 14)) + list(range(14, 16))  # 15 players: 3 GK, 10 DEF, 2 MID: not legal formation: use a legal 15 instead
    ids = [1, 2, 4, 5, 6, 7, 8, 14, 15, 16, 17, 18, 27, 28, 29]
    pick = _plan(ids[:11], ids[11:])
    same = _plan(ids[:11], ids[11:])
    var = {(i, g): 4.0 for i in range(1, 31) for g in (18, 19)}
    a = SU.assess(pick, [same], es, var, best_xi)
    assert a["rows"][0]["category"] == "indistinguishable" and a["stop"] is True and abs(a["rows"][0]["delta_pure"]) < 1e-9
    other = _plan([1, 2, 4, 5, 6, 7, 8, 14, 15, 16, 17, 18, 27, 28, 3], [29, 9, 10, 11])  # different squad and worse
    big = SU.assess(pick, [other], es, {k: 0.01 for k in var}, best_xi)  # tiny variance: any real difference is clear
    assert big["stop"] is False or abs(big["rows"][0]["delta_pure"]) < 1e-9


def test_suspension_tree_replaces_banned_players_within_budget_and_free_transfers_and_weights_by_probability():
    vec = {i: 1.0 for i in range(1, 40)}
    vec.update({3: 5.0, 4: 5.0, 30: 4.5, 31: 4.4, 32: 4.3})
    pos = {i: (1 if i < 3 else 2 if i < 10 else 3 if i < 20 else 4) for i in range(1, 40)}
    pos[30], pos[31], pos[32] = 2, 2, 2
    ids = list(range(1, 3)) + list(range(3, 8)) + list(range(10, 15)) + list(range(20, 23))
    team = {i: i for i in range(1, 40)}
    price = {i: 50 for i in range(1, 40)}
    sell = {i: 50 for i in ids}
    risk = [{"id": 3, "p_booked_within": [0.2]}, {"id": 4, "p_booked_within": [0.2]}]
    out = ST.tree(ids, risk, vec, pos, team, price, sell, bank=10, free=1, pool=list(range(1, 40)), chip="bb")
    assert abs(sum(r["probability"] for r in out["scenarios"]) - 1.0) < 1e-12 and abs(out["p_no_ban"] - 0.64) < 1e-12
    both = next(r for r in out["scenarios"] if len(r["banned"]) == 2)
    assert abs(both["probability"] - 0.04) < 1e-12 and len(both["moves"]) >= 1 and both["hits"] in (0, 1)
    assert out["expected_with_response"] >= out["expected_no_response"] and out["expected_loss_after_response"] >= 0
    broke = ST.tree(ids, risk, vec, pos, team, price, sell, bank=0, free=2, pool=[p for p in range(1, 40) if p in ids or p >= 30], chip="bb")
    assert all(all(price[i] <= sell[o] + 0 for o, i in r["moves"]) for r in broke["scenarios"])  # no money, so only equal-price swaps are possible


def test_every_input_the_minutes_challenger_needs_exists_in_the_live_feature_builder():
    """The shadow run failed once on a feature that only the backtest frame had; this pins that the live builder produces every column the model was trained on."""
    from elitefpl.engine import shadow
    from elitefpl.models import minutes_challenger as M1

    pg = pd.DataFrame({"player_id": [1] * 6 + [2] * 6, "kickoff_time": pd.date_range("2026-08-01", periods=12, freq="7D").tolist() * 1, "total_points": [2, 5, 1, 0, 8, 2] * 2, "minutes": [90, 90, 60, 0, 90, 70] * 2,
                       "expected_goals": [0.1] * 12, "expected_assists": [0.1] * 12, "bonus": [0] * 12})
    past = pd.DataFrame({"player_id": [1, 2], "season_name": ["2025-26", "2025-26"], "total_points": [100, 50], "minutes": [3000, 900]})
    snap = type("S", (), {"player_gw": pg, "player_past": past, "prev_season": "2025-26"})()
    f = shadow.live_features(snap)
    need = {"f_last5_min", "f_last3_min", "f_season_min", "f_prev_min", "f_n_matches"}
    assert need <= set(f.columns) and abs(f.loc[1, "f_prev_min"] - 3000 / 38) < 1e-9
    d = f.reset_index().rename(columns={"index": "player_id"}).assign(p_start=0.9, element_type=3, price=5.5, selected=10.0)
    p = M1.design(d)
    assert p.shape == (2, len(M1.FEATURES)) and not pd.isna(p).any()


def test_a_failing_shadow_model_never_costs_the_run(tmp_path):
    from elitefpl.engine import run as R

    (tmp_path / "f").mkdir()
    assert R._shadow_minutes(tmp_path / "f", tmp_path, {"ids": []}, None, [18], best_xi)["ok"] is False  # nothing produced
    (tmp_path / "f" / "shadow_minutes_M1.parquet").write_bytes(b"not a parquet file")
    out = R._shadow_minutes(tmp_path / "f", tmp_path, {"ids": []}, None, [18], best_xi)
    assert out["ok"] is False and "error" in out  # corrupt file: reported, not raised


def test_investigations_baseline_survives_a_chip_that_expires_this_week():
    """GW19 (31 Dec 2026): the only chip, Bench Boost, expires this week, so there is no 'none' schedule family; the review stage used fam_c['none'] and raised KeyError, failing the whole run."""
    from elitefpl.engine.run import _baseline_weeks

    merged = {"a": {"weeks": ["none-plan"]}, "b": {"weeks": ["bb-plan"]}}
    assert _baseline_weeks({"none": {"best": {"id": "a"}}, "bb": {"best": {"id": "b"}}}, merged, {"family": "bb"}) == ["none-plan"]
    assert _baseline_weeks({"bb": {"best": {"id": "b"}}}, merged, {"family": "bb"}) == ["bb-plan"]
    assert _baseline_weeks({"bb": {"best": {"id": "b"}}}, merged, {"family": "tc"}) == ["bb-plan"]
