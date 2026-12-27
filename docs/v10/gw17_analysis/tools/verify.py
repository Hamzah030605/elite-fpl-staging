"""Verification of a fresh engine run against the baseline run: data time, price moves, flags, recommendation, legality of the baseline plan under the new prices.
Usage: verify.py BASELINE_RUN_DIR NEW_RUN_DIR"""
import sys, json
from pathlib import Path
from collections import Counter
B, N_ = Path(sys.argv[1]), Path(sys.argv[2])
def load(r):
    boot = json.load(open(r / "frozen/bootstrap-static.json"))["data"]; fz = json.load(open(r / "frozen/_freeze.json")); rec = json.load(open(r / "recommendation.json"))
    return boot, fz, rec
bb, bf, br = load(B); nb, nf, nr = load(N_)
bel = {e["id"]: e for e in bb["elements"]}; nel = {e["id"]: e for e in nb["elements"]}
print(f"baseline data {bf['captured_at'][:19]} | new data {nf['captured_at'][:19]} | deadline {nf['deadline']} | new run status {nr['status']} | bank now £{nf['bank']}m FT {nf['free_transfers']} | squad verified {nf['squad_verified']}")
plan_in = [t["in_id"] for t in br["action"]["transfers"]]; plan_out = [t["out_id"] for t in br["action"]["transfers"]]
squad = bf["squad"]; nsquad = nf["squad"]
print("squad unchanged:", sorted(squad) == sorted(nsquad), "| bank", bf["bank"], "->", nf["bank"], "| FT", bf["free_transfers"], "->", nf["free_transfers"])
print("\nPRICE CHANGES since the baseline (all players in the squad, in the baseline plan, or among the top-owned/most-transferred):")
moved = []
for i, e in nel.items():
    o = bel.get(i)
    if o and o["now_cost"] != e["now_cost"]: moved.append((i, o["now_cost"], e["now_cost"]))
print(f"  {len(moved)} players changed price overall")
rel = set(squad) | set(plan_in) | set(plan_out)
for i, o, n in sorted(moved, key=lambda x: x[0]):
    if i in rel: print(f"  {'IN ' if i in plan_in else 'OUT' if i in plan_out else 'OWN'} {nel[i]['web_name']:13s} £{o / 10:.1f} -> £{n / 10:.1f}")
if not any(i in rel for i, _, _ in moved): print("  none of the squad or plan players moved")
print("\nFLAGS / NEWS on squad and plan players (changes since the baseline):")
for i in sorted(rel):
    o, n = bel[i], nel[i]
    if (o["status"], o.get("chance_of_playing_next_round"), o["news"]) != (n["status"], n.get("chance_of_playing_next_round"), n["news"]): print(f"  CHANGED {n['web_name']}: {o['status']}/{o.get('chance_of_playing_next_round')} '{o['news']}' -> {n['status']}/{n.get('chance_of_playing_next_round')} '{n['news']}'")
flags = [(nel[i]["web_name"], nel[i]["status"], nel[i].get("chance_of_playing_next_round"), nel[i]["news"]) for i in rel if nel[i]["status"] != "a" or (nel[i].get("chance_of_playing_next_round") or 100) < 100]
print("  currently flagged among them:", flags or "none")
print("\nNEW RECOMMENDATION vs BASELINE")
def sig(rec): return (rec["action"]["chip"], tuple(sorted((t["out"], t["in"]) for t in rec["action"]["transfers"])))
print("  baseline:", br["action"]["chip"], [f"{t['out']}>{t['in']}" for t in br["action"]["transfers"]], "bank after", br["bank_after"], "| confidence", br["confidence"])
print("  new     :", nr["action"]["chip"], [f"{t['out']}>{t['in']}" for t in nr["action"]["transfers"]], "bank after", nr["bank_after"], "| confidence", nr["confidence"])
print("  SAME ACTION:", sig(br) == sig(nr))
if sig(br) != sig(nr):
    a = {(t["out"], t["in"]) for t in br["action"]["transfers"]}; b = {(t["out"], t["in"]) for t in nr["action"]["transfers"]}
    print("  only in baseline:", sorted(a - b)); print("  only in new:", sorted(b - a))
print("  new team:", nr["team"] if isinstance(nr["team"], dict) else "")
print("  legality (engine):", nr["legality"])
# the baseline plan under the new prices, by my own arithmetic
buy = {}
tr = json.load(open(N_ / "frozen/entry_5804101_transfers.json")); tr = tr.get("data", tr) if isinstance(tr, dict) else tr
for t in sorted(tr, key=lambda t: t["time"]): buy[t["element_in"]] = t["element_in_cost"]
def sell(i):
    now = nel[i]["now_cost"]; st = buy.get(i, now - nel[i]["cost_change_start"]); return now if now <= st else st + (now - st) // 2
funds = round(float(nf["bank"]) * 10) + sum(sell(i) for i in plan_out); cost = sum(nel[i]["now_cost"] for i in plan_in)
newsq = [i for i in nsquad if i not in plan_out] + plan_in
teams = Counter(nel[i]["team"] for i in newsq); shape = Counter(nel[i]["element_type"] for i in newsq)
print(f"\nBASELINE PLAN under the NEW prices: funds £{funds / 10:.1f}m, cost £{cost / 10:.1f}m, bank after £{(funds - cost) / 10:.1f}m -> {'AFFORDABLE' if funds >= cost else 'NOT AFFORDABLE'}; squad shape {[shape[k] for k in (1, 2, 3, 4)]}, max per club {max(teams.values())}, unavailable incoming: {[nel[i]['web_name'] for i in plan_in if nel[i]['status'] in ('u', 'n', 's')] or 'none'}")
print("  selling prices now:", {nel[i]["web_name"]: round(sell(i) / 10, 1) for i in plan_out})
print("  buying prices now :", {nel[i]["web_name"]: round(nel[i]["now_cost"] / 10, 1) for i in plan_in})
print("\nPRICE PRESSURE on the plan players (FPL's own projections for the next change):")
for i in plan_in + plan_out:
    e = nel[i]; print(f"  {'IN ' if i in plan_in else 'OUT'} {e['web_name']:13s} £{e['now_cost'] / 10:.1f} progress {e.get('price_change_percent')}% -> {[p['projected_percent'] for p in e.get('price_change_projections', [])][:2]}  net transfers this GW {e['transfers_in_event'] - e['transfers_out_event']:+,}")
