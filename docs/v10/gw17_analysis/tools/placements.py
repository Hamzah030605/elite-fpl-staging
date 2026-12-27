"""E: all six legal Wildcard x Bench Boost placements (+ Wildcard unused): best plan per placement on the pure and substitution-aware bases."""
import sys, json
ARGS = sys.argv[1:]
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in ("res_batch1.json", "res_batch2.json", "res_batch4.json")]
sys.path.insert(0, SPD + "tools")
import schedlib as S, autoplan as AP
from common import *
def main():
    M6 = models_for(17, 21); rows = []
    for x in S.SOLVES:
        if "weeks" not in x: continue
        p = x["id"].split("|")
        if len(p) < 2 or p[0] not in ("control", "d4", "avg", "cons3"): continue
        tag = p[2] if len(p) > 2 else ""
        if tag and not (tag.startswith("N") and tag[1:].isdigit()) and tag not in ("CH2", "base"): continue
        rows.append(dict(id=x["id"], sched=p[1], plan=x["weeks"], pure=S.pure(x["weeks"], M6, list(R(17, 21)))["net"], p26=S.pure(x["weeks"], models_for(17, 26), list(R(17, 26)))["net"]))
    T = pd.DataFrame(rows)
    # choose per placement the 4 best by pure, evaluate sub-aware
    sel = T.sort_values("pure", ascending=False).groupby("sched").head(5)
    jobs = []
    for _, r in sel.iterrows(): jobs += AP.plan_jobs(r.plan)
    _, cache = AP.run(list(dict.fromkeys(jobs)), workers=4)
    def sub(plan):
        t = []
        for e in ("control", "d4"):
            for s in (1.0, 0.5):
                t.append(sum(cache[AP.key((tuple(sorted(k["xi_ids"] + k["bench_ids"])), ((k["chip"] or "").lower() if (k["chip"] or "").lower() in ("bb", "tc") else None), e, s, k["gw"]))]["autosub_xp"] - 4 * k["hits"] for k in plan if k["gw"] <= 21))
        return float(np.mean(t))
    sel = sel.copy(); sel["sub"] = [sub(p) for p in sel.plan]
    print(f"{'placement':11s}{'best by pure: id':34s}{'pure':>8s}{'17-26':>8s}{'sub-aware':>10s} | {'best by sub-aware: id':34s}{'pure':>8s}{'sub-aware':>10s}")
    for s in ["WC17-BB19", "WC17-BB18", "WC18-BB19", "WC18-BB17", "WC19-BB18", "WC19-BB17", "BB17", "BB18", "BB19"]:
        g = sel[sel.sched == s]
        if not len(g): continue
        a = g.sort_values("pure", ascending=False).iloc[0]; b = g.sort_values("sub", ascending=False).iloc[0]
        print(f"{s:11s}{a.id:34s}{a.pure:8.2f}{a.p26:8.2f}{a['sub']:10.2f} | {b.id:34s}{b.pure:8.2f}{b['sub']:10.2f}")
if __name__ == "__main__": main()
