import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    from common import pid, rec
    P = {n: pid(n) for n in ["Gabriel", "Hill", "Wirtz", "B.Fernandes"]}
    base = {"forced": {"wc": 17, "bb": 19}, "tier": "full"}
    moves = [{"transfer_out": t["out_id"], "transfer_in": t["in_id"]} for t in rec["action"]["transfers"]]
    H10 = {"horizon": 10, "secs": 450, "gap": 0.0006, "engine": "control"}
    jobs = []
    for tag, extra in (("base", {}), ("A_booked", {"booked": moves, "only_booked_transfers": True, "num_transfers": 9}), ("keepGabriel", {"locked": [P["Gabriel"]]}), ("keepHill", {"locked": [P["Hill"]]}),
                       ("keepBoth_banWirtz", {"locked": [P["Gabriel"], P["Hill"]], "banned": [P["Wirtz"]]}), ("noFernandes", {"banned": [P["B.Fernandes"]]}), ("WCn7", {"num_transfers": 7})):
        jobs.append({"id": f"control|WC17-BB19|T10{tag}", "tags": {"k": "h10t"}, **base, **H10, **extra})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch10.json"), workers=3)
