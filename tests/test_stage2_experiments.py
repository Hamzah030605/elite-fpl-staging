"""Stage 2 experiment code: leakage guards, calibrated distributions, copula, lineup enumeration, holdout discipline."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from elitefpl.experiments import common as C
from elitefpl.experiments import mc_calibration as MC
from elitefpl.experiments import metrics as M
from elitefpl.experiments import minutes as MN
from elitefpl.experiments import xi_opt as X


# ------------------------------------------------------------------------------------------------ calibrated marginals
def test_tilt_matches_the_requested_mean_and_keeps_a_valid_distribution():
    rng = np.random.default_rng(0)
    base = rng.dirichlet(np.ones(len(MC.SUPPORT)) * 0.4, size=50)
    target = rng.uniform(0.5, 9.0, 50)
    out = MC.tilt(base, target)
    assert np.allclose(out.sum(axis=1), 1.0)
    assert np.allclose(out @ MC.SUPPORT, target, atol=2e-3)
    assert (out >= 0).all()


def _synthetic_training(n=6000, seed=0):
    rng = np.random.default_rng(seed)
    et = rng.integers(2, 5, n)
    mu = rng.uniform(1.0, 7.0, n)
    p_abs = rng.uniform(0.02, 0.4, n)
    played = rng.random(n) > p_abs
    y = np.where(played, rng.poisson(mu / (1 - p_abs)), 0)
    return pd.DataFrame({"element_type": et, "ensemble": mu, "p_abs": p_abs, "actual": y, "actual_minutes": np.where(played, 90, 0), "nfix": 1, "lead": 0,
                         "season": "s", "k": rng.integers(3, 30, n), "team": rng.integers(1, 6, n), "opp": rng.integers(1, 6, n)})


def test_marginals_put_exactly_the_absence_mass_at_zero_and_align_the_mean():
    tr = _synthetic_training()
    m = MC.Marginals(mode="ens").fit(tr, "ensemble", "p_abs")
    te = tr.head(400)
    pmf = m.pmf(te["element_type"].to_numpy(), te["ensemble"].to_numpy(), te["p_abs"].to_numpy())
    assert np.allclose(pmf.sum(axis=1), 1.0)
    played = pmf.copy()
    played[:, -MC.LO] -= te["p_abs"].to_numpy()
    assert (played >= -1e-12).all()  # the zero bin holds at least the absence mass
    assert np.allclose(pmf @ MC.SUPPORT, te["ensemble"].to_numpy(), atol=0.05)  # mean aligned with the forecast


def test_randomised_pit_of_the_true_model_is_uniform_for_discrete_outcomes():
    rng = np.random.default_rng(1)
    n = 6000
    lam = rng.uniform(0.5, 6, n)
    pmf = np.zeros((n, len(MC.SUPPORT)))
    for j, s in enumerate(MC.SUPPORT):
        pmf[:, j] = stats.poisson.pmf(s, lam) if s >= 0 else 0.0
    pmf /= pmf.sum(axis=1, keepdims=True)
    y = rng.poisson(lam)
    u, _, _ = MC.randomised_pit(pmf, y, rng)
    assert stats.kstest(u, "uniform").pvalue > 0.01
    # the non-randomised PIT of a discrete variable is NOT uniform: the randomisation is what makes the diagnostic valid
    _, lo, hi = MC.randomised_pit(pmf, y, rng)
    assert stats.kstest((lo + hi) / 2, "uniform").pvalue < 0.01


def test_copula_reproduces_requested_teammate_correlation_and_marginals():
    rng = np.random.default_rng(2)
    pool = pd.DataFrame({"element_type": [3, 3, 4, 2], "team": [1, 1, 1, 2], "opp": [2, 2, 2, 1]})
    pmf = np.zeros((4, len(MC.SUPPORT)))
    for i, lam in enumerate([3.0, 4.0, 5.0, 2.0]):
        v = stats.poisson.pmf(np.clip(MC.SUPPORT, 0, None), lam) * (MC.SUPPORT >= 0)
        pmf[i] = v / v.sum()
    rho = {(rel, pt): 0.0 for rel in ("same", "opp") for pt in MC.PAIR_TYPES} | {("same", ("M", "M")): 0.5}
    sims = MC.draw_joint(pool, pmf, np.zeros(4), rho, n=30000, seed=0)
    assert abs(np.corrcoef(sims[:, 0], sims[:, 1])[0, 1] - 0.5) < 0.06
    assert abs(np.corrcoef(sims[:, 0], sims[:, 3])[0, 1]) < 0.05
    assert np.allclose(sims.mean(axis=0), [3, 4, 5, 2], atol=0.08)
    ind = MC.draw_joint(pool, pmf, np.zeros(4), None, n=30000, seed=0)
    assert abs(np.corrcoef(ind[:, 0], ind[:, 1])[0, 1]) < 0.03
    y, played = MC.draw_joint(pool, pmf, np.full(4, 0.3), None, n=20000, seed=0, return_played=True)
    assert abs((~played).mean() - 0.3) < 0.01 and (y[~played] == 0).all()
    assert rng is not None


# ------------------------------------------------------------------------------------------------ point-in-time guards
def _matches(n_players=30, n_events=12, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_players):
        for e in range(1, n_events + 1):
            m = int(rng.choice([0, 20, 70, 90], p=[0.2, 0.1, 0.2, 0.5]))
            rows.append({"player_id": p, "event": e, "kickoff_time": pd.Timestamp("2026-08-01", tz="UTC") + pd.Timedelta(days=7 * e), "minutes": m,
                         "starts": int(m >= 60), "yellow_cards": int(rng.random() < 0.1), "red_cards": int(rng.random() < 0.02)})
    return pd.DataFrame(rows)


def test_minutes_history_features_for_gameweek_k_do_not_depend_on_gameweek_k_or_later():
    g = _matches()
    base = MN.history_from_matches(g)
    k = 7
    scrambled = g.copy()
    later = scrambled["event"] >= k
    rng = np.random.default_rng(5)
    for c in ("minutes", "starts", "yellow_cards", "red_cards"):
        scrambled.loc[later, c] = rng.permutation(scrambled.loc[later, c].to_numpy())
    alt = MN.history_from_matches(scrambled)
    a = base[base["k"] == k].set_index("player_id").sort_index()
    b = alt[alt["k"] == k].set_index("player_id").sort_index()
    pd.testing.assert_frame_equal(a, b)


def test_class_probabilities_are_proper_and_classes_are_ordered():
    assert MN.class_of([0, 1, 59, 60, 90]).tolist() == [0, 1, 1, 2, 2]
    df = pd.DataFrame({"c_p60": [0.8, 0.2, 0.0], "c_pts_app": [1.9, 1.0, 0.0]})
    p = MN.structural_class_probs(df)
    assert np.allclose(p.sum(axis=1), 1.0) and (p > 0).all()
    assert p[0, 2] > 0.7 and p[2, 0] > 0.9


def _frame(seed=0):
    rng = np.random.default_rng(seed)
    n = 9000
    k = rng.integers(3, 30, n)
    df = pd.DataFrame({"season": "2024-25", "k": k, "t": k, "player_id": np.arange(n), "x": rng.normal(size=n)})
    df["actual"] = 2 * df["x"] + rng.normal(size=n)
    return df


def test_walk_forward_predictions_ignore_targets_at_or_after_the_block_cutoff():
    df = C.add_time(_frame())

    def fp(tr, te):
        return np.full(len(te), tr["actual"].mean())

    base = C.walk_forward(df, fp, min_train=500)
    scrambled = df.copy()
    cut = 17
    late = scrambled["t"] >= cut
    scrambled.loc[late, "actual"] = np.random.default_rng(1).permutation(scrambled.loc[late, "actual"].to_numpy())
    alt = C.walk_forward(scrambled, fp, min_train=500)
    early_blocks = df["k"] < cut  # blocks whose first forecast gameweek precedes the scrambled targets
    first_k_of_block = (df["k"] - 3) // 5 * 5 + 3
    ok = early_blocks & (first_k_of_block <= cut) & base.notna()
    assert ok.sum() > 100
    assert np.allclose(base[ok & (first_k_of_block < cut)], alt[ok & (first_k_of_block < cut)])


def test_holdout_registry_refuses_a_second_read_of_the_same_configuration(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "REGISTRY", tmp_path / "reg.json")
    C.register_holdout_use("exp", "model", {"a": 1})
    with pytest.raises(PermissionError):
        C.register_holdout_use("exp", "model", {"a": 1})
    C.register_holdout_use("exp", "model", {"a": 2})  # a new configuration is a new finalist
    e = C.register_holdout_use("exp", "model", {"a": 1}, allow_repeat=True)
    assert e["repeat"] is True


def test_split_masks_partition_the_frame():
    df = pd.DataFrame({"season": ["2025-26", "2025-26", "2026-27", "2024-25"], "k": [19, 20, 3, 38]})
    assert C.holdout_mask(df).tolist() == [False, True, True, False]
    assert (C.holdout_mask(df) ^ C.dev_mask(df)).all()


# ------------------------------------------------------------------------------------------------ lineup choice
def test_choose_xi_equals_the_best_of_all_550_enumerated_elevens():
    et = np.array([1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4])
    xis = X.enumerate_xis(et)
    rng = np.random.default_rng(3)
    for _ in range(25):
        sc = rng.uniform(0, 9, 15)
        xi, bench, cap, vice = M.choose_xi(sc, et)
        best = max(sc[list(c)].sum() + sc[list(c)].max() for c in xis)
        assert abs(sc[xi].sum() + sc[xi].max() - best) < 1e-9
        assert set(bench) | set(xi) == set(range(15)) and et[bench[0]] == 1 and cap != vice


def test_accuracy_of_a_model_against_itself_has_zero_difference():
    rng = np.random.default_rng(0)
    n = 4000
    df = pd.DataFrame({"season": "s", "k": rng.integers(3, 30, n), "t": 0, "lead": 0, "player_id": np.arange(n), "actual": rng.poisson(2, n).astype(float)})
    df["t"] = df["k"]
    df["ensemble"] = df["actual"] + rng.normal(0, 1, n)
    df["twin"] = df["ensemble"]
    tab = M.accuracy(df, ["ensemble", "twin"], control="ensemble")
    assert tab.loc[tab["model"] == "twin", "rmse_minus_control"].iloc[0] == 0.0


# ------------------------------------------------------------------------------------------------ live candidate rows
def test_live_features_equal_the_historical_features_for_the_same_snapshot():
    from elitefpl import config
    from elitefpl.backtest.engine import rolling_features
    from elitefpl.backtest.history import SeasonData
    from elitefpl.forward.candidates import live_features

    if not (config.RAW_DIR / "vaastav" / "2024-25" / "merged_gw.csv").exists():
        pytest.skip("historical archive not present")
    sd = SeasonData("2024-25")
    snap = sd.snapshot(20)
    got = live_features(snap, 20).sort_index()
    want = rolling_features(sd, 20).sort_index()
    pd.testing.assert_frame_equal(got, want, check_dtype=False)


def test_live_rows_carry_every_model_input(world):
    from elitefpl.experiments import models as MD
    from elitefpl.forward.candidates import build_live_rows
    from elitefpl.models.xp import project

    proj = project(world, horizon=3)
    k = int(world.next_event["id"])
    rows = build_live_rows(world, proj, k, horizon=3)
    hist = {"2026-27": MN.history_from_matches(world.player_gw[["player_id", "event", "kickoff_time", "minutes", "starts", "yellow_cards", "red_cards"]])}
    rows = MN.add_history(rows, hist)
    needed = set(MD.F0 + MD.FX + MD.BASE + MD.SUSP + ["structural", "nfix"])
    assert needed <= set(rows.columns), sorted(needed - set(rows.columns))
    assert rows["actual"].isna().all() and (rows["k"] == k).all() and rows["lead"].min() == 0


def test_candidate_model_definitions_match_the_research_scripts():
    import importlib.util
    from pathlib import Path

    from elitefpl.experiments import models as MD

    root = Path(__file__).resolve().parents[1] / "scripts" / "v2"
    for fname, attrs in (("exp_a_fixture_ridge.py", {"F0": "F0", "FX": "FX"}), ("exp_d_minutes.py", {"BASE": "BASE", "SUSP": "SUSP", "LGB": "LGB"})):
        spec = importlib.util.spec_from_file_location(fname[:-3], root / fname)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for theirs, ours in attrs.items():
            assert getattr(mod, theirs) == getattr(MD, ours), (fname, theirs)
    assert MD.A1_ALPHA == 100.0 and MD.D4_ALPHA == 100.0  # the alphas chosen on development data


def test_candidate_scoring_compares_models_on_realised_points(tmp_path, monkeypatch):
    from elitefpl.forward import candidates as CD

    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path))
    rng = np.random.default_rng(0)
    n = 120
    team = np.repeat(np.arange(1, 9), 15)
    et = np.tile([1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 1], 8)
    truth = rng.poisson(3, n)
    df = pd.DataFrame({"player_id": np.arange(1, n + 1), "t": 13, "lead": 0, "nfix": 1, "element_type": et, "team": team, "opp": (team % 8) + 1, "price": 5.0, "selected": rng.uniform(1, 40, n)})
    for m in CD.MODELS:
        df[m] = truth + rng.normal(0, 1, n)
    root = CD.candidates_root() / "GW13" / "20261201T120000Z"
    root.mkdir(parents=True)
    df.to_parquet(root / "forecasts.parquet")

    class FakeClient:
        def bootstrap(self, force=False):
            return {"events": [{"id": 13, "finished": True, "data_checked": True}]}

        def event_live(self, event):
            return {"elements": [{"id": int(i), "stats": {"total_points": int(p), "minutes": 90}} for i, p in zip(df["player_id"], truth, strict=True)]}

    res = CD.score_candidates(13, FakeClient())
    assert res["final"] and {a["model"] for a in res["accuracy"]} == set(CD.MODELS)
    assert all(a["rmse"] < 1.5 for a in res["accuracy"])  # forecasts are the truth plus unit noise
    assert set(res["captain_points"]) == set(CD.MODELS) and set(res["template_squad_points"]) == set(CD.MODELS)
    assert CD.cumulative_candidates()["gameweeks"] == 1


# ------------------------------------------------------------------------------------------------ Stage 3 pieces
def test_event_simulation_is_coherent_goals_never_exceed_team_goals_and_clean_sheets_follow_the_opponent():
    from elitefpl.models import simulate_events as SE

    rng = np.random.default_rng(0)
    n = 4000
    rows = []
    for t, opp, lam_for, lam_against in ((1, 2, 1.6, 1.1), (2, 1, 1.1, 1.6)):
        for i in range(12):
            et = 1 if i == 0 else (2 if i < 5 else (3 if i < 9 else 4))
            rows.append({"player_id": t * 100 + i, "element_type": et, "team": t, "opp": opp, "lam_for": lam_for, "lam_against": lam_against, "avail": 1.0, "p_start_fx": 0.9 if i < 11 else 0.1,
                         "q_sub": 0.3, "s60": 0.9, "m_start": 85.0, "m_sub": 20.0, "xg90": 0.05 * (et - 1) ** 1.3, "xa90": 0.04 * (et - 1), "saves90": 0.0, "def_mult": 1.0, "dc90": 5.0,
                         "pts_bonus": 0.0, "p_app": 0.9, "yc90": 0.0})
    fx = pd.DataFrame(rows)
    scoring = {"long_play": 2, "short_play": 1, "goals_scored": {"GKP": 10, "DEF": 6, "MID": 5, "FWD": 4}, "assists": 3, "clean_sheets": {"GKP": 4, "DEF": 4, "MID": 1, "FWD": 0},
               "goals_conceded": {"GKP": -1, "DEF": -1, "MID": 0, "FWD": 0}, "saves": 1, "defensive_contribution": {"DEF": 2, "MID": 2, "FWD": 2, "GKP": 0}, "yellow_cards": -1}
    res = SE.simulate_fixture(fx, scoring, n, rng)
    goals_team1 = sum(res[p][2] for p in res if p // 100 == 1)
    assert np.allclose(goals_team1.mean(), 1.6, atol=0.1)  # players' goals add up to the team's Poisson goals
    # a clean sheet for team 1's goalkeeper requires team 2 to have scored nothing, hence team 2's players have no goals in those simulations
    gk1_cs = (res[100][0] >= 6)  # with no saves, cards or base bonus, 6+ points (2 + 4) occur only with a clean sheet
    goals_team2 = sum(res[p][2] for p in res if p // 100 == 2)
    assert (goals_team2[gk1_cs & (res[100][1] >= 60)] == 0).all()
    # assists never exceed goals and the scorer is not his own assister: team assists <= team goals
    assists_team1 = sum(res[p][3] for p in res if p // 100 == 1)
    assert (assists_team1 <= goals_team1).all()
    # team-mates are positively dependent through the team's goals
    a, b = res[104][2] + res[105][2], res[106][2] + res[107][2]
    assert np.corrcoef(goals_team1 - a - b, a)[0, 1] < 0.0  # given the team total, one player's goals take away from the others (coherence)


def test_terminal_value_and_topk_pool_options_are_wired_into_the_solver(world):
    from elitefpl.data.myteam import ChipStatus, Pick, SquadState
    from elitefpl.models.xp import project
    from elitefpl.optimise.solver_adapter import _player_pool, run_solver

    proj = project(world, horizon=3)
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
    picks = [Pick(element=e["id"], element_type=e["element_type"], purchase_price=e["now_cost"], selling_price=e["now_cost"], now_cost=e["now_cost"], position=k + 1, multiplier=1, is_captain=k == 0, is_vice_captain=k == 1) for k, e in enumerate(chosen)]
    state = SquadState(entry_id=1, team_name="T", manager_name="M", next_event=7, based_on_event=6, picks=picks, bank=5, bank_replayed=5, squad_value_sell=0, free_transfers=1,
                       free_transfers_derived=True, overall_points=0, overall_rank=1, event_points=0, event_rank=1, chips=[ChipStatus("wildcard", "Wildcard", 1, 2, 19, None, True)], history=[])
    pool = _player_pool(proj, state, proj.gws[:2], {"topk_per_position": 3})
    assert len(pool) < len(proj.players) and set(state.element_ids) <= set(pool.index)
    # a large terminal value on one player pulls him into the final squad
    base = run_solver(proj, state, world.bootstrap, horizon=2, overrides={"secs": 20, "gap": 0.01})
    target = next(p for p in proj.players.index if p not in base.plans[-1].lineup + base.plans[-1].bench and proj.players.at[p, "price"] <= 6.0)
    pulled = run_solver(proj, state, world.bootstrap, horizon=2, overrides={"secs": 20, "gap": 0.01, "terminal_value": {int(target): 50.0}})
    assert target in pulled.plans[-1].lineup + pulled.plans[-1].bench


def test_decision_confidence_separates_clear_choices_from_statistical_ties():
    from elitefpl.optimise import confidence as CF

    tr = _synthetic_training(n=8000, seed=3)
    cm = CF.fit(tr, n_boot=4)
    pool = pd.DataFrame({"player_id": [1, 2, 3, 4], "element_type": [3, 3, 4, 2], "team": [1, 2, 3, 4], "opp": [5, 6, 7, 8], "name": list("abcd")})
    clear = CF.captain_confidence(cm, pool, np.array([7.5, 3.0, 2.5, 2.0]), np.full(4, 0.05), n=6000)
    tie = CF.captain_confidence(cm, pool, np.array([4.0, 4.0, 3.0, 2.0]), np.full(4, 0.05), n=6000)
    assert clear["p_better"] > tie["p_better"] > 0.4 and clear["expected_advantage"] > 3 * abs(tie["expected_advantage"])
    assert clear["classification"] == "material" and tie["classification"] == "statistical tie"
    assert 0 <= clear["expected_regret"] and clear["pick"] == "a" and tie["outcome_sd"] > 0


def test_explain_change_names_the_inputs_that_moved():
    from elitefpl.optimise import confidence as CF

    gw = {"transfers_in": [9], "transfers_out": [3], "transfers_in_names": ["B"], "transfers_out_names": ["R"], "captain": 1, "captain_name": "H", "lineup": [1, 2, 3], "bench": [4]}
    prev = {"plans": {"recommended": {"gw_plans": [gw]}}, "squad_state": {"free_transfers": 1, "picks": [{"element": 1}]}, "model": "m"}
    cur = {"plans": {"recommended": {"gw_plans": [{**gw, "transfers_in": [10], "transfers_in_names": ["C"], "captain": 2, "captain_name": "P"}]}}, "squad_state": {"free_transfers": 2, "picks": [{"element": 1}]}, "model": "m"}
    a = pd.DataFrame({"id": [1, 2, 3, 4, 9, 10], "web_name": list("abcdef"), "status": "a", "news": "", "now_cost": 50})
    b = a.copy()
    b.loc[b["id"] == 9, ["status", "news"]] = ["d", "knock"]
    text = " | ".join(CF.explain_change(prev, cur, a, b))
    assert "free transfers 1 -> 2" in text and "availability a -> d" in text and "captain H -> P" in text and "became" in text


def test_terminal_values_use_only_weeks_after_the_horizon_and_scale_with_lambda():
    from elitefpl.experiments import policy_sim as PS

    fc = pd.DataFrame({"k": 5, "t": [5, 6, 7, 8, 9] * 2, "player_id": [1] * 5 + [2] * 5, "ensemble": [9, 9, 2, 3, 4, 1, 1, 1, 1, 1]})
    tv = PS.terminal_values(fc, 5, 3, "ensemble", 1.0, 2)  # weeks 8 and 9 only
    assert tv == {1: 0.75 * 7.0, 2: 0.75 * 2.0}
    assert PS.terminal_values(fc, 5, 3, "ensemble", 0.5, 2)[1] == 0.5 * 0.75 * 7.0
    assert PS.terminal_values(fc, 5, 3, "ensemble", 0.0, 2) == {} and PS.terminal_values(fc, 5, 3, "ensemble", 1.0, 0) == {}


def test_churn_counts_players_sold_within_the_window_only():
    from elitefpl.experiments import policy_sim as PS

    df = pd.DataFrame({"gw": [3, 4, 5, 9], "ins": [[10], [11], [], [12]], "outs": [[], [10], [11], []]})
    assert PS.churn(df, window=3) == 2 / 3  # 10 sold one week later, 11 one week later, 12 never
    assert PS.churn(pd.DataFrame({"gw": [3], "ins": [[]], "outs": [[]]})) == 0.0
