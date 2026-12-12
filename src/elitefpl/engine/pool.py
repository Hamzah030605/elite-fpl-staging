"""Dominance pruning of the solver's player pool.

Player p (not owned, not locked, not booked) is DOMINATED by q when both play the same position, q costs no more, and q's forecast is at least p's in every week of the horizon (ties broken by
(price, id) so two identical players never remove each other). Replacing p by q in any plan keeps the position quota, never costs more (bank only rises, so budget and Free Hit budget stay feasible),
keeps the number of transfers, and cannot lower the objective (every weight on a player's forecast in the objective is non-negative: XI, captain, Triple Captain, vice and bench weights).

The swap needs a dominator that the plan does not already hold and whose club is not full. Requiring dominators from at least NEED[position] distinct clubs (own-club dominators count one each) covers
every plan that holds that many fewer players of the position, but NOT every conceivable plan (the worst case would need more clubs than exist). The engine therefore treats pruning as a SCREEN:
every schedule that can still matter is re-solved on the full pool before anything is decided, and the background audit compares the two on all schedules.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NEED = {1: 6, 2: 10, 3: 10, 4: 8}  # GK, DEF, MID, FWD: distinct-club dominators required before a player is dropped (screen only)


def dominated_players(players: pd.DataFrame, gws: list[int], keep: set[int], price: dict[int, int], need: dict[int, int] = NEED) -> list[int]:
    """Ids that the screen may drop. ``players`` is Projection.players (index = player id) with element_type, team and {gw}_Pts columns; ``price`` is live now_cost (tenths)."""
    ids = players.index.to_numpy()
    pts = np.column_stack([players[f"{g}_Pts"].to_numpy(dtype=float) for g in gws])
    cost = np.array([price[int(i)] for i in ids])
    club = players["team"].to_numpy()
    pos = players["element_type"].to_numpy().astype(int)
    out: list[int] = []
    for t in np.unique(pos):
        ix = np.where(pos == t)[0]
        for i in ix:
            if int(ids[i]) in keep:
                continue
            c = ix[(cost[ix] <= cost[i]) & (pts[ix] >= pts[i]).all(axis=1)]
            c = c[c != i]
            if len(c) < need[int(t)]:
                continue
            tie = (cost[c] == cost[i]) & (pts[c] == pts[i]).all(axis=1)
            c = c[~tie | (ids[c] < ids[i])]
            n = len(set(club[c][club[c] != club[i]].tolist())) + int((club[c] == club[i]).sum())
            if n >= need[int(t)]:
                out.append(int(ids[i]))
    return sorted(out)
