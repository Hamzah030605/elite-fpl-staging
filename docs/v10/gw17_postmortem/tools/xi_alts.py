import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np, itertools
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 120)
SD = pd.read_parquet(PM + "/out/struct_detail_gw17.parquet").set_index("player_id").xp_var
names = ["Trafford","Kinsky","Silva","De Cuyper","Muharemović","Hume","O'Nien","B.Fernandes","Barnes","Wirtz","Groß","Gomez","Haaland","Calvert-Lewin","N.Jackson"]
S9 = [pid(n) for n in names]; sub = lambda xi: [i for i in S9 if i not in xi]
# the archived 09:10 forecast (candidates/GW17) vs the engine's 09:31 control
import glob
arch = pd.read_parquet("/Users/malikyousufadem/elite-fpl-ledger/candidates/GW17/20261226T091035Z/forecasts.parquet"); arch = arch[arch.t == 17].set_index("player_id")
print("Gomez vs N.Jackson GW17 xP: 09:31 engine control %.3f vs %.3f | 09:10 archived control_ensemble %.3f vs %.3f | struct %.3f vs %.3f" % (xp_c(pid('Gomez')), xp_c(pid('N.Jackson')), arch.control_ensemble[pid('Gomez')], arch.control_ensemble[pid('N.Jackson')], arch.structural[pid('Gomez')], arch.structural[pid('N.Jackson')]))
# all legal XIs of S9 (1365 subsets), ranked by pre-deadline control xP incl. captain = best player; realised = score with autosubs/pending as in pmlib
rows = []; xp = lambda i: xp_c(i)
for comb in itertools.combinations(S9, 11):
    if not valid_formation(comb): continue
    xi = list(comb); c = max(xi, key=xp); v = sorted(xi, key=lambda i: -xp(i))[1]
    bench = order_bench(S9, xi); pre = sum(xp(i) for i in xi) + xp(c)
    rows.append((pre, xi, bench, c, v))
rows.sort(key=lambda r: -r[0]); print("legal XIs of S9:", len(rows))
sub_xi = [pid(n) for n in ["Trafford","Silva","De Cuyper","Muharemović","Wirtz","Groß","B.Fernandes","Barnes","Gomez","Calvert-Lewin","Haaland"]]
def form(xi): c = Counter(el[i]["element_type"] for i in xi); return f"{c[2]}-{c[3]}-{c[4]}"
base = rows[0]; bsc = score(base[1], base[2], base[3], base[4], None, 0, val=proj_pts)[0]
out = []
for k, (pre, xi, bn, c, v) in enumerate(rows):
    s = score(xi, bn, c, v, None, 0, val=proj_pts)[0]; sf = score(xi, bn, c, v, None, 0)[0]
    out.append(dict(rank=k + 1, form=form(xi), xp_pre=pre, so_far=sf, proj=s, out=",".join(nm(i) for i in sub(xi) if True)[:70], same_as_submitted=set(xi) == set(sub_xi)))
O = pd.DataFrame(out); O.to_csv(PM + "/out/gw17_all_xis_s9.csv", index=False)
r0 = O[O.same_as_submitted].iloc[0]; print(f"submitted XI is pre-deadline rank {int(r0['rank'])} of {len(O)}: xP {r0.xp_pre:.2f}, projected {r0.proj:.1f}")
print("\nTOP 12 XIs by pre-deadline control xP (benched players listed) and their realised-so-far / projected points"); print(O.head(12).round(2).to_string(index=False))
print("\nbest XI per formation (pre-deadline control choice) and outcome"); print(O.sort_values("xp_pre", ascending=False).groupby("form").head(1).sort_values("xp_pre", ascending=False).round(2).to_string(index=False))
print(f"\nrank correlation between pre-deadline xP and projected realised over all {len(O)} XIs: ", round(O[["xp_pre", "proj"]].corr(method="spearman").iloc[0, 1], 3))
print("XIs within 0.5 xP of the best:", int((O.xp_pre >= O.xp_pre.max() - 0.5).sum()), " within 1.0:", int((O.xp_pre >= O.xp_pre.max() - 1.0).sum()), "| their realised (projected) range:", round(O[O.xp_pre >= O.xp_pre.max() - 0.5].proj.min(), 1), "-", round(O[O.xp_pre >= O.xp_pre.max() - 0.5].proj.max(), 1))
hb = hindsight_best(S9, val=proj_pts); print("hindsight-optimal XI (hypothetical):", round(hb[0], 1), [nm(i) for i in hb[1]])
