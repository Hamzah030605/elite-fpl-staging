"""Check named Wildcard squads against a fresh run's official data. Usage: check_squad.py RUN_DIR"""
import sys, json
from pathlib import Path
from collections import Counter
R = Path(sys.argv[1])
boot = json.load(open(R / "frozen/bootstrap-static.json"))["data"]; fz = json.load(open(R / "frozen/_freeze.json")); el = {e["id"]: e for e in boot["elements"]}
byn = {}
for i, e in el.items(): byn.setdefault(e["web_name"], []).append(i)
pid = lambda n: max(byn[n], key=lambda i: el[i]["minutes"])
tr = json.load(open(R / "frozen/entry_5804101_transfers.json")); tr = tr.get("data", tr) if isinstance(tr, dict) else tr
buy = {}
for t in sorted(tr, key=lambda t: t["time"]): buy[t["element_in"]] = t["element_in_cost"]
squad = fz["squad"]; BANK = round(float(fz["bank"]) * 10)
def sell(i):
    now = el[i]["now_cost"]; st = buy.get(i, now - el[i]["cost_change_start"]); return now if now <= st else st + (now - st) // 2
PLANS = {
 "S9 (recommended): XI Trafford; De Cuyper, Silva, Muharemović; Fernandes, Barnes, Wirtz, Groß, Gomez; Haaland, Calvert-Lewin; bench Kinsky, N.Jackson, Hume, O'Nien":
   (["Verbruggen", "Hill", "Gabriel", "Diop", "Thomas", "Tavernier", "Gibbs-White", "Evanilson"], ["Trafford", "Muharemović", "Silva", "Hume", "O'Nien", "Groß", "B.Fernandes", "N.Jackson"]),
 "S13 (Petrović instead of Kinsky)":
   (["Kinsky", "Verbruggen", "Hill", "Gabriel", "Diop", "Thomas", "Tavernier", "Gibbs-White", "Evanilson"], ["Petrović", "Trafford", "Muharemović", "Silva", "Hume", "O'Nien", "Groß", "B.Fernandes", "N.Jackson"]),
 "H5 keep Hill (control-built)":
   (["Kinsky", "Verbruggen", "Diop", "Thomas", "Gabriel", "Tavernier", "Gibbs-White", "Evanilson"], ["Trafford", "Silva", "Groß", "B.Fernandes", "Tzolakis", "Muharemović", "Thomas-Asante", "O'Nien"]),
 "W5 seven transfers (keeps Hill and Kinsky)":
   (["Verbruggen", "Diop", "Thomas", "Gabriel", "Tavernier", "Gibbs-White", "Evanilson"], ["Trafford", "Silva", "Groß", "B.Fernandes", "Muharemović", "Hume", "Thomas-Asante"]),
 "G5 keep Gabriel (control-built)":
   (["Verbruggen", "Diop", "Thomas", "Hill", "Tavernier", "Gibbs-White", "Evanilson"], ["Tzolakis", "Silva", "Groß", "B.Fernandes", "Hume", "Thomas-Asante", "O'Nien"]),
 "N5 no Fernandes (keeps Gabriel, Gibbs-White)":
   (["Kinsky", "Verbruggen", "Diop", "Thomas", "Hill", "Tavernier", "Evanilson"], ["Trafford", "Silva", "Groß", "Tzolakis", "N.Jackson", "Bogle", "Hume"]),
 "S1 (verified fallback)":
   (["Verbruggen", "Kinsky", "Gabriel", "Hill", "Thomas", "Diop", "Gibbs-White", "Tavernier", "Evanilson"], ["Trafford", "Tzolakis", "Silva", "Muharemović", "Jacquet", "Hume", "B.Fernandes", "Groß", "Delap"]),
}
print(f"official data fetched {fz['captured_at'][:19]} UTC | deadline {fz['deadline']} | bank £{fz['bank']}m | free transfers {fz['free_transfers']} | squad verified {fz['squad_verified']}")
for n, (outs, ins) in PLANS.items():
    o = [pid(x) for x in outs]; i_ = [pid(x) for x in ins]
    assert all(x in squad for x in o), "an outgoing player is not in your squad"
    new = [x for x in squad if x not in o] + i_
    funds = BANK + sum(sell(x) for x in o); cost = sum(el[x]["now_cost"] for x in i_)
    shape = Counter(el[x]["element_type"] for x in new); clubs = Counter(el[x]["team"] for x in new)
    bad = [(el[x]["web_name"], el[x]["status"], el[x].get("chance_of_playing_next_round"), el[x]["news"]) for x in new if el[x]["status"] != "a" or (el[x].get("chance_of_playing_next_round") not in (None, 100))]
    print(f"\n{n}\n  sells: " + ", ".join(f"{el[x]['web_name']} {sell(x) / 10:.1f}" for x in o) + f"  (funds £{funds / 10:.1f}m incl. bank)\n  buys : " + ", ".join(f"{el[x]['web_name']} {el[x]['now_cost'] / 10:.1f}" for x in i_) + f"  (cost £{cost / 10:.1f}m)")
    print(f"  bank after £{(funds - cost) / 10:.1f}m -> {'LEGAL' if funds >= cost and len(set(new)) == 15 and [shape[k] for k in (1, 2, 3, 4)] == [2, 5, 5, 3] and max(clubs.values()) <= 3 else 'NOT LEGAL'} | shape {[shape[k] for k in (1, 2, 3, 4)]} | max per club {max(clubs.values())} | any flag among the 15: {bad or 'none'}")
