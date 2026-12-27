import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    from common import pid, rec
    P = {n: pid(n) for n in ["Gabriel", "Hill", "Wirtz", "B.Fernandes"]}
    base = {"forced": {"wc": 17, "bb": 19}, "tier": "full"}
    jobs = []
    for eng in ("control", "d4", "avg"):
        for tag, lk, bn in (("lockGH", [P["Gabriel"], P["Hill"]], []), ("lockGH_banWirtz", [P["Gabriel"], P["Hill"]], [P["Wirtz"]]), ("lockGHW", [P["Gabriel"], P["Hill"], P["Wirtz"]], [])):
            jobs.append({"id": f"{eng}|WC17-BB19|{tag}", "engine": eng, "horizon": 5, "secs": 240, "gap": 0.001, "locked": lk, "banned": bn, "tags": {"k": "v"}, **base})
    for eng in ("control", "avg"):
        jobs.append({"id": f"{eng}|WC17-BB19|PROOF", "engine": eng, "horizon": 5, "secs": 500, "gap": 0.0001, "tags": {"k": "proof"}, **base})
    moves = [{"transfer_out": t["out_id"], "transfer_in": t["in_id"]} for t in rec["action"]["transfers"]]
    H10 = {"horizon": 10, "secs": 420, "gap": 0.003, "engine": "control"}
    for tag, extra in (("base", {}), ("keepGabriel", {"locked": [P["Gabriel"]]}), ("keepHill", {"locked": [P["Hill"]]}), ("keepBoth_banWirtz", {"locked": [P["Gabriel"], P["Hill"]], "banned": [P["Wirtz"]]}),
                       ("noFernandes", {"banned": [P["B.Fernandes"]]}), ("WCn7", {"num_transfers": 7}), ("A_booked", {"booked": moves, "only_booked_transfers": True, "num_transfers": 9})):
        jobs.append({"id": f"control|WC17-BB19|H10{tag}", "tags": {"k": "h10"}, **base, **H10, **extra})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch9.json"), workers=3)
