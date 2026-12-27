"""Suspension scenario tree for De Cuyper, Groß, Silva. Each player is (a) banned in GW18 (card in GW17), (b) banned in GW19 (first card in GW18) or (c) neither. The first-week Wildcard is booked (S9: 8 moves, S1: 9 moves); chips WC17 + BB18 or BB19; the solver then optimises GW18-21 transfers knowing the bans (the bans are known at each deadline)."""
import sys, itertools; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    from common import pid, rec
    DC, G, SI = pid("De Cuyper"), pid("Groß"), pid("Silva")
    mv = lambda o, i: {"transfer_out": pid(o), "transfer_in": pid(i)}
    S9 = [mv("Verbruggen", "Trafford"), mv("Hill", "Muharemović"), mv("Gabriel", "Silva"), mv("Diop", "Hume"), mv("Thomas", "O'Nien"), mv("Tavernier", "Groß"), mv("Gibbs-White", "B.Fernandes"), mv("Evanilson", "N.Jackson")]
    S1 = [{"transfer_out": t["out_id"], "transfer_in": t["in_id"]} for t in rec["action"]["transfers"]]
    jobs = []
    for sq, bk in (("S9", S9), ("S1", S1)):
        for st in itertools.product("abc", repeat=3):   # a = banned GW18, b = banned GW19, c = neither
            pert = {}
            for p, s in zip((DC, G, SI), st):
                if s == "a": pert[p] = {18: 0.0}
                if s == "b": pert[p] = {19: 0.0}
            tag = "".join(st)
            for b in (18, 19):
                j = {"id": f"control|{sq}|BB{b}|{tag}", "engine": "control", "forced": {"wc": 17, "bb": b}, "horizon": 5, "secs": 120, "gap": 0.002, "tier": "full", "booked": bk, "only_booked_transfers": True, "num_transfers": len(bk), "tags": {"k": "tree"}}
                if pert: j["perturb"] = pert
                jobs.append(j)
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch14.json"), workers=3)
