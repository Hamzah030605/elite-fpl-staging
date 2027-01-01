#!/usr/bin/env python3
"""Publish the GW19 decision to the repository without any Claude session: writes docs/v10/GW19_LATEST_DECISION.md (and a status JSON), commits ONLY those paths and pushes origin staging-2, then verifies the remote tip.

    python scripts/v11/gw19_publish.py --pack <pack dir> [--stage final|check|initial|started]
    python scripts/v11/gw19_publish.py --failure "<reason>"            # refresh failed: publish the failure and the last verified recommendation
Repository: https://github.com/Hamzah030605/elite-fpl-staging (private), branch staging-2."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EV = Path.home() / "elite-fpl-evidence/gw19"
REPO = "Hamzah030605/elite-fpl-staging"
BRANCH = "staging-2"
DEFECTS = ["affordability applied after the top-n cut in the engine's suspension response (corrected only in independent analysis; affects GW20 response values, not the GW19 ranking)",
           "first-week-only autosub credit in the squad score (no effect: all Bench Boost candidates share the first week)",
           "review comparator mismatch, stop-rule sort and confidence label reacting to battery warnings (labels only)",
           "booking rate 0.20 vs calibrated 0.158 per appearance (affects GW20 exposure only)",
           "predictive spread about 30% too narrow, so simulated probabilities are orderings, not calibrated",
           "nine-engine wording: the engines are one correlated error process (participation ratio 1.008)",
           "displayed start probability is uncalibrated and not coherent with the calibrated appearance probability (handled by sensitivity)",
           "free-transfer count is derived from public history, not confirmed (3 under the empirically supported rule; 5 or 2 under alternatives)"]


def sh(*a: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(a, cwd=str(ROOT), capture_output=True, text=True, check=check)  # noqa: S603


def verify_manifest(pack: Path) -> str:
    try:
        m = json.loads((pack / "MANIFEST.json").read_text())
        bad = [f for f, h in m["files"].items() if hashlib.sha256((pack / f).read_bytes()).hexdigest() != h]
        return f"{len(m['files'])} files, checksums {'ALL MATCH' if not bad else 'MISMATCH: ' + ', '.join(bad)}; created {m['created']}"
    except Exception as e:  # noqa: BLE001
        return f"manifest unreadable: {e}"


def decision_block(pack: Path) -> tuple[list[str], dict]:
    import pandas as pd
    rec = json.loads((pack / "recommendation.json").read_text())
    st = pd.read_csv(pack / "gw19_strategies.csv") if (pack / "gw19_strategies.csv").exists() else pd.DataFrame()
    t = rec["team"]
    nm = {p["id"]: p["name"] for p in t["xi"] + t["bench"]}
    top = st[st.hits == 0].sort_values("cum_GW22", ascending=False).iloc[0] if len(st) else None
    chip = "Bench Boost (GW19)" if rec["action"]["chip"] == "bb" else str(rec["action"]["chip"])
    ins = top["in"] if top is not None else "?"
    outs = top["out"] if top is not None else "?"
    L = [f"- **CHIP:** {chip}", f"- **TRANSFERS IN:** {ins}", f"- **TRANSFERS OUT:** {outs}", f"- **BANK AFTER:** £{top['bank_after'] if top is not None else rec['bank_after']}m",
         f"- **FREE TRANSFERS:** {rec['free_transfers_now']} now (derived from public history, NOT confirmed by official data), {top['FT_GW20'] if top is not None else rec['free_transfers_next']} expected at GW20",
         f"- **CAPTAIN:** {nm.get(t['captain'], t['captain'])}  |  **VICE-CAPTAIN:** {nm.get(t['vice'], t['vice'])}",
         "- **STARTING XI (cosmetic under Bench Boost, all 15 score):** " + ", ".join(p["name"] for p in t["xi"]), "- **BENCH:** " + ", ".join(p["name"] for p in t["bench"]),
         f"- **GW19 EXPECTED POINTS:** {top['xP_GW19'] if top is not None else rec['expected_gw_points']}; to GW22 {top['cum_GW22'] if top is not None else '?'}, GW24 {top['cum_GW24'] if top is not None else '?'}, GW27 {top['cum_GW27'] if top is not None else '?'}; net Bench Boost value {top['net_BB_contribution'] if top is not None else '?'}",
         f"- **DEADLINE:** {rec['deadline']}", f"- **Engine run:** {rec['run_id']} status {rec['status']}, legal {rec['legality']['ok']}, data fetched {rec['data_fetched_at']}, confidence {rec['confidence']}",
         f"- **Flags on squad:** {[(p['name'], p['status'], p['news'][:40]) for p in rec['squad_now'] if p['status'] != 'a' or p['news']] or 'none'}"]
    return L, {"top": None if top is None else top["id"], "rec": rec}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", type=Path)
    ap.add_argument("--stage", default="final")
    ap.add_argument("--failure")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    now = datetime.now(UTC)
    latest = ROOT / "docs/v10/GW19_LATEST_DECISION.md"
    last_ok = json.loads((EV / "_last_verified.json").read_text()) if (EV / "_last_verified.json").exists() else None
    L = ["# GW19 latest decision (auto-published)", "", f"**Published {now:%Y-%m-%d %H:%M:%S} UTC** by `scripts/v11/gw19_publish.py` (no Claude session needed). Repository `{REPO}` (private), branch `{BRANCH}`. GW19 deadline **Fri 1 Jan 2027 18:30 UTC** (official).", ""]
    status = "OK"
    if a.failure:
        status = "REFRESH FAILED"
        L += [f"## STATUS: REFRESH FAILED at {now:%H:%M} UTC", "", f"Reason: {a.failure}", ""]
        if last_ok:
            L += ["The last VERIFIED recommendation (still valid unless news changed) was:", ""]
            p = Path(last_ok["pack"])
            blk, _ = decision_block(p)
            L += blk + ["", f"Pack `{p.name}` verified at {last_ok['verified_at']} ({verify_manifest(p)})."]
        else:
            L += ["No verified pack is recorded."]
    elif a.pack:
        blk, info = decision_block(a.pack)
        man = verify_manifest(a.pack)
        L += [f"## STATUS: {a.stage.upper()} - pack `{a.pack.name}`", "", f"Pack integrity: {man}.", ""] + blk + [""]
        if "MISMATCH" not in man and "unreadable" not in man:
            (EV / "_last_verified.json").write_text(json.dumps({"pack": str(a.pack), "verified_at": now.isoformat(timespec="seconds"), "stage": a.stage, "top": info["top"]}))
        import pandas as pd
        f = a.pack / "gw19_strategies.csv"
        if f.exists():
            st = pd.read_csv(f)
            best = st.sort_values("cum_GW22", ascending=False).groupby(["group", "variant"], as_index=False).head(1).head(10)
            L += ["## Alternatives (expected points, control forecast; same horizon)", "", "| plan | hits | GW19 | to GW22 | to GW27 | in | out |", "|---|---|---|---|---|---|---|"]
            for _, r in best.iterrows():
                L.append(f"| {r['id']} | {r['hits']} | {r['xP_GW19']} | {r['cum_GW22']} | {r['cum_GW27']} | {r['in']} | {r['out']} |")
            L.append("")
    else:
        L += ["## STATUS: started", "", a.note or "refresh started; the last verified recommendation is below", ""]
        if last_ok:
            blk, _ = decision_block(Path(last_ok["pack"]))
            L += blk
    if a.note and (a.failure or a.pack):
        L += ["", f"Note: {a.note}"]
    L += ["", "## Unresolved mathematical defects", ""] + [f"- {d}" for d in DEFECTS] + ["", "Full investigation: `docs/v10/GW19_FINAL_INDEPENDENT_DECISION.md`, `docs/v10/GW19_CHALLENGE.md`. Nothing here was submitted to FPL; the owner submits manually. Stage 10 is not complete."]
    latest.write_text("\n".join(L) + "\n")
    (ROOT / "docs/v10/GW19_PUBLISH_STATUS.json").write_text(json.dumps({"published_at": now.isoformat(timespec="seconds"), "status": status, "stage": a.stage, "pack": str(a.pack) if a.pack else None}, indent=1))
    paths = ["docs/v10/GW19_LATEST_DECISION.md", "docs/v10/GW19_PUBLISH_STATUS.json"]
    if a.pack:
        dst = ROOT / "docs/v10/gw19_final_20270101" / f"refresh_{a.pack.name}"
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("PACK.md", "MANIFEST.json", "gw19_strategies.csv", "gw19_corrected_simulation.csv", "gw19_squad_table.csv", "gw19_contingencies.csv", "challenge_report.txt"):
            if (a.pack / f).exists():
                (dst / f).write_bytes((a.pack / f).read_bytes())
                paths.append(str((dst / f).relative_to(ROOT)))
    sh("git", "add", *paths)
    c = sh("git", "commit", "-m", f"GW19 latest decision ({a.stage}, {status}) {now:%H:%M}Z", "--", *paths)
    push = sh("git", "push", "origin", BRANCH)
    if push.returncode != 0:  # non-fast-forward: rebase our doc commit on the remote and retry once
        sh("git", "pull", "--rebase", "--autostash", "origin", BRANCH)
        push = sh("git", "push", "origin", BRANCH)
    local = sh("git", "rev-parse", "HEAD").stdout.strip()
    remote = sh("git", "ls-remote", "origin", BRANCH).stdout.split()[0:1]
    ok = push.returncode == 0 and remote and remote[0] == local
    print(f"commit {local[:7]} pushed={push.returncode == 0} remote tip matches={bool(ok)} ({remote})")
    (EV / "_publish_log.txt").open("a").write(f"{now.isoformat(timespec='seconds')} stage={a.stage} status={status} commit={local[:7]} pushed_ok={bool(ok)} {push.stderr[-200:].strip()}\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
