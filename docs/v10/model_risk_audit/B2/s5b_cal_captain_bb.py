"""B2 Section 5 (cont.): group-specific decomposition, AutoSub P(play) calibration & conditional-mean assumption, captain/vice, Bench Boost joint appearance."""
import numpy as np, pandas as pd
from pathlib import Path
OUT = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B2")
HERE = Path(__file__).parent
ROOT = Path.home() / "elite-fpl-staging-2" / "data"
rng = np.random.default_rng(12)
log = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)
m = pd.read_parquet(OUT / "m_states.parquet")
def boot(df, fn, B=250):
    est = fn(df); g = {k: v for k, v in df.groupby("gwid")}; keys = np.array(list(g.keys()))
    r = np.array([fn(pd.concat([g[k] for k in rng.choice(keys, len(keys))])) for _ in range(B)])
    return est, np.nanpercentile(r, 2.5, axis=0), np.nanpercentile(r, 97.5, axis=0)

# ---- B2: group-specific state-conditional means (exact within-group decomposition)
P("### B'. Within-group decomposition (state-conditional means estimated within the same group x position, so player quality is held fixed)")
def dec_g(df):
    tot_state = 0.0; tot = 0.0
    out = np.zeros(len(df)); idx = 0
    s_state = []; 
    for pos, g in df.groupby("pos"):
        mu = [g.pts[g.st3 == s].mean() if (g.st3 == s).any() else 0.0 for s in (0, 1, 2)]
        pi_m = g[["m0", "m1", "m2"]].mean().to_numpy(); pi_a = np.array([(g.st3 == s).mean() for s in (0, 1, 2)])
        s_state.append((float(((pi_m - pi_a) * np.array(mu)).sum()), len(g)))
    state = sum(a * n for a, n in s_state) / len(df)
    return pd.Series({"F_struct-A": (df.structural - df.pts).mean(), "F_control-A": (df.control - df.pts).mean(), "state_part": state, "intensity_part": (df.structural - df.pts).mean() - state})
rows = []
for lab, sub in (("ALL", m), ("regulars p>=.9", m[m.c_p_start_fx >= .9]), ("p .7-.9", m[(m.c_p_start_fx >= .7) & (m.c_p_start_fx < .9)]), ("p .5-.7", m[(m.c_p_start_fx >= .5) & (m.c_p_start_fx < .7)]), ("p .3-.5", m[(m.c_p_start_fx >= .3) & (m.c_p_start_fx < .5)]), ("p<.3", m[m.c_p_start_fx < .3])):
    e, lo, hi = boot(sub, dec_g, 150)
    rows.append({"group": lab, "n": len(sub), **{k: f"{e[k]:+.3f} [{lo[i]:+.3f},{hi[i]:+.3f}]" for i, k in enumerate(e.index)}})
T = pd.DataFrame(rows); P(T.to_string(index=False)); T.to_csv(HERE / "s5_bias_decomposition_groupmeans.csv", index=False)

# ---- calibration of start-probability: slope
from numpy.polynomial import polynomial as Pl
lg = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))
from sklearn.linear_model import LogisticRegression
def lrfit(sub):
    f = LogisticRegression(C=1e6, max_iter=500).fit(lg(sub.c_p_start_fx.clip(0, 1)).to_numpy().reshape(-1, 1), sub.start_y.to_numpy()); return f.intercept_[0], f.coef_[0][0]
a_, b_ = lrfit(m)
P(f"\nLogistic recalibration of start probability: logit(actual) = {a_:+.3f} + {b_:.3f} x logit(model p)  (slope<1 => forecasts too extreme at BOTH ends; n={len(m)})")
for s_ in ("2023-24", "2024-25", "2025-26"):
    a2, b2 = lrfit(m[m.season == s_]); P(f"   {s_}: intercept {a2:+.3f}, slope {b2:.3f}")

# ---- AutoSub P(play) calibration (replicates evalx.AutoSub.__init__ using the archive) and its conditional-mean assumption
arch = pd.read_parquet(ROOT / "processed/v2/stage2_frame.parquet", columns=["k", "t", "c_xmins", "actual_minutes", "element_type"])
s = arch[(arch.k == arch.t) & (arch.k >= 6) & arch.c_xmins.notna() & arch.actual_minutes.notna()].copy()
edges = [0, 2, 5, 10, 20, 30, 40, 50, 60, 70, 75, 80, 85, 200]
s["b"] = pd.cut(s.c_xmins, edges, include_lowest=True); s["gk"] = s.element_type == 1
cal = {g: s[s.gk == g].groupby("b", observed=True).agg(x=("c_xmins", "mean"), p=("actual_minutes", lambda v: (v > 0).mean())) for g in (True, False)}
P(f"\nAutoSub archive (stage2_frame k==t, k>=6): n={len(s)} rows, seasons/period not stated in file; replicating its P(play | c_xmins) map")
def pplay(x, gk):
    c = cal[bool(gk)]; return np.interp(x, c.x.values, np.maximum.accumulate(c.p.values))
m["P_cal"] = [pplay(x, g) for x, g in zip(m.c_xmins.to_numpy(), (m.element_type == 1).to_numpy())]
P(f"P_play from archive map vs this walk-forward set: predicted {m.P_cal.mean():.3f} vs actual appearance {(1-m.y0).mean():.3f}; model p_app {m.p_app_m.mean():.3f}")
m["Pbin"] = pd.cut(m.P_cal, [0, .2, .4, .6, .8, .9, .95, 1.0])
t = m.groupby("Pbin", observed=True).apply(lambda g: pd.Series({"n": len(g), "P_cal": g.P_cal.mean(), "actual_app": (1-g.y0).mean(), "model_p_app": g.p_app_m.mean(), "xP control": g.control.mean(), "cond_AutoSub(mu/P)": (g.control/g.P_cal).mean(), "actual pts|played": g.pts[g.y0 == 0].mean()})).round(3)
P("Reliability of AutoSub's P(play) and of its conditional-points assumption (points when playing = forecast / P):\n" + t.to_string()); t.to_csv(HERE / "s5_autosub_reliability.csv")
e, lo, hi = boot(m, lambda df: pd.Series({"P_cal-actual": (df.P_cal - (1 - df.y0)).mean(), "model_p_app-actual": (df.p_app_m - (1 - df.y0)).mean()}), 150)
P(f"  mean P_cal - actual {e.iloc[0]:+.4f} [{lo[0]:+.4f},{hi[0]:+.4f}]; mean model p_app - actual {e.iloc[1]:+.4f} [{lo[1]:+.4f},{hi[1]:+.4f}]")
# does the conditional assumption mu/P preserve the mean? yes by construction; check correlation of E[pts|played] across players
play = m[m.y0 == 0]
P(f"  conditional on playing: mean actual {play.pts.mean():.3f}; mean AutoSub cond (control/P_cal) {(play.control/play.P_cal.clip(lower=.05)).mean():.3f}; mean model cond (structural/p_app) {play.cond_model.mean():.3f}")
for lab, sub in (("regulars", play[play.c_p_start_fx >= .9]), ("rotation .3-.7", play[(play.c_p_start_fx >= .3) & (play.c_p_start_fx < .7)]), ("fringe <.3", play[play.c_p_start_fx < .3])):
    P(f"     {lab:15s} n={len(sub):6d} actual pts|played {sub.pts.mean():.3f}; AutoSub cond {(sub.control/sub.P_cal.clip(lower=.05)).mean():.3f}; sd actual {sub.pts.std():.2f}")

# ---- Captain / vice: top forecast players per week
P("\n### E. Captaincy and vice-captaincy: non-appearance of the highest-forecast players (control forecast), by gameweek")
m["rank_c"] = m.groupby("gwid").control.rank(ascending=False, method="first")
top1 = m[m.rank_c == 1]; top3 = m[m.rank_c <= 3]; top10 = m[m.rank_c <= 10]
for lab, sub in (("top-1 forecast", top1), ("top-3", top3), ("top-10", top10)):
    P(f"  {lab:15s} n={len(sub):4d}: actual P(no appearance) {sub.y0.mean():.3f} (n_events={int(sub.y0.sum())}); model 1-p_app {sub.m0.mean():.3f}; AutoSub 1-P_cal {(1-sub.P_cal).mean():.3f}; actual start rate {sub.start_y.mean():.3f} vs p_start {sub.c_p_start_fx.mean():.3f}; mean pts {sub.pts.mean():.2f} vs control {sub.control.mean():.2f}")
# pairs among top-10 per week: joint non-appearance, same club vs different club
x = top10[["gwid", "team", "player_id", "y0", "P_cal", "m0", "control", "pts", "rank_c"]]
pr = x.merge(x, on="gwid", suffixes=("_a", "_b")); pr = pr[pr.player_id_a < pr.player_id_b]
pr["same"] = pr.team_a == pr.team_b
pr["j"] = pr.y0_a * pr.y0_b; pr["indep"] = (1 - pr.P_cal_a) * (1 - pr.P_cal_b)
for lab, g in (("same club", pr[pr.same]), ("different clubs", pr[~pr.same])):
    ga = {k: v for k, v in g.groupby("gwid")}; keys = np.array(list(ga.keys()))
    bb = [ (lambda z: z.j.sum() / max(z.indep.sum(), 1e-9))(pd.concat([ga[k] for k in rng.choice(keys, len(keys))])) for _ in range(300)]
    P(f"  top-10 pairs {lab:16s} n_pairs={len(g):5d}: observed P(both absent) {g.j.mean():.5f} vs independent (calibrated marginals) {g.indep.mean():.5f}; ratio {g.j.sum()/g.indep.sum():.2f} [{np.percentile(bb,2.5):.2f},{np.percentile(bb,97.5):.2f}]; observed joint events {int(g.j.sum())}")
# top-2 per week captain/vice
t2 = m[m.rank_c <= 2].pivot_table(index="gwid", columns="rank_c", values=["y0", "team", "pts", "control", "P_cal"], aggfunc="first")
t2.columns = [f"{a}{int(b)}" for a, b in t2.columns]
P(f"  captain=top1, vice=top2 forecast ({len(t2)} gameweeks): captain absent {t2.y01.mean():.3f} ({int(t2.y01.sum())} weeks); vice absent given captain absent {t2.y02[t2.y01 == 1].mean() if t2.y01.sum() else float('nan'):.2f}; both absent {int(((t2.y01 == 1) & (t2.y02 == 1)).sum())}; same club {(t2.team1 == t2.team2).mean():.2f}")
P(f"  mean realised points of the armband holder under 'vice takes over if captain absent' vs plain captain: {(np.where(t2.y01==1, t2.pts2, t2.pts1)).mean():.2f} vs {t2.pts1.mean():.2f} (n={len(t2)}); gain {(np.where(t2.y01==1, t2.pts2, t2.pts1)-t2.pts1).mean():+.3f}/week")

# ---- Bench Boost / squads: joint appearance of 15
P("\n### F. Joint appearance of 15-man squads (random plausible squads as in bench_boost_policy_history: legal 2/5/5/3, budget<=100, top-60% by forecast within position, c_xmins>=30)")
FORMS = [(d_, m_, f_) for d_ in (3, 4, 5) for m_ in (2, 3, 4, 5) for f_ in (1, 2, 3) if d_ + m_ + f_ == 10]
def xi_of(pos, fc):
    best = None
    by = {k: sorted([i for i in range(15) if pos[i] == k], key=lambda i: -fc[i]) for k in (1, 2, 3, 4)}
    for d_, m_, f_ in FORMS:
        xi = by[1][:1] + by[2][:d_] + by[3][:m_] + by[4][:f_]
        v = sum(fc[i] for i in xi) + max(fc[i] for i in xi)
        if best is None or v > best[0]: best = (v, xi)
    xi = best[1]; return xi, [i for i in range(15) if i not in xi]
pool_all = m[(m.c_xmins >= 30) & (m.price >= 4.0)].copy()
pool_all["pb"] = pd.qcut(pool_all.P_cal, 10, duplicates="drop")
m["p_tilde"] = np.nan
cal_pool = pool_all.groupby("pb", observed=True).apply(lambda g: pd.Series({"P_cal": g.P_cal.mean(), "act": (1 - g.y0).mean()}))
P("  pool-level re-calibration of AutoSub P(play) on the c_xmins>=30 pool (forecast-selected population):\n" + cal_pool.round(3).to_string())
m.loc[pool_all.index, "p_tilde"] = pool_all.pb.map(cal_pool.act.to_dict() if False else dict(zip(cal_pool.index, cal_pool.act))).astype(float)
recs = []
for gid, w in m.groupby("gwid"):
    w = w.set_index("player_id")
    pool = {k: w[(w.element_type == k) & (w.price >= 4.0) & (w.c_xmins >= 30)].sort_values("control", ascending=False) for k in (1, 2, 3, 4)}
    pool = {k: v.iloc[: max(int(len(v) * 0.6), 6)] for k, v in pool.items()}
    for q in range(60):
        for _ in range(100):
            pick = [*rng.choice(pool[1].index, 2, replace=False), *rng.choice(pool[2].index, 5, replace=False), *rng.choice(pool[3].index, 5, replace=False), *rng.choice(pool[4].index, 3, replace=False)]
            if sum(w.loc[i, "price"] for i in pick) <= 100.0: break
        else: continue
        sub = w.loc[pick]; pos = sub.element_type.tolist(); fc = sub.control.tolist()
        xi, bench = xi_of(pos, fc)
        ab = (1 - sub.y0.to_numpy()); pc = sub.P_cal.to_numpy(); pt = sub.p_tilde.fillna(sub.P_cal).to_numpy()
        teams = sub.team.to_numpy()
        recs.append({"gwid": gid, "n_absent15": float((1 - ab).sum()), "n_absent_xi": float((1 - ab)[xi].sum()), "n_absent_bench": float((1 - ab)[bench].sum()), "all15": float(ab.all()), "all_xi": float(ab[xi].all()),
                     "exp_absent15": float((1 - pc).sum()), "exp_absent_xi": float((1 - pc)[xi].sum()), "exp_absent_bench": float((1 - pc)[bench].sum()), "var15": float((pc * (1 - pc)).sum()), "var15_t": float((pt * (1 - pt)).sum()), "resid15": float((1 - ab).sum() - (1 - pt).sum()), "p_all15_t": float(np.prod(pt)), "p_all_xi_t": float(np.prod(pt[xi])), "p_all15_indep": float(np.prod(pc)), "p_all_xi_indep": float(np.prod(pc[xi])),
                     "n_absent_xi_bench_prod": float((1 - ab)[xi].sum() * (1 - ab)[bench].sum()), "sdteam": int(len(set(teams)))})
R = pd.DataFrame(recs)
P(f"  squad-weeks {len(R)} over {R.gwid.nunique()} gameweeks")
P(f"  mean number of squad players with 0 minutes: actual {R.n_absent15.mean():.3f} vs AutoSub-independent {R.exp_absent15.mean():.3f}; XI actual {R.n_absent_xi.mean():.3f} vs {R.exp_absent_xi.mean():.3f}; bench {R.n_absent_bench.mean():.3f} vs {R.exp_absent_bench.mean():.3f}")
P(f"  Var(number absent of 15): actual {R.n_absent15.var():.3f} vs independence {R.var15.mean():.3f} (ratio {R.n_absent15.var()/R.var15.mean():.2f}); mean absent per week varies by gameweek (weekly-average sd {R.groupby('gwid').n_absent15.mean().std():.3f})")
P(f"  P(all 11 XI appear): actual {R.all_xi.mean():.3f} vs independent {R.p_all_xi_indep.mean():.3f};  P(all 15 appear): actual {R.all15.mean():.4f} vs independent {R.p_all15_indep.mean():.4f}")
P(f"  after re-calibrating P(play) on this pool: Var(#absent - expected) {R.resid15.var():.3f} vs independence {R.var15_t.mean():.3f} (ratio {R.resid15.var()/R.var15_t.mean():.2f}); P(all 11 XI appear) actual {R.all_xi.mean():.3f} vs independent {R.p_all_xi_t.mean():.3f}; P(all 15) {R.all15.mean():.4f} vs {R.p_all15_t.mean():.4f}")
cx = np.corrcoef(R.n_absent_xi, R.n_absent_bench)[0, 1]
gk = {k: v for k, v in R.groupby("gwid")}; keys = np.array(list(gk.keys()))
bb = [np.corrcoef(*(lambda z: (z.n_absent_xi, z.n_absent_bench))(pd.concat([gk[k] for k in rng.choice(keys, len(keys))])))[0, 1] for _ in range(200)]
P(f"  corr(# XI absent, # bench absent) across squad-weeks: {cx:+.3f} [{np.percentile(bb,2.5):+.3f},{np.percentile(bb,97.5):+.3f}] (independent model -> ~0 after removing selection effects; XI/bench chosen by forecast)")
R.to_csv(OUT / "bb_squads.csv", index=False)
(HERE / "s5_log_b.txt").write_text("\n".join(log))
m.drop(columns=["Pbin"]).to_parquet(OUT / "m_states2.parquet")
