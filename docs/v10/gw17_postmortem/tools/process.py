import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np, glob
from scipy import stats as ss
LED = "/Users/malikyousufadem/elite-fpl-ledger"; orig = list(squad)
mk = lambda ins, outs: [i for i in orig if i not in [pid(n) for n in outs]] + [pid(n) for n in ins]
S9 = mk(["Trafford","Muharemović","Silva","Hume","O'Nien","Groß","B.Fernandes","N.Jackson"], ["Verbruggen","Hill","Gabriel","Diop","Thomas","Tavernier","Gibbs-White","Evanilson"])
S1 = mk(["Trafford","Tzolakis","Silva","Muharemović","Jacquet","Hume","B.Fernandes","Groß","Delap"], ["Verbruggen","Kinsky","Gabriel","Hill","Thomas","Diop","Gibbs-White","Tavernier","Evanilson"])
# 1. pre-deadline expected value of the Wildcard over the unchanged squad (static hold, XI/captain re-chosen weekly, no BB), by model and window
def held(sq, mdl, a, b): return sum(xi_of(sq, mdl, t)[0] for t in range(a, b + 1))
print("PRE-DEADLINE expected value of S9 minus unchanged squad (static hold, pure XI points):")
for mdl in ("control", "struct", "ridge", "d4", "a1", "d5"):
    print(f"  {mdl:8s} GW17: {held(S9,mdl,17,17)-held(orig,mdl,17,17):+.2f}  GW17-19: {held(S9,mdl,17,19)-held(orig,mdl,17,19):+.2f}  GW17-21: {held(S9,mdl,17,21)-held(orig,mdl,17,21):+.2f}" + (f"  GW17-26: {held(S9,mdl,17,26)-held(orig,mdl,17,26):+.2f}" if mdl in ("control","struct","ridge") else ""))
# 2. S1 vs S9: same XI? bench points
f = lambda sq: (set(pre_xi(sq)[0]), [nm(i) for i in order_bench(sq, pre_xi(sq)[0])])
x1, b1 = f(S1); x9, b9 = f(S9); print("\nS1 XI == S9 XI:", x1 == x9, "| S1 bench", b1, [raw_pts(pid(n)) for n in b1], "sum", sum(raw_pts(pid(n)) for n in b1), "| S9 bench", b9, [raw_pts(pid(n)) for n in b9], "sum", sum(raw_pts(pid(n)) for n in b9))
# 3. were all six overnight engine runs identical?
runs = sorted(glob.glob(SC + "/gw17*/ledger/engine/GW17/*")) + sorted(glob.glob(LED + "/engine/GW17/*"))
print("\nengine runs:", len(runs))
for r in runs:
    d = json.load(open(r + "/recommendation.json")); a = d["action"]
    print(f"  {r.split('/')[-1][:22]:22s} gen {d['generated_at'][:16]} status {d['status']:10s} chip {a.get('chip')} n_tr {len(a['transfers'])} ins {sorted(t['in'] for t in a['transfers'])} conf {d.get('confidence')} close_call {d.get('close_call')}")
# 4. engine's own 09:31 confidence/close_call/counterargument
d = json.load(open(str(RUN) + "/recommendation.json")); print("\n09:31 run: confidence", d.get("confidence"), "| close_call", json.dumps(d.get("close_call"), default=str)[:300]); print("  checks:", [(c["check"], c["status"]) for c in d.get("checks", [])])
# 5. selection check among candidates: does the highest pre-deadline expected value realise a higher outcome? (WC family)
P = pd.read_csv(PM + "/out/gw17_candidates_scored.csv"); P = P[P.proto == "control-XI"].drop_duplicates(["ins", "outs", "chip", "hits"])
for chip in ("wc", "-", "bb"):
    q = P[P.chip == chip]; print(f"family {chip:3s}: n={len(q)}  spearman(xp_pre, projected realised) = {ss.spearmanr(q.xp_pre, q.proj).correlation:+.3f}; top-10% by xp_pre: mean xp {q.nlargest(max(1,len(q)//10),'xp_pre').xp_pre.mean():.1f}, mean realised {q.nlargest(max(1,len(q)//10),'xp_pre').proj.mean():.1f}; family mean realised {q.proj.mean():.1f}")
