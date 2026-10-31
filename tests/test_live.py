"""Live checks against the real FPL API (run with: pytest -m live). Never authenticates."""

from __future__ import annotations

import pytest

from elitefpl import config

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def snap():
    from elitefpl.data.ingest import fetch_snapshot

    return fetch_snapshot()


def test_live_data_validation(snap):
    b = snap.bootstrap
    assert len(b["teams"]) == 20
    assert len(b["events"]) == 38
    assert {t["id"] for t in b["element_types"]} == {1, 2, 3, 4}
    p = snap.players
    assert p["id"].is_unique
    assert p["now_cost"].between(35, 160).all()
    assert p["element_type"].isin([1, 2, 3, 4]).all()
    fx = snap.fixtures
    assert len(fx) == 380
    assert (fx["team_h"] != fx["team_a"]).all()
    played = snap.player_gw
    assert played["minutes"].between(0, 90 * 2).all()
    # every finished fixture has scores
    fin = fx[fx["finished"] == True]  # noqa: E712
    assert fin[["team_h_score", "team_a_score"]].notna().all().all()
    assert snap.scoring["defensive_contribution"]["DEF"] == 2


def test_live_end_to_end_my_team(snap):
    from elitefpl.data.myteam import load_squad_state
    from elitefpl.models.learned import apply_ensemble
    from elitefpl.models.xp import project
    from elitefpl.optimise.solver_adapter import run_solver
    from elitefpl.optimise.validate import check_plan

    st = load_squad_state(config.MANAGER_ID, bootstrap=snap.bootstrap)
    assert len(st.picks) == 15
    assert st.bank == st.bank_replayed
    pr = apply_ensemble(project(snap, horizon=3), snap)
    assert pr.players[f"{pr.gws[0]}_Pts"].notna().all()
    plan = run_solver(pr, st, snap.bootstrap, horizon=3, overrides={"secs": 60, "gap": 0.005})
    v = check_plan(plan, st, snap.bootstrap)
    assert v.ok, v.errors
