import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np
orig = list(squad)
# --- the four GW17 records, each scored with its OWN published XI/captain (not re-chosen)
def run_record(label, xi, bench, cap, vice, chip=None, hits=0):
    so = score(xi, bench, cap, vice, chip, hits)[0]; pr = score(xi, bench, cap, vice, chip, hits, val=proj_pts)[0]
    pre = sum(xp_c(i) for i in xi) + xp_c(cap); return dict(record=label, chip=chip or "-", xp_pre=round(pre, 2), so_far=so, projected=round(pr, 1), pending=",".join(nm(i) for i in xi + bench if state(i) != "done"))
shadow = json.load(open("/Users/malikyousufadem/elite-fpl-ledger/shadow/GW17/20261226T085503Z/staging/decision.json"))["recommended"]
rows = []
S = json.load(open(str(RUN) + "/recommendation.json"))["team"]
rows.append(run_record("Mechanical S1 (engine, avg objective): Wildcard", [pid(n) for n in ["Trafford","De Cuyper","Silva","Muharemović","B.Fernandes","Barnes","Wirtz","Groß","Gomez","Haaland","Calvert-Lewin"]], [pid(n) for n in ["Tzolakis","Delap","Jacquet","Hume"]], pid("Haaland"), pid("B.Fernandes"), "wc"))
rows.append(run_record("Final judgement S9 = SUBMITTED: Wildcard", [pid(n) for n in ["Trafford","Silva","De Cuyper","Muharemović","Wirtz","Groß","B.Fernandes","Barnes","Gomez","Calvert-Lewin","Haaland"]], [pid(n) for n in ["Kinsky","N.Jackson","Hume","O'Nien"]], pid("Haaland"), pid("B.Fernandes"), "wc"))
rows.append(run_record("Challenger (shadow staging 09:09): no chip, Tavernier+Gibbs-White>Fernandes+Ahoka", shadow["lineup"], shadow["bench"], shadow["captain"], shadow["vice_captain"]))
# policy_v2 pick (05:47 run): Gibbs-White>B.Fernandes, Evanilson>Kusi-Asare: build squad and use control XI
sq = [i for i in orig if i not in (pid("Gibbs-White"), pid("Evanilson"))] + [pid("B.Fernandes"), pid("Kusi-Asare")]; xi, bn, c, v, _ = pre_xi(sq)
rows.append(run_record("Challenger policy_v2 (05:47 run): no chip, Gibbs-White>Fernandes + Evanilson>Kusi-Asare (control XI)", xi, bn, c, v))
xi, bn, c, v, _ = pre_xi(orig); rows.append(run_record("No transfers, no chip (control XI)", xi, bn, c, v))
R = pd.DataFrame(rows); pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 95); print(R.to_string(index=False)); R.to_csv(PM + "/out/gw17_records.csv", index=False)
# --- 49 vs 42: what does the provisional average mean
ev = {e["id"]: e for e in obt["events"]}; avgs = [ev[g]["average_entry_score"] for g in range(1, 17)]
print("\nGW1-16 final averages:", avgs, "mean", round(np.mean(avgs), 1), "| GW17 average right now (provisional):", ev[17]["average_entry_score"], "| fixtures: ", {s: sum(team_state(f['team_h']) == s for f in gw_fx) for s in ("done", "live", "pending")})
# --- our GW points vs the average, GW1-16
mine = [json.load(open(f"{OFF}/picks_event_{g}.json"))["entry_history"]["points"] for g in range(1, 17)]; print("our GW1-16 mean", round(np.mean(mine), 1), "| mean margin over average", round(np.mean(np.array(mine) - np.array(avgs)), 1))
# --- GW18 readiness for the submitted squad: cards, flags, price moves
ob = {e["id"]: e for e in obt["elements"]}; S9 = [pid(n) for n in ["Trafford","Kinsky","Silva","De Cuyper","Muharemović","Hume","O'Nien","B.Fernandes","Barnes","Wirtz","Groß","Gomez","Haaland","Calvert-Lewin","N.Jackson"]]
print("\nSquad now (official, includes provisional GW17 cards):")
for i in S9:
    o = ob[i]; print(f"  {nm(i):14s} status {o['status']} chance {o.get('chance_of_playing_next_round')} yellows {o['yellow_cards']} (GW17 +{live[i]['stats']['yellow_cards']}) price {el[i]['now_cost']/10} -> {o['now_cost']/10} news '{o['news'][:40]}'")
print("price changes league-wide since 09:31 pre-deadline snapshot:", sum(1 for i in ob if i in el and ob[i]['now_cost'] != el[i]['now_cost']))
