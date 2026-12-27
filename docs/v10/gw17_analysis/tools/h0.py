"""What would the solver choose with every unvalidated objective term removed? plans from batch 7, scored pure and substitution-aware."""
import sys, json
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0], SPD + "res_batch7.json"]
sys.path.insert(0, SPD + "tools")
import schedlib as S
import autoplan as AP
from common import *
def main():
    M6 = models_for(17, 21); rows = []
    for x in S.SOLVES:
        if "weeks" not in x: continue
        eng, sch, tag = x["id"].split("|"); w0 = x["weeks"][0]
        rows.append(dict(id=x["id"], eng=eng, sched=sch, tag=tag, pure=S.pure(x["weeks"], M6, list(R(17, 21)))["net"], solver_pure_obj=x["objective"], plan=x["weeks"],
                         first=f"{(w0['chip'] or 'none')} in {','.join(w0['in_names']) or '-'} out {','.join(w0['out_names']) or '-'}", ft22=0))
    T = pd.DataFrame(rows).sort_values("pure", ascending=False)
    top = T.head(14)
    jobs = []
    for _, r in top.iterrows(): jobs += AP.plan_jobs(r.plan)
    jobs = list(dict.fromkeys(jobs)); print(len(jobs), "substitution-aware evaluations", flush=True)
    _, cache = AP.run(jobs, workers=3)
    def sub(plan):
        t = []
        for e in ("control", "d4"):
            for s in (1.0, 0.5):
                t.append(sum(cache[AP.key((tuple(sorted(k["xi_ids"] + k["bench_ids"])), ((k["chip"] or "").lower() if (k["chip"] or "").lower() in ("bb", "tc") else None), e, s, k["gw"]))]["autosub_xp"] - 4 * k["hits"] for k in plan if k["gw"] <= 21))
        return float(np.mean(t))
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 100)
    top = top.copy(); top["sub_aware"] = [sub(p) for p in top.plan]
    print("HEURISTICS REMOVED (FT value, bank value, bench weights, vice weight, FT-use penalty, last-2-weeks no-transfer rule all off): solver objective = pure expected points")
    print(top.sort_values("pure", ascending=False)[["id", "solver_pure_obj", "pure", "sub_aware", "first"]].to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    print("\nBest by substitution-aware score among them:"); print(top.sort_values("sub_aware", ascending=False)[["id", "pure", "sub_aware", "first"]].head(6).to_string(index=False, float_format=lambda v: f"{v:.2f}"))
if __name__ == "__main__": main()
