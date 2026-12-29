"""(i) w_hat (structural|ridge) by expected-minutes bin (in-sample, descriptive; NOT a proposal to tune); (ii) the live candidate-scoring set (control,d4,avg,cons3) as ONE fixed linear blend:
effective weights and its historical analogue vs control (E sample); (iii) forecast-disagreement variance as an upper bound on ensemble value."""
import numpy as np, pandas as pd
from d_lib import *
pd.set_option("display.width", 250)
F = load(); E = pd.read_parquet(SCR / "E.parquet"); rng = np.random.default_rng(33)
F["xm"] = pd.cut(F.c_xmins / F.nfix.clip(lower=1), [-1, 15, 45, 70, 200], labels=["xmins<=15", "15-45", "45-70", ">70"]).astype(str)
rows = []
for b, g in F.groupby("xm"):
    num = ((g.actual - g.ridge) * (g.structural - g.ridge)).groupby(g.cl).sum(); den = ((g.structural - g.ridge) ** 2).groupby(g.cl).sum()
    n = num.to_numpy(); d = den.to_numpy(); pt = n.sum() / d.sum()
    bs = [n[ii].sum() / d[ii].sum() for ii in (rng.integers(0, len(n), len(n)) for _ in range(1000))]
    rows.append(dict(xmins_bin=b, n=len(g), w_hat=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
pd.DataFrame(rows).to_csv(OUT / "d07b_blend_weight_by_xmins.csv", index=False); print(pd.DataFrame(rows).round(3).to_string(index=False))
# score blend
E["scoreblend"] = (E.control + E.d4 + E.avg + E.cons3) / 4
w = dict(structural=0.25 * (0.5 + 0.25 + 0.5 / 1 * 0) )   # placeholder (explicit calc below)
# effective weights on (structural, ridge, D4-stacked-ridge): control=.5s+.5r ; d4=.5s+.5q ; avg=(control+d4)/2 ; cons3=(control+d4+r)/3
s = 0.25 * (0.5 + 0.5 + 0.5 * (0.5 + 0.5) + (0.5 + 0.5) / 3); r = 0.25 * (0.5 + 0 + 0.5 * 0.5 + (0.5 + 1) / 3); q = 0.25 * (0 + 0.5 + 0.5 * 0.5 + 0.5 / 3)
print("effective weights of the 4-engine scoring set: structural %.4f ridge %.4f D4-ridge %.4f (sum %.4f)" % (s, r, q, s + r + q))
for lname, sub in [("lead0", E[E.lead == 0]), ("all", E)]:
    d = ((sub.actual - sub.scoreblend) ** 2 - (sub.actual - sub.control) ** 2).groupby(sub.cl).agg(["sum", "count"]); pt = d["sum"].sum() / d["count"].sum()
    bs = [d["sum"].to_numpy()[ii].sum() / d["count"].to_numpy()[ii].sum() for ii in (rng.integers(0, len(d), len(d)) for _ in range(1000))]
    print(lname, "scoreblend minus control dMSE", round(pt, 4), np.round(np.percentile(bs, [2.5, 97.5]), 4), "RMSE", np.sqrt(((sub.actual - sub.scoreblend) ** 2).mean()), np.sqrt(((sub.actual - sub.control) ** 2).mean()))
# disagreement variance as a bound
P6 = ["structural", "ridge", "ridge_plus", "hybrid", "ppmin", "fixture_ppg"]
vm = F[P6].var(1, ddof=0).mean(); U4 = F[["structural", "ridge", "ens_A1_global", "ens_D4_stacked"]].var(1, ddof=0).mean()
mse = ((F.actual - F.control) ** 2).mean()
print("mean cross-model variance P6 %.4f, units4 %.4f, control MSE %.3f -> disagreement share %.2f%% / %.2f%%" % (vm, U4, mse, 100 * vm / mse, 100 * U4 / mse))
print("actual variance %.3f; R2 of control %.4f" % (F.actual.var(), 1 - mse / F.actual.var()))
