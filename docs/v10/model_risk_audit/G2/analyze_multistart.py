#!/usr/bin/env python3
import numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
import analyze as A
D = pd.read_parquet(A.SCR / "greedy_multistart.parquet")
cell = D.groupby(["season", "gw", "policy"]).points.mean().unstack()  # mean over available starts
nst = D.groupby(["season", "gw"]).start.nunique()
base = "G_pipe_H5"
rows = []
for b in [c for c in cell.columns if c != base]:
    d = (cell[base] - cell[b]).dropna()
    m, lo, hi, p, _ = A.boot_mean(d)
    per_start = {int(s): round(float((D[(D.policy == base) & (D.start == s)].set_index(["season", "gw"]).points - D[(D.policy == b) & (D.start == s)].set_index(["season", "gw"]).points).mean()), 2) for s in (3, 10, 17, 24)}
    rows.append({"baseline_minus": b, "diff_per_gw": m, "lo": lo, "hi": hi, "p": p, "per_start_path": per_start,
                 "per_season": {s: round(float(d.xs(s).mean()), 2) for s in A.SEASONS}})
R = pd.DataFrame(rows); R["p_holm"] = A.holm(R.p.values)
R = R.sort_values("diff_per_gw", ascending=False)
R.round(3).to_csv(A.OUT / "multistart_comparisons.csv", index=False)
txt = ["Greedy family, 4 start states/season (GW3,10,17,24), cells averaged over available starts (n_cells=%d; starts per cell 1-4). Positive = G_pipe_H5 better." % len(cell),
       R.drop(columns=["p"]).round(2).to_string(index=False),
       "mean pts/GW by policy (cell means):", cell.mean().round(2).sort_values(ascending=False).to_string()]
(A.OUT / "multistart_output.txt").write_text("\n".join(txt)); print("\n".join(txt))
