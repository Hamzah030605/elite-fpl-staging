import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np, itertools
ents = {6584976: "Steve", 5804101: "Hamzah", 5218048: "Louis", 582104: "Cliff", 2625640: "Mark", 8695830: "Mason", 7221677: "Daniel", 8762681: "Chris"}
std = {r["entry"]: r["total"] for r in json.load(open(OFF + "/league_1866928.json"))["standings"]["results"]}
DET = pd.read_parquet(PM + "/out/struct_detail_all.parquet"); DET = DET.groupby(["player_id", "event"]).agg(xp=("xp", "sum"), var=("xp_var", "sum")).reset_index(); SDm = {(r.player_id, r.event): np.sqrt(r["var"]) for _, r in DET.iterrows()}
W = list(range(18, 23)); rng = np.random.default_rng(5); N = 20000
def picks(e): return json.load(open(f"{OFF}/lg_picks17_{e}.json" if e != 5804101 else f"{OFF}/picks_event_17.json"))
def gw17_total(e):
    p = picks(e)["picks"]; xi = [q["element"] for q in sorted(p, key=lambda q: q["position"])[:11]]; cap = [q["element"] for q in p if q["is_captain"]][0]
    tot = sum(proj_pts(i) * q["multiplier"] for q in p for i in [q["element"]] ) ; so_far = sum(raw_pts(q["element"]) * q["multiplier"] for q in p); return so_far, tot
def week_samples(sq, w, chip=None):
    """simulate one week for a static squad: XI/captain chosen by control xP; normal approximation, independent players (understates common shocks)"""
    mean = {i: xv("control", i, w) for i in sq}; sd = {i: SDm.get((i, w), 2.0) for i in sq}
    by = {k: sorted([i for i in sq if el[i]["element_type"] == k], key=lambda i: -mean[i]) for k in (1, 2, 3, 4)}
    best = None
    for d, m, f in FORM:
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f: continue
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]; v = sum(mean[i] for i in xi) + max(mean[i] for i in xi)
        if best is None or v > best[0]: best = (v, xi)
    xi = best[1]; cap = max(xi, key=lambda i: mean[i])
    if chip == "bb": xi = sq
    draw = lambda i: np.maximum(rng.normal(mean[i], sd[i], N), 0)
    s = sum(draw(i) for i in xi) + draw(cap) * 1.0
    return s, best[0] if chip != "bb" else sum(mean[i] for i in sq) + mean[cap]
res = {}
for e, n in ents.items():
    p = picks(e)["picks"]; sq = [q["element"] for q in p]; so_far, proj = gw17_total(e)
    base = std[e] - (std[e] - 0) * 0
    # league 'total' already includes live GW17 points to date; add pending GW17 expectation
    tot0 = std[e] + (proj - so_far); sims = np.full(N, tot0, float); exp = {}
    for w in W:
        chip = "bb" if (e == 5804101 and w == 19) else None
        s, ex = week_samples(sq, w, chip); sims = sims + s; exp[w] = ex
    res[n] = dict(total_now=std[e], proj_gw17_final=tot0, exp_gw18_22=sum(exp.values()), sims=sims, per=exp)
ours = res["Hamzah"]; print("static-squad projection: league total after GW17 completes (pending at pre-deadline xP) and expected GW18-22 points (control xP, XI re-chosen weekly, no transfers; Hamzah plays BB in GW19)")
for n, r in sorted(res.items(), key=lambda kv: -kv[1]["proj_gw17_final"]): print(f"  {n:7s} total now {r['total_now']}  projected after GW17 {r['proj_gw17_final']:.1f}  expected GW18-22 {r['exp_gw18_22']:.1f}  -> GW22 {r['proj_gw17_final']+r['exp_gw18_22']:.1f}  sd {r['sims'].std():.1f}")
M = np.vstack([r["sims"] for r in res.values()]); names = list(res)
first = (M.argmax(axis=0) == names.index("Hamzah")).mean(); beat = (res["Hamzah"]["sims"] > res["Steve"]["sims"]).mean()
print(f"\nP(Hamzah top of the 8-manager league after GW22) = {first:.3f};  P(Hamzah ahead of Steve after GW22) = {beat:.3f}  [approximation: static squads, independent player outcomes, rivals keep unused chips unplayed]")
print("Steve vs us, expected points per week GW18-22 (control xP):", {w: (round(res['Steve']['per'][w], 1), round(res['Hamzah']['per'][w], 1)) for w in W})
# with realistic common shocks the sd of the difference is larger: report how P(beat Steve) changes if the sd of the paired difference is inflated by 30%
d = res["Hamzah"]["sims"] - res["Steve"]["sims"]; 
from scipy.stats import norm
for k in (1.0, 1.3, 1.6): print(f"  inflating the difference sd x{k}: P(ahead of Steve) = {1 - norm.cdf(0, d.mean(), d.std() * k):.3f}")
