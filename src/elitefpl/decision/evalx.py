"""Evaluation of squads and plans on saved forecasts: engines, best XI, chips, horizons, automatic substitutions (read-only; no pipeline, no solver)."""

from __future__ import annotations

import itertools
import os
from pathlib import Path

import numpy as np
import pandas as pd

FORM = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]
DERIVED = {"avg": ("control", "d4"), "cons3": ("control", "d4", "ridge")}
NATIVE = ("control", "struct", "ridge", "d4", "a1", "d5", "d6")
ALL_ENGINES = (*NATIVE, *DERIVED)


class EngineSet:
    """Forecast engines on one frozen information set. ``frame`` is long: player_id, t and one column per engine, plus xmins, xmins_d4 and sd.
    A challenger that only forecasts the first few gameweeks carries the control value beyond its horizon (stated in the manifest, ``native_leads``)."""

    def __init__(self, frame: pd.DataFrame, players: pd.DataFrame):
        self.frame = frame
        self.players = players.set_index("id") if "id" in players.columns else players
        self.pos = self.players["element_type"].to_dict()
        self.name = self.players["web_name"].to_dict()
        self.team = self.players["team"].to_dict()
        self._by_t = {int(t): g.set_index("player_id") for t, g in frame.groupby("t")}
        self.weeks = sorted(self._by_t)

    def vec(self, eng: str, t: int) -> pd.Series:
        g = self._by_t[int(t)]
        if eng in DERIVED:
            v = sum(g[c].astype(float).fillna(g["control"]) for c in DERIVED[eng]) / len(DERIVED[eng])
        else:
            v = g[eng].astype(float).fillna(g["control"]) if eng in g else g["control"].astype(float)
        return v.fillna(0.0).clip(lower=0.0)

    def native_weeks(self, eng: str) -> set[int]:
        """Weeks in which ``eng`` forecasts something of its own. A column that is empty, or identical to control for every player, carries control's value (it is a copy, not evidence)."""
        if eng in DERIVED or eng == "control" or eng not in self.frame.columns:
            return set(self.weeks) if eng == "control" else set()
        out = set()
        for t, g in self._by_t.items():
            col = g[eng].astype(float)
            if col.notna().any() and (col - g["control"].astype(float)).abs().max() > 1e-9:
                out.add(int(t))
        return out

    def mins(self, eng: str, t: int) -> pd.Series:
        g = self._by_t[int(t)]
        m = g["xmins_d4"] if eng in ("d4", "d5", "d6", "a1", "avg", "cons3") and "xmins_d4" in g else g["xmins"]
        return m.astype(float).fillna(g["xmins"].astype(float)).fillna(0.0)

    def sd(self, t: int) -> pd.Series:
        return self._by_t[int(t)]["sd"].astype(float).fillna(2.0)


# ---------------------------------------------------------------------------------------------- best XI, chips, plans
def best_xi(ids, vec, pos, formations=FORM):
    """Best legal XI + doubled captain from a 15-man squad under one forecast vector: (value, xi (GK first), formation, captain, vice)."""
    by = {t: sorted((i for i in ids if pos[i] == t), key=lambda i: -vec.get(i, 0.0)) for t in (1, 2, 3, 4)}
    best = (-1.0, None, None, None, None)
    for d, m, f in formations:
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f or not by[1]:
            continue
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
        order = sorted(xi[1:], key=lambda i: -vec.get(i, 0.0))
        v = sum(vec.get(i, 0.0) for i in xi) + vec.get(order[0], 0.0)
        if v > best[0]:
            best = (v, xi, (d, m, f), order[0], order[1])
    return best


def week_value(ids, vec, pos, chip: str | None = None) -> float:
    """Expected points of one gameweek for a 15-man squad: best XI, captain doubled (tripled under the Triple Captain), all fifteen under the Bench Boost."""
    v, xi, _, cap, _ = best_xi(ids, vec, pos)
    chip = chip.lower() if isinstance(chip, str) else chip
    if chip == "bb":
        return float(v + sum(vec.get(i, 0.0) for i in ids if i not in xi))
    if chip == "tc":
        return float(v + vec.get(cap, 0.0))
    return float(v)


def plan_values(weeks: list[dict], es: EngineSet, eng: str, hit_cost: int = 4) -> dict:
    """Per-week and cumulative expected points of a plan under one engine. ``weeks``: dicts with gw, chip, hits and the fifteen ids of the squad that week (xi_ids + bench_ids).
    The XI and captain are re-chosen by the engine (as a manager who believed that engine would). Hits are charged; the net is gross minus hits."""
    rows = []
    for w in weeks:
        ids = list(w["xi_ids"]) + list(w["bench_ids"])
        g = week_value(ids, es.vec(eng, w["gw"]), es.pos, (w.get("chip") or None))
        rows.append({"gw": w["gw"], "gross": g, "hits": int(w.get("hits") or 0), "net": g - hit_cost * int(w.get("hits") or 0)})
    return {"weeks": rows, "gross": sum(r["gross"] for r in rows), "net": sum(r["net"] for r in rows)}


def held_squad_value(ids, es: EngineSet, eng: str, gws: list[int]) -> list[float]:
    """Best XI + captain each week with the squad held (no transfers, no chips): the forecast-backed continuation beyond the optimised window."""
    return [week_value(ids, es.vec(eng, g), es.pos) for g in gws if g in es.weeks]


def horizon_table(weeks: list[dict], es: EngineSet, eng: str, first: int, horizons: dict[str, int], extend_to: int) -> dict:
    """Cumulative net expected points of one plan over named horizons. Beyond the plan's last week the end-of-window squad is held (forecast-backed, no transfers/chips)."""
    pv = plan_values(weeks, es, eng)
    per = {r["gw"]: r["net"] for r in pv["weeks"]}
    last = max(per)
    perm = [w for w in weeks if str(w.get("chip") or "").lower() != "fh"]  # a Free Hit squad reverts after its week: hold the last permanent squad
    end_w = (perm or weeks)[-1]
    end_ids = list(end_w["xi_ids"]) + list(end_w["bench_ids"])
    for g in range(last + 1, extend_to + 1):
        if g in es.weeks:
            per[g] = week_value(end_ids, es.vec(eng, g), es.pos)
    out = {}
    for name, h in horizons.items():
        gws = [g for g in per if first <= g <= h]
        out[name] = {"net": sum(per[g] for g in gws), "gws": [min(gws), max(gws)] if gws else None, "n_weeks": len(gws)}
    return out


def squad_diff_sd(xi_a, xi_b, sd: pd.Series) -> float:
    """Standard deviation of the one-week points difference of two XIs, treating players as independent (a simplification: shared fixtures correlate teammates)."""
    only = set(xi_a) ^ set(xi_b)
    return float(np.sqrt(sum(float(sd.get(i, 2.0)) ** 2 for i in only)))


# ---------------------------------------------------------------------------------------------- automatic substitutions
class AutoSub:
    """Automatic-substitution-aware expected points of one gameweek (the GW14 implementation, generalised): the chance a player plays any minutes is calibrated on the archive
    from expected minutes (separately for goalkeepers and outfield players); points when playing = forecast / that chance (capped for rarely used players); independent
    appearances; FPL substitution rules (GK1/GK2, outfield bench in priority order, at least 3 DEF, 2 MID, 1 FWD); the vice-captain takes the armband if the captain does not play.
    ``scale`` multiplies the no-play risk (1.0 archive rate; 0.5 halves it). Common random numbers make squad comparisons paired."""

    def __init__(self, es: EngineSet, archive: Path | None = None, seed: int = 15, n: int = 6000):
        arch = archive or Path(os.environ.get("ELITEFPL_ARCHIVE_FRAME", Path(__file__).resolve().parents[3] / "data" / "processed" / "v2" / "stage2_frame.parquet"))
        s = pd.read_parquet(arch, columns=["k", "t", "c_xmins", "actual_minutes", "element_type"])
        s = s[(s.k == s.t) & (s.k >= 6) & s.c_xmins.notna() & s.actual_minutes.notna()].copy()
        edges = [0, 2, 5, 10, 20, 30, 40, 50, 60, 70, 75, 80, 85, 200]
        s["b"] = pd.cut(s.c_xmins, edges, include_lowest=True)
        s["gk"] = s.element_type == 1
        self.cal = {g: s[s.gk == g].groupby("b", observed=True).agg(x=("c_xmins", "mean"), p=("actual_minutes", lambda v: (v > 0).mean())) for g in (True, False)}
        self.es, self.n = es, n
        self.shift = 0.0  # minutes added to every expected-minutes value (a negative shift is the expected-minutes sensitivity test)
        rng = np.random.default_rng(seed)
        self.U = {int(i): rng.random(n) for i in es.players.index}
        self.pos = es.pos

    def p_play(self, m: float, gk: bool, scale: float = 1.0) -> float:
        c = self.cal[bool(gk)]
        p = float(np.interp(m, c.x.values, np.maximum.accumulate(c.p.values)))
        return 1 - (1 - p) * scale

    def prep(self, ids, eng: str, t: int, scale: float = 1.0):
        mu, mn = self.es.vec(eng, t), self.es.mins(eng, t)
        P = {i: self.p_play(max(0.0, float(mn.get(i, 0.0)) + self.shift), self.pos[i] == 1, scale) for i in ids}
        cond = {i: (min(mu.get(i, 0.0) / max(P[i], 1e-6), 3.5) if P[i] < 0.3 else mu.get(i, 0.0) / P[i]) for i in ids}
        return P, cond

    def evaluate(self, xi, bench, cap, vice, P, cond, n: int | None = None, chip: str | None = None):
        """xi: 11 ids (GK first); bench: [GK2, o1, o2, o3] in priority order. Returns (mean points, mean without substitutions, P(all XI play), mean XI not playing, samples)."""
        n = min(n or self.n, self.n)
        pos = self.pos
        plays = {i: self.U[i][:n] < P[i] for i in set(xi) | set(bench)}
        out = np.zeros(n)
        out0 = np.zeros(n)
        allp = np.ones(n, bool)
        nbad = np.zeros(n)
        chip = chip.lower() if isinstance(chip, str) else chip
        capmult = 2.0 if chip != "tc" else 3.0
        for s in range(n):
            cur = list(xi)
            pl = {i: bool(plays[i][s]) for i in plays}
            if not pl[cur[0]] and pl[bench[0]]:
                cur[0] = bench[0]
            d = sum(1 for i in cur if pos[i] == 2)
            m = sum(1 for i in cur if pos[i] == 3)
            f = sum(1 for i in cur if pos[i] == 4)
            for b in bench[1:]:
                if not pl[b]:
                    continue
                for j in range(1, 11):
                    i = cur[j]
                    if pl[i]:
                        continue
                    nd, nm, nf = d - (pos[i] == 2) + (pos[b] == 2), m - (pos[i] == 3) + (pos[b] == 3), f - (pos[i] == 4) + (pos[b] == 4)
                    if nd >= 3 and nm >= 2 and nf >= 1:
                        cur[j] = b
                        d, m, f = nd, nm, nf
                        break
            v = sum(cond[i] for i in cur if pl[i])
            if chip == "bb":  # every bench player who plays also scores; nothing to substitute
                v = sum(cond[i] for i in set(xi) | set(bench) if pl[i])
            c = cap if pl[cap] else (vice if pl[vice] else None)
            if c is not None and (c in cur or chip == "bb"):
                v += (capmult - 1.0) * cond[c]
            out[s] = v
            out0[s] = sum(cond[i] for i in xi if pl[i]) + ((capmult - 1.0) * cond[cap] if pl[cap] else 0.0)
            allp[s] = all(pl[i] for i in xi)
            nbad[s] = sum(1 for i in xi if not pl[i])
        return float(out.mean()), float(out0.mean()), float(allp.mean()), float(nbad.mean()), out

    def best_setup(self, ids, eng: str, t: int, scale: float = 1.0, top_forms: int = 3, n_inner: int = 1500, chip: str | None = None):
        """XI, bench order, captain and vice that maximise the substitution-aware expectation (top formations by plain forecast; every bench permutation)."""
        mu = self.es.vec(eng, t)
        P, cond = self.prep(ids, eng, t, scale)
        by = {k: sorted((i for i in ids if self.pos[i] == k), key=lambda i: -mu.get(i, 0.0)) for k in (1, 2, 3, 4)}
        cands = []
        for d, m, f in FORM:
            if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f:
                continue
            xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
            cands.append((sum(mu.get(i, 0.0) for i in xi) + max(mu.get(i, 0.0) for i in xi), xi, (d, m, f)))
        cands.sort(key=lambda z: -z[0])
        best = None
        for _, xi, form in cands[:top_forms]:
            rest = [i for i in ids if i not in xi]
            gk2 = [i for i in rest if self.pos[i] == 1][0]
            outf = [i for i in rest if self.pos[i] != 1]
            order = sorted(xi[1:], key=lambda i: -mu.get(i, 0.0))
            for cap, vice in ((order[0], order[1]), (order[1], order[0])):
                for perm in itertools.permutations(outf):
                    r = self.evaluate(xi, [gk2, *perm], cap, vice, P, cond, n=n_inner, chip=chip)
                    if best is None or r[0] > best[0]:
                        best = (r[0], xi, [gk2, *perm], cap, vice, form)
        return best, P, cond

    def full(self, ids, eng: str, t: int, scale: float = 1.0, chip: str | None = None) -> dict:
        best, P, cond = self.best_setup(ids, eng, t, scale, chip=chip)
        r = self.evaluate(best[1], best[2], best[3], best[4], P, cond, chip=chip)
        plain = self.es.vec(eng, t)
        det = sum(plain.get(i, 0.0) for i in best[1]) + plain.get(best[3], 0.0)
        return {"autosub_xp": r[0], "no_autosub_xp": r[1], "gain": r[0] - r[1], "deterministic_xp": float(det), "p_all_xi_play": r[2], "exp_xi_not_playing": r[3],
                "xi": [int(i) for i in best[1]], "bench": [int(i) for i in best[2]], "captain": int(best[3]), "vice": int(best[4]), "formation": best[5], "samples": r[4]}
