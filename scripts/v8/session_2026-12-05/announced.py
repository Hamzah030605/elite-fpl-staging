import json, glob, os
import pandas as pd
L=os.path.expanduser("~/elite-fpl-ledger")
# status snapshot nearest before the GW13 deadline (2026-12-01 18:30 UTC)
files=sorted(glob.glob(L+"/news/*.parquet"))
pick=[f for f in files if os.path.basename(f)[:15] <= "20261201T182500Z"][-1]; print("news snapshot used:", os.path.basename(pick))
nw=pd.read_parquet(pick); print(nw.columns.tolist()[:10])
idc="id" if "id" in nw.columns else "player_id"
nw=nw.set_index(idc)
# minutes by round from the element-summary cache
rows=[]
for p in glob.glob(os.path.expanduser("~/elite-fpl-staging-2/data/cache/element-summary_*.json")):
    pid=int(os.path.basename(p).split("_")[1].split(".")[0]); d=json.load(open(p)); d=d.get("data",d)
    h={x["round"]:x for x in d["history"]}
    rows.append({"pid":pid, **{f"m{r}":sum(x["minutes"] for x in d["history"] if x["round"]==r) for r in (10,11,12,13)}})
m=pd.DataFrame(rows).set_index("pid")
reg=m[(m.m10>=60)&(m.m11>=60)&(m.m12>=60)]
zero=reg[reg.m13==0]
st=nw.reindex(zero.index)
flag=((st["status"]!="a")|(st["chance_of_playing_next_round"].fillna(100)<100))
print(f"regulars (>=60 min in each of GW10-12): {len(reg)}; zero minutes in GW13: {len(zero)} ({100*len(zero)/len(reg):.1f}%)")
print(f"  of those flagged at the deadline snapshot: {int(flag.sum())} ({100*flag.mean():.0f}%); unflagged (surprises): {int((~flag).sum())}")
# and: of regulars flagged at the deadline, how many played?
fl_all=nw.reindex(reg.index); f_all=((fl_all["status"]!="a")|(fl_all["chance_of_playing_next_round"].fillna(100)<100))
print(f"regulars flagged at the deadline: {int(f_all.sum())}; of those with zero minutes: {int(((reg.m13==0)&f_all).sum())}")
print("zero-minute unflagged regulars share of all regulars: %.1f%%"%(100*((reg.m13==0)&~f_all).sum()/len(reg)))
