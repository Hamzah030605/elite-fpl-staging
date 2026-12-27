"""Player profiles for the GW17 decision (read-only). Usage: prof.py name1 name2 ... | --wc (all nine pairs + retained)"""
import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from common import *

fix = json.load(open(RUN / "frozen/fixtures.json")); fix = fix.get("data", fix) if isinstance(fix, dict) else fix
ES = {}
def summ(i):
    if i not in ES:
        try: ES[i] = json.load(open(RUN / f"frozen/element-summary_{i}.json")).get("data", {})
        except OSError: ES[i] = {}
    return ES[i]
def fixtures_of(i, a=17, b=22):
    t = el[i]["team"]; out = []
    for g in range(a, b + 1):
        fs = [f for f in fix if f["event"] == g and t in (f["team_h"], f["team_a"])]
        out.append("/".join(f"{teams[f['team_a'] if f['team_h'] == t else f['team_h']]}({'H' if f['team_h'] == t else 'A'}){f['team_h_difficulty'] if f['team_h'] == t else f['team_a_difficulty']}" for f in fs) or "blank")
    return out
def last_n(i, n=6):
    h = [x for x in summ(i).get("history", []) if x["minutes"] > 0][-n:]
    if not h: return None
    return dict(games=len(h), mins=sum(x["minutes"] for x in h), pts=sum(x["total_points"] for x in h), g=sum(x["goals_scored"] for x in h), a=sum(x["assists"] for x in h),
                xg=sum(float(x["expected_goals"]) for x in h), xa=sum(float(x["expected_assists"]) for x in h), bonus=sum(x["bonus"] for x in h), cs=sum(x["clean_sheets"] for x in h), pts_list=[x["total_points"] for x in h])
def prof(i, tag=""):
    e = el[i]; L = last_n(i); allh = [x for x in summ(i).get("history", [])]
    m90 = max(1, e["minutes"]) / 90
    row = dict(name=e["web_name"], pos=pos[e["element_type"]], club=teams[e["team"]], price=e["now_cost"] / 10, sells=(sell[i] / 10 if i in sell else None), own=float(e["selected_by_percent"]), form=float(e["form"]), ppg=float(e["points_per_game"]),
               pts=e["total_points"], mins=e["minutes"], starts=e["starts"], gms=len(allh), minshare=round(e["minutes"] / max(1, 90 * len(allh)), 2),
               xg90=round(float(e["expected_goals"]) / m90, 2), xa90=round(float(e["expected_assists"]) / m90, 2), xgi90=round(float(e["expected_goal_involvements"]) / m90, 2), xgc90=round(float(e["expected_goals_conceded"]) / m90, 2),
               cs90=round(e["clean_sheets"] / m90, 2), goals=e["goals_scored"], assists=e["assists"], bonus=e["bonus"], dc90=e.get("defensive_contribution_per_90"), saves90=e.get("saves_per_90"),
               pens=e.get("penalties_order"), corners=e.get("corners_and_indirect_freekicks_order"), dfk=e.get("direct_freekicks_order"), status=e["status"], chance=e.get("chance_of_playing_next_round"), news=(e["news"] or "")[:40],
               net_tr=e["transfers_in_event"] - e["transfers_out_event"], chg_pct=e.get("price_change_percent"), proj=[p["projected_percent"] for p in e.get("price_change_projections", [])][:3])
    if L: row.update(l6_pts=L["pts"], l6_mins=L["mins"], l6_g=L["g"], l6_a=L["a"], l6_xgi=round(L["xg"] + L["xa"], 2), l6_bonus=L["bonus"], l6_list=L["pts_list"])
    for tag_, eng in (("ctrl", "control"), ("d4", "d4"), ("ridge", "ridge")):
        row[f"xp17_{tag_}"] = round(xv(eng, i, 17), 2)
    row["xp17_7"] = round(np.mean([xv(k, i, 17) for k in ENG]), 2)  # all 7 for GW17 (d6 differs only here)
    row["xp17_21_7"] = round(sum(np.mean([xv(k, i, t) for k in models_for(17, 21)]) for t in R(17, 21)), 2)  # 6 natively complete models
    row["xp17_21_ctrl"] = round(sum(xv("control", i, t) for t in R(17, 21)), 2)
    row["xp22_26_4"] = round(sum(np.mean([xv(k, i, t) for k in models_for(17, 27)]) for t in R(22, 26)), 2)
    row["xp17_26_4"] = round(sum(np.mean([xv(k, i, t) for k in models_for(17, 27)]) for t in R(17, 26)), 2)
    row["xmins17_21"] = round(np.mean([xm[(i, t)] for t in R(17, 21)]), 0)
    row["xp_per_m"] = round(row["xp17_26_4"] / row["price"], 2)
    row["fixtures"] = fixtures_of(i)
    row["tag"] = tag
    return row
def show(rows, title):
    print("\n" + "=" * 130 + f"\n{title}\n" + "=" * 130)
    for r in rows:
        print(f"{r['name']:13s} {r['pos']} {r['club']} £{r['price']:.1f}" + (f" (sells £{r['sells']:.1f})" if r["sells"] else "") + f" own {r['own']:.1f}% form {r['form']} ppg {r['ppg']} pts {r['pts']} | mins {r['mins']} starts {r['starts']}/{r['gms']} share {r['minshare']} | {r['status']} {r['chance']} {r['news']}")
        print(f"     per90: xG {r['xg90']} xA {r['xa90']} xGI {r['xgi90']} xGC {r['xgc90']} CS {r['cs90']} dc {r['dc90']} saves {r['saves90']} | G{r['goals']} A{r['assists']} bonus {r['bonus']} | set pieces: pen {r['pens']} corner {r['corners']} dfk {r['dfk']}")
        if "l6_pts" in r: print(f"     last 6 played: {r['l6_pts']} pts {r['l6_list']} mins {r['l6_mins']} G{r['l6_g']} A{r['l6_a']} xGI {r['l6_xgi']} bonus {r['l6_bonus']}")
        print(f"     xP GW17: control {r['xp17_ctrl']} d4 {r['xp17_d4']} ridge {r['xp17_ridge']} mean7 {r['xp17_7']} | GW17-21: 6-model {r['xp17_21_7']} (control {r['xp17_21_ctrl']}) | GW22-26 (control/struct/ridge) {r['xp22_26_4']} | GW17-26 {r['xp17_26_4']} ({r['xp_per_m']} per £m) | xmins {r['xmins17_21']:.0f}")
        print(f"     fixtures GW17-22 (difficulty): {' '.join(r['fixtures'])} | net transfers this GW {r['net_tr']:+,} | price-change progress {r['chg_pct']}% projected {r['proj']}")
if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--wc":
        a = rec["action"]["transfers"]
        for t in a:
            show([prof(t["out_id"], "OUT"), prof(t["in_id"], "IN")], f"{t['out']} (sells £{t['out_price']}m) -> {t['in']} (£{t['in_price']}m)")
        kept = [i for i in squad if i not in {t["out_id"] for t in a}]
        show([prof(i, "KEPT") for i in kept], "RETAINED")
    else:
        show([prof(pid(n)) for n in args], "requested")
