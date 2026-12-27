"""Ad-hoc solves through the engine's own Solver on a rebuilt bundle. Read-only on the live ledger; cache shared with the run."""
import json, sys, time
from pathlib import Path
SP = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b")
def run_jobs(jobs, out_json, base=SP / "rebuild", cache=SP / "engine" / "cache" / "solves", workers=6):
    from elitefpl.engine.solver import Solver
    s = Solver(base / "forecasts" / "bundle.pkl", base / "forecasts", cache, workers)
    t0 = time.time()
    def cb(r, i, n):
        tag = "cached" if r.get("cached") else f"{r.get('solve_seconds', 0):.0f}s"
        print(f"[{time.time() - t0:6.0f}s] {i}/{n} {r['id']}: " + (f"obj {r['objective']:.2f} gap {r.get('bound_gap_points', 0) or 0:.3f} {tag}" if "objective" in r else r.get("error", "?")), flush=True)
    try:
        res = s.run(jobs, deadline=None, on_result=cb)
    finally:
        s.close()
    json.dump(res, open(out_json, "w"))
    print("saved", out_json, len(res), "results; stats", s.stats, flush=True)
    return res
SCHED = [{"wc": 17, "bb": 18}, {"wc": 17, "bb": 19}, {"wc": 18, "bb": 17}, {"wc": 18, "bb": 19}, {"wc": 19, "bb": 17}, {"wc": 19, "bb": 18}, {"bb": 17}, {"bb": 18}, {"bb": 19}]
sid = lambda f: "-".join(f"{c.upper()}{f[c]}" for c in ("wc", "fh", "tc", "bb") if c in f) or "nochips"
