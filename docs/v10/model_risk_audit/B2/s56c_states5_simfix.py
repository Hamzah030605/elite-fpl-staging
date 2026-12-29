"""B2: (1) five-state minutes distribution (none / sub appearance / start<60 / start 60-89 / full 90) realised vs model-implied; (2) does a simple, untuned repair of the point simulator (sd x1.30, skewed shifted-gamma) restore the empirical distribution?"""
import numpy as np, pandas as pd
from pathlib import Path
OUT = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B2")
HERE = Path(__file__).parent
rng = np.random.default_rng(51); log = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)
m = pd.read_parquet(OUT / "m_states2.parquet")
m["sub_act"] = ((m.starts == 0) & (m.minutes > 0)).astype(float); m["st_lt60"] = ((m.starts > 0) & (m.minutes < 60)).astype(float); m["st_6089"] = ((m.starts > 0) & (m.minutes >= 60) & (m.minutes < 90)).astype(float); m["full"] = ((m.starts > 0) & (m.minutes >= 90)).astype(float)
m["none_act"] = (m.minutes == 0).astype(float)
m["sub_mod"] = (m.p_app_m - m.c_p_start_fx).clip(0, 1); m["st_lt60_mod"] = (m.c_p_start_fx - m.c_p60).clip(0, 1); m["st60_mod"] = m.c_p60; m["none_mod"] = 1 - m.p_app_m
m["role"] = pd.cut(m.c_p_start_fx, [-.01, .3, .7, .9, 1.01], labels=["fringe<.3", "rotation .3-.7", "likely .7-.9", "regular>=.9"])
rows = []
for lab, sub in [("ALL", m)] + [(str(r), m[m.role == r]) for r in m.role.cat.categories] + [(f"pos={p}", m[m.pos == p]) for p in ("GK", "DEF", "MID", "FWD")] + [(f"regular>=.9 {p}", m[(m.role == "regular>=.9") & (m.pos == p)]) for p in ("GK", "DEF", "MID", "FWD")]:
    rows.append({"group": lab, "n": len(sub), "none act/model": f"{sub.none_act.mean():.3f}/{sub.none_mod.mean():.3f}", "sub app act/model": f"{sub.sub_act.mean():.3f}/{sub.sub_mod.mean():.3f}", "start<60 act/model": f"{sub.st_lt60.mean():.3f}/{sub.st_lt60_mod.mean():.3f}", "start60+ act/model": f"{(sub.st_6089.mean()+sub.full.mean()):.3f}/{sub.st60_mod.mean():.3f}",
                 "of which full90 (actual)": f"{sub.full.mean():.3f}", "P(60+|start) act/model s60": f"{((sub.st_6089+sub.full).sum()/max(sub.start_y.sum(),1)):.3f}/{(sub.c_p60.sum()/max(sub.c_p_start_fx.sum(),1e-9)):.3f}"})
T = pd.DataFrame(rows); P("### Five-state minutes distribution (model implied: none=1-p_app; sub appearance=p_app-p_start; start<60=p_start-p60; start60+=p60), single-fixture lead 0, 3 seasons\n" + T.to_string(index=False)); T.to_csv(HERE / "s5_five_states.csv", index=False)
# ---- simulator repair test
d = pd.read_parquet(OUT / "s6_rows.parquet"); Xr0 = np.load(OUT / "sim_Xr.npy").astype(float); S = Xr0.shape[1]
d["gwid"] = d.season + "_" + d.t.astype(str); d["ord"] = d.season.map({"2023-24": 0, "2024-25": 100, "2025-26": 200}) + d.t
y = d.pts.to_numpy()
def crps_sorted(Xs, yv):
    mm = Xs.shape[1]; t1 = np.abs(Xs - yv[:, None]).mean(axis=1); w = (2 * np.arange(1, mm + 1) - mm - 1)[None, :]
    return t1 - 0.5 * (2.0 / mm**2) * (w * Xs).sum(axis=1)
U = rng.random((len(d), S)); Z = rng.standard_normal((len(d), S)); Pp = d.Pp.to_numpy()[:, None]; cond = d.cond.to_numpy()[:, None]; sdc = d.sdc.to_numpy()[:, None]
plays = U < Pp
K = 1.30
V1 = np.where(plays, np.maximum(-2.0, cond + K * sdc * Z), 0.0)
mean_g = np.maximum(cond + 2.0, 0.05); sd_g = np.maximum(K * sdc, 0.3); shape = (mean_g / sd_g) ** 2; scale = sd_g**2 / mean_g
G = rng.gamma(shape, scale, size=(len(d), S)) - 2.0
V2 = np.where(plays, G, 0.0)
variants = {"current BB-study normal": Xr0, "normal, sd x1.30": np.rint(V1), "shifted-gamma (skewed), sd x1.30": np.rint(V2)}
# out-of-sample mask as before (>=12 earlier GWs) and empirical baseline crps from s6 log not stored: recompute baseline simply by rows' cell, strictly earlier blocks
d["blk"] = d.ord // 4; cr_b = np.full(len(d), np.nan)
for blk in sorted(d.blk.unique()):
    te = np.where(d.blk == blk)[0]; tr = d[d.ord < blk * 4]
    if tr.gwid.nunique() < 12: continue
    ed = {p: np.quantile(tr[tr.element_type == p].mu, np.linspace(0, 1, 11)[1:-1]) for p in (1, 2, 3, 4)}
    trc = tr.element_type.astype(int).astype(str) + "_" + np.array([np.searchsorted(ed[p], v) for p, v in zip(tr.element_type, tr.mu)]).astype(str)
    smp = {c: np.sort(g.pts.to_numpy()) for c, g in tr.groupby(trc)}; cs = {c: np.concatenate([[0], np.cumsum(v)]) for c, v in smp.items()}
    eE = {c: (2.0 / len(v) ** 2) * ((2 * np.arange(1, len(v) + 1) - len(v) - 1) * v).sum() for c, v in smp.items()}
    for i in te:
        p = int(d.element_type.iat[i]); c = f"{p}_{np.searchsorted(ed[p], d.mu.iat[i])}"; v, cu = smp[c], cs[c]; mm = len(v); yy = y[i]
        k = np.searchsorted(v, yy); cr_b[i] = ((k * yy - cu[k]) + ((cu[mm] - cu[k]) - (mm - k) * yy)) / mm - 0.5 * eE[c]
valid = ~np.isnan(cr_b); blocks = d.gwid.to_numpy(); ub = np.unique(blocks); idxs = {b: np.where((blocks == b) & valid)[0] for b in ub}
P(f"\n### Simulator repair test on {valid.sum()} out-of-sample rows (the x1.30 comes from the squad-total ratio 1.30 measured on the SAME data, so this is an illustration of direction, not a validated fix)")
rows = []
for nm, Vv in variants.items():
    cr = crps_sorted(np.sort(Vv, axis=1), y)
    r = []
    for _ in range(200):
        pk = rng.choice(ub, len(ub)); ii = np.concatenate([idxs[b] for b in pk]); r.append((cr[ii] - cr_b[ii]).mean())
    sdv = Vv.std(); lo = (Vv < y[:, None]).mean(axis=1); hi = (Vv <= y[:, None]).mean(axis=1); pit = lo + rng.random(len(y)) * (hi - lo)
    cov = [float(((pit > (1 - l) / 2) & (pit < 1 - (1 - l) / 2))[valid].mean()) for l in (.5, .8, .9)]
    rows.append({"simulator": nm, "mean CRPS": cr[valid].mean(), "baseline CRPS": cr_b[valid].mean(), "paired diff vs baseline [95%]": f"{np.mean(r):+.4f} [{np.percentile(r,2.5):+.4f},{np.percentile(r,97.5):+.4f}]", "pooled sd (emp 2.89)": sdv, "skew (emp 2.16)": float(pd.Series(Vv.ravel()[::7]).skew()), "P(>=10) (emp 0.033)": (Vv >= 10).mean(), "P(<0) (emp 0.008)": (Vv < 0).mean(), "cov50/80/90": "/".join(f"{c:.3f}" for c in cov)})
Rt = pd.DataFrame(rows).round(4); P(Rt.to_string(index=False)); Rt.to_csv(HERE / "s6_simulator_repair_illustration.csv", index=False)
(HERE / "s56c_log.txt").write_text("\n".join(log))
