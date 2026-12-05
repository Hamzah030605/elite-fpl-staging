import json, numpy as np, pandas as pd
T = "/Users/malikyousufadem/elite-fpl-ledger-gw14-tonight/"
pr = pd.read_parquet(T + "predeadline/GW14/last_good/production/projections.parquet").set_index("player_id")
pl = pd.read_parquet(T + "predeadline/GW14/last_good/production/players.parquet"); pl = pl.set_index("id") if "id" in pl.columns else pl; pos = pl["element_type"].to_dict()
nm = pl["web_name"].to_dict()
FORM = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]
def week_xp(ids, gw):
    v = pr[f"{gw}_Pts"].astype(float).fillna(0); by = {t: sorted([i for i in ids if pos[i] == t], key=lambda i: -v[i]) for t in (1, 2, 3, 4)}; best = 0
    for d, m, f in FORM:
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f: continue
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]; best = max(best, sum(v[i] for i in xi) + max(v[i] for i in xi))
    return best
H = {"control": json.load(open("docs/v7/stage7/h2_20261204T233926Z_final.json")), "control_evening": json.load(open("docs/v7/stage7/h2_20261204T214317Z.json")), "D4": json.load(open("docs/v7/stage7/h2_20261205T004927Z_frozen_d4.json"))}
plans = {}
for eng, j in H.items():
    for a, r in j["actions"].items():
        b = r["best"]; w = b["weeks"]
        if "xi_ids" not in w[-1]: plans[(eng, a)] = {"obj": b["objective"], "sched": b["schedule"], "weeks": [], "end": None, "ft_end": None, "itb": 0}; continue
        end = w[-1]["xi_ids"] + w[-1]["bench_ids"]
        plans[(eng, a)] = {"obj": b["objective"], "sched": b["schedule"], "weeks": [(x["gw"], x["chip"], x["xp_lineup"]) for x in w], "end": sorted(end), "ft_end": w[-1]["free_transfers"], "itb": w[-1]["itb_after"]}
for k, v in plans.items():
    if v["end"] is None: print(k, "| obj %.2f" % v["obj"], "| sched", v["sched"], "| (older file: no per-week plan, end squad not stored)"); continue
    v["gw20_24"] = [round(week_xp(v["end"], g), 2) for g in range(20, 25)]
    print(k, "| obj %.2f" % v["obj"], "| sched", v["sched"], "| FT at GW19", v["ft_end"], "| itb", round(v["itb"], 1), "| end squad size", len(v["end"]))
    print("     weekly lineup xp GW14-19:", [(g, c, round(x, 2)) for g, c, x in v["weeks"]], "sum %.2f" % sum(x for _, _, x in v["weeks"]))
    print("     end-of-GW19 squad held fixed, GW20-24 best XI+captain (control forecasts, no transfers/chips):", v["gw20_24"], "sum %.2f" % sum(v["gw20_24"]))
print("\nSame end-of-GW19 squad? control FH vs none:", plans[("control", "fh")]["end"] == plans[("control", "none")]["end"], "| D4 FH vs none:", plans[("D4", "fh")]["end"] == plans[("D4", "none")]["end"])
for e, a in (("D4", "wc"),):
    print(f"{e} WC14 end squad vs FH-first end squad: players only in WC14 squad:", [nm[i] for i in plans[(e, a)]["end"] if i not in plans[("control" if e != "D4" else "D4", "fh")]["end"]], "| only in FH-first:", [nm[i] for i in plans[("control" if e != "D4" else "D4", "fh")]["end"] if i not in plans[(e, a)]["end"]])
json.dump({str(k): v for k, v in plans.items()}, open("docs/v8/stage8/gw14_horizon_plans.json", "w"), indent=1, default=float)
