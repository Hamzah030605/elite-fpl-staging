"""Empirically identify the free-transfer (FT) rule after a Wildcard / Free Hit week from PUBLIC manager histories.

Only public, unauthenticated endpoints are used (league standings and entry history). For every manager who played
a Wildcard or Free Hit this season we replay their transfers under three candidate rules and count weeks in which
the predicted points-hit differs from the hit FPL actually charged (``event_transfers_cost``):

  A  chip week leaves the banked count unchanged (no +1, nothing consumed)   <- production assumption
  B  chip week consumes nothing and the usual +1 is still added
  C  banked FTs are reset to 1 after the chip week (pre-2024 behaviour)

A week is *discriminating* when the rules predict different costs. Only discriminating weeks can separate them.
Aggregate counts only are kept; no personal data is stored.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from elitefpl import config
from elitefpl.data.fpl_client import FPLClient

CHIPS = {"wildcard", "freehit"}


def standings(client: FPLClient, pages: list[int]) -> list[int]:
    ids = []
    for p in pages:
        try:
            r = client.get(f"{config.FPL_BASE_URL}/leagues-classic/314/standings/?page_standing={p}", ttl=3600).data
            ids += [x["entry"] for x in r["standings"]["results"]]
        except Exception as err:  # noqa: BLE001
            print(f"page {p}: {type(err).__name__}", file=sys.stderr)
        time.sleep(0.2)
    return ids


def simulate(rule: str, weeks: dict[int, dict], chip_weeks: dict[int, str], last: int) -> dict[int, int]:
    """Predicted points-hit per week under a rule. ``weeks[e]`` has n (transfers made that week)."""
    ft, out = 1, {}
    for e in range(2, last + 1):
        n = weeks.get(e, {}).get("n", 0)
        if e in chip_weeks:
            out[e] = 0
            ft = ft if rule == "A" else min(5, ft + 1) if rule == "B" else 1
            continue
        out[e] = 4 * max(0, n - ft)
        ft = min(5, max(ft - n, 0) + 1)
    return out


def main(max_entries: int = 400) -> int:
    client = FPLClient()
    pages = list(range(1, 9)) + list(range(100, 108)) + list(range(400, 408))
    ids = list(dict.fromkeys(standings(client, pages)))[:max_entries]
    stats = {r: {"weeks": 0, "mismatch": 0, "disc_weeks": 0, "disc_mismatch": 0} for r in "ABC"}
    used, post_chip_obs = 0, 0
    for entry in ids:
        try:
            h = client.entry_history(entry)
        except Exception:  # noqa: BLE001
            continue
        time.sleep(0.12)
        chip_weeks = {c["event"]: c["name"] for c in h.get("chips", []) if c["name"] in CHIPS}
        if not chip_weeks:
            continue
        cur = {r["event"]: {"n": r["event_transfers"], "cost": r["event_transfers_cost"]} for r in h["current"]}
        last = max(cur)
        pred = {r: simulate(r, cur, chip_weeks, last) for r in "ABC"}
        used += 1
        for e in range(2, last + 1):
            if e in chip_weeks:
                continue
            actual = cur[e]["cost"]
            costs = {r: pred[r][e] for r in "ABC"}
            disc = len(set(costs.values())) > 1
            post_chip_obs += int(any(c < e for c in chip_weeks))
            for r in "ABC":
                s = stats[r]
                s["weeks"] += 1
                s["mismatch"] += int(costs[r] != actual)
                if disc:
                    s["disc_weeks"] += 1
                    s["disc_mismatch"] += int(costs[r] != actual)
    out = {"entries_scanned": len(ids), "entries_with_wc_or_fh": used, "rule_stats": stats,
           "note": "A=no +1 and nothing consumed in chip week; B=+1 still added; C=reset to 1"}
    path = Path(config.PROJECT_ROOT) / "docs" / "v2" / "rule_verification.json"
    path.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
