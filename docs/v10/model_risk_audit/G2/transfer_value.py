#!/usr/bin/env python3
"""G2: realised value of each simulated transfer (are we making too many transfers?).
For each transfer (out i -> in j) made at GW k by a simulated policy: forecast gain = sum_{w<5}(ctrl_fc[j]-ctrl_fc[i]) at origin k;
realised gain = sum_{w<5}(actual pts[j]-actual pts[i]) (raw player points over weeks k..k+4, truncated at 38). Hit cost 4 per hit is added
at the GW level. Compared with the production's implicit break-even: a banked free transfer is valued ~1.5-2.0 pts, a hit costs 4.
Clustered bootstrap over (season, gw)."""
import glob, sys, warnings, json
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
import greedy_sim as g
SCR, OUT = g.SCR, Path(__file__).parent
rng = np.random.default_rng(7)
fc = g.load_fc()
res = []
for s in g.SEASONS:
    ctx = g.Ctx(s, fc, ["ctrl"])
    for pol, f in [("G_pipe_H5", SCR / f"greedy_{s}.parquet"), ("MILP_ctrl_H5", SCR / f"milp_ctrl_H5_{s}.parquet"), ("MILP_ctrl_H3", SCR / f"milp_ctrl_H3_{s}.parquet"),
                   ("MILP_ctrl_H3_noFT", SCR / f"milp_ctrl_H3_noFT_{s}.parquet"), ("S2_roll_forced_only_fcCap", SCR / f"greedy_{s}.parquet")]:
        d = pd.read_parquet(f)
        if "policy" in d.columns:
            d = d[d.policy == pol]
        for r in d.itertuples():
            ins, outs, k = list(r.ins), list(r.outs), r.gw
            hits = r.hits
            for n, (i, j) in enumerate(zip(outs, ins), 1):
                ws = [w for w in range(k, min(k + 5, 39))]
                fgain = sum(ctx.F["ctrl"][k][w - k][j] - ctx.F["ctrl"][k][w - k][i] for w in ws)
                rgain = sum(ctx.pts[w][j] - ctx.pts[w][i] for w in ws)
                res.append({"policy": pol, "season": s, "gw": k, "n_in_week": n, "n_week_total": len(ins), "hits_week": hits, "fgain5": fgain, "rgain5": rgain,
                            "is_hit_transfer": n > r.ft if hasattr(r, "ft") else np.nan})
D = pd.DataFrame(res); D.to_csv(OUT / "transfer_value_rows.csv", index=False)
def cb(x, key=("season", "gw")):
    cl = x.groupby(list(key))[["fgain5", "rgain5"]].sum().reset_index(); n = len(x)
    # cluster bootstrap of mean per transfer
    idx = [rng.integers(0, len(cl), len(cl)) for _ in range(3000)]
    cnt = x.groupby(list(key)).size().values
    f, r = cl.fgain5.values, cl.rgain5.values
    m = [(r[i].sum() / cnt[i].sum()) for i in idx]
    return r.sum() / cnt.sum(), np.percentile(m, 2.5), np.percentile(m, 97.5)
lines = []
for pol in D.policy.unique():
    x = D[D.policy == pol]
    mr, lo, hi = cb(x)
    lines.append(f"{pol}: n_transfers={len(x)} mean forecast 5-wk gain {x.fgain5.mean():+.2f}, mean realised raw-points gain {mr:+.2f} [{lo:+.2f},{hi:+.2f}] (realisation ratio {x.rgain5.mean()/x.fgain5.mean():.2f})")
    for lab, sub in [("1st transfer of week", x[x.n_in_week == 1]), ("2nd+ transfer of week", x[x.n_in_week >= 2]),
                     ("fgain5<2", x[x.fgain5 < 2]), ("2<=fgain5<4", x[(x.fgain5 >= 2) & (x.fgain5 < 4)]), ("fgain5>=4", x[x.fgain5 >= 4])]:
        if len(sub) >= 5:
            m, l, h = cb(sub)
            lines.append(f"    {lab}: n={len(sub)} forecast {sub.fgain5.mean():+.2f} realised {m:+.2f} [{l:+.2f},{h:+.2f}]")
(OUT / "transfer_value.txt").write_text("\n".join(lines)); print("\n".join(lines))
