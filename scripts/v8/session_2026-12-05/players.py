import glob, json, os
import numpy as np, pandas as pd
T = os.path.expanduser("~/elite-fpl-ledger-gw14-tonight/"); FZ = os.path.expanduser("~/elite-fpl-shadow-work/GW14_20261204T232640Z/frozen_cache/")
summ = json.load(open(T + "predeadline/GW14/last_good/production/summary.json")); pr = pd.read_parquet(T + "predeadline/GW14/last_good/production/projections.parquet").set_index("player_id")
arch = pd.read_parquet(sorted(glob.glob(T + "candidates/GW14/*/forecasts.parquet"))[-1]); f0 = arch[arch.lead == 0].set_index("player_id")
b = json.load(open(FZ + "bootstrap-static.json"))["data"]; el = {e["id"]: e for e in b["elements"]}; tm = {t["id"]: t["short_name"] for t in b["teams"]}
fx = pd.read_parquet(os.path.expanduser("~/elite-fpl/data/processed/latest/fixtures.parquet")); fx = fx[fx.event == 14]
h2 = json.load(open(sorted(glob.glob("docs/v7/stage7/h2_2*_final.json"))[-1]))["actions"]["fh"]["best"]["weeks"][0]
d4 = json.load(open(sorted(glob.glob("docs/v7/stage7/h2_2*_frozen_d4.json"))[-1]))["actions"]["fh"]["best"]["weeks"][0]
cur = [p["element"] for p in summ["squad_state"]["picks"]]; A = h2["xi_ids"] + h2["bench_ids"]; D = d4["xi_ids"] + d4["bench_ids"]
POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
def hist(i):
    return json.load(open(FZ + f"element-summary_{i}.json"))["data"]["history"]
def row(i):
    e = el[i]; h = pd.DataFrame(hist(i)); t = e["team"]
    r = {"player": e["web_name"], "club": tm[t], "pos": POS[e["element_type"]], "price": e["now_cost"] / 10, "own%": float(e["selected_by_percent"]), "season_pts": e["total_points"], "mins": e["minutes"], "starts": e["starts"],
         "pts/game(FPL)": float(e["points_per_game"]), "pts/start": round(e["total_points"] / max(e["starts"], 1), 2)}
    byr = h.groupby("round").agg(p=("total_points", "sum"), m=("minutes", "sum"))
    for n in (3, 5, 10):
        rr = range(13 - n + 1, 14); r[f"last{n}_ppg"] = round(float(np.mean([byr.p.get(x, 0) for x in rr])), 2); r[f"last{n}_min"] = int(np.mean([byr.m.get(x, 0) for x in rr]))
    r.update({"xGI/90": e["expected_goal_involvements_per_90"], "xGC/90": e["expected_goals_conceded_per_90"], "CS/90": e["clean_sheets_per_90"], "DC/90": e["defensive_contribution_per_90"], "saves/90": e["saves_per_90"],
              "pen": e["penalties_order"], "FK": e["direct_freekicks_order"], "corner": e["corners_and_indirect_freekicks_order"]})
    f = fx[(fx.team_h == t) | (fx.team_a == t)].iloc[0]; home = f.team_h == t
    r["GW14"] = f"{tm[f.team_a if home else f.team_h]} ({'H' if home else 'A'}) d{int(f.team_h_difficulty if home else f.team_a_difficulty)}"
    r["ctrl"] = round(float(pr.at[i, "14_Pts"]), 2); r["struct"] = round(float(pr.at[i, "14_Pts_struct"]), 2); r["ridge"] = round(float(pr.at[i, "14_Pts_ridge"]), 2)
    r["D4"] = round(float(f0.at[i, "ens_D4_stacked"]), 2) if i in f0.index else np.nan
    r["xMins"] = round(float(pr.at[i, "14_xMins"]), 0); r["D4min"] = round(float(f0.at[i, "d_emin"]), 0) if i in f0.index else np.nan; r["p_start"] = round(float(pr.at[i, "p_start"]), 2); r["SD"] = round(float(pr.at[i, "14_SD"]), 2)
    r["ctrl_xP/£m"] = round(r["ctrl"] / r["price"], 2); r["D4_xP/£m"] = round(r["D4"] / r["price"], 2) if r["D4"] == r["D4"] else np.nan
    return r
out_ids = [i for i in cur if i not in A]; in_ids = [i for i in A if i not in cur]; keep = [i for i in A if i in cur]
print("OUTGOING (current squad, not in the Free Hit squad):", [el[i]["web_name"] for i in out_ids]); print("INCOMING:", [el[i]["web_name"] for i in in_ids]); print("KEPT:", [el[i]["web_name"] for i in keep])
pd.set_option("display.width", 300); pd.set_option("display.max_columns", 50)
rows = []
for grp, ids in (("OUT", out_ids), ("IN", in_ids), ("KEPT", keep), ("D4-only", [i for i in D if i not in A and i not in cur])):
    for i in ids: r = row(i); r["grp"] = grp; rows.append(r)
df = pd.DataFrame(rows).sort_values(["pos", "grp", "price"], ascending=[True, True, False])
cols1 = ["grp", "player", "club", "pos", "price", "own%", "season_pts", "mins", "starts", "pts/game(FPL)", "pts/start", "last3_ppg", "last5_ppg", "last10_ppg", "last3_min", "last10_min"]
cols2 = ["grp", "player", "pos", "price", "xGI/90", "xGC/90", "CS/90", "DC/90", "pen", "FK", "corner", "GW14", "ctrl", "struct", "ridge", "D4", "xMins", "D4min", "p_start", "SD", "ctrl_xP/£m", "D4_xP/£m"]
print(df[cols1].to_string(index=False)); print(); print(df[cols2].to_string(index=False))
df.to_json("docs/v8/stage8/gw14_player_comparison.json", orient="records", indent=1)
