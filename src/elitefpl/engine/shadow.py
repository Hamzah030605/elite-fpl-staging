"""Shadow recording of challenger models: computed beside the validated forecasts in every run, stored with the run, scored after each gameweek, and NEVER used by a recommendation.

M1 (minutes): for every player in the next gameweek the model's start probability, the challenger's, and what scaling expected points by their ratio would do to the recommended team (XI, captain, bench,
Bench Boost bench total). The prospective score (Brier, log loss, calibration by role) is written once per gameweek after it is data-checked; the running summary is the evidence for or against promotion.
"""
from __future__ import annotations

import json
import stat
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl.models import minutes_challenger as M1

FILE = "shadow_minutes_M1.parquet"
RATIO = (0.3, 1.6)


def models_dir() -> Path:
    from elitefpl import config

    return Path(config.PROCESSED_DIR) / "models"


def live_features(snap) -> pd.DataFrame:
    """The recent-form features exactly as the backtest frame defines them: ``form_features`` plus last season's minutes per match (previous-season minutes / 38), which the live feature builder does not return."""
    from elitefpl.models.learned import form_features

    prev_season = getattr(snap, "prev_season", "2025-26")
    f = form_features(snap.player_gw, snap.player_past, prev_season)
    past = snap.player_past
    prev = past[past["season_name"] == prev_season].set_index("player_id") if len(past) else pd.DataFrame()
    f["f_prev_min"] = (prev["minutes"] / 38).reindex(f.index) if "minutes" in prev else np.nan
    return f


def build(out: Path) -> dict:
    """Called inside the forecast step (frozen data, no network): writes ``out/shadow_minutes_M1.parquet``. Returns a small status dict; never raises."""
    try:
        import pickle

        from elitefpl.data.fpl_client import FPLClient
        from elitefpl.data.ingest import fetch_snapshot
        pipe, manifest = M1.load(models_dir())
        snap = fetch_snapshot(FPLClient(), force=False)
        b = pickle.loads((out / "bundle.pkl").read_bytes())
        k = int(b["event"])
        det = b["struct"].detail
        det = det[det.event == k].sort_values(["player_id", "kickoff_time"]).groupby("player_id").first()
        feats = live_features(snap)
        pl = snap.players.set_index("id")
        d = pd.DataFrame({"player_id": det.index, "p_start": det["p_start_fx"].clip(0, 1).values, "element_type": det["element_type"].values, "price": det["price"].values,
                          "xmins_model": det["xmins"].values, "p60_model": det["p60"].values})
        d = d.join(feats, on="player_id")
        d["selected"] = pd.to_numeric(pl["selected_by_percent"], errors="coerce").reindex(d.player_id).values
        d["p_m1"] = M1.predict(pipe, d)
        d["ratio"] = (d.p_m1 / d.p_start.clip(0.05, 1)).clip(*RATIO)
        d["event"] = k
        d[["player_id", "event", "p_start", "p_m1", "ratio", "xmins_model", "p60_model", "element_type", "price"]].to_parquet(out / FILE)
        return {"ok": True, "rows": int(len(d)), "event": k, "model": manifest["version"], "sha256": manifest["sha256"]}
    except Exception as err:  # noqa: BLE001 - a shadow model must never break a run
        (out / "shadow_minutes_M1.error.json").write_text(json.dumps({"error": f"{type(err).__name__}: {err}"}))
        return {"ok": False, "error": f"{type(err).__name__}: {err}"}


def impact(shadow: pd.DataFrame, rec_team: dict, squad_ids: list[int], xp: dict, pos: dict, best_xi) -> dict:
    """What the challenger's minutes would change for the recommended squad: per-player probabilities, XI, captain and the bench total with expected points scaled by the ratio."""
    s = shadow.set_index("player_id")
    ratio = {i: float(s.ratio.get(i, 1.0)) for i in squad_ids}
    v0 = pd.Series({i: float(xp.get(i, 0.0)) for i in squad_ids})
    v1 = pd.Series({i: float(xp.get(i, 0.0)) * ratio[i] for i in squad_ids})
    r0, r1 = best_xi(squad_ids, v0, pos), best_xi(squad_ids, v1, pos)
    bench0 = [i for i in squad_ids if i not in r0[1]]
    rows = [{"id": i, "p_model": round(float(s.p_start.get(i, np.nan)), 3), "p_challenger": round(float(s.p_m1.get(i, np.nan)), 3), "ratio": round(ratio[i], 3)} for i in squad_ids]
    return {"players": rows, "xi_changes": sorted(set(r1[1]) ^ set(r0[1])), "captain_model": int(r0[3]), "captain_challenger": int(r1[3]), "xi_value_model": round(float(r0[0]), 3), "xi_value_challenger": round(float(r1[0]), 3),
            "bench_total_model": round(float(sum(v0[i] for i in bench0)), 3), "bench_total_challenger": round(float(sum(v1[i] for i in bench0)), 3),
            "p_all_xi_start_model": round(float(np.prod([min(1.0, s.p_start.get(i, 1.0)) for i in r0[1]])), 3), "p_all_xi_start_challenger": round(float(np.prod([min(1.0, s.p_m1.get(i, 1.0)) for i in r0[1]])), 3)}


def score(root: Path, client) -> list[int]:
    """After a gameweek is data-checked: Brier, log loss and calibration of the model's and the challenger's start probabilities against actual starts, once per gameweek, read-only."""
    from elitefpl.engine import prospective as PR

    done = []
    boot = None
    for d in sorted(root.glob("GW*")):
        files = sorted(d.glob("shadow_minutes_M1__*.parquet"))
        out = d / "shadow_minutes_M1_score.json"
        if not files or out.exists():
            continue
        event = int(d.name[2:])
        boot = boot or client.bootstrap(force=True)
        ev = next((e for e in boot["events"] if e["id"] == event), {})
        if not (ev.get("finished") and ev.get("data_checked")):
            continue
        pubs = PR.publications(root, event)
        deadline = datetime.fromisoformat(pubs[-1]["deadline"]) if pubs else None
        before = [p for p in pubs if deadline is None or datetime.fromisoformat(p["generated_at"]) <= deadline]
        want = (d / f"shadow_minutes_M1__{before[-1]['run_id']}.parquet") if before else files[-1]
        f = want if want.exists() else files[-1]
        live = {e["id"]: e["stats"] for e in client.event_live(event, force=True)["elements"]}
        s = pd.read_parquet(f)
        s["started"] = s.player_id.map(lambda i: float(live.get(i, {}).get("starts", 0) > 0))
        s = s[s.p_start > 0.05]
        ll = lambda y, p: float(-(y * np.log(np.clip(p, 1e-4, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-4, 1))).mean())  # noqa: E731
        reg = s[s.p_start >= 0.9]
        res = {"event": event, "source_file": f.name, "n": int(len(s)), "brier_model": float(((s.p_start - s.started) ** 2).mean()), "brier_M1": float(((s.p_m1 - s.started) ** 2).mean()), "logloss_model": ll(s.started, s.p_start), "logloss_M1": ll(s.started, s.p_m1),
               "mean_model": float(s.p_start.mean()), "mean_M1": float(s.p_m1.mean()), "actual": float(s.started.mean()), "regulars_n": int(len(reg)), "regulars_model": float(reg.p_start.mean()) if len(reg) else None,
               "regulars_M1": float(reg.p_m1.mean()) if len(reg) else None, "regulars_actual": float(reg.started.mean()) if len(reg) else None, "scored_at": datetime.now(UTC).isoformat(timespec="seconds")}
        out.write_text(json.dumps(res, indent=1))
        out.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        done.append(event)
    return done


def summary(root: Path) -> dict:
    rows = [json.loads(p.read_text()) for p in sorted(root.glob("GW*/shadow_minutes_M1_score.json"))]
    if not rows:
        return {"gameweeks": 0}
    n = sum(r["n"] for r in rows)
    w = lambda k: sum(r[k] * r["n"] for r in rows) / n  # noqa: E731
    return {"gameweeks": len(rows), "n": n, "brier_model": w("brier_model"), "brier_M1": w("brier_M1"), "logloss_model": w("logloss_model"), "logloss_M1": w("logloss_M1"), "better_in": sum(r["brier_M1"] < r["brier_model"] for r in rows)}
