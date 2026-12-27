import sys, json
ARGS = sys.argv[1:]
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in ("res_batch1.json", "res_batch2.json", "res_batch4.json", "res_batch7.json", "res_batch8.json")]
sys.path.insert(0, SPD + "tools")
import schedlib as S, mc
from common import *
by = {x["id"]: x for x in S.SOLVES if "weeks" in x}
ids = {"A WC now (published)": "avg|WC17-BB19", "P WC now, heuristics removed": "control|WC17-BB19|PURE", "A2 WC now (control-built)": "control|WC17-BB19", "A3 WC now, keep Hill": "avg|WC17-BB19|keepHill",
       "R WC now, risk-adjusted objective": "control|WC17-BB19|riskadj", "B 2T Fernandes, WC GW18": "avg|WC18-BB19|N2", "E 1T, WC GW18": "d4|WC18-BB19|N1", "F roll, WC GW18": "d4|WC18-BB19|N0",
       "D BB now + 2T, WC GW18": "control|WC18-BB17|N2", "Dp BB now + 2T (heuristics removed)": "control|WC18-BB17|PUREN2"}
if __name__ == "__main__":
    strats = {n: by[i]["weeks"] for n, i in ids.items() if i in by}; print("strategies:", list(strats))
    ts = list(range(17, 27)); ns = 4000
    for mode, ab in (("native", 1.0), ("native", 2.0)):
        out = mc.simulate(strats, ts, model_mode=mode, absence=ab, ns=ns, seed=2026 + int(ab))
        mc.report(out, ts, "A WC now (published)", {"GW17-21": (17, 21), "GW17-26": (17, 26)}, f"random native model per simulation; absence x{ab:.0f}; 4000 paired simulations")
