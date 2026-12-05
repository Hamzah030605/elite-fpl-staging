import json, sys
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "alt.py")).read().split("A = [385")[0])
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import autosub as a
EV, NJ = 79, 166; tmn = {t["id"]: t["short_name"] for t in boot["teams"]}
for i in (EV, NJ):
    e = el[i]; print(f"{e['first_name']} {e['second_name']} ({e['web_name']}) {tmn[e['team']]} FWD now {e['now_cost']/10} selling {sell.get(i, '-')} owned {e['selected_by_percent']}% status {e['status']} chance {e['chance_of_playing_next_round']} news '{e['news']}' | season {e['total_points']} pts {e['minutes']} min goals {e['goals_scored']} assists {e['assists']} xG {e['expected_goals']} xA {e['expected_assists']} xGI {e['expected_goal_involvements']} bonus {e['bonus']} | form {e['form']} | pen order {e['penalties_order']} corners {e['corners_and_indirect_freekicks_order']}")
fx = client.fixtures(); 
print("\nFixtures and saved forecasts (control | structural | ridge) per gameweek:")
print(f"{'GW':>3s} | {'Evanilson':36s} | {'N.Jackson':36s}")
for gw in range(14, 20):
    row = []
    for i in (EV, NJ):
        t = el[i]["team"]; opp = [(f["team_a"] if f["team_h"] == t else f["team_h"], f["team_h"] == t, f["team_h_difficulty"] if f["team_h"] == t else f["team_a_difficulty"]) for f in fx if f["event"] == gw and t in (f["team_h"], f["team_a"])]
        o = ", ".join(f"{tmn[x]}({'H' if h else 'A'}) d{d}" for x, h, d in opp) or "blank"
        row.append(f"{o:14s} {pr.at[i, f'{gw}_Pts']:.2f}|{pr.at[i, f'{gw}_Pts_struct']:.2f}|{pr.at[i, f'{gw}_Pts_ridge']:.2f} xM{pr.at[i, f'{gw}_xMins']:.0f}")
    print(f"{gw:>3d} | {row[0]:36s} | {row[1]:36s}")
for lab, col in (("control", "_Pts"), ("structural", "_Pts_struct"), ("ridge", "_Pts_ridge")):
    print(f"sum GW14-19 {lab:10s} Evanilson {sum(pr.at[EV, f'{g}{col}'] for g in range(14,20)):.2f}  N.Jackson {sum(pr.at[NJ, f'{g}{col}'] for g in range(14,20)):.2f}")
print("\nLast 6 played gameweeks (minutes, pts, goals, assists, xGI):")
summ = client.element_summaries([EV, NJ])
for i in (EV, NJ):
    h = summ[i]["history"][-6:]; print(f"  {el[i]['web_name']:10s}", [(r["round"], r["minutes"], r["total_points"], r["goals_scored"], r["assists"], round(float(r["expected_goal_involvements"]), 2)) for r in h], "| last6 pts", sum(r["total_points"] for r in h), "xGI", round(sum(float(r['expected_goal_involvements']) for r in h), 2))
V = json.load(open("docs/v8/stage8/gw14_final_configs.json"))["V"]["config"]; Vids = V["xi_ids"] + V["bench_ids"]
swap = [EV if i == NJ else i for i in Vids]
print("\nFinal squad V with N.Jackson replaced by Evanilson (nothing else changed): cost", round(cost(swap), 1), "slack", round(budget - cost(swap), 1))
state0 = state; res = {}
def evaluate(label, ids):
    row = {"cost": round(cost(ids), 1)}
    for en in ("control", "D4", "avg(ctrl,D4)", "structural", "ridge"): row[f"plain_{en}"] = round(best_xi(ids, ENG[en])[0], 2)
    for scale in (1.0, 0.5):
        a.SENS = scale
        for eng in ("control", "D4"):
            b, P, cond = a.best_setup(ids, eng); row[f"sub_{eng}@{scale}"] = round(float(a.evaluate(b[1], b[2], b[3], b[4], P, cond, N=6000)[0]), 2)
    res[label] = row; print(f"{label:62s}", row, flush=True)
evaluate("V (N.Jackson)", Vids); evaluate("V with Evanilson instead of N.Jackson (0.7m unspent)", swap)
for en in ("avg(ctrl,D4)", "cons3(ctrl,D4,ridge)"):
    r, p = solve(ENG[en], locked=(EV,), secs=60); ids = list(p.lineup) + list(p.bench); evaluate(f"{en} optimum with Evanilson forced in (budget redeployed)", ids); res[f"{en} optimum with Evanilson forced in (budget redeployed)"]["changes_vs_V"] = {"in": [nm(i) for i in ids if i not in Vids], "out": [nm(i) for i in Vids if i not in ids]}; print("   changes vs V:", res[f"{en} optimum with Evanilson forced in (budget redeployed)"]["changes_vs_V"])
json.dump(res, open("docs/v8/stage8/gw14_evanilson_vs_jackson.json", "w"), indent=1, default=float)
