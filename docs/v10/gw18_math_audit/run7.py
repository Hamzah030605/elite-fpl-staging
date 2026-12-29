import sys
sys.path.insert(0,".")
from audit_lib import *
RUN=Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
w=World(RUN); N=20000
A,B="BB18, no transfers","Roll, BB19"
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
CAL=dict(autosub=True,book_cond=True,bank_fix=True,book_flat=0.158)
for tag,kw in (("deployed response search (top-6 by points, then affordability)",dict()),("response search with affordability applied BEFORE the top-6 cut",dict(resp_fixed=True))):
    r=simulate(w,N,**CAL,ext=True,**kw)
    d2=r[B]["total"]-r[A]["total"]; d5=r[B]["total5"]-r[A]["total5"]
    P(f"{tag}: two-week diff (BB19-BB18) {d2.mean():+.3f} P(BB18 better) {(d2<0).mean():.3f}; five-week {d5.mean():+.3f} P {(d5<0).mean():.3f}; mean response gain BB18 {r[A]['resp_gain'].mean():.3f} Roll+BB19 {r[B]['resp_gain'].mean():.3f}; P(hit) BB18 {(r[A]['hits19']>0).mean():.3f} BB19 {(r[B]['hits19']>0).mean():.3f}")
r=simulate(w,N,autosub=False,resp_fixed=True); d=r[B]["total"]-r[A]["total"]; P(f"published-style (no autosub) + fixed response search: diff {d.mean():+.3f} P(BB18 better) {(d<0).mean():.3f}")
open(Path.home()/"elite-fpl-evidence/gw18/audit_20261229/07_response_search_defect.txt","w").write("\n".join(out))
