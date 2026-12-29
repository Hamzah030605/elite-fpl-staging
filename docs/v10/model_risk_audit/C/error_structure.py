"""Forecast-ERROR structure (errors, not forecasts): variance by position/lead, pairwise error correlations (team / side / GW factor),
persistence, calibration slope (population vs selected) and Monte-Carlo selection inflation. Descriptive, no tuning.
Usage: error_structure.py OUTFILE"""
from __future__ import annotations
import sys, pickle
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from clib import *
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/C")
D = pickle.load(open(SC / "D.pkl", "rb"))
out = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); out.append(s)

# ---------- long weekly table: one row per (season, k, lead, player) with F, A, e, pos, team, xm ----------
rows = []
for (s, k), d in D.items():
    for h in range(5):
        t = k + h
        rows.append(pd.DataFrame({"season": s, "k": k, "t": t, "lead": h, "pid": d.index, "pos": d.pos.values, "team": d.team.values, "xm": d.xm.values, "price": d.price.values, "own": d.own.values, "F": d[f"F{h}"].values, "A": d[f"A{h}"].values}))
L = pd.concat(rows, ignore_index=True)
L["e"] = L.A - L.F
L["side"] = np.where(L.pos <= 2, "def", "att")
P(f"weekly error table: {len(L):,} player-week-lead rows; decision weeks k=8..34 over 3 seasons ({len(D)} (season,k) blocks)")
P("\n(1) ERROR MOMENTS by position and lead (all players in universe)")
g = L.groupby(["pos", "lead"]).agg(n=("e", "size"), meanF=("F", "mean"), meanA=("A", "mean"), bias=("e", "mean"), sd=("e", "std"), sdF=("F", "std")).round(3)
P(g.unstack("lead").loc[:, ["bias", "sd"]].to_string())

# standardise: s(F,pos) = sqrt(quadratic fit of e^2 on F per pos) (descriptive, pooled)
L["s"] = np.nan
for p in (1, 2, 3, 4):
    m = L.pos == p
    c = np.polyfit(L.F[m], L.e[m] ** 2, 2)
    L.loc[m, "s"] = np.sqrt(np.clip(np.polyval(c, L.F[m]), 0.5, None))
L["z"] = (L.e - L.groupby(["pos"]).e.transform("mean")) / L.s

# ---------- pair correlations ----------
def pair_corr(df, keys_all, keys_grp):
    """average product of z over ordered pairs i!=j sharing keys_grp (within a keys_all block)."""
    num = den = 0.0
    for _, b in df.groupby(keys_all):
        for _, g in b.groupby(keys_grp):
            n = len(g)
            if n < 2: continue
            sz = g.z.sum(); num += sz * sz - (g.z ** 2).sum(); den += n * (n - 1)
    return num / den, den

st = L[(L.xm >= 60) & (L.lead == 0)]  # expected starters, weekly (lead 0)
P(f"\n(2) PAIRWISE CORRELATION OF STANDARDISED WEEKLY ERRORS (lead 0, expected starters xm>=60; n rows {len(st):,}); corr estimated as mean z_i z_j over pairs")
res = {}
for name, grp in [("same team, same side (GK/DEF with GK/DEF, MID/FWD with MID/FWD)", ["team", "side"]), ("same team (any)", ["team"]), ("same position, any team", ["pos"]), ("any pair in the gameweek", [])]:
    if grp == []:
        num = den = 0.0
        for _, b in st.groupby(["season", "t"]):
            n = len(b); sz = b.z.sum(); num += sz * sz - (b.z ** 2).sum(); den += n * (n - 1)
        r, dn = num / den, den
    else:
        r, dn = pair_corr(st, ["season", "t"], grp)
    res[name] = r
    P(f"  {name}: rho = {r:+.4f}  ({dn:,.0f} ordered pairs)")
# block bootstrap over gameweeks for team and all-pair rho
def boot_rho(grp, B=300, seed=3):
    rng = np.random.default_rng(seed)
    blocks = {key: b for key, b in st.groupby(["season", "t"])}
    keys = list(blocks)
    # pre-compute (num, den) per block
    nd = []
    for key in keys:
        b = blocks[key]; num = den = 0.0
        if grp == []:
            n = len(b); sz = b.z.sum(); num, den = sz * sz - (b.z ** 2).sum(), n * (n - 1)
        else:
            for _, g in b.groupby(grp):
                n = len(g)
                if n < 2: continue
                sz = g.z.sum(); num += sz * sz - (g.z ** 2).sum(); den += n * (n - 1)
        nd.append((num, den))
    nd = np.array(nd); vals = []
    for _ in range(B):
        ix = rng.integers(0, len(keys), len(keys)); vals.append(nd[ix, 0].sum() / nd[ix, 1].sum())
    return np.percentile(vals, [2.5, 97.5])
for name, grp in [("team+side", ["team", "side"]), ("team", ["team"]), ("GW-wide", [])]:
    ci = boot_rho(grp); P(f"  95% GW-block CI rho({name}): [{ci[0]:+.4f}, {ci[1]:+.4f}]")
sd_e = st.e.std()
P(f"  weekly error sd of an expected starter = {sd_e:.2f}; the engine's perturbation model (sensitivity.perturb) assumes multiplicative team_sd 0.10 / team_gw_sd 0.05 / gw_sd 0.05 / base 0.12(+rotation 0.25(1-xm)); for a 5-point player the implied TEAM-SHARED additive sd is {5*np.hypot(0.10,0.05):.2f} => implied teammate error correlation approx {(5*np.hypot(0.10,0.05))**2 / sd_e**2:.3f} (observed {res['same team, same side (GK/DEF with GK/DEF, MID/FWD with MID/FWD)']:+.3f} on standardised errors)")

# ---------- persistence: player-level error autocorrelation, and 5-week-sum variance ratio ----------
P("\n(3) PERSISTENT PLAYER-LEVEL ERROR")
w = L[L.lead == 0].sort_values(["season", "pid", "t"])
w["e_next"] = w.groupby(["season", "pid"]).e.shift(-1)
w["z_next"] = w.groupby(["season", "pid"]).z.shift(-1)
x = w[(w.xm >= 60)].dropna(subset=["z_next"])
P(f"  corr(z_t, z_t+1) same player, expected starters: {x.z.corr(x.z_next):+.4f} (n={len(x):,})")
d5 = []
for (s, k), d in D.items():
    if k + 4 > 38: continue
    F5 = d[[f"F{h}" for h in range(5)]].sum(axis=1); A5 = d[[f"A{h}" for h in range(5)]].sum(axis=1)
    d5.append(pd.DataFrame({"season": s, "k": k, "pid": d.index, "pos": d.pos, "price": d.price, "own": d.own, "xm": d.xm, "F5": F5, "A5": A5}))
W = pd.concat(d5, ignore_index=True)
W["e5"] = W.A5 - W.F5
sx = W[W.xm >= 60]
wk = L[(L.xm >= 60)].groupby("lead").e.var()
P(f"  var of 5-week-sum error (expected starters) = {sx.e5.var():.1f}; 5 x weekly error var = {5 * L[(L.xm >= 60)].e.var():.1f}; ratio = {sx.e5.var() / (5 * L[(L.xm >= 60)].e.var()):.3f} (1.0 = independent weeks; overlapping horizons share the persistent component)")

# ---------- calibration slope: population vs selected ----------
P("\n(4) CALIBRATION OF THE 5-WEEK FORECAST: population vs SELECTED sets (A5 on F5; within (season,k,position) demeaned)")
W["Fd"] = W.F5 - W.groupby(["season", "k", "pos"]).F5.transform("mean")
W["Ad"] = W.A5 - W.groupby(["season", "k", "pos"]).A5.transform("mean")
def slope(df):
    return np.polyfit(df.Fd, df.Ad, 1)[0] if len(df) > 20 else np.nan
blocks = {key: g for key, g in W.groupby(["season", "k"])}
def block_boot_stat(fn, B=400, seed=5, sub=None):
    rng = np.random.default_rng(seed); keys = list(blocks); vals = []
    for _ in range(B):
        ix = rng.integers(0, len(keys), len(keys)); vals.append(fn(pd.concat([blocks[keys[i]] for i in ix])))
    return np.percentile(vals, [2.5, 97.5])
for p in (1, 2, 3, 4):
    q = W[W.pos == p]
    ci = block_boot_stat(lambda df, p=p: slope(df[df.pos == p]))
    P(f"  position {p}: slope of A5 on F5 = {slope(q):.3f} [{ci[0]:.3f}, {ci[1]:.3f}] (n={len(q):,}); corr {q.Fd.corr(q.Ad):.3f}")
q = W
P(f"  all positions pooled slope = {slope(q):.3f}")
P("  selected = top-q by F5 within (season,k,position) | realised vs forecast mean per player over 5 weeks | gap = F5 - A5 (positive = overstated)")
P("  q       n     meanF5   meanA5   gap(sel)  gap(pop-in-pos)  excess gap   | slope within selected | predicted excess from pop slope")
beta_pos = {p: slope(W[W.pos == p]) for p in (1, 2, 3, 4)}
for qq in (0.5, 0.25, 0.10, 0.05, 0.02):
    sel = []
    for key, g in blocks.items():
        for p in (1, 2, 3, 4):
            gp = g[g.pos == p]
            k_ = max(1, int(round(len(gp) * qq)))
            sel.append(gp.nlargest(k_, "F5").assign(blk=f"{key[0]}|{key[1]}"))
    S = pd.concat(sel)
    pop_gap = (W.F5 - W.A5).mean()
    gap_sel = (S.F5 - S.A5).mean()
    # block bootstrap of excess gap
    rng = np.random.default_rng(11); bk = {k_: v for k_, v in S.groupby("blk")}; keys = list(bk); vals = []
    pg = {f"{k_[0]}|{k_[1]}": (v.F5 - v.A5).mean() for k_, v in blocks.items()}
    for _ in range(300):
        ix = rng.integers(0, len(keys), len(keys))
        vals.append(pd.concat([bk[keys[i]] for i in ix]).pipe(lambda df: (df.F5 - df.A5).mean()) - np.mean([pg[keys[i]] for i in ix]))
    ci = np.percentile(vals, [2.5, 97.5])
    # predicted excess from classical-error model with population slope
    pred = np.mean([(1 - beta_pos[int(r.pos)]) * (r.F5 - W[(W.season == r.season) & (W.k == r.k) & (W.pos == r.pos)].F5.mean()) for r in S.sample(min(len(S), 1500), random_state=1).itertuples()])
    sl = np.polyfit(S.F5, S.A5, 1)[0]
    P(f"  {qq:<5} {len(S):6d}  {S.F5.mean():7.2f}  {S.A5.mean():7.2f}  {gap_sel:+7.2f}   {pop_gap:+7.2f}        {gap_sel - pop_gap:+6.2f} [{ci[0]:+.2f},{ci[1]:+.2f}] | {sl:5.2f} | {pred:+.2f}")
# price-band selection (budget-constrained optimiser picks best forecast per price band)
P("  best-in-price-band selection (top 1 per position per 0.5m price band) -- what a budget-constrained optimiser sees:")
sel = []
for key, g in blocks.items():
    g = g.assign(band=(g.price * 2).round() / 2)
    sel.append(g.sort_values("F5", ascending=False).groupby(["pos", "band"]).head(1).assign(blk=f"{key[0]}|{key[1]}"))
S = pd.concat(sel); S = S[S.xm >= 30]
bandgap = (S.F5 - S.A5).mean(); P(f"    n={len(S):,}: F5 {S.F5.mean():.2f} vs A5 {S.A5.mean():.2f}: gap {bandgap:+.2f}; population gap {(W.F5 - W.A5).mean():+.2f}")

# ---------- Monte-Carlo selection inflation under estimated error structure ----------
P("\n(5) MONTE-CARLO: expected inflation of the max/top-n of noisy forecasts, independent vs team-dependent forecast errors")
rng = np.random.default_rng(2)
beta = float(np.mean(list(beta_pos.values())))
P(f"  mean population slope beta = {beta:.3f} -> under classical errors var(u)/var(F) = {1 - beta:.3f}")
rho_team = max(res['same team, same side (GK/DEF with GK/DEF, MID/FWD with MID/FWD)'], 0.0)
def mc(N=180, nsel=11, rho=0.0, n_team=20, noise_frac=1 - beta, B=4000):
    infl = []; selm = []
    team = np.repeat(np.arange(n_team), N // n_team)
    for _ in range(B):
        m = rng.normal(0, 1.0, N)  # true expectation (unit sd), forecast sd then 1/sqrt(beta)
        sd_u = np.sqrt(noise_frac / (1 - noise_frac))  # var(f)=1+sd_u^2 ; slope = 1/(1+sd_u^2)... (classical: f = m + u)
        tf = rng.normal(0, 1, n_team)[team]
        u = sd_u * (np.sqrt(rho) * tf + np.sqrt(1 - rho) * rng.normal(0, 1, N))
        f = m + u
        ix = np.argsort(-f)[:nsel]
        infl.append((f[ix] - m[ix]).sum()); selm.append(f[ix].sum() - f.mean() * nsel)
    return np.mean(infl), np.std(infl), np.mean(selm)
for nsel, N in ((1, 180), (5, 180), (11, 180), (11, 60), (4, 40)):
    a = mc(N=N, nsel=nsel, rho=0.0)
    b = mc(N=N, nsel=nsel, rho=0.3)
    P(f"  choose top {nsel:2d} of {N:3d}: inflation (sum of f-m, in units of sd(true expectation)) independent errors {a[0]:.2f} (sd {a[1]:.2f}); with team-correlated errors rho=0.3 {b[0]:.2f} (sd {b[1]:.2f}); share of selected forecast surplus that is noise {a[0] / a[2]:.2f}")
Path(sys.argv[1]).write_text("\n".join(out))
