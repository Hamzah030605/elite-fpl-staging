"""Prospective record of every gameweek: what the rule said, what the challenger said, what the owner chose, what was actually played, and how each scored.

Records are append-only and read-only once written. Everything is automatic except the owner's optional choice in the dashboard:
  publish -> publications.jsonl; dashboard -> choice_<stamp>.json; after the deadline (hourly tick) -> final_record.json; after the gameweek is final -> score.json.
"""
from __future__ import annotations

import hashlib
import json
import stat
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

CHIP_PICKS = {"3xc": "tc", "bboost": "bb", "wildcard": "wc", "freehit": "fh", None: None}
CHOICES = ("mechanical", "challenger", "other")
HORIZON = 5  # gameweeks a bought squad is judged over (docs/v10/PROSPECTIVE_POLICY_PROTOCOL.md)


def _write_once(path: Path, obj: dict) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=str))
    path.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)


def plan_of(rec_or_option: dict) -> dict:
    """Team sheet in the form the official-rules scorer takes."""
    t = rec_or_option["team"]
    action = rec_or_option.get("action", rec_or_option)
    chip = action.get("chip")
    in_ids = rec_or_option.get("in_ids")
    if in_ids is None:
        in_ids = [m["in_id"] for m in action.get("transfers", [])]
    pid = lambda p: p["id"] if isinstance(p, dict) else int(p)  # noqa: E731
    return {"lineup": [pid(p) for p in t["xi"]], "bench": [pid(p) for p in t["bench"]], "captain": t["captain"], "vice_captain": t["vice"], "chip": "bboost" if chip == "bb" else chip,
            "triple_captain": chip == "tc", "hits": action.get("hits", 0), "transfers_in": list(in_ids)}


def record_publication(root: Path, rec: dict, run_dir: Path) -> None:
    event = rec["event"]
    d = root / f"GW{event}"
    d.mkdir(parents=True, exist_ok=True)
    text = (run_dir / "recommendation.json").read_text()
    line = {"run_id": rec["run_id"], "generated_at": rec["generated_at"], "status": rec["status"], "sha256": hashlib.sha256(text.encode()).hexdigest(), "run_dir": str(run_dir),
            "deadline": rec["deadline"], "mechanical": plan_of(rec), "mechanical_label": rec["mechanical_label"],
            "challenger": plan_of(rec["challenger"]) if rec.get("challenger") else None, "challenger_label": (rec.get("challenger") or {}).get("label"),
            "challenger_source": (rec.get("challenger") or {}).get("source"), "squad_now": [p["id"] for p in rec.get("squad_now", [])],
            "expected": {"mechanical": rec.get("expected_gw_points"), "challenger": (rec.get("challenger") or {}).get("expected_gw_points"),
                         "alternatives": {o["key"]: o.get("gw_points") for o in rec.get("options", []) if o["key"] != "recommended"}},
            "alternatives": {o["key"]: {**plan_of(o), "label": o["title"]} for o in rec.get("options", []) if o["key"] != "recommended"}}
    with open(d / "publications.jsonl", "a") as fh:
        fh.write(json.dumps(line) + "\n")


def publications(root: Path, event: int) -> list[dict]:
    p = root / f"GW{event}" / "publications.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def record_choice(root: Path, event: int, run_id: str, choice: str, note: str = "", now: datetime | None = None) -> Path:
    """The owner's own decision (dashboard). Never changes the recommendation; only records what the owner says they will play."""
    if choice not in CHOICES:
        raise ValueError(f"choice must be one of {CHOICES}")
    now = now or datetime.now(UTC)
    path = root / f"GW{event}" / f"choice_{now:%Y%m%dT%H%M%S%f}.json"
    _write_once(path, {"recorded_at": now.isoformat(), "event": event, "run_id": run_id, "choice": choice, "note": note[:500]})
    return path


def choices(root: Path, event: int) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((root / f"GW{event}").glob("choice_*.json"))]


def _classify(actual: dict, plans: dict[str, dict]) -> str:
    for name, p in plans.items():
        if p and set(p["lineup"] + p["bench"]) == set(actual["lineup"] + actual["bench"]) and p["captain"] == actual["captain"] and bool(p.get("triple_captain")) == actual["triple_captain"] \
                and (p.get("chip") == "bboost") == (actual["chip"] == "bboost") and set(p["lineup"]) == set(actual["lineup"]):
            return name
    for name, p in plans.items():
        if p and set(p["lineup"] + p["bench"]) == set(actual["lineup"] + actual["bench"]):
            return f"{name} squad, different team sheet"
    return "none of the recorded plans"


def actual_plan(picks: dict) -> dict:
    """The team as submitted (the public endpoint may already show automatic substitutions: they are undone)."""
    ps = [dict(p) for p in picks["picks"]]
    by_id = {p["element"]: p for p in ps}
    for sub in reversed(picks.get("automatic_subs") or []):
        a, b = by_id.get(sub["element_in"]), by_id.get(sub["element_out"])
        if a and b and a["position"] <= 11 < b["position"]:
            a["position"], b["position"] = b["position"], a["position"]
    ps.sort(key=lambda x: x["position"])
    chip = picks.get("active_chip")
    return {"lineup": [p["element"] for p in ps[:11]], "bench": [p["element"] for p in ps[11:]], "captain": next(p["element"] for p in ps if p["is_captain"]),
            "vice_captain": next(p["element"] for p in ps if p["is_vice_captain"]), "chip": "bboost" if chip == "bboost" else CHIP_PICKS.get(chip, chip),
            "triple_captain": chip == "3xc", "hits": int(picks["entry_history"].get("event_transfers_cost", 0)) // 4, "transfers_in": [], "raw_chip": chip,
            "event_transfers": picks["entry_history"].get("event_transfers")}


def finalize(root: Path, client, entry_id: int, now: datetime | None = None) -> list[int]:
    """After each recorded gameweek's deadline: the last publication made before it, the owner's last pre-deadline choice and the team actually played, written once."""
    now = now or datetime.now(UTC)
    done = []
    for d in sorted(root.glob("GW*")):
        if (d / "final_record.json").exists():
            continue
        event = int(d.name[2:])
        pubs = publications(root, event)
        if not pubs:
            continue
        deadline = datetime.fromisoformat(pubs[-1]["deadline"])
        if now <= deadline:
            continue
        before = [p for p in pubs if datetime.fromisoformat(p["generated_at"]) <= deadline]
        if not before:
            continue
        picks = client.entry_picks(entry_id, event, force=True)
        act = actual_plan(picks)
        last = before[-1]
        ch = [c for c in choices(root, event) if datetime.fromisoformat(c["recorded_at"]) <= deadline]
        plans = {"mechanical": last["mechanical"], "challenger": last.get("challenger"), **{f"option {k}": v for k, v in last["alternatives"].items()}}
        _write_once(d / "final_record.json", {"event": event, "recorded_at": now.isoformat(), "deadline": deadline.isoformat(), "publication": last, "publications_before_deadline": len(before),
                                              "owner_choice": ch[-1] if ch else None, "actual": act, "actual_matches": _classify(act, plans)})
        done.append(event)
    return done


def score(root: Path, client) -> list[int]:
    """Once a gameweek is final (finished and data_checked): every recorded plan scored with official points and official automatic substitutions."""
    from elitefpl.forward.shadow import _score_plan

    done = []
    pending = [d for d in sorted(root.glob("GW*")) if (d / "final_record.json").exists() and not (d / "score.json").exists()]
    if not pending:
        return done
    boot = client.bootstrap(force=True)
    et = {e["id"]: e["element_type"] for e in boot["elements"]}
    for d in pending:
        event = int(d.name[2:])
        ev = next((e for e in boot["events"] if e["id"] == event), {})
        if not (ev.get("finished") and ev.get("data_checked")):
            continue
        live = {e["id"]: e["stats"] for e in client.event_live(event, force=True)["elements"]}
        rec = json.loads((d / "final_record.json").read_text())
        pub = rec["publication"]
        out = {"event": event, "scored_at": datetime.now(UTC).isoformat(), "actual": _score_plan(rec["actual"], live, et), "mechanical": _score_plan(pub["mechanical"], live, et),
               "challenger": _score_plan(pub.get("challenger"), live, et), "challenger_differs": pub.get("challenger") is not None and pub.get("challenger") != pub["mechanical"],
               "alternatives": {k: _score_plan(v, live, et) for k, v in pub["alternatives"].items()}, "actual_matches": rec["actual_matches"], "owner_choice": rec["owner_choice"]}
        _write_once(d / "score.json", out)
        done.append(event)
    return done


def score_horizon(root: Path, client) -> list[int]:
    """Once gameweeks k..k+4 are all final: the recommended and challenger squads held unchanged for five weeks (a Free Hit squad only for its week, then the squad owned before it). The XI,
    captain and bench each later week follow that week's own published forecast, scored with official points and automatic substitutions. Fixed rules: no transfers, no chips."""
    from elitefpl.decision.evalx import best_xi
    from elitefpl.engine.evaluate import load_engines
    from elitefpl.forward.shadow import _score_plan

    pending = [d for d in sorted(root.glob("GW*")) if (d / "score.json").exists() and not (d / "horizon_score.json").exists()]
    if not pending:
        return []
    boot = client.bootstrap(force=True)
    et = {e["id"]: e["element_type"] for e in boot["elements"]}
    final = {e["id"] for e in boot["events"] if e.get("finished") and e.get("data_checked")}
    done = []
    for d in pending:
        k = int(d.name[2:])
        weeks = [g for g in range(k, k + HORIZON) if g <= 38]
        if not set(weeks) <= final:
            continue
        pub = json.loads((d / "final_record.json").read_text())["publication"]
        forecasts, own_week = {}, {}
        for g in weeks[1:]:
            later = root / f"GW{g}" / "final_record.json"
            forecasts[g] = load_engines(Path(json.loads(later.read_text())["publication"]["run_dir"] if later.exists() else pub["run_dir"]))
            own_week[g] = later.exists()
        live = {g: {e["id"]: e["stats"] for e in client.event_live(g, force=True)["elements"]} for g in weeks}
        out = {"event": k, "weeks": weeks, "forecast_of_that_week": own_week, "scored_at": datetime.now(UTC).isoformat()}
        for name in ("mechanical", "challenger"):
            plan = pub.get(name)
            if not plan:
                continue
            per = [_score_plan(plan, live[k], et)["net"]]
            held = pub["squad_now"] if plan["chip"] == "fh" else plan["lineup"] + plan["bench"]
            for g in weeks[1:]:
                v = forecasts[g].vec("control", g)
                _, xi, _, cap, vice = best_xi(held, v, et)
                bench = sorted((i for i in held if i not in xi), key=lambda i: (et[i] != 1, -float(v.get(i, 0))))
                per.append(_score_plan({"lineup": xi, "bench": bench, "captain": cap, "vice_captain": vice}, live[g], et)["net"])
            out[name] = {"per_week": per, "total": sum(per)}
        _write_once(d / "horizon_score.json", out)
        done.append(k)
    return done


def realisation(root: Path) -> dict:
    """How much of the forecast difference between recorded plans has actually happened (first gameweek of each, all recorded pairs that differ)."""
    forecast, realised, n = 0.0, 0.0, 0
    for d in sorted(root.glob("GW*")):
        fr, sc = d / "final_record.json", d / "score.json"
        if not (fr.exists() and sc.exists()):
            continue
        pub, s = json.loads(fr.read_text())["publication"], json.loads(sc.read_text())
        base_f, base_r = (pub.get("expected") or {}).get("mechanical"), (s.get("mechanical") or {}).get("net")
        for key, f in ((pub.get("expected") or {}).get("alternatives") or {}).items():
            r = (s.get("alternatives", {}).get(key) or {}).get("net")
            if None in (base_f, base_r, f, r) or abs(f - base_f) < 1e-9:
                continue
            sign = 1.0 if f > base_f else -1.0
            forecast += sign * (f - base_f)
            realised += sign * (r - base_r)
            n += 1
    return {"pairs": n, "forecast_difference": round(forecast, 2), "realised_difference": round(realised, 2), "ratio": round(realised / forecast, 2) if forecast > 0 else None}


def summary(root: Path) -> list[dict]:
    """One row per recorded gameweek for the dashboard and the policy evaluation."""
    rows = []
    for d in sorted(root.glob("GW*"), key=lambda p: int(p.name[2:])):
        fr, sc = d / "final_record.json", d / "score.json"
        if not fr.exists():
            continue
        f = json.loads(fr.read_text())
        s = json.loads(sc.read_text()) if sc.exists() else {}
        row = {"gameweek": f["event"], "recommended": f["publication"]["mechanical_label"], "challenger": f["publication"].get("challenger_label"), "played": f["actual"].get("raw_chip") or "no chip",
               "played matches": f["actual_matches"]}
        for k in ("actual", "mechanical", "challenger"):
            row[f"{k} points"] = (s.get(k) or {}).get("net")
        hz = d / "horizon_score.json"
        h = json.loads(hz.read_text()) if hz.exists() else {}
        for k in ("mechanical", "challenger"):
            row[f"{k} 5-week squad points"] = (h.get(k) or {}).get("total")
        rows.append(row)
    return rows


def _plan_from_week(w: dict, name: str) -> dict:
    """A solver plan's first week in the form the official-rules scorer takes (a Bench Boost week lists all fifteen as starters: the order does not matter, every player scores)."""
    chip = (w.get("chip") or "").lower() or None
    ids = list(w["xi_ids"]) + list(w["bench_ids"])
    return {"lineup": ids[:11], "bench": ids[11:], "captain": int(w["captain"]), "vice_captain": int(w["vice"]), "chip": {"bb": "bboost", "wc": "wildcard", "fh": "freehit", "tc": None}.get(chip, chip), "triple_captain": chip == "tc",
            "hits": int(w.get("hits") or 0), "transfers_in": list(w.get("in") or []), "label": name}


def score_candidates(root: Path, client) -> list[int]:
    """Once a gameweek is final: EVERY first-week action in the last pre-deadline run's solved plans (not only the recommendation and its named alternatives) scored with official points. Written once; the original
    records are never touched. Regret against the best preserved candidate is reported separately from regret against hindsight-only squads (which are never in this file)."""
    from elitefpl.forward.shadow import _score_plan

    done = []
    for d in sorted(root.glob("GW*")):
        out = d / "candidates_score.json"
        if out.exists() or not (d / "final_record.json").exists() or not (d / "score.json").exists():
            continue
        rec = json.loads((d / "final_record.json").read_text())
        run_dir = Path(rec["publication"]["run_dir"])
        if not (run_dir / "solves.json").exists():
            continue
        event = int(d.name[2:])
        boot = client.bootstrap(force=True)
        et = {e["id"]: e["element_type"] for e in boot["elements"]}
        live = {e["id"]: e["stats"] for e in client.event_live(event, force=True)["elements"]}
        seen: dict[tuple, dict] = {}
        for r in json.loads((run_dir / "solves.json").read_text()):
            if "weeks" not in r or not r["weeks"] or r.get("optimality") == "time_limited":
                continue
            w = r["weeks"][0]
            plan = _plan_from_week(w, r["id"])
            key = (plan["chip"], frozenset(plan["lineup"] + plan["bench"]), plan["captain"], plan["hits"], bool(plan["triple_captain"]))
            if key in seen:
                seen[key]["also"].append(r["id"])
                continue
            sc = _score_plan(plan, live, et)
            seen[key] = {"label": r["id"], "also": [], "chip": plan["chip"], "hits": plan["hits"], "transfers": len(plan["transfers_in"]), "gross": sc["gross"], "net": sc["net"], "expected_xi": w.get("xp_lineup"), "captain": plan["captain"]}
        rows = sorted(seen.values(), key=lambda x: -x["net"])
        actual = json.loads((d / "score.json").read_text())["actual"]
        best = rows[0]["net"] if rows else None
        out_obj = {"event": event, "scored_at": datetime.now(UTC).isoformat(timespec="seconds"), "n_candidates": len(rows), "actual_net": actual["net"] if actual else None, "best_candidate_net": best,
                   "regret_vs_best_candidate": (best - actual["net"]) if (best is not None and actual) else None, "rank_of_actual": (1 + sum(r["net"] > actual["net"] for r in rows)) if actual else None,
                   "median_candidate_net": float(np.median([r["net"] for r in rows])) if rows else None, "candidates": rows,
                   "note": "candidates are the distinct first-week actions solved before the deadline; hindsight-optimal squads are deliberately excluded"}
        _write_once(out, out_obj)
        done.append(event)
    return done


def three_way(root: Path, event: int) -> dict | None:
    """Mechanical vs challenger vs the owner's final judgement vs what was actually played, with regret against the best preserved candidate (needs score.json; candidates_score.json when available)."""
    d = root / f"GW{event}"
    if not (d / "score.json").exists():
        return None
    sc = json.loads((d / "score.json").read_text())
    fin = json.loads((d / "final_record.json").read_text()) if (d / "final_record.json").exists() else {}
    cs = json.loads((d / "candidates_score.json").read_text()) if (d / "candidates_score.json").exists() else {}
    rows = {"mechanical": sc.get("mechanical"), "challenger": sc.get("challenger"), "actual (final judgement as played)": sc.get("actual")}
    out = []
    for k, v in rows.items():
        out.append({"record": k, "net": v["net"] if v else None, "gross": v["gross"] if v else None, "chip": v.get("chip") if v else None, "transfers": v.get("transfers") if v else None})
    best = cs.get("best_candidate_net")
    for r in out:
        r["regret_vs_best_preserved_candidate"] = (best - r["net"]) if (best is not None and r["net"] is not None) else None
    return {"event": event, "rows": out, "owner_choice": sc.get("owner_choice"), "actual_matches": sc.get("actual_matches"), "best_preserved_candidate_net": best, "n_candidates": cs.get("n_candidates"), "median_candidate_net": cs.get("median_candidate_net"),
            "alternatives": {k: (v or {}).get("net") for k, v in (sc.get("alternatives") or {}).items()}, "mechanical_equals_challenger": not sc.get("challenger_differs")}
