#!/usr/bin/env python3
"""G1 part 4: STOP-rule sensitivity to the candidate pool (regular starters only vs inclusive) and to hits (no-hit plans only). M=300 search, 25 decisions per origin gameweek."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import g1_calibration as G
import g1_stop_rule as SR

if __name__ == "__main__":
    rows = []
    for label, xmin, smax in (("regulars (xmins>=60), hits allowed", 60, 3), ("inclusive (xmins>=25), hits allowed", 25, 3), ("regulars, single swaps only (no hits)", 60, 1), ("inclusive, single swaps only (no hits)", 25, 1)):
        G.XMIN, SR.SMAX = xmin, smax
        D = SR.build(300, n_dec_per_block=25)
        T = SR.decision_table(D)
        T["stop"] = T.stop.astype(int)
        b = SR.agg(T, "stop", ["win_top1", "adv_top1", "adv_mean3", "fc_mean3"])
        r = SR.agg(D, "cat", ["win", "P"])
        for lv in (0, 1):
            g = b[b.stop == lv].set_index("stat")
            rows.append({"pool": label, "stop": lv, "n_decisions": int(g.n.iloc[0]), "fc_gap_mean3": g.loc["fc_mean3", "mean"], "realised_adv_top1": g.loc["adv_top1", "mean"], "lo": g.loc["adv_top1", "lo"], "hi": g.loc["adv_top1", "hi"],
                         "realised_adv_mean3": g.loc["adv_mean3", "mean"], "lo3": g.loc["adv_mean3", "lo"], "hi3": g.loc["adv_mean3", "hi"], "win_top1": g.loc["win_top1", "mean"], "wlo": g.loc["win_top1", "lo"], "whi": g.loc["win_top1", "hi"]})
        for c in ("indistinguishable", "lean", "clear"):
            g = r[r.cat == c].set_index("stat")
            rows.append({"pool": label, "stop": f"row:{c}", "n_decisions": int(g.n.iloc[0]), "realised_adv_top1": np.nan, "win_top1": g.loc["win", "mean"], "wlo": g.loc["win", "lo"], "whi": g.loc["win", "hi"], "fc_gap_mean3": g.loc["P", "mean"]})
        print(label, flush=True)
    out = pd.DataFrame(rows)
    out.round(3).to_csv(G.OUT / "stop_rule_sensitivity.csv", index=False)
    print(out.round(3).to_string(index=False))
