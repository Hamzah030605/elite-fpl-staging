import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    jobs = []
    for eng in ("control", "d4", "avg", "cons3", "struct", "ridge"):
        for f in SCHED:
            jobs.append({"id": f"{eng}|{sid(f)}", "engine": eng, "forced": f, "horizon": 5, "secs": 240, "gap": 0.0005, "tier": "full", "tags": {"kind": "schedule"}})
    run_jobs(jobs, str(SP / "res_batch1.json"))
