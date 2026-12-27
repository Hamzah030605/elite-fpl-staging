import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import prof as PF
from common import *
from elitefpl.decision.evalx import AutoSub, EngineSet
from elitefpl.decision import engines as DE
es = EngineSet(*DE.load(SPR / "rebuild" / "forecasts")); a = AutoSub(es, seed=17, n=500)
ON = pid("O'Nien")
def hist(i): return PF.summ(i)["history"]
print("O'NIEN (Sunderland DEF, £3.9m): minutes by round 1-16:", [x["minutes"] for x in hist(ON)])
h = hist(ON); print(f"  starts {el[ON]['starts']}/16; last 6 rounds minutes {sum(x['minutes'] for x in h[-6:])} (all 90? {all(x['minutes'] == 90 for x in h[-6:])}); points last 6 {[x['total_points'] for x in h[-6:]]}; yellows {el[ON]['yellow_cards']} (3: P(5th card ban in window) ~0.10)")
print("  Sunderland defenders this season (minutes, starts, last-6 minutes):")
for i, e in sorted(el.items(), key=lambda kv: -kv[1]["minutes"]):
    if e["team"] == el[ON]["team"] and e["element_type"] == 2 and e["minutes"] > 0:
        hh = hist(i); print(f"     {e['web_name']:12s} £{e['now_cost'] / 10:.1f} minutes {e['minutes']:5d} starts {e['starts']:2d} last-6 mins {sum(x['minutes'] for x in hh[-6:]):4d} status {e['status']} {e['news'][:30]}")
print("  Sunderland fixtures:", PF.fixtures_of(ON, 17, 21), "| kickoffs: GW17 Everton away, GW18 Man Utd away, GW19 Hull home (three matches in about 8 days)")
fix = json.load(open(RUN / "frozen/fixtures.json")); fix = fix.get("data", fix)
for g in (17, 18, 19):
    f = [x for x in fix if x["event"] == g and el[ON]["team"] in (x["team_h"], x["team_a"])]
    print(f"   GW{g}:", [(tname[x['team_h']], 'v', tname[x['team_a']], x['kickoff_time']) for x in f])
print("\nENGINE EXPECTED MINUTES by week (xmins) and calibrated P(plays any minutes) = archive calibration at that expected-minutes value:")
cands = ["O'Nien", "Hume", "Jacquet", "Thomas", "Egan", "O'Shea", "Mfuni", "Ajayi", "Mendy", "Delap", "N.Jackson", "Kinsky", "Petrović", "Tzolakis"]
print(f"{'player':12s}{'GW17':>6s}{'GW18':>6s}{'GW19':>6s}{'GW20':>6s}{'GW21':>6s} | P(play GW19) | xP GW19: " + " ".join(f"{k:>6s}" for k in ("ctrl", "struct", "ridge", "d4", "a1")) + " | starts last-6 | yellows")
for n in cands:
    if n not in byname: continue
    i = pid(n); x = [xm[(i, t)] for t in R(17, 21)]; gk = el[i]["element_type"] == 1
    p = a.p_play(x[2], gk); h6 = hist(i)[-6:]
    print(f"{n:12s}" + "".join(f"{v:6.0f}" for v in x) + f" | {p:12.2f} | " + "           " + " ".join(f"{xv(k, i, 19):6.2f}" for k in ("control", "struct", "ridge", "d4", "a1")) + f" | {sum(z['starts'] for z in h6)}/6 | {el[i]['yellow_cards']}")
# BB-week arithmetic
p = a.p_play(xm[(ON, 19)], False); xp = np.mean([xv(k, ON, 19) for k in ("control", "struct", "ridge")])
print(f"\nO'Nien in the Bench Boost week (GW19): P(plays) {p:.2f}; expected points {xp:.2f} (already includes the chance he does not play). P(starts) estimates: recent 6/6 -> {(6 + 1) / (6 + 2):.2f} (Laplace); season 10/16 -> {10 / 16:.2f}; engine xmins/90 -> {xm[(ON, 19)] / 90:.2f}.")
print("  if he does not play in GW19 the Bench Boost gets 0 from that slot (no substitute); the cost is his conditional points ~", round(xp / max(p, 1e-6), 2), "x P(not play)", round(1 - p, 2), "=", round(xp / max(p, 1e-6) * (1 - p), 2), "points of expected loss, already in the xP above.")
