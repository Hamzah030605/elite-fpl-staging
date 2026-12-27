"""Walk-forward (as_of_event=k) structural-model forecasts for GW3-16 with the model's own component split, joined to realised components.
Read-only: uses the frozen snapshot of the 09:31 run (data dir rebuilt from its frozen inputs). Nothing is tuned."""
import os, sys, json
PM = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm"
os.environ["ELITEFPL_DATA_DIR"] = PM + "/rebuild0931/data"
import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.models.xp import project, DC_THRESHOLD, POS
snap = fetch_snapshot(FPLClient(), force=False)
sc = snap.scoring; pg = snap.player_gw.copy()
pos = snap.players.set_index("id")["element_type"]
def comp_points(df):
    et = df["player_id"].map(pos)
    g = et.map({k: sc["goals_scored"][v] for k, v in POS.items()}); cs = et.map({k: sc["clean_sheets"][v] for k, v in POS.items()})
    gc = et.map({k: sc["goals_conceded"][v] for k, v in POS.items()}); dcp = et.map({k: sc["defensive_contribution"][v] for k, v in POS.items()})
    thr = et.map(DC_THRESHOLD)
    out = pd.DataFrame(index=df.index)
    out["a_app"] = np.where(df.minutes >= 60, sc["long_play"], np.where(df.minutes > 0, sc["short_play"], 0))
    out["a_goals"] = g * df.goals_scored; out["a_assists"] = sc["assists"] * df.assists
    out["a_cs"] = cs * df.clean_sheets; out["a_gc"] = gc * (df.goals_conceded // 2)
    out["a_saves"] = np.where(et == 1, sc["saves"] * (df.saves // 3), 0)
    out["a_bonus"] = df.bonus; out["a_dc"] = np.where(df.defensive_contribution >= thr, dcp, 0)
    out["a_cards"] = sc["yellow_cards"] * df.yellow_cards + sc["red_cards"] * df.red_cards
    out["a_other"] = sc["own_goals"] * df.own_goals + sc["penalties_missed"] * df.penalties_missed + sc["penalties_saved"] * df.penalties_saved
    out["a_sum"] = out.sum(axis=1)
    return out
A = pd.concat([pg, comp_points(pg)], axis=1)
mis = A[A.a_sum != A.total_points]
print(f"SCORING REPLICATION: {len(A)} player-fixture rows GW1-16; reproduced exactly {int((A.a_sum==A.total_points).sum())}; mismatches {len(mis)}")
if len(mis): print(mis[["player_id","event","minutes","total_points","a_sum","defensive_contribution","goals_conceded","saves","bonus"]].head(12).to_string())
mis.to_csv(PM + "/out/scoring_mismatch_gw1_16.csv", index=False)
agg = A.groupby(["player_id", "event"]).agg(minutes=("minutes", "sum"), pts=("total_points", "sum"), **{c: (c, "sum") for c in A.columns if c.startswith("a_") and c != "a_sum"},
                                              goals=("goals_scored", "sum"), assists=("assists", "sum"), cs=("clean_sheets", "sum"), saves=("saves", "sum"), dcount=("defensive_contribution", "sum"), starts=("starts", "sum"), n=("fixture", "count")).reset_index()
rows = []
for k in range(3, 17):
    pr = project(snap, gws=[k], as_of_event=k)
    d = pr.detail[pr.detail.event == k]
    d = d.groupby("player_id").agg(web_name=("web_name", "first"), element_type=("element_type", "first"), team=("team", "first"), price=("price", "first"), is_home=("is_home", "first"), opp=("opp", "first"),
        nfix=("fixture", "count"), **{c: (c, "sum") for c in ["xp", "xmins", "p60", "p_app", "p_cs", "p_dc", "xg", "xa", "pts_app", "pts_goals", "pts_assists", "pts_cs", "pts_gc", "pts_saves", "pts_bonus", "pts_dc", "pts_cards", "xp_var"]}, p_start=("p_start_fx", "mean")).reset_index()
    d["event"] = k
    rows.append(d)
X = pd.concat(rows, ignore_index=True)
M = X.merge(agg, on=["player_id", "event"], how="left")
for c in [c for c in agg.columns if c not in ("player_id", "event")]: M[c] = M[c].fillna(0)
M.to_parquet(PM + "/out/wf_struct_gw3_16.parquet")
print("walk-forward rows", M.shape, "events", sorted(M.event.unique()))
print("bias (actual-forecast) overall:", round((M.pts - M.xp).mean(), 3), "rmse", round(np.sqrt(((M.pts - M.xp) ** 2).mean()), 3))
