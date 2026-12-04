"""S4.6 minutes model after a long absence: realised start / 60+ rates against the production minutes model for players who have just returned.

    .venv/bin/python scripts/v4/s46_returners.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData, label, prev_season
from elitefpl.evaluation.bootstrap import cluster_bootstrap
from elitefpl.models import xp

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
LAST_K = {"2026-27": 13}
OUT = Path(config.PROJECT_ROOT, "docs", "v4", "stage4", "s46_returners.json")


def cohorts(gw: pd.DataFrame, k: int) -> tuple[set[int], set[int]]:
    """Returners R and steady regulars S as known before the deadline of GW k (rows are one per player per team match)."""
    past = gw[gw["event"] < k].sort_values(["player_id", "kickoff_time"])
    R, S = set(), set()
    for pid, g in past.groupby("player_id"):
        m = g["minutes"].to_numpy()
        s = (g["starts"].to_numpy() > 0)
        if len(m) < 8:
            continue
        if m[-1] > 0 and (m[-4:-1] == 0).all() and s[-8:-4].sum() >= 3:
            R.add(int(pid))
        elif (m[-4:] > 0).all() and s[-4:].sum() >= 3:
            S.add(int(pid))
    return R, S


def main() -> None:
    rows = []
    for season in SEASONS:
        sd = SeasonData(season)
        gw = sd.gw
        for k in range(6, LAST_K.get(season, 38) + 1):
            snap = sd.snapshot(k)
            mm = xp.minutes_model(snap.player_gw, snap.players, snap.player_past, xp.ModelParams(), as_of_event=k, prev_season=label(prev_season(season)))
            R, S = cohorts(gw, k)
            now = gw[gw["event"] == k].groupby("player_id").agg(started=("starts", lambda x: float((x > 0).any())), played=("minutes", lambda x: float((x > 0).any())),
                                                                  m60=("minutes", lambda x: float((x >= 60).any())), minutes=("minutes", "sum"), n=("minutes", "size"))
            for name, ids in (("returners", R), ("regulars", S)):
                for pid in ids:
                    if pid in mm.index and pid in now.index and now.at[pid, "n"] == 1:  # single-fixture gameweeks only
                        r = mm.loc[pid]
                        rows.append({"season": season, "k": k, "cohort": name, "pid": pid, "p_start": float(r["p_start"]), "p60": float(r["p_start"] * r["s60"]),
                                     "started": now.at[pid, "started"], "played": now.at[pid, "played"], "m60": now.at[pid, "m60"], "minutes": now.at[pid, "minutes"]})
    df = pd.DataFrame(rows)
    df["cluster"] = df["season"] + "_" + df["k"].astype(str)
    out: dict = {"n_rows": len(df)}
    for name, g in df.groupby("cohort"):
        res = {"n": int(len(g)), "pred_p_start": float(g["p_start"].mean()), "real_start_rate": float(g["started"].mean()), "pred_p60": float(g["p60"].mean()), "real_60_rate": float(g["m60"].mean()),
               "real_played_rate": float(g["played"].mean())}
        bias = (g["started"] - g["p_start"]).to_numpy()
        res["start_bias"] = cluster_bootstrap(bias, g["cluster"].to_numpy(), n_boot=4000).as_dict()
        bias60 = (g["m60"] - g["p60"]).to_numpy()
        res["p60_bias"] = cluster_bootstrap(bias60, g["cluster"].to_numpy(), n_boot=4000).as_dict()
        res["by_season"] = {s: {"n": int(len(x)), "pred": round(float(x["p_start"].mean()), 3), "real": round(float(x["started"].mean()), 3)} for s, x in g.groupby("season")}
        # expected-points error per player-gameweek: a start is worth about 2.0 appearance points plus about 0.5 more for the attacking/defensive points of a full match
        res["implied_points_per_player_gw"] = float(res["start_bias"]["mean"] * 2.5)
        out[name] = res
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "by_season"}) for k, v in out.items()}, indent=1, default=float))
    print({s: v for s, v in out["returners"]["by_season"].items()})
    _ = np  # keep numpy imported for downstream editing


if __name__ == "__main__":
    main()
