"""E: net Bench Boost value by gameweek for a fixed squad: all-15 expected points minus the same squad's normal XI+automatic-substitution expected points (calibrated no-play model)."""
import sys, json
ARGS = sys.argv[1:]
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import autoplan as AP
from common import *
tf = rec["action"]["transfers"]
mk = lambda outs, ins: [i for i in squad if i not in [pid(o) for o in outs]] + [pid(i) for i in ins]
SQ = {"current squad": list(squad), "published Wildcard squad": [i for i in squad if i not in {t["out_id"] for t in tf}] + [t["in_id"] for t in tf],
      "current + Diop>Jacquet": mk(["Diop"], ["Jacquet"]), "current + Diop,Evanilson>Silva,Barry": mk(["Diop", "Evanilson"], ["Silva", "Barry"]),
      "current + Gibbs-White>Fernandes, Evanilson>Kusi-Asare": mk(["Gibbs-White", "Evanilson"], ["B.Fernandes", "Kusi-Asare"])}
if __name__ == "__main__":
    jobs = [(tuple(sorted(ids)), chip, e, s, t) for ids in SQ.values() for t in range(17, 22) for chip in (None, "bb") for e in ("control", "d4") for s in (1.0, 0.5)]
    _, cache = AP.run(jobs, workers=3)
    print("NET BENCH BOOST VALUE (all-15 minus normal XI+substitutions), by gameweek; mean of control and D4 at the archive no-play rate / at half the rate; gross = bench players' own expected points")
    print(f"{'squad':56s}" + "".join(f"{'GW%d' % t:>14s}" for t in range(17, 22)))
    for n, ids in SQ.items():
        row = []
        for t in range(17, 22):
            vals = {}
            for e in ("control", "d4"):
                for s in (1.0, 0.5):
                    a = cache[AP.key((tuple(sorted(ids)), "bb", e, s, t))]["autosub_xp"]; b = cache[AP.key((tuple(sorted(ids)), None, e, s, t))]["autosub_xp"]; vals[(e, s)] = a - b
            r1 = np.mean([vals[("control", 1.0)], vals[("d4", 1.0)]]); r5 = np.mean([vals[("control", 0.5)], vals[("d4", 0.5)]])
            row.append(f"{r1:5.1f}/{r5:4.1f}")
        print(f"{n:56s}" + "".join(f"{x:>14s}" for x in row))
    print("\ngross bench expected points (xP of the four bench players at the week, control):")
    for n, ids in SQ.items():
        row = []
        for t in range(17, 22):
            b = AP.json  # placeholder to keep imports used
            _, xi, bench, p = xi_of(ids, "control", t); row.append(f"{sum(p[i] for i in bench):5.1f}")
        print(f"{n:56s}" + "".join(f"{x:>14s}" for x in row))
