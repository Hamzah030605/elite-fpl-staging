"""Item 6: every credible alternative for Trafford, Tzolakis, Jacquet, Hume, Delap inside the published squad (others fixed). Static, BB19, GW17-26 (control/struct/ridge); substitution-aware exact for the screened shortlist."""
import sys
ARGS = sys.argv[1:]
import final_squads as FS
from common import *
import pw
from elitefpl.decision.evalx import week_value
es = FS.es; M3 = FS.M3
BASE = FS.SQ["S9 control-built (fallback)"]["ids"]
SLOTS = ["Kinsky", "N.Jackson", "O'Nien", "Hume", "Trafford"]
def squad_cost_ok(new_ids):
    buys = sum(el[i]["now_cost"] for i in new_ids if i not in squad); sold = sum(sell[i] for i in squad if i not in new_ids)
    return BANK + sold - buys >= 0 and max(Counter(el[i]["team"] for i in new_ids).values()) <= 3 and len(set(new_ids)) == 15
def pure_screen(ids):
    return np.mean([sum(week_value(list(ids), es.vec(m, t), es.pos, "bb" if t == 19 else None) for t in range(17, 27)) for m in M3])
def main():
    X = {nm(i): i for i in BASE}
    cands = {}; jobs = []
    for s in SLOTS:
        x = pid(s) if s in byname and pid(s) in BASE else X[s]; ty = el[x]["element_type"]
        pool = [i for i, e in el.items() if e["element_type"] == ty and i not in BASE and e["status"] in ("a",) and (e.get("chance_of_playing_next_round") in (None, 100)) and e["minutes"] >= 400]
        rows = []
        for y in pool:
            new = tuple(sorted([i for i in BASE if i != x] + [y]))
            if not squad_cost_ok(new): continue
            rows.append((pure_screen(new), y, new))
        rows.sort(reverse=True); keep = rows[:6]
        for extra in (pid("Tzolakis"), pid("Delap"), pid("Jacquet"), pid("Petrović"), pid("Thomas-Asante")):   # the solver's own alternatives
            if el[extra]["element_type"] == ty and extra not in [r[1] for r in keep]:
                new = tuple(sorted([i for i in BASE if i != x] + [extra]))
                if squad_cost_ok(new): keep.append((pure_screen(new), extra, new))
        cands[s] = (x, keep); jobs += [j for _, _, new in keep for j in FS.jobs_for(new) if j[6] == 0.0 and j[5] == 0 and j[2] in M3 and j[3] in (1.0, 0.5)]
        jobs += [j for j in FS.jobs_for(BASE) if j[6] == 0.0 and j[5] == 0 and j[2] in M3]
    jobs += [(tuple(sorted(new)), None, e, s_, 19, 0, 0.0) for _, (x, keep) in cands.items() for _, _, new in keep for e in M3 for s_ in (1.0, 0.5)]
    jobs += [(BASE, None, e, s_, 19, 0, 0.0) for e in M3 for s_ in (1.0, 0.5)]
    print(len(set(jobs)), "evaluations", flush=True)
    cache = pw.run(jobs, workers=3)
    def sub(ids, ts):
        return float(np.mean([np.mean([sum(pw.val(cache, ids, "bb" if t == 19 else None, m, s_, t) for t in ts) for s_ in (1.0, 0.5)]) for m in M3]))
    def nb(ids): return float(np.mean([pw.val(cache, ids, "bb", m, s_, 19) - pw.val(cache, ids, None, m, s_, 19) for m in M3 for s_ in (1.0, 0.5)]))
    b17, b26, bnb = sub(BASE, list(range(17, 22))), sub(BASE, list(range(17, 27))), nb(BASE)
    print(f"BASE (S9 squad): sub-aware 17-21 {b17:.2f}, 17-26 {b26:.2f}, net BB19 {bnb:.2f}")
    for s, (x, keep) in cands.items():
        print("\n" + "=" * 150 + f"\nSLOT {s}: {nm(x)} £{el[x]['now_cost'] / 10:.1f}m, xmins {xm[(x, 17)]:.0f}, starts {el[x]['starts']}/16, yellows {el[x]['yellow_cards']}, price progress {el[x].get('price_change_percent')}%, net transfers {el[x]['transfers_in_event'] - el[x]['transfers_out_event']:+,}")
        print(f"{'alternative':14s}{'club':>5s}{'£m':>6s}{'xmins':>6s}{'starts':>7s}{'yel':>4s}{'own%':>6s}{'netTr/GW':>10s}{'price dir':>10s}{'xP17-21':>8s}{'xP22-26':>8s}{'FDR22-26':>9s} | {'sub17-21':>9s}{'d17-21':>8s}{'sub17-26':>9s}{'d17-26':>8s}{'netBB19':>8s}{'dBB':>6s}")
        rowsout = []
        for sc, y, new in keep:
            e = el[y]; fdr = []
            import prof as PF
            fx = PF.fixtures_of(y, 22, 26); fd = [int(f[-1]) for f in fx if f != "blank" and f[-1].isdigit()]
            s17, s26 = sub(new, list(range(17, 22))), sub(new, list(range(17, 27)))
            rowsout.append((s26, y, e, s17, s26, nb(new), fd))
        rowsout.append((b26, x, el[x], b17, b26, bnb, []))
        for s26, y, e, s17, s26_, n_, fd in sorted(rowsout, key=lambda r: -r[0]):
            mark = " <- in squad" if y == x else ""
            dirn = "rising" if float(e.get("price_change_percent") or 0) > 50 else ("falling" if float(e.get("price_change_percent") or 0) < -30 else "flat")
            xp = lambda a, b, y=y: sum(np.mean([xv(k, y, t) for k in (models_for(17, 21) if b <= 21 else M3)]) for t in range(a, b + 1))
            print(f"{nm(y):14s}{teams[e['team']]:>5s}{e['now_cost'] / 10:6.1f}{xm[(y, 17)]:6.0f}{e['starts']:7d}{e['yellow_cards']:4d}{float(e['selected_by_percent']):6.1f}{e['transfers_in_event'] - e['transfers_out_event']:10,d}{dirn:>10s}{xp(17, 21):8.1f}{xp(22, 26):8.1f}{(np.mean(fd) if fd else float('nan')):9.1f} | {s17:9.2f}{s17 - b17:+8.2f}{s26_:9.2f}{s26_ - b26:+8.2f}{n_:8.2f}{n_ - bnb:+6.2f}{mark}")
if __name__ == "__main__":
    main()
