"""Stage 7: D6, the odds-blend challenger (a separate, frozen definition; nothing is trained).

D6 is the production ensemble with the structural component computed at market weight ``MARKET_WEIGHT`` for the next gameweek's fixtures that have bookmaker odds:
    team rates   lambda' = w x lambda_market + (1 - w) x lambda_model       (arithmetic, per fixture, margin removed proportionally, Poisson fit to 1X2 and over 2.5)
    structural   recomputed with lambda' (clean sheets, goals conceded, attacking multipliers, bonus follow from the existing structural model: no separate clean-sheet
                 adjustment, to avoid double counting)
    ensemble     0.5 x structural' + 0.5 x ridge (the production blend; the ridge component does not use the market)
All other leads and all fixtures without odds equal the control. Forecast-only: it feeds no recommendation. Starts at GW15 (``FIRST_EVENT``).
The definition is hashed into every archive manifest; a changed definition is a new version with its prospective record reset.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace

import pandas as pd

VERSION = "D6-odds-w075-v1"
MARKET_WEIGHT = 0.75
FIRST_EVENT = 15
COLUMNS = ["ens_D6"]


def definition() -> dict:
    return {"version": VERSION, "market_weight": MARKET_WEIGHT, "rate_blend": "arithmetic", "margin_removal": "proportional", "implied_rates": "Poisson fit to 1X2 and over/under 2.5 (odds.implied_lambdas)",
            "market_source": "football-data.co.uk fixtures.csv, market-average pre-match columns", "applies_to": "fixtures of the next gameweek that have odds, lead 0 only",
            "ensemble": "0.5 structural_market + 0.5 ridge", "first_event": FIRST_EVENT, "player_specific_odds": False}


def definition_hash() -> str:
    return hashlib.sha256(json.dumps(definition(), sort_keys=True).encode()).hexdigest()[:16]


def market_for_event(market: pd.DataFrame | None, k: int) -> pd.DataFrame | None:
    """Odds rows of the next gameweek only (the pre-registered scope); None if there are none."""
    if market is None or len(market) == 0:
        return None
    m = market[market["event"] == k]
    return m if len(m) else None


def live_forecasts(snap, k: int, market: pd.DataFrame | None, horizon: int = 5) -> tuple[pd.DataFrame | None, dict]:
    """Per (player_id, t): ens_D6. Returns (None, meta) when there are no odds for the next gameweek (then D6 would equal the control and is not archived)."""
    from elitefpl.models.learned import apply_ensemble
    from elitefpl.models.xp import ModelParams, project

    mk = market_for_event(market, k)
    meta = {"version": VERSION, "definition_hash": definition_hash(), "market_weight": MARKET_WEIGHT, "fixtures_with_odds": 0 if mk is None else int(mk["fixture"].nunique())}
    if mk is None:
        return None, meta
    proj = project(snap, horizon=horizon, params=replace(ModelParams(), market_weight=MARKET_WEIGHT), market=mk)
    proj = apply_ensemble(proj, snap)
    w = proj.players
    out = pd.concat([pd.DataFrame({"player_id": w.index.astype(int), "t": int(g), "ens_D6": w[f"{g}_Pts"].to_numpy()}) for g in proj.gws], ignore_index=True)
    return out, meta
