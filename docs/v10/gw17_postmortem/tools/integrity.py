import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np, glob
from scipy import stats as ss
LED = "/Users/malikyousufadem/elite-fpl-ledger"
# ---- E1 fixtures: pre-deadline frozen (09:31) vs official now, events 17-27
fz = json.load(open(RUN / "frozen/fixtures.json")); fz = fz.get("data", fz)
a = {f["id"]: f for f in fz}; b = {f["id"]: f for f in fixt}
chg = []
for i, f in b.items():
    g = a.get(i)
    if g is None: chg.append((i, "missing in frozen")); continue
    for k in ("event", "team_h", "team_a", "team_h_difficulty", "team_a_difficulty"):
        if f[k] != g[k]: chg.append((i, k, g[k], f[k], f["event"]))
    if f["event"] and f["event"] >= 17 and f["kickoff_time"] != g["kickoff_time"]: chg.append((i, "kickoff", g["kickoff_time"], f["kickoff_time"], f["event"]))
print("E1 fixtures: frozen 09:31 vs official now:", len(b), "fixtures;", len(chg), "differences", chg[:8])
# GW17 mapping used by the structural model vs official
D = pd.read_parquet(PM + "/out/struct_detail_gw17.parquet"); bad = 0
for r in D.itertuples():
    f = [x for x in gw_fx if r.team in (x["team_h"], x["team_a"])]
    if len(f) != 1 or f[0]["id"] != r.fixture or (r.is_home == 1) != (f[0]["team_h"] == r.team) or r.opp != (f[0]["team_a"] if f[0]["team_h"] == r.team else f[0]["team_h"]): bad += 1
print(f"E1 opponent/home-away mapping: {len(D)} GW17 player rows checked against official fixtures; mismatches {bad}")
# ---- E2 fixture list snapshots in the ledger (reschedules)
snaps = sorted(glob.glob(LED + "/fixtures/*.parquet")); prev = None
for s in snaps:
    d = pd.read_parquet(s).set_index("id")
    if prev is not None:
        c = d.join(prev, rsuffix="_p", how="inner"); ch = c[(c.event != c.event_p) | (c.kickoff_time != c.kickoff_time_p)]
        print("E2 ledger snapshot", s.split("/")[-1][:15], "vs previous: fixtures changed event/kickoff:", len(ch))
    prev = d
# ---- E3 availability/news: frozen (09:31) vs official now for S9 + original squads
ob = {e["id"]: e for e in obt["elements"]}; ch = []
for i in set(squad) | {pid(n) for n in ["Trafford","Kinsky","Silva","De Cuyper","Muharemović","Hume","O'Nien","B.Fernandes","Barnes","Wirtz","Groß","Gomez","Haaland","Calvert-Lewin","N.Jackson"]}:
    o, n = el[i], ob[i]
    if (o["status"], o["news"], o.get("chance_of_playing_next_round")) != (n["status"], n["news"], n.get("chance_of_playing_next_round")): ch.append((nm(i), (o["status"], o["news"][:30]), (n["status"], n["news"][:50], n.get("chance_of_playing_next_round"))))
print("E3 status/news differences squad players (09:31 vs now):", ch)
# price changes since the deadline (informational) and selling-price/bank check
print("E4 bank after Wildcard official:", json.load(open(OFF + "/picks_event_17.json"))["entry_history"]["bank"] / 10, "vs engine prediction 0.1; team value official", json.load(open(OFF + "/picks_event_17.json"))["entry_history"]["value"] / 10)
# ---- E5 minutes realised vs expected for squad: expected-minute errors on finished fixtures (all engine-forecast players with xmins>=30)
rows = [(i, xm[(i, G)], minutes(i), float(D[D.player_id == i].p_start_fx.iloc[0]) if (D.player_id == i).any() else np.nan) for i in el if (i, G) in xm and xm[(i, G)] >= 30 and team_state(el[i]["team"]) == "done"]
X = pd.DataFrame(rows, columns=["id", "xm", "act", "ps"]); print(f"E5 GW17 minutes (finished, xmins>=30, n={len(X)}): expected {X.xm.mean():.1f}, actual {X.act.mean():.1f}, bias {(X.act-X.xm).mean():+.1f}; share with <1 min: {(X.act==0).mean():.3f} vs expected non-appearance {1-X.ps.mean():.3f}")
# ---- G: lead-horizon accuracy of archived forecasts (GW13-16 captures scored against actuals GW14-17)
M = pd.read_parquet(PM + "/out/wf_struct_gw3_16.parquet")[["player_id", "event", "pts"]].rename(columns={"event": "t"})
rows = []
for g in (13, 14, 15, 16):
    d = sorted(glob.glob(f"{LED}/candidates/GW{g}/*"))[-1]; f = pd.read_parquet(d + "/forecasts.parquet"); f["g"] = g; rows.append(f)
F = pd.concat(rows); F = F[F.t <= 16].merge(M, on=["player_id", "t"], how="left"); F["pts"] = F.pts.fillna(0); F["lead2"] = F.t - F.g
print("\nG1 accuracy by forecast lead (archived pre-deadline captures GW13-16 scored on completed gameweeks <=16)")
for L, d in F.groupby("lead2"):
    r = lambda m: np.sqrt(((d.pts - d[m]) ** 2).mean())
    print(f"  lead {L}: n={len(d):4d} rmse control {r('control_ensemble'):.3f} struct {r('structural'):.3f} D4 {r('ens_D4_stacked'):.3f} A1 {r('ens_A1_global'):.3f} naive {r('naive_ppg'):.3f} | bias control {(d.pts-d.control_ensemble).mean():+.2f}")
# ---- G2: ridge vs struct vs control in the recorded engine runs (GW16 final, GW17 final)
print("\nG2 ridge/struct/control/D4/A1/D5 on full engine pools (players with forecast xmins>=30)")
for lab, run, g in (("GW16 (complete)", LED + "/engine/GW16/20261219T101205Z-77509", 16), ("GW17 (finished fixtures)", str(RUN), 17)):
    E_ = pd.read_parquet(run + "/engines.parquet"); E_ = E_[(E_.t == g) & (E_.xmins >= 30)]
    if g == 16: E_ = E_.merge(M[M.t == 16][["player_id", "pts"]], on="player_id", how="left").fillna({"pts": 0})
    else: E_ = E_[E_.player_id.map(lambda i: team_state(el[i]["team"]) == "done")]; E_["pts"] = E_.player_id.map(raw_pts)
    out = {k: (np.sqrt(((E_.pts - E_[k]) ** 2).mean()), (E_.pts - E_[k]).mean(), ss.spearmanr(E_[k], E_.pts, nan_policy="omit").correlation) for k in ["control", "struct", "ridge", "d4", "a1", "d5"]}
    print(f"  {lab} n={len(E_)}: " + " | ".join(f"{k} rmse {v[0]:.3f} bias {v[1]:+.2f} rho {v[2]:.3f}" for k, v in out.items()))
# ridge: weekly constancy (no fixture signal)
E17 = pd.read_parquet(RUN / "engines.parquet"); r = E17[E17.t.between(17, 21)].pivot(index="player_id", columns="t", values="ridge"); print("\nG3 ridge forecasts are identical across GW17-21 for", int((r.nunique(axis=1) <= 1).sum()), "of", len(r), "players (no fixture signal)")
# ---- G4 start probability calibration (walk-forward, structural)
W = pd.read_parquet(PM + "/out/wf_struct_gw3_16.parquet"); W = W[(W.event >= 6) & (W.p_start > 0.05)]; W["st"] = (W.starts > 0).astype(float)
W["pb"] = pd.cut(W.p_start, [0, .3, .6, .8, .9, .95, 1.0]); print("\nG4 P(start) calibration (walk-forward GW6-16):"); print(W.groupby("pb").agg(n=("st", "size"), pred=("p_start", "mean"), actual=("st", "mean"), xmins=("xmins", "mean"), minutes=("minutes", "mean")).round(3).to_string())
