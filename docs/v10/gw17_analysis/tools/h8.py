"""Longer solver horizon (GW17-24, 8 weeks): only control/struct/ridge natively cover it. Plans scored by those three models."""
import sys, json
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0], SPD + "res_batch5.json"]
sys.path.insert(0, SPD + "tools")
import schedlib as S
from common import *
rows = []
for x in S.SOLVES:
    if "weeks" not in x: continue
    eng, sch, tag = x["id"].split("|"); w = x["weeks"]
    ms = models_for(17, 24); per = {m: S.pure(w, [m], list(R(17, 24)))["net"] for m in ms}
    w0 = w[0]
    rows.append(dict(id=x["id"], eng=eng, sched=sch, tag=tag, gap=x.get("bound_gap_points"), obj=x["objective"], net=np.mean(list(per.values())), ctrl=per["control"], struct=per["struct"], ridge=per["ridge"],
                     first=f"{(w0['chip'] or 'none')} in {','.join(w0['in_names']) or '-'} out {','.join(w0['out_names']) or '-'}", chips=[(k["chip"] or "-") for k in w][:4]))
T = pd.DataFrame(rows); pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
print("Solver horizon 8 (GW17-24); pure net points GW17-24 by control/struct/ridge (mean and each); plans solved with a loose gap (300 s limit): treat differences below ~1.5 points as noise")
print(T.sort_values("net", ascending=False)[["id", "gap", "net", "ctrl", "struct", "ridge", "first"]].head(30).to_string(index=False, float_format=lambda v: f"{v:.2f}"))
