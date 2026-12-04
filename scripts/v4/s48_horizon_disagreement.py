"""S4.8 why do the 1/3/5/8-gameweek plans disagree? Each candidate first move is forced at GW14 and the problem is re-solved at every horizon.

J_H(m) = optimum of the H-week problem (production settings) when the GW14 transfer is fixed to m (later weeks free). The best move at each horizon, and the regret of every other
move under that horizon's objective, show whether disagreement is strategic (regret above the tie threshold and above the solver's bound gap) or a tie.
A second pass re-solves with the heuristic terms (free-transfer value, per-transfer penalty, bank value, no-transfers-in-last-two-weeks rule) switched off and the
objective undiscounted, to separate their effect from the horizon effect.

    .venv/bin/python scripts/v4/s48_horizon_disagreement.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.data.myteam import load_squad_state
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.xp import project
from elitefpl.optimise.solver_adapter import run_solver

FROZEN = Path.home() / "elite-fpl-shadow-work" / "GW14_20261204T164905Z" / "frozen_cache"
OUT = Path(config.PROJECT_ROOT, "docs", "v4", "stage4", "s48_horizon_disagreement.json")
HORIZONS = [1, 3, 5, 8]
TIE = 0.5
NOHEUR = {"objective": "regular", "ft_value": 0.0, "ft_value_list": {}, "ft_use_penalty": 0.0, "itb_value": 0.0, "no_transfer_last_gws": 0}
MOVES = {"roll (no transfer)": (None, None), "Van Hecke -> Hill": ("Van Hecke", "Hill"), "Thomas -> Hill": ("Thomas", "Hill"), "Gomez -> Gross": ("Gomez", "Groß"), "Van Hecke -> Muharemovic": ("Van Hecke", "Muharemović")}


def main() -> int:
    client = FPLClient(cache_dir=FROZEN, offline=True)
    snap = fetch_snapshot(client)
    state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap)
    proj = apply_ensemble(project(snap, horizon=11), snap)
    name_to_id = {r["web_name"]: int(r["id"]) for r in snap.bootstrap["elements"]}
    owned = set(state.element_ids)
    ids = {}
    for label, (a, b) in MOVES.items():
        if a is None:
            ids[label] = ([], [])
            continue
        cand_out = [i for i in owned if snap.players.set_index("id").at[i, "web_name"] == a]
        cand_in = [name_to_id[b]] if b in name_to_id else [i for i, n in snap.players.set_index("id")["web_name"].items() if n.startswith(b[:6])]
        ids[label] = (cand_out, cand_in)
    rows = []
    for mode, extra in (("production settings", {}), ("no heuristic terms, undiscounted", NOHEUR)):
        for H in HORIZONS:
            for label, (outs, ins) in ids.items():
                if label != "roll (no transfer)" and (not outs or not ins):
                    rows.append({"mode": mode, "H": H, "move": label, "error": "player not found"})
                    continue
                booked = [{"gw": proj.gws[0], "transfer_out": o, "transfer_in": i} for o, i in zip(outs, ins, strict=False)]
                ov = {"secs": 40, "gap": 0.002, "only_booked_transfers": True, "booked_transfers": booked, **extra}
                t = time.time()
                try:
                    r = run_solver(proj, state, snap.bootstrap, horizon=H, label=f"{label}@H{H}", overrides=ov)
                    d = r.diagnostics
                    rows.append({"mode": mode, "H": H, "move": label, "J": float(r.objective), "optimality": r.optimality, "bound_gap_points": d.get("bound_gap_points"), "seconds": round(time.time() - t, 1),
                                 "gw14_xp": float(r.plans[0].xp_lineup)})
                except Exception as err:  # noqa: BLE001
                    rows.append({"mode": mode, "H": H, "move": label, "error": f"{type(err).__name__}: {err}"})
                print(json.dumps(rows[-1], default=float), flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=2, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
