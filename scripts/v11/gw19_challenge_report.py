#!/usr/bin/env python3
"""Readable tables for the GW19 challenge solves. PYTHONPATH=src python scripts/v11/gw19_challenge_report.py <run_dir> <dir_with_ch_*.json> <group> [more groups]"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs/v10/gw18_math_audit"))
import audit_lib as AL  # noqa: E402
from audit_lib import World  # noqa: E402

run, D = Path(sys.argv[1]), Path(sys.argv[2])
w = World(run)
es, G0, el, nm = w.es, w.G0, w.el, w.name
buy = {i: e["now_cost"] / 10 for i, e in el.items()}
sell = {p.element: p.selling_price / 10 for p in w.state.picks}


def tr(wk):
    ins, outs = wk["in"], wk["out"]
    return (", ".join(f"{nm(i)} £{buy[i]:.1f}m" for i in ins) or "-") + "  <-  " + (", ".join(f"{nm(o)} £{sell.get(o, buy[o]):.1f}m" for o in outs) or "-")


def held(wk0, upto):
    ids = wk0["xi_ids"] + wk0["bench_ids"]
    return sum(AL.EV.week_value(ids, es.vec("control", g), es.pos) for g in range(G0 + 1, upto + 1)) if hasattr(AL.EV, "week_value") else float("nan")


def special(grp, res):
    """Group-specific summaries (break-even scale, engines, Wildcard timing, free-transfer value, tight-gap verification)."""
    base5 = next((r["pure"] for r in json.loads((D / "ch_reinvest.json").read_text()) if r["id"] == "R5|N|k0"), float("nan")) if (D / "ch_reinvest.json").exists() else float("nan")
    if grp == "scale":
        print("Each player's xP is multiplied by s in every gameweek; the optimiser then chooses freely (any transfers, up to one hit, Bench Boost forced). 'in' = the player is bought this week.")
        for pl, pid in (("Palmer", 154), ("Pedro", 165)):
            for h in (5, 1):
                rs = sorted([x for x in res if x["meta"].get("scale_player") == pl and x["meta"].get("h") == h and "weeks" in x], key=lambda x: list(x["meta"]["scale"].values())[0])
                first = next((list(x["meta"]["scale"].values())[0] for x in rs if pid in (x["weeks"][0]["xi_ids"] + x["weeks"][0]["bench_ids"])), None)
                print(f"  {pl} ({'GW19-23' if h == 5 else 'GW19 only'}): first chosen at s = {first}; " + "; ".join(f"x{list(x['meta']['scale'].values())[0]}: {'IN' if pid in (x['weeks'][0]['xi_ids'] + x['weeks'][0]['bench_ids']) else 'out'} ({x['pure']:.2f})" for x in rs))
    elif grp == "engines":
        by = {}
        for r in res:
            a = r["id"].split("|")
            by.setdefault(a[1], {})[a[2] + "|" + a[3]] = r
        print(f"{'engine':8s} {'roll 5wk':>9s} {'free k3':>8s} {'Palmer for Fernandes':>21s} {'Pedro k3':>9s}   (differences vs the roll under that engine's own forecast; ONE correlated error process, not independent corroboration)")
        for e, d in by.items():
            g = lambda k: d[k]["pure"] if k in d and "pure" in d[k] else float("nan")  # noqa: E731
            print(f"{e:8s} {g('free|k0'):9.2f} {g('free|k3') - g('free|k0'):+8.2f} {g('P sell F|k1') - g('free|k0'):+21.2f} {g('J free|k3') - g('free|k0'):+9.2f}")
    elif grp == "wc":
        print(f"Bench Boost GW19 + the fresh Wildcard at GW t, horizon GW19-23, pure points; no-Wildcard roll = {base5:.2f}")
        for r in sorted([x for x in res if "weeks" in x], key=lambda x: (x["meta"].get("wc") or 0, x["meta"]["k"])):
            print(f"  {r['id']:9s} {r['pure']:8.2f} ({r['pure'] - base5:+.2f}) gap {r.get('bound_gap_points') or 0:.2f}  GW19 in {[nm(i) for i in r['weeks'][0]['in']]} out {[nm(i) for i in r['weeks'][0]['out']]}  FT by week {[x['free_transfers'] for x in r['weeks']]}")
    elif grp == "ft":
        rs = sorted([x for x in res if "weeks" in x], key=lambda x: x["meta"]["k"])
        if not rs:
            print("No nine-week solve finished: " + "; ".join(sorted({x.get("error", "no result")[:110] for x in res})) + ". The free-transfer values quoted elsewhere come from the 31 December analysis run.")
            return
        b0 = rs[0]["pure"]
        print("Nine-week horizon (GW19-27), free optimum with exactly k transfers now (k = 4 takes one hit); pure expected points; solver bound gap in brackets (differences below it are unresolved)")
        for r in rs:
            print(f"  k={r['meta']['k']}: {r['pure']:8.2f} ({r['pure'] - b0:+.2f} vs rolling) [gap {r.get('bound_gap_points') or 0:.2f}]  FT at GW20 {r['weeks'][1]['free_transfers']}  in {[nm(i) for i in r['weeks'][0]['in']]}")
    elif grp == "tight":
        for r in res:
            if "weeks" in r:
                print(f"  {r['id']:16s} {r['pure']:8.2f} {r['optimality']} gap {r.get('bound_gap_points') or 0:.2f}")


for grp in sys.argv[3:]:
    f = D / f"ch_{grp}.json"
    if not f.exists():
        continue
    res = json.loads(f.read_text())
    if grp in ("scale", "engines", "wc", "ft", "tight"):
        print(f"\n===== {grp} =====")
        special(grp, res)
        continue
    rows = []
    for r in res:
        if "weeks" not in r:
            rows.append({"id": r["id"], "error": r.get("error", "")[:70]})
            continue
        wk = r["weeks"]
        m = r["meta"]
        row = {"id": r["id"], "variant": m.get("variant"), "pure": round(r["pure"], 2), "GW19": round(wk[0]["xp_lineup"], 2), "bank": round(wk[0]["itb_after"], 1), "FT@next": wk[1]["free_transfers"] if len(wk) > 1 else None,
               "hits": sum(x["hits"] for x in wk), "gap": None if r.get("bound_gap_points") is None else round(r["bound_gap_points"], 2), "opt": r.get("optimality"), "GW19 transfers (in <- out)": tr(wk[0])}
        if m.get("wc") or any(x.get("chip") == "wc" for x in wk):
            row["chips"] = [(x["gw"], x["chip"]) for x in wk if x.get("chip")]
        rows.append(row)
    df = pd.DataFrame(rows)
    print(f"\n===== {grp} =====")
    print(df.to_string(index=False, max_colwidth=100))
