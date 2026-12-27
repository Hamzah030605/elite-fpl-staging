"""G: model correlations, groups, leave-one-model-out, stale-D4 exclusion, pairwise model agreement between the leading strategies."""
import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import strat as ST
from common import *
S = ST.S
T = ST.table(); T = T[T.eng.isin(ST.GEN + ("struct", "ridge"))]
M6 = models_for(17, 21)
print("=" * 130, "\nG1. MODEL CORRELATIONS (per-player GW17-21 expected points, players with control xmins>45 in GW17; Pearson, then correlation of the DIFFERENCE from control)")
pl = [i for i in el if xm.get((i, 17), 0) > 45 and (i, 17) in X["control"]]
V = {m: np.array([sum(xv(m, i, t) for t in R(17, 21)) for i in pl]) for m in M6}
C = pd.DataFrame({a: {b: np.corrcoef(V[a], V[b])[0, 1] for b in M6} for a in M6})
print(C.round(3).to_string())
D = {m: V[m] - V["control"] for m in M6 if m != "control"}
Cd = pd.DataFrame({a: {b: np.corrcoef(D[a], D[b])[0, 1] for b in D} for a in D})
print("\ncorrelation of each model's departure from control (shared departures = shared information):"); print(Cd.round(2).to_string())
print("\nsd of departure from control (points over 5 weeks, per player):", {m: round(float(D[m].std()), 2) for m in D}, "| d6 differs from control in GW17 only (odds); d4 equals control after GW21")
# crude grouping: average-linkage clusters at correlation of departures
import itertools
groups = []
for m in M6:
    if m == "control": continue
    placed = False
    for g in groups:
        if all(Cd.loc[m, x] > 0.5 for x in g): g.append(m); placed = True; break
    if not placed: groups.append([m])
print("groups of models whose departures from control correlate > 0.5 (one piece of independent information each):", [["control"]] + groups)

print("\n" + "=" * 130, "\nG2. PAIRWISE MODEL AGREEMENT BETWEEN LEADING STRATEGIES (6 natively complete models, GW17-21, pure net points incl. chips and hits)")
LEAD = {"A WC now (published)": "avg|WC17-BB19", "A2 WC now (control)": "control|WC17-BB19", "B 2T Fernandes, WC18": "avg|WC18-BB19|N2", "C BB now + Diop>Jacquet": "control|WC18-BB17|N1",
        "D BB now + 2T (Silva,Barry)": "control|WC18-BB17|N2", "E 1T": "d4|WC18-BB19|N1", "F roll": "d4|WC18-BB19|N0", "G WC19 roll": "control|WC19-BB18|N0", "H WC17+BB18": "control|WC17-BB18", "I 3T (-4)": "d4|WC18-BB19|N3"}
if "control|WC18-BB19|CH2" in set(T.id): LEAD["B2 Fernandes+Kusi-Asare (booked)"] = "control|WC18-BB19|CH2"
if "control|WC18-BB17|CH2" in set(T.id): LEAD["D2 BB now + Fernandes 2T"] = "control|WC18-BB17|CH2"
R_ = {}
for n, i in LEAD.items():
    r = T[T.id == i]
    if len(r): R_[n] = r.iloc[0]
vals = {n: {m: S.pure(r.plan, [m], list(R(17, 21)))["net"] for m in M6} for n, r in R_.items()}
names = list(R_)
print(f"{'strategy':36s}" + "".join(f"{m:>9s}" for m in M6) + f"{'mean':>9s}{'min':>8s}")
for n in sorted(names, key=lambda n: -np.mean(list(vals[n].values()))):
    print(f"{n:36s}" + "".join(f"{vals[n][m]:9.2f}" for m in M6) + f"{np.mean(list(vals[n].values())):9.2f}{min(vals[n].values()):8.2f}")
print("\nrow beats column in how many of the 6 models (mean difference in brackets):")
print(f"{'':36s}" + "".join(f"{n[:6]:>13s}" for n in names))
for a in names:
    print(f"{a:36s}" + "".join("            -" if a == b else f"{sum(vals[a][m] > vals[b][m] for m in M6):>6d}/6({np.mean([vals[a][m] - vals[b][m] for m in M6]):+.1f})" for b in names))

print("\n" + "=" * 130, "\nG3. LEAVE-ONE-MODEL-OUT and EXCLUDING THE STALE D4 (leader and ranking of the top strategies)")
def rank(ms):
    sc = {n: np.mean([vals[n][m] for m in ms]) for n in names}; return sorted(sc.items(), key=lambda kv: -kv[1])
for lab, ms in [("all 6", M6)] + [(f"without {m}", [x for x in M6 if x != m]) for m in M6] + [("without d4 and d5 (both stale: trained through GW12)", [x for x in M6 if x not in ("d4", "d5")]), ("control+struct+ridge only (independent core)", ["control", "struct", "ridge"]), ("a1+d5+d4 only (challengers)", ["a1", "d5", "d4"])]:
    r = rank(ms); print(f"  {lab:50s}: " + " > ".join(f"{n.split(' ')[0]} {v:.1f}" for n, v in r[:5]))
print("\nG4. HORIZON ROBUSTNESS (GW17-19 and GW17-26 by native models)")
for hn, a, b in S.HZ[2:]:
    ms = models_for(a, b); sc = {n: np.mean([S.pure(R_[n].plan, [m], list(R(a, b)))["net"] for m in ms]) for n in names}
    print(f"  {hn} ({len(ms)} models: {ms}): " + " > ".join(f"{n.split(' ')[0]} {v:.1f}" for n, v in sorted(sc.items(), key=lambda kv: -kv[1])[:6]))
