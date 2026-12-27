import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np
D = pd.read_parquet(PM + "/out/struct_detail_gw17.parquet").set_index("player_id")
S9n = ["Trafford","Kinsky","Silva","De Cuyper","Muharemović","Hume","O'Nien","B.Fernandes","Barnes","Wirtz","Groß","Gomez","Haaland","Calvert-Lewin","N.Jackson"]
S9 = [pid(n) for n in S9n]; ORIG = list(squad)
CMP = [("app","pts_app"),("goals","pts_goals"),("assists","pts_assists"),("cs","pts_cs"),("gc","pts_gc"),("saves","pts_saves"),("bonus","pts_bonus"),("dc","pts_dc"),("cards","pts_cards")]
IDM = {"minutes":"app","goals_scored":"goals","assists":"assists","clean_sheets":"cs","goals_conceded":"gc","saves":"saves","bonus":"bonus","defensive_contribution":"dc","yellow_cards":"cards","red_cards":"cards","own_goals":"other","penalties_missed":"other","penalties_saved":"other"}
def real_comp(i):
    c = {k: 0 for k in [a for a,_ in CMP] + ["other"]}
    if i in live:
        for ex in live[i]["explain"]:
            for s in ex["stats"]: c[IDM.get(s["identifier"], "other")] += s["points"]
    return c
def row(i):
    e = el[i]; d = D.loc[i]; f = [f for f in gw_fx if e["team"] in (f["team_h"], f["team_a"])][0]; home = f["team_h"] == e["team"]
    opp = f["team_a"] if home else f["team_h"]; diff = f["team_h_difficulty"] if home else f["team_a_difficulty"]
    rc = real_comp(i); st = live[i]["stats"]
    r = dict(id=i, name=nm(i), pos=pos[e["element_type"]], team=otn[e["team"]], opp=("v " if home else "@ ") + otn[opp], fdr=diff, price=e["now_cost"]/10, state=state(i),
             xp_ctrl=xv("control", i, G), **{f"xp_{k}": xv(k, i, G) for k in ("struct","ridge","d4","a1","d5")}, sd=float(np.sqrt(d.xp_var)), xmins=d.xmins, p_start=d.p_start_fx, p60=d.p60,
             p_cs=d.p_cs, p_attack=1-np.exp(-(d.xg+d.xa)), p_dc=d.p_dc, lam_for=d.lam_for, lam_against=d.lam_against,
             mins=st["minutes"], pts=st["total_points"], goals=st["goals_scored"], ast=st["assists"], cs=st["clean_sheets"], saves=st["saves"], dcount=st["defensive_contribution"], bonus=st["bonus"], xG=float(st["expected_goals"]), xA=float(st["expected_assists"]), xGC=float(st["expected_goals_conceded"]))
    for a, p in CMP: r["e_" + a] = d[p]; r["a_" + a] = rc[a]
    r["e_adj"] = xv("control", i, G) - d.xp   # ridge / ensemble adjustment (control - structural), not split by component
    r["a_other"] = rc["other"]
    return r
T = pd.DataFrame([row(i) for i in sorted(set(S9) | set(ORIG))]).set_index("name")
T["err"] = T.pts - T.xp_ctrl; T["z"] = T.err / T.sd
T.to_csv(PM + "/out/gw17_player_decomposition.csv")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)
print("S9 players: forecast vs actual (GW17; pending rows have no result yet)")
c = ["pos","opp","fdr","price","state","xp_ctrl","xp_struct","xp_ridge","xp_d4","xp_a1","xp_d5","sd","xmins","p_start","p60","mins","pts","err","z"]
print(T.loc[S9n, c].round(2).to_string())
print("\nSources of points, S9 (expected component | actual component)")
for n in S9n:
    r = T.loc[n]; print(f"{n:14s} xP {r.xp_ctrl:5.2f} act {r.pts:3.0f} | " + " ".join(f"{a}:{r['e_'+a]:+.2f}|{r['a_'+a]:+.0f}" for a,_ in CMP if abs(r['e_'+a])>0.05 or abs(r['a_'+a])>0) + f" | adj {r.e_adj:+.2f} other {r.a_other:+.0f}")
print("\nattack/CS probabilities and outcomes (S9)")
print(T.loc[S9n, ["p_cs","cs","p_attack","goals","ast","xG","xA","p_dc","dcount","lam_for","lam_against","xGC"]].round(2).to_string())
