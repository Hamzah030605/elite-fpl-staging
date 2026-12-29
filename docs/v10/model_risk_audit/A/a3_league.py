#!/usr/bin/env python3
"""Audit workstream A, section 13: mini-league (GR Storage FPL, id 1866928, 8 managers). Read-only; official data fetched 2026-12-28T16:16:16Z.
Parts: (1) state/overlap/chips, (2) calibration of weekly pair probabilities with the CORRECT shared-player covariance (held out: GW10-16),
(3) persistent-skill variance component, (4) illustrative Monte Carlo to GW38 (two regimes), (5) maximise-expected vs variance-seeking comparison.
All probabilities from (4)-(5) are ILLUSTRATIVE (one season, 17 weeks of history, no repeated seasons to calibrate a title probability).
Run: PYTHONPATH=$HOME/elite-fpl-staging-2/src PYTHONWARNINGS=ignore nice -n 15 python a3_league.py"""
import json, itertools
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import milp, LinearConstraint, Bounds

SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10")
PM = SC / "gw17pm"; OFF = PM / "official"; OFF17 = PM / "official_20261228T161616Z"
RUN = SC / "gw17g/ledger/engine/GW17/20261226T093157Z-10368"
OUT = Path(__file__).parent
log = open(OUT / "a3_league_results.txt", "w")
def P(*a):
    s = " ".join(str(x) for x in a); print(s); log.write(s + "\n"); log.flush()
rng = np.random.default_rng(13)
ENT = {6584976: "Steve", 5804101: "Hamzah", 5218048: "Louis", 582104: "Cliff", 2625640: "Mark", 8695830: "Mason", 7221677: "Daniel", 8762681: "Chris"}
NAMES = list(ENT.values()); OWN = "Hamzah"
bs = json.load(open(OFF17 / "bootstrap-static.json")); el = {e["id"]: e for e in bs["elements"]}
H = {n: json.load(open(OFF17 / ("entry_5804101_history.json" if e == 5804101 else f"lg_hist_{e}.json"))) for e, n in ENT.items()}
M = pd.DataFrame({n: [r["points"] for r in H[n]["current"]] for n in NAMES}); M.index = range(1, 18)
TOT = {n: H[n]["current"][-1]["total_points"] for n in NAMES}
P("=== 13.1 state after GW17 (final) ===")
P("totals:", TOT, "| gap Steve-owner:", TOT["Steve"] - TOT[OWN])
P("weekly mean GW1-17:", M.mean().round(1).to_dict()); P("weekly sd GW1-17:", M.std().round(1).to_dict())
chips = {n: [c["name"] for c in H[n]["chips"]] for n in NAMES}
FIRST = {"bboost", "3xc", "wildcard", "freehit"}
left = {n: sorted(FIRST - set(chips[n])) for n in NAMES}
P("first-half chips used:", chips); P("first-half chips LEFT (must be played by the GW19 deadline or lost; fresh set from GW20):", left)
sq, cap, chip17 = {}, {}, {}
for e, n in ENT.items():
    p = json.load(open(OFF17 / ("picks_event_17.json" if e == 5804101 else f"lg_picks17_{e}.json")))
    sq[n] = [q["element"] for q in sorted(p["picks"], key=lambda q: q["position"])]
    cap[n] = [q["element"] for q in p["picks"] if q["is_captain"]][0]; chip17[n] = p.get("active_chip")
ov = pd.DataFrame([[len(set(sq[a]) & set(sq[b])) for b in NAMES] for a in NAMES], index=NAMES, columns=NAMES)
P("GW17 squad overlap (players in common):\n" + ov.to_string())
cnt = pd.Series([i for n in NAMES for i in sq[n]]).value_counts()
P("owner players by number of OTHER managers who hold them:", sorted([(el[i]["web_name"], int(cnt[i]) - 1) for i in sq[OWN]], key=lambda x: x[1]))
P("owner differentials vs Steve (not held by Steve):", sorted(el[i]["web_name"] for i in set(sq[OWN]) - set(sq["Steve"])), "| Steve-only:", sorted(el[i]["web_name"] for i in set(sq["Steve"]) - set(sq[OWN])))
P("captains GW17:", {n: el[cap[n]]["web_name"] for n in NAMES}, "-> 7 of 8 captain Haaland: captaincy is a SHARED bet with every rival except Chris")

# ================= 13.2 calibration of weekly pair probabilities with correct covariance =================
W2 = pd.read_parquet(PM / "out/wf_struct_gw3_16.parquet").set_index(["event", "player_id"])
live = {g: {x["id"]: x["stats"]["total_points"] for x in json.load(open(OFF / f"live_event_{g}.json"))["elements"]} for g in range(3, 17)}
mw = {}
for e, n in ENT.items():
    for g in range(3, 17):
        try: p = json.load(open(OFF / (f"picks_event_{g}.json" if e == 5804101 else f"lg_picks_{e}_{g}.json")))
        except Exception: continue
        ch = p.get("active_chip"); w = {}
        for q in p["picks"]:
            m = q["multiplier"]
            if ch == "bboost" and q["position"] > 11: m = 1
            if m: w[q["element"]] = m
        mw[(n, g)] = (w, ch)
rows = []
for g in range(3, 17):
    for a, b in itertools.combinations(NAMES, 2):
        if (a, g) not in mw or (b, g) not in mw: continue
        wa, wb = mw[(a, g)][0], mw[(b, g)][0]
        keys = set(wa) | set(wb)
        mu_d = vi = vc = vsum_a = vsum_b = 0.0; real = 0.0
        for i in keys:
            xp, xv = (W2.xp.get((g, i), 1.0), W2.xp_var.get((g, i), 4.0)) if (g, i) in W2.index else (1.0, 4.0)
            da = wa.get(i, 0) - wb.get(i, 0)
            mu_d += da * xp; vc += da * da * xv; vi += (wa.get(i, 0) ** 2 + wb.get(i, 0) ** 2) * xv
            real += da * live[g].get(i, 0)
        shared = len(set(wa) & set(wb))
        rows.append(dict(gw=g, a=a, b=b, mu=mu_d, v_ind=vi, v_cov=vc, real=real, shared=shared, y=float(real > 0) + 0.5 * float(real == 0)))
Q = pd.DataFrame(rows)
Q["z_ind"] = (Q.real - Q.mu) / np.sqrt(Q.v_ind); Q["z_cov"] = (Q.real - Q.mu) / np.sqrt(Q.v_cov)
P(f"\n=== 13.2 calibration: {len(Q)} pair-weeks = 28 pairs x 14 GWs (112 manager-weeks; NOT 392 independent observations; pairs within a GW share players and each other) ===")
P(f"standardised pair-difference z: independent-managers variance (league_calibration.py method, ignores shared players): mean {Q.z_ind.mean():+.3f} sd {Q.z_ind.std():.3f}")
P(f"                              shared-player-correct variance (sum (w_a-w_b)^2 var):                         mean {Q.z_cov.mean():+.3f} sd {Q.z_cov.std():.3f}")
P(f"  variance ratio (independent / correct) mean {np.mean(Q.v_ind / Q.v_cov):.2f}; mean shared players per pair {Q.shared.mean():.1f}")
P("  => the earlier z-sd 1.07 'calibration' is partly a cancellation: model variance understated by 1.65x at player level (see a2) but covariance ignored (overstates) ")

# multi-week windows (cumulative difference) with the shared-player-correct variance
for kk in (1, 3, 5, 7):
    zs = []
    for (a_, b_), d_ in Q.groupby(["a", "b"]):
        d_ = d_.sort_values("gw")
        for st in range(len(d_) - kk + 1):
            w_ = d_.iloc[st:st + kk]; zs.append((w_.real.sum() - w_.mu.sum()) / np.sqrt(w_.v_cov.sum()))
    zs = np.array(zs); P(f"  {kk}-GW windows (overlapping, n={len(zs)}): sd of standardised cumulative difference (correct covariance, kappa=1) {zs.std():.3f}, mean {zs.mean():+.3f}")
A, B = Q[Q.gw <= 9], Q[Q.gw >= 10]
k_cov = A.z_cov.std(); k_ind = A.z_ind.std()
for lab, d, k in (("train GW3-9 (kappa fitted)", A, k_cov), ("TEST GW10-16 (held out)", B, k_cov)):
    p = norm.cdf(d.mu / (k * np.sqrt(d.v_cov))); pi = norm.cdf(d.mu / (k_ind * np.sqrt(d.v_ind)))
    P(f"  {lab}: n={len(d)} z_cov sd {d.z_cov.std():.3f} (kappa={k:.3f}) Brier(shared-correct) {((p - d.y) ** 2).mean():.4f}  Brier(old independent, fitted) {((pi - d.y) ** 2).mean():.4f}  always-50% {((0.5 - d.y) ** 2).mean():.4f}")
pt = norm.cdf(B.mu / (k_cov * np.sqrt(B.v_cov)))
bins = pd.cut(pt, [0, .35, .45, .55, .65, 1]); t = pd.DataFrame({"p": pt, "y": B.y, "bin": bins}).groupby("bin", observed=True).agg(n=("y", "size"), pred=("p", "mean"), act=("y", "mean")).round(3)
P("  held-out reliability (shared-correct):\n" + t.to_string())
# block bootstrap over GWs of Brier skill
gws = sorted(B.gw.unique()); bsk = []
for _ in range(1000):
    s = rng.choice(gws, len(gws)); d = pd.concat([B[B.gw == g_] for g_ in s]); p_ = norm.cdf(d.mu / (k_cov * np.sqrt(d.v_cov)))
    bsk.append(((0.5 - d.y) ** 2).mean() - ((p_ - d.y) ** 2).mean())
P(f"  held-out Brier skill vs 50%: {np.mean(bsk):+.4f}, GW-block bootstrap 95% CI [{np.percentile(bsk, 2.5):+.4f}, {np.percentile(bsk, 97.5):+.4f}] (n_GW=7: low power)")
P("  CALIBRATION POSSIBLE: weekly pair win probability (held-out, 7 GWs) and multi-week difference z. IMPOSSIBLE with 1 season: calibration of a season-long title probability (one realisation).")

# ================= 13.3 persistent skill =================
within = M.var().mean(); means = M.mean(); n_w = len(M)
tau2 = max(0.0, means.var() - within / n_w); shr = tau2 / (tau2 + within / n_w) if tau2 > 0 else 0.0
P(f"\n=== 13.3 manager-level persistent skill (GW1-17 weekly points; 8 managers) ===\nwithin-manager weekly variance {within:.0f} (sd {np.sqrt(within):.1f}); variance of the 8 means {means.var():.2f}; sampling variance of a mean {within / n_w:.2f}; between-manager skill variance tau^2 {tau2:.2f}; shrinkage factor {shr:.2f}")
h1 = M.iloc[:9].mean(); h2 = M.iloc[9:].mean()
P(f"split-half correlation of manager means (GW1-9 vs GW10-17): {np.corrcoef(h1, h2)[0, 1]:+.2f} (n=8 managers; very noisy)")
skill = (means - means.mean()) * shr
P("shrunk skill (pts/week vs league mean):", skill.round(2).to_dict())
E = pd.read_parquet(RUN / "engines.parquet"); E = E.set_index(["t", "player_id"])
cc = E.control.to_dict(); ss = E.sd.to_dict()
D = W2.reset_index(); D = D[(D.xp_var > 0) & (D.xmins >= 30)]; D["z"] = (D.pts - D.xp) / np.sqrt(D.xp_var)
zpool = {k: (v.z.values - v.z.mean()) / v.z.std() for k, v in D.groupby("element_type")}
KAPPA = float(Q.z_cov.std())   # scale on model variance from the shared-correct calibration over all 14 GWs (train 1.29, held-out 1.55: unstable); engine sd is the control model sd
P(f"player-level noise: engine sd x kappa {KAPPA:.2f}, standardised empirical z pool by position (GW3-16)")

# ================= 13.4 Monte Carlo =================
FORMS = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]
def pick(pos, v):
    by = {k: sorted([i for i in range(15) if pos[i] == k], key=lambda i: -v[i]) for k in (1, 2, 3, 4)}
    best = (-1e9, None)
    for d, m, f in FORMS:
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
        val = sum(v[i] for i in xi) + max(v[i] for i in xi)
        if val > best[0]: best = (val, xi)
    return best[1]
BBNET = 0.77   # net/gross Bench Boost ratio: GW19 control net 10.35 vs gross 13.4 (GW17 post-mortem section I)
N = 20000
WKS_A = [18, 19, 20, 21]
owned = sorted({i for n in NAMES for i in sq[n]})
idx = {i: j for j, i in enumerate(owned)}
Y = {}
for t in WKS_A:
    mu = np.array([float(cc.get((t, i), 1.0)) for i in owned]); sd = np.array([float(ss.get((t, i), 2.0)) for i in owned]) * KAPPA
    pos_ = np.array([el[i]["element_type"] for i in owned])
    z = np.empty((N, len(owned)))
    for j in range(len(owned)): z[:, j] = rng.choice(zpool[pos_[j]], N)
    Y[t] = mu + sd * z
def xi_cap(n, t):
    s = sq[n]; pos = np.array([el[i]["element_type"] for i in s]); v = np.array([float(cc.get((t, i), 1.0)) for i in s])
    xi = pick(pos, v); ci = xi[int(np.argmax(v[xi]))]
    return [idx[s[k]] for k in xi], idx[s[ci]], [idx[s[k]] for k in range(15) if k not in xi]
def score_A(n, t, bb=False, tc=False):
    xi, c, bench = xi_cap(n, t); y = Y[t]
    s = y[:, xi].sum(1) + y[:, c] * (2 if tc else 1)
    if bb: s = s + BBNET * y[:, bench].sum(1)
    return s
mu_week = {(n, t): float(np.mean(score_A(n, t))) for n in NAMES for t in WKS_A}
P("\n=== 13.4 forward expectation, GW18-21, static GW17 squads (control xP, XI/captain re-chosen weekly) ===")
P(pd.DataFrame({n: [mu_week[(n, t)] for t in WKS_A] for n in NAMES}, index=WKS_A).round(1).to_string())
# FH uplift estimate (MILP) for GW18 and GW19
def fh_uplift(t, budget):
    ids = [i for i in el if (t, i) in cc]; v = np.array([float(cc[(t, i)]) for i in ids]); pos = np.array([el[i]["element_type"] for i in ids]); cost = np.array([el[i]["now_cost"] / 10 for i in ids]); team = np.array([el[i]["team"] for i in ids])
    n = len(ids)  # variables: squad s_i, xi x_i, cap c_i
    c = -np.concatenate([np.zeros(n), v, v])
    A, lo, hi = [], [], []
    def row(d, l, h): A.append(d); lo.append(l); hi.append(h)
    row(np.concatenate([cost, np.zeros(2 * n)]), 0, budget)
    for k, cnt_ in ((1, 2), (2, 5), (3, 5), (4, 5 if False else 3)):
        r = np.zeros(3 * n); r[:n][pos == k] = 1; row(r, cnt_, cnt_)
    for tm in set(team):
        r = np.zeros(3 * n); r[:n][team == tm] = 1; row(r, 0, 3)
    r = np.zeros(3 * n); r[n:2 * n] = 1; row(r, 11, 11)
    r = np.zeros(3 * n); r[2 * n:] = 1; row(r, 1, 1)
    for k, (lo_, hi_) in ((1, (1, 1)), (2, (3, 5)), (3, (2, 5)), (4, (1, 3))):
        r = np.zeros(3 * n); r[n:2 * n][pos == k] = 1; row(r, lo_, hi_)
    for i in range(n):
        r = np.zeros(3 * n); r[n + i] = 1; r[i] = -1; row(r, -np.inf, 0)
        r = np.zeros(3 * n); r[2 * n + i] = 1; r[n + i] = -1; row(r, -np.inf, 0)
    res = milp(c, constraints=LinearConstraint(np.array(A), lo, hi), integrality=np.ones(3 * n), bounds=Bounds(0, 1), options={"time_limit": 20})
    return -res.fun if res.status in (0, 1) and res.x is not None else np.nan
FH = {}
for t in (18, 19):
    FH[t] = fh_uplift(t, 100.0 + 4.0)  # squad budget ~104.0 (team value 101.7 + bank)
    P(f"Free Hit best-XI expected points (control xP, unconstrained squad at budget ~104, no bench value) GW{t}: {FH[t]:.1f}")
fhup = {}
for n in NAMES:
    base = max(mu_week[(n, 18)], mu_week[(n, 19)])
    fhup[n] = {t: max(0.0, FH[t] - mu_week[(n, t)]) for t in (18, 19)}
P("expected FH uplift over current squad (forecast, before curse shrink) by manager:", {n: {t: round(v, 1) for t, v in d.items()} for n, d in fhup.items()})
REAL_FH = 0.85   # realisation factor: curse_study.py forecast-gain realisation ~0.90; use 0.85 as a deliberately cautious value (ILLUSTRATIVE ASSUMPTION)

def simulate(rival_chips="played", edge_shrink=1.0, own_extra_sd=0.0, own_cost=0.0, regime_b_skill=True, owner_bb=True, seed=7, horizon_end=38):
    rg = np.random.default_rng(seed)
    cum = {n: np.full(N, float(TOT[n])) for n in NAMES}
    # regime A
    mean_owner_edge = {t: 0.0 for t in WKS_A}
    for n in NAMES:
        for t in WKS_A:
            s = score_A(n, t, bb=(n == OWN and t == 19 and owner_bb))
            if n == OWN and edge_shrink != 1.0:
                others = np.mean([mu_week[(m, t)] for m in NAMES if m not in (OWN, "Chris")])
                s = s - (1 - edge_shrink) * (mu_week[(n, t)] - others)
            cum[n] = cum[n] + s
    # rival unused first-half chips (assumption: played within GW18-19, additive value)
    if rival_chips == "played":
        for n in NAMES:
            if n == OWN: continue
            for ch in left[n]:
                t = rg.choice([18, 19], N)
                if ch == "bboost":
                    v = np.where(t == 18, np.array([0.0] * N), 0.0)
                    for tt in (18, 19):
                        b = xi_cap(n, tt)[2]; add = Y[tt][:, b].sum(1) * BBNET  # net of autosub value already counted in the XI
                        v = v + np.where(t == tt, add, 0.0)
                    cum[n] = cum[n] + v
                elif ch == "3xc":
                    for tt in (18, 19):
                        c = xi_cap(n, tt)[1]; cum[n] = cum[n] + np.where(t == tt, 2 * Y[tt][:, c], 0.0)
                elif ch == "freehit":
                    for tt in (18, 19):
                        up = fhup[n][tt] * REAL_FH
                        cum[n] = cum[n] + np.where(t == tt, up + rg.normal(0, 6.0, N), 0.0)   # sd 6.0: ASSUMPTION
                # wildcard: no first-week effect modelled
    after22 = {n: cum[n].copy() for n in NAMES}
    # weeks 22-38 regime B: bootstrap of historical centred weekly vectors, + shrunk skill; owner variance policy
    Ec = (M - M.mean())  # centred per manager
    nB = horizon_end - 21
    for n in NAMES:
        cum[n] = cum[n] + (skill[n] if regime_b_skill else 0.0) * nB
    draws = rg.integers(0, len(Ec), (N, nB))
    for n in NAMES:
        cum[n] = cum[n] + Ec[n].values[draws].sum(1)
    if own_extra_sd > 0 or own_cost != 0:
        wks = 4 + nB
        cum[OWN] = cum[OWN] + rg.normal(0, own_extra_sd * np.sqrt(wks), N) - own_cost * wks
    return after22, cum
def summarise(after22, final, label):
    T = pd.DataFrame(final); win = (T.values.argmax(1) == T.columns.get_loc(OWN)).mean()
    ahead = (T[OWN] > T["Steve"]).mean(); A22 = pd.DataFrame(after22); w22 = (A22.values.argmax(1) == A22.columns.get_loc(OWN)).mean(); a22 = (A22[OWN] > A22["Steve"]).mean()
    top = {n: (T.values.argmax(1) == T.columns.get_loc(n)).mean() for n in NAMES}
    P(f"  {label:58s} after GW22: P(top)={w22:.3f} P(>Steve)={a22:.3f} | GW38: P(win)={win:.3f} P(>Steve)={ahead:.3f} | owner mean final {T[OWN].mean():.0f} (Steve {T['Steve'].mean():.0f}) sd diff {np.std(T[OWN] - T['Steve']):.0f} | P(top3 finish)={(T.rank(axis=1, ascending=False)[OWN] <= 3).mean():.3f}")
    return win, ahead, top
P("\n=== 13.4 ILLUSTRATIVE Monte Carlo (N=%d paths): regime A GW18-21 player-level with shared-player covariance + GW22-38 empirical weekly-vector bootstrap with shrunk skill ===" % N)
P("assumptions: static GW17 squads GW18-21 (rivals WILL transfer: unmodelled); rivals' unused first-half chips played in GW18/19 (BB 0.77x bench = net of autosubs, TC double captain, FH uplift x0.85 + N(0,6^2)); owner BB GW19; second-half chips implicit in historical weekly vectors; no hits; no injuries/price effects")
res = {}
for lab, kw in (("A  rivals' chips UNPLAYED (earlier assumption)", dict(rival_chips="none")),
                ("B  rivals' chips played (BASE)", dict(rival_chips="played")),
                ("C  B + owner model-edge shrunk to 50%", dict(rival_chips="played", edge_shrink=0.5)),
                ("D  B + owner model-edge removed (0%)", dict(rival_chips="played", edge_shrink=0.0)),
                ("E  B, no persistent skill after GW21", dict(rival_chips="played", regime_b_skill=False)),
                ("F  C + no persistent skill after GW21", dict(rival_chips="played", edge_shrink=0.5, regime_b_skill=False))):
    a22, fin = simulate(**kw); res[lab] = summarise(a22, fin, lab)
P("title probabilities by manager in BASE (B): " + str({n: round(v, 3) for n, v in res["B  rivals' chips played (BASE)"][2].items()}))

# ================= 13.5 maximise expected vs variance-seeking =================
P("\n=== 13.5 does maximising expected points conflict with maximising P(win)? Owner adds a differential overlay: extra weekly sd s (independent of rivals), cost c expected points per week, over GW18-38 (21 wks) ===")
P("(overlay is a stylised model of 'differential' choices: zero covariance with the field, mean change -c; it is NOT calibrated to any actual transfer. BASE B and C.)")
rows = []
for base_lab, kw0 in (("BASE B", dict(rival_chips="played")), ("C edge50%", dict(rival_chips="played", edge_shrink=0.5))):
    for s in (0.0, 3.0, 6.0, 10.0):
        for c in (0.0, 0.5, 1.0, 2.0):
            if s == 0 and c > 0: continue
            a22, fin = simulate(own_extra_sd=s, own_cost=c, **kw0)
            T = pd.DataFrame(fin); win = (T.values.argmax(1) == T.columns.get_loc(OWN)).mean(); ah = (T[OWN] > T["Steve"]).mean()
            rows.append(dict(base=base_lab, extra_sd_per_wk=s, cost_pts_per_wk=c, P_win=round(win, 3), P_ahead_Steve=round(ah, 3), mean_final=round(T[OWN].mean(), 1)))
R5 = pd.DataFrame(rows); P(R5.to_string(index=False)); R5.to_csv(OUT / "a3_overlay_table.csv", index=False)
P("\nbreak-even cost (pts/week) at which variance overlay of sd s stops improving P(win), by base:")
for base in R5.base.unique():
    b = R5[(R5.base == base) & (R5.extra_sd_per_wk == 0)].P_win.iloc[0]
    for s in (3.0, 6.0, 10.0):
        g = R5[(R5.base == base) & (R5.extra_sd_per_wk == s)].sort_values("cost_pts_per_wk")
        better = g[g.P_win > b]
        P(f"  {base} s={s}: baseline P(win) {b:.3f}; overlay improves P(win) for costs {list(better.cost_pts_per_wk)} of {list(g.cost_pts_per_wk)}")
log.close()
