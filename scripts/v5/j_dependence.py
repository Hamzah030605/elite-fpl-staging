"""Experiment J (targeted test): does dependence between players change any lineup / bench / captain decision of the GW14 recommended squad?

Theory: expected points are linear in each player's points, so correlation between players' *points* cannot change any decision that maximises the mean; dependence can matter only through the
nonlinear rules (automatic substitutions, vice-captain inheritance) via *correlated absences*. Nothing in the project models correlated absences (E's copula correlates points; absences are drawn
independently), so this test imposes them as a stress test with identical marginals: with probability lam a player's absence uses his club's shared uniform instead of his own (lam = 0 independent;
the marginal absence probability is unchanged). For each lam the exact-substitution optimum (Experiment F's optimiser) is computed, and the decision found under lam = 0 is cross-evaluated on the clumped scenarios.

    .venv/bin/python scripts/v5/j_dependence.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.experiments import xi_opt as X
from elitefpl.optimise import confidence as CF

OUT = Path(config.PROJECT_ROOT, "docs", "v5", "stage5", "j_dependence.json")
N = 6000
LAMS = [0.0, 0.3, 0.6, 1.0]


def main() -> None:
    cm = CF.load()
    s = json.loads((config.PROCESSED_DIR / "latest" / "summary.json").read_text())
    g = s["plans"]["recommended"]["gw_plans"][0]
    squad = g["lineup"] + g["bench"]
    arch = sorted(Path.home().joinpath("elite-fpl-ledger", "candidates", "GW14").glob("2*/forecasts.parquet"))[-1]
    a = pd.read_parquet(arch)
    a = a[(a["t"] == 14) & a["player_id"].isin(squad)].drop_duplicates("player_id").set_index("player_id").reindex(squad)
    name = {int(e["id"]): e["web_name"] for e in json.loads((config.CACHE_DIR / "bootstrap-static.json").read_text())["data"]["elements"]}
    pool = pd.DataFrame({"player_id": squad, "element_type": a["element_type"].astype(int).to_numpy(), "team": a["team"].to_numpy(), "opp": a["opp"].to_numpy()})
    et = pool["element_type"].to_numpy()
    mu = a["control_ensemble"].to_numpy()
    p_abs = np.clip(a["d_p0"].to_numpy(), 0.0, 0.9)
    xp = mu.copy()
    # played-conditional points with every player present, then impose absences
    pmf_played = cm.marginals.pmf(et, mu, np.zeros(len(pool)))
    Yp, _ = _played_points(pool, pmf_played, cm.rho)
    rng = np.random.default_rng(11)
    teams = pool["team"].to_numpy()
    out = {"squad": [name.get(int(p), str(p)) for p in squad], "p_absent": dict(zip([name.get(int(p), str(p)) for p in squad], np.round(p_abs, 3).tolist(), strict=True)),
           "same_club_pairs": int(sum(1 for i in range(15) for j in range(i + 1, 15) if teams[i] == teams[j])), "scenarios": N, "lams": {}}
    decisions, scen = {}, {}
    xis = X.enumerate_xis(et)
    for lam in LAMS:
        u_own = rng.random((N, len(pool)))
        u_team = {t: rng.random(N) for t in set(teams)}
        shared = rng.random((N, len(pool))) < lam
        u = np.where(shared, np.column_stack([u_team[t] for t in teams]), u_own)
        absent = u < p_abs[None, :]
        P = ~absent
        Y = Yp * P
        scen[lam] = (Y, P)
        xi, bench, cap, vice, val = X.optimise(Y, P, et, xp, xis)
        decisions[lam] = (xi, bench, cap, vice)
        out["lams"][str(lam)] = {"xi": [name.get(int(squad[i]), "?") for i in xi], "bench_order": [name.get(int(squad[i]), "?") for i in bench], "captain": name.get(int(squad[cap]), "?"), "vice": name.get(int(squad[vice]), "?"),
                                 "expected_points": float(val), "mean_players_absent": float(absent.sum(axis=1).mean()), "sd_players_absent": float(absent.sum(axis=1).std()),
                                 "p_three_or_more_absent": float((absent.sum(axis=1) >= 3).mean())}
    # cross-evaluation: the decision chosen when absences are independent, scored on the clumped scenarios, against the decision chosen for them
    out["cross_evaluation"] = {}
    for lam in LAMS[1:]:
        Y, P = scen[lam]
        v_own = float(X.realised(Y, P, et, *decisions[lam]).mean())
        v_ind = float(X.realised(Y, P, et, *decisions[0.0]).mean())
        out["cross_evaluation"][str(lam)] = {"value_of_decision_chosen_for_these_scenarios": v_own, "value_of_independent_decision": v_ind, "regret_of_ignoring_dependence": v_own - v_ind,
                                             "same_decision": decisions[lam] == decisions[0.0]}
    OUT.write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps({k: out[k] for k in ("same_club_pairs", "p_absent")}, indent=1))
    for lam, r in out["lams"].items():
        print(f"lam {lam}: E[points] {r['expected_points']:.3f} | absent mean {r['mean_players_absent']:.2f} sd {r['sd_players_absent']:.2f} P(>=3 absent) {r['p_three_or_more_absent']:.3f} | captain {r['captain']}, vice {r['vice']}, bench {r['bench_order']}")
    print(json.dumps(out["cross_evaluation"], indent=1, default=float))


def _played_points(pool, pmf_played, rho):
    from elitefpl.experiments import mc_calibration as MC

    return MC.draw_joint(pool, pmf_played, np.zeros(len(pool)), rho, N, seed=5, return_played=True)


if __name__ == "__main__":
    main()
