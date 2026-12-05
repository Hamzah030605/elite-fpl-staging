import json, datetime as dt, os
import numpy as np, pandas as pd
from collections import Counter
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.myteam import load_squad_state
client = FPLClient(); boot = client.bootstrap(force=True); state = load_squad_state(config.MANAGER_ID, client, boot, force=True)
el = {e["id"]: e for e in boot["elements"]}; tm = {t["id"]: t["short_name"] for t in boot["teams"]}; PN = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
sell = {p.element: p.selling_price / 10 for p in state.picks}; budget = state.squad_value_sell / 10
cfg = json.load(open("docs/v8/stage8/gw14_final_configs.json"))["V"]["config"]; comp = {r["player"]: r for r in json.load(open("docs/v8/stage8/gw14_player_comparison.json"))}
T = os.path.expanduser("~/elite-fpl-ledger-gw14-tonight/"); pr = pd.read_parquet(T + "predeadline/GW14/last_good/production/projections.parquet").set_index("player_id")
xi, bench = cfg["xi_ids"], cfg["bench_ids"]; ids = xi + bench
print("checked", dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC"), "| deadline", [e["deadline_time"] for e in boot["events"] if e.get("is_next")], "| bank", state.bank / 10, "| squad (selling) value", (state.squad_value_sell - state.bank) / 10, "| budget", budget)
print(f"\n{'':3s}{'player':14s}{'pos':5s}{'club':5s}{'now':>6s}{'charged':>8s}{'owned':>6s}{'status':>7s}{'chance':>7s}  GW14 fixture        xMins")
tot = 0
for role, grp in (("XI", xi), ("BENCH", bench)):
    for n, i in enumerate(grp, 1):
        e = el[i]; chg = sell.get(i, e["now_cost"] / 10); tot += chg; c = comp.get(e["web_name"], {})
        print(f"{role[0]}{n:<2d}{e['web_name']:14s}{PN[e['element_type']]:5s}{tm[e['team']]:5s}{e['now_cost']/10:6.1f}{chg:8.1f}{'yes' if i in sell else 'no':>6s}{e['status']:>7s}{str(e['chance_of_playing_next_round']):>7s}  {c.get('GW14','?'):18s}  {pr.at[i,'14_xMins']:.0f}  {e['news'][:40]}")
print(f"\nTOTAL charged {tot:.1f} vs budget {budget:.1f}  -> slack {budget - tot:+.1f}")
print("positions", dict(Counter(PN[el[i]['element_type']] for i in ids)), "| clubs (max 3):", dict(Counter(tm[el[i]['team']] for i in ids)))
print("XI formation", cfg["formation"], "| captain", cfg["captain"], "| vice", cfg["vice"], "| bench order", cfg["bench"])
ctrl = pr["14_Pts"].astype(float); f0 = pd.read_parquet(sorted(__import__("glob").glob(T + "candidates/GW14/*/forecasts.parquet"))[-1]); f0 = f0[f0.lead == 0].set_index("player_id")
d4 = ctrl.copy(); c = pr.index.intersection(f0.index); d4.loc[c] = f0.loc[c, "ens_D4_stacked"].astype(float)
cap = [i for i in xi if el[i]["web_name"] == cfg["captain"]][0]
for nme, v in (("control", ctrl), ("D4", d4), ("avg(control,D4)", (ctrl + d4) / 2), ("structural", pr["14_Pts_struct"].astype(float)), ("ridge", pr["14_Pts_ridge"].astype(float))): print(f"  deterministic expected GW14 points, captain {cfg['captain']}, {nme}: {sum(v[i] for i in xi) + v[cap]:.2f}")
# fallback if the app shows the team £0.1m short: cheapest legal swaps that save >= 0.1m
cur_cost = {i: sell.get(i, el[i]["now_cost"] / 10) for i in ids}; cnt = Counter(el[i]["team"] for i in ids); print("\nFallback swaps that save >=0.1m (control xP lost; status available only):")
for out in bench[1:] + [bench[0]]:
    o = el[out]; cands = [(ctrl[j], j) for j, e in el.items() if e["element_type"] == o["element_type"] and j not in ids and e["status"] == "a" and e["now_cost"] / 10 <= cur_cost[out] - 0.1 and j in ctrl.index and pr.at[j, "14_xMins"] > 20 and cnt[e["team"]] < 3]
    cands.sort(reverse=True); print(f"  {o['web_name']} ({cur_cost[out]}):", [(el[j]['web_name'], tm[el[j]['team']], el[j]['now_cost']/10, round(x - ctrl[out], 2)) for x, j in cands[:3]])
