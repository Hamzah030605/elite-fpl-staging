import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np
T = pd.read_csv(PM + "/out/gw17_player_decomposition.csv").set_index("name")
M = pd.read_parquet(PM + "/out/wf_struct_gw3_16.parquet"); M = M[(M.xmins >= 30) & (M.event >= 6)]
rng = np.random.default_rng(7)
def draw(posn, xp, n):
    d = M[(M.element_type == posn) & ((M.xp - xp).abs() < 0.35)]
    return rng.choice(d.pts.to_numpy(), n), len(d)
P = {"GK": 1, "DEF": 2, "MID": 3, "FWD": 4}
bench = ["Kinsky", "N.Jackson", "Hume", "O'Nien"]; N = 200000
tot = np.zeros(N); 
for n in bench:
    r = T.loc[n]; x, k = draw(P[r.pos], r.xp_struct, N); tot += x
    print(f"{n:10s} xP(struct) {r.xp_struct:.2f} actual {int(r.pts):2d}  P(score >= actual | comparable players, n={k}) = {(x >= r.pts).mean():.4f}")
print(f"\nBENCH: expected {sum(T.loc[n].xp_ctrl for n in bench):.1f}, actual {sum(T.loc[n].pts for n in bench):.0f}.  Bootstrap P(4-player bench sum >= 34) = {(tot >= 34).mean():.5f}; P(>=30) = {(tot >= 30).mean():.4f}; mean {tot.mean():.1f}, sd {tot.std():.1f}")
# the same for the 10 finished XI players (incl. captain double on Haaland)
xi = ["Trafford","Silva","De Cuyper","Muharemović","Wirtz","Groß","Barnes","Gomez","Calvert-Lewin","Haaland"]
tot = np.zeros(N); 
for n in xi:
    r = T.loc[n]; x, _ = draw(P[r.pos], r.xp_struct, N); tot += x * (2 if n == "Haaland" else 1)
exp = sum(T.loc[n].xp_ctrl * (2 if n == "Haaland" else 1) for n in xi); act = sum(T.loc[n].pts * (2 if n == "Haaland" else 1) for n in xi)
print(f"XI (10 finished players + captain): expected {exp:.1f}, actual {act:.0f}; bootstrap mean {tot.mean():.1f} sd {tot.std():.1f}; P(sum <= {act:.0f}) = {(tot <= act).mean():.3f}")
# GW17 overall calibration on finished fixtures: all players the engine forecast
E17 = []
for i in el:
    if (i, G) in xm and team_state(el[i]["team"]) == "done" and xm[(i, G)] >= 30:
        E17.append((i, el[i]["element_type"], el[i]["now_cost"]/10, xv("control", i, G), xv("struct", i, G), raw_pts(i), minutes(i)))
E = pd.DataFrame(E17, columns=["id","pos","price","xc","xs","pts","min"]); E["err"] = E.pts - E.xc
print(f"\nGW17 all finished-fixture players with forecast xmins>=30: n={len(E)}; mean forecast {E.xc.mean():.2f}, actual {E.pts.mean():.2f}, bias {E.err.mean():+.3f} (se {E.err.std()/np.sqrt(len(E)):.3f}), rmse {np.sqrt((E.err**2).mean()):.2f}")
g = E.groupby("pos").agg(n=("err","size"), fc=("xc","mean"), act=("pts","mean"), bias=("err","mean"), se=("err", lambda x: x.std()/np.sqrt(len(x)))); print(g.round(2).to_string())
E["pb"] = pd.cut(E.price, [0, 4.5, 5.5, 7, 9, 20]); print(E[E.pos==2].groupby("pb").agg(n=("err","size"), fc=("xc","mean"), act=("pts","mean"), bias=("err","mean")).round(2).to_string())
# who were the GW17 clean sheets / the big scorers among defenders
E["name"] = [nm(i) for i in E.id]; print("\nDefenders (xmins>=30) scoring 8+:", E[(E.pos==2)&(E.pts>=8)][["name","price","xc","pts"]].round(2).values.tolist())
print("Goalkeepers scoring 8+:", E[(E.pos==1)&(E.pts>=8)][["name","price","xc","pts"]].round(2).values.tolist())
print("share of DEF with a clean sheet (xmins>=30, finished):", round(float((E[E.pos==2].id.map(lambda i: live[i]['stats']['clean_sheets'])>0).mean()),3), "avg p_cs forecast:", round(float(pd.read_parquet(PM+'/out/struct_detail_gw17.parquet').set_index('player_id').loc[E[E.pos==2].id,'p_cs'].mean()),3))
