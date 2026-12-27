import sys, json
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0], SPD + "res_batch1.json"]
sys.path.insert(0, SPD + "tools")
import schedlib as S
from common import *
res = [x for x in json.load(open(SPD + "res_batch6.json")) if "weeks" in x]
base = [x for x in S.SOLVES if x["id"] in ("avg|WC17-BB19", "control|WC17-BB19", "d4|WC17-BB19")]
M6 = models_for(17, 21)
pubsq = set(next(x for x in base if x["id"] == "avg|WC17-BB19")["weeks"][0]["in"])
tf = rec["action"]["transfers"]; plan_in = [t["in_id"] for t in tf]; plan_out = [t["out_id"] for t in tf]
print("I1. IS THE PUBLISHED WILDCARD STILL LEGAL UNDER PRICE SHOCKS? (arithmetic with FPL's selling-price rule; slack today £0.2m)")
cases = {"Fernandes +0.1": {"B.Fernandes": 1}, "Fernandes +0.2": {"B.Fernandes": 2}, "Muharemović +0.1": {"Muharemović": 1}, "Fernandes+Muharemović +0.1": {"B.Fernandes": 1, "Muharemović": 1},
         "four at risk (Fernandes, Hume, Trafford, Tzolakis) +0.1": {"B.Fernandes": 1, "Hume": 1, "Trafford": 1, "Tzolakis": 1}, "four sells fall 0.1 (Diop, Gibbs-White, Evanilson, Tavernier)": {"Diop": -1, "Gibbs-White": -1, "Evanilson": -1, "Tavernier": -1},
         "worst: five buys +0.1 and four sells -0.1": {"B.Fernandes": 1, "Hume": 1, "Trafford": 1, "Tzolakis": 1, "Muharemović": 1, "Diop": -1, "Gibbs-White": -1, "Evanilson": -1, "Tavernier": -1}}
def sellp(i, d):
    now = el[i]["now_cost"] + d.get(i, 0); st = buy.get(i, el[i]["now_cost"] - el[i]["cost_change_start"]); return now if now <= st else st + (now - st) // 2
for lab, spec in cases.items():
    d = {pid(n): v for n, v in spec.items()}
    funds = BANK + sum(sellp(o, d) for o in plan_out); cost = sum(el[i]["now_cost"] + d.get(i, 0) for i in plan_in)
    print(f"   {lab:70s}: bank after £{(funds - cost) / 10:+.1f}m -> {'LEGAL' if funds >= cost else 'ILLEGAL: re-plan needed'}")
print("\nI2. RE-OPTIMISED WILDCARD UNDER EACH SHOCK (control engine; same solver; WC17-BB19). Squad changes vs the published squad, and pure points GW17-21 (6 models) of the re-optimised plan evaluated at normal forecasts")
print(f"{'scenario':20s}{'engine':>8s}{'objective':>10s}{'pure 17-21':>11s}{'bank':>6s}  differences from the published first-week plan (players in)")
pub_in = {el[i]["web_name"] for i in plan_in}
for sc in ["fernandes+1", "fernandes+2", "muharemovic+1", "fern+muh+1", "four_at_risk+1", "own_fall4", "worst", "bank-0.2", "bank+0.2", "bank+0.5", "bank+1.0"]:
    for eng in ("control", "d4", "avg"):
        r = [x for x in res if x["id"] == f"{eng}|WC17-BB19|{sc}"]
        if not r: continue
        x = max(r, key=lambda z: z["objective"]); w0 = x["weeks"][0]; ins = set(w0["in_names"])
        diff = f"+{sorted(ins - pub_in)} -{sorted(pub_in - ins)}" if ins != pub_in else "identical to published"
        print(f"{sc:20s}{eng:>8s}{x['objective']:10.2f}{S.pure(x['weeks'], M6, list(R(17, 21)))['net']:11.2f}{w0['itb_after']:6.1f}  {diff}")
print("\nI3. VALUE OF MONEY: best Wildcard (control) objective and pure points as the budget changes")
b0 = [x for x in S.SOLVES if x["id"] == "control|WC17-BB19"][0]; p0 = S.pure(b0["weeks"], M6, list(R(17, 21)))["net"]
print(f"   base (bank after £{b0['weeks'][0]['itb_after']:.1f}m): objective {b0['objective']:.2f}, pure {p0:.2f}")
for sc, dm in (("bank-0.2", -0.2), ("bank+0.2", 0.2), ("bank+0.5", 0.5), ("bank+1.0", 1.0)):
    r = [x for x in res if x["id"] == f"control|WC17-BB19|{sc}"]
    if r:
        x = max(r, key=lambda z: z["objective"]); p = S.pure(x["weeks"], M6, list(R(17, 21)))["net"]
        print(f"   budget {dm:+.1f}m: objective {x['objective'] - b0['objective']:+.2f} (solver terms incl. bank value 0.08/£m), pure 6-model {p - p0:+.2f}  -> {1.0 * (p - p0) / dm / 10:+.2f} pure points per £0.1m")
print("\nI4. BEST FALLBACKS if the published squad breaks (re-optimised first-week transfers):")
for sc in ("four_at_risk+1", "own_fall4", "worst"):
    for eng in ("avg",):
        r = [x for x in res if x["id"] == f"{eng}|WC17-BB19|{sc}"]
        if r:
            x = max(r, key=lambda z: z["objective"]); w0 = x["weeks"][0]
            print(f"   {sc}: in {w0['in_names']} out {w0['out_names']} bank £{w0['itb_after']:.1f}m")
