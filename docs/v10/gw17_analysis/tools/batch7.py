"""Heuristics removed: every unvalidated objective term switched off (FT value, bank value, bench weights, vice-captain weight, FT-use penalty, no-transfer-in-last-weeks rule)."""
import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
OFF = {"ft_value": 0, "ft_value_list": {}, "itb_value": 0, "bench_weights": {"0": 0, "1": 0, "2": 0, "3": 0}, "vcap_weight": 0, "ft_use_penalty": 0, "no_transfer_last_gws": 0}
if __name__ == "__main__":
    jobs = []
    for eng in ("control", "d4", "avg"):
        for f in SCHED:
            jobs.append({"id": f"{eng}|{sid(f)}|PURE", "engine": eng, "forced": f, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "opts": OFF, "tags": {"kind": "pure"}})
    for eng in ("control", "avg"):
        for f in ({"wc": 18, "bb": 19}, {"wc": 18, "bb": 17}):
            for n in (0, 1, 2):
                jobs.append({"id": f"{eng}|{sid(f)}|PUREN{n}", "engine": eng, "forced": f, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "num_transfers": n, "opts": OFF, "tags": {"kind": "pure"}})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch7.json"))
