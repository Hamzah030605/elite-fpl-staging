"""Point-in-time and scoring audit of the historical archives used by the backtests (read-only).

Probes
  P1  fixture vintage    - how many fixtures sit in a different gameweek than their kick-off date implies
                           (rescheduling / double-gameweek construction that was not knowable earlier), and whether
                           forecast error differs in gameweeks with a non-standard fixture count
  P2  price timing       - is the archived 'value' of round k a pre-deadline price? (correlation with same-round
                           vs previous-round demand and performance)
  P3  team membership    - mid-season club changes and whether the snapshot lists the club the player played for
  P4  scoring rules      - exact reconstruction of every player-match total from its components, per season
  P5  outcome invariance - forecasts for GW k must not change when every outcome from GW k onwards is scrambled
Writes docs/v2/pit_audit.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.engine import rolling_features
from elitefpl.backtest.history import SeasonData, season_scoring
from elitefpl.models.xp import DC_THRESHOLD, project

SEASONS = ("2022-23", "2023-24", "2024-25", "2025-26")
OUTCOME_COLS = ["total_points", "minutes", "starts", "goals_scored", "assists", "clean_sheets", "goals_conceded", "saves", "bonus",
                "bps", "yellow_cards", "red_cards", "own_goals", "penalties_missed", "penalties_saved", "expected_goals",
                "expected_assists", "expected_goal_involvements", "expected_goals_conceded", "influence", "creativity", "threat",
                "ict_index", "defensive_contribution", "clearances_blocks_interceptions", "recoveries", "tackles", "team_h_score",
                "team_a_score", "transfers_balance", "transfers_in", "transfers_out"]


def p1_fixture_vintage(season: str) -> dict:
    sd = SeasonData(season)
    f = sd.fixtures.copy()
    med = f.groupby("event")["kickoff_time"].median()
    f["nearest_event"] = [int((med - t).abs().idxmin()) if pd.notna(t) else None for t in f["kickoff_time"]]
    moved = f[(f["nearest_event"] != f["event"]) & f["kickoff_time"].notna()]
    per_event = f.groupby("event").size()
    nonstd = per_event[per_event != 10]
    g = sd.gw
    fx_round = g.groupby("fixture")["event"].first()
    m = f.set_index("id")["event"].reindex(fx_round.index)
    return {"fixtures": int(len(f)), "events_with_nonstandard_fixture_count": {int(k): int(v) for k, v in nonstd.items()},
            "fixtures_whose_kickoff_is_closer_to_another_gameweek": int(len(moved)),
            "fixtures_event_differs_from_played_round": int((m != fx_round).sum())}


def p1_error_by_fixture_count() -> dict:
    fc = pd.read_parquet(config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet").dropna(subset=["ensemble"])
    one = fc[fc["t"] == fc["k"]].copy()
    cnt = {}
    for s in SEASONS[1:]:
        per = SeasonData(s).fixtures.groupby("event").size()
        cnt.update({(s, int(e)): int(n) for e, n in per.items()})
    one["nfx"] = [cnt.get((s, int(t)), 10) for s, t in zip(one["season"], one["t"], strict=True)]
    one["err"] = (one["ensemble"] - one["actual"])
    std, odd = one[one["nfx"] == 10], one[one["nfx"] != 10]
    rm = lambda d: float(np.sqrt((d["err"] ** 2).mean()))  # noqa: E731
    return {"rmse_standard_gameweeks": rm(std), "rmse_nonstandard_gameweeks": rm(odd), "n_standard": int(len(std)),
            "n_nonstandard": int(len(odd)), "gameweeks_nonstandard": int(odd.groupby(["season", "t"]).ngroups)}


def p2_price_timing(season: str) -> dict:
    g = SeasonData(season).gw[["player_id", "event", "value", "total_points", "transfers_balance", "selected", "minutes"]].copy()
    g = g.groupby(["player_id", "event"], as_index=False).agg(value=("value", "last"), pts=("total_points", "sum"),
                                                                bal=("transfers_balance", "sum"), minutes=("minutes", "sum"))
    g = g.sort_values(["player_id", "event"])
    g["dv"] = g.groupby("player_id")["value"].diff()
    g["pts_prev"] = g.groupby("player_id")["pts"].shift(1)
    g["bal_prev"] = g.groupby("player_id")["bal"].shift(1)
    d = g.dropna(subset=["dv", "pts_prev", "bal_prev"])
    c = lambda a, b: float(np.corrcoef(d[a], d[b])[0, 1])  # noqa: E731
    return {"corr(dvalue_k, points_k)": c("dv", "pts"), "corr(dvalue_k, points_k-1)": c("dv", "pts_prev"),
            "corr(dvalue_k, net_transfers_k)": c("dv", "bal"), "corr(dvalue_k, net_transfers_k-1)": c("dv", "bal_prev"), "n": int(len(d))}


def p3_membership(season: str) -> dict:
    g = SeasonData(season).gw[["player_id", "event", "team"]].drop_duplicates(["player_id", "event"]).sort_values(["player_id", "event"])
    g["prev_team"] = g.groupby("player_id")["team"].shift(1)
    moves = g[(g["prev_team"].notna()) & (g["prev_team"] != g["team"])]
    return {"mid_season_club_changes": int(len(moves)), "rounds_with_changes": sorted(int(r) for r in moves["event"].unique())[:20]}


def p4_scoring(season: str) -> dict:
    sd = SeasonData(season)
    g = sd.gw.copy()
    sc = season_scoring(season)
    pos = g["position"].map({"GK": "GKP", "GKP": "GKP", "DEF": "DEF", "MID": "MID", "FWD": "FWD"})
    mins = g["minutes"]
    pts = np.where(mins >= 60, sc["long_play"], np.where(mins > 0, sc["short_play"], 0)).astype(float)
    pts += g["goals_scored"] * pos.map(sc["goals_scored"]) + g["assists"] * sc["assists"]
    pts += np.where(mins >= 60, g["clean_sheets"] * pos.map(sc["clean_sheets"]), 0)
    pts += np.floor(g["goals_conceded"] / 2) * pos.map(sc["goals_conceded"])
    pts += np.where(pos == "GKP", np.floor(g["saves"] / 3), 0) * sc["saves"]
    pts += g["penalties_saved"] * sc["penalties_saved"] + g["penalties_missed"] * sc["penalties_missed"]
    pts += g["yellow_cards"] * sc["yellow_cards"] + g["red_cards"] * sc["red_cards"] + g["own_goals"] * sc["own_goals"] + g["bonus"]
    dcp = pos.map(sc.get("defensive_contribution", {}))
    thr = g["element_type"].map(DC_THRESHOLD)
    if "defensive_contribution" in g and dcp.notna().any():
        pts += np.where((g["defensive_contribution"] >= thr) & (pos != "GKP"), dcp.fillna(0), 0)
    diff = (pts - g["total_points"]).abs()
    return {"rows": int(len(g)), "exact_match_share": float((diff < 1e-9).mean()), "mismatching_rows": int((diff >= 1e-9).sum()),
            "max_abs_diff": float(diff.max())}


def p5_outcome_invariance(season: str, ks=(8, 20, 33)) -> dict:
    rng = np.random.default_rng(0)
    res = {}
    for k in ks:
        sd = SeasonData(season)
        base = project(sd.snapshot(k), gws=[k, k + 1, k + 2], as_of_event=k).players
        feats = rolling_features(sd, k)
        sd2 = SeasonData(season)
        g = sd2.gw.copy()
        later = g["event"] >= k
        for c in OUTCOME_COLS:
            if c in g:
                g.loc[later, c] = rng.permutation(g.loc[later, c].to_numpy())
        far = g["event"] > k  # nothing at all about later rounds (prices, ownership) may matter either
        for c in ("value", "selected"):
            g.loc[far, c] = rng.permutation(g.loc[far, c].to_numpy())
        sd2.__dict__["gw"] = g
        f2 = sd2.fixtures.copy()
        late_fx = f2["event"] >= k
        f2.loc[late_fx, ["team_h_score", "team_a_score"]] = rng.permutation(f2.loc[late_fx, ["team_h_score", "team_a_score"]].to_numpy())
        sd2.__dict__["fixtures"] = f2
        pert = project(sd2.snapshot(k), gws=[k, k + 1, k + 2], as_of_event=k).players
        cols = [f"{t}_Pts" for t in (k, k + 1, k + 2)]
        common = base.index.intersection(pert.index)
        d = float((base.loc[common, cols] - pert.loc[common, cols]).abs().to_numpy().max())
        f2_ = rolling_features(sd2, k)
        fd = float((feats.reindex(f2_.index).fillna(0) - f2_.fillna(0)).abs().to_numpy().max())
        res[f"GW{k}"] = {"max_abs_forecast_change": d, "max_abs_feature_change": fd, "players": int(len(common))}
    return res


def main(skip_invariance: bool = False) -> int:
    out: dict = {"P1_fixture_vintage": {}, "P2_price_timing": {}, "P3_membership": {}, "P4_scoring": {}, "P5_invariance": {}}
    for s in SEASONS:
        if not (config.RAW_DIR / "vaastav" / s / "merged_gw.csv").exists():
            continue
        print("season", s, flush=True)
        try:
            out["P1_fixture_vintage"][s] = p1_fixture_vintage(s)
            out["P2_price_timing"][s] = p2_price_timing(s)
            out["P3_membership"][s] = p3_membership(s)
            out["P4_scoring"][s] = p4_scoring(s)
        except Exception as err:  # noqa: BLE001 - an archive may lack a column; report and continue
            out.setdefault("errors", {})[s] = f"{type(err).__name__}: {err}"
    out["P1_error_by_fixture_count"] = p1_error_by_fixture_count()
    if not skip_invariance:
        out["P5_invariance"] = p5_outcome_invariance("2024-25")
    Path(config.PROJECT_ROOT, "docs", "v2", "pit_audit.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps(out, indent=2, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--skip-invariance" in sys.argv))
