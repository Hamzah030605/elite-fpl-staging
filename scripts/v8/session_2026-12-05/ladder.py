import dataclasses, json, os, sys
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "alt.py")).read().split("A = [385")[0])
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import autosub as a
state0 = state; V = json.load(open("docs/v8/stage8/gw14_final_configs.json"))["V"]["config"]; Vids = V["xi_ids"] + V["bench_ids"]
cons3 = ENG["cons3(ctrl,D4,ridge)"]; rows = {"V (buffer 0.0)": Vids}
for k in (1, 2, 3, 6):
    state = dataclasses.replace(state0, bank=state0.bank - k, squad_value_sell=state0.squad_value_sell - k)
    try:
        r, p = solve(cons3, secs=60); ids = list(p.lineup) + list(p.bench); rows[f"cons3 optimum with budget {budget - k/10:.1f} (short by {k/10:.1f})"] = ids
    except Exception as e: print("failed", k, str(e)[:100])
state = state0
out = {}
for lab, ids in rows.items():
    row = {"cost": round(cost(ids), 1), "slack": round(budget - cost(ids), 1), "in_vs_V": [nm(i) for i in ids if i not in Vids], "out_vs_V": [nm(i) for i in Vids if i not in ids]}
    for scale in (1.0, 0.5):
        a.SENS = scale
        for eng in ("control", "D4"):
            best, P, cond = a.best_setup(ids, eng); r_ = a.evaluate(best[1], best[2], best[3], best[4], P, cond, N=6000); row[f"{eng}@{scale}"] = round(float(r_[0]), 2)
            if scale == 1.0 and eng == "control": row["xi"] = [nm(i) for i in best[1]]; row["bench"] = [nm(i) for i in best[2]]; row["ids"] = [int(i) for i in ids]
    for en in ("control", "D4", "avg(ctrl,D4)"): row[f"plain_{en}"] = round(best_xi(ids, ENG[en])[0], 2)
    out[lab] = row; print(lab, {k: v for k, v in row.items() if k not in ("xi", "ids")}, flush=True)
json.dump(out, open("docs/v8/stage8/gw14_budget_ladder.json", "w"), indent=1, default=float)
