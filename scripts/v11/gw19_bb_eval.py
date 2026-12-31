#!/usr/bin/env python3
"""Evaluate the GW19 Bench Boost strategy solves with the corrected tools of the 29 Dec mathematical audit (autosubs and vice cover, the plan's own bank, affordability-before-cut response search, calibrated booking rate 0.158
per appearance, no unflagged-injury double count in the headline, extension through GW22) and write tables.

    PYTHONPATH=src python scripts/v11/gw19_bb_eval.py <run_dir> <solves_json> <out_dir> [n]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs/v10/gw18_math_audit"))
import audit_lib as AL  # noqa: E402
from audit_lib import World, best_response_fixed, simulate  # noqa: E402

run, solves, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
N = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
out.mkdir(parents=True, exist_ok=True)
w = World(run)
es, G0, el, auto = w.es, w.G0, w.el, w.auto
nm = w.name
tn = {t["id"]: t["short_name"] for t in w.boot["teams"]}
sell = {p.element: p.selling_price / 10 for p in w.state.picks}
buy = {i: e["now_cost"] / 10 for i, e in el.items()}
res = [r for r in json.loads(solves.read_text()) if "weeks" in r]
errs = [r for r in json.loads(solves.read_text()) if "error" in r]
rows, plans = [], {}
for r in res:
    wk = r["weeks"]
    ids = wk[0]["xi_ids"] + wk[0]["bench_ids"]
    per = AL.INV.per_week(wk, es, G0 + 9)
    cum = lambda hi: sum(v for g, v in per.items() if g <= hi)  # noqa: E731
    net_bb = auto.full(ids, "control", G0, 1.0, "bb")["autosub_xp"] - auto.full(ids, "control", G0, 1.0, None)["autosub_xp"]
    mins = es.mins("control", G0)
    pa = {i: auto.p_play(float(mins.get(i, 0)), es.pos[i] == 1) for i in ids}
    ins, outs = wk[0]["in"], wk[0]["out"]
    cost_in, proceeds = sum(buy[i] for i in ins), sum(sell.get(i, buy[i]) for i in outs)
    m = r["meta"]
    rows.append({"id": r["id"], "group": m["group"], "variant": m["variant"], "k": m["k"], "hits": wk[0]["hits"], "in": ", ".join(f"{nm(i)} £{buy[i]:.1f}m" for i in ins) or "-", "out": ", ".join(f"{nm(i)} £{sell.get(i, buy[i]):.1f}m" for i in outs) or "-",
                 "bank_after": round(wk[0]["itb_after"], 1), "FT_GW20": wk[1]["free_transfers"], "xP_GW19": round(per[G0], 2), "cum_GW22": round(cum(G0 + 3), 2), "cum_GW24": round(cum(G0 + 5), 2), "cum_GW27": round(cum(G0 + 8), 2),
                 "net_BB_contribution": round(net_bb, 2), "captain": nm(wk[0]["captain"]), "vice": nm(wk[0]["vice"]), "P_all15_appear": round(float(np.prod(list(pa.values()))), 3), "exp_not_appearing": round(sum(1 - v for v in pa.values()), 2),
                 "objective": round(r["objective"], 2), "pure_5wk": round(r["pure"], 2), "optimal": r.get("optimality"), "gap_pts": r.get("bound_gap_points")})
    plans[r["id"]] = wk
df = pd.DataFrame(rows).sort_values(["cum_GW22"], ascending=False)
df.to_csv(out / "gw19_strategies.csv", index=False)
(out / "errors.json").write_text(json.dumps(errs))
print(df[["id", "hits", "xP_GW19", "cum_GW22", "cum_GW24", "cum_GW27", "net_BB_contribution", "bank_after", "FT_GW20", "optimal", "in", "out"]].to_string(index=False, max_colwidth=60))

# ---- corrected paired simulation on the best plan of each player strategy (plus the leaders)
best = df.groupby(["group", "variant"], as_index=False).head(1).sort_values("cum_GW22", ascending=False)
top_ids = list(dict.fromkeys(list(best.id) + list(df.head(6).id)))
labels = {i: i for i in top_ids}
w.strat = [(i, i, {"weeks": plans[i]}) for i in top_ids]
squad_all = sorted({x for _, _, p in w.strat for wi in p["weeks"] for x in wi["xi_ids"] + wi["bench_ids"]} | {p.element for p in w.state.picks})
w.risk_all = AL.INV.suspension_exposure(squad_all, el, w.fx)
w.U = sorted({x for _, _, p in w.strat for wi in p["weeks"][:2] for x in wi["xi_ids"] + wi["bench_ids"]} | set(es.players.index[es.vec("control", G0 + 1) > 1.0]))
CAL = dict(autosub=True, book_cond=True, bank_fix=True, book_flat=0.158, resp_fixed=True)
sim = simulate(w, N, **CAL, ext=True)
ref = top_ids[0]
srows = []
for i in top_ids:
    d2 = sim[i]["total"] - sim[ref]["total"]
    d5 = sim[i]["total5"] - sim[ref]["total5"]
    srows.append({"id": i, "mean_2wk": round(sim[i]["total"].mean(), 2), "mean_5wk": round(sim[i]["total5"].mean(), 2), "sd_2wk": round(sim[i]["total"].std(), 2), "diff_vs_ref_2wk": round(d2.mean(), 3), "se": round(d2.std() / np.sqrt(N), 3),
                  "diff_vs_ref_5wk": round(d5.mean(), 3), "P_better_than_ref_2wk": round(float((d2 > 0).mean()), 3) if i != ref else None, "sd_diff_2wk": round(d2.std(), 2)})
sd = pd.DataFrame(srows)
sd.to_csv(out / "gw19_corrected_simulation.csv", index=False)
print("\nCORRECTED PAIRED SIMULATION (reference = %s; n=%d; autosubs+vice, calibrated bookings, affordability-first response, GW19 BB + GW20 response + GW21-23 plan squads)" % (ref, N))
print(sd.to_string(index=False))

# ---- injury / unavailability contingencies for the leading plans: if X is ruled out before the deadline
cont = []
for i in top_ids[:5]:
    wk = plans[i]
    ids = wk[0]["xi_ids"] + wk[0]["bench_ids"]
    vec = es.vec("control", G0)
    bank = int(round(wk[0]["itb_after"] * 10))
    ft_left = max(0, wk[0]["free_transfers"] - len(wk[0]["in"]))  # free transfers available this week after the plan's own moves
    sl = {x: int(round(sell.get(x, buy[x]) * 10)) for x in ids}
    price10 = {x: e["now_cost"] for x, e in el.items()}
    for x in ids:
        r_ = best_response_fixed(ids, {x}, vec, es.pos, w.team, price10, sl, bank, ft_left if ft_left else 0, [p for p in w.pool if p != x], "bb")
        cont.append({"plan": i, "unavailable": nm(x), "pts_lost_no_response": round(r_["no_response"] - r_["no_response"] + (sum(float(vec.get(y, 0)) for y in ids) + max(float(vec.get(y, 0)) for y in ids if es.pos[y] != 1) - r_["no_response"]), 2),
                     "response": "; ".join(f"{nm(o)} -> {nm(n)} (£{buy[n]:.1f}m, xP {float(vec.get(n, 0)):.2f})" for o, n in r_["moves"]) or "none (no free transfer or nothing affordable)", "recovered": round(r_["gain"], 2)})
pd.DataFrame(cont).to_csv(out / "gw19_contingencies.csv", index=False)
print("\nCONTINGENCY (a squad player ruled out before the deadline): see gw19_contingencies.csv")

# ---- squad table (availability, suspensions, minutes, prices, fixtures) of the current 15
tnm = tn
vec = es.vec("control", G0)
mins = es.mins("control", G0)
srows2 = []
for p in w.state.picks:
    i = p.element
    e = el[i]
    f = [x for x in w.fx if x["event"] == G0 and e["team"] in (x["team_h"], x["team_a"])]
    opp = "; ".join((tnm[x["team_a"]] + " (H)") if x["team_h"] == e["team"] else (tnm[x["team_h"]] + " (A)") for x in f) + " " + (f[0]["kickoff_time"][5:16] if f else "BLANK")
    srows2.append({"player": e["web_name"], "club": tnm[e["team"]], "GW fixture (UTC)": opp, "status": e["status"], "chance": e["chance_of_playing_next_round"], "news": (e.get("news") or "")[:50], "price": e["now_cost"] / 10, "sell": p.selling_price / 10,
                   "xMins": round(float(mins.get(i, 0)), 1), "P(start) model": round(w.model_p.get(i, float("nan")), 2), "P(start) M1 (shadow)": round(w.m1_p.get(i, float("nan")), 2),
                   "P(appears)": round(auto.p_play(float(mins.get(i, 0)), es.pos[i] == 1), 3), "xP": round(float(vec.get(i, 0)), 2), "yellows": e["yellow_cards"], "suspended now": e["status"] == "s", "one booking from a ban": e["yellow_cards"] % 5 == 4})
pd.DataFrame(srows2).to_csv(out / "gw19_squad_table.csv", index=False)
