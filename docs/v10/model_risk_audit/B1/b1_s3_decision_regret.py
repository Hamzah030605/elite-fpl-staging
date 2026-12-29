"""B1 section 2c: realised regret of simple selection decisions per model, and rank agreement between the RMSE ordering and the decision-regret ordering.
Decisions (decision GW k in 8..34 of all 3 seasons, block = season|k, 91 blocks; random plausible squads shared by every model -> paired):
  XI    : best legal XI (+ captain doubled) of a random 15-man squad, lead-0 forecast, realised points without autosubs.
  TRANS : best single same-position transfer for an XI member with price <= out price + 0.5 (bank), ranked by the model's 5-week forecast gain; realised 5-week gain.
  CAPT  : captain = argmax model forecast among the control's top 5 (pre-deadline alternative set), realised single-GW points; regret vs best of those 5.
No hindsight information enters any choice. Hindsight-optimal numbers are reported separately and labelled."""
from __future__ import annotations
import sys, warnings, pickle, time
import numpy as np, pandas as pd
from scipy.stats import rankdata
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from b1_common import *
warnings.filterwarnings("ignore")
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); lines.append(s)
rng = np.random.default_rng(2026)
d = load()
ALL = [c for c in MODELS] + [f"bw{w:02d}" for w in (1, 2, 3, 4, 6, 7, 8, 9)]
d = d[d.k <= 34]
d["bk"] = d.season + "|" + d.k.astype(str).str.zfill(2)
# 5-week table
agg = d.groupby(["season", "k", "player_id"]).agg(nrow=("lead", "size"), actual=("actual", "sum"), **{m: (m, "sum") for m in ALL})
base = d[d.lead == 0].set_index(["season", "k", "player_id"])[["pos", "price", "selected", "c_xmins", "real", "actual"]].rename(columns={"actual": "a1"})
for m in ALL: base[m + "_1"] = d[d.lead == 0].set_index(["season", "k", "player_id"])[m]
T = agg.join(base, how="inner").reset_index(); T = T[T.nrow >= 4]
T["bk"] = T.season + "|" + T.k.astype(str).str.zfill(2)
BK = sorted(T[T.k >= 8].bk.unique()); bi = {b: i for i, b in enumerate(BK)}; nb = len(BK)
Wb = boot_W(nb, seed=31)
P(f"decision blocks (season|k, k=8..34): {nb}; player-decisions {int(T[T.k>=8].shape[0]):,}")

NS = {1: 2, 2: 5, 3: 5, 4: 3}
FORM = [(3, 4, 3), (3, 5, 2), (4, 3, 3), (4, 4, 2), (4, 5, 1), (5, 3, 2), (5, 4, 1), (5, 2, 3)]
def best_xi(pos, v):
    """v: score per squad member (15). returns (best score incl captain doubling, xi idx)."""
    by = {p: np.where(pos == p)[0][np.argsort(-v[pos == p], kind="stable")] for p in (1, 2, 3, 4)}
    best = None
    for dd, mm, ff in FORM:
        xi = np.concatenate([by[1][:1], by[2][:dd], by[3][:mm], by[4][:ff]])
        val = v[xi].sum() + v[xi].max()
        if best is None or val > best[0]: best = (val, xi)
    return best
Q = 60
xi_tot = {m: np.zeros((nb, 2)) for m in ALL + ["random", "hindsight"]}
tr_tot = {m: np.zeros((nb, 4)) for m in ALL + ["random", "hindsight"]}     # realised gain, forecast gain, hindsight-best gain of that squad/ n, win
cp_tot = {m: np.zeros((nb, 3)) for m in ALL + ["hindsight"]}                  # captain realised, regret vs best of top5, n
t0 = time.time()
for (season, k), g in T[T.k >= 8].groupby(["season", "k"]):
    b = bi[f"{season}|{k:02d}"]
    gr = g[g.real].reset_index(drop=True)
    if len(gr) < 100: continue
    pos = gr.pos.values; price = gr.price.values
    # plausible squad pool: top 60% by control (5-wk forecast) within position (same convention as scripts/v10/xi_selection_history.py)
    pools = {}
    for p in (1, 2, 3, 4):
        ix = np.where(pos == p)[0]; ix = ix[np.argsort(-gr.ensemble.values[ix])]
        pools[p] = ix[: max(8, int(len(ix) * 0.6))]
    F5 = {m: gr[m].values for m in ALL}; F1 = {m: gr[m + "_1"].values for m in ALL}
    a5 = gr.actual.values; a1 = gr.a1.values
    for q in range(Q):
        for _ in range(100):
            ids = np.concatenate([rng.choice(pools[1], 2, replace=False), rng.choice(pools[2], 5, replace=False), rng.choice(pools[3], 5, replace=False), rng.choice(pools[4], 3, replace=False)])
            if price[ids].sum() <= 100.0: break
        else: continue
        sp = pos[ids]
        # ---------- XI decision (lead-0)
        hs = best_xi(sp, a1[ids].astype(float))
        xi_tot["hindsight"][b] += (hs[0], 1)
        rv = best_xi(sp, rng.random(15))
        xi_tot["random"][b] += (a1[ids][rv[1]].sum() + a1[ids][rng.choice(rv[1])], 1)   # random legal XI, random captain (no hindsight)
        for m in ALL:
            v = F1[m][ids]
            _, xi = best_xi(sp, v)
            cap = xi[np.argmax(v[xi])]
            xi_tot[m][b] += (a1[ids][xi].sum() + a1[ids][cap], 1)
        # ---------- single transfer, 5-week horizon, outgoing = XI member by control 5-week forecast
        _, xi_c = best_xi(sp, F5["ensemble"][ids])
        outs = ids[xi_c]
        inset = np.zeros(len(gr), bool); inset[ids] = True
        cands = []
        for o in outs:
            c = np.where((pos == pos[o]) & (price <= price[o] + 0.5 + 1e-9) & ~inset)[0]
            cands.append(c)
        ho = max(((a5[c] - a5[o]).max() if len(c) else -99.0) for o, c in zip(outs, cands))
        rr = []
        for m in ALL:
            f = F5[m]; bestv, bo, bc = -1e9, None, None
            for o, c in zip(outs, cands):
                if not len(c): continue
                gain = f[c] - f[o]; j = int(np.argmax(gain))
                if gain[j] > bestv: bestv, bo, bc = gain[j], o, c[j]
            if bo is None: continue
            rg = a5[bc] - a5[bo]
            tr_tot[m][b] += (rg, bestv, 1, float(rg > 0))
            tr_tot["hindsight"][b] += (0, 0, 0, 0)
        tr_tot["hindsight"][b] += (ho, 0, 1, 1.0)
        # random transfer
        o = rng.choice(outs); c = cands[list(outs).index(o)]
        if len(c): tr_tot["random"][b] += (a5[rng.choice(c)] - a5[o], 0, 1, 0.0)
    # ---------- captain among the control's top 5 (lead-0 forecast, realistic set)
    top5 = np.argsort(-F1["ensemble"])[:5]
    best5 = a1[top5].max()
    cp_tot["hindsight"][b] += (best5, 0, 1)
    for m in ALL:
        j = top5[np.argmax(F1[m][top5])]
        cp_tot[m][b] += (a1[j], best5 - a1[j], 1)
P(f"decision loops {time.time() - t0:.0f}s")
# fix the random-XI benchmark: realised points of a random XI with random captain (re-draw without using actual info) is already above; keep but flag
def ratio(Sarr, i=0, j=-1):
    return Sarr
def rs(S, num, den):  # bootstrap ratio
    Tt = S.sum(0); Tb = Wb @ S
    return Tt[num] / Tt[den], Tb[:, num] / Tb[:, den]
def diff(S1, S0, num, den):
    v1, b1 = rs(S1, num, den); v0, b0 = rs(S0, num, den)
    return v1 - v0, b1 - b0

res = []
for m in ALL + ["random", "hindsight"]:
    r = {"model": m}
    v, vb = rs(xi_tot[m], 0, 1); r["XI_pts"] = v; r["XI_lo"], r["XI_hi"] = pct(vb)
    if m != "ensemble":
        dv, db = diff(xi_tot[m], xi_tot["ensemble"], 0, 1); r["XI_d"] = dv; r["XI_dlo"], r["XI_dhi"] = pct(db)
    if m in tr_tot and tr_tot[m][:, 2].sum() > 0:
        v, vb = rs(tr_tot[m], 0, 2); r["TR_gain"] = v; r["TR_lo"], r["TR_hi"] = pct(vb)
        if m != "ensemble": dv, db = diff(tr_tot[m], tr_tot["ensemble"], 0, 2); r["TR_d"] = dv; r["TR_dlo"], r["TR_dhi"] = pct(db)
        v, vb = rs(tr_tot[m], 1, 2); r["TR_fgain"] = v
        v, vb = rs(tr_tot[m], 3, 2); r["TR_win"] = v
    if m in cp_tot:
        v, vb = rs(cp_tot[m], 0, 2); r["CAP_pts"] = v; r["CAP_lo"], r["CAP_hi"] = pct(vb)
        v, vb = rs(cp_tot[m], 1, 2); r["CAP_regret"] = v
        if m not in ("ensemble", "hindsight"): dv, db = diff(cp_tot[m], cp_tot["ensemble"], 0, 2); r["CAP_d"] = dv; r["CAP_dlo"], r["CAP_dhi"] = pct(db)
    res.append(r)
Rd = pd.DataFrame(res); Rd.to_csv(OUT / "s3_decision_regret.csv", index=False)
n_sq = int(xi_tot["ensemble"][:, 1].sum()); n_cap = int(cp_tot["ensemble"][:, 2].sum()); n_tr = int(tr_tot["ensemble"][:, 2].sum())
P(f"\n== DECISION REGRET (n: {n_sq:,} squad-XI decisions, {n_tr:,} single-transfer decisions, {n_cap} captain decisions; block = season|decision GW, {nb} blocks)")
hv = Rd[Rd.model == "hindsight"].iloc[0]
P(f"hindsight-optimal (NOT a genuine alternative): XI+captain pts {hv.XI_pts:.2f}; best single transfer gain over 5 weeks {hv.TR_gain:.2f}; best-of-top5 captain {hv.CAP_pts:.2f}")
P("model             XI+C pts [95%]        d vs control          | best-transfer realised 5wk gain [95%]   d vs ctrl         fcst gain  win% | captain pts (ctrl top5) d vs ctrl  regret")
for m in ["ensemble", "ensemble_mkt", "ensemble_plus", "ensemble_mkt_plus", "structural", "structural_mkt", "ridge", "ridge_plus", "hybrid", "ppg", "last5", "random"]:
    r = Rd[Rd.model == m].iloc[0]
    s = f"{m:18s}{r.XI_pts:6.2f} [{r.XI_lo:5.2f},{r.XI_hi:5.2f}]"
    s += f" {r.XI_d:+.2f} [{r.XI_dlo:+.2f},{r.XI_dhi:+.2f}]" if pd.notna(r.get('XI_d')) else " " * 24
    if pd.notna(r.get("TR_gain")):
        s += f" | {r.TR_gain:+.2f} [{r.TR_lo:+.2f},{r.TR_hi:+.2f}]"
        s += f" {r.TR_d:+.2f} [{r.TR_dlo:+.2f},{r.TR_dhi:+.2f}]" if pd.notna(r.get("TR_d")) else " " * 22
        s += f"  fc {r.TR_fgain:+.2f} win {r.TR_win:.2f}"
    if pd.notna(r.get("CAP_pts")):
        s += f" | {r.CAP_pts:.2f} [{r.CAP_lo:.2f},{r.CAP_hi:.2f}]" + (f" {r.CAP_d:+.2f} [{r.CAP_dlo:+.2f},{r.CAP_dhi:+.2f}]" if pd.notna(r.get("CAP_d")) else "") + f" regret {r.CAP_regret:.2f}"
    P(s)

# ---------------------------------------------------------------- RMSE (several definitions) per model per block, and rank agreement
def blk_sums(df, m, mask):
    s = df[mask]; e = s[m].values - s.actual.values
    t = pd.DataFrame({"bk": s.bk.values, "n": 1.0, "e2": e * e})
    return t.groupby("bk").sum().reindex(BK, fill_value=0.0)[["n", "e2"]].values
dl0 = d[(d.lead == 0) & (d.k >= 8) & d.real].rename(columns={})
T8 = T[(T.k >= 8) & T.real]
# fixed 'selected' group chosen by the control (top-2 per pos x price band) -> selection-weighted error, same group for every model
BANDS = [0, 4.5, 5.5, 6.5, 8.0, 10.0, 99]
def ctrl_sel(df, col):
    df = df.assign(band=pd.cut(df.price, BANDS, right=False, labels=False), cell=df.season + "|" + df.k.astype(str))
    r = df.groupby(["cell", "pos", "band"])[col].rank(ascending=False, method="first"); c = df.groupby(["cell", "pos", "band"])[col].transform("size")
    return ((r <= 2) & (c >= 6)).values
sel0 = ctrl_sel(dl0, "ensemble"); sel5 = ctrl_sel(T8, "ensemble")
loss = {}
for m in ALL:
    loss[("RMSE_pop_l0", m)] = blk_sums(dl0, m, np.ones(len(dl0), bool))
    loss[("RMSE_sel_l0", m)] = blk_sums(dl0, m, sel0)
    loss[("RMSE_pop_5wk", m)] = blk_sums(T8, m, np.ones(len(T8), bool))
    loss[("RMSE_sel_5wk", m)] = blk_sums(T8, m, sel5)
# decision-metric vectors per model (block sums with den)
acc = pickle.load(open(SCR / "s1_acc.pkl", "rb")); s1b = {b: i for i, b in enumerate(acc["blks"])}
def from_s1(key):
    A_ = acc["acc"][key]; out = np.zeros((nb, 2))
    for b, i in bi.items():
        if b in s1b: out[i] = A_[s1b[b]]
    return out
# s1 blocks are season|target-GW = season|k at lead 0  (same labelling)
dec = {}
for m in ALL:
    dec[("XI+C pts", m)] = xi_tot[m]
    dec[("transfer gain", m)] = tr_tot[m][:, [0, 2]]
    dec[("captain pts", m)] = cp_tot[m][:, [0, 2]]
    dec[("pair acc l0", m)] = from_s1((m, 0, 5, "pair", "acc"))
    dec[("top3 pts l0", m)] = from_s1((m, 0, 0, "real", "top3_pts"))
def vec(S_, kind):  # (B+1, nm) values per model; row 0 = observed
    pass
def vals(dct, name, models):
    out = []
    for m in models:
        S_ = dct[(name, m)]; Tt = S_.sum(0); Tb = Wb @ S_
        out.append(np.concatenate([[Tt[0] / Tt[1]], Tb[:, 0] / Tb[:, 1]]))
    return np.array(out).T   # (B+1, nm)
def rmse_vals(name, models):
    out = []
    for m in models:
        S_ = loss[(name, m)]; Tt = S_.sum(0); Tb = Wb @ S_
        out.append(np.concatenate([[np.sqrt(Tt[1] / Tt[0])], np.sqrt(Tb[:, 1] / Tb[:, 0])]))
    return np.array(out).T
def spearman_rows(X, Y):
    rx = np.apply_along_axis(rankdata, 1, X); ry = np.apply_along_axis(rankdata, 1, Y)
    rx -= rx.mean(1, keepdims=True); ry -= ry.mean(1, keepdims=True)
    return (rx * ry).sum(1) / np.sqrt((rx ** 2).sum(1) * (ry ** 2).sum(1))
P("\n== RANK AGREEMENT: Spearman between model ordering by (low) loss and ordering by (high) decision score, across models; 95% block bootstrap in brackets. +1 = lower loss <-> better decisions")
fam = ["ensemble", "structural", "ridge", "ensemble_mkt", "hybrid", "ridge_plus", "ensemble_plus", "ensemble_mkt_plus", "ppg", "last5"]
blend = [f"bw{w:02d}" for w in range(11)]; blend = [("ridge" if b == "bw00" else "structural" if b == "bw10" else "ensemble" if b == "bw05" else b) for b in blend]
rag = []
for setname, models in (("10 distinct engines/baselines", fam), ("11-point structural/ridge blend family", blend), ("engines excluding naive baselines (8)", fam[:8])):
    for lossname in ("RMSE_pop_l0", "RMSE_sel_l0", "RMSE_pop_5wk", "RMSE_sel_5wk"):
        L = rmse_vals(lossname, models)
        for dname in ("XI+C pts", "transfer gain", "captain pts", "pair acc l0", "top3 pts l0"):
            if dname == "transfer gain" and "l0" in lossname: continue
            if dname in ("XI+C pts", "captain pts", "pair acc l0", "top3 pts l0") and "5wk" in lossname: continue
            D_ = vals(dec, dname, models)
            rho = spearman_rows(-L, D_)
            rag.append({"models": setname, "loss": lossname, "decision": dname, "rho": rho[0], "lo": pct(rho[1:])[0], "hi": pct(rho[1:])[1], "n_models": len(models)})
RA = pd.DataFrame(rag); RA.to_csv(OUT / "s3_rank_agreement.csv", index=False)
for _, r in RA.iterrows():
    P(f"   {r.models[:36]:36s} loss={r.loss:13s} decision={r.decision:14s} rho {r.rho:+.2f} [{r.lo:+.2f},{r.hi:+.2f}]")
# argmin RMSE vs argmax decisions along the blend family (descriptive, in-sample curve)
P("\n== BLEND FAMILY (w = structural weight): loss and decision curves (descriptive; 3-season in-sample, NOT a tuning step)")
ws = np.arange(11) / 10
Lp = rmse_vals("RMSE_pop_l0", blend)[0]; Ls = rmse_vals("RMSE_sel_l0", blend)[0]; L5 = rmse_vals("RMSE_pop_5wk", blend)[0]; L5s = rmse_vals("RMSE_sel_5wk", blend)[0]
Dx = vals(dec, "XI+C pts", blend)[0]; Dt = vals(dec, "transfer gain", blend)[0]; Dp = vals(dec, "pair acc l0", blend)[0]; D3 = vals(dec, "top3 pts l0", blend)[0]; Dc = vals(dec, "captain pts", blend)[0]
P("   w     RMSE_l0   RMSE_sel_l0 RMSE_5wk RMSE_sel5 | XI+C   transfer  pairacc  top3    captain")
for i, w in enumerate(ws):
    P(f"   {w:.1f}   {Lp[i]:.4f}   {Ls[i]:.4f}     {L5[i]:.3f}    {L5s[i]:.3f}   | {Dx[i]:.2f}  {Dt[i]:+.2f}   {Dp[i]:.4f}  {D3[i]:.3f}  {Dc[i]:.3f}")
P(f"   argmin RMSE_l0 at w={ws[Lp.argmin()]:.1f}; argmin RMSE_sel_l0 w={ws[Ls.argmin()]:.1f}; argmin RMSE_5wk w={ws[L5.argmin()]:.1f}; argmax XI w={ws[Dx.argmax()]:.1f}; argmax transfer w={ws[Dt.argmax()]:.1f}; argmax pairacc w={ws[Dp.argmax()]:.1f}; argmax top3 w={ws[D3.argmax()]:.1f}; argmax captain w={ws[Dc.argmax()]:.1f}")

# realisation ratio of the model's own forecast transfer gain (winner's-curse check at the decision level)
P("\n== TRANSFER DECISION: forecast gain of the model's chosen best transfer vs realised (5 weeks); ratio = realised/forecast")
for m in ["ensemble", "ensemble_mkt", "structural", "ridge", "hybrid", "ppg", "last5"]:
    St = tr_tot[m]; Tt = St.sum(0); Tb = Wb @ St
    rat = Tt[0] / Tt[1]; ratb = Tb[:, 0] / Tb[:, 1]
    P(f"   {m:14s} forecast gain {Tt[1]/Tt[2]:+.2f}  realised {Tt[0]/Tt[2]:+.2f}  ratio {rat:.2f} [{pct(ratb)[0]:.2f},{pct(ratb)[1]:.2f}]  gap (forecast-realised) {(Tt[1]-Tt[0])/Tt[2]:+.2f} pts per transfer")
# per-season rank agreement (8 engines), RMSE_pop vs decision
P("\n== RANK AGREEMENT by season (8 engines, point estimate + season-block bootstrap)")
seas = np.array([b.split("|")[0] for b in BK])
for sname in ("2023-24", "2024-25", "2025-26"):
    ix = np.where(seas == sname)[0]; Ws = boot_W(len(ix), seed=41)
    for lossname, dname in (("RMSE_pop_l0", "XI+C pts"), ("RMSE_pop_l0", "pair acc l0"), ("RMSE_pop_5wk", "transfer gain"), ("RMSE_sel_5wk", "transfer gain")):
        Lr, Dr = [], []
        for m in fam[:8]:
            SL = loss[(lossname, m)][ix]; SD = dec[(dname, m)][ix]
            tl = SL.sum(0); tbl = Ws @ SL; td = SD.sum(0); tbd = Ws @ SD
            Lr.append(np.concatenate([[np.sqrt(tl[1] / tl[0])], np.sqrt(tbl[:, 1] / tbl[:, 0])])); Dr.append(np.concatenate([[td[0] / td[1]], tbd[:, 0] / tbd[:, 1]]))
        rho = spearman_rows(-np.array(Lr).T, np.array(Dr).T)
        P(f"   {sname} blocks={len(ix)} {lossname:13s} vs {dname:14s} rho {rho[0]:+.2f} [{pct(rho[1:])[0]:+.2f},{pct(rho[1:])[1]:+.2f}]")

# exchange rate between RMSE and decision value across the 6 engines + 9 interior blend weights (naive baselines excluded: far outside the range)
P("\n== EXCHANGE RATE: OLS slope of decision score on RMSE (lead 0, population) across 6 engines + blend family; 95% block bootstrap")
xs = ["ensemble", "structural", "ridge", "hybrid", "ridge_plus", "ensemble_plus"] + [f"bw{w:02d}" for w in (1, 2, 3, 4, 6, 7, 8, 9)]
Lx = rmse_vals("RMSE_pop_l0", xs)
for dname, lname in (("XI+C pts", "RMSE_pop_l0"), ("pair acc l0", "RMSE_pop_l0"), ("top3 pts l0", "RMSE_pop_l0"), ("transfer gain", "RMSE_pop_5wk")):
    Lx = rmse_vals(lname, xs); Dx_ = vals(dec, dname, xs)
    xm = Lx - Lx.mean(1, keepdims=True); ym = Dx_ - Dx_.mean(1, keepdims=True)
    sl = (xm * ym).sum(1) / (xm ** 2).sum(1)
    unit = {"XI+C pts": "XI points per GW", "pair acc l0": "pair accuracy", "top3 pts l0": "top-3 points per GW", "transfer gain": "5-week transfer gain per transfer"}[dname]
    P(f"   {dname:14s} vs {lname:13s}: slope {sl[0]:+.2f} [{pct(sl[1:])[0]:+.2f},{pct(sl[1:])[1]:+.2f}] {unit} per +1.0 RMSE (i.e. per -0.01 RMSE: {-sl[0]/100:+.3f}); RMSE range across these models {Lx[0].min():.4f}-{Lx[0].max():.4f}; n_models={len(xs)}")

P("\n== LOSS BY DEFINITION per model (RMSE; population = realistic candidates; selected = control's top-2 per position x price band, i.e. the group the optimiser draws from) with paired difference vs control")
for lossname in ("RMSE_pop_l0", "RMSE_sel_l0", "RMSE_pop_5wk", "RMSE_sel_5wk"):
    L_ = rmse_vals(lossname, fam)
    out = []
    for i, m in enumerate(fam):
        dl_ = L_[:, i] - L_[:, 0]
        out.append(f"{m}: {L_[0, i]:.4f}" + ("" if m == "ensemble" else f" ({dl_[0]:+.4f} [{pct(dl_[1:])[0]:+.4f},{pct(dl_[1:])[1]:+.4f}])"))
    P(f"   {lossname:13s} " + " | ".join(out))

(OUT / "s3_summary.txt").write_text("\n".join(lines))
