import json, datetime as dt
from collections import Counter
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.myteam import load_squad_state, selling_price
client = FPLClient(); boot = client.bootstrap(force=True); state = load_squad_state(config.MANAGER_ID, client, boot, force=True)
el = {e["id"]: e for e in boot["elements"]}; tm = {t["id"]: t["short_name"] for t in boot["teams"]}
print("checked", dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M:%S UTC"), "| next deadline", [e["deadline_time"] for e in boot["events"] if e.get("is_next")], "| warnings:", state.warnings)
print("GW19 deadline in bootstrap:", [e["deadline_time"] for e in boot["events"] if e["id"] == 19], "| GW20:", [e["deadline_time"] for e in boot["events"] if e["id"] == 20])
print("chip windows in bootstrap:", [(c["name"], c["start_event"], c["stop_event"]) for c in boot["chips"]]); print("rules:", {k: v for k, v in boot["game_config"]["rules"].items() if k in ("max_extra_free_transfers", "transfers_sell_on_fee", "squad_total_spend")})
print("chips used by entry:", [(c["name"], c["event"]) for c in client.entry_history(config.MANAGER_ID)["chips"]])
print("\nCURRENT SQUAD (derived purchase -> selling prices):")
cur = {p.element: p for p in state.picks}
for p in sorted(state.picks, key=lambda p: (p.element_type, p.element)): print(f"  {el[p.element]['web_name']:14s} purchase {p.purchase_price/10:5.1f}  now {p.now_cost/10:5.1f}  selling {p.selling_price/10:5.1f}  (check: rule gives {selling_price(p.purchase_price, p.now_cost)/10:.1f})")
print(f"  sum of selling prices {sum(p.selling_price for p in state.picks)/10:.1f} | bank {state.bank/10:.1f} (replayed {state.bank_replayed/10:.1f}) | budget = {state.squad_value_sell/10:.1f} | sum of now prices {sum(p.now_cost for p in state.picks)/10:.1f} | sum of purchase prices {sum(p.purchase_price for p in state.picks)/10:.1f}")
# validation of derived purchase prices against FPL's own recorded team value at the GW13 deadline
h = client.entry_history(config.MANAGER_ID)["current"]; last = h[-1]; print("\nOfficial history, last rows (event, value, bank, transfers, cost):", [(r["event"], r["value"], r["bank"], r["event_transfers"], r["event_transfers_cost"]) for r in h[-3:]])
summ = client.element_summaries(list(cur), force=False); ev = last["event"]; tot_sell = tot_mkt = 0
for eid, p in cur.items():
    rows = [r for r in summ[eid]["history"] if r["round"] == ev]; v13 = rows[-1]["value"] if rows else p.now_cost
    tot_sell += selling_price(p.purchase_price, v13); tot_mkt += v13
print(f"At GW{ev} prices: sum of derived selling prices {tot_sell/10:.1f} | sum of market prices {tot_mkt/10:.1f} | official 'value' {last['value']/10:.1f} (+bank {last['bank']/10:.1f}) -> official value matches {'SELLING' if abs(tot_sell-last['value'])<=0 else ('MARKET' if abs(tot_mkt-last['value'])<=0 else 'neither (diff selling %.1f, market %.1f)' % ((tot_sell-last['value'])/10, (tot_mkt-last['value'])/10)) } prices")
# the final squad
cfg = json.load(open("docs/v8/stage8/gw14_final_configs.json"))["V"]["config"]; ids = cfg["xi_ids"] + cfg["bench_ids"]
print("\nFINAL SQUAD V, exact arithmetic in tenths:")
tot = 0; tot_now = 0
for i in ids:
    e = el[i]; ch = cur[i].selling_price if i in cur else e["now_cost"]; tot += ch; tot_now += e["now_cost"]
    print(f"  {e['web_name']:14s} {tm[e['team']]:4s} now {e['now_cost']/10:5.1f}  {'RETAINED sell ' + format(cur[i].selling_price/10, '.1f') if i in cur else 'NEW buy at now':>20s}  charged {ch/10:5.1f}  running {tot/10:6.1f}")
print(f"  TOTAL charged {tot/10:.1f} vs budget {state.squad_value_sell/10:.1f} -> slack {(state.squad_value_sell-tot)/10:+.1f} | all at now prices {tot_now/10:.1f} | retained at purchase price: {sum((cur[i].purchase_price if i in cur else el[i]['now_cost']) for i in ids)/10:.1f}")
# free transfers: derived value and the manual trace
tr = client.entry_transfers(config.MANAGER_ID); by = Counter(t["event"] for t in tr)
print("\nFree transfers: derived for GW%d = %d (derived=%s) | transfers made by GW: %s" % (state.next_event, state.free_transfers, state.free_transfers_derived, dict(sorted(by.items()))))
print("history per GW (event, event_transfers, event_transfers_cost):", [(r["event"], r["event_transfers"], r["event_transfers_cost"]) for r in h])
