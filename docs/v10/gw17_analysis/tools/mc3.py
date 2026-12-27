import sys
ARGS = sys.argv[1:]
import final_squads as FS
import mc
from common import *
def weeks(ids, ts=range(17, 27)):
    ids = list(ids); out = []
    for t in ts:
        _, xi, bench, p = xi_of(ids, "control", t)
        out.append(dict(gw=t, chip="BB" if t == 19 else None, hits=0, free_transfers=2, xi_ids=list(xi), bench_ids=list(bench), captain=0, vice=0))
    return out
if __name__ == "__main__":
    pick = ["S1 recommended (published)", "S9 control-built (fallback)", "S3 keep Hill", "S8 seven-transfer Wildcard", "S11 optimised to GW26 (control, horizon 10)", "S7 exclude Fernandes"]
    strats = {n.split(" ")[0] + " " + " ".join(n.split(" ")[1:3]): weeks(FS.SQ[n]["ids"]) for n in pick if n in FS.SQ}
    ts = list(range(17, 27)); ref = "S1 recommended (published)"
    for mode, ab in (("native", 1.0), ("native", 2.0), ("control", 1.0)):
        out = mc.simulate(strats, ts, model_mode=mode, absence=ab, ns=4000, seed=3000 + int(ab * 10))
        mc.report(out, ts, ref, {"GW17-21": (17, 21), "GW17-26": (17, 26)}, f"STATIC squads, BB19; truth = {'random native model' if mode == 'native' else 'control'}; absences x{ab:.0f}; 4000 paired simulations (uncalibrated)")
