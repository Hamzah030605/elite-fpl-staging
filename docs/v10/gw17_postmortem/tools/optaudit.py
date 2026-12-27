import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np, itertools, glob, pickle
pd.set_option("display.width", 250)
LIVE = {g: {x["id"]: x["stats"] for x in json.load(open(f"{OFF}/live_event_{g}.json"))["elements"]} for g in range(1, 17)}
LIVE[17] = {i: live[i]["stats"] for i in live}
PICKS = {g: json.load(open(f"{OFF}/picks_event_{g}.json")) for g in range(1, 18)}
def sc_ev(g, xi, bench, cap, vice, chip=None):
    L = LIVE[g]; mins = lambda i: L[i]["minutes"] if i in L else 0; pts = lambda i: L[i]["total_points"] if i in L else 0
    if chip == "bboost": return sum(pts(i) for i in xi + bench) + pts(cap if mins(cap) > 0 else vice), []
    xi2, used = autosub(xi, bench, mins_fn=mins, pend_fn=lambda i: False); c = cap if mins(cap) > 0 else vice
    return sum(pts(i) for i in xi2) + pts(c) * (2 if chip == "3xc" else 1), used
# ---- 1. realised automatic-substitution value of the user's own squads GW1-16 vs the engine's heuristic bench weights
rows = []
for g in range(1, 17):
    p = PICKS[g]; picks = sorted(p["picks"], key=lambda q: q["position"]); xi = [q["element"] for q in picks[:11]]; bench = [q["element"] for q in picks[11:]]
    cap = [q["element"] for q in picks if q["is_captain"]][0]; vice = [q["element"] for q in picks if q["is_vice_captain"]][0]; chip = p["active_chip"]
    tot, used = sc_ev(g, xi, bench, cap, vice, chip)
    rows.append(dict(gw=g, chip=chip, official=p["entry_history"]["points"], mine=tot + 0, hits=0, n_auto=len(p["automatic_subs"]), auto_pts=sum(LIVE[g][s["element_in"]]["total_points"] for s in p["automatic_subs"]), bench_pts=p["entry_history"]["points_on_bench"]))
A = pd.DataFrame(rows); A["mine_net"] = A.mine - A.hits; print("replication of official GW score (gross) from picks+live (autosub/captain/TC rules):", int((A.mine == A.official).sum()), "of 16 match;", A[A.mine != A.official][["gw","chip","official","mine"]].values.tolist())
nb = A[A.chip != "bboost"]; print(f"realised automatic substitutions GW1-16 (non-BB weeks n={len(nb)}): {int(nb.n_auto.sum())} subs, {nb.auto_pts.sum()} points -> {nb.auto_pts.mean():.2f} pts/GW (sd {nb.auto_pts.std():.2f}); bench points left unused mean {nb.bench_pts.mean():.1f}")
# engine heuristic implies Σ w_o * xP(bench_o) per week; use archived control forecasts GW13-16 for the user's actual bench
W = {0: 0.03, 1: 0.21, 2: 0.06, 3: 0.002}; P = pd.read_parquet(PM + "/out/prospective_gw13_17.parquet").set_index(["event", "player_id"])
imp = []
for g in (13, 14, 15, 16, 17):
    p = PICKS[g]; picks = sorted(p["picks"], key=lambda q: q["position"]); bench = [q["element"] for q in picks[11:]]
    imp.append(sum(W[k] * (P.control_ensemble.get((g, i), np.nan) if (g, i) in P.index else np.nan) for k, i in enumerate(bench)))
print("engine heuristic autosub value (Σ w_o·xP_bench) GW13-17:", [round(x, 2) for x in imp], "mean", round(np.nanmean(imp), 2), "| realised mean GW13-16:", round(A[(A.gw >= 13)].auto_pts.mean(), 2))
# ---- 2. lineup selection by each forecast model with the squad actually held (GW13-17) - realised with FPL rules, pre-deadline forecasts only
MODELS = ["control_ensemble", "structural", "ens_A1_global", "ens_D4_stacked", "ens_D5", "naive_ppg", "shrunk_ppg"]
res = {m: {} for m in MODELS}; ACT = {}
for g in range(13, 18):
    p = PICKS[g]; picks = sorted(p["picks"], key=lambda q: q["position"]); sq = [q["element"] for q in picks]; chip = p["active_chip"]
    ACT[g] = p["entry_history"]["points"] if g < 17 else None
    for m in MODELS:
        val = {i: (P[m].get((g, i), np.nan) if (g, i) in P.index else np.nan) for i in sq}; nmiss = sum(np.isnan(v) for v in val.values()); val = {i: (-1.0 if np.isnan(v) else v) for i, v in val.items()}  # players outside the 373-player relevant pool rank last (never zero-filled as a forecast): used only to fill forced slots
        if m == "ens_D5" and g == 13: continue
        best = None
        for comb in itertools.combinations(sq, 11):
            if not valid_formation(comb): continue
            s = sum(val[i] for i in comb) + max(val[i] for i in comb)
            if best is None or s > best[0]: best = (s, comb)
        xi = list(best[1]); rest = [i for i in sq if i not in xi]; bench = [i for i in rest if el[i]["element_type"] == 1] + sorted([i for i in rest if el[i]["element_type"] != 1], key=lambda i: -val[i])
        ranked = sorted(xi, key=lambda i: -val[i]); cap, vice = ranked[0], ranked[1]
        if g == 17:
            tot = score(xi, bench, cap, vice, "bb" if chip == "bboost" else None, 0, val=proj_pts)[0]
        else: tot = sc_ev(g, xi, bench, cap, vice, chip)[0]
        res[m][g] = tot
T = pd.DataFrame(res).T; T["GW13-16 sum"] = T[[13, 14, 15, 16]].sum(axis=1, min_count=4); T["GW17 proj"] = T[17]
T.loc["ACTUAL (your XI/captain, net of hits)", [13, 14, 15, 16]] = [A[A.gw == g].official.iloc[0] for g in (13, 14, 15, 16)]
print("\nREALISED points of the XI+captain each model would have picked from the squad actually held (chip weeks as played; GW17 provisional, pending at control xP)"); print(T.round(1).to_string())
print("(GW13/14/15/16 chips: ", {g: PICKS[g]["active_chip"] for g in (13,14,15,16)}, "; GW14 was Free Hit, GW15 Triple Captain)")
# ---- 3. independent exhaustive enumeration vs engine XI for every GW17 candidate squad and model
acts = pickle.load(open(PM + "/out/plan_actions.pkl", "rb")); bad = 0; mx = 0; n = 0; mxe = 0
for a in acts:
    if a["chip"] == "BB": continue
    sq = a["sq"]
    for mdl in ("control", "struct", "d4"):
        v_exh = hindsight_best(sq, val=lambda i, m=mdl: xv(m, i, G))[0]; v_fast = xi_of(sq, mdl, G)[0]
        mx = max(mx, abs(v_exh - v_fast)); n += 1
    plan_val = sum(xp_c(i) for i in a["xi"][:11]) + max(xp_c(i) for i in a["xi"][:11]); gap = hindsight_best(sq, val=lambda i: xp_c(i))[0] - plan_val; mxe = max(mxe, gap)
    if gap > 0.05: bad += 1
print(f"\nEXHAUSTIVE (1365-subset) vs formation-search XI: {n} comparisons, max |difference| = {mx:.1e}")
print(f"ENGINE PLAN XI vs exhaustive control-optimal XI of the same squad: {len(acts)-sum(a['chip']=='BB' for a in acts)} plans; plans whose own XI is >0.05 below the exhaustive optimum: {bad}; max shortfall {mxe:.2f} pts")
