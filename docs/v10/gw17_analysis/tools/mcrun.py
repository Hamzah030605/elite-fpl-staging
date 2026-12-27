import sys
ARGS = sys.argv[1:]
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import strat as ST, mc
from common import *
T = ST.table()
ids = {"A WC now (published)": "avg|WC17-BB19", "A2 WC now (control-built)": "control|WC17-BB19", "B 2T Fernandes, WC GW18, BB GW19": "avg|WC18-BB19|N2", "B2 same, booked": "control|WC18-BB19|CH2",
       "C BB now + Diop>Jacquet, WC GW18": "control|WC18-BB17|N1", "D BB now + 2T (Silva,Barry), WC GW18": "control|WC18-BB17|N2", "D2 BB now + Fernandes 2T, WC GW18": "control|WC18-BB17|CH2",
       "E 1T, WC GW18, BB GW19": "d4|WC18-BB19|N1", "F roll, WC GW18, BB GW19": "d4|WC18-BB19|N0", "H WC GW17, BB GW18": "control|WC17-BB18"}
strats = {n: T[T.id == i].iloc[0].plan for n, i in ids.items() if len(T[T.id == i])}
ts = list(range(17, 27)); ref = "A WC now (published)"
ns = int(ARGS[0]) if ARGS else 3000
print("UNCALIBRATED paired simulation: gamma points from forecast xP and expected minutes, shared team-week shocks (sd 0.30), absences from xmins; XI/captain/bench by control xP; squads held after the plan ends (GW22-26: control/struct/ridge truth).")
for mode in ("control", "native"):
    for ab in (1.0, 2.0):
        out = mc.simulate(strats, ts, model_mode=mode, absence=ab, ns=ns, seed=170 + int(ab))
        mc.report(out, ts, ref, {"GW17-19": (17, 19), "GW17-21": (17, 21), "GW17-26": (17, 26)}, f"truth model: {'control' if mode == 'control' else 'random native model per simulation'}; absence rate x{ab:.0f}")
