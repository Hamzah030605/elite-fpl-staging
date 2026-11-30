"""Is the *predictive* bonus component calibrated, by position, in 2026/27 compared with the seasons it was built on?

The exact scoring reconstruction uses the observed bonus and is independent of the BPS formula. This script instead
measures the forecast of bonus points (frame column c_pts_bonus = expected bonus points) against realised bonus for the
same player-gameweeks, restricted to players with a non-trivial minutes forecast (c_xmins >= 30), one-week-ahead rows.
Writes docs/v2/bonus_calibration.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData

POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def main() -> int:
    fr = pd.read_parquet(config.PROCESSED_DIR / "v2" / "stage2_frame.parquet")
    fr = fr[(fr["t"] == fr["k"]) & (fr["c_xmins"] >= 30)].copy()
    out: dict = {"rows": int(len(fr)), "by_season_position": {}}
    for s, g in fr.groupby("season"):
        sd = SeasonData(s)
        bon = sd.gw.groupby(["player_id", "event"])["bonus"].sum()
        g = g.assign(actual_bonus=[bon.get((p, t), 0.0) for p, t in zip(g["player_id"], g["t"], strict=True)])
        if s in ("2025-26",):
            g = g[g["t"] <= 12]  # same gameweeks as the live season
        for et, h in g.groupby("element_type"):
            n = len(h)
            pred, act = h["c_pts_bonus"].mean(), h["actual_bonus"].mean()
            rng = np.random.default_rng(0)
            gw = h.groupby("t")[["c_pts_bonus", "actual_bonus"]].mean()
            boots = [(lambda ix: gw["actual_bonus"].iloc[ix].mean() - gw["c_pts_bonus"].iloc[ix].mean())(rng.integers(0, len(gw), len(gw))) for _ in range(2000)]
            out["by_season_position"].setdefault(s, {})[POS[int(et)]] = {
                "n": int(n), "pred_mean": float(pred), "actual_mean": float(act), "bias_actual_minus_pred": float(act - pred),
                "ci95_bias_by_gameweek_resampling": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]}
    Path(config.PROJECT_ROOT, "docs", "v2", "bonus_calibration.json").write_text(json.dumps(out, indent=2))
    for s, d in out["by_season_position"].items():
        print(s)
        for p, v in d.items():
            print(f"  {p:3s} n={v['n']:5d} pred {v['pred_mean']:.3f} actual {v['actual_mean']:.3f} bias {v['bias_actual_minus_pred']:+.3f} CI [{v['ci95_bias_by_gameweek_resampling'][0]:+.3f}, {v['ci95_bias_by_gameweek_resampling'][1]:+.3f}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
