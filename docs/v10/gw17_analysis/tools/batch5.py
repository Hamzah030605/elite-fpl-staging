import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    jobs = []
    for eng in ("control", "struct", "ridge"):
        for f in SCHED:
            jobs.append({"id": f"{eng}|{sid(f)}|H8", "engine": eng, "forced": f, "horizon": 8, "secs": 300, "gap": 0.002, "tier": "full", "tags": {"kind": "h8"}})
    for eng in ("control",):
        for f in ({"wc": 18, "bb": 19}, {"wc": 18, "bb": 17}):
            for n in (0, 1, 2):
                jobs.append({"id": f"{eng}|{sid(f)}|H8N{n}", "engine": eng, "forced": f, "horizon": 8, "secs": 300, "gap": 0.002, "tier": "full", "num_transfers": n, "tags": {"kind": "h8"}})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch5.json"))
