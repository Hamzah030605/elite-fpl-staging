"""Experiment G: policy comparison in the stochastic information world (see ``elitefpl.experiments.sim_world``).

    .venv/bin/python scripts/v5/g_world.py states                       # decision states of the 2025-26 default path (cached)
    .venv/bin/python scripts/v5/g_world.py smoke                        # one path per policy, timing
    .venv/bin/python scripts/v5/g_world.py run [--workers 3] [--seeds 0:36] [--policies c0,c1,c2,pure] [--tag main]
    .venv/bin/python scripts/v5/g_world.py analyse [--tag main]

Results are appended per completed path to docs/v5/stage5/g_<tag>.jsonl (a re-run skips finished paths).
"""

from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.experiments import policy_sim as PS
from elitefpl.experiments import sim_world as SW
from elitefpl.optimise import confidence as CF

SEASON = "2025-26"
KS = [6, 12, 18, 24, 30, 33]
T, H = 5, 4
FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
STATES = config.PROCESSED_DIR / "v5" / "g_states.pkl"
OUT = Path(config.PROJECT_ROOT, "docs", "v5", "stage5")
FT0 = {"2": 2.0, "3": 1.6, "4": 1.3, "5": 1.1}
NOHEUR = {"objective": "regular", "ft_value": 0.0, "ft_value_list": {}, "ft_use_penalty": 0.0, "itb_value": 0.0, "no_transfer_last_gws": 0}
THREADS = 2


def policy(name: str) -> dict:
    if name.startswith("early"):  # incumbent (c = 1) with transfers committed early; the "late" policy is c1 itself
        return policy("c1")
    if name == "pure":
        return {**NOHEUR, "threads": THREADS}
    c = float(name[1:].replace("_", "."))
    return {"ft_value": 1.5 * c, "ft_value_list": {k: v * c for k, v in FT0.items()}, "threads": THREADS}


def build_states() -> dict:
    if STATES.exists():
        return pickle.loads(STATES.read_bytes())  # noqa: S301 - our own cache
    fc = pd.read_parquet(FC)
    squad0 = PS.initial_squad(SEASON, fc[fc["season"] == SEASON], "ensemble", 3)
    log: list = []
    PS.simulate_config(SEASON, fc, "ensemble", squad0, 3, 33, 3, {}, secs=10, label="path", state_log=log)
    st = {e["k"]: e["state"] for e in log if e["k"] in KS}
    STATES.parent.mkdir(parents=True, exist_ok=True)
    STATES.write_bytes(pickle.dumps(st))
    return st


_CTX: dict = {}


def ctx(k: int):
    if "cm" not in _CTX:
        _CTX["cm"] = CF.load()
        _CTX["fc"] = pd.read_parquet(FC)
        _CTX["states"] = pickle.loads(STATES.read_bytes())  # noqa: S301
        _CTX["sd"] = SeasonData(SEASON)
    if k not in _CTX:
        snap = _CTX["sd"].snapshot(k)
        el = snap.players.set_index("id")
        f = _CTX["fc"]
        f = f[(f["season"] == SEASON) & (f["k"] == k)].copy()
        f["element_type"] = f["player_id"].map(el["element_type"])
        f = f.dropna(subset=["element_type"])
        _CTX[k] = (f, el, snap.bootstrap)
    return _CTX[k]


def job(args):
    k, seed, pol = args
    f, el, bootstrap = ctx(k)
    state0 = _CTX["states"][k]
    missing = [p.element for p in state0.picks if p.element not in set(f["player_id"])]  # squad players without a forecast row (no recent minutes): forecast 0, as in policy_sim
    if missing:
        add = pd.DataFrame([{"player_id": pid, "t": t, "ensemble": 0.0, "c_xmins": 0.0, "element_type": int(el.at[pid, "element_type"])} for pid in missing for t in sorted(f["t"].unique())])
        f = pd.concat([f, add], ignore_index=True)
    world = SW.World(f, k, T, SW.WorldParams(), seed, _CTX["cm"].marginals)
    t0 = time.time()
    early_q = float(pol[5:]) if pol.startswith("early") else None
    r = SW.run_path(world, state0, el, bootstrap, policy(pol), H=H, early_q=early_q)
    return {"k": k, "seed": seed, "policy": pol, **{x: r[x] for x in ("net", "terminal", "value", "hits", "transfers", "ft_end", "solve_s")}, "wall_s": round(time.time() - t0, 1)}


def run(args) -> None:
    lo, hi = (int(x) for x in args.seeds.split(":"))
    pols = args.policies.split(",")
    out = OUT / f"g_{args.tag}.jsonl"
    OUT.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["k"], r["seed"], r["policy"]))
    jobs = [(k, s, p) for s in range(lo, hi) for k in KS for p in pols if (k, s, p) not in done]
    print(f"{len(jobs)} paths to run ({len(done)} already done)", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as ex, out.open("a") as fh:
        for n, r in enumerate(ex.map(job, jobs, chunksize=1), 1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            if n % 20 == 0:
                print(f"{n}/{len(jobs)} paths, {time.time() - t0:.0f}s, last wall {r['wall_s']}s", flush=True)


def analyse(args) -> None:
    from elitefpl.evaluation.bootstrap import cluster_bootstrap

    rows = [json.loads(line) for line in (OUT / f"g_{args.tag}.jsonl").read_text().splitlines()]
    df = pd.DataFrame(rows)
    sel_hi = int(args.select_below)
    df["split"] = np.where(df["seed"] < sel_hi, "select", "test")
    res: dict = {"paths": len(df), "policies": sorted(df["policy"].unique().tolist()), "select_seeds_below": sel_hi}
    base = args.base
    piv = df.pivot_table(index=["k", "seed"], columns="policy", values="value")
    for col in ("value", "net", "hits", "transfers", "ft_end", "solve_s"):
        res[f"mean_{col}"] = {p: float(df[df.policy == p][col].mean()) for p in res["policies"]}
    res["paired_vs_base"] = {}
    for p in res["policies"]:
        if p == base:
            continue
        for split in ("select", "test", "all"):
            idx = piv.index if split == "all" else [i for i in piv.index if (i[1] < sel_hi) == (split == "select")]
            d = (piv.loc[idx, p] - piv.loc[idx, base]).dropna()
            cl = np.array([f"{i[0]}" for i in d.index])  # cluster by decision state
            res["paired_vs_base"][f"{p}|{split}"] = cluster_bootstrap(d.to_numpy(), cl, n_boot=4000).as_dict() | {"per_gameweek": float(d.mean() / T)}
    (OUT / f"g_{args.tag}_analysis.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps(res, indent=1, default=float))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["states", "smoke", "run", "analyse"])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seeds", default="0:36")
    ap.add_argument("--policies", default="c0,c1,c2,pure")
    ap.add_argument("--tag", default="main")
    ap.add_argument("--select-below", dest="select_below", default="12")
    ap.add_argument("--base", default="c1")
    a = ap.parse_args()
    if a.cmd == "states":
        s = build_states()
        print({k: (len(v.picks), v.bank, v.free_transfers) for k, v in s.items()})
    elif a.cmd == "smoke":
        build_states()
        for pol in ("c1", "pure"):
            t = time.time()
            r = job((12, 0, pol))
            print(pol, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}, f"{time.time() - t:.0f}s total")
    elif a.cmd == "run":
        build_states()
        run(a)
    else:
        analyse(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
