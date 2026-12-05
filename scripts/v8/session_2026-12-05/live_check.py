"""Live-priced verification of the GW14 Free Hit squad (current public data, current prices) and a price-rise buffered fallback. Existing solver only. Read-only."""
import dataclasses, json
import pandas as pd
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.data.myteam import load_squad_state
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.xp import project
from elitefpl.optimise.chips import REBUILD_POOL
from elitefpl.optimise.solver_adapter import run_solver
from elitefpl.pipeline import live_market
client = FPLClient(); snap = fetch_snapshot(client, force=True); state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap, force=True)
market, _ = live_market(snap); proj = apply_ensemble(project(snap, horizon=3, market=market), snap)
el = {e["id"]: e for e in snap.bootstrap["elements"]}; nm = lambda i: el[i]["web_name"]; k = int(snap.next_event["id"]); CH = ("wc", "fh", "tc", "bb")
sell = {p.element: p.selling_price / 10 for p in state.picks}
print("state: free transfers", state.free_transfers, "bank", state.bank / 10, "budget", state.squad_value_sell / 10, "chips available", [c.name for c in state.chips if c.available_now], "pending transfers", len(state.pending_transfers), "warnings", state.warnings)
def fh(st, tag):
    ov = {"objective": "regular", "secs": 90, "gap": 0.0001, **REBUILD_POOL, "chip_limits": {c: (1 if c == "fh" else 0) for c in CH}, "forced_chip_gws": {c: ([k] if c == "fh" else []) for c in CH}, "allowed_chip_gws": {"fh": [k], "wc": [-1], "tc": [-1], "bb": [-1]}, "booked_transfers": []}
    r = run_solver(proj, st, snap.bootstrap, horizon=1, label=tag, overrides=ov); p = r.plans[0]; ids = list(p.lineup) + list(p.bench)
    cost = sum(sell[i] if i in sell else el[i]["now_cost"] / 10 for i in ids)
    print(f"\n{tag}: xp {p.xp_lineup:.2f} cost {cost:.1f} / budget {st.squad_value_sell / 10:.1f} (slack {st.squad_value_sell / 10 - cost:.1f}) gap {r.diagnostics.get('bound_gap_points')}")
    print("  XI:", [nm(i) for i in p.lineup], "\n  bench:", [nm(i) for i in p.bench], "\n  C", nm(p.captain), "VC", nm(p.vice_captain))
    print("  prices:", {nm(i): (el[i]["now_cost"] / 10, sell.get(i)) for i in ids})
    print("  positions", {t: sum(1 for i in ids if el[i]["element_type"] == t) for t in (1, 2, 3, 4)}, "max per club", pd.Series([el[i]["team"] for i in ids]).value_counts().max(),
          "flagged", [nm(i) for i in ids if el[i]["status"] != "a" or (el[i]["chance_of_playing_next_round"] is not None and el[i]["chance_of_playing_next_round"] < 100)])
    return ids
a = fh(state, "LIVE optimum")
b = fh(dataclasses.replace(state, bank=state.bank - 1, squad_value_sell=state.squad_value_sell - 1), "LIVE optimum with a 0.1m price-rise buffer")
c = fh(dataclasses.replace(state, bank=state.bank - 3, squad_value_sell=state.squad_value_sell - 3), "LIVE optimum with a 0.3m buffer")
print("\nsame squad as the frozen-data optimum?", sorted(map(nm, a)) == sorted(["Trafford","Dubravka","Justin","Silva","Hill","Gabriel","Thomas","Wirtz","Barnes","B.Fernandes","Ahoka","Hughes","N.Jackson","Calvert-Lewin","Haaland"]))
