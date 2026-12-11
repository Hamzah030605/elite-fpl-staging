"""Engine matrix on one frozen information set: control, structural, ridge, A1, D4, D5, D6 (read-only; no network, no account call).

Run inside a process whose ELITEFPL_DATA_DIR is the seeded work directory of the frozen cache (the orchestrator does this). Every engine is regenerated from the frozen data and
cross-checked against the artefacts already archived for the same gameweek (production projections, candidate archive); a mismatch is reported, never hidden.
"""

from __future__ import annotations

import copy
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.decision.common import jdump, sha256_file


def _col(proj, name: str, t: int) -> pd.Series:
    return proj.players[f"{t}_{name}"] if f"{t}_{name}" in proj.players.columns else pd.Series(np.nan, index=proj.players.index)


def build(out: Path, shadow_rec: Path | None = None, candidates_dir: Path | None = None, bundle_path: Path | None = None) -> dict:
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.ingest import fetch_snapshot
    from elitefpl.data.myteam import load_squad_state
    from elitefpl.experiments import challenger as CH
    from elitefpl.models.learned import apply_ensemble
    from elitefpl.models.xp import project

    client = FPLClient()
    snap = fetch_snapshot(client, force=False)  # frozen cache: no network
    state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap, force=False)
    k = int(snap.next_event["id"])
    market = None
    odds_info: dict = {"used": False}
    try:  # the odds file saved by the candidate run (no refresh, so the frozen set stays frozen); control and structural ignore it (market weight 0)
        from elitefpl.data import odds as odds_mod

        raw = odds_mod.load_upcoming(refresh=False)
        m = odds_mod.fixture_odds(raw, snap.teams, snap.fixtures)
        m = m[m["event"] >= k]
        market = m if len(m) else None
        f = odds_mod.FD_DIR / "fixtures_upcoming.csv"
        odds_info = {"used": market is not None, "fixtures_with_odds": int(len(m)), "events": sorted(int(e) for e in m["event"].unique()), "file": str(f), "sha256": sha256_file(f) if f.exists() else None}
    except Exception as err:  # noqa: BLE001
        odds_info = {"used": False, "error": f"{type(err).__name__}: {err}"}
    base = project(snap, horizon=11, market=market)
    struct = copy.deepcopy(base)
    control = apply_ensemble(copy.deepcopy(base), snap)
    ridge = apply_ensemble(copy.deepcopy(base), snap, w_struct=0.0)
    d4proj, d4info, fc = CH.challenger_projection(struct, control, snap)
    gws = list(control.gws)
    frames = []
    for t in gws:
        f = pd.DataFrame({"player_id": control.players.index, "t": t})
        f["control"] = _col(control, "Pts", t).to_numpy()
        f["struct"] = _col(struct, "Pts", t).to_numpy()
        f["ridge"] = _col(ridge, "Pts", t).to_numpy()
        f["d4"] = _col(d4proj, "Pts", t).to_numpy()
        f["xmins"] = _col(control, "xMins", t).to_numpy()
        f["sd"] = _col(control, "SD", t).to_numpy()
        f["nfix"] = _col(control, "nfix", t).to_numpy()
        frames.append(f)
    eng = pd.concat(frames, ignore_index=True)
    nat = fc.drop_duplicates(["player_id", "t"]).set_index(["player_id", "t"])
    idx = pd.MultiIndex.from_frame(eng[["player_id", "t"]])
    eng["a1"] = nat["ens_A1_global"].reindex(idx).to_numpy() if "ens_A1_global" in nat else np.nan
    eng["xmins_d4"] = nat["d_emin"].reindex(idx).to_numpy() if "d_emin" in nat else np.nan
    native = {"d4": sorted(int(t) for t in fc["t"].unique())}
    meta: dict = {"event": k, "weeks": gws, "d4": d4info, "odds": odds_info, "native_leads": native}
    try:
        from elitefpl.experiments import d5 as D5

        b5 = D5.load()
        l5 = D5.live_forecasts(snap, struct, k, b5).drop_duplicates(["player_id", "t"]).set_index(["player_id", "t"])
        eng["d5"] = l5["ens_D5"].reindex(idx).to_numpy()
        meta["d5"] = {"version": b5.version, "definition_hash": b5.definition_hash, "trained_through_event": b5.trained_through_event}
        native["d5"] = sorted(int(t) for t in l5.index.get_level_values("t").unique())
    except Exception as err:  # noqa: BLE001 - reported
        eng["d5"] = np.nan
        meta["d5_error"] = f"{type(err).__name__}: {err}"
    try:
        from elitefpl.experiments import d6 as D6

        l6, d6meta = D6.live_forecasts(snap, k, market)
        meta["d6"] = d6meta
        if l6 is not None:
            l6 = l6.drop_duplicates(["player_id", "t"]).set_index(["player_id", "t"])
            eng["d6"] = l6["ens_D6"].reindex(idx).to_numpy()
            native["d6"] = sorted(int(t) for t in l6.index.get_level_values("t").unique())
        else:
            eng["d6"] = np.nan
    except Exception as err:  # noqa: BLE001
        eng["d6"] = np.nan
        meta["d6_error"] = f"{type(err).__name__}: {err}"
    out.mkdir(parents=True, exist_ok=True)
    eng.to_parquet(out / "engines.parquet")
    pl = snap.players.copy()
    if "id" not in pl.columns:
        pl = pl.reset_index().rename(columns={"index": "id"})
    pl.to_parquet(out / "players.parquet")
    meta["checks"] = _checks(eng, k, shadow_rec, candidates_dir)
    if bundle_path is not None:
        bundle_path.parent.mkdir(parents=True, exist_ok=True)
        with open(bundle_path, "wb") as fh:
            pickle.dump({"control": control, "struct": struct, "ridge": ridge, "d4": d4proj, "state": state, "bootstrap": snap.bootstrap, "event": k}, fh)
        meta["bundle"] = str(bundle_path)
    meta["rows"] = int(len(eng))
    jdump(meta, out / "engines_meta.json")
    return meta


def _checks(eng: pd.DataFrame, k: int, shadow_rec: Path | None, candidates_dir: Path | None) -> dict:
    """Do the regenerated engines equal what was archived for this gameweek? (so that archived outputs can be reused legitimately)"""
    out: dict = {}
    if shadow_rec is not None:
        for side in ("production", "staging"):
            p = shadow_rec / side / "projections.parquet"
            if not p.exists():
                continue
            pr = pd.read_parquet(p).set_index("player_id")
            worst = 0.0
            for t in range(k, k + 11):
                if f"{t}_Pts" not in pr.columns:
                    continue
                a = eng[eng.t == t].set_index("player_id")
                common = a.index.intersection(pr.index)
                worst = max(worst, float(np.nanmax(np.abs(a.loc[common, "control"].astype(float) - pr.loc[common, f"{t}_Pts"].astype(float)))))
            out[f"control_vs_{side}_projections_max_abs_diff"] = worst
    if candidates_dir is not None and (candidates_dir / "forecasts.parquet").exists():
        c = pd.read_parquet(candidates_dir / "forecasts.parquet")
        m = c.merge(eng, on=["player_id", "t"], how="left", suffixes=("_arch", ""))
        pairs = {"control_ensemble": "control", "ens_D4_stacked": "d4", "ens_A1_global": "a1", "ens_D5": "d5", "ens_D6": "d6", "structural": "struct"}
        for a, b in pairs.items():
            if a in m.columns and b in m.columns:
                d = (m[a].astype(float) - m[b].astype(float)).abs()
                out[f"archive_{a}_vs_regenerated_{b}"] = {"max_abs_diff": float(np.nanmax(d)) if d.notna().any() else None, "n_compared": int(d.notna().sum()), "n_over_1e-6": int((d > 1e-6).sum())}
    return out


def load(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    return pd.read_parquet(path / "engines.parquet"), pd.read_parquet(path / "players.parquet")


def load_bundle(path: Path) -> dict:
    with open(path, "rb") as fh:
        return pickle.load(fh)  # noqa: S301 - our own artefact, written by build()
