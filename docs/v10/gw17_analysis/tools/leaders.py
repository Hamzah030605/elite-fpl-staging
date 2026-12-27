"""F/E/J: strongest legal squad, XI, captaincy, bench, net Bench Boost value and point decomposition for each leading strategy."""
import sys, pickle
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import strat as ST
from common import *
from elitefpl.decision.evalx import AutoSub, week_value
from elitefpl.engine.evaluate import team_sheet
S = ST.S; es = S.es
T = ST.table(); T = T[T.eng.isin(ST.GEN + ("struct", "ridge"))].copy()
def get(id_):
    r = T[T.id == id_]; return r.iloc[0] if len(r) else None
LEAD = [  # name -> plan id
    ("A. WC now (published squad; avg/d4-built)", "avg|WC17-BB19"),
    ("A2. WC now (control-built)", "control|WC17-BB19"),
    ("A3. WC now, keep Hill (sell Gabriel only of the pair)", None),
    ("B. 2T Fernandes now, WC GW18, BB GW19 (challenger)", "avg|WC18-BB19|N2"),
    ("B2. same, booked exactly Gibbs-White>Fernandes + Evanilson>Kusi-Asare", "control|WC18-BB19|CH2"),
    ("C. BB now + Diop>Jacquet, WC GW18", "control|WC18-BB17|N1"),
    ("D. BB now + Diop,Evanilson>Silva,Barry, WC GW18", "control|WC18-BB17|N2"),
    ("D2. BB now + Fernandes 2T (booked), WC GW18", "control|WC18-BB17|CH2"),
    ("E. 1T Evanilson>Thiago, WC GW18, BB GW19", "d4|WC18-BB19|N1"),
    ("F. Roll, WC GW18, BB GW19", "d4|WC18-BB19|N0"),
    ("G. WC GW19 (roll), BB GW18", "control|WC19-BB18|N0"),
    ("H. WC now then BB GW18", "control|WC17-BB18"),
    ("I. 3 transfers (-4), WC GW18", "d4|WC18-BB19|N3"),
]
LEAD = [(n, i) for n, i in LEAD if i is not None]
extra = get("avg|WC17-BB19|keepHill")
asub = AutoSub(es, seed=17, n=2000)
def ids_of(w): return w["xi_ids"] + w["bench_ids"]
def bb_net(ids, t, scale=1.0):
    """net Bench Boost value for this squad in week t: autosub-aware expected points with the chip minus without it (same squad), the engine's calibrated no-play model"""
    a = asub.full(ids, "control", t, scale, chip="bb"); b = asub.full(ids, "control", t, scale, chip=None)
    return a["autosub_xp"] - b["autosub_xp"], a["autosub_xp"], b["autosub_xp"], sum(week_value(ids, es.vec("control", t), es.pos, "bb") - week_value(ids, es.vec("control", t), es.pos, None) for _ in [0])
rows = []
if __name__ == "__main__":
    pd.set_option("display.width", 250)
    ids_names = [(n, get(i)) for n, i in LEAD] + ([("A3. WC now, keep Hill (sell Gabriel only of the pair)", extra)] if extra is not None else [])
    out = {}
    for n, r in ids_names:
        if r is None: print("missing", n); continue
        w = r.plan; w0 = w[0]; ids = ids_of(w0); chip0 = (w0["chip"] or "").lower() or None
        sheet = team_sheet(ids, es, 17, chip0 if chip0 == "bb" else None, auto_n=1500)
        out[n] = dict(row=r, sheet=sheet)
        print("=" * 130); print(n, f"[{r.id}]")
        print(f"   first week: chip {w0['chip'] or 'none'} | transfers in: {', '.join(w0['in_names']) or '-'} | out: {', '.join(w0['out_names']) or '-'} | hits {w0['hits']} | bank after £{w0['itb_after']:.1f}m | FT next week {r.ft18}")
        print(f"   chips by week GW17-21: {r.chips} | transfers by week {r.moves} | FT at start of GW17-21: {[k['free_transfers'] for k in w]} -> GW22 {r.ft22}")
        print(f"   XI {N(sheet['xi'])} formation {sheet['formation']}")
        print(f"   captain {nm(sheet['captain'])} vice {nm(sheet['vice'])} bench {N(sheet['bench'])}")
        print(f"   GW17 expected points: {sheet['expected_points_no_autosub']:.1f} before / {sheet['autosub_value']:.1f} with automatic substitutions (control+D4 mean, both no-play rates)")
        print(f"   pure net points (6-model mean): GW17 {r.g17:.2f} | 17-19 {r.g1719:.2f} | 17-21 {r.g1721:.2f} | 17-26 (3 models, squad held after GW21) {r.g1726:.2f}")
        # decomposition
        d = {}
        for hn, a, b in S.HZ:
            ms = models_for(a, b); res = S.pure(w, ms, list(R(a, b))); d[hn] = res
        print("   decomposition (xi points | BB bench | hits | net):  " + "  ".join(f"{hn}: {d[hn]['xi']:.1f}|{d[hn]['bb']:.1f}|-{d[hn]['hits']:.0f}|{d[hn]['net']:.1f}" for hn in d))
        heur = r.obj - r.pure_ctrl
        print(f"   solver objective {r.obj:.2f} = pure control {r.pure_ctrl:.2f} + heuristic utility {heur:+.2f} (banked FT/bank terms; not forecast-backed)")
        for k in w:
            if (k["chip"] or "").upper() == "BB":
                net, a, b, gross = bb_net(ids_of(k), k["gw"], 1.0); net5, a5, b5, _ = bb_net(ids_of(k), k["gw"], 0.5)
                print(f"   BENCH BOOST in GW{k['gw']}: gross bench points {gross:.2f}; NET after normal autosubstitutions {net:.2f} (all-15 {a:.2f} vs normal XI+subs {b:.2f}) at the archive no-play rate; {net5:.2f} at half the rate")
    pickle.dump({n: dict(id=v["row"].id) for n, v in out.items()}, open(SPR / "leaders_ids.pkl", "wb"))
