"""Parallel, cached, deadline-bounded solving of fixed chip schedules (optionally with forced first-week moves).

* One HiGHS thread per worker process (the HiGHS thread pool is fixed per process, and several all-core pools oversubscribe the machine).
* Content-addressed cache: the key is a hash of exactly what the solver sees (pool table, squad, bank, free transfers, options) and of the solver code. A cached solution is reused only if the gap
  it achieved is at least as tight as the gap requested, so a cache hit is never a weaker answer than a fresh solve.
* Tier "screen" drops dominated players (engine/pool.py); tier "full" uses the unrestricted pool, the validated rebuild policy.
* The pool never outlives the deadline: no job starts after it, each solve's time limit is cut to the time left, and hung workers are killed.
"""
from __future__ import annotations

import copy
import hashlib
import json
import multiprocessing as mp
import os
import signal
import threading
import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

CHIPS = ("wc", "fh", "tc", "bb")
_SOLVER_FILES = ("optimise/solver_adapter.py", "optimise/vendor/open_fpl_solver/solver.py", "engine/pool.py")


def code_sha() -> str:
    base = Path(__file__).resolve().parents[1]
    h = hashlib.sha256()
    for f in _SOLVER_FILES:
        h.update((base / f).read_bytes())
    return h.hexdigest()[:16]


class SolveCache:
    def __init__(self, root: Path | None):
        self.root = root
        if root is not None:
            root.mkdir(parents=True, exist_ok=True)

    def get(self, key: str, gap: float) -> dict | None:
        if self.root is None:
            return None
        p = self.root / key[:2] / f"{key}.json"
        try:
            rec = json.loads(p.read_text())
        except (OSError, ValueError):
            return None
        got = rec.get("mip_gap")
        if got is None or got != got or got > gap * 1.0001 + 1e-9:
            return None
        return rec

    def put(self, key: str, rec: dict) -> None:
        if self.root is None or rec.get("objective") is None or rec.get("mip_gap") is None:
            return
        p = self.root / key[:2] / f"{key}.json"
        old = None
        try:
            old = json.loads(p.read_text())
        except (OSError, ValueError):
            pass
        if old is not None and old.get("mip_gap", 1e9) <= rec["mip_gap"] and old.get("objective", -1e18) >= rec["objective"]:
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(f".tmp{os.getpid()}")
        tmp.write_text(json.dumps(rec, separators=(",", ":")))
        tmp.replace(p)


SLEEP_S = 5.0  # the wall clock running this far ahead of the monotonic clock means the Mac slept (macOS stops the monotonic clock in sleep)


def solve_through_sleep(solve: Callable, gap: float) -> tuple:
    """Run ``solve`` and repeat it once if the Mac slept while it ran and it did not reach the requested gap. The solver's own time limit counts time asleep, so a solve frozen part-way stops
    on waking with whatever it had. Returns (result, repeats)."""
    for attempt in (0, 1):
        wall, mono = time.time(), time.monotonic()

        def slept() -> bool:
            return (time.time() - wall) - (time.monotonic() - mono) > SLEEP_S  # noqa: B023 - read before the loop moves on

        try:
            res = solve()
        except Exception:
            if attempt == 0 and slept():
                continue
            raise
        got = res.diagnostics.get("mip_gap")
        if attempt == 1 or not slept() or (got is not None and got <= gap * 1.0001 + 1e-9):
            return res, attempt


# ------------------------------------------------------------------------------------------------ worker side
_W: dict = {}


def drop_wasted_hits(rec: dict, hit_cost: int = 4) -> dict:
    """The model only requires hits >= transfers beyond the free ones, so a solve stopped early can report a deduction for nothing (seen on a solve cut to 7 s). Removing it leaves the same legal
    plan and is strictly better; the free-transfer count does not depend on it."""
    wasted = 0
    for w in rec.get("weeks", []):
        need = 0 if str(w.get("chip") or "").upper() in ("WC", "FH") else max(0, len(w["in"]) - w["free_transfers"])
        if w["hits"] > need:
            wasted += w["hits"] - need
            w["hits"] = need
    if wasted:
        rec["objective"] += hit_cost * wasted
        if rec.get("bound_gap_points") is not None:
            rec["bound_gap_points"] = max(0.0, rec["bound_gap_points"] - hit_cost * wasted)
        rec["wasted_hits_removed"] = wasted
    return rec


def die_with_parent(parent: int, poll_s: float = 2.0) -> None:
    """Exit this worker if the run that started it is gone (killed or crashed), so no orphaned solver keeps memory or CPU. ``parent`` is passed in by the run itself: a worker that asked the
    system after its imports would miss a run killed while it was still starting."""

    def watch() -> None:
        while True:
            try:
                os.kill(parent, 0)
            except OSError:
                os._exit(1)
            time.sleep(poll_s)

    threading.Thread(target=watch, daemon=True).start()


def _init(parent: int, bundle_path: str, engines_dir: str, cache_dir: str | None) -> None:
    from elitefpl.decision import solve as S

    die_with_parent(parent)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    S.init(bundle_path, engines_dir)
    _W.update(cache=SolveCache(Path(cache_dir) if cache_dir else None), code=code_sha(), drop={})


def _options(job: dict, proj, state, boot) -> tuple[dict, list[int]]:
    from elitefpl.engine.pool import dominated_players
    from elitefpl.optimise.chips import CHIP_KEYS, available_chip_windows, pool_for_horizon

    h = int(job.get("horizon", 5))
    gws = proj.gws[:h]
    win = available_chip_windows(state)
    forced = {c: int(g) for c, g in job.get("forced", {}).items()}
    ov = {"objective": "regular", "secs": int(job.get("secs", 120)), "gap": float(job.get("gap", 0.005)), **pool_for_horizon(h), "threads": 1,
          "chip_limits": {c: (1 if c in forced else 0) for c in CHIP_KEYS},
          "forced_chip_gws": {c: ([forced[c]] if c in forced else []) for c in CHIP_KEYS},
          "allowed_chip_gws": {c: [g for g in gws if win[c][0] <= g <= win[c][1]] for c in forced},
          "booked_transfers": [{"gw": gws[0], **x} if "gw" not in x else x for x in job.get("booked", [])]}
    for k in ("num_transfers", "weekly_hit_limit", "only_booked_transfers"):
        if job.get(k) is not None:
            ov[k] = job[k]
    for src, dst in (("locked", "locked"), ("banned", "banned"), ("locked_next", "locked_next_gw"), ("banned_next", "banned_next_gw")):
        if job.get(src):
            ov[dst] = [int(x) for x in job[src]]
    ov.update(job.get("opts", {}))
    if job.get("tier", "full") == "screen":
        key = (job["engine"], job.get("perturb_key"), h)
        if key not in _W["drop"]:
            price = {e["id"]: e["now_cost"] for e in boot["elements"]}
            keep = {p.element for p in state.picks}
            _W["drop"][key] = dominated_players(proj.players, gws, keep, price)
        keep_extra = set(ov.get("locked", [])) | {b.get("transfer_in") for b in ov.get("booked_transfers", [])} | {b.get("transfer_out") for b in ov.get("booked_transfers", [])}
        ov["pool_exclude"] = [i for i in _W["drop"][key] if i not in keep_extra]
    return ov, gws


ENGINES = ("control", "struct", "ridge", "d4", "a1", "d5", "d6", "avg", "cons3")


def _projection(job: dict):
    from elitefpl.decision import solve as S

    if job["engine"] not in ENGINES:  # EngineSet falls back to control for unknown names: refuse instead of silently solving the wrong engine
        raise ValueError(f"unknown engine {job['engine']!r}")
    proj = S.proj_for_engine(job["engine"])
    pert = job.get("perturb")  # {player_id: {gw: multiplier}} applied to a private copy (sensitivity analysis)
    if not pert:
        return proj
    q = copy.deepcopy(proj)
    for pid, by_gw in pert.items():
        for gw, m in by_gw.items():
            q.players.loc[int(pid), f"{int(gw)}_Pts"] *= float(m)
    return q


def _data_key(proj, state, boot, gws, ov) -> str:
    from elitefpl.optimise.solver_adapter import DEFAULT_OPTIONS, build_solver_data

    opt = {**DEFAULT_OPTIONS, **ov, "horizon": len(gws)}
    data = build_solver_data(proj, state, boot, gws, opt)
    md = data["merged_data"].sort_index()
    opts = {k: v for k, v in opt.items() if k not in ("secs", "gap", "threads", "verbose", "pool_exclude")}
    blob = json.dumps({"code": _W["code"], "md": md.to_csv(float_format="%.4f"), "my": data["my_data"], "next": data["next_gw"], "itb": data["itb"], "ft": data["ft"],
                       "opts": opts}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def _solve(job: dict) -> dict:
    from elitefpl.decision import solve as S
    from elitefpl.optimise.solver_adapter import run_solver

    t0 = time.time()
    b = S._G["bundle"]
    state, boot = b["state"], b["bootstrap"]
    meta = {k: job.get(k) for k in ("id", "engine", "tier", "forced", "tags")}
    try:
        proj = _projection(job)
        ov, gws = _options(job, proj, state, boot)
        key = _data_key(proj, state, boot, gws, ov)
        hit = _W["cache"].get(key, ov["gap"])
        if hit is not None:
            return {**drop_wasted_hits(hit), **meta, "cached": True, "key": key, "seconds": round(time.time() - t0, 2)}
        r, repeats = solve_through_sleep(lambda: run_solver(proj, state, boot, horizon=len(gws), label=job["id"], overrides=ov), ov["gap"])
        names = {e["id"]: e["web_name"] for e in boot["elements"]}
        rec = S.serialise(r, names)
        drop_wasted_hits(rec)
        rec.update(mip_gap=r.diagnostics.get("mip_gap"), status=r.diagnostics.get("status"), pool=len(boot["elements"]) - len(ov.get("pool_exclude", [])), solve_seconds=round(float(r.solve_seconds), 2))
        _W["cache"].put(key, rec)
        if repeats:
            meta["repeated_after_sleep"] = repeats
        return {**rec, **meta, "cached": False, "key": key, "seconds": round(time.time() - t0, 2)}
    except Exception as err:  # noqa: BLE001 - a failed job is reported, never fatal
        return {**meta, "error": f"{type(err).__name__}: {str(err)[:300]}", "seconds": round(time.time() - t0, 2)}


# ------------------------------------------------------------------------------------------------ parent side
class Solver:
    """A pool of solver workers kept alive for the whole run (workers hold the bundle, so it is loaded once)."""

    def __init__(self, bundle: Path, engines_dir: Path, cache_dir: Path | None, workers: int):
        self.args = (os.getpid(), str(bundle), str(engines_dir), str(cache_dir) if cache_dir else None)
        self.workers = max(1, int(workers))
        self._ex: ProcessPoolExecutor | None = None
        self.stats = {"jobs": 0, "cache_hits": 0, "errors": 0, "solve_seconds": 0.0, "skipped_deadline": 0, "killed": 0, "repeated_after_sleep": 0}

    def _pool(self) -> ProcessPoolExecutor:
        if self._ex is None:
            self._ex = ProcessPoolExecutor(max_workers=self.workers, mp_context=mp.get_context("spawn"), initializer=_init, initargs=self.args)
        return self._ex

    def run(self, jobs: list[dict], deadline: float | None = None, on_result: Callable[[dict, int, int], None] | None = None, grace: float = 20.0) -> list[dict]:
        """Solve ``jobs`` in order (put the important ones first). ``deadline`` is a time.monotonic() instant: nothing starts after it and each solve's time limit is cut to fit."""
        out: list[dict] = []
        pending: dict = {}
        queue = list(jobs)
        total = len(queue)
        try:
            while queue or pending:
                while queue and len(pending) < self.workers:
                    job = dict(queue.pop(0))
                    if deadline is not None:
                        left = deadline - time.monotonic()
                        if left < 3:
                            self.stats["skipped_deadline"] += 1
                            out.append({"id": job["id"], "engine": job["engine"], "tier": job.get("tier"), "forced": job.get("forced"), "tags": job.get("tags"), "error": "skipped: time budget exhausted"})
                            continue
                        job["secs"] = max(2, min(int(job.get("secs", 120)), int(left)))
                    pending[self._pool().submit(_solve, job)] = job
                if not pending:
                    break
                timeout = None if deadline is None else max(1.0, deadline + grace - time.monotonic())
                done, _ = wait(list(pending), timeout=timeout, return_when=FIRST_COMPLETED)
                if not done:  # past deadline + grace: hung or runaway workers
                    for job in pending.values():
                        out.append({"id": job["id"], "engine": job["engine"], "tier": job.get("tier"), "forced": job.get("forced"), "tags": job.get("tags"), "error": "killed: exceeded the time budget"})
                    self.stats["killed"] += len(pending)
                    pending.clear()
                    queue.clear()
                    self.close(kill=True)
                    break
                for fut in done:
                    job = pending.pop(fut)
                    try:
                        r = fut.result()
                    except BrokenProcessPool as err:
                        r = {"id": job["id"], "engine": job["engine"], "tier": job.get("tier"), "forced": job.get("forced"), "tags": job.get("tags"), "error": f"worker died: {err}"}
                        self.close(kill=True)
                    self.stats["jobs"] += 1
                    self.stats["repeated_after_sleep"] += r.get("repeated_after_sleep", 0)
                    if r.get("cached"):
                        self.stats["cache_hits"] += 1
                    elif "error" in r:
                        self.stats["errors"] += 1
                    else:
                        self.stats["solve_seconds"] += r.get("solve_seconds") or 0
                    out.append(r)
                    if on_result:
                        on_result(r, len(out), total)
        except BaseException:
            self.close(kill=True)
            raise
        return out

    def close(self, kill: bool = False) -> None:
        if self._ex is None:
            return
        if kill:
            for p in list(getattr(self._ex, "_processes", {}).values()):
                try:
                    p.kill()
                except OSError:
                    pass
        self._ex.shutdown(wait=not kill, cancel_futures=True)
        self._ex = None
