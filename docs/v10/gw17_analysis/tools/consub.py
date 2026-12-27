import sys, json, pickle
ARGS = sys.argv[1:]
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import autoplan as AP
from common import *
def main():
    T = pickle.load(open(SPR / "cons_T.pkl", "rb"))
    W = T[(T.sched == "WC17-BB19") & (T.chip == "WC")]
    KEYS = ["base", "keepGabriel", "keepHill", "keepBoth", "sellBoth", "noFernandes", "noBarnes", "noGomez", "noBarnes+Gomez", "noTrafford", "noTzolakis", "noTrafford+Tzolakis", "noJacquet", "noHume", "noJacquet+Hume", "noDelap", "keepEvanilson", "lockN.Jackson", "noSilva", "noMuharemovic", "noGross", "WCn7", "WCn6", "WCn5", "WCn4", "WCn3", "keepVerb+Kinsky", "keepThomas+Diop"]
    best = {}
    for k in KEYS:
        g = W[W.tag == k]
        if len(g): best[k] = g.sort_values("g1721", ascending=False).iloc[0]
    jobs = []
    for k, r in best.items(): jobs += AP.plan_jobs(r.plan)
    jobs = list(dict.fromkeys(jobs)); print(len(jobs), "evaluations", flush=True)
    _, cache = AP.run(jobs, workers=2)
    def sub_total(plan):
        tot = []
        for e in ("control", "d4"):
            for s in (1.0, 0.5):
                tot.append(sum(cache[AP.key((tuple(sorted(k["xi_ids"] + k["bench_ids"])), ((k["chip"] or "").lower() if (k["chip"] or "").lower() in ("bb", "tc") else None), e, s, k["gw"]))]["autosub_xp"] - 4 * k["hits"] for k in plan if k["gw"] <= 21))
        return float(np.mean(tot))
    ref_p = best["base"].g1721; ref_s = sub_total(best["base"].plan)
    print(f"{'constraint':24s}{'gen':>8s}{'pure17-21':>10s}{'vs base':>9s}{'sub-aware':>10s}{'vs base':>9s}{'bank':>6s}   changes (in <- out)")
    for k, r in sorted(best.items(), key=lambda kv: -sub_total(kv[1].plan)):
        s = sub_total(r.plan); print(f"{k:24s}{r.eng:>8s}{r.g1721:10.2f}{r.g1721 - ref_p:+9.2f}{s:10.2f}{s - ref_s:+9.2f}{r.bank:6.1f}   {r.ins}  <-  {r.outs}")

if __name__ == '__main__':
    main()
