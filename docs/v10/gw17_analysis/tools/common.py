"""Shared loader for the GW17 analyses (read-only). Use: from common import *  (RUN set by env GW17_RUN)."""
import itertools, json, os
from collections import Counter
from pathlib import Path
import numpy as np, pandas as pd

SPR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b")
RUN = Path(os.environ.get("GW17_RUN") or sorted((SPR / "ledger/engine/GW17").glob("*"))[0])
G = 17
boot = json.load(open(RUN / "frozen/bootstrap-static.json"))["data"]
el = {e["id"]: e for e in boot["elements"]}; teams = {t["id"]: t["short_name"] for t in boot["teams"]}; tname = {t["id"]: t["name"] for t in boot["teams"]}
fz = json.load(open(RUN / "frozen/_freeze.json")); squad = fz["squad"]; BANK = round(float(fz["bank"]) * 10); FT = int(fz["free_transfers"])
rec = json.load(open(RUN / "recommendation.json"))
E = pd.read_parquet(RUN / "engines.parquet")
ENG = ["control", "struct", "ridge", "d4", "a1", "d5", "d6"]
LAST = int(E.t.max())
COMPLETE = None  # replaced by models_for(a, b)
nm = lambda i: el[i]["web_name"]; N = lambda ids: [nm(i) for i in ids]; byname = {}
for i, e in el.items(): byname.setdefault(e["web_name"], []).append(i)
pid = lambda name: max(byname[name], key=lambda i: el[i]["minutes"])
pos = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
# forecasts: NaN stays NaN (never filled with zero); a model with no forecast for a (player, week) is simply absent
XN = {k: {} for k in ENG}; xm = {}
for r in E[E.t >= G].itertuples(index=False):
    for k in ENG:
        v = getattr(r, k)
        if v == v: XN[k][(int(r.player_id), int(r.t))] = float(v)
    xm[(int(r.player_id), int(r.t))] = 0.0 if r.xmins != r.xmins else float(r.xmins)
X = {k: {key: v for key, v in XN[k].items()} for k in ENG}
class _Z(dict):  # zero for a player with no row at all for a covered model-week (player not in forecast = not playing), but never for an uncovered model-week
    pass
# NATIVE coverage (verified against the data, not the column being non-null): d4 equals control after GW21; d6 equals control after GW17 (odds exist for GW17 only); a1/d5 forecast 373 players for GW17-21 only
cover = {"control": set(range(17, 28)), "struct": set(range(17, 28)), "ridge": set(range(17, 28)), "d4": set(range(17, 22)), "a1": set(range(17, 22)), "d5": set(range(17, 22)), "d6": {17}}
def models_for(a, b):
    """models that natively cover every week of the window (identical horizons, no borrowed values)"""
    return [k for k in ENG if set(range(a, b + 1)) <= cover[k]]
FILLS = Counter()
def xv(k, i, t):
    """forecast of model k for player i in week t. A model is only used in weeks it natively covers (KeyError otherwise: no zero-filling of missing weeks).
    A player the model does not forecast in a covered week takes the control value (the engine's documented rule for challengers); the count of such fills is kept in FILLS."""
    if t not in cover[k]: raise KeyError(f"{k} has no native forecasts for GW{t}")
    v = X[k].get((i, t))
    if v is None:
        FILLS[k] += 1; v = X["control"].get((i, t), 0.0)
    return v
def xv_blend(name, i, t):
    comp = {"avg": ("control", "d4"), "cons3": ("control", "d4", "ridge")}[name]; return sum(xv(c, i, t) for c in comp) / len(comp)
tr = json.load(open(RUN / "frozen/entry_5804101_transfers.json")); tr = tr.get("data", tr) if isinstance(tr, dict) else tr
buy = {t["element_in"]: t["element_in_cost"] for t in sorted(tr, key=lambda t: t["time"])}
def selling(i):
    now = el[i]["now_cost"]; st = buy.get(i, now - el[i]["cost_change_start"]); return now if now <= st else st + (now - st) // 2
sell = {i: selling(i) for i in squad}
fx = lambda eng, i, t: xv_blend(eng, i, t) if eng in ("avg", "cons3") else xv(eng, i, t)
FORM = [(d, m, f) for d, m, f in itertools.product((3, 4, 5), (2, 3, 4, 5), (1, 2, 3)) if d + m + f == 10]
_memo = {}
def xi_of(sq, eng, t):
    key = (tuple(sorted(sq)), eng, t)
    if key in _memo: return _memo[key]
    p = {i: fx(eng, i, t) for i in sq}
    by = {k: sorted([i for i in sq if el[i]["element_type"] == k], key=lambda i: -p[i]) for k in (1, 2, 3, 4)}
    best = None
    for d, m, f in FORM:
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f or not by[1]: continue
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]; pts = sum(p[i] for i in xi) + max(p[i] for i in xi)
        if best is None or pts > best[0]: best = (pts, xi)
    pts, xi = best; _memo[key] = (pts, xi, [i for i in sq if i not in xi], p); return _memo[key]
R = lambda a, b: range(a, b + 1)
held = lambda sq, eng, ts: sum(xi_of(sq, eng, t)[0] for t in ts)
def legal(new, outs, ins, bank=BANK, sells=None):
    sells = sells or sell
    return len(set(new)) == 15 and all(c <= 3 for c in Counter(el[i]["team"] for i in new).values()) and bank + sum(sells[o] for o in outs) >= sum(el[i]["now_cost"] for i in ins)
def load_solves(*paths):
    out = []
    for p in paths:
        d = json.load(open(p)); out += (list(d.values()) if isinstance(d, dict) else d)
    return [x for x in out if "weeks" in x]
def plan_pure(w, ts=None, eng="control", bb_gross=False):
    """Pure expected points of a solver plan (no heuristic terms): the plan's own lineups and hits; Bench Boost adds the bench."""
    tot = 0
    for k in w:
        if ts is not None and k["gw"] not in ts: continue
        tot += k["xp_lineup"] - 4 * k["hits"]
    return tot
