"""Post-hoc decomposition of the Experiment D finalist (no tuning, no new holdout configuration): where does the gain come from?"""
import json

import numpy as np
import pandas as pd

from elitefpl.experiments import common as C
from elitefpl.experiments import runner as R

df = C.load()
p = pd.read_parquet(C.config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")
df = df.merge(p, on=["season", "k", "t", "player_id"], how="left").dropna(subset=["ensemble", "D4_stacked", "ens_D4_stacked"])
df = df[df["lead"] == 0]
df["split"] = np.where(C.holdout_mask(df), "holdout", "dev")
df["pos"] = df["element_type"].map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"})
out = {}


def rm(d, c):
    return float(np.sqrt(((d[c] - d["actual"]) ** 2).mean()))


for name, g in (("by_split_season", df.groupby(["split", "season"])), ("by_position_split", df.groupby(["split", "pos"])), ("by_fixture_count", df.groupby(["split", "nfix"]))):
    rows = []
    for key, d in g:
        rows.append({"group": "/".join(str(x) for x in key), "n": len(d), "rmse_ensemble": rm(d, "ensemble"), "rmse_ens_D4": rm(d, "ens_D4_stacked"), "rmse_D4_standalone": rm(d, "D4_stacked"),
                     "diff_ens_D4_minus_ensemble": rm(d, "ens_D4_stacked") - rm(d, "ensemble")})
    out[name] = rows
    print(name)
    print(pd.DataFrame(rows).round(4).to_string(index=False))
(R.OUT / "expD_decomposition.json").write_text(json.dumps(out, indent=2))
