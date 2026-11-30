"""Reconcile the production scoring code with what FPL actually awarded, using PUBLIC data only.

For each sampled manager and finished gameweek we rebuild the week with ``backtest.policy.realised_points``
(auto-substitutions in bench order, formation limits, vice-captain fallback, Bench Boost, Triple Captain) from the
manager's published picks and the published live player points/minutes, then compare with:
  * the official ``automatic_subs`` list on the picks endpoint, and
  * the official gameweek score on the entry history.
Aggregate statistics only; nothing personal is stored.
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

from elitefpl import config
from elitefpl.backtest.policy import realised_points
from elitefpl.data.fpl_client import FPLClient

MIN_PLAY = {1: 1, 2: 3, 3: 2, 4: 1}
MAX_PLAY = {1: 1, 2: 5, 3: 5, 4: 3}


def predicted_subs(lineup, bench, et, mins):
    """Same algorithm as realised_points, returning the (in, out) pairs."""
    xi, subs = list(lineup), []
    played = lambda p: mins.get(p, 0) > 0  # noqa: E731
    for b in bench:
        if not played(b):
            continue
        for i, s in enumerate(xi):
            if played(s) or (et[s] == 1) != (et[b] == 1):
                continue
            trial = xi[:i] + [b] + xi[i + 1:]
            cnt = Counter(et[p] for p in trial)
            if all(MIN_PLAY[t] <= cnt.get(t, 0) <= MAX_PLAY[t] for t in (1, 2, 3, 4)):
                subs.append((b, s))
                xi = trial
                break
    return subs


def main(n_entries: int = 50, last_event: int | None = None) -> int:
    client = FPLClient()
    boot = client.bootstrap()
    et = {e["id"]: e["element_type"] for e in boot["elements"]}
    done = [e["id"] for e in boot["events"] if e["finished"]]
    events = [e for e in done if e <= (last_event or max(done))]
    ids = [x["entry"] for x in client.get(f"{config.FPL_BASE_URL}/leagues-classic/314/standings/?page_standing=1", ttl=3600).data["standings"]["results"]][:n_entries]
    live = {}
    for e in events:
        live[e] = {x["id"]: x["stats"] for x in client.event_live(e)["elements"]}
    tot = Counter()
    mism = []
    for entry in ids:
        hist = client.entry_history(entry)
        score = {r["event"]: (r["points"], r["event_transfers_cost"]) for r in hist["current"]}
        for e in events:
            if e not in score:
                continue
            time.sleep(0.1)
            try:
                pk = client.entry_picks(entry, e)
            except Exception:  # noqa: BLE001
                continue
            # The picks endpoint of a finished gameweek shows the squad AFTER FPL's automatic substitutions. Undo them
            # (swap each official in/out pair back) to recover the manager's original lineup before testing our algorithm.
            pos = {p["element"]: p["position"] for p in pk["picks"]}
            for sub in pk.get("automatic_subs", []):
                pos[sub["element_in"]], pos[sub["element_out"]] = pos[sub["element_out"]], pos[sub["element_in"]]
            order = sorted(pos, key=lambda el: pos[el])
            # Starting slots are filled in position order (GK, DEF, MID, FWD); undoing a swap can leave a player in a
            # slot of the wrong position type, so restore the canonical order before running the algorithm.
            lineup = sorted(order[:11], key=lambda el: (et[el], pos[el]))
            bench = order[11:]
            picks = sorted(pk["picks"], key=lambda p: p["position"])
            cap = next(p["element"] for p in picks if p["is_captain"])
            vice = next(p["element"] for p in picks if p["is_vice_captain"])
            chip = pk.get("active_chip")
            L = live[e]
            pts = {p: L[p]["total_points"] for p in lineup + bench if p in L}
            mins = {p: L[p]["minutes"] for p in lineup + bench if p in L}
            mine = predicted_subs(lineup, bench, et, mins) if chip != "bboost" else []
            if chip == "bboost":  # no substitutions are made with Bench Boost
                tot["bb_weeks_with_official_subs"] += int(bool(pk.get("automatic_subs")))
            official = [(s["element_in"], s["element_out"]) for s in pk.get("automatic_subs", [])]
            tot["weeks"] += 1
            tot["weeks_with_official_subs"] += int(bool(official))
            tot["subs_match"] += int(sorted(mine) == sorted(official))
            if official:
                tot["sub_weeks_pairs_match"] += int(sorted(mine) == sorted(official))
                tot["sub_weeks_count_match"] += int(len(mine) == len(official))
            else:
                tot["no_sub_weeks"] += 1
                tot["false_positive_sub_weeks"] += int(bool(mine))
            gross = realised_points(lineup, bench, cap, vice, et, pts, mins, bench_boost=(chip == "bboost"),
                                    captain_multiplier=3 if chip == "3xc" else 2)
            pts_off, cost = score[e]
            tot["score_exact"] += int(gross == pts_off or gross - cost == pts_off)
            tot["score_within_1"] += int(abs(gross - pts_off) <= 1 or abs(gross - cost - pts_off) <= 1)
            tot[f"chip_{chip}"] += 1
            if chip == "3xc":
                tot["tc_exact"] += int(gross == pts_off or gross - cost == pts_off)
            if chip == "bboost":
                tot["bb_exact"] += int(gross == pts_off or gross - cost == pts_off)
            if official:
                tot["sub_weeks_score_exact"] += int(gross == pts_off or gross - cost == pts_off)
            if not (gross == pts_off or gross - cost == pts_off) and len(mism) < 5:
                mism.append({"entry": entry, "event": e, "mine": gross, "official": pts_off, "cost": cost, "chip": chip,
                             "subs_mine": mine, "subs_official": official})
    out = {"entries": len(ids), "events": events, "counts": dict(tot), "first_mismatches": mism}
    Path(config.PROJECT_ROOT, "docs", "v2", "scoring_reconciliation.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*(int(a) for a in sys.argv[1:3])))
