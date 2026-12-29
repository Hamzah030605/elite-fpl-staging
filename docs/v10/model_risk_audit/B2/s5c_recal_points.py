"""B2 Section 5 (cont.): walk-forward minutes-state recalibration pushed through the points model (comparator to M1, which is in-sample on this backtest), and a corrected captain-pair independence test."""
import numpy as np, pandas as pd
from pathlib import Path
from sklearn.linear_model import LogisticRegression
OUT = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B2")
HERE = Path(__file__).parent
rng = np.random.default_rng(41); log = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)
m = pd.read_parquet(OUT / "m_states2.parquet")
lg = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))
sg = lambda x: 1 / (1 + np.exp(-x))
SEAS = ["2023-24", "2024-25", "2025-26"]
parts = []
for te in ("2024-25", "2025-26"):
    tr = m[m.season.isin(SEAS[:SEAS.index(te)])]; t = m[m.season == te].copy()
    f = LogisticRegression(C=1e6, max_iter=500).fit(lg(tr.c_p_start_fx.clip(0, 1)).to_numpy().reshape(-1, 1), tr.start_y.to_numpy())
    a, b = f.intercept_[0], f.coef_[0][0]
    mu = tr.groupby(["pos", "st3"]).pts.mean().unstack()
    mu_arr = np.column_stack([t.pos.map(mu[s]).to_numpy() for s in (0, 1, 2)])
    p = t.c_p_start_fx.clip(0.0, 1.0).to_numpy(); p2 = sg(a + b * lg(p))
    qsub = ((t.p_app_m.to_numpy() - p) / np.maximum(1 - p, 1e-3)).clip(0, 1)
    scale = np.where(p > 0.02, p2 / np.maximum(p, 1e-3), 1.0)
    m2 = np.minimum(t.c_p60.to_numpy() * scale, p2)
    papp2 = np.minimum(p2 + (1 - p2) * qsub, 1.0); m1 = np.clip(papp2 - m2, 0, 1); m0 = 1 - papp2
    delta = (m0 - t.m0.to_numpy()) * mu_arr[:, 0] + (m1 - t.m1.to_numpy()) * mu_arr[:, 1] + (m2 - t.m2.to_numpy()) * mu_arr[:, 2]
    t["struct2"] = t.structural + delta
    ridge = t.ridge.where(t.ridge.notna(), t.structural)
    t["control2"] = np.where(t.ridge.notna(), 0.5 * t.struct2 + 0.5 * t.ridge, t.struct2)
    t["a_b"] = f"{a:+.3f}+{b:.3f}x"; parts.append(t)
    P(f"{te}: recalibration fitted on {SEAS[:SEAS.index(te)]}: logit(start)={a:+.3f}+{b:.3f}*logit(p); mean change in start prob {np.mean(p2-p):+.3f}; mean change in structural xP {delta.mean():+.3f}")
T = pd.concat(parts); T["role"] = pd.cut(T.c_p_start_fx, [-.01, .3, .7, .9, 1.01], labels=["fringe<.3", "rotation .3-.7", "likely .7-.9", "regular>=.9"])
P(f"\nOut-of-sample (2024-25, 2025-26; n={len(T)}): effect of correcting the minutes-state distribution (walk-forward recalibration) on the forecast")
def sc(df, c): e = df.pts - df[c]; return {"bias": e.mean(), "RMSE": np.sqrt((e**2).mean()), "MAE": e.abs().mean()}
rows = []
for lab, sub in (("ALL", T),) + tuple((str(r), T[T.role == r]) for r in T.role.cat.categories):
    for c in ("structural", "struct2", "control", "control2"):
        rows.append({"group": lab, "forecast": c, "n": len(sub), **{k: round(v, 4) for k, v in sc(sub, c).items()}})
Rt = pd.DataFrame(rows); P(Rt.pivot(index="group", columns="forecast", values=["bias", "RMSE"]).round(3).to_string()); Rt.to_csv(HERE / "s5_recalibration_effect.csv", index=False)
# paired block-bootstrap of RMSE^2 difference and top-k selection points
T["gwid"] = T.season + "_" + T.t.astype(str); ub = T.gwid.unique(); G = {k: v for k, v in T.groupby("gwid")}
def topk(df, col, k):
    return df.sort_values(col, ascending=False).head(k).pts.sum()
def stat(keys):
    out = {"dMSE_control": 0.0, "n": 0}
    z = pd.concat([G[k] for k in keys])
    mse = ((z.pts - z.control2) ** 2).mean() - ((z.pts - z.control) ** 2).mean()
    t11 = np.mean([topk(G[k], "control2", 11) - topk(G[k], "control", 11) for k in keys])
    t15 = np.mean([topk(G[k], "control2", 15) - topk(G[k], "control", 15) for k in keys])
    c1 = np.mean([G[k].sort_values("control2", ascending=False).pts.iloc[0] - G[k].sort_values("control", ascending=False).pts.iloc[0] for k in keys])
    return np.array([mse, t11, t15, c1])
est = stat(ub); bs = np.array([stat(rng.choice(ub, len(ub))) for _ in range(150)])
for i, nm in enumerate(["MSE(control2)-MSE(control)", "actual points of top-11 by forecast (corrected - current), per GW", "actual points of top-15 (corrected - current), per GW", "captain (top-1) actual points (corrected - current), per GW"]):
    P(f"  {nm}: {est[i]:+.4f} [{np.percentile(bs[:,i],2.5):+.4f},{np.percentile(bs[:,i],97.5):+.4f}] over {len(ub)} GWs")
# selected-player calibration: top-11 per GW by control and by control2
for col in ("control", "control2"):
    sel = pd.concat([v.sort_values(col, ascending=False).head(11) for v in G.values()])
    P(f"  top-11 per GW by {col}: mean forecast {sel[col].mean():.3f}, mean actual {sel.pts.mean():.3f} (bias {sel.pts.mean()-sel[col].mean():+.3f}); share regulars (p>=.9) {(sel.c_p_start_fx>=.9).mean():.2f}")
# ---- captain pair test with observed marginals
P("\n### Captain/vice dependence with the marginals taken from the same population (not from AutoSub's P)")
m["rank_c"] = m.groupby("gwid").control.rank(ascending=False, method="first")
t10 = m[m.rank_c <= 10]; q = t10.y0.mean()
x = t10[["gwid", "team", "player_id", "y0"]]; pr = x.merge(x, on="gwid", suffixes=("_a", "_b")); pr = pr[pr.player_id_a < pr.player_id_b]; pr["same"] = pr.team_a == pr.team_b; pr["j"] = pr.y0_a * pr.y0_b
for lab, g in (("same club", pr[pr.same]), ("different clubs", pr[~pr.same]), ("all", pr)):
    gg = {k: v for k, v in g.groupby("gwid")}; kk = np.array(list(gg.keys()))
    bsr = [(lambda z: z.j.mean())(pd.concat([gg[k] for k in rng.choice(kk, len(kk))])) for _ in range(300)]
    P(f"  top-10 pairs, {lab:15s}: n={len(g)}, P(both absent) {g.j.mean():.5f} [{np.percentile(bsr,2.5):.5f},{np.percentile(bsr,97.5):.5f}] vs independent product of observed marginal {q**2:.5f}; events {int(g.j.sum())}")
t1 = m[m.rank_c == 1]
P(f"  armband holder (top-1 forecast): absent {t1.y0.mean():.3f} ({int(t1.y0.sum())}/{len(t1)} weeks) vs model 1-p_app {t1.m0.mean():.3f}, AutoSub 1-P {(1-t1.P_cal).mean():.3f}; model p_start {t1.c_p_start_fx.mean():.3f} vs actual start {t1.start_y.mean():.3f}")
(HERE / "s5_log_c.txt").write_text("\n".join(log))
