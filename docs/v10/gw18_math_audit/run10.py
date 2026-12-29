import sys
sys.path.insert(0,".")
from audit_lib import *
RUN=Path(sys.argv[1]) if len(sys.argv)>1 else Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
w=World(RUN); N=int(sys.argv[2]) if len(sys.argv)>2 else 20000
A,B="BB18, no transfers","Roll, BB19"
CAL=dict(autosub=True,book_cond=True,bank_fix=True,book_flat=0.158,resp_fixed=True)
for tag,kw in (("best estimate",dict()),("response never buys a player who is himself on four cautions (safe pool)",dict(safe_pool=True)),("safe pool + unflagged injury 5% + booking 0.25",dict(safe_pool=True,p_inj_unflagged=0.05,book_flat=0.25))):
    r=simulate(w,N,**dict(CAL,**kw),ext=True); d=r[B]["total"]-r[A]["total"]; d5=r[B]["total5"]-r[A]["total5"]
    print(f"{tag:75s} two-week {d.mean():+.3f} P(BB18 better) {(d<0).mean():.3f}; five-week {d5.mean():+.3f} P {(d5<0).mean():.3f}; response gain BB19 {r[B]['resp_gain'].mean():.2f}")
