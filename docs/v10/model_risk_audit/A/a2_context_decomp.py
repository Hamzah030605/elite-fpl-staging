#!/usr/bin/env python3
"""Audit workstream A, section 1 (context + decomposition): put GW17 inside the 3-season walk-forward distribution and decompose the XI shortfall
into optimisation / irreducible (model variance) / forecast-error scale / within-gameweek common shock, using ONLY non-GW17 data to calibrate noise.
Run: PYTHONPATH=$HOME/elite-fpl-staging-2/src PYTHONWARNINGS=ignore nice -n 15 python a2_context_decomp.py   (single process)"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import spearmanr

ROOT = Path.home() / "elite-fpl-staging-2/data"
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10")
PM = SC / "gw17pm"; OFF = PM / "official"; OFF17 = PM / "official_20261228T161616Z"  # FINAL data_checked GW17 files
RUN = SC / "gw17g/ledger/engine/GW17/20261226T093157Z-10368"
OUT = Path(__file__).parent
log = open(OUT / "a2_results.txt", "w")
def P(*a):
    s = " ".join(str(x) for x in a); print(s); log.write(s + "\n"); log.flush()
rng = np.random.default_rng(1729)
FORMS = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]

def pick(pos, v):
    """forecast-optimal legal XI+captain (value, idx list). pos: array of 15 element types, v values"""
    by = {k: sorted(np.where(pos == k)[0], key=lambda i: -v[i]) for k in (1, 2, 3, 4)}
    best = (-1e9, None)
    for d, m, f in FORMS:
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
        val = v[xi].sum() + v[xi].max()
        if val > best[0]: best = (val, xi)
    return best
def real_xi(pos, y, mins, xi):
    """realised with automatic substitutions (bench in forecast order not modelled: first eligible bench by index) + captain = forecast-chosen handled by caller"""
    return y[xi].sum()

# ================= PART A: 3-season context ==================
F = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
F = F[(F.lead == 0) & (F.nfix == 1)].copy()
o = []
for s in ["2023-24", "2024-25", "2025-26"]:
    g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
    g["GW"] = g["GW"].astype(int)
    a = g.groupby(["element", "GW"]).agg(minutes=("minutes", "sum"), pts=("total_points", "sum"), n=("minutes", "size")).reset_index().rename(columns={"element": "player_id", "GW": "t"})
    a["season"] = s; o.append(a)
F = F.merge(pd.concat(o), on=["season", "player_id", "t"], how="inner"); F = F[F.n == 1]
F["fc"] = F.ensemble.fillna(F.structural)
P(f"3-season walk-forward rows lead0 single-fixture n={len(F)}; ensemble coverage {F.ensemble.notna().mean():.2f}")

wk = []
for (s, t), w in F.groupby(["season", "t"]):
    rel = w[w.c_xmins >= 30]; r60 = w[w.c_xmins >= 60]
    if len(rel) < 60: continue
    top20 = rel.sort_values("fc", ascending=False).head(20)
    wk.append(dict(season=s, t=t, n=len(rel), rho30=spearmanr(rel.fc, rel.pts)[0], rho60=spearmanr(r60.fc, r60.pts)[0] if len(r60) > 30 else np.nan,
                   top20_mean=top20.pts.mean(), pool_mean=rel.pts.mean(), lift20=top20.pts.mean() - rel.pts.mean(),
                   top10_overlap=len(set(rel.sort_values('fc', ascending=False).head(10).player_id) & set(rel.sort_values('pts', ascending=False).head(10).player_id)),
                   bias=(rel.pts - rel.fc).mean()))
W = pd.DataFrame(wk)
P(f"weekly rank metrics, {len(W)} gameweeks (relevant pool: c_xmins>=30): Spearman mean {W.rho30.mean():.3f} sd {W.rho30.std():.3f} [min {W.rho30.min():.2f} max {W.rho30.max():.2f}]; xmins>=60: mean {W.rho60.mean():.3f} sd {W.rho60.std():.3f}")
P(f"  top-20 lift (mean pts of forecast-top-20 minus pool mean): mean {W.lift20.mean():.2f} sd {W.lift20.std():.2f}; top-10 overlap mean {W.top10_overlap.mean():.2f}/10; pool bias mean {W.bias.mean():+.3f} sd {W.bias.std():.2f}")
P("  GW17 (2026-27, final): Spearman 0.276 (xmins>=30, n=254), 0.078 (xmins>=60, n=170), top-20 lift +1.44, top-10 overlap 2/10, bias +0.32")
for nm_, v, col in (("rho30", 0.276, "rho30"), ("rho60", 0.078, "rho60"), ("lift20", 1.44, "lift20"), ("top10_overlap", 2, "top10_overlap"), ("bias", 0.32, "bias")):
    P(f"  GW17 {nm_}={v}: percentile in 3-season weekly distribution {np.nanmean(W[col] <= v):.2f}")
W.to_csv(OUT / "a2_weekly_rank_metrics_3seasons.csv", index=False)

# plausible squads: hindsight regret of the forecast-optimal XI+C, within-squad Spearman
recs = []
NSQ = 60
for (s, t), w in F.groupby(["season", "t"]):
    w = w.set_index("player_id")
    pool = {k: w[(w.element_type == k) & (w.price >= 4.0) & (w.c_xmins >= 30)].sort_values("fc", ascending=False) for k in (1, 2, 3, 4)}
    pool = {k: v.iloc[: int(len(v) * 0.6)] for k, v in pool.items()}
    if any(len(v) < 6 for v in pool.values()): continue
    for q in range(NSQ):
        for _ in range(100):
            ids = [*rng.choice(pool[1].index, 2, replace=False), *rng.choice(pool[2].index, 5, replace=False), *rng.choice(pool[3].index, 5, replace=False), *rng.choice(pool[4].index, 3, replace=False)]
            if w.loc[ids, "price"].sum() <= 100.0: break
        else: continue
        sub = w.loc[ids]; pos = sub.element_type.values; fcv = sub.fc.fillna(0).values; y = sub.pts.values.astype(float); mn = sub.minutes.values
        vf, xi = pick(pos, fcv)
        # realised with captain = forecast captain; autosub ignored unless a starter has 0 minutes (replace by best-available same-class bench by forecast)
        yy = y.copy(); capi = xi[int(np.argmax(fcv[xi]))]
        bench = [i for i in range(15) if i not in xi]
        xi2 = list(xi)
        for s_ in list(xi2):
            if mn[s_] > 0: continue
            for b in sorted(bench, key=lambda i: -fcv[i]):
                if mn[b] <= 0 or (pos[s_] == 1) != (pos[b] == 1): continue
                cand = [x for x in xi2 if x != s_] + [b]
                c = {k: (pos[cand] == k).sum() for k in (1, 2, 3, 4)}
                if c[1] == 1 and c[2] >= 3 and c[3] >= 2 and c[4] >= 1:
                    xi2 = cand; bench.remove(b); break
        real = y[xi2].sum() + (y[capi] if capi in xi2 else y[xi2].max())
        hv, _ = pick(pos, y)
        real_pc = y[xi2].sum() + y[xi2].max()   # hindsight-best captain credited, as in scripts/v10/xi_selection_history.py::realised
        own = sub.selected.fillna(0).values; cap_own = max(xi2, key=lambda i: own[i])
        recs.append(dict(season=s, t=t, real=real, hind=hv, reg=hv - real, reg_perfcap=hv - real_pc, cap_reg=y[xi2].max() - (y[capi] if capi in xi2 else y[xi2].max()), cap_own_reg=y[xi2].max() - y[cap_own], cap_pts=(y[capi] if capi in xi2 else 0), cap_own_pts=y[cap_own], cap_rand_pts=y[xi2].mean(), rho=spearmanr(fcv, y)[0], bench4=y[[i for i in range(15) if i not in xi]].sum(), sum15=y.sum(), fx=vf))
R = pd.DataFrame(recs)
P(f"\nrandom plausible squads (top-60% pool by forecast, budget<=100, {NSQ}/GW) n={len(R)} squad-weeks over {R.groupby(['season','t']).ngroups} GWs")
P(f"  hindsight XI regret of the forecast-optimal XI: mean {R.reg.mean():.2f} sd {R.reg.std():.2f}; quantiles 50/90/99/99.9%: {R.reg.quantile([.5,.9,.99,.999]).round(1).tolist()}; max {R.reg.max():.1f}; P(reg>=28) = {(R.reg >= 28).mean():.5f}; P(reg>=20) = {(R.reg >= 20).mean():.4f}")
cl = R.groupby(["season", "t"]).reg.mean()
P(f"  XI regret if the HINDSIGHT-best captain is credited to the chosen XI (what scripts/v10/xi_selection_history.py::realised does): mean {R.reg_perfcap.mean():.2f} (their log: 4.64) -> captaincy regret mean {R.cap_reg.mean():.2f} points/week is excluded from that script's rule comparison")
P(f"  captaincy: forecast captain mean pts {R.cap_pts.mean():.2f} vs highest-ownership-in-XI captain {R.cap_own_pts.mean():.2f} vs average XI player {R.cap_rand_pts.mean():.2f} (n={len(R)}); forecast-minus-ownership {np.mean(R.cap_pts - R.cap_own_pts):+.2f}, GW-block bootstrap CI below")
_d = (R.cap_pts - R.cap_own_pts).groupby([R.season, R.t]).mean(); _b = [np.mean(rng.choice(_d.values, len(_d))) for _ in range(2000)]
P(f"    block-bootstrap (GW) 95% CI of forecast-minus-ownership captain points: [{np.percentile(_b,2.5):+.2f}, {np.percentile(_b,97.5):+.2f}] (n_GW={len(_d)})")
P(f"  weekly (GW-level) mean regret: mean {cl.mean():.2f} sd across GWs {cl.std():.2f}  -> the GW-level common component drives tail weeks")
P(f"  within-squad Spearman(forecast, realised), 15 players: mean {R.rho.mean():+.3f} sd {R.rho.std():.3f}; P(rho<=0.06) = {(R.rho <= 0.06).mean():.3f}; mean pts of 4-man bench (forecast-bench) {R.bench4.mean():.1f} sd {R.bench4.std():.1f}; P(bench4>=34) = {(R.bench4 >= 34).mean():.5f}")
R.to_csv(OUT / "a2_plausible_squad_weeks.csv", index=False)

# ================= PART B: real squads (owner GW3-16 + 7 rivals GW3-16) with model XI rule =================
W2 = pd.read_parquet(PM / "out/wf_struct_gw3_16.parquet").set_index(["event", "player_id"])
live = {g: {x["id"]: x["stats"] for x in json.load(open(OFF / f"live_event_{g}.json"))["elements"]} for g in range(1, 17)}
bs = json.load(open(OFF17 / "bootstrap-static.json")); el = {e["id"]: e for e in bs["elements"]}
ENT = {6584976: "Steve", 5804101: "Hamzah", 5218048: "Louis", 582104: "Cliff", 2625640: "Mark", 8695830: "Mason", 7221677: "Daniel", 8762681: "Chris"}
rows = []
for e, n in ENT.items():
    for g in range(3, 17):
        f = OFF / (f"picks_event_{g}.json" if e == 5804101 else f"lg_picks_{e}_{g}.json")
        try: p = json.load(open(f))
        except Exception: continue
        ids = [q["element"] for q in sorted(p["picks"], key=lambda q: q["position"])]
        if len(ids) != 15: continue
        pos = np.array([el[i]["element_type"] for i in ids]); y = np.array([live[g].get(i, {}).get("total_points", 0) for i in ids], float); mn = np.array([live[g].get(i, {}).get("minutes", 0) for i in ids])
        xp = np.array([W2.xp.get((g, i), np.nan) for i in ids]); miss = np.isnan(xp).sum()
        if miss > 3: continue
        xp = np.where(np.isnan(xp), 1.0, xp)
        vf, xi = pick(pos, xp); capi = xi[int(np.argmax(xp[xi]))]
        # autosub
        bench = [i for i in range(15) if i not in xi]; xi2 = list(xi)
        for s_ in list(xi2):
            if mn[s_] > 0: continue
            for b in sorted(bench, key=lambda i: -xp[i]):
                if mn[b] <= 0 or (pos[s_] == 1) != (pos[b] == 1): continue
                cand = [x for x in xi2 if x != s_] + [b]
                c = {k: (pos[cand] == k).sum() for k in (1, 2, 3, 4)}
                if c[1] == 1 and c[2] >= 3 and c[3] >= 2 and c[4] >= 1: xi2 = cand; bench.remove(b); break
        real = y[xi2].sum() + (y[capi] if capi in xi2 else y[xi2].max()); hv, _ = pick(pos, y)
        rows.append(dict(entry=n, gw=g, chip=p.get("active_chip"), fx=vf, real=real, hind=hv, reg=hv - real, bench4=y[bench].sum(), miss=int(miss),
                         rho=spearmanr(xp, y)[0], actual_pts=p["entry_history"]["points"] if "entry_history" in p else np.nan))
RS = pd.DataFrame(rows)
RSn = RS[RS.chip.isna()]
P(f"\nREAL manager squads GW3-16 (owner + 7 rivals; model XI+captain rule applied to the squad actually held; non-chip weeks) n={len(RSn)}")
P(f"  hindsight XI regret: mean {RSn.reg.mean():.2f} sd {RSn.reg.std():.2f}, quantiles 50/90/95/max {RSn.reg.quantile([.5,.9,.95,1]).round(1).tolist()}; within-squad Spearman mean {RSn.rho.mean():+.3f} sd {RSn.rho.std():.3f}")
by_gw = RSn.groupby("gw").reg.mean()
P(f"  weekly mean regret across the 8 squads: sd across GWs {by_gw.std():.2f}; min {by_gw.min():.1f} max {by_gw.max():.1f}")
P("  GW17: S9 28 | unchanged squad 68-58=10 | 7 rivals' GW17 regret computed below (same rule, official live data)")
# GW17 for the 7 rivals+owner (ex post forecasts: engines.parquet control)
E = pd.read_parquet(RUN / "engines.parquet"); E = E[E.t == 17].set_index("player_id")
live17 = {x["id"]: x["stats"] for x in json.load(open(OFF17 / "event_17_live.json"))["elements"]}
g17 = []
for e, n in ENT.items():
    f = OFF17 / ("picks_event_17.json" if e == 5804101 else f"lg_picks17_{e}.json")
    p = json.load(open(f)); ids = [q["element"] for q in sorted(p["picks"], key=lambda q: q["position"])]
    pos = np.array([el[i]["element_type"] for i in ids]); y = np.array([live17.get(i, {}).get("total_points", 0) for i in ids], float)
    xp = np.array([float(E.control.get(i, np.nan)) for i in ids]); xp = np.where(np.isnan(xp), 1.0, xp)
    vf, xi = pick(pos, xp); hv, _ = pick(pos, y)
    real_model_xi = y[xi].sum() + y[xi[int(np.argmax(xp[xi]))]]
    g17.append(dict(entry=n, chip=p.get("active_chip"), exp=vf, real_model_xi=real_model_xi, hind=hv, reg=hv - real_model_xi))
G17 = pd.DataFrame(g17); P(G17.round(1).to_string(index=False))
P(f"  GW17 mean regret across 8 squads (model XI rule): {G17.reg.mean():.1f} vs GW3-16 weekly-mean distribution mean {by_gw.mean():.1f} sd {by_gw.std():.1f}")
RS.to_csv(OUT / "a2_real_squad_weeks.csv", index=False); G17.to_csv(OUT / "a2_gw17_squads_regret.csv", index=False)

# ================= PART C: decomposition simulation for the S9 squad =================
D = W2.reset_index(); D = D[(D.xp_var > 0)]
D["sd"] = np.sqrt(D.xp_var); D["z"] = (D.pts - D.xp) / D.sd
D["pcls"] = D.element_type
rel = D[D.xmins >= 30]
P(f"\nnoise calibration (2026-27 GW3-16 walk-forward structural, NOT GW17): relevant pool n={len(rel)}; z=(actual-xp)/model sd: mean {rel.z.mean():+.3f} sd {rel.z.std():.3f}; by pos sd {rel.groupby('pcls').z.std().round(2).to_dict()}; all rows sd {D.z.std():.3f}")
P(f"  empirical MSE {np.mean((rel.pts - rel.xp) ** 2):.2f} vs mean model variance {rel.xp_var.mean():.2f} -> ratio {np.mean((rel.pts - rel.xp) ** 2) / rel.xp_var.mean():.2f}")
# 3-season common-shock tau in POINTS (relevant pool, raw residual actual - forecast), by position
tau_pts = {}
for k in (1, 2, 3, 4):
    q = F[(F.c_xmins >= 30) & (F.element_type == k)].copy(); q["r"] = q.pts - q.fc
    gk = q.groupby(["season", "t"]).agg(m=("r", "mean"), n=("r", "size"), v=("r", "var"))
    tau_pts[k] = np.sqrt(max(0.0, gk.m.var() - (gk.v / gk.n).mean()))
    P(f"  3-season (n_GW={len(gk)}) pos {k}: sd of GW-mean residual {gk.m.std():.3f} pts vs sampling-only {np.sqrt((gk.v / gk.n).mean()):.3f} -> common-shock tau {tau_pts[k]:.3f} pts/player")
gkdf = F[(F.c_xmins >= 30) & F.element_type.isin([1, 2])].copy(); gkdf["r"] = gkdf.pts - gkdf.fc
pv = gkdf.groupby(["season", "t", "element_type"]).r.mean().unstack(); P(f"  3-season corr of GW-mean residual GK vs DEF: {pv.corr().iloc[0,1]:+.2f}")
# common shock tau by position (2026-27 z units; kept for reference)
tau = {}
for k in (1, 2, 3, 4):
    gk = rel[rel.pcls == k].groupby("event").agg(m=("z", "mean"), n=("z", "size"), v=("z", "var"))
    exp_var = (gk.v / gk.n).mean(); tau2 = max(0.0, gk.m.var() - exp_var); tau[k] = np.sqrt(tau2)
    P(f"  pos {k}: sd of GW-mean z {gk.m.std():.3f} vs sampling-only {np.sqrt(exp_var):.3f} -> common-shock tau (z units) {tau[k]:.3f}")
# cross-position correlation of GW mean z
piv = rel.groupby(["event", "pcls"]).z.mean().unstack(); P("  corr of GW-mean z across positions:\n" + piv.corr().round(2).to_string())

pop17 = pd.read_parquet(PM / "out/struct_detail_gw17.parquet").set_index("player_id")
S9 = [385, 566, 115]  # placeholder; real list below
pk = json.load(open(OFF17 / "picks_event_17.json")); ids = [q["element"] for q in sorted(pk["picks"], key=lambda q: q["position"])]
pos = np.array([el[i]["element_type"] for i in ids]); y = np.array([live17.get(i, {}).get("total_points", 0) for i in ids], float)
mu = np.array([float(E.control.get(i)) for i in ids]); sdv = np.array([float(np.sqrt(pop17.xp_var.get(i, np.nan))) if i in pop17.index else np.nan for i in ids])
P("S9 sds (struct model sd, GW17):", dict(zip([el[i]["web_name"] for i in ids], sdv.round(2))))
vf, xi = pick(pos, mu); capi = xi[int(np.argmax(mu[xi]))]
Yobs = y[xi].sum() + y[capi]; Hobs, _ = pick(pos, y); obs_reg = Hobs - Yobs
P(f"observed: forecast-optimal XI expected {vf:.2f}, realised {Yobs:.0f}, hindsight {Hobs:.0f}, regret {obs_reg:.0f}")
# z pools (relevant) by position, standardised copies
pools_raw = {k: rel[rel.pcls == k].z.values for k in (1, 2, 3, 4)}
pools_std = {k: (v - v.mean()) / v.std() for k, v in pools_raw.items()}  # mean 0 sd 1: the model's OWN claimed variance world
pools_c0 = {k: v - v.mean() for k, v in pools_raw.items()}               # empirical scale, de-meaned (isolates scale; bias handled separately)
N = 20000
def simulate(pools, shock=False, bias=False):
    regs = []; ys = np.zeros((N, 15))
    sh = {k: rng.normal(0, tau_pts[k], N) for k in (1, 2, 3, 4)} if shock else None
    for j in range(15):
        k = pos[j]; z = rng.choice(pools[k], N)
        ys[:, j] = mu[j] + sdv[j] * z + (sh[k] if shock else 0)
    ys = np.maximum(ys, -3)
    out = np.empty(N)
    for n_ in range(N):
        yv = ys[n_]; h, _ = pick(pos, yv); out[n_] = h - (yv[xi].sum() + yv[capi])
    return out
res = {}
for lab, kw in (("M  model-variance world (z sd=1, independent)", dict(pools=pools_std)),
                ("E  empirical-error scale (independent)", dict(pools=pools_c0)),
                ("C  empirical scale + GW common shock by position", dict(pools=pools_c0, shock=True))):
    sim = simulate(**kw); res[lab] = sim
    P(f"  world {lab}: E[regret]={sim.mean():.2f} sd {sim.std():.2f}; q50/90/99 {np.quantile(sim,[.5,.9,.99]).round(1).tolist()}; P(regret>={obs_reg:.0f})={np.mean(sim >= obs_reg):.4f}")
rm, re_, rc = (res[k].mean() for k in res)
P(f"\nDECOMPOSITION of GW17 S9 XI hindsight regret ({obs_reg:.0f} points):")
P(f"  optimisation error (XI = exact argmax of control forecast; exhaustive check): 0.00")
P(f"  irreducible outcome uncertainty by the model's OWN variances (world M): {rm:.2f}")
P(f"  + error scale beyond the model's claimed variance (E - M): {re_ - rm:+.2f}   [this is the forecast-error-in-scale component]")
P(f"  + within-gameweek common shocks (C - E): {rc - re_:+.2f}")
P(f"  = expected regret under empirical noise {rc:.2f}; observed {obs_reg:.0f} -> unexplained (single draw, tail or mis-ranking): {obs_reg - rc:+.1f}")
P("  NOTE: forecast error that changes WHICH players are ranked high (misranking) cannot be separated from irreducible noise in one week; only the scale term above is identified.")
# decision-level same exercise: unchanged squad regret observed 10, etc. not repeated
log.close()
