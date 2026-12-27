import sys, json
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0], SPD + "res_batch1.json"]
sys.path.insert(0, SPD + "tools")
import schedlib as S, autoplan as AP
from common import *
def main():
    res = [x for x in json.load(open(SPD + "res_batch8.json")) if "weeks" in x]; M6 = models_for(17, 21)
    pub = next(x for x in S.SOLVES if x["id"] == "avg|WC17-BB19"); pubsq = set(pub["weeks"][0]["in_names"])
    jobs = []
    for x in res: jobs += AP.plan_jobs(x["weeks"])
    for k in pub["weeks"]: pass
    jobs += AP.plan_jobs(pub["weeks"]); jobs = list(dict.fromkeys(jobs)); _, cache = AP.run(jobs, workers=3)
    def sub(plan):
        t = []
        for e in ("control", "d4"):
            for s in (1.0, 0.5):
                t.append(sum(cache[AP.key((tuple(sorted(k["xi_ids"] + k["bench_ids"])), ((k["chip"] or "").lower() if (k["chip"] or "").lower() in ("bb", "tc") else None), e, s, k["gw"]))]["autosub_xp"] - 4 * k["hits"] for k in plan if k["gw"] <= 21))
        return float(np.mean(t))
    print(f"{'objective / schedule':34s}{'pure 6-model':>13s}{'sub-aware':>10s}  first-week transfers (in <- out)")
    print(f"{'published (avg/d4) WC17-BB19':34s}{S.pure(pub['weeks'], M6, list(R(17, 21)))['net']:13.2f}{sub(pub['weeks']):10.2f}  {sorted(pubsq)}")
    for x in sorted(res, key=lambda z: z["id"]):
        w0 = x["weeks"][0]; print(f"{x['id'].replace('control|', ''):34s}{S.pure(x['weeks'], M6, list(R(17, 21)))['net']:13.2f}{sub(x['weeks']):10.2f}  in {w0['in_names']} out {w0['out_names']} bank {w0['itb_after']:.1f}  [same as published: {set(w0['in_names']) == pubsq}]")
if __name__ == "__main__": main()
