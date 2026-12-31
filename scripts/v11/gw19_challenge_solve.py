#!/usr/bin/env python3
"""GW19 challenge solves (scratch only; same harness as gw19_bb_solve.py, generalised): scaled forecasts for one player (break-even analysis), other forecast engines, a simple points-per-game baseline,
longer horizons (marginal value of a banked free transfer), joint Bench Boost + Wildcard schedules, retained-Fernandes/Haaland/Palmer plans, tight-gap re-solves.

    PYTHONPATH=src python scripts/v11/gw19_challenge_solve.py <run_dir> <out_json> <group> [workers]
groups: reinvest, retain, ft, wc, scale, engines, tight
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s11/gw19")
os.environ["ELITEFPL_LEDGER_DIR"] = str(SCR / "ledger")
os.environ["ELITEFPL_ENGINE_HOME"] = str(SCR / "engine_home")
os.environ["PYTHONWARNINGS"] = "ignore"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
PAL, PED, FER, JAC, CL, HAA = 154, 165, 426, 166, 346, 411
_W: dict = {}


def prep(run: Path):
    import pandas as pd

    from elitefpl import config
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state

    dst = SCR / "frozen" / run.name
    if not (dst / "_done").exists():
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(run / "frozen", dst)
        for p in dst.glob("*.json"):
            p.chmod(0o600)
        (dst / "_done").write_text("1")
    client = FPLClient(cache_dir=dst, offline=True)
    boot = client.bootstrap()
    state = load_squad_state(config.MANAGER_ID, client, bootstrap=boot, force=False)
    eng = pd.read_parquet(run / "engines.parquet")
    gws = sorted(int(t) for t in eng.t.unique())[:9]
    return boot, state, eng, gws


def projection(eng, boot, gws, engine="control", scale=None):
    import pandas as pd

    from elitefpl.models.xp import Projection

    price = {e["id"]: e["now_cost"] / 10 for e in boot["elements"]}
    w = pd.DataFrame(index=sorted(price))
    mcol = "xmins_d4" if engine == "d4" else "xmins"
    for t in gws:
        g = eng[eng.t == t].set_index("player_id")
        if engine == "ppg":
            ppg = {e["id"]: float(e["points_per_game"] or 0) for e in boot["elements"]}
            n = {e["id"]: e["minutes"] / 90.0 for e in boot["elements"]}
            mins = g["xmins"].astype(float).reindex(w.index).fillna(0.0)
            shr = pd.Series({i: (ppg[i] * min(n[i], 14) + 2.0 * 6) / (min(n[i], 14) + 6) for i in w.index})  # shrink toward 2 points per game with 6 pseudo-matches
            w[f"{t}_Pts"] = (shr * (mins / 80.0).clip(upper=1.05)).clip(lower=0.0)
            w[f"{t}_xMins"] = mins
            continue
        col = g[engine].astype(float) if engine != "control" else g["control"].astype(float)
        w[f"{t}_Pts"] = col.fillna(g["control"].astype(float)).reindex(w.index).fillna(0.0).clip(lower=0.0)
        w[f"{t}_xMins"] = g[mcol].astype(float).fillna(g["xmins"].astype(float)).reindex(w.index).fillna(0.0)
    for pid, f in (scale or {}).items():
        for t in gws:
            w.loc[int(pid), f"{t}_Pts"] *= f
    w["price"] = pd.Series(price)
    detail = pd.DataFrame({"is_home": [], "fixture": [], "event": [], "team": [], "opp": []})
    return Projection(gws=gws, players=w, detail=detail, team_model=None, params=None)


def _init(run):
    _W["boot"], _W["state"], _W["eng"], _W["gws"] = prep(Path(run))


def solve_one(job: dict) -> dict:
    from elitefpl.optimise.chips import CHIP_KEYS, REBUILD_POOL, available_chip_windows
    from elitefpl.optimise.solver_adapter import run_solver

    boot, state, eng, gws = _W["boot"], _W["state"], _W["eng"], _W["gws"]
    h = job.get("h", 5)
    proj = projection(eng, boot, gws, job.get("engine", "control"), {int(k): v for k, v in (job.get("scale") or {}).items()})
    win = available_chip_windows(state)
    forced = {c: int(g) for c, g in job.get("forced", {"bb": gws[0]}).items()}
    allowed = {}
    for c in forced:
        allowed[c] = [g for g in gws[:h] if win[c][0] <= g <= win[c][1]] if c in win else [forced[c]]
    ov = {"objective": "regular", "secs": job.get("secs", 150), "gap": job.get("gap", 0.002), **REBUILD_POOL, "threads": 1,
          "chip_limits": {c: (1 if c in forced else 0) for c in CHIP_KEYS}, "forced_chip_gws": {c: ([forced[c]] if c in forced else []) for c in CHIP_KEYS}, "allowed_chip_gws": allowed,
          "weekly_hit_limit": job.get("hl", 0), "booked_transfers": [{"gw": gws[0], **b} for b in job.get("booked", [])]}
    if job.get("k") is not None:
        ov["num_transfers"] = job["k"]
    for key in ("banned", "locked"):
        if job.get(key):
            ov[key] = job[key]
    t0 = time.time()
    try:
        r = run_solver(proj, state, boot, horizon=h, label=job["id"], overrides=ov)
    except Exception as err:  # noqa: BLE001
        return {"id": job["id"], "meta": job["meta"], "error": f"{type(err).__name__}: {err}"}
    d = r.diagnostics
    weeks = [{"gw": p.gw, "chip": p.chip, "hits": int(p.hits), "free_transfers": int(p.free_transfers), "itb_after": float(p.itb_after), "xp_lineup": float(p.xp_lineup), "captain": int(p.captain), "vice": int(p.vice_captain),
              "in": [int(x) for x in p.transfers_in], "out": [int(x) for x in p.transfers_out], "xi_ids": [int(x) for x in p.lineup], "bench_ids": [int(x) for x in p.bench]} for p in r.plans]
    return {"id": job["id"], "meta": job["meta"], "objective": float(r.objective), "pure": sum(w["xp_lineup"] - 4 * w["hits"] for w in weeks), "bound_gap_points": d.get("bound_gap_points"), "optimality": r.optimality,
            "secs": round(time.time() - t0, 1), "weeks": weeks}


def J(jid, group, k=None, **kw):
    return {"id": jid, "meta": {"group": group, "k": k, **{x: kw[x] for x in ("variant", "scale_player", "scale", "engine", "wc", "h") if x in kw}}, "k": k, **{x: v for x, v in kw.items() if x not in ("variant", "scale_player")}}


def jobs(group: str) -> list[dict]:
    out = []
    if group == "reinvest":  # items 3-6: Palmer/Pedro/both with exact k, funds reinvested optimally, horizon 5 and GW19-only
        for h in (5, 1):
            for k in (0, 1, 2, 3):
                hl = 0
                if k >= 1:
                    out.append(J(f"R{h}|P sell F|k{k}", "reinvest", k, variant="Palmer for Fernandes + free reinvestment", h=h, hl=hl, booked=[{"transfer_in": PAL, "transfer_out": FER}], banned=[PED]))
                    out.append(J(f"R{h}|P free|k{k}", "reinvest", k, variant="Palmer, anyone out", h=h, hl=hl, booked=[{"transfer_in": PAL}], banned=[PED]))
                    out.append(J(f"R{h}|J free|k{k}", "reinvest", k, variant="Pedro, anyone out", h=h, hl=hl, booked=[{"transfer_in": PED}], banned=[PAL]))
                if k >= 2:
                    out.append(J(f"R{h}|B free|k{k}", "reinvest", k, variant="both, anyone out", h=h, hl=hl, booked=[{"transfer_in": PAL}, {"transfer_in": PED}]))
                out.append(J(f"R{h}|N|k{k}", "reinvest", k, variant="neither", h=h, hl=hl, banned=[PAL, PED]))
    elif group == "retain":  # item 5: Fernandes AND Haaland AND Palmer kept/added
        for h in (5, 1):
            for k in (2, 3):
                out.append(J(f"T{h}|P keep F+H|k{k}", "retain", k, variant="Palmer in, Fernandes and Haaland kept", h=h, hl=0, booked=[{"transfer_in": PAL}], banned=[PED], locked=[FER, HAA]))
                out.append(J(f"T{h}|B keep F+H|k{k}", "retain", k, variant="Palmer+Pedro in, Fernandes and Haaland kept", h=h, hl=0, booked=[{"transfer_in": PAL}, {"transfer_in": PED}], locked=[FER, HAA]))
            out.append(J(f"T{h}|P keep F+H|k4", "retain", 4, variant="Palmer in, Fernandes and Haaland kept (one hit)", h=h, hl=1, booked=[{"transfer_in": PAL}], banned=[PED], locked=[FER, HAA]))
    elif group == "ft":  # item 8: marginal value of banked transfers: nine-week horizon, free optimum, k = 0..4
        for k in (0, 1, 2, 3, 4):
            out.append(J(f"FT9|free|k{k}", "ft", k, variant="free", h=9, hl=1 if k >= 4 else 0, secs=300, gap=0.003))
    elif group == "wc":  # item 7: Bench Boost GW19 with the fresh Wildcard at GW20..23 (horizon 5, overrides the chip window)
        for wc in (20, 21, 22, 23):
            for k in (0, 1, 2, 3):
                out.append(J(f"WC{wc}|k{k}", "wc", k, variant=f"BB19 + WC{wc}", wc=wc, forced={"bb": 19, "wc": wc}, hl=0, secs=200, gap=0.003))
    elif group == "scale":  # item 9: scale one player's forecast; at which factor does the optimiser choose him (free optimum, up to one hit)?
        for pid, nm in ((PAL, "Palmer"), (PED, "Pedro")):
            for s in (1.0, 1.1, 1.2, 1.3, 1.5, 1.75, 2.0, 2.5):
                for h in (5, 1):
                    out.append(J(f"S{h}|{nm}|x{s}", "scale", None, variant=f"{nm} xP x{s}", scale_player=nm, scale={pid: s}, h=h, hl=1))
    elif group == "engines":  # item 12: the same decision under other forecasts (one correlated error process, not independent corroboration)
        for e in ("control", "struct", "ridge", "d4", "a1", "d5", "ppg"):
            for k in (0, 3):
                out.append(J(f"E|{e}|free|k{k}", "engines", k, variant=f"{e} free", engine=e, hl=0))
            out.append(J(f"E|{e}|P sell F|k1", "engines", 1, variant=f"{e} Palmer for Fernandes", engine=e, hl=0, booked=[{"transfer_in": PAL, "transfer_out": FER}]))
            out.append(J(f"E|{e}|J free|k3", "engines", 3, variant=f"{e} Pedro", engine=e, hl=0, booked=[{"transfer_in": PED}], banned=[PAL]))
    elif group == "tight":  # item 11: verify the key rankings with a much tighter optimality gap
        for jid, k, kw in (("F k0", 0, {}), ("F k1", 1, {}), ("F k3", 3, {}), ("P sell F k1", 1, {"booked": [{"transfer_in": PAL, "transfer_out": FER}]}), ("P sell F k2", 2, {"booked": [{"transfer_in": PAL, "transfer_out": FER}]}),
                           ("J free k3", 3, {"booked": [{"transfer_in": PED}], "banned": [PAL]}), ("B free k2", 2, {"booked": [{"transfer_in": PAL}, {"transfer_in": PED}]})):
            out.append(J(f"X|{jid}", "tight", k, variant=jid, hl=0, secs=600, gap=0.0002, **kw))
    return out


def main() -> None:
    run, outp, group = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    prep(run)
    js = jobs(group)
    res = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=(str(run),)) as ex:
        for r in ex.map(solve_one, js):
            res.append(r)
            print(f"{len(res):3d}/{len(js)} {r['id']:30s} obj {r.get('objective', float('nan')):8.3f} pure {r.get('pure', float('nan')):8.3f} {r.get('optimality', r.get('error', ''))[:60]} gap {r.get('bound_gap_points')} {r.get('secs', '')}s [{time.time() - t0:.0f}s]", flush=True)
            outp.write_text(json.dumps(res))


if __name__ == "__main__":
    main()
