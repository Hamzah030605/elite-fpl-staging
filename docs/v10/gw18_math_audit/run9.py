import sys, pickle, itertools
sys.path.insert(0,".")
from audit_lib import *
RUN=Path("/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310")
import sys as _s0
if len(_s0.argv)>1: RUN=Path(_s0.argv[1])
w=World(RUN); N=20000
A,B="BB18, no transfers","Roll, BB19"
out=[]
def P(*s):
    t=" ".join(str(x) for x in s); print(t,flush=True); out.append(t)
import sys as _s
RUN=Path(_s.argv[1]) if len(_s.argv)>1 else RUN
OUTN=_s.argv[2] if len(_s.argv)>2 else "09_best_estimate"
CAL=dict(autosub=True,book_cond=True,bank_fix=True,book_flat=0.158,resp_fixed=True)
NOX=dict(CAL,ban_on=False,inj_on=False,resp_on=False)
def stats(r,a,b,key="total"):
    d=r[b][key]-r[a][key]   # BB19 - BB18  (positive = waiting better)
    q=lambda x:np.quantile(x,[.05,.5,.95])
    rng=np.random.default_rng(1); bs=[]
    for _ in range(200):
        i=rng.integers(0,len(d),len(d)); bs.append((np.median(d[i]),np.quantile(d[i],.05),np.quantile(d[i],.95),(d[i]<0).mean()))
    bs=np.array(bs)
    return dict(mean=d.mean(),median=np.median(d),sd=d.std(),p5=q(d)[0],p95=q(d)[2],P_bb18_better=(d<0).mean(),P_bb19_better=(d>0).mean(),regret_if_BB18=np.maximum(d,0).mean(),regret_if_BB19=np.maximum(-d,0).mean(),
                se_mean=d.std()/np.sqrt(len(d)),se_median=bs[:,0].std(),se_p5=bs[:,1].std(),se_p95=bs[:,2].std(),se_P=bs[:,3].std())
def show(tag,st):
    P(f"{tag}: diff (BB19 - BB18, positive = waiting better) mean {st['mean']:+.3f} (MC se {st['se_mean']:.3f}); median {st['median']:+.3f} (se {st['se_median']:.3f}); sd {st['sd']:.2f}; 5th pct {st['p5']:+.2f} (se {st['se_p5']:.2f}); 95th pct {st['p95']:+.2f} (se {st['se_p95']:.2f});  P(BB18 better) {st['P_bb18_better']:.3f} (se {st['se_P']:.3f}); expected regret: choose BB18 {st['regret_if_BB18']:.3f}, choose BB19 {st['regret_if_BB19']:.3f}")
P("== PAIRED DIFFERENCE DISTRIBUTIONS, BB18 no transfers vs Roll+BB19")
pub=simulate(w,N,ext=True); show("PUBLISHED two-week (no autosub, independent bookings p~0.19-0.21)",stats(pub,A,B)); show("PUBLISHED five-week (planned squads GW20-22)",stats(pub,A,B,"total5"))
cal=simulate(w,N,**CAL,ext=True); show("CALIBRATED two-week (autosubs+vice, bookings 0.158/appearance & only if appears, bank fix)",stats(cal,A,B)); show("CALIBRATED five-week",stats(cal,A,B,"total5"))
nox=simulate(w,N,**NOX,ext=True)
gap2=nox[B]["total"].mean()-nox[A]["total"].mean(); gap5=nox[B]["total5"].mean()-nox[A]["total5"].mean()
R2=cal[B]["total"].mean()-cal[A]["total"].mean()-gap2; R5=cal[B]["total5"].mean()-cal[A]["total5"].mean()-gap5
P(f"\nDECOMPOSITION in the calibrated model: forecast (no-risk) gap, autosub-aware: two-week {gap2:+.3f}, five-week {gap5:+.3f}; risk side (bans+injuries+response): two-week {R2:+.3f}, five-week {R5:+.3f}")
P("\nWAITING WORTH Delta(s) = s x forecast gap + risk side  (positive favours BB19)")
for s in (0.0,0.2,0.37,0.6,1.0): P(f"  s={s:4.2f}: two-week {s*gap2+R2:+.3f}   five-week {s*gap5+R5:+.3f}")
if gap2>0: P(f"  break-even s: two-week {-R2/gap2:.2f}; five-week {(-R5/gap5) if gap5>0 else float('nan'):.2f}")
# FT value: free transfers left at the start of GW20
ft={}
for lab in (A,B):
    p=[x for x in w.strat if x[0]==lab][0][2]["weeks"]
    ft[lab]=p[2]["free_transfers"]-cal[lab]["nmoves"].mean()   # plan FT at GW20 minus mean response moves... (plan FT already net of planned GW19 moves)
P(f"\nFREE TRANSFERS at the start of GW20 (plan, less the mean response moves): BB18 0T {ft[A]:.2f}; Roll+BB19 {ft[B]:.2f}; difference (BB19 - BB18) {ft[B]-ft[A]:+.2f}")
P("  value of a banked free transfer v (engine heuristic 1.5 for the first):")
for v in (0.0,0.5,1.0,1.5,2.0): P(f"   v={v:3.1f}: two-week Delta at s=1 {gap2+R2+v*(ft[B]-ft[A]):+.3f}; at s=0.37 {0.37*gap2+R2+v*(ft[B]-ft[A]):+.3f}")
# sensitivity grid on calibrated base: booking, injuries, availability, M1
P("\n== SENSITIVITY (calibrated base; positive = waiting better; two-week mean, P(BB18 better))")
def line(tag,**kw):
    r=simulate(w,N,**dict(CAL,**kw)); d=r[B]["total"]-r[A]["total"]; P(f"  {tag:62s} {d.mean():+7.3f}  P(BB18 better) {(d<0).mean():.3f}")
    return r
line("calibrated base")
for bf in (0.10,0.158,0.20,0.25): line(f"booking rate per appearance {bf}",book_flat=bf)
for pi in (0.0,0.05): line(f"unflagged injury {pi}",p_inj_unflagged=pi)
line("availability held at forecast (no double count)",no_double_count=True)
ids=list(w.U)
for f in (0.93,1.04): line(f"all appearance probabilities x{f}",avail_mult={i:f for i in ids})
line("minutes challenger M1 ratio (appearance and xP)",avail_mult=w.m1_ratio,mu_mult=w.m1_ratio)
line("reds 0.4%",red=0.004)
for fo in (1,2,3): line(f"response free transfers fixed at {fo}",free_override=fo)
pickle.dump({"cal":{k:{a:b for a,b in v.items() if a in ('total','total5','ext','g18','g19','nmoves')} for k,v in cal.items()},"pub":{k:{a:b for a,b in v.items() if a in ('total','total5','ext','g18','g19')} for k,v in pub.items()}},open(OUTN+".pkl","wb"))
open(Path.home()/f"elite-fpl-evidence/gw18/audit_20261229/{OUTN}.txt","w").write("\n".join(out))
