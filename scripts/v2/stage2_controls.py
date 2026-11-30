"""Build the controls for Stage 2 and prove they replicate the Stage 1 archive (which replicates production's recipe).

Writes data/processed/v2/stage2_frame_controls.parquet and docs/v2/stage2/controls_replication.json.
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.experiments import common as C
from elitefpl.experiments.runner import OUT


def main() -> int:
    t0 = time.time()
    df = C.load(refresh=True)
    old = pd.read_parquet(config.PROCESSED_DIR / "v2" / "forecasts_v2.parquet")
    keys = ["season", "k", "t", "player_id"]
    m = df.merge(old[[*keys, "structural", "ridge", "ensemble", "naive_ppg", "shrunk_ppg", "recent_ppg", "fixture_ppg", "actual"]], on=keys, suffixes=("", "_s1"))
    rep = {"rows_matched": int(len(m)), "rows_new_frame": int(len(df)), "rows_stage1": int(len(old))}
    for c in ["actual", "structural", "ridge", "ensemble", "naive_ppg", "shrunk_ppg", "recent_ppg", "fixture_ppg"]:
        a, b = m[c].to_numpy(float), m[f"{c}_s1"].to_numpy(float)
        ok = ~(np.isnan(a) | np.isnan(b))
        rep[c] = {"max_abs_diff": float(np.abs(a[ok] - b[ok]).max()), "nan_mismatch_rows": int((np.isnan(a) != np.isnan(b)).sum()), "compared": int(ok.sum())}
    rep["seconds"] = round(time.time() - t0, 1)
    rep["rows_by_split"] = {"dev": int(C.dev_mask(df).sum()), "holdout": int(C.holdout_mask(df).sum())}
    rep["gameweeks_by_split"] = {"dev": int(df[C.dev_mask(df)].groupby(["season", "k"]).ngroups), "holdout": int(df[C.holdout_mask(df)].groupby(["season", "k"]).ngroups)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "controls_replication.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
