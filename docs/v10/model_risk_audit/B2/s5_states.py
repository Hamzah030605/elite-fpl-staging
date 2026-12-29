"""B2 Section 5: minutes-state distribution (model-implied vs realised), bias decomposition, teammate start dependence."""
import numpy as np, pandas as pd, sys
from pathlib import Path
OUT = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B2")
HERE = Path(__file__).parent
rng = np.random.default_rng(11)
d = pd.read_parquet(OUT / "base.parquet")
log = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); log.append(s)

m = d[d.matched & (d.n == 1) & (d.nfix == 1)].copy()
m["gwid"] = m.season + "_" + m.t.astype(str)
P(f"## Section 5 data: lead-0 walk-forward, single-fixture matched rows n={len(m)}, gameweek blocks={m.gwid.nunique()}")
m["y0"] = (m.minutes == 0).astype(float); m["y1"] = ((m.minutes > 0) & (m.minutes < 60)).astype(float); m["y2"] = (m.minutes >= 60).astype(float)
m["m0"] = 1 - m.p_app_m.clip(0, 1); m["m1"] = (m.p_app_m - m.c_p60).clip(0, 1); m["m2"] = m.c_p60
m["ps_bin"] = pd.cut(m.c_p_start_fx, [-.01, .1, .3, .5, .7, .9, 1.01], labels=["<.1", ".1-.3", ".3-.5", ".5-.7", ".7-.9", ">=.9"])
m["xp"] = m.structural
m["xp_dec"] = pd.qcut(m.control.rank(method="first"), 10, labels=False)

blocks = m.gwid.unique()
def boot(df, fn, B=400):
    """gameweek-block bootstrap of fn(df) -> float or Series; returns (est, lo, hi)."""
    est = fn(df)
    g = {k: v for k, v in df.groupby("gwid")}
    keys = np.array(list(g.keys()))
    res = []
    for _ in range(B):
        pick = rng.choice(keys, len(keys))
        res.append(fn(pd.concat([g[k] for k in pick])))
    r = np.array(res)
    return est, np.nanpercentile(r, 2.5, axis=0), np.nanpercentile(r, 97.5, axis=0)

# ---------------- A. state distribution model vs actual
def state_tab(df):
    return pd.Series({"P0_model": df.m0.mean(), "P0_act": df.y0.mean(), "P1_59_model": df.m1.mean(), "P1_59_act": df.y1.mean(), "P60_model": df.m2.mean(), "P60_act": df.y2.mean(),
                      "start_model": df.c_p_start_fx.mean(), "start_act": df.start_y.mean(), "xmins_model": df.c_xmins.mean(), "minutes_act": df.minutes.mean(), "n": len(df)})
P("\n### A. Minutes-state distribution, model-implied vs realised, by group (structural minutes model, c_p_start_fx/c_p60/(c_pts_app-c_p60))")
rows = []
for gname, key in (("ALL", None), ("pos", "pos"), ("p_start bin", "ps_bin"), ("season", "season")):
    if key is None:
        t = state_tab(m).to_frame().T; t.insert(0, "group", "ALL"); rows.append(t)
    else:
        t = m.groupby(key, observed=True).apply(state_tab).reset_index().rename(columns={key: "group"}); t["group"] = key + "=" + t["group"].astype(str); rows.append(t)
A = pd.concat(rows).round(3)
P(A.to_string(index=False)); A.to_csv(HERE / "s5_state_distribution.csv", index=False)
# bootstrap CI on differences for key groups
P("\nBlock-bootstrap (gameweek) 95% intervals for model - actual:")
for lab, sub in (("ALL", m), ("regulars p_start>=.9", m[m.c_p_start_fx >= .9]), ("p_start .5-.9", m[(m.c_p_start_fx >= .5) & (m.c_p_start_fx < .9)]), ("p_start <.5", m[m.c_p_start_fx < .5])):
    f = lambda df: pd.Series({"d_P0": (df.m0 - df.y0).mean(), "d_P1_59": (df.m1 - df.y1).mean(), "d_P60": (df.m2 - df.y2).mean(), "d_start": (df.c_p_start_fx - df.start_y).mean(), "d_xmins": (df.c_xmins - df.minutes).mean()})
    e, lo, hi = boot(sub, f, 300)
    P(f"  {lab:22s} n={len(sub):6d} " + "; ".join(f"{k} {e[k]:+.3f} [{lo[i]:+.3f},{hi[i]:+.3f}]" for i, k in enumerate(e.index)))

# ---------------- B. decomposition of the points bias into the minutes-state part
P("\n### B. Decomposition of expected-points bias: F(model) - A(actual) = [sum_s (pi_model - pi_act) mu_s]  (minutes-state-probability error, holding realised state-conditional mean points)  +  residual (scoring intensity given state, plus linearisation)")
# state-conditional realised mean points by position x state (in-sample; only used for the contrast)
m["st3"] = np.select([m.y0 == 1, m.y1 == 1], [0, 1], 2)
mu = m.groupby(["pos", "st3"]).pts.mean().unstack()
P("realised mean points by position x state [0 none, 1 appeared <60, 2 60+]:\n" + mu.round(3).to_string())
muv = m.apply(lambda r: 0, axis=1)  # placeholder for vectorisation
mu_arr = np.column_stack([m.pos.map(mu[s]).to_numpy() for s in (0, 1, 2)])
m["F1"] = m.m0 * mu_arr[:, 0] + m.m1 * mu_arr[:, 1] + m.m2 * mu_arr[:, 2]  # model state probs x realised conditional means
m["A1"] = m.y0 * mu_arr[:, 0] + m.y1 * mu_arr[:, 1] + m.y2 * mu_arr[:, 2]
def dec(df):
    return pd.Series({"F_struct-A": (df.structural - df.pts).mean(), "F_control-A": (df.control - df.pts).mean(), "state_part(F1-A1)": (df.F1 - df.A1).mean(),
                      "intensity_resid(F-A-state)": ((df.structural - df.pts) - (df.F1 - df.A1)).mean(), "n": len(df)})
rows = []
for lab, sub in (("ALL", m),) + tuple((f"pos={p}", m[m.pos == p]) for p in ("GK", "DEF", "MID", "FWD")) + tuple((f"p_start {b}", m[m.ps_bin == b]) for b in m.ps_bin.cat.categories) + (("regulars>=.9 DEF", m[(m.c_p_start_fx >= .9) & (m.pos == "DEF")]), ("regulars>=.9 MID", m[(m.c_p_start_fx >= .9) & (m.pos == "MID")]), ("regulars>=.9 FWD", m[(m.c_p_start_fx >= .9) & (m.pos == "FWD")]), ("regulars>=.9 GK", m[(m.c_p_start_fx >= .9) & (m.pos == "GK")])):
    e, lo, hi = boot(sub, dec, 200)
    rows.append({"group": lab, **{k: f"{e[k]:+.3f} [{lo[i]:+.3f},{hi[i]:+.3f}]" if k != "n" else int(e[k]) for i, k in enumerate(e.index)}})
Dd = pd.DataFrame(rows); P(Dd.to_string(index=False)); Dd.to_csv(HERE / "s5_bias_decomposition.csv", index=False)
# by control expected-points decile
P("\nBias by control-forecast decile (mean actual - control forecast; deciles of control xP):")
t = m.groupby("xp_dec").apply(lambda g: pd.Series({"xP_control": g.control.mean(), "actual": g.pts.mean(), "act-fc": (g.pts - g.control).mean(), "struct act-fc": (g.pts - g.structural).mean(), "P(appear) model": g.p_app_m.mean(), "P(appear) act": (1 - g.y0).mean(), "state_part": (g.F1 - g.A1).mean(), "n": len(g)})).round(3)
P(t.to_string())
# conditional on appearance
app = m[m.y0 == 0]
P("\nConditional on appearing: mean actual points vs model-implied conditional (structural xP / p_app):")
m["cond_model"] = m.structural / m.p_app_m.clip(lower=0.02)
for lab, sub in (("regulars>=.9", m[m.c_p_start_fx >= .9]), ("p_start .5-.9", m[(m.c_p_start_fx >= .5) & (m.c_p_start_fx < .9)]), ("p_start<.5", m[m.c_p_start_fx < .5])):
    a = sub[sub.y0 == 0]
    P(f"  {lab:14s} n_app={len(a):6d}: actual pts|app {a.pts.mean():.3f}; model cond (xP/p_app, weighted by appearance) {np.average(a.cond_model):.3f}; actual minutes|app {a.minutes.mean():.1f}")

# ---------------- C. linearisation test: expected-minutes proxy vs states
P("\n### C. 'Expected minutes as equivalent to a minutes distribution' test (non-linearity of appearance points)")
# appearance points if one only knew E[min]: use realised mapping pts_app = f(minutes) on average via 2*min(...) -> compare against exact state-based appearance points.
m["app_pts_state"] = 2 * m.m2 + 1 * m.m1
m["app_pts_linear_proxy"] = (m.c_xmins / 90.0) * 2.0   # naive: 2 points x fraction of 90 minutes
m["app_pts_actual"] = 2 * m.y2 + 1 * m.y1
for lab, sub in (("ALL", m), ("regulars>=.9", m[m.c_p_start_fx >= .9]), ("p_start<.5", m[m.c_p_start_fx < .5])):
    P(f"  {lab:14s} appearance pts: actual {sub.app_pts_actual.mean():.3f}; model state-based {sub.app_pts_state.mean():.3f}; naive linear-in-E[min] {sub.app_pts_linear_proxy.mean():.3f}; RMSE state {np.sqrt(((sub.app_pts_state-sub.app_pts_actual)**2).mean()):.3f} vs linear {np.sqrt(((sub.app_pts_linear_proxy-sub.app_pts_actual)**2).mean()):.3f}")
# CS points need 60 min: P(cs pts) realised: cs & >=60 min vs model p60*p_cs
m["cs_y"] = ((m.cs > 0) & (m.minutes >= 60)).astype(float)
for p in ("GK", "DEF"):
    sub = m[(m.pos == p)]
    P(f"  {p}: realised P(CS point) {sub.cs_y.mean():.3f}; model p60*p_cs {(sub.c_p60*sub.c_p_cs).mean():.3f}; 'p_cs only (team CS)' {sub.c_p_cs.mean():.3f}; actual team clean sheet rate {((np.where(sub.home.astype(bool), sub.ta, sub.th))==0).mean():.3f}")
# CS points share error
for p, w in (("GK", 4), ("DEF", 4)):
    sub = m[m.pos == p]
    P(f"  {p}: model CS pts {sub.c_pts_cs.mean():.3f} vs realised {w*sub.cs_y.mean():.3f} per player-week; of the gap, minutes (p60) part = {w*((sub.c_p60-sub.y2)*sub.c_p_cs).mean():+.3f}")

# ---------------- D. teammate start dependence
P("\n### D. Teammate start-probability dependence (competition within club and position)")
m["r"] = m.start_y - m.c_p_start_fx.clip(0, 1)
tg = m.groupby(["season", "t", "team"]).agg(sum_p=("c_p_start_fx", "sum"), sum_start=("start_y", "sum"), n=("r", "size")).reset_index()
P(f"  per team-gameweek (within the forecast universe, n={len(tg)}): sum of model start probs {tg.sum_p.mean():.2f} vs realised starters {tg.sum_start.mean():.2f} (11 per team in the full squad); universe covers {tg.sum_start.mean()/11:.0%} of starting slots")
a = tg.assign(gwid=tg.season + "_" + tg.t.astype(str)); a["d"] = a.sum_p - a.sum_start
g = {k: v for k, v in a.groupby("gwid")}; keys = np.array(list(g.keys()))
bs = [pd.concat([g[k] for k in rng.choice(keys, len(keys))]).d.mean() for _ in range(300)]
P(f"  team-level over-count of starters (model sum p - realised): {a.d.mean():+.2f} [{np.percentile(bs,2.5):+.2f},{np.percentile(bs,97.5):+.2f}] per team-week; sd of realised starters {a.sum_start.std():.2f} vs independent-model sqrt(sum p(1-p)) {np.sqrt(m.groupby(['season','t','team']).apply(lambda x: (x.c_p_start_fx.clip(0,1)*(1-x.c_p_start_fx.clip(0,1))).sum()).mean()):.2f}")
# pairs: same team, same position
def pair_stats(df, same_pos=True, cond=None):
    x = df[["gwid", "team", "pos", "r", "c_p_start_fx", "player_id"]]
    mg = x.merge(x, on=["gwid", "team"], suffixes=("_a", "_b"))
    mg = mg[mg.player_id_a < mg.player_id_b]
    mg = mg[(mg.pos_a == mg.pos_b)] if same_pos else mg[mg.pos_a != mg.pos_b]
    if cond: mg = mg[cond(mg)]
    return mg
def pair_summary(mg):
    return pd.Series({"n_pairs": len(mg), "mean r_a r_b": (mg.r_a * mg.r_b).mean(), "corr": np.corrcoef(mg.r_a, mg.r_b)[0, 1] if len(mg) > 5 else np.nan})
classes = {
  "same club, same position, both p in (.15,.85) [competing]": (True, lambda g: (g.c_p_start_fx_a.between(.15, .85)) & (g.c_p_start_fx_b.between(.15, .85))),
  "same club, same position, one >=.9 and other <.5 [incumbent+backup]": (True, lambda g: ((g.c_p_start_fx_a >= .9) & (g.c_p_start_fx_b < .5)) | ((g.c_p_start_fx_b >= .9) & (g.c_p_start_fx_a < .5))),
  "same club, same position, both >=.9 [two regulars]": (True, lambda g: (g.c_p_start_fx_a >= .9) & (g.c_p_start_fx_b >= .9)),
  "same club, different position, both >=.9": (False, lambda g: (g.c_p_start_fx_a >= .9) & (g.c_p_start_fx_b >= .9)),
  "same club, different position, any": (False, None),
  "same club, same position, any": (True, None),
}
rows = []
for lab, (sp, cd) in classes.items():
    mg = pair_stats(m, sp, cd)
    gk = {k: v for k, v in mg.groupby("gwid")}; keys = np.array(list(gk.keys()))
    est = pair_summary(mg)
    bb = [ (lambda z: (z.r_a*z.r_b).mean())(pd.concat([gk[k] for k in rng.choice(keys, len(keys))])) for _ in range(150)]
    rows.append({"class": lab, "n_pairs": int(est.n_pairs), "E[r_a r_b]": round(est["mean r_a r_b"], 4), "ci95": f"[{np.percentile(bb,2.5):+.4f},{np.percentile(bb,97.5):+.4f}]", "corr": round(est["corr"], 3)})
Pt = pd.DataFrame(rows); P(Pt.to_string(index=False)); Pt.to_csv(HERE / "s5_teammate_start_pairs.csv", index=False)
# competing GK pair: exactly one GK starts
gkp = m[m.pos == "GK"].groupby(["gwid", "team"]).agg(n=("r", "size"), sp=("c_p_start_fx", "sum"), ss=("start_y", "sum")).reset_index()
gk2 = gkp[gkp.n >= 2]
P(f"  GK pairs (2+ GKs in universe): n={len(gk2)} team-weeks; sum of model start probs {gk2.sp.mean():.2f} vs realised starters {gk2.ss.mean():.2f} (must be <=1)")
# within-team same-position count variance (defenders): var of number started vs sum p(1-p)
for p in ("GK", "DEF", "MID", "FWD"):
    s = m[m.pos == p].groupby(["gwid", "team"]).agg(ss=("start_y", "sum"), sp=("c_p_start_fx", "sum"), v=("c_p_start_fx", lambda x: (x.clip(0,1)*(1-x.clip(0,1))).sum())).reset_index()
    P(f"  {p}: team-week count of starters: mean model {s.sp.mean():.2f} vs actual {s.ss.mean():.2f}; var actual {s.ss.var():.2f} vs independent-model {s.v.mean():.2f}  (ratio {s.ss.var()/s.v.mean():.2f})")
# residual centred version: variance of (ss - sp)
for p in ("DEF", "MID", "FWD"):
    s = m[m.pos == p].groupby(["gwid", "team"]).agg(ss=("start_y", "sum"), sp=("c_p_start_fx", "sum"), v=("c_p_start_fx", lambda x: (x.clip(0,1)*(1-x.clip(0,1))).sum())).reset_index()
    P(f"  {p}: Var(starters - model sum p) = {(s.ss - s.sp).var():.2f} vs independent-model {s.v.mean():.2f}")
(HERE / "s5_log_a.txt").write_text("\n".join(log))
m.to_parquet(OUT / "m_states.parquet")
