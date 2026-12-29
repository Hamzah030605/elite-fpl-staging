"""B2 Section 6 (cont.): joint outcomes (teammates/opponents), squad-total variance under independence, paired-difference P(pick better), saved production/event simulators."""
import numpy as np, pandas as pd, math
from pathlib import Path
from scipy import stats
OUT = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B2")
HERE = Path(__file__).parent
ROOT = Path.home() / "elite-fpl-staging-2" / "data"
rng = np.random.default_rng(31)
log = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)
d = pd.read_parquet(OUT / "s6_rows.parquet")
Xr = np.load(OUT / "sim_Xr.npy").astype(float)
S = Xr.shape[1]
d["pos"] = d.element_type.map({1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}); d["role"] = np.where(d.element_type <= 2, "D", "A")
d["res"] = d.pts - d.mu
d["cell"] = d.element_type.astype(str) + "_" + pd.qcut(d.mu.rank(method="first"), 10, labels=False).astype(str)
d["z"] = d.res / d.groupby("cell").res.transform("std")
P(f"## Section 6b: n={len(d)} player-weeks; residual = actual - control forecast, standardised by (position x forecast-decile) residual sd")
# ---------- joint outcomes
tab = d.groupby(["gwid", "fixture", "team", "role"]).agg(n=("z", "size"), s1=("z", "sum"), s2=("z", lambda x: (x**2).sum())).reset_index()
piv = {}
for col in ("n", "s1", "s2"):
    piv[col] = tab.pivot_table(index=["gwid", "fixture", "team"], columns="role", values=col, fill_value=0.0)
n_, s1_, s2_ = piv["n"], piv["s1"], piv["s2"]
fx = n_.reset_index()[["gwid", "fixture", "team"]]
# same team same role (pairs within role), same team cross role
res = {}
def acc(name, num, cnt):
    g = pd.DataFrame({"gwid": fx.gwid.to_numpy(), "num": num, "cnt": cnt}).groupby("gwid").sum()
    res[name] = g
acc("same team, both defensive (GK/DEF)", ((s1_.D**2 - s2_.D) / 2).to_numpy(), (n_.D * (n_.D - 1) / 2).to_numpy())
acc("same team, both attacking (MID/FWD)", ((s1_.A**2 - s2_.A) / 2).to_numpy(), (n_.A * (n_.A - 1) / 2).to_numpy())
acc("same team, defender x attacker", (s1_.D * s1_.A).to_numpy(), (n_.D * n_.A).to_numpy())
# opponents: pair teams of the same fixture
idx = pd.MultiIndex.from_frame(fx)
s1 = s1_.copy(); s1.index = idx; n1 = n_.copy(); n1.index = idx
rows = []
for (g, f), sub in s1.groupby(level=[0, 1]):
    if len(sub) != 2: continue
    a, b = sub.iloc[0], sub.iloc[1]; na, nb = n1.loc[sub.index[0]], n1.loc[sub.index[1]]
    rows.append({"gwid": g, "opp_AD": a.A * b.D + a.D * b.A, "cnt_AD": na.A * nb.D + na.D * nb.A, "opp_AA": a.A * b.A, "cnt_AA": na.A * nb.A, "opp_DD": a.D * b.D, "cnt_DD": na.D * nb.D})
O = pd.DataFrame(rows).groupby("gwid").sum()
for nm, (num, cnt) in {"opponents, attacker vs defender": ("opp_AD", "cnt_AD"), "opponents, attacker vs attacker": ("opp_AA", "cnt_AA"), "opponents, defender vs defender": ("opp_DD", "cnt_DD")}.items():
    res[nm] = O[[num, cnt]].rename(columns={num: "num", cnt: "cnt"})
rows = []
for nm, g in res.items():
    ub = g.index.to_numpy(); num, cnt = g.num.to_numpy(), g.cnt.to_numpy()
    est = num.sum() / cnt.sum()
    bs = []
    for _ in range(400):
        ii = rng.integers(0, len(ub), len(ub)); bs.append(num[ii].sum() / cnt[ii].sum())
    rows.append({"class": nm, "pairs": int(cnt.sum()), "mean standardised residual product (~correlation)": round(est, 4), "95% (gameweek-block bootstrap)": f"[{np.percentile(bs,2.5):+.4f},{np.percentile(bs,97.5):+.4f}]"})
J = pd.DataFrame(rows); P("Empirical residual dependence (independent simulator assumes 0 for every row; production simulate_players shares the opposing goals draw between a club's players, simulate_events shares team goals):\n" + J.to_string(index=False)); J.to_csv(HERE / "s6_joint_correlations.csv", index=False)
# defenders vs GK specifically same team (clean sheet sharing)
gk = d[d.pos == "GK"][["gwid", "team", "z"]].rename(columns={"z": "zg"}); df_ = d[d.pos == "DEF"][["gwid", "team", "z"]]
mg = gk.merge(df_, on=["gwid", "team"]); P(f"  GK x same-team DEF residual product: {np.mean(mg.zg*mg.z):+.4f} (n={len(mg)} pairs); DEF x DEF same team: ", end="") if False else None
# ---------- squad totals under independence
P("\n### Squad-total variance: 15-man squads (random plausible squads, 60 per GW, XI by control forecast, captain = highest forecast, no autosubs/vice so that the simulator and reality use the same rule)")
FORMS = [(a, b, c) for a in (3, 4, 5) for b in (2, 3, 4, 5) for c in (1, 2, 3) if a + b + c == 10]
def xi_of(pos, fc):
    best = None
    by = {k: sorted([i for i in range(15) if pos[i] == k], key=lambda i: -fc[i]) for k in (1, 2, 3, 4)}
    for a, b, c in FORMS:
        xi = by[1][:1] + by[2][:a] + by[3][:b] + by[4][:c]; v = sum(fc[i] for i in xi) + max(fc[i] for i in xi)
        if best is None or v > best[0]: best = (v, xi)
    return best[1]
cell_var = d.groupby("cell").res.var().to_dict()
rec = []
for gid, w in d.reset_index().groupby("gwid"):
    w = w.set_index("player_id")
    pool = {k: w[(w.element_type == k) & (w.price >= 4.0) & (w.c_xmins >= 30)].sort_values("mu", ascending=False) for k in (1, 2, 3, 4)}
    pool = {k: v.iloc[: max(int(len(v) * 0.6), 6)] for k, v in pool.items()}
    for q in range(60):
        for _ in range(100):
            pick = [*rng.choice(pool[1].index, 2, replace=False), *rng.choice(pool[2].index, 5, replace=False), *rng.choice(pool[3].index, 5, replace=False), *rng.choice(pool[4].index, 3, replace=False)]
            if sum(w.loc[i, "price"] for i in pick) <= 100.0: break
        else: continue
        sub = w.loc[pick]; pos = sub.element_type.tolist(); fc = sub.mu.tolist(); xi = xi_of(pos, fc)
        cap = max(xi, key=lambda i: fc[i]); wt = np.zeros(15); wt[xi] = 1; wt[cap] += 1
        A = float((wt * sub.pts.to_numpy()).sum()); F = float((wt * sub.mu.to_numpy()).sum())
        sd_eng2 = float((wt**2 * sub.sd_eng.to_numpy()**2).sum())
        emp_var_ind = float((wt**2 * np.array([cell_var[c] for c in sub.cell])).sum())
        # simulated independent total from the BB-study draw: use row indices
        ridx = d.index[(d.gwid == gid)]
        rows_i = [d.index[(d.gwid == gid) & (d.player_id == p)][0] for p in pick]
        tot = (wt[:, None] * Xr[rows_i]).sum(axis=0)
        rec.append({"gwid": gid, "A": A, "F": F, "err": A - F, "sd_eng2": sd_eng2, "emp_var_ind": emp_var_ind, "sim_mean": tot.mean(), "sim_var": tot.var(), "A_in_sim_rank": float(((tot < A).mean() + (tot <= A).mean()) / 2), "same_club_pairs": int(sum(1 for i in range(15) for j in range(i + 1, 15) if sub.team.iloc[i] == sub.team.iloc[j]))})
R = pd.DataFrame(rec)
P(f"squad-weeks {len(R)} over {R.gwid.nunique()} gameweeks")
gks = {k: v for k, v in R.groupby("gwid")}; keys = np.array(list(gks.keys()))
def b(fn, B=300):
    return [fn(pd.concat([gks[k] for k in rng.choice(keys, len(keys))])) for _ in range(B)]
def line(name, fn):
    est = fn(R); bs = b(fn); P(f"  {name}: {est:.3f} [{np.percentile(bs,2.5):.3f},{np.percentile(bs,97.5):.3f}]")
line("empirical sd of (actual - forecast) squad total", lambda x: x.err.std())
line("   of which: sd after removing gameweek-level mean error (within-week)", lambda x: (x.err - x.groupby("gwid").err.transform("mean")).std())
line("engine-variance independent sd = sqrt(sum w^2 xp_var)  [what sufficiency/p_pick_better use]", lambda x: np.sqrt(x.sd_eng2.mean()))
line("BB-study simulator independent sd of squad total", lambda x: np.sqrt(x.sim_var.mean()))
line("independent sd with CORRECT empirical marginal variances (sum w^2 cell residual var)", lambda x: np.sqrt(x.emp_var_ind.mean()))
line("ratio empirical / engine-independent sd", lambda x: x.err.std() / np.sqrt(x.sd_eng2.mean()))
line("ratio empirical / independent-with-correct-marginals sd (pure dependence effect)", lambda x: x.err.std() / np.sqrt(x.emp_var_ind.mean()))
line("mean error (actual - forecast) per squad-week", lambda x: x.err.mean())
P(f"  z = (A-F)/engine-independent sd: sd(z) {(R.err/np.sqrt(R.sd_eng2)).std():.3f}; P(|z|>1.96) {(np.abs(R.err/np.sqrt(R.sd_eng2))>1.96).mean():.3f} (nominal 0.05)")
P(f"  rank of realised total within the simulator's squad-total distribution: central 50/80/90% coverage {((R.A_in_sim_rank>.25)&(R.A_in_sim_rank<.75)).mean():.3f}/{((R.A_in_sim_rank>.1)&(R.A_in_sim_rank<.9)).mean():.3f}/{((R.A_in_sim_rank>.05)&(R.A_in_sim_rank<.95)).mean():.3f}; mean same-club pairs per squad {R.same_club_pairs.mean():.2f}")
R.to_csv(HERE / "s6_squad_totals.csv", index=False)
# ---------- paired differences / P(pick better) 
P("\n### Statistical-resolution P(pick better): single-gameweek one-for-one swaps (same position, both in the c_xmins>=30 pool), 150 random swaps per gameweek; pick = higher control forecast")
pr = []
INF = 1.07
for gid, w in d.groupby("gwid"):
    w = w[(w.c_xmins >= 30) & (w.price >= 4.0)]
    for p in (1, 2, 3, 4):
        ww = w[w.element_type == p]
        if len(ww) < 6: continue
        n = 150 // 4 + 1
        ia = rng.integers(0, len(ww), n); ib = rng.integers(0, len(ww), n); ok = ia != ib
        a, b_ = ww.iloc[ia[ok]], ww.iloc[ib[ok]]
        for (_, ra), (_, rb) in zip(a.iterrows(), b_.iterrows()):
            hi, lo = (ra, rb) if ra.mu >= rb.mu else (rb, ra)
            sd = math.sqrt(hi.sd_eng**2 + lo.sd_eng**2) * INF
            dfc = hi.mu - lo.mu; z = dfc / sd if sd > 0 else 0
            pr.append({"gwid": gid, "gap": dfc, "sd": sd, "p_pick": 0.5 * (1 + math.erf(z / math.sqrt(2))), "act_diff": hi.pts - lo.pts, "win": float(hi.pts > lo.pts) + 0.5 * float(hi.pts == lo.pts), "same_club": float(hi.team == lo.team), "emp_sd": math.sqrt(cell_var[hi.cell] + cell_var[lo.cell])})
Q = pd.DataFrame(pr); Q["z_real"] = (Q.act_diff - Q.gap) / Q.sd
P(f"pairs {len(Q)}: mean stated P(pick better) {Q.p_pick.mean():.3f} vs realised win rate {Q.win.mean():.3f}; mean forecast gap {Q.gap.mean():.2f} vs realised mean difference {Q.act_diff.mean():.2f}")
P(f"  sd of standardised realised difference (act - forecast gap)/(1.07 sd_engine): {Q.z_real.std():.3f}  (1.0 = calibrated); with plain engine sd (no 1.07): {((Q.act_diff-Q.gap)/(Q.sd/INF)).std():.3f}; empirical-marginal sd instead: {((Q.act_diff-Q.gap)/Q.emp_sd).std():.3f}")
Q["pb"] = pd.cut(Q.p_pick, [.5, .55, .6, .65, .7, .8, .9, 1.0], include_lowest=True)
rel = Q.groupby("pb", observed=True).agg(n=("win", "size"), stated=("p_pick", "mean"), realised=("win", "mean"), gap=("gap", "mean"), real_diff=("act_diff", "mean")).round(3)
P("Reliability of P(pick better) (stated vs realised win rate) and expected advantage (gap) vs realised difference:\n" + rel.to_string()); rel.to_csv(HERE / "s6_ppick_reliability.csv")
gq = {k: v for k, v in Q.groupby("gwid")}; kq = np.array(list(gq.keys()))
bs_ = []; 
for _ in range(300):
    z = pd.concat([gq[k] for k in rng.choice(kq, len(kq))]); bs_.append(((z.p_pick - z.win) ** 2).mean() - ((0.5 - z.win) ** 2).mean())
P(f"Brier of stated P(pick better) minus Brier of constant 0.5: {((Q.p_pick-Q.win)**2).mean()-((0.5-Q.win)**2).mean():+.4f} [{np.percentile(bs_,2.5):+.4f},{np.percentile(bs_,97.5):+.4f}] (negative = informative)")
# slope of realised on stated gap
sl = np.polyfit(Q.gap, Q.act_diff, 1); P(f"  slope of realised difference on forecast gap: {sl[0]:.3f} (1 = forecast gap fully realised)")
(HERE / "s6_log_b.txt").write_text("\n".join(log))

# ---------- saved production simulators on candidate pools (S3.1/S3.4 artefacts)
P("\n### Saved simulators from earlier stages scored here (candidate pools: top-40 forecast + 20 most-owned single-fixture players at lead 0, k>=8): coverage, haul/blank calibration, independent of the BB-study draw")
ev = pd.read_parquet(ROOT / "processed/v2/s34_events.parquet"); oc = pd.read_parquet(ROOT / "processed/v2/expE_oldmc.parquet")
def cover(u, lev): a = (1 - lev) / 2; return ((u > a) & (u < 1 - a)).mean()
out = []
for lab, df in [("production MC (expE_oldmc)", oc)] + [(f"event sim {v}", ev[ev.variant == v]) for v in ev.variant.unique()]:
    act = df.actual.to_numpy(); ph, pb = df.p_haul.to_numpy(), df.p_blank.to_numpy()
    out.append({"simulator": lab, "n": len(df), "cov50": cover(df.pit_u, .5), "cov80": cover(df.pit_u, .8), "cov90": cover(df.pit_u, .9), "mean sim": df.sim_mean.mean(), "mean actual": df.actual.mean(), "sd sim (pooled)": np.sqrt((df.sim_sd**2).mean() + df.sim_mean.var()), "sd actual": df.actual.std(),
                "P(haul) sim/actual": f"{ph.mean():.3f}/{(act>=10).mean():.3f}", "P(blank<=2) sim/actual": f"{pb.mean():.3f}/{(act<=2).mean():.3f}", "Brier haul": ((ph - (act >= 10))**2).mean(), "Brier haul (base rate)": ((act >= 10).mean() - (act >= 10))**2 .mean() if False else ((((act >= 10).mean()) - (act >= 10))**2).mean(), "Brier blank": ((pb - (act <= 2))**2).mean(), "Brier blank (base rate)": ((((act <= 2).mean()) - (act <= 2))**2).mean()})
Sv = pd.DataFrame(out).round(4); P(Sv.to_string(index=False)); Sv.to_csv(HERE / "s6_saved_simulators.csv", index=False)
(HERE / "s6_log_b.txt").write_text("\n".join(log))
