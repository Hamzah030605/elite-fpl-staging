import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    from common import pid
    DC, G, SI = pid("De Cuyper"), pid("Groß"), pid("Silva")
    jobs = []
    for eng in ("control", "avg"):
        for tag, bn in (("noDeCuyper", [DC]), ("noGross", [G]), ("noSilva", [SI]), ("noTrio", [DC, G, SI])):
            jobs.append({"id": f"{eng}|WC17-BB19|sus_{tag}", "engine": eng, "forced": {"wc": 17, "bb": 19}, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "banned": bn, "tags": {"k": "sus"}})
    run_jobs(jobs, str(SP / "res_batch12.json"), workers=3)
