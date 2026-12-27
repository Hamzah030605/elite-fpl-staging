import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import prof as PF
from common import *
NJ, DE = pid("N.Jackson"), pid("Delap")
def hist(i): return PF.summ(i)["history"]
print("MINUTES BY GAMEWEEK (rounds 1-16)")
for i in (NJ, DE):
    h = hist(i); print(f"  {nm(i):10s} " + " ".join(f"{x['minutes']:3d}" for x in h) + f"  | starts {el[i]['starts']}/16, minutes {el[i]['minutes']}, last 6: {sum(x['minutes'] for x in h[-6:])}, last 6 starts {sum(x['starts'] for x in h[-6:])}")
    print(f"  {'points':10s} " + " ".join(f"{x['total_points']:3d}" for x in h))
    print(f"  {'xGI':10s} " + " ".join(f"{float(x['expected_goal_involvements']):3.1f}" for x in h))
def under(i, last=None):
    h = [x for x in hist(i) if x["minutes"] > 0]; h = h[-last:] if last else h
    xg = sum(float(x["expected_goals"]) for x in h); xa = sum(float(x["expected_assists"]) for x in h); g = sum(x["goals_scored"] for x in h); a = sum(x["assists"] for x in h)
    ap = sum(2 if x["minutes"] >= 60 else 1 for x in h); bon = sum(x["bonus"] for x in h); yc = sum(x["yellow_cards"] for x in h); pts = sum(x["total_points"] for x in h)
    u = 4 * xg + 3 * xa + ap + bon - yc
    return dict(n=len(h), g=g, xg=xg, a=a, xa=xa, pts=pts, ppg=pts / len(h), u_ppg=u / len(h), mins=sum(x["minutes"] for x in h))
print("\nUNDERLYING vs ACTUAL (forward: goal 4, assist 3, appearance, actual bonus, yellow -1)")
for i in (NJ, DE):
    for lab, last in (("season", None), ("last 10", 10), ("last 6", 6)):
        u = under(i, last); print(f"  {nm(i):10s} {lab:8s} games {u['n']:2d}: goals {u['g']} vs xG {u['xg']:.2f} | assists {u['a']} vs xA {u['xa']:.2f} | actual {u['ppg']:.2f} pts/game vs underlying {u['u_ppg']:.2f}")
print("\nSET PIECES / PENALTIES: N.Jackson pens order", el[NJ]["penalties_order"], "corners", el[NJ]["corners_and_indirect_freekicks_order"], "| Delap pens order", el[DE]["penalties_order"])
print("\nCOMPETITION FOR THE POSITION (same club, forwards; minutes this season, starts, last-6 minutes)")
for t, who in ((el[NJ]["team"], NJ), (el[DE]["team"], DE)):
    print(f"  {tname[t]}:")
    for i, e in sorted(el.items(), key=lambda kv: -kv[1]["minutes"]):
        if e["team"] == t and e["element_type"] == 4 and e["minutes"] > 0:
            h = hist(i); print(f"     {e['web_name']:12s} £{e['now_cost'] / 10:.1f} minutes {e['minutes']:5d} starts {e['starts']:2d} last-6 mins {sum(x['minutes'] for x in h[-6:]):4d} pts {e['total_points']:3d} status {e['status']} {e['news'][:40]}")
print("\nMODEL FORECASTS (xP GW17 / GW17-21 sum) and implied points per 90 at forecast minutes")
for i in (NJ, DE):
    print(f"  {nm(i):10s} " + " | ".join(f"{k}: {xv(k, i, 17):.2f}/{sum(xv(k, i, t) for t in R(17, 21)):.1f}" for k in ENG if k != "d6") + f" | xmins {np.mean([xm[(i, t)] for t in R(17, 21)]):.0f} -> per90 {xv('control', i, 17) / (xm[(i, 17)] / 90):.2f}")
print("  fixtures N.Jackson:", PF.fixtures_of(NJ, 17, 22)); print("  fixtures Delap     :", PF.fixtures_of(DE, 17, 22))
print("\nAVAILABILITY: N.Jackson status", el[NJ]["status"], "chance", el[NJ].get("chance_of_playing_next_round"), "news '", el[NJ]["news"], "' yellows", el[NJ]["yellow_cards"], "| Delap yellows", el[DE]["yellow_cards"], "(served), chance", el[DE].get("chance_of_playing_next_round"))
# how much of the S9 advantage survives if N.Jackson's forecast is regressed to his underlying rate
for i in (NJ, DE):
    u = under(i)
    print(f"  {nm(i)}: season points/game {u['ppg']:.2f}, underlying {u['u_ppg']:.2f} -> regression factor {u['u_ppg'] / u['ppg']:.2f}")
