"""Items 5-7: suspension scenario tree for De Cuyper, Groß, Silva. Each is banned GW18 ('a'), banned GW19 ('b') or neither ('c')."""
import sys, json, itertools
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0], SPD + "res_batch14.json"]
sys.path.insert(0, SPD + "tools")
import schedlib as S, prof as PF
from common import *
DC, G, SI = pid("De Cuyper"), pid("Groß"), pid("Silva"); TRIO = (DC, G, SI)
def yshr(i):
    h = [x for x in PF.summ(i).get("history", []) if x["minutes"] > 0]; return (sum(x["yellow_cards"] for x in h) + 12 * 0.13) / (len(h) + 12)
P = {i: yshr(i) for i in TRIO}
print("HOW THE 86% WAS CALCULATED. Card rate per appearance p = (yellows + 12 x 0.13) / (appearances + 12) (a shrinkage to a 13% league prior with the weight of 12 appearances): " + ", ".join(f"{nm(i)} {el[i]['yellow_cards']} yellows in {len([x for x in PF.summ(i)['history'] if x['minutes'] > 0])} apps -> p = {P[i]:.3f}" for i in TRIO))
p = P[DC]
print(f"A player on four yellows reaches five with ONE more card; matches GW17, GW18, GW19 count (official table: 'up to and including 19 Premier League matches'). P(at least one card in 3 matches) = 1-(1-p)^3 = {1 - (1 - p) ** 3:.3f}; independence across the three players: 1-(1-0.486)^3 = {1 - (1 - (1 - (1 - p) ** 3)) ** 3:.3f}. With the raw rate 0.25: 0.578 each, 0.925 combined; with a 2-match window 0.36 each, 0.74 combined.")
print("It is the probability that AT LEAST ONE is banned for AT LEAST ONE of GW18-20; it is NOT the probability of a ban in the Bench Boost week. Ban in a given week: GW18 = card in GW17 (p); GW19 = first card in GW18 ((1-p)p); GW20 = first card in GW19 ((1-p)^2 p).")
q18 = p; q19 = (1 - p) * p; q20 = (1 - p) ** 2 * p
print(f"  per player: banned GW18 {q18:.3f}, GW19 {q19:.3f}, GW20 {q20:.3f}, never in window {(1 - p) ** 3:.3f}")
from math import comb
for wk, q in (("GW18", q18), ("GW19 (Bench Boost week)", q19)):
    dist = [comb(3, k) * q ** k * (1 - q) ** (3 - k) for k in range(4)]
    print(f"  number of the trio suspended in {wk}: 0 {dist[0]:.3f}  1 {dist[1]:.3f}  2 {dist[2]:.3f}  3 {dist[3]:.3f}   (P at least one {1 - dist[0]:.3f}, expected {3 * q:.2f})")
res = {x["id"]: x for x in S.SOLVES if "weeks" in x}; M6 = models_for(17, 21)
def prob(st):
    pr = 1.0
    for s in st: pr *= {"a": q18, "b": q19, "c": 1 - q18 - q19}[s]
    return pr
def zero_pert(st):
    d = {}
    for pl, s in zip(TRIO, st):
        if s == "a": d[pl] = {18: 0.0}
        if s == "b": d[pl] = {19: 0.0}
    return d
def val(plan_w, st):
    S.PERT = zero_pert(st); v = S.pure(plan_w, M6, list(R(17, 21)))["net"]; S.PERT = {}; return v
print("\nEXPECTED VALUE OF EACH SQUAD AND BENCH BOOST TIMING (pure expected points GW17-21, 6 models; 27 scenarios weighted by probability; the solver responds to bans known at each deadline using free transfers and the £0.1m/£0.2m bank). 'ignore' = keep the unsuspended plan and let the zeros fall where they may.")
summary = {}
for sq in ("S9", "S1"):
    for b in (18, 19):
        base = res[f"control|{sq}|BB{b}|ccc"]["weeks"]; e_resp = e_ign = e0 = 0.0; n = 0
        for st in itertools.product("abc", repeat=3):
            x = res.get(f"control|{sq}|BB{b}|{''.join(st)}")
            if not x: continue
            pr = prob(st); r = val(x["weeks"], st); ig = val(base, st); e_resp += pr * r; e_ign += pr * ig; n += 1
        summary[(sq, b)] = (e_resp, e_ign, n)
        print(f"  {sq} with Bench Boost GW{b}: E[value] responding {e_resp:.2f}, ignoring bans {e_ign:.2f}, no-suspension plan {val(base, 'ccc'):.2f}  ({n} scenarios)  -> expected cost of suspensions {val(base, 'ccc') - e_resp:.2f} after responding, {val(base, 'ccc') - e_ign:.2f} if ignored")
print("\nSCENARIO TABLE (by how many of the trio are suspended in the Bench Boost week GW19 / in GW18), S9 vs S1, Bench Boost in GW19; value responding to the bans (pure GW17-21), loss vs no-suspension plan, gain from responding")
for sq in ("S9", "S1"):
    base = res[f"control|{sq}|BB19|ccc"]["weeks"]; b0 = val(base, "ccc")
    print(f"\n  {sq}: no-suspension plan {b0:.2f}")
    print(f"  {'scenario (DC,G,SI)':20s}{'prob':>8s}{'resp':>8s}{'ignore':>8s}{'gain':>7s}  response (GW18 / GW19 transfers)")
    for st in sorted(itertools.product("abc", repeat=3), key=lambda s: (-prob(s))):
        x = res.get(f"control|{sq}|BB19|{''.join(st)}")
        if not x or prob(st) < 0.01 and sum(s != "c" for s in st) > 2: continue
        r = val(x["weeks"], st); ig = val(base, st); w = x["weeks"]
        lab = "".join(st); desc = " ; ".join(f"GW{k['gw']}: {','.join(k['in_names']) or '-'} <- {','.join(k['out_names']) or '-'}{' (hit)' if k['hits'] else ''}" for k in w[1:3] if k["in"])
        print(f"  {lab:20s}{prob(st):8.3f}{r:8.2f}{ig:8.2f}{r - ig:7.2f}  {desc or 'no transfers'}")
        if sum(s != 'c' for s in st) >= 0 and False: pass
import pickle; pickle.dump(summary, open(SPD + "tree_res.pkl", "wb"))
