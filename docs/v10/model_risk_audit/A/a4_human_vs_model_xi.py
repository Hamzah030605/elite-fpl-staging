#!/usr/bin/env python3
"""Audit workstream A: decision value of the model's XI+captain rule vs what the 8 league managers ACTUALLY fielded from the SAME 15 players (non-chip weeks).
A genuine pre-deadline alternative on identical squads: no squad-quality confound. Model rule = walk-forward structural xP (as-of, GW3-16) / frozen control xP (GW17).
Scoring: no automatic substitutions for either side (symmetric), captain double, hits ignored. Unit of independence = gameweek (block bootstrap). Read-only."""
import json
from pathlib import Path
import numpy as np, pandas as pd
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10")
PM = SC / "gw17pm"; OFF = PM / "official"; OFF17 = PM / "official_20261228T161616Z"; RUN = SC / "gw17g/ledger/engine/GW17/20261226T093157Z-10368"
OUT = Path(__file__).parent; log = open(OUT / "a4_results.txt", "w")
def P(*a):
    s = " ".join(str(x) for x in a); print(s); log.write(s + "\n"); log.flush()
rng = np.random.default_rng(5)
ENT = {6584976: "Steve", 5804101: "Hamzah", 5218048: "Louis", 582104: "Cliff", 2625640: "Mark", 8695830: "Mason", 7221677: "Daniel", 8762681: "Chris"}
FORMS = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]
def pick(pos, v):
    by = {k: sorted([i for i in range(15) if pos[i] == k], key=lambda i: -v[i]) for k in (1, 2, 3, 4)}
    best = (-1e9, None)
    for d, m, f in FORMS:
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]; val = sum(v[i] for i in xi) + max(v[i] for i in xi)
        if val > best[0]: best = (val, xi)
    return best[1]
bs = json.load(open(OFF17 / "bootstrap-static.json")); el = {e["id"]: e for e in bs["elements"]}
W2 = pd.read_parquet(PM / "out/wf_struct_gw3_16.parquet").set_index(["event", "player_id"])
E = pd.read_parquet(RUN / "engines.parquet"); E = E[E.t == 17].set_index("player_id")
LV = {g: json.load(open(OFF / f"live_event_{g}.json"))["elements"] for g in range(3, 17)}
LV[17] = json.load(open(OFF17 / "event_17_live.json"))["elements"]
live = {g: {x["id"]: x["stats"]["total_points"] for x in v} for g, v in LV.items()}
mins_ = {g: {x["id"]: x["stats"]["minutes"] for x in v} for g, v in LV.items()}
def asub(pos, y, mn, xi, bench_order):
    xi = list(xi); used = []
    for s_ in list(xi):
        if mn[s_] > 0: continue
        for b in bench_order:
            if b in used or mn[b] <= 0 or (pos[s_] == 1) != (pos[b] == 1): continue
            cand = [x for x in xi if x != s_] + [b]
            c = {k: int((pos[cand] == k).sum()) for k in (1, 2, 3, 4)}
            if c[1] == 1 and c[2] >= 3 and c[3] >= 2 and c[4] >= 1: xi = cand; used.append(b); break
    return xi
rows = []
for e, n in ENT.items():
    for g in range(3, 18):
        f = (OFF17 / ("picks_event_17.json" if e == 5804101 else f"lg_picks17_{e}.json")) if g == 17 else OFF / (f"picks_event_{g}.json" if e == 5804101 else f"lg_picks_{e}_{g}.json")
        try: p = json.load(open(f))
        except Exception: continue
        if p.get("active_chip") not in (None, "") or len(p["picks"]) != 15: continue
        pk = sorted(p["picks"], key=lambda q: q["position"]); ids = [q["element"] for q in pk]
        pos = np.array([el[i]["element_type"] for i in ids]); y = np.array([live[g].get(i, 0) for i in ids], float)
        if g == 17: xp = np.array([float(E.control.get(i, np.nan)) for i in ids])
        else: xp = np.array([W2.xp.get((g, i), np.nan) if (g, i) in W2.index else np.nan for i in ids])
        miss = int(np.isnan(xp).sum())
        if miss > 3: continue
        xp = np.where(np.isnan(xp), 1.0, xp)
        hx = [k for k, q in enumerate(pk) if q["position"] <= 11]; hc = [k for k, q in enumerate(pk) if q["is_captain"]][0]
        human = y[hx].sum() + y[hc]
        mx = pick(pos, xp); mc = mx[int(np.argmax(xp[mx]))]; model = y[mx].sum() + y[mc]
        same_xi = set(hx) == set(mx)
        mn = np.array([mins_[g].get(i, 0) for i in ids])
        hb = [k for k, q in enumerate(pk) if q["position"] > 11]; mb = sorted([k for k in range(15) if k not in mx], key=lambda k: (pos[k] != 1, -xp[k]))
        hx2 = asub(pos, y, mn, hx, hb); mx2 = asub(pos, y, mn, mx, mb)
        hum_as = y[hx2].sum() + (y[hc] if hc in hx2 else y[hx2].max()); mod_as = y[mx2].sum() + (y[mc] if mc in mx2 else y[mx2].max())
        zero_h = int((mn[hx] == 0).sum()); zero_m = int((mn[mx] == 0).sum())
        sd_m = [k for k in mx if k not in hx]; sd_h = [k for k in hx if k not in mx]
        # model XI with the human's captain, and human XI with the model's captain (separates captaincy from XI)
        model_xi_hum_cap = y[mx].sum() + (y[hc] if hc in mx else y[mc])
        hum_xi_model_cap = y[hx].sum() + (y[mc] if mc in hx else y[hc])
        rows.append(dict(entry=n, gw=g, d_as=mod_as - hum_as, zero_h=zero_h, zero_m=zero_m, pts_only_model=y[sd_m].sum() if sd_m else 0.0, pts_only_human=y[sd_h].sum() if sd_h else 0.0, n_diff=len(sd_m), mins_only_model=mn[sd_m].mean() if sd_m else np.nan, mins_only_human=mn[sd_h].mean() if sd_h else np.nan, human=human, model=model, d=model - human, same_xi=same_xi, same_cap=(mc == hc), xi_effect=model_xi_hum_cap - human, cap_effect=hum_xi_model_cap - human,
                         hum_cap_pts=y[hc], mod_cap_pts=y[mc], best_cap_pts=y[hx].max(), miss=miss))
R = pd.DataFrame(rows); R.to_csv(OUT / "a4_human_vs_model_manager_weeks.csv", index=False)
H = R[R.gw <= 16]
def boot(d, col):
    g = d.groupby("gw")[col].mean().values
    b = [np.mean(rng.choice(g, len(g))) for _ in range(4000)]
    return d[col].mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)
P(f"manager-weeks (non-chip, GW3-16, <=3 players missing from forecast table): n={len(H)} over {H.gw.nunique()} GWs, 8 managers; GW17 added separately (n={(R.gw == 17).sum()})")
for lab, d in (("all 8 managers", H), ("owner only", H[H.entry == "Hamzah"]), ("7 rivals", H[H.entry != "Hamzah"])):
    m, lo, hi = boot(d, "d"); P(f"  model-rule minus human (points/week, same squad, no autosub) [{lab}] n={len(d)}: {m:+.2f} [{lo:+.2f}, {hi:+.2f}] (GW-block bootstrap)")
m, lo, hi = boot(H, "d_as"); P(f"  WITH automatic substitutions for both sides (human bench order as set; model bench by forecast): {m:+.2f} [{lo:+.2f}, {hi:+.2f}]")
P(f"  starters who played 0 minutes per week: human {H.zero_h.mean():.2f} vs model {H.zero_m.mean():.2f}; players that differ per week {H.n_diff.mean():.1f}; points of players only in model XI {H.pts_only_model.mean():.1f} vs only in human XI {H.pts_only_human.mean():.1f} (n={len(H)}); mean minutes of the differing players: model-only {H.mins_only_model.mean():.0f}, human-only {H.mins_only_human.mean():.0f}")
m, lo, hi = boot(H, "xi_effect"); P(f"  XI-only effect (model XI, human captain) {m:+.2f} [{lo:+.2f}, {hi:+.2f}]")
m, lo, hi = boot(H, "cap_effect"); P(f"  captain-only effect (human XI, model captain) {m:+.2f} [{lo:+.2f}, {hi:+.2f}]")
P(f"  identical XI in {H.same_xi.mean():.2f} of weeks, identical captain in {H.same_cap.mean():.2f}; captain pts: human {H.hum_cap_pts.mean():.2f} model {H.mod_cap_pts.mean():.2f} best-in-XI {H.best_cap_pts.mean():.2f}")
P("  by manager (mean model-minus-human):", H.groupby("entry").d.mean().round(2).to_dict())
P("  NOTE: managers see deadline news the as-of walk-forward model excludes (post-mortem section E); a positive number would favour the model even so; a negative number is NOT evidence the model is worse than its own control forecast.")
G = R[R.gw == 17]; P("\nGW17 (frozen pre-deadline control xP, final data):\n" + G[["entry", "human", "model", "d", "same_xi", "same_cap"]].round(1).to_string(index=False))
log.close()
