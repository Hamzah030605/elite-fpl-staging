import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np
from scipy import stats as ss
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
M = pd.read_parquet(PM + "/out/wf_struct_gw3_16.parquet")
fdr = {}
for f in fixt:
    fdr[(f["event"], f["team_h"])] = f["team_h_difficulty"]; fdr[(f["event"], f["team_a"])] = f["team_a_difficulty"]
M["fdr"] = [fdr.get((e, t)) for e, t in zip(M.event, M.team)]
M["err"] = M.pts - M.xp
pool = M[(M.xmins >= 30)]            # squad-relevant: forecast to play >=30 expected minutes
print(f"WALK-FORWARD structural GW3-16: all rows {len(M)}, relevant (xmins>=30) {len(pool)}")
def tab(df, by, label):
    g = df.groupby(by).agg(n=("err", "size"), fcst=("xp", "mean"), actual=("pts", "mean"), bias=("err", "mean"), rmse=("err", lambda x: np.sqrt((x**2).mean())), mae=("err", lambda x: x.abs().mean()))
    g["bias_se"] = df.groupby(by)["err"].std() / np.sqrt(g.n); g["z"] = g.bias / g.bias_se; print(f"\n-- {label}"); print(g.round(3).to_string())
tab(pool, "element_type", "by position (1 GK 2 DEF 3 MID 4 FWD)")
pool = pool.assign(pb=pd.cut(pool.price, [0, 4.5, 5.0, 5.5, 6.0, 7.0, 9.0, 20], right=False))
tab(pool[pool.element_type == 2], "pb", "DEFENDERS by price bracket")
tab(pool[pool.element_type == 1], "pb", "GOALKEEPERS by price bracket")
tab(pool[pool.element_type >= 3], "pb", "MID/FWD by price bracket")
tab(pool, "fdr", "by official fixture difficulty")
tab(pool, "is_home", "home(1)/away(0)")
tab(pool.assign(ev=pd.cut(pool.event, [2, 6, 10, 13, 16])), "ev", "by gameweek block")
# calibration slope
for lab, d in [("all", pool)] + [(p, pool[pool.element_type == k]) for k, p in ((1, "GK"), (2, "DEF"), (3, "MID"), (4, "FWD"))]:
    sl = ss.linregress(d.xp, d.pts); print(f"calibration slope actual~forecast [{lab}] = {sl.slope:.3f} (se {sl.stderr:.3f}), intercept {sl.intercept:.2f}, r={sl.rvalue:.3f}")
# forecast deciles
pool = pool.assign(dec=pd.qcut(pool.xp, 10, duplicates="drop")); g = pool.groupby("dec").agg(n=("xp", "size"), f=("xp", "mean"), a=("pts", "mean")); g["a-f"] = g.a - g.f; print("\nforecast decile calibration"); print(g.round(2).to_string())
# components
print("\nCOMPONENT bias (actual - expected points per appearance-weighted row), relevant pool, by position")
comp = [("app", "pts_app", "a_app"), ("goals", "pts_goals", "a_goals"), ("assists", "pts_assists", "a_assists"), ("cs", "pts_cs", "a_cs"), ("gc", "pts_gc", "a_gc"), ("saves", "pts_saves", "a_saves"), ("bonus", "pts_bonus", "a_bonus"), ("dc", "pts_dc", "a_dc"), ("cards", "pts_cards", "a_cards")]
out = []
for k, p in ((1, "GK"), (2, "DEF"), (3, "MID"), (4, "FWD")):
    d = pool[pool.element_type == k]; r = {"pos": p, "n": len(d)}
    for c, e, a in comp:
        r[c] = (d[a] - d[e]).mean(); r[c + "_se"] = (d[a] - d[e]).std() / np.sqrt(len(d))
    out.append(r)
C = pd.DataFrame(out).set_index("pos"); print(C[[c for c, _, _ in comp] + ["n"]].round(3).to_string()); print("z-scores:"); print(pd.DataFrame({c: C[c] / C[c + "_se"] for c, _, _ in comp}).round(1).to_string())
# DC probability calibration
d = pool[pool.element_type >= 2].assign(hit=lambda x: (x.a_dc > 0).astype(float))
d["pdb"] = pd.cut(d.p_dc, [-.01, .02, .05, .1, .2, .35, .5, 1]); print("\nDC: predicted P(DC points) vs realised frequency"); print(d.groupby(["element_type", "pdb"]).agg(n=("hit", "size"), pred=("p_dc", "mean"), real=("hit", "mean")).round(3).query("n>=15").to_string())
# CS calibration
d = pool[pool.element_type.isin([1, 2])].assign(hit=lambda x: (x.cs > 0).astype(float)); d["pcb"] = pd.cut(d.p_cs, [0, .2, .25, .3, .35, .4, .6])
print("\nCS (GK/DEF with xmins>=30): predicted p_cs vs realised"); print(d.groupby("pcb").agg(n=("hit", "size"), pred=("p_cs", "mean"), real=("hit", "mean")).round(3).to_string())
# Minutes
d = pool.assign(pb=pd.cut(pool.p_start, [0, .5, .8, .9, .96, 1])); print("\nMINUTES: expected vs actual by p_start bin"); print(d.groupby("pb").agg(n=("minutes", "size"), xmins=("xmins", "mean"), actual=("minutes", "mean")).round(1).to_string())
