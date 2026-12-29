"""B1 section 2b: calibration (deciles, position, price band, horizon) and forecast error CONDITIONAL ON SELECTION (winner's curse):
selected = (i) top-N by forecast within position x price band (proxy), (ii) members of a Lagrangian-relaxed budget-constrained XI selector
(the 'true weight' proxy; no club cap because club ids are not in the backtest frame), versus the population and players ranked just below the cut.
Errors are e = forecast - actual (positive = optimism). Gameweek-block bootstrap, B=2000."""
from __future__ import annotations
import sys, warnings, time
import numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from b1_common import *
warnings.filterwarnings("ignore")
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); lines.append(s)

d = load()
BANDS = [0, 4.5, 5.5, 6.5, 8.0, 10.0, 99]
d["band"] = pd.cut(d.price, BANDS, right=False, labels=False)
MODS = ["ensemble", "structural", "ridge", "ensemble_mkt", "hybrid", "ppg", "last5"]

# 5-week aggregate table (decision horizon): sums over leads 0..4 of forecasts and actual, keyed at decision GW k (k<=34, lead-0 row required)
d5 = d[d.k <= 34]
agg = d5.groupby(["season", "k", "player_id"]).agg(nrow=("lead", "size"), actual=("actual", "sum"), **{m: (m, "sum") for m in MODS})
base = d5[d5.lead == 0].set_index(["season", "k", "player_id"])[["pos", "price", "selected", "c_xmins", "real"]]
d5w = agg.join(base, how="inner").reset_index()
d5w = d5w[d5w.nrow >= 4]
P(f"5-week table: {len(d5w):,} player-decisions, {d5w.groupby(['season','k']).ngroups} decision GWs (k<=34), players with >=4 of 5 weeks having a fixture")
d["cell"] = d.season + "|" + d.k.astype(str).str.zfill(2) + "|" + d.lead.astype(str)
d5w["cell"] = d5w.season + "|" + d5w.k.astype(str).str.zfill(2)
d5w["blk"] = d5w.cell
d5w["lead"] = -1
d5w["band"] = pd.cut(d5w.price, BANDS, right=False, labels=False)

def universe(df): return sorted(df.blk.unique())
def sums_mask(df, m, mask, blks):
    s = df[mask]; a = s.actual.values; x = s[m].values; e = x - a
    t = pd.DataFrame({"blk": s.blk.values, "n": 1.0, "e": e, "ae": np.abs(e), "e2": e * e, "f": x, "a": a, "ff": x * x, "fa": x * a})
    return t.groupby("blk").sum().reindex(blks, fill_value=0.0)[["n", "e", "ae", "e2", "f", "a", "ff", "fa"]].values
def stat(T):
    n, e, ae, e2, f, a, ff, fa = [T[..., i] for i in range(8)]
    sl = (n * fa - f * a) / (n * ff - f * f)
    return {"n": n, "bias": e / n, "rmse": np.sqrt(e2 / n), "slope": sl, "icpt": a / n - sl * f / n, "mf": f / n, "ma": a / n}

# ------------------------------------------------------------------ calibration tables
cal = []
def calib(df, label, m, blks, Wb, lead_tag):
    for dec_name, key in (("decile", None),):
        q = np.nanpercentile(df[m], np.linspace(0, 100, 11))
        q[0] -= 1; q[-1] += 1
        df = df.assign(dec=pd.cut(df[m], np.unique(q), labels=False))
    for dec in sorted(df.dec.dropna().unique()):
        S = sums_mask(df, m, (df.dec == dec).values, blks); T = S.sum(0); Tb = Wb @ S
        st, sb = stat(T), stat(Tb)
        cal.append({"set": label, "model": m, "lead": lead_tag, "kind": "decile", "group": int(dec), "n": int(T[0]), "mean_f": st["mf"], "mean_a": st["ma"],
                    "bias_fa": st["bias"], "bias_lo": pct(sb["bias"])[0], "bias_hi": pct(sb["bias"])[1]})
    for kind, col in (("pos", "pos"), ("band", "band")):
        for gval in sorted(df[col].dropna().unique()):
            S = sums_mask(df, m, (df[col] == gval).values, blks); T = S.sum(0); Tb = Wb @ S
            st, sb = stat(T), stat(Tb)
            cal.append({"set": label, "model": m, "lead": lead_tag, "kind": kind, "group": int(gval), "n": int(T[0]), "mean_f": st["mf"], "mean_a": st["ma"],
                        "bias_fa": st["bias"], "bias_lo": pct(sb["bias"])[0], "bias_hi": pct(sb["bias"])[1],
                        "slope": st["slope"], "slope_lo": pct(sb["slope"])[0], "slope_hi": pct(sb["slope"])[1], "icpt": st["icpt"]})
blk0 = universe(d); W0 = boot_W(len(blk0), seed=21)
dd0 = d.assign(blk=d.blk)
for lead in range(5):
    for m in ("ensemble", "structural", "ridge"):
        calib(dd0[(dd0.lead == lead) & dd0.real], "realistic", m, blk0, W0, lead)
blk5 = universe(d5w); W5 = boot_W(len(blk5), seed=22)
for m in ("ensemble", "structural", "ridge", "ppg"):
    calib(d5w[d5w.real], "realistic", m, blk5, W5, "5wk")
C = pd.DataFrame(cal); C.to_csv(OUT / "s2_calibration_groups.csv", index=False)
P("== Calibration of the control (ensemble), realistic set (expected>=45 min), lead 0: forecast decile -> mean forecast vs mean actual (points per player-GW)")
for _, r in C[(C.model == "ensemble") & (C.lead == 0) & (C.kind == "decile")].iterrows():
    P(f"   decile {r.group}: n={r.n:,} mean forecast {r.mean_f:.2f}  mean actual {r.mean_a:.2f}  (f-a) {r.bias_fa:+.2f} [{r.bias_lo:+.2f},{r.bias_hi:+.2f}]")
P("== same, 5-week sums (decision horizon), control")
for _, r in C[(C.model == "ensemble") & (C.lead == "5wk") & (C.kind == "decile")].iterrows():
    P(f"   decile {r.group}: n={r.n:,} mean forecast {r.mean_f:.2f}  mean actual {r.mean_a:.2f}  (f-a) {r.bias_fa:+.2f} [{r.bias_lo:+.2f},{r.bias_hi:+.2f}]")
P("== calibration slope of actual on forecast (control, realistic set) by position / price band / horizon")
for kind, names in (("pos", {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}), ("band", {0: "<4.5", 1: "4.5-5.4", 2: "5.5-6.4", 3: "6.5-7.9", 4: "8-9.9", 5: ">=10"})):
    for lead in (0, 2, 4, "5wk"):
        out = []
        for _, r in C[(C.model == "ensemble") & (C.lead == lead) & (C.kind == kind)].iterrows():
            out.append(f"{names[int(r.group)]}: slope {r.slope:.2f} [{r.slope_lo:.2f},{r.slope_hi:.2f}] bias {r.bias_fa:+.2f}")
        P(f"   {kind} lead {lead}: " + " | ".join(out))

# ------------------------------------------------------------------ selection groups
FORM = [(3, 4, 3), (3, 5, 2), (4, 3, 3), (4, 4, 2), (4, 5, 1), (5, 3, 2), (5, 4, 1), (5, 2, 3)]
NSQ = {1: 2, 2: 5, 3: 5, 4: 3}
XI_BUDGET = 82.5   # 100 - cheapest plausible bench (4.0 GK + 3 x 4.5)
def lag_xi(g, m):
    """Lagrangian-relaxed XI: maximise sum(f - lam*price) over the best legal formation; smallest lam with cost <= XI_BUDGET. Returns index arrays (selected XI, near-miss)."""
    pos = g.pos.values; f = g[m].values; pr = g.price.values
    idx = {p: np.where(pos == p)[0] for p in (1, 2, 3, 4)}
    def solve(lam):
        v = f - lam * pr
        order = {p: idx[p][np.argsort(-v[idx[p]], kind="stable")] for p in idx}
        best = None
        for dd, mm, ff in FORM:
            if len(order[2]) < dd or len(order[3]) < mm or len(order[4]) < ff or len(order[1]) < 1: continue
            xi = np.concatenate([order[1][:1], order[2][:dd], order[3][:mm], order[4][:ff]])
            val = v[xi].sum()
            if best is None or val > best[0]: best = (val, xi, order, (dd, mm, ff))
        return best
    lo, hi = 0.0, 3.0
    b = solve(0.0)
    if pr[b[1]].sum() <= XI_BUDGET: return b[1], near(b, v_=f - 0 * pr, nsq=None)
    for _ in range(24):
        mid = (lo + hi) / 2; b = solve(mid)
        if pr[b[1]].sum() > XI_BUDGET: lo = mid
        else: hi = mid
    b = solve(hi)
    return b[1], near(b, f - hi * pr, None)
def near(b, v_, nsq):
    val, xi, order, (dd, mm, ff) = b
    cnt = {1: 1, 2: dd, 3: mm, 4: ff}
    nm = np.concatenate([order[p][cnt[p]:2 * cnt[p]] for p in (1, 2, 3, 4)])
    return nm

def group_masks(df, m, lead_tag, use_lag):
    """boolean masks (aligned to df.index) for: all, top-N within pos x band (N=1,2,3) and the N+1..2N 'just below the cut' sets, Lagrangian XI and near-miss."""
    g = df[df.real]
    r = g.groupby(["cell", "pos", "band"])[m].rank(ascending=False, method="first")
    cnt = g.groupby(["cell", "pos", "band"])[m].transform("size")
    masks = {"all_real": g.index.isin(g.index)}
    ok = cnt >= 6
    for N in (1, 2, 3):
        masks[f"top{N}"] = ((r <= N) & ok).values
        masks[f"below{N}"] = ((r > N) & (r <= 2 * N) & ok).values
    if use_lag:
        xi_sel = np.zeros(len(g), bool); xi_near = np.zeros(len(g), bool)
        pos_of = pd.Series(np.arange(len(g)), index=g.index)
        for cell, gg in g.groupby("cell"):
            sel, nm = lag_xi(gg, m)
            ii = pos_of[gg.index].values
            xi_sel[ii[sel]] = True; xi_near[ii[nm]] = True
        masks["lag_xi"] = xi_sel; masks["lag_near"] = xi_near
    return g, masks

rows = []
def run_sel(df, lead_tag, models, blks, Wb, use_lag=True):
    ncell = df.groupby("blk").cell.nunique().reindex(blks, fill_value=0).values.astype(float)
    for m in models:
        g, masks = group_masks(df, m, lead_tag, use_lag)
        allS = sums_mask(g, m, np.ones(len(g), bool), blks); Ta = allS.sum(0); Tab = Wb @ allS; sa = stat(Ta)
        for name, mk in masks.items():
            S = sums_mask(g, m, mk, blks); T = S.sum(0); Tb = Wb @ S; st, sb = stat(T), stat(Tb)
            # difference to population (all realistic) and per-cell squad totals
            dbias = sb["bias"] - stat(Tab)["bias"]
            sq = np.stack([S[:, 1], ncell], 1)       # sum of e over group members per block, number of cells
            tq = sq.sum(0); tqb = Wb @ sq
            rows.append({"sel_set": lead_tag, "model": m, "group": name, "n_players": int(T[0]), "players_per_cell": T[0] / ncell.sum(),
                         "bias_fa": st["bias"], "bias_lo": pct(sb["bias"])[0], "bias_hi": pct(sb["bias"])[1],
                         "bias_minus_pop": st["bias"] - sa["bias"], "dpop_lo": pct(dbias)[0], "dpop_hi": pct(dbias)[1],
                         "slope": st["slope"], "slope_lo": pct(sb["slope"])[0], "slope_hi": pct(sb["slope"])[1], "mean_f": st["mf"], "mean_a": st["ma"],
                         "squad_bias_per_cell": tq[0] / tq[1], "sq_lo": pct(tqb[:, 0] / tqb[:, 1])[0], "sq_hi": pct(tqb[:, 0] / tqb[:, 1])[1]})
t0 = time.time()
run_sel(d[d.lead == 0].assign(), "lead0", MODS, blk0, W0)
P(f"lead-0 selection groups done {time.time() - t0:.0f}s")
run_sel(d5w, "5wk", MODS, blk5, W5)
P(f"5-wk selection groups done {time.time() - t0:.0f}s")
Rr = pd.DataFrame(rows); Rr.to_csv(OUT / "s2_selection_bias.csv", index=False)
P("\n== WINNER'S CURSE: mean (forecast - actual) for selected vs population vs just-below-the-cut, realistic candidates. positive = optimism (selected players score LESS than forecast)")
for tag in ("lead0", "5wk"):
    unit = "points per player-GW" if tag == "lead0" else "points per player over the 5-week horizon"
    P(f"-- {tag} ({unit})")
    for m in ("ensemble", "structural", "ridge", "ppg"):
        s = Rr[(Rr.sel_set == tag) & (Rr.model == m)].set_index("group")
        P(f"   [{m}] population bias {s.loc['all_real','bias_fa']:+.3f} [{s.loc['all_real','bias_lo']:+.3f},{s.loc['all_real','bias_hi']:+.3f}] slope {s.loc['all_real','slope']:.2f}")
        for gname in ("top1", "top2", "below2", "top3", "below3", "lag_xi", "lag_near"):
            r = s.loc[gname]
            P(f"       {gname:9s} n={int(r.n_players):6d} ({r.players_per_cell:5.1f}/cell) bias {r.bias_fa:+.3f} [{r.bias_lo:+.3f},{r.bias_hi:+.3f}]  minus population {r.bias_minus_pop:+.3f} [{r.dpop_lo:+.3f},{r.dpop_hi:+.3f}]  slope {r.slope:.2f} [{r.slope_lo:.2f},{r.slope_hi:.2f}]  mean f {r.mean_f:.2f} vs a {r.mean_a:.2f}")
        r = s.loc["lag_xi"]
        P(f"       -> Lagrangian XI: total (forecast-actual) per cell {r.squad_bias_per_cell:+.2f} [{r.sq_lo:+.2f},{r.sq_hi:+.2f}] points ({'per GW' if tag=='lead0' else 'per 5-week horizon'})")
(OUT / "s2_summary.txt").write_text("\n".join(lines))
