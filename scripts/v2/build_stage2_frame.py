"""Build data/processed/v2/stage2_frame.parquet (all seasons, enriched, point-in-time)."""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from elitefpl import config
from elitefpl.experiments.frame import forecast_season_v2

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]


def job(s):
    t = time.time()
    f = forecast_season_v2(s)
    print(f"{s}: {len(f)} rows, {f.groupby(['season', 'k']).ngroups} forecast gameweeks, {time.time() - t:.0f}s", flush=True)
    return f


if __name__ == "__main__":
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=4) as ex:
        frames = list(ex.map(job, SEASONS))
    df = pd.concat(frames, ignore_index=True)
    (config.PROCESSED_DIR / "v2").mkdir(exist_ok=True)
    df.to_parquet(config.PROCESSED_DIR / "v2" / "stage2_frame.parquet")
    print("saved", df.shape, f"{time.time() - t0:.0f}s")
    sys.exit(0)
