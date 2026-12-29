"""F2b: value of information of waiting one week vs the cost of the forgone week, by size of the planned gain of the best swap (stakes); from F2_swap_decisions.csv.gz."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
R=pd.read_csv(Path(__file__).parent/"F2_swap_decisions.csv.gz").dropna(subset=["now5","wait4","now5_w0"])
R["cl"]=R.season+"_"+R.k.astype(str)
R["k14"]=R.now5_w1+R.now5_w2+R.now5_w3+R.now5_w4
R["voi"]=R.wait4-R.k14; R["cost"]=R.now5_w0; R["net_now"]=R.now5-R.wait4
R["bin"]=pd.qcut(R.now5_plan,4,labels=["Q1 (smallest planned gain)","Q2","Q3","Q4 (largest)"])
print(f"n={len(R)} swap decisions, {R.cl.nunique()} clusters (season x origin)")
rows=[]
for b,g in R.groupby("bin",observed=True):
    out=[b, f"planned {g.now5_plan.mean():.2f}"]
    for c in ("cost","voi","net_now"):
        e=boot_mean(g[c].values,g.cl.values,B=500); out.append(f"{c} {e[0]:+.2f} [{e[1]:+.2f},{e[2]:+.2f}]")
    print("  "+" | ".join(out)); rows.append(dict(bin=b,planned=g.now5_plan.mean(),cost=g.cost.mean(),voi=g.voi.mean(),net_now=g.net_now.mean(),n=len(g)))
pd.DataFrame(rows).to_csv(Path(__file__).parent/"F2b_voi_by_stakes.csv",index=False)
# is the planned gain of the best swap informative about its realised gain? selected-population slope
d=R.assign(real=R.now5)
s=ols_boot(d,"now5_plan","real","cl",B=500); print(f"slope of realised 5-week gain on planned gain of the selected swap: {s[0]:.2f} [{s[1]:.2f},{s[2]:.2f}]")
