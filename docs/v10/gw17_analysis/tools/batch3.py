import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    F = 426
    SCEN = {"P90": {g: 0.9 for g in range(17, 22)}, "P80": {g: 0.8 for g in range(17, 22)}, "P70": {g: 0.7 for g in range(17, 22)}, "MISS17": {17: 0.0}, "MISS19": {19: 0.0}}
    jobs = []
    for sc, mult in SCEN.items():
        for eng in ("control", "d4", "avg"):
            base = {"engine": eng, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "perturb": {F: mult}}
            jobs.append({**base, "id": f"{eng}|WC17-BB19|{sc}|WC", "forced": {"wc": 17, "bb": 19}, "tags": {"kind": "pert", "scen": sc}})
            for f, nm_ in (({"wc": 18, "bb": 19}, "wait"), ({"wc": 18, "bb": 17}, "bbnow")):
                for n in (0, 1, 2):
                    jobs.append({**base, "id": f"{eng}|{sid(f)}|{sc}|{nm_}N{n}", "forced": f, "num_transfers": n, "tags": {"kind": "pert", "scen": sc}})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch3.json"))
