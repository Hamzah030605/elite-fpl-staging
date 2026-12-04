"""S4.2b downstream test of the assist finishing blend (candidate "assist blend"): replace the xA rate by (1-phi) xA90 + phi A90 in the structural model.

The structural expected points are linear in the assist rate (pts_assists = 3 x expected assists = 3 x xa90 x att_mult x minutes/90), so the modified
structural forecast is computed *exactly* from the stored components: structural' = structural + 3 x c_xa x (rate'/rate - 1). The ridge half of the ensemble does not
use the structural model and is unchanged. phi = 0.5 is declared before the downstream evaluation (nearest simple value to the selection-season optimum
0.65 at production constants; 0.5 is within 0.0003 log-lik); 0.35 and 0.65 are reported on development data only.

    .venv/bin/python scripts/v4/s42b_assist_blend_downstream.py dev
    .venv/bin/python scripts/v4/s42b_assist_blend_downstream.py holdout     # registers the holdout read for phi = 0.5 once
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData, label, prev_season
from elitefpl.experiments import common as C
from elitefpl.experiments import runner as R
from elitefpl.models import xp

PHIS = [0.35, 0.5, 0.65]
CACHE = config.PROCESSED_DIR / "v4" / "s42b_ratios.parquet"


def ratios() -> pd.DataFrame:
    if CACHE.exists():
        return pd.read_parquet(CACHE)
    xp.RATE_STATS.clear()
    xp.RATE_STATS.update({"xa": "expected_assists", "a": "assists"})
    xp.PSEUDO_MIN["a"] = xp.PSEUDO_MIN["xa"]  # same shrinkage strength (540 min) for the actual-assist rate
    rows = []
    for season in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        sd = SeasonData(season)
        last = 13 if season == "2026-27" else 38
        for k in range(3, last + 1):
            snap = sd.snapshot(k)
            r = xp.player_rates(snap.player_gw, snap.players, snap.player_past, xp.ModelParams(), as_of_event=k, prev_season=label(prev_season(season)))
            out = pd.DataFrame({"player_id": r.index, "season": season, "k": k, "xa90": r["xa90"].to_numpy(), "a90": r["a90"].to_numpy()})
            rows.append(out)
    df = pd.concat(rows, ignore_index=True)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(CACHE)
    return df


def build() -> pd.DataFrame:
    df = C.load()
    r = ratios()
    df = df.merge(r, on=["player_id", "season", "k"], how="left")
    for phi in PHIS:
        ratio = ((1 - phi) * df["xa90"] + phi * df["a90"]) / df["xa90"].where(df["xa90"] > 1e-9)
        ratio = ratio.fillna(1.0)
        s = df["structural"] + 3.0 * df["c_xa"] * (ratio - 1.0)
        df[f"struct_phi{int(phi * 100)}"] = s
        df[f"ens_phi{int(phi * 100)}"] = 0.5 * s + 0.5 * df["ridge"]
    return df


if __name__ == "__main__":
    split = sys.argv[1]
    df = build()
    chg = df["struct_phi50"] - df["structural"]
    print("rows", len(df), f"| mean change in structural from phi=0.5: {chg.mean():+.4f} pts/row, max abs {chg.abs().max():.3f}")
    models = ["ensemble", "ens_phi35", "ens_phi50", "ens_phi65"] if split == "dev" else ["ensemble", "ens_phi50"]
    res = R.evaluate_bundle(df, models, split, control="ensemble", experiment="S4.2b-assist-blend", cfg={"phi": 0.5, "stage": 4, "note": "phi chosen on S4.2 selection seasons; S4.2 likelihood stability also inspected 2025-26/2026-27"},
                            finalists=["ens_phi50"])
    R.OUT = Path(config.PROJECT_ROOT, "docs", "v4", "stage4")
    R.save(f"s42b_{split}", res)
    R.show(res)
