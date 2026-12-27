"""D: Fernandes stress tests - forecasts cut by 10/20/30% (GW17-21) or a missed match; the solver re-plans and the plans are re-scored with the same perturbed forecasts."""
import sys, json
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in ("res_batch1.json", "res_batch2.json") ] + ([SPD + "res_batch4.json"] if __import__("os").path.exists(SPD + "res_batch4.json") else [])
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import schedlib as S
from common import *
F = pid("B.Fernandes")
SC = {"base (no change)": {}, "P90": {g: 0.9 for g in range(17, 22)}, "P80": {g: 0.8 for g in range(17, 22)}, "P70": {g: 0.7 for g in range(17, 22)}, "MISS17": {17: 0.0}, "MISS19": {19: 0.0}}
res = json.load(open(SPR / "res_batch3.json"))
b1 = S.SOLVES  # unperturbed solves for the base scenario (batches 1, 2)
rows = []
def label(x):
    p = x["id"].split("|"); return p
M6 = models_for(17, 21)
out = {}
for x in res:
    if "weeks" not in x: continue
    eng, sch, sc, tag = x["id"].split("|"); out.setdefault((sc, tag), []).append(x)
print("=" * 130, "\nD4. FERNANDES STRESS TEST: 6-model mean pure points GW17-21 of the best re-planned plan in each family, with his forecast cut (all weeks GW17-21) or a missed match.")
print("   families: WC now = Wildcard in GW17 | wait N0/N1/N2 = N ordinary transfers now, Wildcard GW18, BB GW19 | bbnow N0/N1/N2 = Bench Boost GW17 with N transfers, Wildcard GW18")
fams = ["WC", "waitN0", "waitN1", "waitN2", "bbnowN0", "bbnowN1", "bbnowN2"]
print(f"{'scenario':18s}" + "".join(f"{f:>10s}" for f in fams) + "  | leader (margin over WC now)")
store = {}
for sc, mult in SC.items():
    S.PERT = {F: mult} if mult else {}
    line = {}
    for f in fams:
        if sc == "base (no change)":
            # unperturbed plans from batches 1/2/4
            pick = {"WC": ["avg|WC17-BB19", "control|WC17-BB19", "d4|WC17-BB19"], "waitN0": ["control|WC18-BB19|N0", "d4|WC18-BB19|N0", "avg|WC18-BB19|N0"], "waitN1": ["control|WC18-BB19|N1", "d4|WC18-BB19|N1", "avg|WC18-BB19|N1"],
                    "waitN2": ["control|WC18-BB19|N2", "d4|WC18-BB19|N2", "avg|WC18-BB19|N2"], "bbnowN0": ["control|WC18-BB17|N0", "d4|WC18-BB17|N0", "avg|WC18-BB17|N0"], "bbnowN1": ["control|WC18-BB17|N1", "d4|WC18-BB17|N1", "avg|WC18-BB17|N1"],
                    "bbnowN2": ["control|WC18-BB17|N2", "d4|WC18-BB17|N2", "avg|WC18-BB17|N2"]}[f]
            plans = [x for x in b1 if x["id"] in pick]
        else:
            tag = "WC" if f == "WC" else f
            plans = [x for x in out.get((sc, tag), [])]
        vals = [(S.pure(x["weeks"], M6, list(R(17, 21)))["net"], x["id"]) for x in plans]
        line[f] = max(vals) if vals else (float("nan"), "")
    store[sc] = line
    best = max(line, key=lambda f: line[f][0]); print(f"{sc:18s}" + "".join(f"{line[f][0]:10.2f}" for f in fams) + f"  | {best} ({line[best][0] - line['WC'][0]:+.2f})")
S.PERT = {}
print("\nBreak-even: the Wildcard-now plan vs the best waiting plan (waitN2 = Fernandes by ordinary transfers if he stays in the forecast)")
for sc in SC: print(f"   {sc:18s}: WC now {store[sc]['WC'][0]:.2f} | best wait {max(store[sc][f][0] for f in ('waitN0','waitN1','waitN2')):.2f} | best BB-now {max(store[sc][f][0] for f in ('bbnowN0','bbnowN1','bbnowN2')):.2f}")

print("\nD5. FIXED PLANS (no re-planning): you buy him, then his forecast falls or he misses a match. 6-model mean pure points GW17-21")
FIX = {"A WC now (published)": "avg|WC17-BB19", "B 2T Fernandes now, WC18": "avg|WC18-BB19|N2", "C BB now + Diop>Jacquet": "control|WC18-BB17|N1", "D BB now + 2T Silva,Barry, WC18": "control|WC18-BB17|N2", "E 1T no Fernandes": "d4|WC18-BB19|N1", "F roll": "d4|WC18-BB19|N0"}
byid = {x["id"]: x for x in b1}
print(f"{'plan':34s}" + "".join(f"{s:>11s}" for s in SC))
for n, i in FIX.items():
    if i not in byid: continue
    vals = []
    for sc, mult in SC.items():
        S.PERT = {F: mult} if mult else {}; vals.append(S.pure(byid[i]["weeks"], M6, list(R(17, 21)))["net"])
    S.PERT = {}
    print(f"{n:34s}" + "".join(f"{v:11.2f}" for v in vals) + "   | loss vs base " + "  ".join(f"{v - vals[0]:+.2f}" for v in vals[1:]))
# break-even multiplier of Fernandes' forecast at which plan A (published Wildcard, holds him GW17-21) equals plan E (1 transfer, no Fernandes) and roll F
import numpy as np
for other in ("E 1T no Fernandes", "F roll"):
    lo, hi = 0.0, 1.0
    for _ in range(30):
        m = (lo + hi) / 2; S.PERT = {F: {g: m for g in range(17, 22)}}
        a = S.pure(byid[FIX["A WC now (published)"]]["weeks"], M6, list(R(17, 21)))["net"]; b = S.pure(byid[FIX[other]]["weeks"], M6, list(R(17, 21)))["net"]
        if a > b: hi = m
        else: lo = m
    S.PERT = {}
    print(f"   break-even: plan A (held Wildcard squad) equals {other} when Fernandes' forecast is {hi:.3f} of the model value for GW17-21, i.e. a cut of {100 * (1 - hi):.1f}%")
