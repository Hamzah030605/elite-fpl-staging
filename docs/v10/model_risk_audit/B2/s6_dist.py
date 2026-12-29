"""B2 Section 6: does the decision system's per-player point simulator (gw18_bb_study draw: P(play)=calibrated(c_xmins); points|play ~ N(mu/P, sd_c) floored at -2; independent players;
sd = sqrt(xp_var) from models/xp.py) reproduce the empirical distribution of FPL points? Walk-forward lead-0 forecasts, 3 seasons, single-fixture matched rows only."""
import numpy as np, pandas as pd
from pathlib import Path
from scipy import stats
OUT = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B2")
HERE = Path(__file__).parent
ROOT = Path.home() / "elite-fpl-staging-2" / "data"
rng = np.random.default_rng(21)
log = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)
S = 300
d = pd.read_parquet(OUT / "base.parquet")
d = d[d.matched & (d.n == 1) & (d.nfix == 1)].copy().reset_index(drop=True)
d["gwid"] = d.season + "_" + d.t.astype(str)
d["ord"] = d.season.map({"2023-24": 0, "2024-25": 100, "2025-26": 200}) + d.t
# ---- reconstruct the engine's sd (xp_var, models/xp.py line ~411)
GP = d.element_type.map({1: 10.0, 2: 6.0, 3: 5.0, 4: 4.0}); CSP = d.element_type.map({1: 4.0, 2: 4.0, 3: 1.0, 4: 0.0})
p_app = d.p_app_m.clip(lower=1e-6); p_dc = np.where(d.element_type == 1, 0.0, d.c_pts_dc / (2 * p_app)).clip(0, 1)
var = GP**2 * d.c_xg + 9 * d.c_xa + CSP**2 * d.c_p60 * d.c_p_cs * (1 - d.c_p60 * d.c_p_cs) + 4 * p_app * p_dc * (1 - p_app * p_dc) + 2.0 * d.c_pts_bonus.clip(lower=0) + 4 * d.c_p60 * (1 - d.c_p60)
d["sd_eng"] = np.sqrt(var)
d["mu"] = d.control.clip(lower=0)
# P(play) map exactly as AutoSub (archive stage2_frame)
arch = pd.read_parquet(ROOT / "processed/v2/stage2_frame.parquet", columns=["k", "t", "c_xmins", "actual_minutes", "element_type"])
s_ = arch[(arch.k == arch.t) & (arch.k >= 6) & arch.c_xmins.notna() & arch.actual_minutes.notna()].copy()
edges = [0, 2, 5, 10, 20, 30, 40, 50, 60, 70, 75, 80, 85, 200]
s_["b"] = pd.cut(s_.c_xmins, edges, include_lowest=True); s_["gk"] = s_.element_type == 1
cal = {g: s_[s_.gk == g].groupby("b", observed=True).agg(x=("c_xmins", "mean"), p=("actual_minutes", lambda v: (v > 0).mean())) for g in (True, False)}
pp = lambda x, gk: np.interp(x, cal[gk].x.values, np.maximum.accumulate(cal[gk].p.values))
d["Pp"] = np.where(d.element_type == 1, pp(d.c_xmins.to_numpy(), True), pp(d.c_xmins.to_numpy(), False)).clip(0.02, 1)
d["cond"] = d.mu / d.Pp
d["sdc"] = np.sqrt(np.maximum(0.5, (d.sd_eng**2 + d.mu**2) / d.Pp - d.cond**2))
P(f"## Section 6: n={len(d)} single-fixture matched player-weeks, {d.gwid.nunique()} gameweek blocks, {S} simulated draws per row; BB-study draw replicated from scripts/v10/gw18_bb_study.py draw()")
# check reconstruction of sd vs live engine relation
P("Reconstruction check of engine sd (xp_var): backtest rows by control bin vs live GW17 engines.parquet (n=5,2xx single-fixture rows):")
bins = [0, .25, .5, 1, 1.5, 2, 3, 4, 8]
e = pd.read_parquet("/Users/malikyousufadem/elite-fpl-ledger/engine/GW17/20261226T054706Z-3465/engines.parquet"); e = e[e.nfix == 1]
a = d.groupby(pd.cut(d.mu, bins), observed=True).sd_eng.mean(); b = e.groupby(pd.cut(e.control, bins), observed=True).sd.mean(); c = d.groupby(pd.cut(d.mu, bins), observed=True).pts.std()
P(pd.DataFrame({"sd_eng reconstructed (backtest)": a, "sd_eng live GW17": b, "empirical sd of actual points": c}).round(2).to_string())
# ---- simulate
U = rng.random((len(d), S)); Z = rng.standard_normal((len(d), S))
X = np.where(U < d.Pp.to_numpy()[:, None], np.maximum(-2.0, d.cond.to_numpy()[:, None] + d.sdc.to_numpy()[:, None] * Z), 0.0)
Xr = np.rint(X)
np.save(OUT / "sim_Xr.npy", Xr.astype(np.int8))
y = d.pts.to_numpy()
# ---- group-level distribution comparison
d["pband"] = pd.cut(d.price, [0, 4.5, 5.5, 7, 9, 20], labels=["<=4.5", "4.5-5.5", "5.5-7", "7-9", ">9"])
d["xdec"] = pd.qcut(d.mu.rank(method="first"), 10, labels=False)
d["role"] = pd.cut(d.c_p_start_fx, [-.01, .3, .7, .9, 1.01], labels=["fringe<.3", "rotation .3-.7", "likely .7-.9", "regular>=.9"])
def stats_emp(v):
    return {"mean": v.mean(), "sd": v.std(), "skew": stats.skew(v), "P(0)": (v == 0).mean(), "P(<0)": (v < 0).mean(), "P(<=2)": (v <= 2).mean(), "P(>=5)": (v >= 5).mean(), "P(>=10)": (v >= 10).mean(), "P(>=13)": (v >= 13).mean()}
def stats_sim(M, w=None):
    v = M.ravel()
    return {"mean": v.mean(), "sd": v.std(), "skew": stats.skew(v), "P(0)": (v == 0).mean(), "P(<0)": (v < 0).mean(), "P(<=2)": (v <= 2).mean(), "P(>=5)": (v >= 5).mean(), "P(>=10)": (v >= 10).mean(), "P(>=13)": (v >= 13).mean()}
rows = []
for key in (None, "pos", "pband", "xdec", "role"):
    groups = [("ALL", np.ones(len(d), bool))] if key is None else [(f"{key}={g}", (d[key] == g).to_numpy()) for g in sorted(d[key].dropna().unique(), key=str)]
    for lab, msk in groups:
        es, ss = stats_emp(y[msk]), stats_sim(Xr[msk])
        for k in es:
            rows.append({"group": lab, "stat": k, "empirical": es[k], "simulated": ss[k], "sim-emp": ss[k] - es[k], "n": int(msk.sum())})
G = pd.DataFrame(rows)
W = G.pivot_table(index="group", columns="stat", values=["empirical", "simulated"], sort=False).round(3)
G.round(4).to_csv(HERE / "s6_marginals_by_group.csv", index=False)
for stat in ("mean", "sd", "skew", "P(0)", "P(<0)", "P(>=10)", "P(>=13)"):
    t = G[G.stat == stat].set_index("group")[["empirical", "simulated", "sim-emp", "n"]].round(3)
    P(f"\n[{stat}] empirical vs simulated pooled marginal by group:\n" + t.to_string())
# ---- proper scores: CRPS, binary Brier/logloss, PIT coverage vs empirical-cell baseline (strictly earlier data)
def crps_sorted(Xs, yv):
    """Xs: (n, m) sorted along axis 1; yv: (n,)"""
    m = Xs.shape[1]
    t1 = np.abs(Xs - yv[:, None]).mean(axis=1)
    w = (2 * np.arange(1, m + 1) - m - 1)[None, :]
    t2 = (2.0 / m**2) * (w * Xs).sum(axis=1)
    return t1 - 0.5 * t2
Xs = np.sort(Xr, axis=1).astype(float)
crps_sim = crps_sorted(Xs, y)
# baseline: expanding-window empirical distribution of actual points in cell (position x decile of control within position), blocks of 4 GWs, evaluation from ord>=12
d["blk"] = d.ord // 4
cr_b = np.full(len(d), np.nan); pit_b = np.full(len(d), np.nan)
ev = {k: np.full(len(d), np.nan) for k in ("hb", "zb", "nb", "bb")}
for blk in sorted(d.blk.unique()):
    te = d.index[d.blk == blk]; tr = d[d.ord < blk * 4]
    if (d.loc[te].ord.min() % 100) < 8 and False: continue
    if tr.gwid.nunique() < 12: continue
    # cells
    edges_pos = {p: np.quantile(tr[tr.element_type == p].mu, np.linspace(0, 1, 11)[1:-1]) for p in (1, 2, 3, 4)}
    tr_cell = tr.element_type.astype(int).astype(str) + "_" + np.array([np.searchsorted(edges_pos[p], v) for p, v in zip(tr.element_type, tr.mu)]).astype(str)
    samples = {c: np.sort(g.pts.to_numpy()) for c, g in tr.groupby(tr_cell)}
    cs = {c: np.concatenate([[0], np.cumsum(v)]) for c, v in samples.items()}
    ed = {c: (2.0 / len(v) ** 2) * ((2 * np.arange(1, len(v) + 1) - len(v) - 1) * v).sum() for c, v in samples.items()}
    for i in te:
        r = d.loc[i]; p = int(r.element_type); c = f"{p}_{np.searchsorted(edges_pos[p], r.mu)}"
        v, cu = samples[c], cs[c]; m_ = len(v); yy = r.pts
        idx = np.searchsorted(v, yy, side="left"); idx2 = np.searchsorted(v, yy, side="right")
        e1 = ((idx * yy - cu[idx]) + ((cu[m_] - cu[idx]) - (m_ - idx) * yy)) / m_
        cr_b[i] = e1 - 0.5 * ed[c]
        lo, hi = idx / m_, idx2 / m_; pit_b[i] = lo + rng.random() * (hi - lo)
        ev["hb"][i] = (v >= 10).mean(); ev["zb"][i] = (v == 0).mean(); ev["nb"][i] = (v < 0).mean(); ev["bb"][i] = (v <= 2).mean()
valid = ~np.isnan(cr_b)
P(f"\n### Proper scores on {valid.sum()} out-of-sample rows (baseline = empirical points distribution of the same position x control-forecast decile from strictly earlier gameweeks; needs >=12 earlier GWs)")
# PIT of simulation
lo = (Xr < y[:, None]).mean(axis=1); hi = (Xr <= y[:, None]).mean(axis=1); pit_s = lo + rng.random(len(d)) * (hi - lo)
def cover(pit, lev): a = (1 - lev) / 2; return float(((pit > a) & (pit < 1 - a)).mean())
blocks = d.gwid.to_numpy(); ub = np.unique(blocks)
def bootmean(v, mask, B=400):
    idx = {b: np.where((blocks == b) & mask)[0] for b in ub}
    r = []
    for _ in range(B):
        pick = rng.choice(ub, len(ub)); ii = np.concatenate([idx[b] for b in pick]); r.append(np.nanmean(v[ii]))
    return np.mean(v[mask]), np.percentile(r, 2.5), np.percentile(r, 97.5)
mm, lo_, hi_ = bootmean(crps_sim - cr_b, valid)
P(f"mean CRPS: simulator {crps_sim[valid].mean():.4f}; empirical-cell baseline {cr_b[valid].mean():.4f}; paired difference (sim - baseline) {mm:+.4f} [{lo_:+.4f},{hi_:+.4f}]  (positive = simulator worse)")
# CRPS skill by position
for pname, p in (("GK", 1), ("DEF", 2), ("MID", 3), ("FWD", 4)):
    mk = valid & (d.element_type.to_numpy() == p); mm, lo_, hi_ = bootmean(crps_sim - cr_b, mk, 200)
    P(f"   {pname}: CRPS sim {crps_sim[mk].mean():.4f} vs baseline {cr_b[mk].mean():.4f}: diff {mm:+.4f} [{lo_:+.4f},{hi_:+.4f}] n={mk.sum()}")
P("central-interval coverage (nominal 50/80/90) on the same rows: simulator " + "/".join(f"{cover(pit_s[valid], l):.3f}" for l in (.5, .8, .9)) + "; baseline " + "/".join(f"{cover(pit_b[valid], l):.3f}" for l in (.5, .8, .9)))
P("PIT deciles (share in each tenth; uniform=0.10): simulator " + " ".join(f"{x:.3f}" for x in np.histogram(pit_s[valid], bins=10, range=(0, 1))[0] / valid.sum()) + "\n                                                    baseline  " + " ".join(f"{x:.3f}" for x in np.histogram(pit_b[valid], bins=10, range=(0, 1))[0] / valid.sum()))
# binary events
sim_p = {"haul>=10": (Xr >= 10).mean(axis=1), "zero(==0)": (Xr == 0).mean(axis=1), "negative(<0)": (Xr < 0).mean(axis=1), "blank(<=2)": (Xr <= 2).mean(axis=1)}
act = {"haul>=10": (y >= 10), "zero(==0)": (y == 0), "negative(<0)": (y < 0), "blank(<=2)": (y <= 2)}
bas = {"haul>=10": ev["hb"], "zero(==0)": ev["zb"], "negative(<0)": ev["nb"], "blank(<=2)": ev["bb"]}
brows = []
def ll(p, a): p = np.clip(p, 1e-3, 1 - 1e-3); return -(a * np.log(p) + (1 - a) * np.log(1 - p))
for k in sim_p:
    a = act[k].astype(float)
    bs_s, bs_b = (sim_p[k] - a) ** 2, (bas[k] - a) ** 2
    lls, llb = ll(sim_p[k], a), ll(np.where(np.isnan(bas[k]), .5, bas[k]), a)
    m1 = bootmean(bs_s - bs_b, valid, 200); m2 = bootmean(lls - llb, valid, 200)
    brows.append({"event": k, "base_rate": a[valid].mean(), "mean_p_sim": sim_p[k][valid].mean(), "mean_p_baseline": bas[k][valid].mean(), "Brier_sim": bs_s[valid].mean(), "Brier_base": bs_b[valid].mean(), "dBrier [95%]": f"{m1[0]:+.4f} [{m1[1]:+.4f},{m1[2]:+.4f}]", "dLogLoss [95%]": f"{m2[0]:+.4f} [{m2[1]:+.4f},{m2[2]:+.4f}]"})
Bt = pd.DataFrame(brows).round(4); P("\nBinary-event scores (paired difference sim - baseline, negative = simulator better):\n" + Bt.to_string(index=False)); Bt.to_csv(HERE / "s6_binary_scores.csv", index=False)
# reliability of P(haul)
d["p_haul_sim"] = sim_p["haul>=10"]; d["haul"] = act["haul>=10"].astype(float)
rb = d[valid].groupby(pd.qcut(d[valid].p_haul_sim, 10, duplicates="drop"), observed=True).agg(p=("p_haul_sim", "mean"), act=("haul", "mean"), n=("haul", "size")).round(4)
P("Reliability of simulated P(haul >= 10) by decile:\n" + rb.to_string())
d["p_zero_sim"] = sim_p["zero(==0)"]; d["zero"] = act["zero(==0)"].astype(float)
rb = d[valid].groupby(pd.qcut(d[valid].p_zero_sim, 8, duplicates="drop"), observed=True).agg(p=("p_zero_sim", "mean"), act=("zero", "mean"), n=("zero", "size")).round(4)
P("Reliability of simulated P(points == 0) by group:\n" + rb.to_string())
(HERE / "s6_log_a.txt").write_text("\n".join(log))
d[["season", "t", "gwid", "player_id", "team", "fixture", "opp", "element_type", "pts", "mu", "sd_eng", "Pp", "cond", "sdc", "price", "c_p_start_fx", "minutes", "control", "structural", "home", "c_xmins", "y0"] if "y0" in d else ["season", "t", "gwid", "player_id", "team", "fixture", "opp", "element_type", "pts", "mu", "sd_eng", "Pp", "cond", "sdc", "price", "c_p_start_fx", "minutes", "control", "structural", "home", "c_xmins"]].to_parquet(OUT / "s6_rows.parquet")
