"""Turn raw FPL API payloads into tidy pandas tables and persist them to SQLite."""

from __future__ import annotations

import logging
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pandas as pd

from elitefpl import config
from elitefpl.data.fpl_client import FPLClient

log = logging.getLogger(__name__)

POS_SHORT = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}

PLAYER_GW_NUMERIC = [
    "minutes", "goals_scored", "assists", "clean_sheets", "goals_conceded", "own_goals",
    "penalties_saved", "penalties_missed", "yellow_cards", "red_cards", "saves", "bonus", "bps",
    "influence", "creativity", "threat", "ict_index", "clearances_blocks_interceptions",
    "recoveries", "tackles", "defensive_contribution", "starts", "expected_goals",
    "expected_assists", "expected_goal_involvements", "expected_goals_conceded", "total_points",
    "value", "team_h_score", "team_a_score", "selected", "transfers_in", "transfers_out",
]


@dataclass
class Snapshot:
    """Everything the models and optimiser need, fetched at one point in time."""

    fetched_at: datetime
    bootstrap: dict
    players: pd.DataFrame
    teams: pd.DataFrame
    events: pd.DataFrame
    fixtures: pd.DataFrame
    player_gw: pd.DataFrame
    player_past: pd.DataFrame
    source_status: dict = field(default_factory=dict)
    prev_season: str = "2025/26"  # label of the season used as the prior in history_past

    @property
    def next_event(self) -> dict | None:
        nxt = self.events[self.events["is_next"]]
        return None if nxt.empty else nxt.iloc[0].to_dict()

    @property
    def current_event_id(self) -> int:
        cur = self.events[self.events["is_current"]]
        return 0 if cur.empty else int(cur.iloc[0]["id"])

    @property
    def scoring(self) -> dict:
        return self.bootstrap["game_config"]["scoring"]

    @property
    def rules(self) -> dict:
        return self.bootstrap["game_config"]["rules"]


def players_frame(bootstrap: dict) -> pd.DataFrame:
    df = pd.DataFrame(bootstrap["elements"])
    teams = {t["id"]: t for t in bootstrap["teams"]}
    df["pos"] = df["element_type"].map(POS_SHORT)
    df["team_short"] = df["team"].map(lambda t: teams[t]["short_name"])
    df["team_name"] = df["team"].map(lambda t: teams[t]["name"])
    df["price"] = df["now_cost"] / 10.0
    for col in ["expected_goals", "expected_assists", "expected_goal_involvements", "expected_goals_conceded",
                "influence", "creativity", "threat", "ict_index", "form", "points_per_game", "selected_by_percent",
                "ep_next", "ep_this", "value_form", "value_season"]:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def teams_frame(bootstrap: dict) -> pd.DataFrame:
    return pd.DataFrame(bootstrap["teams"])


def events_frame(bootstrap: dict) -> pd.DataFrame:
    ev = pd.DataFrame(bootstrap["events"])
    ev["deadline_time"] = pd.to_datetime(ev["deadline_time"], utc=True)
    return ev


def fixtures_frame(fixtures: list[dict]) -> pd.DataFrame:
    fx = pd.DataFrame(fixtures)
    fx["kickoff_time"] = pd.to_datetime(fx["kickoff_time"], utc=True, errors="coerce")
    keep = ["id", "code", "event", "finished", "finished_provisional", "started", "kickoff_time", "team_h", "team_a",
            "team_h_score", "team_a_score", "team_h_difficulty", "team_a_difficulty", "provisional_start_time"]
    return fx[[c for c in keep if c in fx.columns]].copy()


def player_gw_frame(summaries: dict[int, dict]) -> pd.DataFrame:
    rows = []
    for s in summaries.values():
        for h in s.get("history", []):
            rows.append(h)
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    for c in PLAYER_GW_NUMERIC:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["kickoff_time"] = pd.to_datetime(df["kickoff_time"], utc=True, errors="coerce")
    df = df.rename(columns={"element": "player_id", "round": "event"})
    return df.sort_values(["player_id", "kickoff_time"]).reset_index(drop=True)


def player_past_frame(summaries: dict[int, dict]) -> pd.DataFrame:
    rows = []
    for eid, s in summaries.items():
        for h in s.get("history_past", []):
            rows.append({"player_id": eid, **h})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    for c in df.columns:
        if c not in ("season_name", "player_id"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def fetch_snapshot(client: FPLClient | None = None, force: bool = False, with_summaries: bool = True) -> Snapshot:
    client = client or FPLClient()
    status: dict = {}
    t0 = time.time()
    bootstrap = client.bootstrap(force=force)
    status["bootstrap-static"] = {"ok": True, "elements": len(bootstrap["elements"])}
    fixtures = client.fixtures(force=force)
    status["fixtures"] = {"ok": True, "rows": len(fixtures)}

    players = players_frame(bootstrap)
    summaries: dict[int, dict] = {}
    if with_summaries:
        ids = players["id"].astype(int).tolist()
        summaries = client.element_summaries(ids, force=force)
        status["element-summary"] = {"ok": len(summaries) == len(ids), "fetched": len(summaries), "expected": len(ids)}
    fx = fixtures_frame(fixtures)
    pg = player_gw_frame(summaries)
    if not pg.empty:
        # During a live gameweek FPL lists not-yet-played (or in-progress) fixtures in each player's history
        # with zero minutes. Only completed matches are evidence; the rest would read as missed games.
        done_col = "finished_provisional" if "finished_provisional" in fx else "finished"
        done = set(fx.loc[fx[done_col].fillna(False).astype(bool), "id"])
        dropped = int((~pg["fixture"].isin(done)).sum())
        pg = pg[pg["fixture"].isin(done)].reset_index(drop=True)
        status["player-history"] = {"ok": True, "unfinished_fixture_rows_excluded": dropped}
    snap = Snapshot(
        fetched_at=datetime.now(UTC),
        bootstrap=bootstrap,
        players=players,
        teams=teams_frame(bootstrap),
        events=events_frame(bootstrap),
        fixtures=fx,
        player_gw=pg,
        player_past=player_past_frame(summaries),
        source_status=status,
    )
    log.info("snapshot fetched in %.1fs", time.time() - t0)
    return snap


def save_snapshot(snap: Snapshot, db_path=None) -> None:
    db_path = db_path or config.DB_PATH
    with sqlite3.connect(db_path) as con:
        simple_cols = lambda df: df[[c for c in df.columns if df[c].map(lambda v: not isinstance(v, (list, dict))).all()]]  # noqa: E731
        simple_cols(snap.players).to_sql("players", con, if_exists="replace", index=False)
        snap.teams.drop(columns=[c for c in ("pulse_id",) if c in snap.teams]).pipe(simple_cols).to_sql(
            "teams", con, if_exists="replace", index=False)
        ev = snap.events.copy()
        ev["deadline_time"] = ev["deadline_time"].astype(str)
        simple_cols(ev).to_sql("events", con, if_exists="replace", index=False)
        fx = snap.fixtures.copy()
        fx["kickoff_time"] = fx["kickoff_time"].astype(str)
        fx.to_sql("fixtures", con, if_exists="replace", index=False)
        if not snap.player_gw.empty:
            pg = snap.player_gw.copy()
            pg["kickoff_time"] = pg["kickoff_time"].astype(str)
            simple_cols(pg).to_sql("player_gw", con, if_exists="replace", index=False)
        if not snap.player_past.empty:
            snap.player_past.to_sql("player_past", con, if_exists="replace", index=False)
        pd.DataFrame([{"fetched_at": snap.fetched_at.isoformat(), "status": str(snap.source_status)}]).to_sql(
            "refresh_log", con, if_exists="append", index=False)
