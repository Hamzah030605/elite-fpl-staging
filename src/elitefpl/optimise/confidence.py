"""Decision confidence (Stage 3, S3.7): how sure are we, and is a difference a tie or material?

For a choice between a recommended action and an alternative, under the calibrated joint predictive model of Experiment E (absence from the minutes
model of Experiment D, Gaussian copula between players):

  expected advantage        a = E[Y_rec - Y_alt]                                  (points, net of hits)
  outcome sd                s = sd(Y_rec - Y_alt)                                 (what luck can do to the realised difference)
  P(better)                 P(Y_rec > Y_alt) + 0.5 P(tie)
  expected regret           E[max(0, Y_alt - Y_rec)]                              (the cost of having chosen the recommendation)
  uncertainty of a          interval of a over B bootstrap refits of the predictive model on resampled earlier data (epistemic: the model
                            itself is estimated), plus Monte Carlo error
  stability                 share of perturbed re-solves that keep the recommended first move (from the sensitivity analysis, if it was run)
Classification (pre-registered): **statistical tie** if the interval of a contains zero and |a| < 0.5 points; otherwise **material**.
``explain_change`` lists the input changes between two runs that can account for a different recommendation.
"""

from __future__ import annotations

import pickle
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.experiments import mc_calibration as MC
from elitefpl.experiments import xi_opt as X

TIE_POINTS = 0.5
BUNDLE = config.PROCESSED_DIR / "models" / "confidence_E-ens-v3.pkl"
DEFAULT_P_ABS = 0.25


@dataclass
class ConfidenceModel:
    trained_at: str
    marginals: MC.Marginals
    rho: dict
    boot_marginals: list
    training_rows: int


def fit(train: pd.DataFrame, n_boot: int = 20, seed: int = 0) -> ConfidenceModel:
    """``train``: single-fixture lead-0 rows with ensemble, p_abs, actual, actual_minutes, element_type, team, opp, season, k, nfix, lead."""
    marg = MC.Marginals(mode="ens").fit(train, "ensemble", "p_abs")
    rho = MC.fit_correlations(train, marg, "ensemble", "p_abs")
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        ix = rng.integers(0, len(train), len(train))
        boots.append(MC.Marginals(mode="ens").fit(train.iloc[ix], "ensemble", "p_abs"))
    return ConfidenceModel(datetime.now(UTC).isoformat(), marg, rho, boots, len(train))


def save(m: ConfidenceModel, path=None) -> str:
    path = path or BUNDLE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(pickle.dumps(m))
    tmp.replace(path)
    return str(path)


def load(path=None) -> ConfidenceModel:
    return pickle.loads((path or BUNDLE).read_bytes())  # noqa: S301 - our own artefact


def _compare(Yrec: np.ndarray, Yalt: np.ndarray) -> dict:
    d = Yrec - Yalt
    return {"expected_advantage": float(d.mean()), "outcome_sd": float(d.std()), "p_better": float((d > 0).mean() + 0.5 * (d == 0).mean()), "expected_regret": float(np.maximum(-d, 0).mean())}


def _classify(a: float, lo: float, hi: float) -> str:
    return "statistical tie" if (lo <= 0 <= hi and abs(a) < TIE_POINTS) else "material"


def _scenarios(model_marg: MC.Marginals, rho: dict, pool: pd.DataFrame, mu: np.ndarray, p_abs: np.ndarray, n: int, seed: int):
    et = pool["element_type"].to_numpy().astype(int)
    pmf = model_marg.pmf(et, mu, p_abs)
    return MC.draw_joint(pool, pmf, p_abs, rho, n, seed=seed, return_played=True)


def captain_confidence(cm: ConfidenceModel, pool: pd.DataFrame, mu: np.ndarray, p_abs: np.ndarray, n: int = 20000, mult: int = 2) -> dict:
    """``pool``: the XI (player_id, element_type, team, opp, name); the pick is the highest forecast, the alternative the runner-up and the field."""
    Y, _ = _scenarios(cm.marginals, cm.rho, pool, mu, p_abs, n, 11)
    order = np.argsort(-mu)
    i, j = int(order[0]), int(order[1])
    base = _compare(mult * Y[:, i], mult * Y[:, j])
    adv_boot = []
    for k, mb in enumerate(cm.boot_marginals):
        Yb, _ = _scenarios(mb, cm.rho, pool, mu, p_abs, 4000, 100 + k)
        adv_boot.append(float((mult * (Yb[:, i] - Yb[:, j])).mean()))
    lo, hi = np.quantile(adv_boot, [0.025, 0.975])
    names = pool["name"].tolist() if "name" in pool else [str(p) for p in pool["player_id"]]
    best = (Y == Y.max(axis=1, keepdims=True))
    return {"pick": names[i], "runner_up": names[j], **base, "advantage_interval_model_uncertainty": [float(lo), float(hi)], "classification": _classify(base["expected_advantage"], float(lo), float(hi)),
            "p_pick_is_best_of_xi": float((best[:, i] / best.sum(axis=1)).mean()), "p_runner_up_is_best_of_xi": float((best[:, j] / best.sum(axis=1)).mean())}


def squad_points(Y: np.ndarray, P: np.ndarray, et: np.ndarray, xp: np.ndarray) -> np.ndarray:
    """Realised points of a squad in every scenario when the lineup, bench and captain are chosen from the forecasts (the rule a manager follows)."""
    xi, bench, cap, vice = X.deterministic(xp, et, X.enumerate_xis(et))
    return X.realised(Y, P, et, xi, bench, cap, vice)


def transfer_confidence(cm: ConfidenceModel, weeks: list[dict], hits_rec: int, hits_alt: int, n: int = 8000) -> dict:
    """Recommended squad versus an alternative over the next gameweeks. ``weeks`` = [{"pool_rec", "mu_rec", "p_abs_rec", "pool_alt", "mu_alt",
    "p_abs_alt"}, ...] with 15-row pools (player_id, element_type, team, opp); weeks are treated as independent, squads are held fixed."""
    def total(marg, seed):
        tot = np.zeros(n)
        totals = []
        for wk, w in enumerate(weeks):
            Yr, Pr = _scenarios(marg, cm.rho, w["pool_rec"], w["mu_rec"], w["p_abs_rec"], n, seed + wk)
            Ya, Pa = _scenarios(marg, cm.rho, w["pool_alt"], w["mu_alt"], w["p_abs_alt"], n, seed + 50 + wk)
            ra = squad_points(Yr, Pr, w["pool_rec"]["element_type"].to_numpy().astype(int), w["mu_rec"])
            rb = squad_points(Ya, Pa, w["pool_alt"]["element_type"].to_numpy().astype(int), w["mu_alt"])
            totals.append((ra, rb))
        rec = sum(t[0] for t in totals) - 4 * hits_rec
        alt = sum(t[1] for t in totals) - 4 * hits_alt
        del tot
        return rec, alt
    rec, alt = total(cm.marginals, 1000)
    base = _compare(rec, alt)
    boots = []
    for k, mb in enumerate(cm.boot_marginals[:10]):
        r, a = total(mb, 3000 + 10 * k)
        boots.append(float((r - a).mean()))
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return {**base, "advantage_interval_model_uncertainty": [float(lo), float(hi)], "classification": _classify(base["expected_advantage"], float(lo), float(hi)), "weeks": len(weeks)}


def explain_change(prev: dict, cur: dict, prev_players: pd.DataFrame | None = None, cur_players: pd.DataFrame | None = None) -> list[str]:
    """Plain-language reasons a recommendation may differ between two runs (inputs first, then the decision itself)."""
    out: list[str] = []
    fp, fc = prev["plans"]["recommended"]["gw_plans"][0], cur["plans"]["recommended"]["gw_plans"][0]
    if prev.get("squad_state", {}).get("free_transfers") != cur.get("squad_state", {}).get("free_transfers"):
        out.append(f"free transfers {prev['squad_state'].get('free_transfers')} -> {cur['squad_state'].get('free_transfers')}")
    if sorted(p["element"] for p in prev.get("squad_state", {}).get("picks", [])) != sorted(p["element"] for p in cur.get("squad_state", {}).get("picks", [])):
        out.append("the squad changed (a transfer or chip was made)")
    if prev_players is not None and cur_players is not None:
        a, b = prev_players.set_index("id"), cur_players.set_index("id")
        watch = set(fp.get("lineup", []) + fp.get("bench", []) + fc.get("lineup", []) + fc.get("bench", []) + fc.get("transfers_in", []) + fp.get("transfers_in", []))
        for pid in sorted(watch & set(a.index) & set(b.index)):
            x, y = a.loc[pid], b.loc[pid]
            if x.get("status") != y.get("status") or (x.get("news") or "") != (y.get("news") or ""):
                out.append(f"{y.get('web_name')}: availability {x.get('status')} -> {y.get('status')} ({(y.get('news') or '').strip()[:60]})")
            if int(x.get("now_cost", 0)) != int(y.get("now_cost", 0)):
                out.append(f"{y.get('web_name')}: price {int(x['now_cost']) / 10:.1f} -> {int(y['now_cost']) / 10:.1f}")
    if prev.get("model") != cur.get("model"):
        out.append(f"model {prev.get('model')} -> {cur.get('model')}")
    if (fp.get("transfers_in"), fp.get("transfers_out")) != (fc.get("transfers_in"), fc.get("transfers_out")):
        out.append(f"transfers {fp.get('transfers_out_names')}->{fp.get('transfers_in_names')} became {fc.get('transfers_out_names')}->{fc.get('transfers_in_names')}")
    if fp.get("captain") != fc.get("captain"):
        out.append(f"captain {fp.get('captain_name')} -> {fc.get('captain_name')}")
    if not out:
        out.append("no input or decision change")
    return out
