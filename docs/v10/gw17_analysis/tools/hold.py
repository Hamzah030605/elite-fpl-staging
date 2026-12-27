import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from common import *
M6, M3 = models_for(17, 21), models_for(17, 27)
tf = rec["action"]["transfers"]
wc = [i for i in squad if i not in {t["out_id"] for t in tf}] + [t["in_id"] for t in tf]
def mk(outs, ins): return [i for i in squad if i not in [pid(o) for o in outs]] + [pid(i) for i in ins]
S = {"current squad (hold)": squad, "published Wildcard squad": wc,
     "challenger: Gibbs-White>Fernandes, Evanilson>Kusi-Asare": mk(["Gibbs-White", "Evanilson"], ["B.Fernandes", "Kusi-Asare"]),
     "best 2T without Fernandes: Evanilson>N.Jackson, Kinsky>Trafford": mk(["Evanilson", "Kinsky"], ["N.Jackson", "Trafford"]),
     "BB-now plan: Diop>Jacquet": mk(["Diop"], ["Jacquet"])}
print(f"{'squad (held, XI/captain re-chosen weekly, no chips)':66s}{'GW17':>7s}{'17-19':>8s}{'17-21':>8s}{'17-26':>8s}  models>=current (17-21)")
base = {m: held(squad, m, list(R(17, 21))) for m in M6}
for n, sq in S.items():
    r = {m: held(sq, m, list(R(17, 21))) for m in M6}
    print(f"{n:66s}{np.mean([held(sq, m, [17]) for m in models_for(17,17)]):7.2f}{np.mean([held(sq, m, list(R(17, 19))) for m in M6]):8.2f}{np.mean(list(r.values())):8.2f}{np.mean([held(sq, m, list(R(17, 26))) for m in M3]):8.2f}  {sum(r[m] >= base[m] for m in M6)}/{len(M6)}")
