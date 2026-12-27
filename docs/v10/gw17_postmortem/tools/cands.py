"""Unified list of every pre-deadline candidate action for GW17 (engine plans, archived ledger candidates, my explicit squads, exhaustive 1/2-transfer leaders)."""
import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import glob, pickle, pandas as pd, numpy as np
LEDGER = "/Users/malikyousufadem/elite-fpl-ledger"
orig = list(squad)
def plan_actions():
    out = {}
    files = sorted(glob.glob(SC + "/gw17b/res_batch*.json")) + sorted(glob.glob(LEDGER + "/engine/GW17/20261226T054706Z-3465/solves.json"))  # 25 Dec run excluded: non-converged battery-limited solves (gap up to 164 pts, labelled time_limited)
    for f in files:
        d = json.load(open(f)); L = list(d.values()) if isinstance(d, dict) else d
        for x in L:
            if "weeks" not in x or not x["weeks"]: continue
            if (x.get("bound_gap_points") or 0) > 2.0 or x.get("optimality") == "time_limited": continue
            w = x["weeks"][0]
            if w["gw"] != G: continue
            ins, outs = list(w.get("in", [])), list(w.get("out", []))
            sq = [i for i in orig if i not in outs] + ins
            if len(set(sq)) != 15: continue
            xi = list(w["xi_ids"]); bench = list(w["bench_ids"])
            chip = (w.get("chip") or "").upper() or None
            key = (chip, tuple(sorted(sq)), w["captain"], tuple(sorted(xi)), tuple(bench), w["hits"])
            if key not in out:
                out[key] = dict(src=f.split("/")[-1] if "ledger" in f or "res_batch" in f else f, ids=[x["id"]], chip=chip, ins=ins, outs=outs, sq=sq, xi=xi, bench=bench, cap=w["captain"], vice=w["vice"], hits=w["hits"], xp_plan=w["xp_lineup"], ft=w["free_transfers"], bank=w["itb_after"])
            else: out[key]["ids"].append(x["id"])
    return list(out.values())
if __name__ == "__main__":
    A = plan_actions(); print("distinct first-week plan actions:", len(A))
    import collections
    print(collections.Counter(a["chip"] for a in A))
    pickle.dump(A, open(PM + "/out/plan_actions.pkl", "wb"))
    for a in A[:3]: print({k: (v if k not in ("sq", "xi") else len(v)) for k, v in a.items()})
