"""D: Fernandes investigation + C: per-transfer marginal value accounting (read-only)."""
import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from common import *
import prof as PF
M6 = models_for(17, 21); M3 = models_for(17, 27)
mean6 = lambda i, a=17, b=21: sum(np.mean([xv(k, i, t) for k in M6]) for t in R(a, b))
mean3 = lambda i, a=17, b=26: sum(np.mean([xv(k, i, t) for k in M3]) for t in R(a, b))
F = pid("B.Fernandes")
print("=" * 130, "\nD1. IS HIS PERFORMANCE SUSTAINABLE? underlying points vs actual (MID: goal 5, assist 3, appearance 2/1, bonus actual, yellow -1)")
def underlying(i, last=None):
    h = [x for x in PF.summ(i).get("history", []) if x["minutes"] > 0]
    if last: h = h[-last:]
    if not h: return None
    xg = sum(float(x["expected_goals"]) for x in h); xa = sum(float(x["expected_assists"]) for x in h)
    ap = sum(2 if x["minutes"] >= 60 else 1 for x in h); bonus = sum(x["bonus"] for x in h); yc = sum(x["yellow_cards"] for x in h)
    mult = {1: 6, 2: 6, 3: 5, 4: 4}[el[i]["element_type"]]; cs = {1: 4, 2: 4, 3: 1, 4: 0}[el[i]["element_type"]]
    u = mult * xg + 3 * xa + ap + cs * sum(x["clean_sheets"] for x in h) + bonus - yc
    act = sum(x["total_points"] for x in h)
    return dict(games=len(h), xg=xg, xa=xa, actual=act, underlying=u, g=sum(x["goals_scored"] for x in h), a=sum(x["assists"] for x in h))
for last in (None, 10, 6, 3):
    u = underlying(F, last); print(f"   {'season' if last is None else 'last %d' % last:9s} games {u['games']:2d}: goals {u['g']} vs xG {u['xg']:.2f} | assists {u['a']} vs xA {u['xa']:.2f} | actual {u['actual']} pts vs underlying {u['underlying']:.1f} ({u['actual'] / u['games']:.2f} vs {u['underlying'] / u['games']:.2f} per game)")
e = el[F]; print(f"   set pieces: penalties order {e['penalties_order']}, corners/indirect FK {e['corners_and_indirect_freekicks_order']}, direct FK {e['direct_freekicks_order']}; minutes {e['minutes']} in {len(PF.summ(F)['history'])} GWs (starts {e['starts']}); status {e['status']} chance {e['chance_of_playing_next_round']}")
print(f"   forecast: GW17 xP control {xv('control', F, 17):.2f}, 6-model GW17-21 mean {mean6(F):.2f} ({mean6(F) / 5:.2f}/wk) vs his season ppg {e['points_per_game']} and underlying {underlying(F)['underlying'] / underlying(F)['games']:.2f}/game; form {e['form']} (recent) is NOT what the forecast uses")
print("   spiky: haul games last 10:", [x["total_points"] for x in PF.summ(F)["history"] if x["minutes"] > 0][-10:])

print("\n" + "=" * 130, "\nD2. EVERY CREDIBLE PREMIUM MIDFIELDER (price >= £8.0m, available) - forecast, underlying, price")
mids = [i for i, x in el.items() if x["element_type"] == 3 and x["now_cost"] >= 80 and x["status"] in ("a", "d") and (x.get("chance_of_playing_next_round") or 100) >= 75]
mids = sorted(mids, key=lambda i: -mean6(i))
print(f"{'name':13s}{'club':>5s}{'£m':>6s}{'own%':>6s}{'form':>6s}{'ppg':>5s}{'xGI/90':>8s}{'u/game':>8s}{'act/g':>7s}{'pens':>5s}{'cnr':>4s}{'xP17':>6s}{'17-21':>7s}{'17-26':>7s}{'per£m':>7s}{'xmin':>6s}  fixtures GW17-21 (FDR)")
for i in mids[:16]:
    u = underlying(i); e = el[i]
    print(f"{nm(i):13s}{teams[e['team']]:>5s}{e['now_cost'] / 10:6.1f}{float(e['selected_by_percent']):6.1f}{e['form']:>6s}{e['points_per_game']:>5s}{float(e['expected_goal_involvements_per_90']):8.2f}{u['underlying'] / u['games']:8.2f}{u['actual'] / u['games']:7.2f}{str(e['penalties_order'] or '-'):>5s}{str(e['corners_and_indirect_freekicks_order'] or '-'):>4s}"
          f"{np.mean([xv(k, i, 17) for k in ENG]):6.2f}{mean6(i):7.2f}{mean3(i):7.2f}{mean3(i) / (e['now_cost'] / 10):7.2f}{np.mean([xm[(i, t)] for t in R(17, 21)]):6.0f}  {' '.join(PF.fixtures_of(i, 17, 21))}")

print("\n" + "=" * 130, "\nC1. MARGINAL VALUE OF EACH WILDCARD TRANSFER (6-model GW17-21 mean xP, then GW17-26 control/struct/ridge) AND ITS PRICE")
tf = rec["action"]["transfers"]; tot = np.zeros(4)
print(f"{'out':13s}{'in':13s}{'sell':>6s}{'buy':>6s}{'dPrice':>7s}{'xP17-21 out':>12s}{'in':>8s}{'delta':>8s}{'delta17-26':>11s}{'dGW17':>7s}")
for t in tf:
    o, i = t["out_id"], t["in_id"]; d = mean6(i) - mean6(o); d26 = mean3(i) - mean3(o); d17 = np.mean([xv(k, i, 17) for k in ENG]) - np.mean([xv(k, o, 17) for k in ENG])
    tot += np.array([i and (el[i]["now_cost"] - sell[o]) / 10, d, d26, d17])
    print(f"{nm(o):13s}{nm(i):13s}{sell[o] / 10:6.1f}{el[i]['now_cost'] / 10:6.1f}{(el[i]['now_cost'] - sell[o]) / 10:+7.1f}{mean6(o):12.2f}{mean6(i):8.2f}{d:+8.2f}{d26:+11.2f}{d17:+7.2f}")
print(f"{'TOTAL':26s}{tot[0]:+13.1f}{'':20s}{tot[1]:+8.2f}{tot[2]:+11.2f}{tot[3]:+7.2f}   (sum of single-player swaps; the squad value is only the sum when every swapped player starts)")
print("   funding: Fernandes costs +£3.7m over Gibbs-White; Gabriel->Silva frees £2.8m, Evanilson->Delap £1.2m, Tavernier->Groß £0.2m, Hill->Muharemović £0.4m; Thomas->Jacquet (+£1.4m), Diop->Hume (+£0.3m), GK pair (+£0.6m)")
fern_gain = mean6(F) - mean6(pid("Gibbs-White")); down = sum(mean6(t["in_id"]) - mean6(t["out_id"]) for t in tf if t["in"] in ("Silva", "Delap", "Muharemović"))
print(f"   Fernandes over Gibbs-White: {fern_gain:+.2f} xP over GW17-21; the three funding downgrades (Gabriel->Silva, Hill->Muharemović, Evanilson->Delap) cost {down:+.2f}")

print("\n" + "=" * 130, "\nD3. ACQUIRING FERNANDES WITH ORDINARY FREE TRANSFERS (no chip): exhaustive search, exact selling prices, XI re-chosen weekly, squad held GW17-21; gain over keeping the squad (6-model mean)")
pool = {}
for e_ in boot["elements"]:
    i = e_["id"]
    if i in squad or e_["status"] in ("u", "n", "s", "i") or (e_["status"] == "d" and (e_.get("chance_of_playing_next_round") or 0) < 75): continue
    pool.setdefault(e_["element_type"], []).append(i)
for k in pool: pool[k] = sorted(pool[k], key=lambda i: -mean6(i))[:45]
base = {m: held(squad, m, list(R(17, 21))) for m in M6}
def ev(new): return {m: held(new, m, list(R(17, 21))) - base[m] for m in M6}
moves = []   # every swap, ignoring the budget (affordability is a property of the combination)
for o in squad:
    for i in pool[el[o]["element_type"]]:
        new = [x for x in squad if x != o] + [i]
        if all(c <= 3 for c in Counter(el[j]["team"] for j in new).values()): moves.append(((o,), (i,), ev(new)))
S1 = sorted(moves, key=lambda s: -np.mean(list(s[2].values())))
def lg1(o, i): return legal([x for x in squad if x != o] + [i], [o], [i])
print("Top single transfers (affordable alone):")
for o, i, r in [s for s in S1 if lg1(s[0][0], s[1][0])][:6]:
    print(f"   {nm(o[0]):12s}-> {nm(i[0]):12s} £{el[i[0]]['now_cost'] / 10:.1f} bank after £{(BANK + sell[o[0]] - el[i[0]]['now_cost']) / 10:.1f}  mean {np.mean(list(r.values())):+.2f}  min {min(r.values()):+.2f} ({sum(v > 0 for v in r.values())}/{len(r)} models)")
fer1 = [s for s in S1 if F in s[1]]
print("Single swaps into Fernandes, ignoring the budget:", [(nm(s[0][0]), round(float(np.mean(list(s[2].values()))), 2), "affordable alone" if lg1(s[0][0], F) else "needs a second sale") for s in fer1[:6]])
top = [(s[0][0], s[1][0]) for s in S1[:110]] + [(s[0][0], s[1][0]) for s in fer1[:12]]
top = list(dict.fromkeys(top)); pairs = []
for a, b in itertools.combinations(top, 2):
    if a[0] == b[0] or a[1] == b[1]: continue
    outs, ins = [a[0], b[0]], [a[1], b[1]]; new = [x for x in squad if x not in outs] + ins
    if legal(new, outs, ins): pairs.append((outs, ins, ev(new)))
P2 = sorted(pairs, key=lambda s: -np.mean(list(s[2].values())))
print(f"Top 2-transfer plans overall ({len(pairs)} legal pairs searched):")
for outs, ins, r in P2[:6]:
    left = (BANK + sum(sell[o] for o in outs) - sum(el[i]["now_cost"] for i in ins)) / 10
    print(f"   {'+'.join(nm(o) for o in outs):24s}-> {'+'.join(nm(i) for i in ins):24s} bank £{left:.1f}  mean {np.mean(list(r.values())):+.2f} min {min(r.values()):+.2f} ({sum(v > 0 for v in r.values())}/{len(r)})")
print("Top 2-transfer plans that bring in Fernandes (his swap paired with EVERY possible second swap):")
fp = []
allm = [(m[0][0], m[1][0]) for m in S1]
for fm in fer1:
    fo = fm[0][0]
    for (o2, i2) in allm:
        if o2 == fo or i2 == F: continue
        outs, ins = [fo, o2], [F, i2]; new = [x for x in squad if x not in outs] + ins
        if legal(new, outs, ins): fp.append((outs, ins, ev(new)))
fp.sort(key=lambda s: -np.mean(list(s[2].values())))
print(f"   {len(fp)} legal pairs")
for outs, ins, r in fp[:8]:
    left = (BANK + sum(sell[o] for o in outs) - sum(el[i]["now_cost"] for i in ins)) / 10
    print(f"   {'+'.join(nm(o) for o in outs):24s}-> {'+'.join(nm(i) for i in ins):24s} bank £{left:.1f}  mean {np.mean(list(r.values())):+.2f} min {min(r.values()):+.2f} ({sum(v > 0 for v in r.values())}/{len(r)})")
best2 = np.mean(list(P2[0][2].values())); bestF = np.mean(list(fp[0][2].values())) if fp else float("nan")
print(f"   best 2-transfer plan overall {best2:+.2f} vs best containing Fernandes {bestF:+.2f}  ->  price of insisting on Fernandes through ordinary transfers: {bestF - best2:+.2f} xP over GW17-21")
