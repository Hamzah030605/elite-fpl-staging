"""Eight-week-ahead forecast archive for the Stage 3 policy experiments (production plans over 8 weeks; the Stage 2 frame only reaches 5).

Writes data/processed/v2/forecasts_h8.parquet with the control ensemble (same walk-forward recipe) for 2023-24, 2024-25 and 2025-26.
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from elitefpl import config
from elitefpl.experiments import common as C
from elitefpl.experiments.frame import forecast_season_v2

SEASONS = ["2023-24", "2024-25", "2025-26"]


def job(s):
    t = time.time()
    f = forecast_season_v2(s, start_gw=3, horizon=8)
    print(s, len(f), round(time.time() - t), "s", flush=True)
    return f


if __name__ == "__main__":
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=3) as ex:
        frame = pd.concat(list(ex.map(job, SEASONS)), ignore_index=True)
    df = C.build_controls(frame)
    keep = ["season", "k", "t", "player_id", "ensemble", "structural", "ridge", "c_xmins", "price", "selected", "element_type", "nfix", "actual", "lead"]
    df[keep].to_parquet(config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet")
    print("saved", df.shape, round(time.time() - t0), "s")
    sys.exit(0)
