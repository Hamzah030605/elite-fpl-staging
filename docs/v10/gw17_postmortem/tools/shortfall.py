import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pickle
acts = pickle.load(open(PM + "/out/plan_actions.pkl", "rb"))
for a in acts:
    if a["chip"] == "BB": continue
    sq = a["sq"]; xi = a["xi"][:11]; pv = sum(xp_c(i) for i in xi) + max(xp_c(i) for i in xi); hb = hindsight_best(sq, val=lambda i: xp_c(i)); gap = hb[0] - pv
    if gap > 0.05:
        miss = [nm(i) for i in hb[1] if i not in xi]; extra = [nm(i) for i in xi if i not in hb[1]]
        print(f"{a['ids'][0][:44]:44s} chip {a['chip']} xp_plan {a['xp_plan']:.2f} recomputed {pv:.2f} best {hb[0]:.2f} gap {gap:.2f} | plan starts {extra} instead of {miss} | xi in squad? {all(i in sq for i in xi)} | cap {nm(a['cap'])} ft {a['ft']} hits {a['hits']}")
