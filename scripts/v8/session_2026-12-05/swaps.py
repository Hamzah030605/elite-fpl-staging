import itertools, json, sys
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "alt.py")).read().split("A = [385")[0])
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import autosub as a
V = json.load(open("docs/v8/stage8/gw14_final_configs.json"))["V"]["config"]; Vids = V["xi_ids"] + V["bench_ids"]
cons = ENG["cons3(ctrl,D4,ridge)"]; avg = ENG["avg(ctrl,D4)"]
chg = lambda i: sell[i] if i in sell else el[i]["now_cost"] / 10
ok = lambda j: el[j]["status"] == "a" and el[j]["chance_of_playing_next_round"] in (None, 100) and j in pr.index
club = lambda ids: __import__("collections").Counter(el[i]["team"] for i in ids)
def plain(ids): return best_xi(ids, cons)[0] + best_xi(ids, avg)[0]
base = plain(Vids); singles = []
for out in Vids:
    for j in idx:
        if j in Vids or pos[j] != pos[out] or not ok(j): continue
        new = [j if i == out else i for i in Vids]
        if club(new)[el[j]["team"]] > 3: continue
        save = round(chg(out) - chg(j), 1)
        if save <= 0: continue
        singles.append((plain(new) - base, save, out, j))
singles.sort(key=lambda t: -t[0]); print("singles evaluated", len(singles))
res = {}
for need in (0.1, 0.2, 0.3, 0.6):
    cands = []
    for d, s, o, j in singles:
        if s >= need - 1e-9: cands.append((d, [(o, j)], s))
    top = [x for x in singles if x[0] > -1.5][:70]
    for (d1, s1, o1, j1), (d2, s2, o2, j2) in itertools.combinations(top, 2):
        if o1 == o2 or j1 == j2 or s1 + s2 < need - 1e-9: continue
        new = [j1 if i == o1 else (j2 if i == o2 else i) for i in Vids]
        if club(new)[el[j1]["team"]] > 3 or club(new)[el[j2]["team"]] > 3: continue
        cands.append((plain(new) - base, [(o1, j1), (o2, j2)], round(s1 + s2, 1)))
    cands.sort(key=lambda t: -t[0]); seen = set(); shortlist = []
    for d, sw, s in cands:
        key = tuple(sorted(sw)); 
        if key in seen: continue
        seen.add(key); shortlist.append((d, sw, s))
        if len(shortlist) == 6: break
    best = None
    for d, sw, s in shortlist:
        ids = list(Vids)
        for o, j in sw: ids[ids.index(o)] = j
        row = {"swaps": [f"{nm(o)} ({chg(o):.1f}) -> {nm(j)} ({chg(j):.1f}, {tm_ if (tm_:=boot['teams'][el[j]['team']-1]['short_name']) else ''})" for o, j in sw], "saving": s, "cost": round(cost(ids), 1), "plain_cons3_avg_delta": round(d / 2, 2), "ids": [int(i) for i in ids]}
        for scale in (1.0, 0.5):
            a.SENS = scale
            for eng in ("control", "D4"):
                b, P, cond = a.best_setup(ids, eng); row[f"{eng}@{scale}"] = round(float(a.evaluate(b[1], b[2], b[3], b[4], P, cond, N=6000)[0]), 2)
                if scale == 1.0 and eng == "control": row["bench"] = [nm(i) for i in b[2]]; row["xi"] = [nm(i) for i in b[1]]; row["cap"] = nm(b[3])
        row["score"] = (row["control@1.0"] + row["D4@1.0"]) / 2; row["score_half"] = (row["control@0.5"] + row["D4@0.5"]) / 2
        if best is None or row["score"] > best["score"]: best = row
    res[str(need)] = best; print(f"\nshort by {need}:", {k: v for k, v in best.items() if k not in ("ids", "xi")}, flush=True)
b0 = {}
for scale in (1.0, 0.5):
    a.SENS = scale
    for eng in ("control", "D4"):
        b, P, cond = a.best_setup(Vids, eng); b0[f"{eng}@{scale}"] = round(float(a.evaluate(b[1], b[2], b[3], b[4], P, cond, N=6000)[0]), 2)
print("\nV reference:", b0, "| mean(control,D4) full", (b0["control@1.0"] + b0["D4@1.0"]) / 2, "half", (b0["control@0.5"] + b0["D4@0.5"]) / 2)
json.dump({"V": b0, "ladder": res}, open("docs/v8/stage8/gw14_min_swap_fallbacks.json", "w"), indent=1, default=float)
