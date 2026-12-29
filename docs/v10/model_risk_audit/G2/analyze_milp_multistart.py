#!/usr/bin/env python3
import glob, numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
import analyze as A
rows = []
for f in glob.glob(str(A.SCR / "milpms_*.parquet")):
    d = pd.read_parquet(f); rows.append(d[["season", "config", "gw", "points", "hits", "transfers", "start"]])
for f in glob.glob(str(A.SCR / "milp_*_20*.parquet")):
    d = pd.read_parquet(f)
    if d.config.iloc[0] in ("ctrl_H3", "ctrl_H3_noFT", "ctrl_H3_ft3", "ctrl_H1", "ctrlmkt_H3", "ppg_H3"):
        d["start"] = 3; rows.append(d[["season", "config", "gw", "points", "hits", "transfers", "start"]])
D = pd.concat(rows)
cell = D.groupby(["season", "gw", "config"]).points.mean().unstack().dropna()
base = "ctrl_H3"; out = []
for b in [c for c in cell.columns if c != base]:
    d = (cell[b] - cell[base]); m, lo, hi, p, _ = A.boot_mean(d)
    ps = {}
    for s in (3, 10, 17, 24):
        x = D[(D.config == b) & (D.start == s)].set_index(["season", "gw"]).points; y = D[(D.config == base) & (D.start == s)].set_index(["season", "gw"]).points
        ps[s] = round(float((x - y).dropna().mean()), 2) if len(x) else None
    out.append({"variant_minus_ctrl_H3": b, "diff_per_gw": m, "lo": lo, "hi": hi, "p": p, "per_start_path": ps, "per_season": {s: round(float(d.xs(s).mean()), 2) for s in A.SEASONS}, "hits_total": int(D[D.config == b].hits.sum()), "n_paths": D[D.config == b].groupby(["season", "start"]).ngroups})
R = pd.DataFrame(out); R["p_holm"] = A.holm(R.p.values); R.round(3).to_csv(A.OUT / "multistart_milp_comparisons.csv", index=False)
txt = ["MILP (HiGHS, H1/H3), 4 start states per season (GW3,10,17,24), cells averaged over available starts (n_cells=%d). variant minus ctrl_H3." % len(cell), R.drop(columns=["p"]).round(2).to_string(index=False), "mean pts/GW (cells):", cell.mean().round(2).sort_values(ascending=False).to_string()]
(A.OUT / "multistart_milp_output.txt").write_text("\n".join(txt)); print("\n".join(txt))
