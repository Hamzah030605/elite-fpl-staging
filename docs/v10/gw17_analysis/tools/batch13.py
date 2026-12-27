"""Re-optimise the WHOLE Wildcard at Fernandes forecast cuts 0/3/5/10% (horizon 5 and horizon 10), plus control- and units4-built retain-Gabriel / retain-Hill / seven-transfer variants."""
import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    from common import pid
    F, G, H = pid("B.Fernandes"), pid("Gabriel"), pid("Hill")
    base = {"forced": {"wc": 17, "bb": 19}, "tier": "full"}
    jobs = []
    for c in (0.0, 0.03, 0.05, 0.10):
        pert = {F: {t: 1 - c for t in range(17, 27)}} if c else None
        for eng, h, secs, gap in (("control", 5, 240, 0.001), ("avg", 5, 240, 0.001), ("control", 10, 420, 0.0008)):
            j = {"id": f"{eng}|WC17-BB19|FC{int(c * 100)}H{h}", "engine": eng, "horizon": h, "secs": secs, "gap": gap, "tags": {"k": "fc"}, **base}
            if pert: j["perturb"] = pert
            jobs.append(j)
    for tag, extra in (("keepGabriel", {"locked": [G]}), ("keepHill", {"locked": [H]}), ("WCn7", {"num_transfers": 7})):
        for h, secs, gap in ((5, 240, 0.001), (10, 420, 0.0008)):
            jobs.append({"id": f"control|WC17-BB19|R{tag}H{h}", "engine": "control", "horizon": h, "secs": secs, "gap": gap, "tags": {"k": "var"}, **base, **extra})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch13.json"), workers=3)
