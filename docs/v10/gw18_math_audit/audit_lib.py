"""GW18 mathematical audit library (analysis only; deployed code untouched). Reproduces the pack's paired Monte Carlo exactly at default settings and adds switches for the audit."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "elite-fpl-staging-2/src"))
from elitefpl import config  # noqa: E402
from elitefpl.data.fpl_client import FPLClient  # noqa: E402
from elitefpl.data.myteam import load_squad_state  # noqa: E402
from elitefpl.decision.evalx import AutoSub, best_xi  # noqa: E402
from elitefpl.engine import evaluate as EV  # noqa: E402
from elitefpl.engine import investigate as INV  # noqa: E402
from elitefpl.engine import suspension_tree as ST  # noqa: E402
import itertools  # noqa: E402

STRATS = [("BB18, no transfers", "control|moves0:bb"), ("BB18, 1 transfer", "control|moves1:bb"), ("BB18, 2 transfers", "control|moves2:bb"), ("BB18, 3 transfers (-4)", "control|moves3:bb"),
          ("Roll, BB19", "control|moves0:none"), ("1 transfer, BB19", "control|moves1:none"), ("2 transfers, BB19", "control|moves2:none"), ("3 transfers (-4), BB19", "control|moves3:none")]
P_INJ_UNFLAGGED = 0.025


class World:
    def __init__(self, run: Path):
        self.run = run
        self.es = EV.load_engines(run)
        frozen = run / "frozen"
        self.boot = json.loads((frozen / "bootstrap-static.json").read_text())["data"]
        self.fx = json.loads((frozen / "fixtures.json").read_text())["data"]
        client = FPLClient(cache_dir=frozen, offline=True)
        self.state = load_squad_state(config.MANAGER_ID, client, bootstrap=self.boot, force=False)
        self.el = {e["id"]: e for e in self.boot["elements"]}
        self.sell0 = {p.element: p.selling_price for p in self.state.picks}
        self.price = {i: e["now_cost"] for i, e in self.el.items()}
        self.team = {i: e["team"] for i, e in self.el.items()}
        self.plans = {r["id"]: r for r in json.loads((run / "solves.json").read_text()) if "weeks" in r}
        self.rec = json.loads((run / "recommendation.json").read_text())
        self.G0 = self.rec["event"]
        self.strat = [(lab, pid, self.plans[pid]) for lab, pid in STRATS if pid in self.plans]
        self.auto = AutoSub(self.es, seed=self.G0, n=3000)
        squad_all = sorted({i for _, _, p in self.strat for w in p["weeks"] for i in w["xi_ids"] + w["bench_ids"]} | {p.element for p in self.state.picks})
        self.risk_all = INV.suspension_exposure(squad_all, self.el, self.fx)
        self.U = sorted({i for _, _, p in self.strat for w in p["weeks"][:2] for i in w["xi_ids"] + w["bench_ids"]} | set(self.es.players.index[self.es.vec("control", self.G0 + 1) > 1.0]))
        vec19 = self.es.vec("control", self.G0 + 1)
        self.pool = [i for i, e in self.el.items() if e["status"] in ("a", "d") and float(vec19.get(i, 0.0)) > 1.0]
        self.name = lambda i: self.el[i]["web_name"]
        sh = pd.read_parquet(run / "shadow_minutes_M1.parquet")
        self.m1_ratio = {int(r.player_id): float(r.ratio) for r in sh.itertuples()}
        self.m1_p = {int(r.player_id): float(r.p_m1) for r in sh.itertuples()}
        self.model_p = {int(r.player_id): float(r.p_start) for r in sh.itertuples()}


def best_response_fixed(ids, banned, vec, pos, team, price, sell, bank, free, pool, chip=None, hit_cost=4.0, top_n=6):
    """Audit-local copy of suspension_tree.best_response with ONE change: replacement candidates are filtered for affordability BEFORE the top-n cut (the deployed version cuts to the top-n by points first, so cheap enablers are never considered)."""
    base = ST._week_value(ids, vec, pos, banned, chip)
    best = {"value": base, "moves": [], "hits": 0, "net": base}
    outs_sorted = sorted(banned, key=lambda i: -float(vec.get(i, 0.0)))
    ranked = {k: sorted((p for p in pool if pos[p] == k and p not in ids), key=lambda p: -float(vec.get(p, 0.0))) for k in (1, 2, 3, 4)}
    for n_moves in range(1, min(len(outs_sorted), free + 1) + 1):
        hits = max(0, n_moves - free)
        for outs in itertools.combinations(outs_sorted, n_moves):
            funds = bank + sum(sell[o] for o in outs)
            options = [[p for p in ranked[pos[o]] if price[p] <= funds][:top_n] for o in outs]
            for ins in itertools.product(*options):
                if len(set(ins)) < len(ins):
                    continue
                if funds < sum(price[i] for i in ins):
                    continue
                new = [i for i in ids if i not in outs] + list(ins)
                teams = {}
                for i in new:
                    teams[team[i]] = teams.get(team[i], 0) + 1
                if max(teams.values()) > 3:
                    continue
                v = ST._week_value(new, vec, pos, banned - set(outs), chip)
                net = v - hit_cost * hits
                if net > best["net"] + 1e-9:
                    best = {"value": v, "moves": [(int(o), int(i)) for o, i in zip(outs, ins)], "hits": hits, "net": net}
    best["no_response"] = base
    best["gain"] = best["net"] - base
    return best


def autosub_week(w: World, xi, bench_order, cap, vice, pts, m):
    """Vectorised automatic substitutions for a normal week. pts: id -> array (0.0 exactly = did not play). Goalkeeper slot only swaps with the second goalkeeper; outfield swaps keep a legal formation; vice-captain doubles if the captain did not play."""
    pos = w.es.pos
    played = {i: pts[i] != 0.0 for i in set(xi) | set(bench_order)}
    total = sum(pts[i] for i in xi)
    cnt = {k: np.full(m, sum(1 for i in xi if pos[i] == k)) for k in (2, 3, 4)}
    mins = {2: 3, 3: 2, 4: 1}
    used = {b: np.zeros(m, bool) for b in bench_order}
    gk = next(i for i in xi if pos[i] == 1)
    for b in bench_order:
        if pos[b] == 1:
            take = ~played[gk] & played[b] & ~used[b]
            total = total + np.where(take, pts[b], 0.0)
            used[b] = used[b] | take
    for s in [i for i in xi if pos[i] != 1]:
        miss = ~played[s]
        done = np.zeros(m, bool)
        for b in bench_order:
            if pos[b] == 1:
                continue
            ok = miss & ~done & played[b] & ~used[b]
            new_cnt = {k: cnt[k] - (1 if pos[s] == k else 0) + (1 if pos[b] == k else 0) for k in (2, 3, 4)}
            valid = np.ones(m, bool)
            for k in (2, 3, 4):
                valid &= new_cnt[k] >= mins[k]
            take = ok & valid
            total = total + np.where(take, pts[b], 0.0)
            for k in (2, 3, 4):
                cnt[k] = np.where(take, new_cnt[k], cnt[k])
            used[b] = used[b] | take
            done = done | take
    capp = np.where(played[cap], pts[cap], pts[vice])
    return total + capp


def simulate(w: World, n: int, seed: int = 18, *, book_scale=1.0, book_cond=False, p_inj_unflagged=P_INJ_UNFLAGGED, inj_flagged=True, ban_on=True, inj_on=True, resp_on=True, red=0.0,
             avail_mult: dict | None = None, mu_mult: dict | None = None, bank_fix=False, book_flat=None, ext=False, autosub=False, no_double_count=False, free_override: int | None = None, ext_seed=777, resp_fixed=False, safe_pool=False) -> dict:
    es, G0, el = w.es, w.G0, w.el
    rng = np.random.default_rng(seed)
    am = avail_mult or {}
    mm = mu_mult or {}
    vec18 = es.vec("control", G0)
    vec19 = es.vec("control", G0 + 1)
    if mm:
        vec18 = vec18 * pd.Series({i: mm.get(i, 1.0) for i in vec18.index})
        vec19 = vec19 * pd.Series({i: mm.get(i, 1.0) for i in vec19.index})
    risk = {r["id"]: r for r in w.risk_all}

    def pp(i, t, mn):
        v = max(w.auto.p_play(float(mn.get(i, 0)), es.pos[i] == 1), 0.02)
        return min(0.99, v * am.get(i, 1.0))

    def draw(t, vec):
        mn, sd = es.mins("control", t), es.sd(t)
        out = {}
        for i in w.U:
            Pp = pp(i, t, mn)
            Pdraw = Pp
            mu_i = float(vec.get(i, 0.0))
            if no_double_count and t == G0 + 1:
                pb = min(0.99, risk[i]["p_booked_per_match"] * book_scale) if i in risk else 0.0
                pi_ = p_inj_unflagged if el[i]["status"] == "a" else 0.0
                Pdraw = min(0.99, Pp / ((1 - pb) * (1 - pi_)))
            cond = mu_i / Pp
            sdc = np.sqrt(max(0.5, (float(sd.get(i, 2.0)) ** 2 + mu_i ** 2) / Pp - cond ** 2))
            out[i] = np.where(rng.random(n) < Pdraw, np.maximum(-2.0, rng.normal(cond, sdc, n)), 0.0)
        return out
    pts18, pts19 = draw(G0, vec18), draw(G0 + 1, vec19)
    book = {r["id"]: rng.random(n) < min(1.0, (book_flat if book_flat is not None else r["p_booked_per_match"]) * book_scale) for r in w.risk_all}
    if book_cond:
        book = {i: b & (pts18[i] != 0.0) for i, b in book.items()}
    p_inj = {i: ((1 - (el[i].get("chance_of_playing_next_round") or 0) / 100) if (el[i]["status"] != "a" and el[i].get("chance_of_playing_next_round") is not None) else (0.0 if el[i]["status"] == "a" else 0.5)) for i in w.U}
    p_inj = {i: (p_inj_unflagged if el[i]["status"] == "a" else (v if inj_flagged else 0.0)) for i, v in p_inj.items()}
    inj = {i: rng.random(n) < p_inj[i] for i in w.U}
    rr = np.random.default_rng(seed + 99)
    redc = {i: (rr.random(n) < red) & (pts18[i] != 0.0) for i in w.U} if red > 0 else {}
    pool, memo = ([i for i in w.pool if i not in risk] if safe_pool else w.pool), {}
    price, team, sell0 = w.price, w.team, w.sell0

    def team_value(ids, chip, outs, sub, idx):
        vals = pd.Series({i: (0.0 if i in outs else float(vec19.get(i, 0.0))) for i in ids})
        if chip == "bb":
            cap = max((i for i in ids if i not in outs and es.pos[i] != 1), key=lambda i: vals[i])
            if autosub:
                vice = max((i for i in ids if i not in outs and es.pos[i] != 1 and i != cap), key=lambda i: vals[i])
                allp = sum(sub[i] for i in ids if i not in outs)
                return allp + np.where(sub[cap] != 0.0, sub[cap], sub[vice])
            return sum(sub[i] for i in ids if i not in outs) + sub[cap]
        v, xi, _, cap, vice = best_xi(ids, vals, es.pos)
        if autosub:
            bench = sorted((i for i in ids if i not in xi and i not in outs), key=lambda i: (es.pos[i] != 1, -vals[i]))
            bench = [b for b in bench if es.pos[b] == 1] + [b for b in bench if es.pos[b] != 1]
            xi2 = [i for i in xi if i not in outs]
            return autosub_week(w, xi, bench, cap if cap not in outs else vice, vice, {i: (np.zeros(len(idx)) if i in outs else sub[i]) for i in ids}, len(idx))
        return sum(sub[i] for i in xi if i not in outs) + (sub[cap] if cap not in outs else 0.0)

    res = {}
    for lab, pid, p in w.strat:
        wk = p["weeks"]
        ids18 = wk[0]["xi_ids"] + wk[0]["bench_ids"]
        chip18 = "bb" if str(wk[0].get("chip") or "").lower() == "bb" else None
        mu18 = vec18
        if chip18 == "bb":
            cap = max((i for i in ids18 if es.pos[i] != 1), key=lambda i: float(mu18.get(i, 0)))
            if autosub:
                vice = max((i for i in ids18 if es.pos[i] != 1 and i != cap), key=lambda i: float(mu18.get(i, 0)))
                g18 = sum(pts18[i] for i in ids18) + np.where(pts18[cap] != 0.0, pts18[cap], pts18[vice])
            else:
                g18 = sum(pts18[i] for i in ids18) + pts18[cap]
        else:
            v, xi, _, cap, vice = best_xi(ids18, mu18, es.pos)
            if autosub:
                bench = sorted((i for i in ids18 if i not in xi), key=lambda i: -float(mu18.get(i, 0)))
                bench = [b for b in bench if es.pos[b] == 1] + [b for b in bench if es.pos[b] != 1]
                g18 = autosub_week(w, xi, bench, cap, vice, pts18, n)
            else:
                g18 = sum(pts18[i] for i in xi) + pts18[cap]
        w1 = wk[1]
        ids19 = w1["xi_ids"] + w1["bench_ids"]
        chip19 = "bb" if str(w1.get("chip") or "").lower() == "bb" else None
        bank = int(round(float((w1["itb_after"] if bank_fix else wk[0]["itb_after"])) * 10))
        sell = {i: sell0.get(i, price[i]) for i in ids19}
        free = max(0, int(w1.get("free_transfers", 1)) - len(w1.get("in", [])))
        if free_override is not None:
            free = free_override
        keys: dict = {}
        for s in range(n):
            out = frozenset([i for i in ids19 if ((i in book and ban_on and book[i][s]) or (inj_on and inj.get(i, np.zeros(n, bool))[s]) or (i in redc and redc[i][s]))])
            keys.setdefault(out, []).append(s)
        g19 = np.zeros(n)
        hits19 = np.zeros(n)
        nmoves = np.zeros(n)
        gain = np.zeros(n)
        for out, idx in keys.items():
            idx = np.array(idx)
            mk = (pid, out)
            if mk not in memo:
                memo[mk] = (best_response_fixed if resp_fixed else ST.best_response)(ids19, set(out), vec19, es.pos, team, price, sell, bank, free, pool, chip19, top_n=6) if (out and resp_on) else {"moves": [], "hits": 0, "net": None, "no_response": None, "gain": 0.0}
            resp = memo[mk]
            sq = list(ids19)
            for o, i in resp["moves"]:
                sq[sq.index(o)] = i
            outs_after = set(out) - {o for o, _ in resp["moves"]}
            sub = {i: pts19[i][idx] for i in sq}
            g19[idx] = team_value(sq, chip19, outs_after, sub, idx)
            hits19[idx] = resp["hits"]
            nmoves[idx] = len(resp["moves"])
            gain[idx] = resp.get("gain", 0.0)
        total = g18 + g19 - 4 * (wk[0]["hits"] + hits19)
        r = {"g18": g18, "g19": g19, "total": total, "hits19": hits19, "nmoves": nmoves, "resp_gain": gain, "p_nobody_out": float(sum(len(ix) for k, ix in keys.items() if not k) / n), "n_out_dist": {}, "keys": {k: len(ix) for k, ix in keys.items()}}
        for k, ix in keys.items():
            r["n_out_dist"][len(k)] = r["n_out_dist"].get(len(k), 0) + len(ix)
        if ext:
            r["ext"] = ext_points(w, wk, n, ext_seed, mm, autosub)
            r["total5"] = total + r["ext"]
        res[lab] = r
    return res


_EXT_CACHE: dict = {}


def ext_points(w: World, wk, n, seed, mm, autosub=False) -> np.ndarray:
    """Points of the plan's own squads in GW20-22 (no further bans/injuries beyond the GW19 world; planned hits charged). Common random numbers across strategies: one draw per (player, week)."""
    es = w.es
    tot = np.zeros(n)
    for wi in wk[2:5]:
        t = wi["gw"]
        key = (t, seed, bool(mm))
        if key not in _EXT_CACHE:
            rng = np.random.default_rng(seed + t)
            vec = es.vec("control", t)
            mn, sd = es.mins("control", t), es.sd(t)
            d = {}
            for i in es.players.index:
                mu_i = float(vec.get(i, 0.0)) * mm.get(i, 1.0)
                if mu_i <= 0.3:
                    d[i] = np.zeros(n)
                    continue
                Pp = min(0.99, max(w.auto.p_play(float(mn.get(i, 0)), es.pos[i] == 1), 0.02) * (1.0))
                cond = mu_i / Pp
                sdc = np.sqrt(max(0.5, (float(sd.get(i, 2.0)) ** 2 + mu_i ** 2) / Pp - cond ** 2))
                d[i] = np.where(rng.random(n) < Pp, np.maximum(-2.0, rng.normal(cond, sdc, n)), 0.0)
            _EXT_CACHE[key] = d
        d = _EXT_CACHE[key]
        ids = wi["xi_ids"] + wi["bench_ids"]
        vec = es.vec("control", t) * pd.Series({i: mm.get(i, 1.0) for i in es.vec("control", t).index}) if mm else es.vec("control", t)
        v, xi, _, cap, vice = best_xi(ids, vec, es.pos)
        if autosub:
            bench = sorted((i for i in ids if i not in xi), key=lambda i: -float(vec.get(i, 0)))
            bench = [b for b in bench if es.pos[b] == 1] + [b for b in bench if es.pos[b] != 1]
            tot = tot + autosub_week(w, xi, bench, cap, vice, {i: d.get(i, np.zeros(n)) for i in ids}, n) - 4 * wi["hits"]
        else:
            tot = tot + sum(d.get(i, np.zeros(n)) for i in xi) + d.get(cap, np.zeros(n)) - 4 * wi["hits"]
    return tot


def summarize(res: dict, a: str, b: str, n: int) -> dict:
    d = res[a]["total"] - res[b]["total"]
    return {"mean": d.mean(), "median": float(np.median(d)), "sd": d.std(), "p5": float(np.quantile(d, .05)), "p95": float(np.quantile(d, .95)), "P(a>b)": float((d > 0).mean()), "P(a=b)": float((d == 0).mean()),
            "regret_choose_a": float(np.maximum(-d, 0).mean()), "regret_choose_b": float(np.maximum(d, 0).mean()), "se_mean": d.std() / np.sqrt(n), "se_P": float(np.sqrt((d > 0).mean() * (1 - (d > 0).mean()) / n))}
