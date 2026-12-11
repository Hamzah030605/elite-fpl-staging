"""Shared fixtures: a small synthetic FPL world (offline, deterministic)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from elitefpl.data.ingest import Snapshot

SCORING = {
    "long_play": 2, "short_play": 1, "goals_conceded": {"DEF": -1, "FWD": 0, "GKP": -1, "MID": 0}, "saves": 1,
    "goals_scored": {"DEF": 6, "FWD": 4, "GKP": 10, "MID": 5}, "assists": 3,
    "clean_sheets": {"DEF": 4, "FWD": 0, "GKP": 4, "MID": 1}, "penalties_saved": 5, "penalties_missed": -2,
    "yellow_cards": -1, "red_cards": -3, "own_goals": -2, "bonus": 1,
    "defensive_contribution": {"DEF": 2, "FWD": 2, "GKP": 0, "MID": 2},
}
RULES = {"squad_squadsize": 15, "squad_squadplay": 11, "squad_team_limit": 3, "squad_total_spend": 1000,
         "transfers_sell_on_fee": 0.5, "max_extra_free_transfers": 4}
ELEMENT_TYPES = [
    {"id": 1, "singular_name_short": "GKP", "squad_select": 2, "squad_min_play": 1, "squad_max_play": 1},
    {"id": 2, "singular_name_short": "DEF", "squad_select": 5, "squad_min_play": 3, "squad_max_play": 5},
    {"id": 3, "singular_name_short": "MID", "squad_select": 5, "squad_min_play": 2, "squad_max_play": 5},
    {"id": 4, "singular_name_short": "FWD", "squad_select": 3, "squad_min_play": 1, "squad_max_play": 3},
]


def pytest_sessionstart(session):
    """Belt and braces: a live location inherited through the environment is removed before any test runs and the session says so (the code-level guard in elitefpl/safety.py is the fail-closed part)."""
    import os
    from pathlib import Path

    from elitefpl import safety

    for var in ("ELITEFPL_LEDGER_DIR", "ELITEFPL_SHADOW_WORK"):
        v = os.environ.get(var)
        if v and safety.is_live(Path(v)):
            print(f"\n[elitefpl tests] {var}={v} points at LIVE state: ignoring it for this session")
        os.environ.pop(var, None)


@pytest.fixture(autouse=True)
def _isolate_state_dirs(monkeypatch):
    """Tests must never touch the owner's real ledger or shadow work area, even if ELITEFPL_LEDGER_DIR / ELITEFPL_SHADOW_WORK are exported in the shell that runs them (that once wrote synthetic archives into the
    live ledger). The variables are removed for the duration of every test; a test that needs its own location sets it afterwards with monkeypatch.setenv (or patches config), which wins."""
    monkeypatch.delenv("ELITEFPL_LEDGER_DIR", raising=False)
    monkeypatch.delenv("ELITEFPL_SHADOW_WORK", raising=False)


def make_world(n_teams: int = 8, players_per_team: int = 10, n_played: int = 6, n_future: int = 6, seed: int = 0):
    rng = np.random.default_rng(seed)
    teams = [{"id": t, "name": f"Team{t}", "short_name": f"T{t:02d}", "code": 100 + t} for t in range(1, n_teams + 1)]
    pos_cycle = [1, 2, 2, 2, 3, 3, 3, 4, 4, 1]
    elements, pid = [], 1
    for t in teams:
        for k in range(players_per_team):
            et = pos_cycle[k % len(pos_cycle)]
            price = {1: 45, 2: 50, 3: 65, 4: 75}[et] + int(rng.integers(-5, 25))
            elements.append({
                "id": pid, "web_name": f"P{pid}", "first_name": "F", "second_name": f"S{pid}", "element_type": et,
                "team": t["id"], "team_code": t["code"], "now_cost": price, "cost_change_start": 0, "status": "a",
                "chance_of_playing_next_round": None, "news": "", "can_select": True, "selected_by_percent": "5.0",
                "expected_goals": "0", "expected_assists": "0", "expected_goal_involvements": "0",
                "expected_goals_conceded": "0", "influence": "0", "creativity": "0", "threat": "0", "ict_index": "0",
                "form": "0", "points_per_game": "0", "ep_next": "0", "ep_this": "0", "value_form": "0",
                "value_season": "0",
            })
            pid += 1
    start = datetime(2026, 8, 21, 17, 30, tzinfo=UTC)
    n_events = n_played + n_future
    events = [{"id": e, "name": f"Gameweek {e}", "deadline_time": (start + timedelta(days=7 * (e - 1))).isoformat(),
               "is_current": e == n_played, "is_next": e == n_played + 1, "finished": e <= n_played,
               "data_checked": e <= n_played} for e in range(1, n_events + 1)]
    fixtures, fid = [], 1
    ids = [t["id"] for t in teams]
    for e in range(1, n_events + 1):
        order = list(rng.permutation(ids))
        for i in range(0, len(order), 2):
            h, a = int(order[i]), int(order[i + 1])
            ko = start + timedelta(days=7 * (e - 1), hours=20)
            done = e <= n_played
            fixtures.append({"id": fid, "code": fid, "event": e, "finished": done, "started": done, "kickoff_time": ko,
                             "team_h": h, "team_a": a, "team_h_score": int(rng.poisson(1.5)) if done else None,
                             "team_a_score": int(rng.poisson(1.2)) if done else None, "team_h_difficulty": 3,
                             "team_a_difficulty": 3, "provisional_start_time": False})
            fid += 1
    fx = pd.DataFrame(fixtures)
    rows = []
    el = pd.DataFrame(elements)
    for f in fixtures:
        if not f["finished"]:
            continue
        for side, team in (("h", f["team_h"]), ("a", f["team_a"])):
            for e in el[el["team"] == team].itertuples():
                starts = int(rng.random() < 0.8)
                mins = 90 if starts else int(rng.random() < 0.3) * 20
                rows.append({
                    "element": e.id, "fixture": f["id"], "opponent_team": f["team_a"] if side == "h" else f["team_h"],
                    "total_points": int(rng.integers(0, 9)) if mins else 0, "was_home": side == "h",
                    "kickoff_time": f["kickoff_time"], "team_h_score": f["team_h_score"], "team_a_score": f["team_a_score"],
                    "round": f["event"], "minutes": mins, "goals_scored": int(rng.random() < 0.08 * (e.element_type >= 3)),
                    "assists": int(rng.random() < 0.06), "clean_sheets": int(rng.random() < 0.3) if mins >= 60 else 0,
                    "goals_conceded": int(rng.poisson(1.2)) if mins else 0, "own_goals": 0, "penalties_saved": 0,
                    "penalties_missed": 0, "yellow_cards": int(rng.random() < 0.1), "red_cards": 0,
                    "saves": int(rng.poisson(3)) if e.element_type == 1 and mins else 0, "bonus": int(rng.integers(0, 2)),
                    "bps": int(rng.integers(0, 30)), "influence": 0, "creativity": 0, "threat": 0, "ict_index": 0,
                    "clearances_blocks_interceptions": int(rng.poisson(4)), "recoveries": int(rng.poisson(4)),
                    "tackles": int(rng.poisson(2)), "defensive_contribution": int(rng.poisson(7)) if mins else 0,
                    "starts": starts, "expected_goals": float(rng.gamma(1.0, 0.12)) * (e.element_type >= 3) if mins else 0.0,
                    "expected_assists": float(rng.gamma(1.0, 0.08)) if mins else 0.0, "expected_goal_involvements": 0.0,
                    "expected_goals_conceded": 1.2 if mins else 0.0, "value": e.now_cost, "selected": 1000,
                    "transfers_in": 0, "transfers_out": 0,
                })
    pg = pd.DataFrame(rows).rename(columns={"element": "player_id", "round": "event"})
    pg["kickoff_time"] = pd.to_datetime(pg["kickoff_time"], utc=True)
    players = el.copy()
    players["pos"] = players["element_type"].map({1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"})
    players["team_short"] = players["team"].map({t["id"]: t["short_name"] for t in teams})
    players["team_name"] = players["team"].map({t["id"]: t["name"] for t in teams})
    players["price"] = players["now_cost"] / 10
    players["selected_by_percent"] = 5.0
    ev = pd.DataFrame(events)
    ev["deadline_time"] = pd.to_datetime(ev["deadline_time"], utc=True)
    bootstrap = {"elements": elements, "teams": teams, "events": events, "element_types": ELEMENT_TYPES,
                 "game_config": {"scoring": SCORING, "rules": RULES},
                 "chips": [{"id": 1, "name": "wildcard", "start_event": 2, "stop_event": 19},
                           {"id": 4, "name": "bboost", "start_event": 1, "stop_event": 19}]}
    return Snapshot(fetched_at=datetime.now(UTC), bootstrap=bootstrap, players=players, teams=pd.DataFrame(teams),
                    events=ev, fixtures=fx, player_gw=pg, player_past=pd.DataFrame(), source_status={})


@pytest.fixture(scope="session")
def world():
    return make_world()
