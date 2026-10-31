"""Historical seasons (vaastav/Fantasy-Premier-League archive, MIT) as point-in-time snapshots.

``SeasonData.snapshot(k)`` returns a :class:`Snapshot` containing only what was
knowable before the GW-k deadline: matches with event < k, prices and club
affiliations as listed for GW k, and the previous season's totals as a prior.
Injury news is not archived, so availability is 1 unless a caller supplies a
proxy - this handicap applies equally to every model compared.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cached_property

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.data.ingest import Snapshot

VAASTAV_DIR = config.RAW_DIR / "vaastav"
POSITION = {"GK": 1, "GKP": 1, "DEF": 2, "MID": 3, "FWD": 4}

BASE_SCORING = {
    "long_play": 2, "short_play": 1, "goals_conceded": {"DEF": -1, "FWD": 0, "GKP": -1, "MID": 0}, "saves": 1,
    "goals_scored": {"DEF": 6, "FWD": 4, "GKP": 10, "MID": 5}, "assists": 3,
    "clean_sheets": {"DEF": 4, "FWD": 0, "GKP": 4, "MID": 1}, "penalties_saved": 5, "penalties_missed": -2,
    "yellow_cards": -1, "red_cards": -3, "own_goals": -2, "bonus": 1,
}
RULES = {"squad_squadsize": 15, "squad_squadplay": 11, "squad_team_limit": 3, "squad_total_spend": 1000,
         "transfers_sell_on_fee": 0.5, "max_extra_free_transfers": 4}
ELEMENT_TYPES = [
    {"id": 1, "singular_name_short": "GKP", "squad_select": 2, "squad_min_play": 1, "squad_max_play": 1},
    {"id": 2, "singular_name_short": "DEF", "squad_select": 5, "squad_min_play": 3, "squad_max_play": 5},
    {"id": 3, "singular_name_short": "MID", "squad_select": 5, "squad_min_play": 2, "squad_max_play": 5},
    {"id": 4, "singular_name_short": "FWD", "squad_select": 3, "squad_min_play": 1, "squad_max_play": 3},
]


ARCHIVE_URL = "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/{season}/{path}"
ARCHIVE_FILES = ("gws/merged_gw.csv", "fixtures.csv", "teams.csv", "players_raw.csv")


def ensure_season(season: str) -> None:
    """Download one archived season (MIT-licensed CSVs) into data/raw/vaastav/<season>/ if missing."""
    import requests

    target = VAASTAV_DIR / season
    target.mkdir(parents=True, exist_ok=True)
    for path in ARCHIVE_FILES:
        out = target / path.split("/")[-1]
        if out.exists() and out.stat().st_size > 0:
            continue
        resp = requests.get(ARCHIVE_URL.format(season=season, path=path), timeout=60)
        resp.raise_for_status()
        out.write_bytes(resp.content)


def season_scoring(season: str) -> dict:
    """Scoring as verified by exact reconstruction of every archived player-match total."""
    s = dict(BASE_SCORING)
    has_dc = season >= "2025-26"
    s["defensive_contribution"] = {"DEF": 2, "FWD": 2, "GKP": 0, "MID": 2} if has_dc else {"DEF": 0, "FWD": 0, "GKP": 0, "MID": 0}
    return s


def prev_season(season: str) -> str:
    a = int(season[:4])
    return f"{a - 1}-{str(a)[2:]}"


def label(season: str) -> str:
    return season.replace("-", "/")


@dataclass
class SeasonData:
    season: str

    @cached_property
    def gw(self) -> pd.DataFrame:
        g = pd.read_csv(VAASTAV_DIR / self.season / "merged_gw.csv", low_memory=False)
        g = g[g["position"].isin(POSITION)].copy()
        g["element_type"] = g["position"].map(POSITION).astype(int)
        g = g.rename(columns={"element": "player_id", "round": "event"})
        g["kickoff_time"] = pd.to_datetime(g["kickoff_time"], utc=True)
        g["was_home"] = g["was_home"].astype(str).str.lower().eq("true")
        for c in ("defensive_contribution", "clearances_blocks_interceptions", "recoveries", "tackles"):
            if c not in g:
                g[c] = 0
        teams = self.teams.set_index("name")["id"].to_dict()
        g["team_id"] = g["team"].map(teams)
        return g

    @cached_property
    def teams(self) -> pd.DataFrame:
        return pd.read_csv(VAASTAV_DIR / self.season / "teams.csv")

    @cached_property
    def fixtures(self) -> pd.DataFrame:
        f = pd.read_csv(VAASTAV_DIR / self.season / "fixtures.csv")
        f["kickoff_time"] = pd.to_datetime(f["kickoff_time"], utc=True, errors="coerce")
        f["finished"] = f["finished"].astype(str).str.lower().eq("true")
        return f[["id", "code", "event", "finished", "kickoff_time", "team_h", "team_a", "team_h_score", "team_a_score",
                  "team_h_difficulty", "team_a_difficulty"]].dropna(subset=["event"]).astype({"event": int})

    @cached_property
    def players_raw(self) -> pd.DataFrame:
        return pd.read_csv(VAASTAV_DIR / self.season / "players_raw.csv", low_memory=False)

    @cached_property
    def past(self) -> pd.DataFrame:
        """Previous-season totals keyed by this season's element id (via the stable ``code``)."""
        ps = prev_season(self.season)
        if not (VAASTAV_DIR / ps / "merged_gw.csv").exists():
            return pd.DataFrame()
        prev = SeasonData(ps)
        cols = ["minutes", "starts", "expected_goals", "expected_assists", "bonus", "saves", "yellow_cards", "red_cards",
                "defensive_contribution", "total_points", "goals_scored", "assists", "clean_sheets"]
        agg = prev.gw.groupby("player_id")[cols].sum()
        code_prev = prev.players_raw.set_index("id")["code"]
        agg["code"] = code_prev.reindex(agg.index).values
        id_now = self.players_raw.set_index("code")["id"]
        agg = agg.dropna(subset=["code"])
        agg["player_id"] = agg["code"].map(id_now)
        agg = agg.dropna(subset=["player_id"])
        agg["player_id"] = agg["player_id"].astype(int)
        agg["season_name"] = label(ps)
        return agg.reset_index(drop=True)

    @cached_property
    def events(self) -> pd.DataFrame:
        first = self.fixtures.groupby("event")["kickoff_time"].min()
        ev = pd.DataFrame({"id": first.index.astype(int), "deadline_time": first.values - pd.Timedelta(minutes=90)})
        ev["name"] = "Gameweek " + ev["id"].astype(str)
        return ev

    def actual_points(self) -> pd.DataFrame:
        """Realised points per (player, event), summed over double gameweeks."""
        return self.gw.groupby(["player_id", "event"]).agg(points=("total_points", "sum"), minutes=("minutes", "sum"),
                                                            n=("fixture", "size")).reset_index()

    def snapshot(self, k: int) -> Snapshot:
        g = self.gw
        # Club and price as listed for GW k (known pre-deadline); fall back to the latest earlier listing.
        listing = g[g["event"] <= k].sort_values(["player_id", "event", "kickoff_time"])
        latest = listing.groupby("player_id").tail(1).set_index("player_id")
        raw = self.players_raw.set_index("id")
        players = pd.DataFrame(index=latest.index)
        players["id"] = players.index
        players["web_name"] = raw["web_name"].reindex(players.index).fillna(latest["name"])
        players["element_type"] = latest["element_type"].astype(int)
        players["team"] = latest["team_id"].astype(int)
        players["now_cost"] = latest["value"].astype(int)
        players["price"] = players["now_cost"] / 10
        players["status"] = "a"
        players["chance_of_playing_next_round"] = np.nan
        players["news"] = ""
        players["can_select"] = True
        tot = latest["selected"].astype(float)
        players["selected_by_percent"] = (100 * tot / max(tot.max() / 0.75, 1)).round(1)
        tshort = self.teams.set_index("id")["short_name"].to_dict()
        players["team_short"] = players["team"].map(tshort)
        players["pos"] = players["element_type"].map({1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"})
        players = players.reset_index(drop=True)
        pg = g[g["event"] < k].copy()
        fx = self.fixtures.copy()
        fx.loc[fx["event"] >= k, "finished"] = False
        ev = self.events.copy()
        ev["is_next"] = ev["id"] == k
        ev["is_current"] = ev["id"] == k - 1
        ev["finished"] = ev["id"] < k
        ev["data_checked"] = ev["finished"]
        bootstrap = {"elements": players.to_dict("records"), "teams": self.teams.to_dict("records"),
                     "events": ev.to_dict("records"), "element_types": ELEMENT_TYPES,
                     "game_config": {"scoring": season_scoring(self.season), "rules": RULES}, "chips": []}
        snap = Snapshot(fetched_at=datetime.now(UTC), bootstrap=bootstrap, players=players, teams=self.teams.copy(),
                        events=ev, fixtures=fx, player_gw=pg, player_past=self.past, source_status={"season": self.season},
                        prev_season=label(prev_season(self.season)))
        return snap
