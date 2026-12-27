import sys, json
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import autoplan as AP
import strat as ST
from common import *
T = ST.table(); cache = json.load(open(AP.CACHE))
ids = {"A WC now (published)": "avg|WC17-BB19", "A2 WC now (control-built)": "control|WC17-BB19", "A3 WC now, keep Hill": "avg|WC17-BB19|keepHill", "B 2T Fernandes, WC18, BB19": "avg|WC18-BB19|N2", "B2 booked Fernandes+Kusi-Asare": "control|WC18-BB19|CH2",
       "C BB now + Diop>Jacquet, WC18": "control|WC18-BB17|N1", "D BB now + 2T (Silva,Barry), WC18": "control|WC18-BB17|N2", "D2 BB now + Fernandes 2T, WC18": "control|WC18-BB17|CH2", "D0 BB now, no transfer, WC18": "control|WC18-BB17|N0",
       "E 1T, WC18, BB19": "d4|WC18-BB19|N1", "F roll, WC18, BB19": "d4|WC18-BB19|N0", "G roll, WC19, BB18": "control|WC19-BB18|N0", "H WC17, BB18": "control|WC17-BB18"}
def get(jobkey): return cache.get(AP.key(jobkey))
print("=" * 150, "\nJ/E. SUBSTITUTION-AWARE (calibrated no-play model) weekly expected points summed over the plan, GW17-21; hits charged. 'rate 1' = archive no-play rate, 'rate .5' = half (the engine scores at .5)")
print(f"{'plan':38s}{'ctrl r1':>9s}{'ctrl r.5':>9s}{'d4 r1':>8s}{'d4 r.5':>8s}{'mean':>8s} | {'pure (no subs) 6-model':>22s} | {'GW17 ctrl r1':>12s}{'GW17-19 ctrl r1':>16s}")
rows = {}
for n, i in ids.items():
    r = T[T.id == i]
    if not len(r): continue
    r = r.iloc[0]; tot = {}; per = {}
    for e in ("control", "d4"):
        for s in (1.0, 0.5):
            v = 0; wk = {}
            for k in r.plan:
                if k["gw"] > 21: continue
                chip = (k["chip"] or "").lower(); chip = chip if chip in ("bb", "tc") else None
                c = get((tuple(sorted(k["xi_ids"] + k["bench_ids"])), chip, e, s, k["gw"]))
                if c is None: v = float("nan"); break
                wk[k["gw"]] = c["autosub_xp"] - 4 * k["hits"]; v += wk[k["gw"]]
            tot[(e, s)] = v; per[(e, s)] = wk
    rows[n] = (r, tot, per)
    m = np.mean(list(tot.values()))
    g17 = per[("control", 1.0)].get(17, float("nan")); g1719 = sum(per[("control", 1.0)].get(g, float("nan")) for g in (17, 18, 19))
    print(f"{n:38s}{tot[('control', 1.0)]:9.2f}{tot[('control', 0.5)]:9.2f}{tot[('d4', 1.0)]:8.2f}{tot[('d4', 0.5)]:8.2f}{m:8.2f} | {r.g1721:22.2f} | {g17:12.2f}{g1719:16.2f}")
print("\nRanking by substitution-aware mean (control+D4, both no-play rates):")
rk = sorted(rows.items(), key=lambda kv: -np.mean(list(kv[1][1].values())))
ref = np.mean(list(rows["A WC now (published)"][1].values()))
for n, (r, tot, per) in rk: print(f"   {n:38s}{np.mean(list(tot.values())):8.2f}  vs published Wildcard {np.mean(list(tot.values())) - ref:+.2f}")
print("\nNET BENCH BOOST VALUE after normal automatic substitutions (week of the chip; all-15 expected points minus the same squad's normal XI+subs expected points)")
for n, (r, tot, per) in rows.items():
    for k in r.plan:
        if (k["chip"] or "").upper() == "BB" and k["gw"] <= 21:
            ids_ = tuple(sorted(k["xi_ids"] + k["bench_ids"]))
            out = []
            for e in ("control", "d4"):
                for s in (1.0, 0.5):
                    bb = get((ids_, "bb", e, s, k["gw"]))
                    nb = AP_get = None
            # the no-chip evaluation of the same squad is not in the plan jobs: compute from the same cache if present else mark
            print(f"   {n:38s} BB in GW{k['gw']}: all-15 sub-aware xP: " + " ".join(f"{e}/{s}: {get((ids_, 'bb', e, s, k['gw']))['autosub_xp']:.2f}" for e in ('control', 'd4') for s in (1.0, 0.5)))
