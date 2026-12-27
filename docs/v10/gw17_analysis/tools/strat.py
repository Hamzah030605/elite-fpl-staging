"""All solved plans as one table with identical-horizon native-model metrics, plus named strategy families."""
import sys, os
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
_files = [f for f in ("res_batch1.json", "res_batch2.json", "res_batch4.json") if os.path.exists(f"/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/{f}")]
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in _files]
import schedlib as S
from common import *

def ft_after(plan_w):
    """free transfers available at the start of each week (as solved) and at the start of the week after the plan (GW22), by the solver's own rule: a chip week (WC/FH) adds no new transfer"""
    fts = {w["gw"]: w["free_transfers"] for w in plan_w}
    w = plan_w[-1]; chip = (w["chip"] or "").upper()
    nxt = w["free_transfers"] if chip in ("WC", "FH") else min(5, max(1, w["free_transfers"] - (len(w["in"]) - w["hits"]) + 1))
    return fts, nxt

def family(x):
    p = x["id"].split("|"); eng, sch = p[0], p[1]; tag = p[2] if len(p) > 2 else ""
    w0 = x["weeks"][0]; chip0 = (w0["chip"] or "").upper(); n0 = len(w0["in"])
    if chip0 == "WC": f = "WC now"
    elif chip0 == "BB": f = "BB now"
    else: f = {0: "roll", 1: "1T", 2: "2T", 3: "3T"}.get(n0, f"{n0}T")
    return f

def table(solves=None):
    rows = []
    for x in (solves or S.SOLVES):
        if "weeks" not in x: continue
        p = x["id"].split("|"); eng, sch = p[0], p[1]; tag = p[2] if len(p) > 2 else ""
        if tag and tag not in ("base",) and not (tag.startswith("N") and tag[1:].isdigit()) and tag not in ("CH2", "CH2w", "NF2", "T1jackson", "T1thiago", "T1gomezgross", "BBnow1", "keepHill", "keepGabriel", "keepBoth", "noFernandes"): continue  # constrained variants are handled by cons.py
        if tag.startswith("WCn"): continue
        w0 = x["weeks"][0]; h = S.hz_vals(x["weeks"]); fts, ft22 = ft_after(x["weeks"])
        pure5 = sum(k["xp_lineup"] - 4 * k["hits"] for k in x["weeks"])
        rows.append(dict(id=x["id"], eng=eng, sched=sch, tag=tag, fam=family(x), obj=x["objective"], pure_ctrl=pure5, g17=h["GW17"]["net"], g1719=h["GW17-19"]["net"], g1721=h["GW17-21"]["net"], g1726=h["GW17-26"]["net"],
                         ft18=fts.get(18), ft22=ft22, hits0=w0["hits"], n0=len(w0["in"]), bank=w0["itb_after"], moves=[len(k["in"]) for k in x["weeks"]], chips=[(k["chip"] or "-") for k in x["weeks"]],
                         ins=",".join(w0["in_names"]), outs=",".join(w0["out_names"]), plan=x["weeks"]))
    return pd.DataFrame(rows)
GEN = ("control", "d4", "avg", "cons3")   # the pre-registered plan generators
if __name__ == "__main__":
    T = table(); T = T[T.eng.isin(GEN)]
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 80)
    print(len(T), "plans")
    print(T.sort_values("g1721", ascending=False)[["id", "fam", "g17", "g1719", "g1721", "g1726", "ft18", "ft22", "bank", "ins"]].head(30).to_string(index=False, float_format=lambda v: f"{v:.2f}"))
