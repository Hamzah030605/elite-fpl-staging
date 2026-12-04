#!/usr/bin/env python3
"""Stage 7, U (descriptive): realised GW13 minutes by official flag state at the last pre-deadline snapshot (ledger since 2026-11-30). One gameweek: far below the
pre-registered claim threshold (30 flagged players per level over three gameweeks); reported for transparency, not as a calibration."""
import glob
import json
import os

import numpy as np
import pandas as pd

from elitefpl.experiments.availability import flag_level

L = os.path.expanduser("~/elite-fpl-ledger/news")
fs = sorted(glob.glob(f"{L}/*.parquet"))
stamp = lambda f: pd.to_datetime(os.path.basename(f)[:-8], format="%Y%m%dT%H%M%SZ", utc=True)  # noqa: E731
dl = pd.Timestamp("2026-12-01T18:30:00Z")
pre = max((f for f in fs if stamp(f) <= dl), key=stamp)
post = max(fs, key=stamp)
a = pd.read_parquet(pre).set_index("id")
b = pd.read_parquet(post).set_index("id")
d = a.join(b[["minutes"]], rsuffix="_post")
d["m13"] = d["minutes_post"] - d["minutes"]
d["level"] = [flag_level(s, c) for s, c in zip(d["status"], d["chance_of_playing_next_round"], strict=True)]
d = d[d["minutes"] > 0]  # players with minutes this season
res = {"pre_snapshot": os.path.basename(pre), "post_snapshot": os.path.basename(post), "players": int(len(d)), "levels": {}}
for lv, g in d.groupby("level"):
    n = len(g)
    z0, z60 = int((g["m13"] <= 0).sum()), int((g["m13"] >= 60).sum())
    w = lambda k, n=n: [round(float(x), 3) for x in ((k + 1.92) / (n + 3.84) - 1.96 * np.sqrt(k * (n - k) / n + 0.96) / (n + 3.84), (k + 1.92) / (n + 3.84) + 1.96 * np.sqrt(k * (n - k) / n + 0.96) / (n + 3.84))]  # noqa: E731
    res["levels"][lv] = {"n": n, "zero_minutes": z0, "zero_share": round(z0 / n, 3), "zero_ci95": w(z0), "sixty_plus": z60, "sixty_share": round(z60 / n, 3), "sixty_ci95": w(z60)}
os.makedirs("docs/v7/stage7", exist_ok=True)
json.dump(res, open("docs/v7/stage7/u_gw13_flags.json", "w"), indent=1)
print(json.dumps(res, indent=1))
