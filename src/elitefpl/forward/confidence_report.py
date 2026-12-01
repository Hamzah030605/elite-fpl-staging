"""Decision-confidence report for the current gameweek, built only from archived artefacts (read-only, no new fetch):
the last validated recommendations of ``predeadline``, the candidate-forecast archive (control forecasts and minutes probabilities) and the
fitted confidence model (``optimise/confidence.py``). Written next to the recommendation as DECISION_CONFIDENCE.md."""

from __future__ import annotations

import glob
import json
from datetime import UTC, datetime

import pandas as pd

from elitefpl import config
from elitefpl.experiments import minutes as MN
from elitefpl.forward.ledger import ledger_dir, read_health
from elitefpl.forward.predeadline import last_good, pd_root
from elitefpl.optimise import confidence as CF


def train_confidence() -> dict:
    from elitefpl.forward.candidates import training_frame

    train, _ = training_frame()
    d = train[(train["lead"] == 0) & (train["nfix"] == 1) & train["actual_minutes"].notna() & train["ensemble"].notna()].copy()
    d["p_abs"] = d["d_p0"].fillna(0.25).clip(0, 0.97)
    sp0 = MN.structural_class_probs(d.assign(c_p60=d["c_p60"].fillna(0.5), c_pts_app=d["c_pts_app"].fillna(1.0)))[:, 0]
    d["p_abs"] = d["d_p0"].fillna(pd.Series(sp0, index=d.index)).clip(0, 0.97)
    m = CF.fit(d)
    return {"saved": CF.save(m), "training_rows": m.training_rows, "bootstrap_fits": len(m.boot_marginals)}


def _forecast_table(event: int) -> pd.DataFrame:
    fs = sorted(glob.glob(str(ledger_dir() / "candidates" / f"GW{event}" / "2*" / "forecasts.parquet")))
    if not fs:
        raise FileNotFoundError(f"no candidate forecast archive for GW{event}")
    return pd.read_parquet(fs[-1])


def _rows(fc: pd.DataFrame, ids: list[int], t: int) -> pd.DataFrame:
    sub = fc[(fc["t"] == t) & fc["player_id"].isin(ids)].set_index("player_id").reindex(ids)
    sub["p_abs"] = sub["d_p0"].fillna(CF.DEFAULT_P_ABS).clip(0, 0.97)
    sub["control_ensemble"] = sub["control_ensemble"].fillna(1.0)
    sub["element_type"] = sub["element_type"].fillna(3)
    sub["team"] = sub["team"].fillna(-1)
    sub["opp"] = sub["opp"].fillna(-2)
    return sub.reset_index(names="player_id")


def report(event: int | None = None) -> dict:
    h = read_health()
    event = event or int(h["next_event"])
    prod, stg = last_good(event, "production"), last_good(event, "staging")
    if prod is None:
        return {"error": "no validated production recommendation stored for this gameweek"}
    cm = CF.load()
    fc = _forecast_table(event)
    s = prod["summary"]
    plan = s["plans"]["recommended"]["gw_plans"]
    g0 = plan[0]
    names = {int(r["id"]): r["web_name"] for r in pd.read_parquet(prod["dir"] / "players.parquet").to_dict(orient="records")} if (prod["dir"] / "players.parquet").exists() else {}
    out: dict = {"event": event, "generated_at": datetime.now(UTC).isoformat(), "production_recommendation_generated_at": prod["meta"].get("generated_at")}
    xi = [int(i) for i in g0["lineup"]]
    pool = _rows(fc, xi, event)
    pool["name"] = [names.get(i, str(i)) for i in pool["player_id"]]
    out["captain"] = CF.captain_confidence(cm, pool, pool["control_ensemble"].to_numpy(), pool["p_abs"].to_numpy())
    cur = [int(p["element"]) for p in s["squad_state"]["picks"]]
    rec = [int(i) for i in g0["lineup"] + g0["bench"]]
    weeks = []
    for t in [w["gw"] for w in plan[:3]]:
        a, b = _rows(fc, rec, t), _rows(fc, cur, t)
        weeks.append({"pool_rec": a, "mu_rec": a["control_ensemble"].to_numpy(), "p_abs_rec": a["p_abs"].to_numpy(), "pool_alt": b, "mu_alt": b["control_ensemble"].to_numpy(), "p_abs_alt": b["p_abs"].to_numpy()})
    moves = ", ".join(f"{o} -> {i}" for o, i in zip(g0["transfers_out_names"], g0["transfers_in_names"], strict=False)) or "no transfer"
    out["transfers"] = {"recommended": moves, "versus": "keep the current squad", **CF.transfer_confidence(cm, weeks, int(g0.get("hits", 0)), 0)} if rec != sorted(cur) else {"recommended": moves, "note": "no transfer recommended"}
    if stg and "challenger" in stg["summary"] and "plans" in stg["summary"]["challenger"]:
        c0 = stg["summary"]["challenger"]["plans"]["recommended"]["gw_plans"][0]
        out["challenger_differences"] = {"transfers_same": (c0["transfers_in"], c0["transfers_out"]) == (g0["transfers_in"], g0["transfers_out"]), "captain": [g0["captain_name"], c0["captain_name"]],
                                         "vice_captain": [g0["vice_captain_name"], c0["vice_captain_name"]], "xi_same": sorted(c0["lineup"]) == sorted(g0["lineup"]), "bench_order_same": c0["bench"] == g0["bench"]}
    sens = config.PROCESSED_DIR / "latest" / "sensitivity.json"
    out["stability"] = json.loads(sens.read_text()) if sens.exists() else None
    hist = sorted((pd_root(event) / "history").glob("*_production"))
    if len(hist) >= 2:
        prev = json.loads((hist[-2] / "summary.json").read_text())
        out["changes_since_previous_run"] = CF.explain_change(prev, s, pd.read_parquet(hist[-2] / "players.parquet") if (hist[-2] / "players.parquet").exists() else None,
                                                              pd.read_parquet(prod["dir"] / "players.parquet") if (prod["dir"] / "players.parquet").exists() else None)
    lines = [f"# Decision confidence: GW{event}", "", "Model: calibrated joint predictive model (absence from the minutes model, Gaussian copula), 20 bootstrap refits for model uncertainty. Read-only.", ""]
    luck = lambda p: " Outcome is dominated by luck (P(better) under 60%)." if p < 0.6 else ""  # noqa: E731
    c = out["captain"]
    lines += ["## Captain", f"- Pick **{c['pick']}** over **{c['runner_up']}**: expected advantage {c['expected_advantage']:.2f} points (doubled), outcome sd {c['outcome_sd']:.1f}, "
              f"P(pick scores more) {c['p_better']:.0%}, expected regret {c['expected_regret']:.2f}.",
              f"- Model uncertainty of the advantage: [{c['advantage_interval_model_uncertainty'][0]:.2f}, {c['advantage_interval_model_uncertainty'][1]:.2f}] -> **{c['classification']}**.",
              f"- P(pick is the best scorer of the XI) {c['p_pick_is_best_of_xi']:.0%}, P(runner-up is) {c['p_runner_up_is_best_of_xi']:.0%}.{luck(c['p_better'])}",
              "- Validation note: over 98 historical gameweeks the stated *advantage* was about 3x the realised one (selection of the top pair), while the probabilities were calibrated; read advantages at 0.3-0.7 of face value.", ""]
    t = out["transfers"]
    lines += ["## Transfers", f"- Recommended: {t['recommended']}."]
    if "expected_advantage" in t:
        lines += [f"- Versus keeping the squad over three gameweeks (hits included): expected advantage {t['expected_advantage']:.2f} points, outcome sd {t['outcome_sd']:.1f}, P(better) {t['p_better']:.0%}, "
                  f"expected regret {t['expected_regret']:.2f}; model-uncertainty interval [{t['advantage_interval_model_uncertainty'][0]:.2f}, {t['advantage_interval_model_uncertainty'][1]:.2f}] -> **{t['classification']}**.{luck(t['p_better'])}"]
    if "challenger_differences" in out:
        d = out["challenger_differences"]
        lines += ["", "## Challenger D4-ens-v1 versus control", f"- Same transfers: {d['transfers_same']}; same XI: {d['xi_same']}; same bench order: {d['bench_order_same']}; captain {d['captain']}; vice {d['vice_captain']}."]
    if out.get("changes_since_previous_run"):
        lines += ["", "## Why the recommendation may have changed since the previous run"] + [f"- {x}" for x in out["changes_since_previous_run"]]
    (pd_root(event) / "DECISION_CONFIDENCE.md").write_text("\n".join(lines) + "\n")
    (ledger_dir() / "DECISION_CONFIDENCE.md").write_text("\n".join(lines) + "\n")
    return out
