"""B2 base dataset: lead-0 walk-forward forecasts joined with realised outcomes (single- and multi-fixture) and minutes states. Read-only on data."""
import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path.home() / "elite-fpl-staging-2" / "data"
OUT = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B2")
SEASONS = ["2023-24", "2024-25", "2025-26"]
f = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
f = f[f.lead == 0].copy()
rows = []
for s in SEASONS:
    g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
    g["GW"] = g["GW"].astype(int)
    g["pos_start"] = (g["starts"] > 0).astype(int)
    agg = g.groupby(["element", "GW"]).agg(minutes=("minutes", "sum"), starts=("starts", "sum"), n=("minutes", "size"), team=("team", "first"), home=("was_home", "first"),
        pts=("total_points", "sum"), goals=("goals_scored", "sum"), assists=("assists", "sum"), cs=("clean_sheets", "sum"), bonus=("bonus", "sum"), yc=("yellow_cards", "sum"), rc=("red_cards", "sum"),
        gc=("goals_conceded", "sum"), saves=("saves", "sum"), dc=("defensive_contribution", "sum") if "defensive_contribution" in g else ("minutes", "sum"),
        fixture=("fixture", "first"), th=("team_h_score", "first"), ta=("team_a_score", "first"), opp=("opponent_team", "first"), name=("name", "first")).reset_index()
    agg["season"] = s
    rows.append(agg.rename(columns={"element": "player_id", "GW": "t"}))
o = pd.concat(rows)
d = f.merge(o, on=["season", "player_id", "t"], how="left", suffixes=("", "_o"))
print("rows", len(d), "unmatched", d.minutes.isna().sum())
d["matched"] = d.minutes.notna()
d["minutes"] = d.minutes.fillna(0); d["pts"] = d.pts.fillna(d.actual).fillna(0)
print("pts vs actual mismatch", (d[d.matched].pts - d[d.matched].actual).abs().gt(1e-9).mean())
d["control"] = d.ensemble.fillna(d.structural)  # control = 0.5 struct + 0.5 ridge where ridge exists
d["p_app_m"] = d.c_pts_app - d.c_p60          # model P(appear): pts_app = 2*p60 + 1*(p_app-p60)
d["p_1_59_m"] = d.p_app_m - d.c_p60
d["state"] = np.select([d.minutes == 0, d.minutes < 60, d.minutes < 90], ["0 none", "1 app<60", "2 60-89"], "3 full90")
d["start_y"] = (d.starts > 0).astype(float)
d["pos"] = d.element_type.map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"})
d.to_parquet(OUT / "base.parquet")
print(d.groupby("season").size())
print(d[["ensemble","structural","ridge"]].notna().groupby(d.season).mean())
print("ensemble vs 0.5*(struct+ridge) max diff", (d.ensemble - 0.5*(d.structural+d.ridge)).abs().max())
print(d[d.matched].groupby("n").size())
