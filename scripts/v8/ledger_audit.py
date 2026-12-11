#!/usr/bin/env python3
"""Read-only audit of the live ledger against every independent integrity record that exists. Writes nothing to the ledger.

Evidence used (strongest first):
  1. manifests: every archive in runs/, deadline/, shadow/ and candidates/ carries per-file SHA-256 hashes written when it was sealed;
  2. news: every written snapshot has a content hash recorded in news/index.csv at capture time (recomputed here from the parquet);
  3. squad / fixtures: the latest.hash pointers against the newest archive, every squad file parses as JSON and carries its own derived state;
  4. backups: files copied to ~/elite-fpl-backups at the time of an experiment (with SHA256SUMS) against the same files in the ledger's shadow records;
  5. timestamps: no pre-existing file was modified inside an incident window (only the files the repair legitimately wrote);
  6. permissions: sealed records (shadow, deadline, candidates, decision evidence) are read-only.

    ELITEFPL_LEDGER_DIR=~/elite-fpl-ledger .venv/bin/python scripts/v8/ledger_audit.py [--since "2026-12-11 18:49"]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import stat
from datetime import datetime
from pathlib import Path

import pandas as pd

from elitefpl.forward import ledger as L

BACKUPS = Path.home() / "elite-fpl-backups"
MUTABLE = {"health.json", "latest.hash", "index.csv", "LATEST_RECOMMENDATION.md", "state.json", "LATEST", ".LIVE_LEDGER"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-12-11 18:49", help="start of the incident window (UTC, local clock of this Mac is UTC)")
    ap.add_argument("--until", default="2026-12-11 19:30")
    ap.add_argument("--polluted-index", default=None, help="copy of news/index.csv taken before the repair (to prove only test rows were removed)")
    a = ap.parse_args()
    root = L.ledger_dir()
    res: dict = {"ledger": str(root), "checked_at": datetime.now().isoformat(timespec="seconds")}
    problems: list[str] = []

    # 1. manifests (runs, deadline, shadow via the ledger's own verifier) + candidates
    v = L.verify_ledger()
    res["manifests"] = {"files_checked": v["files_checked"], "problems": v["problems"]}
    problems += v["problems"]
    n = 0
    for man in sorted((root / "candidates").glob("GW*/*/manifest.json")):
        j = json.loads(man.read_text())
        for name, h in (j.get("files") or {}).items():
            n += 1
            f = man.parent / name
            if not f.exists() or sha(f) != h:
                problems.append(f"candidates: {f} missing or modified")
    res["candidates_manifests_files_checked"] = n

    # 2. news snapshots against their recorded content hashes
    idx = pd.read_csv(root / "news" / "index.csv", dtype={"stamp": str})
    written = idx[idx["written"].astype(str) == "True"]
    rec = dict(zip(written["stamp"], written["hash"], strict=True))
    files = {p.stem: p for p in (root / "news").glob("2*.parquet")}
    bad = missing = 0
    for stamp, h in rec.items():
        f = files.get(stamp)
        if f is None:
            missing += 1
            problems.append(f"news: index row {stamp} has no file")
            continue
        df = pd.read_parquet(f)
        cols = [c for c in df.columns if c != "captured_at"]
        if L._frame_hash(df, cols) != h:
            bad += 1
            problems.append(f"news: {f.name} content hash differs from the one recorded at capture")
    extra = sorted(set(files) - set(rec))
    res["news"] = {"index_rows": len(idx), "written_rows": len(written), "files": len(files), "hash_mismatches": bad, "indexed_but_missing": missing, "files_without_index_row": extra}
    problems += [f"news: file without an index row {s}" for s in extra]

    # 3. squad / fixtures pointers
    sq = sorted((root / "squad").glob("2*.json"))
    bad_json = 0
    for f in sq:
        try:
            json.loads(f.read_text())
        except ValueError:
            bad_json += 1
            problems.append(f"squad: {f.name} is not valid JSON")
    latest = sq[-1]
    sq_ok = hashlib.sha256(latest.read_text().encode()).hexdigest() == (root / "squad" / "latest.hash").read_text().strip()
    fx = sorted((root / "fixtures").glob("2*.parquet"))
    d = pd.read_parquet(fx[-1])
    cols = list(d.columns)
    fx_ok = L._frame_hash(d, [c for c in cols if c not in ("team_h_score", "team_a_score", "finished")]) == (root / "fixtures" / "latest.hash").read_text().strip()
    res["squad_fixtures"] = {"squad_files": len(sq), "invalid_json": bad_json, "latest_hash_matches_newest_squad_file": sq_ok, "fixture_archives": len(fx), "latest_hash_matches_newest_fixture_file": fx_ok}
    if not (sq_ok and fx_ok):
        problems.append("squad/fixtures latest.hash does not match the newest archive")

    # 4. backups: the experiment backup is of the 16:15 run (before the 16:49 freeze), so only data-independent files must be identical; its own SHA256SUMS must verify
    comp: list[dict] = []
    bdir = BACKUPS / "gw14-preexperiment-2026-12-04"
    rec_dir = root / "shadow" / "GW14" / "20261204T164905Z"
    own_ok = None
    if (bdir / "SHA256SUMS").exists():
        own = [ln.split(None, 1) for ln in (bdir / "SHA256SUMS").read_text().splitlines() if ln.strip()]
        own_ok = all((bdir / n.strip().lstrip("*").removeprefix("./")).exists() and sha(bdir / n.strip().lstrip("*").removeprefix("./")) == h for h, n in own)
        if not own_ok:
            problems.append("the experiment backup no longer matches its own SHA256SUMS")
    if rec_dir.exists():
        for side_b, side_l in (("dev", "production"), ("staging", "staging")):
            for f in sorted((bdir / side_b).glob("*")):
                g = rec_dir / side_l / f.name
                if g.exists():
                    comp.append({"file": f"{side_b}/{f.name}", "identical_to_ledger_copy": sha(f) == sha(g), "data_independent": f.name in ("fixtures.parquet", "team_model.parquet", "projection_detail.parquet")})
    indep = [c for c in comp if c["data_independent"]]
    res["backup_comparison"] = {"backup": str(bdir), "backup_matches_its_own_sha256sums": own_ok, "note": "the backup is the 16:15 UTC run; the ledger record was frozen at 16:49 UTC: run outputs differ by design, data-independent files must match",
                                "files_compared": len(comp), "identical": sum(c["identical_to_ledger_copy"] for c in comp), "data_independent_files": len(indep), "data_independent_identical": sum(c["identical_to_ledger_copy"] for c in indep), "details": comp}
    problems += [f"backup vs ledger: data-independent file differs: {c['file']}" for c in indep if not c["identical_to_ledger_copy"]]

    # 5. the incident window: which files were written, and were they all legitimate?
    lo, hi = datetime.fromisoformat(a.since).timestamp(), datetime.fromisoformat(a.until).timestamp()
    window = []
    for p in root.rglob("*"):
        if p.is_file() and lo <= p.stat().st_mtime <= hi and "decision" not in p.parts and "logs" not in p.parts and not p.name.endswith(".lock"):
            window.append(str(p.relative_to(root)))
    import re

    def explained(rel: str) -> bool:
        name = Path(rel).name
        if name in MUTABLE or rel.startswith("external/") or re.match(r"GW\d+_.*\.md$", name):
            return True
        m = re.match(r"(\d{8}T\d{6})Z", Path(rel).stem)  # a new archive written by a real job during or after the repair carries a stamp at or after the incident start
        return bool(m and m.group(1) >= datetime.fromisoformat(a.since).strftime("%Y%m%dT%H%M%S"))

    unexpected = [w for w in window if not explained(w)]
    res["incident_window"] = {"files_with_mtime_in_window": sorted(window), "not_explained_by_the_repair_or_real_jobs": unexpected,
                              "rule": "a file touched in the window is explained if it is a shared pointer/index (health, latest.hash, index.csv), an external-capture file, a report copy, or a NEW archive whose stamp is at/after the incident start; any file with an OLDER stamp would be a modified historical record"}
    problems += [f"a historical record was touched in the incident window: {u}" for u in unexpected]

    # 6. a copy of the polluted index: only test rows may have been removed
    if a.polluted_index:
        pol = pd.read_csv(a.polluted_index, dtype={"stamp": str})
        removed = pol[~pol.apply(lambda r: ((idx["stamp"] == r["stamp"]) & (idx["hash"] == r["hash"])).any(), axis=1)]
        bad_removed = removed[~removed["stamp"].str.startswith(("20260101", "20260301", "20261002"))]
        res["index_repair"] = {"rows_before": len(pol), "rows_after": len(idx), "rows_removed": len(removed), "removed_rows_that_were_not_synthetic": bad_removed.to_dict("records")}
        if len(bad_removed):
            problems.append("a non-synthetic news index row was removed")

    # 7. permissions of sealed records
    writable = []
    for top in ("shadow", "deadline", "candidates"):
        for p in (root / top).rglob("*"):
            if p.is_file() and not p.name.endswith(".log") and p.parent.parent.name.startswith("GW") and (p.stat().st_mode & stat.S_IWUSR):
                writable.append(str(p.relative_to(root)))
    res["sealed_records_still_writable"] = writable[:20]
    res["problems"] = problems
    res["ok"] = not problems
    out = Path(__file__).resolve().parents[2] / "docs" / "v8" / "stage8" / f"ledger_audit_{datetime.now().strftime('%Y-%m-%d')}.json"
    out.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k not in ("backup_comparison",)}, indent=1, default=str)[:3800])
    b = res["backup_comparison"]
    print("backup: own checksums ok =", b["backup_matches_its_own_sha256sums"], "| data-independent files identical:", b["data_independent_identical"], "of", b["data_independent_files"], "| (run outputs differ by design)")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
