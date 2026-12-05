import json, datetime as dt
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.myteam import load_squad_state
client = FPLClient(); boot = client.bootstrap(force=True); state = load_squad_state(config.MANAGER_ID, client, boot, force=True)
el = {e["id"]: e for e in boot["elements"]}; tm = {t["id"]: t["short_name"] for t in boot["teams"]}
sell = {p.element: p.selling_price / 10 for p in state.picks}; budget = state.squad_value_sell / 10
print("now", dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC"), "| budget (selling values + bank) =", budget, "| bank", state.bank / 10, "| free transfers", getattr(state, "free_transfers", None), "| event", [e["id"] for e in boot["events"] if e.get("is_next")], [e["deadline_time"] for e in boot["events"] if e.get("is_next")])
J = json.load(open("docs/v8/stage8/gw14_alt_squads.json")); S = {x["label"].split(":")[0]: x for x in J["squads"] if "error" not in x}
want = {"A": S["A"], "G (S-avg, retains Gibbs-White)": S["S-avg"], "V (S-cons3, retains Verbruggen)": S["S-cons3"], "S-ctrl": S["S-ctrl"], "S-D4": S["S-D4"]}
cost = lambda ids: sum(sell[i] if i in sell else el[i]["now_cost"] / 10 for i in ids)
for lab, x in want.items():
    ids = x["ids"]; c = cost(ids)
    print(f"\n{lab}: cost now {c:.1f} vs budget {budget:.1f} -> slack {budget - c:+.1f} (cost at 01:17 was {x['cost']})")
    flag = [(el[i]["web_name"], el[i]["status"], el[i]["chance_of_playing_next_round"], el[i]["news"][:60]) for i in ids if el[i]["status"] != "a" or el[i]["chance_of_playing_next_round"] not in (None, 100) or el[i]["news"]]
    print("   flags:", flag if flag else "none")
    moved = [(el[i]["web_name"], el[i]["cost_change_event"]) for i in ids if el[i]["cost_change_event"]]
    print("   price changes this GW:", moved if moved else "none")
print("\nPlayers in the squads that you own: selling vs now:", {el[i]["web_name"]: (sell[i], el[i]["now_cost"] / 10) for i in sell})
