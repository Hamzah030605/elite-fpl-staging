"""Rebuild data/raw/vaastav/2026-27/*.csv (the current season) from the live database so that it matches the
historical-archive format used by the backtests, through the latest finished gameweek. The original files are kept in
``_orig_archive/`` the first time. Idempotent; reads only the local database (no network, no authentication)."""
from __future__ import annotations

import shutil
import sqlite3

import pandas as pd

from elitefpl import config

SEASON = "2026-27"
POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}


def main() -> int:
    d = config.RAW_DIR / "vaastav" / SEASON
    orig = d / "_orig_archive"
    if not orig.exists():
        orig.mkdir()
        for f in ("merged_gw.csv", "fixtures.csv", "teams.csv", "players_raw.csv"):
            if (d / f).exists():
                shutil.copy2(d / f, orig / f)
    con = sqlite3.connect(config.DB_PATH)
    pl = pd.read_sql("select * from players", con)
    teams = pd.read_sql("select * from teams", con)
    fx = pd.read_sql("select * from fixtures", con)
    pg = pd.read_sql("select * from player_gw", con)
    team_name = teams.set_index("id")["name"]
    meta = pl.set_index("id")
    pg = pg.sort_values(["event", "kickoff_time", "player_id"]).copy()
    pg["name"] = pg["player_id"].map(meta["web_name"])
    pg["position"] = pg["player_id"].map(meta["element_type"]).map(POS)
    pg["team"] = pg["player_id"].map(meta["team"]).map(team_name)
    pg["xP"] = 0.0
    pg["element"] = pg["player_id"]
    pg["round"] = pg["event"]
    pg["GW"] = pg["event"]
    pg = pg.drop(columns=["player_id", "event", "modified"], errors="ignore")
    # the historical-archive loaders expect the literal strings True/False (the live database stores 0/1)
    pg["was_home"] = pg["was_home"].astype(bool)
    fx["finished"] = fx["finished"].astype(bool)
    pg.to_csv(d / "merged_gw.csv", index=False)
    fx.to_csv(d / "fixtures.csv", index=False)
    teams.to_csv(d / "teams.csv", index=False)
    keep = [c for c in ("id", "code", "web_name", "element_type", "team", "now_cost", "first_name", "second_name") if c in pl.columns]
    pl[keep].to_csv(d / "players_raw.csv", index=False)
    print(f"{SEASON}: {len(pg)} player-match rows through GW{int(pg['round'].max())}; fixtures {len(fx)}; teams {len(teams)}; players {len(pl)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
