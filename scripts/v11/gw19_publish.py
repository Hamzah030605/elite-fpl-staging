#!/usr/bin/env python3
"""Publish the GW19 decision without any Claude session.

(1) docs/v10/GW19_LATEST_DECISION.md in the private repository Hamzah030605/elite-fpl-staging (branch staging-2): committed, pushed and verified by blob hash on the remote.
(2) A SANITISED unlisted GitHub gist (the same gist is updated in place), verified readable without authentication.

Every published field (transfers with exact buy and sell prices, chip, captain, vice-captain, XI, bench, budget, expected points) is derived from ONE explicitly selected strategy: by default the highest GW19-22 zero-hit plan in the pack,
or the independent judgement override docs/v10/GW19_FINAL_JUDGEMENT.json {"strategy_id": ..., "reason": ...}. That plan is verified (squad shape, club limits, budget, transfer count and hits, captain and vice, expected points) and
the pack manifest must verify; otherwise nothing is published as verified and a FAILED status with the last verified recommendation is published instead.

Statuses: INITIAL (verified earlier pack, refresh not finished), RUNNING (refresh started), FINAL (verified final or last-check refresh), FAILED (refresh or verification failed; last verified recommendation shown), STALE (data older than six hours).
    python scripts/v11/gw19_publish.py --pack <pack dir> --stage initial|final|check
    python scripts/v11/gw19_publish.py --failure "<reason>" [--stage failed|watchdog]
    python scripts/v11/gw19_publish.py --stage started --note "..."            [--test: write GW19_TEST_DECISION.md only, no gist, no status file]"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
EV = Path.home() / "elite-fpl-evidence/gw19"
REPO, BRANCH = "Hamzah030605/elite-fpl-staging", "staging-2"
GH = shutil.which("gh") or "/opt/homebrew/bin/gh"  # launchd has no PATH: fall back to the absolute path
GIT = shutil.which("git") or "/usr/bin/git"
GIST_FILE = "GW19_decision.md"
STALE_HOURS = 6.0
# the sanitiser runs on the gist text only: no local paths, account names, email, entry id, credentials
FORBIDDEN = re.compile(r"(/Users/|/private/|malikyousufadem|@gmail|elite-fpl-ledger|elite-fpl-evidence|5804101|gh[pousr]_[A-Za-z0-9]|token|password|secret|api[_-]?key)", re.I)
DEFECTS = ["the engine's suspension-response search applies affordability after its top-n cut (corrected only in an independent script; affects GW20 response values, not the GW19 ranking)",
           "squad score gives an autosub credit for the first week only (no effect on the GW19 ranking: every Bench Boost candidate shares the first week)",
           "review comparator mismatch, stop-rule sort, and a confidence label that reacts to battery warnings (labels only)",
           "booking rate 0.20 in the engine vs 0.158 per appearance calibrated on history (matters for GW20 only)",
           "predictive spread about 30% too narrow: simulated probabilities are orderings, not calibrated probabilities",
           "the nine forecast engines are one correlated error process (participation ratio 1.008): agreement is a sensitivity check, not independent confirmation",
           "the displayed raw start probability is uncalibrated and not coherent with the calibrated appearance probability (handled by sensitivity analysis)",
           "the free-transfer count is derived from public history and not confirmed by official data (3 under the empirically supported rule; 5 or 2 under alternatives); the decision does not depend on it"]


def sh(*a: str) -> subprocess.CompletedProcess:
    return subprocess.run([GIT if a[0] == "git" else a[0], *a[1:]], cwd=str(ROOT), capture_output=True, text=True, check=False)  # noqa: S603


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_manifest(pack: Path) -> tuple[bool, str]:
    """A pack is verified only if the manifest exists, parses, lists files, and every listed file exists with a matching checksum."""
    try:
        m = json.loads((pack / "MANIFEST.json").read_text())
        files = m["files"]
        if not files:
            return False, "manifest lists no files"
        bad = [f for f, h in files.items() if not (pack / f).exists() or sha(pack / f) != h]
        return (not bad), f"{len(files)} files, checksums {'ALL MATCH' if not bad else 'MISMATCH: ' + ', '.join(bad)}; created {m['created']}"
    except Exception as e:  # noqa: BLE001
        return False, f"manifest unreadable: {e}"


def select_strategy(st) -> tuple[str, str]:
    j = ROOT / "docs/v10/GW19_FINAL_JUDGEMENT.json"
    if j.exists():
        o = json.loads(j.read_text())
        if o.get("strategy_id"):
            return o["strategy_id"], "independent judgement override: " + o.get("reason", "(no reason recorded)")
    top = st[st.hits == 0].sort_values("cum_GW22", ascending=False, kind="stable").iloc[0]
    return str(top["id"]), "highest expected GW19-22 points among the zero-hit strategies in the pack (no independent override recorded)"


def build_decision(pack: Path) -> dict:
    """Derive EVERY published field from the one selected strategy and verify it; raises ValueError on any failure."""
    import numpy as np
    import pandas as pd
    from elitefpl.decision.evalx import best_xi
    rec = json.loads((pack / "recommendation.json").read_text())
    st = pd.read_csv(pack / "gw19_strategies.csv")
    sid, why = select_strategy(st)
    plans = {r["id"]: r for r in json.loads((pack / "solves.json").read_text()) if r.get("weeks")}
    if (pack / "solves_h1.json").exists():
        plans.update({r["id"]: r for r in json.loads((pack / "solves_h1.json").read_text()) if r.get("weeks")})
    if sid not in plans:
        raise ValueError(f"selected strategy {sid} is not among the pack's solves")
    p = plans[sid]["weeks"][0]
    run_dir = Path(rec["run_dir"])
    boot = json.loads((run_dir / "frozen/bootstrap-static.json").read_text())["data"]
    el = {e["id"]: e for e in boot["elements"]}
    sq = pd.read_csv(pack / "gw19_squad_table.csv").set_index("player")
    cur = [q["id"] for q in rec["squad_now"]]
    sell = {q["id"]: float(sq.loc[q["name"], "sell"]) for q in rec["squad_now"]}
    buy = {i: el[i]["now_cost"] / 10 for i in el}
    ins, outs = list(p["in"]), list(p["out"])
    if any(o not in cur for o in outs):
        raise ValueError("a player sold is not in the current squad")
    new = [i for i in cur if i not in outs] + ins
    bank = round(float(rec["bank_now"]) + sum(sell[o] for o in outs) - sum(buy[i] for i in ins), 1)
    eng = pd.read_parquet(run_dir / "engines.parquet")
    xp = {int(r.player_id): float(r.control) for r in eng[eng.t == rec["event"]].itertuples()}
    pos = {i: el[i]["element_type"] for i in el}
    chip = (p.get("chip") or "").lower() or None
    ft = int(p["free_transfers"])
    v, xi, _, _, _ = best_xi(new, xp, pos)
    counts = np.bincount([pos[i] for i in new], minlength=5)[1:].tolist()
    clubs: dict[int, int] = {}
    for i in new:
        clubs[el[i]["team"]] = clubs.get(el[i]["team"], 0) + 1
    if chip == "bb":
        total = sum(xp.get(i, 0.0) for i in new) + xp.get(p["captain"], 0.0)
    else:
        total = v
    chk = [("15 distinct players", len(new) == 15 and len(set(new)) == 15),
           ("squad shape 2 GK, 5 DEF, 5 MID, 3 FWD", counts == [2, 5, 5, 3]),
           ("at most 3 players per club", max(clubs.values()) <= 3),
           ("transfers in equal transfers out", len(ins) == len(outs)),
           ("no player both bought and sold", not set(ins) & set(outs)),
           ("bank is non-negative and equals the plan's bank (+-0.06)", bank >= -1e-9 and abs(bank - float(p["itb_after"])) < 0.06),
           ("transfer cost consistent with free transfers", int(p["hits"]) == max(0, len(ins) - ft)),
           ("captain and vice-captain are in the squad, different, not goalkeepers", p["captain"] in new and p["vice"] in new and p["captain"] != p["vice"] and pos[p["captain"]] != 1 and pos[p["vice"]] != 1),
           ("captain is the highest-forecast outfield player of the squad", p["captain"] == max((i for i in new if pos[i] != 1), key=lambda i: xp.get(i, 0.0))),
           ("no suspended, injured or unavailable player in the new squad", all(el[i]["status"] in ("a", "d") for i in new)),
           ("expected points reproduce the plan (+-0.06)", abs(total - float(p["xp_lineup"])) < 0.06)]
    bad = [n for n, ok in chk if not ok]
    if bad:
        raise ValueError(f"strategy {sid} failed verification: {bad}")
    bench = sorted([i for i in new if i not in xi], key=lambda i: (pos[i] != 1, -xp.get(i, 0.0)))
    nm = lambda i: el[i]["web_name"]  # noqa: E731
    row = st[st.id == sid].iloc[0] if (st.id == sid).any() else None
    cum = None if row is None else {k: float(row[k]) for k in ("cum_GW22", "cum_GW24", "cum_GW27")}
    return {"sid": sid, "why": why, "chip": "Bench Boost (GW19)" if chip == "bb" else (chip or "none"),
            "ins": [(nm(i), buy[i]) for i in ins], "outs": [(nm(o), sell[o]) for o in outs], "hits": int(p["hits"]), "cost": 4 * int(p["hits"]), "bank": bank, "ft_now": ft,
            "ft_gw20": None if row is None else int(row["FT_GW20"]), "captain": nm(p["captain"]), "vice": nm(p["vice"]), "xi": [nm(i) for i in xi], "bench": [nm(i) for i in bench], "xp": round(total, 2),
            "cum": cum, "net_bb": None if row is None else float(row["net_BB_contribution"]), "deadline": rec["deadline"], "run_id": rec["run_id"], "status": rec["status"], "legal": bool(rec["legality"]["ok"]),
            "data_fetched_at": rec["data_fetched_at"], "confidence": rec["confidence"], "flags": [(q["name"], q["status"], q["news"][:40]) for q in rec["squad_now"] if q["status"] != "a" or q["news"]],
            "checks": [n for n, _ in chk]}


def fmt_decision(d: dict) -> list[str]:
    ins = ", ".join(f"{n} (buy £{p:.1f}m)" for n, p in d["ins"]) or "none"
    outs = ", ".join(f"{n} (sell £{p:.1f}m)" for n, p in d["outs"]) or "none"
    cum = d["cum"]
    cs = f"GW19-22 {cum['cum_GW22']}, GW19-24 {cum['cum_GW24']}, GW19-27 {cum['cum_GW27']}" if cum else "not tabulated for this plan"
    return [f"- **CHIP:** {d['chip']}", f"- **TRANSFERS OUT:** {outs}", f"- **TRANSFERS IN:** {ins}", f"- **TRANSFER COST:** {d['cost']} points ({d['hits']} hit(s))", f"- **BANK AFTER:** £{d['bank']:.1f}m",
            f"- **FREE TRANSFERS:** {d['ft_now']} now (derived from public history, NOT confirmed by official data); {d['ft_gw20']} expected at GW20",
            f"- **CAPTAIN:** {d['captain']}   **VICE-CAPTAIN:** {d['vice']}", f"- **STARTING XI:** {', '.join(d['xi'])}  (cosmetic under Bench Boost: all 15 score)", f"- **BENCH ORDER:** {', '.join(d['bench'])}",
            f"- **GW19 EXPECTED POINTS:** {d['xp']}; cumulative expected points {cs}; net Bench Boost value {d['net_bb']}", f"- **DEADLINE:** {d['deadline']} (official)",
            f"- Strategy id `{d['sid']}`; selected as: {d['why']}", f"- Verified for this exact strategy: {'; '.join(d['checks'])}",
            f"- Engine run {d['run_id']}: status {d['status']}, legal {d['legal']}, data fetched {d['data_fetched_at']}, confidence {d['confidence']}; squad flags: {d['flags'] or 'none'}"]


STATIC = """
## Palmer and João Pedro
- **Palmer** (£9.5m; Chelsea home to Newcastle; penalty taker): season xG+xA per 90 = 0.38, against Fernandes 0.72, Wirtz 0.55, Groß 0.58, Barnes 0.49. An independent per-90 reconstruction gives 3.32 expected points for GW19 against the engine's 4.30, so the engine is already above his season rates. The optimiser first buys him only if his forecast is scaled by about x1.3 (GW19 only) to x1.5 (GW19-23). Palmer for Fernandes costs 1.1 points in GW19 and 1.5 to GW22; keeping Fernandes and Haaland as well costs about 4 to GW23.
- **João Pedro** (£7.8m): 0 minutes GW8-15 (injury), 28 (substitute), 65 (started, hat-trick, limped off with a knee problem), 10 (substitute, 30 Dec). Structural-model start probability 0.26; minutes model 40-45 expected minutes; minutes challenger 0.62 (shadow only). Historical analogues of the same profile (n = 68): started the next match 25% (95% interval 15-35%). Manager, 31 Dec: "We didn't want to take too much risk, that is why we were cautious". Welbeck "not ok to travel"; an 18-year-old started the last match; no confirmed line-up; the claim that he will "retake his position" is one syndicated outlet's unsourced statement. Defensible start probability 0.35-0.45. The optimiser buys him only at about x2.0 on his forecast (about a 0.55 start probability). Pedro for Jackson and Justin for Muharemović costs 1.8 points in GW19 and 2.9 to GW22.
- Both players together: -2.7 in GW19 and -3.1 to GW22. No forecast engine or simple baseline prefers either player.
"""

MATH = """
## Mathematical findings and uncertainty
- Strategy solves are mixed-integer programs over the whole player pool (no shortlist), Bench Boost forced, exactly k transfers (k = 0..3 free, k = 4 with a hit), five-week horizon; solver bound gaps are at most 0.6 points (re-solves at a tighter gap reproduce the ranking). Differences below those gaps are not claimed.
- An independent reviewer with its own optimiser reproduced 70.845 (roll) and 71.849 (best three-transfer plan for GW19 alone) and could not falsify the recommendation; all 15 selling prices were confirmed independently from the public transfer history. An independent per-90 scoring reconstruction correlates 0.82 with the engine across the 15 players.
- The three-transfer plan that is best for GW19 alone (Kinsky to Tzolakis £4.8m, O'Nien to Gabriel £8.4m, Fernandes to Szoboszlai £6.9m; 71.85 expected points) gains +1.0 in GW19 but loses 2.6 over GW20-22 if held and leaves one free transfer instead of four. The best path that spends transfers now and again at GW20 ties the best roll path within 0.15 points.
- Free-transfer value (from the 31 December nine-week analysis run; the nine-week solves in the later pack hit the solver time limit): spending the first banked transfer now costs about 1.1 expected points over nine weeks, the second about 1.0, the third about 2.3 (solver gaps 1.3-1.6, so small differences are unresolved). A GW20 Wildcard adds about 0.1 points over GW19-23.
- Uncertainty: the simulator's predictive spread is about 30% too narrow, so simulated probabilities are orderings and not calibrated probabilities; the forecast engines are one correlated error process; the forecast overstates regulars' start probability but its net points bias is about zero because of an offsetting scoring-intensity error. Nothing here is a calibrated probability of gaining or losing a given number of points.
- GW18 (final): 79 points (average 56). Bench Boost in GW18 would have scored 86 (regret 7); one gameweek does not judge the timing decision.
"""


def table_block(pack: Path) -> list[str]:
    import pandas as pd
    f = pack / "gw19_strategies.csv"
    if not f.exists():
        return []
    st = pd.read_csv(f).sort_values("cum_GW22", ascending=False, kind="stable")
    best = st  # every strategy that solved, best first (zero-hit plans and the k = 4 one-hit plans are both listed; hits are charged)
    L = ["## Strategy comparison (expected points, control forecast; hits charged; same horizons)", "",
         "| plan | hits | GW19 | to GW22 | to GW24 | to GW27 | net Bench Boost | bank after | FT at GW20 | in | out |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in best.iterrows():
        L.append(f"| {r['id']} | {r['hits']} | {r['xP_GW19']} | {r['cum_GW22']} | {r['cum_GW24']} | {r['cum_GW27']} | {r['net_BB_contribution']} | {r['bank_after']} | {r['FT_GW20']} | {r['in']} | {r['out']} |")
    er = pack / "errors.json"
    if er.exists():
        try:
            n = len(json.loads(er.read_text()))
            L += ["", f"Solver failures in this pack: {n} solve(s) returned no feasible solution within their time limit (the table lists the strategies that solved; the machine runs on battery with three workers)."]
        except Exception:  # noqa: BLE001, S110
            pass
    ch = pack / "challenge_report.txt"
    if ch.exists():
        t = ch.read_text()
        for sec, title in (("scale", "Break-even forecast scaling for Palmer and Pedro"), ("engines", "Each forecast engine's preferred plan"), ("wc", "GW20 Wildcard scenarios"), ("ft", "Value of banked free transfers")):
            m = re.search(rf"===== {sec} =====\n(.*?)(?=\n===== |\Z)", t, re.S)
            if m and "Traceback" in m.group(1):  # a crashed report section: say so, never publish the traceback
                L += ["", f"### {title}", "", "This section of the pack's report failed (the nine-week solves hit the solver time limit); values quoted in the findings below come from the 31 December analysis run."]
            elif m:
                L += ["", f"### {title}", "", "```", m.group(1).strip()[:3600], "```"]
    return L + [""]


def gist_markdown(label: str, status: str, now: datetime, d: dict | None, extra: list[str], pack_line: str, table: list[str]) -> str:
    L = [f"# GW19 decision: {label}", "",
         f"**Status: {status}**  |  published {now:%Y-%m-%d %H:%M:%S} UTC  |  GW19 deadline **Fri 1 Jan 2027 18:30 UTC** (official); GW20 deadline Tue 5 Jan 18:00 UTC", "",
         "Statuses: INITIAL = verified earlier pack, refresh not finished; RUNNING = refresh started; FINAL = verified final or last-check refresh; FAILED = refresh or verification failed (last verified recommendation shown); STALE = data older than six hours.", ""]
    L += extra
    if d:
        L += ["## Actionable decision", ""] + fmt_decision(d) + ["", pack_line, ""]
    L += table + [STATIC, MATH, "## Outstanding defects", ""] + [f"- {x}" for x in DEFECTS]
    L += ["", "Nothing here was submitted to FPL: the owner submits manually. The analysis system is read-only and experimental models remain shadow-only. Forecasts are expected points, not calibrated probabilities."]
    return "\n".join(L) + "\n"


def sanitise(text: str) -> str:
    m = FORBIDDEN.search(text)
    if m:
        raise ValueError(f"sanitisation refused: forbidden pattern {m.group(0)!r} near {text[max(0, m.start() - 40):m.end() + 40]!r}")
    return text


def git_publish(paths: list[str], msg: str) -> dict:
    """Add, commit, push; every return code is checked and the intended files are proven on the remote by blob hash."""
    res: dict = {"ok": False}
    a = sh("git", "add", *paths)
    res["add_rc"] = a.returncode
    if a.returncode != 0:
        res["error"] = "git add failed: " + a.stderr[-200:]
        return res
    if sh("git", "diff", "--cached", "--quiet", "--", *paths).returncode == 0:
        res["commit_rc"], res["note"] = 0, "no changes to commit (content identical to the last commit)"
    else:
        c = sh("git", "commit", "-m", msg + "\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>", "--", *paths)
        res["commit_rc"] = c.returncode
        if c.returncode != 0:
            res["error"] = "git commit failed: " + (c.stderr + c.stdout)[-300:]
            return res
    p = sh("git", "push", "origin", BRANCH)
    if p.returncode != 0:
        sh("git", "pull", "--rebase", "--autostash", "origin", BRANCH)
        p = sh("git", "push", "origin", BRANCH)
    res["push_rc"] = p.returncode
    if p.returncode != 0:
        res["error"] = "git push failed: " + p.stderr[-300:]
    f = sh("git", "fetch", "origin", BRANCH)
    res["fetch_rc"] = f.returncode
    mism = []
    for pth in paths:
        local = sh("git", "hash-object", pth).stdout.strip()
        remote = sh("git", "rev-parse", f"origin/{BRANCH}:{pth}").stdout.strip()
        if not local or local != remote:
            mism.append(pth)
    res["commit"] = sh("git", "rev-parse", "--short", "HEAD").stdout.strip()
    res["remote_tip"] = sh("git", "rev-parse", "--short", f"origin/{BRANCH}").stdout.strip()
    res["files_verified_on_remote"], res["mismatch"] = not mism, mism
    res["ok"] = p.returncode == 0 and f.returncode == 0 and not mism
    return res


def gist_publish(text: str) -> dict:
    """Create the unlisted (secret) gist once, then update the SAME gist in place; verify an unauthenticated read returns exactly what was written."""
    res: dict = {"ok": False}
    EV.mkdir(parents=True, exist_ok=True)
    gdir = EV / "_gist"
    gdir.mkdir(exist_ok=True)
    tmp = gdir / GIST_FILE  # gh names the gist file after the local file, so the payload file carries the public name
    tmp.write_text(text)
    idf = EV / "_gist_id"
    gid = idf.read_text().strip() if idf.exists() else None
    if not gid:
        r = subprocess.run([GH, "gist", "create", "--desc", "GW19 Fantasy Premier League decision (sanitised, unlisted)", str(tmp)], capture_output=True, text=True, check=False)  # noqa: S603
        url = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        if r.returncode != 0 or "gist.github.com" not in url:
            res["error"] = "gist create failed: " + (r.stderr or r.stdout)[-300:]
            return res
        gid = url.rstrip("/").split("/")[-1]
        idf.write_text(gid)
        res["created"] = True
    else:
        body = json.dumps({"files": {GIST_FILE: {"content": text}}})
        r = subprocess.run([GH, "api", "--method", "PATCH", f"gists/{gid}", "--input", "-"], input=body, capture_output=True, text=True, check=False)  # noqa: S603
        if r.returncode != 0:
            res["error"] = "gist update failed: " + (r.stderr or r.stdout)[-300:]
            return res
    res["gist_id"], res["url"] = gid, f"https://gist.github.com/Hamzah030605/{gid}"
    res["raw_url"] = f"https://gist.githubusercontent.com/Hamzah030605/{gid}/raw"  # bare form: always the latest revision of the single-file gist (the name-based form can 404 after a rename)
    # readable WITHOUT authentication: a plain system curl request with no token, and it returns exactly what was just written
    c = subprocess.run(["/usr/bin/curl", "-sS", "-L", "--max-time", "30", "-H", "Cache-Control: no-cache", "-w", "\n%{http_code}", f"{res['raw_url']}?nocache={datetime.now(UTC):%H%M%S%f}"], capture_output=True, check=False)  # noqa: S603
    out = c.stdout.decode(errors="replace")
    body_txt, _, code = out.rpartition("\n")
    res["http_status"] = code.strip()
    res["unauth_read"] = c.returncode == 0 and code.strip() == "200"
    res["content_matches"] = bool(res["unauth_read"] and hashlib.sha256(body_txt.strip().encode()).hexdigest() == hashlib.sha256(text.strip().encode()).hexdigest())
    if not res["unauth_read"]:
        res["error"] = f"unauthenticated read failed: http {code.strip()} {c.stderr.decode()[-120:]}"
    elif not res["content_matches"]:
        res["error"] = "unauthenticated read succeeded but the content differs from what was written (CDN lag or truncation)"
    res["ok"] = bool(res["unauth_read"] and res["content_matches"])
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", type=Path)
    ap.add_argument("--stage", default="final")
    ap.add_argument("--failure")
    ap.add_argument("--note", default="")
    ap.add_argument("--test", action="store_true", help="write GW19_TEST_DECISION.md in the repository; no gist, no status file")
    a = ap.parse_args()
    now = datetime.now(UTC)
    EV.mkdir(parents=True, exist_ok=True)
    lv = EV / "_last_verified.json"
    last = json.loads(lv.read_text()) if lv.exists() else None
    d: dict | None = None
    pack_line, table, extra, status, label = "", [], [], "FAILED", "failed"
    failure, pack = a.failure, a.pack

    def show_last(prefix: str) -> None:
        nonlocal d, pack_line, table
        if not last:
            extra.append("No verified pack is recorded.")
            return
        pk = Path(last["pack"])
        try:
            ok, man = verify_manifest(pk)
            if not ok:
                raise ValueError(man)
            d = build_decision(pk)
            pack_line = f"{prefix} pack `{pk.name}`, verified {last['verified_at']} (stage {last['stage']}): {man}."
            table = table_block(pk)
        except Exception as e:  # noqa: BLE001
            d = None
            extra.append(f"(the last verified pack no longer verifies, so no recommendation is shown from it: {e})")

    if pack and not failure:
        ok, man = verify_manifest(pack)
        if not ok:
            failure = f"pack manifest did not verify: {man}"
        else:
            try:
                d = build_decision(pack)
                pack_line = f"Pack `{pack.name}`: {man}."
                table = table_block(pack)
                age_h = (now - datetime.fromisoformat(d["data_fetched_at"])).total_seconds() / 3600
                status = "STALE" if age_h > STALE_HOURS and a.stage not in ("final", "check") else {"initial": "INITIAL", "final": "FINAL", "check": "FINAL"}.get(a.stage, a.stage.upper())
                label = {"INITIAL": "verified recommendation (refresh pending)", "FINAL": f"final refresh ({a.stage})", "STALE": "STALE verified recommendation"}.get(status, status.lower())
                extra = [f"Data fetched {d['data_fetched_at'][:16]} UTC ({age_h:.1f} h before this publication).", ""] + ([a.note, ""] if a.note else [])
                if not a.test:
                    lv.write_text(json.dumps({"pack": str(pack), "verified_at": now.isoformat(timespec="seconds"), "stage": a.stage, "strategy": d["sid"]}))
            except Exception as e:  # noqa: BLE001
                d = None
                failure = f"decision verification failed: {e}"
    elif a.stage == "started" and not failure:
        status, label = "RUNNING", "refresh running"
        extra = [f"The refresh started {now:%H:%M} UTC. {a.note}", "The last verified recommendation is shown below until the refresh completes.", ""]
        show_last("Last verified")
    if failure:
        status, label = "FAILED", "REFRESH FAILED"
        d, pack_line, table = None, "", []
        extra = [f"**FAILURE at {now:%H:%M} UTC:** {failure}", "", "The last verified recommendation below stays valid unless news changed; re-check the official injury flags before the deadline.", ""]
        show_last("Last verified")
    text = gist_markdown(label, status, now, d, extra, pack_line, table)
    repo_text = text + f"\n---\nRepository `{REPO}` (private), branch `{BRANCH}`. Full investigation: `docs/v10/GW19_FINAL_INDEPENDENT_DECISION.md`, `docs/v10/GW19_CHALLENGE.md`.\n"
    latest = ROOT / "docs/v10" / ("GW19_TEST_DECISION.md" if a.test else "GW19_LATEST_DECISION.md")
    latest.write_text(repo_text)
    paths = [str(latest.relative_to(ROOT))]
    gres: dict = {"ok": None, "skipped": True}
    if not a.test:
        try:
            gres = gist_publish(sanitise(text))
        except Exception as e:  # noqa: BLE001
            gres = {"ok": False, "error": str(e)}
    st = {"published_at": now.isoformat(timespec="seconds"), "status": status, "stage": a.stage, "pack": str(pack) if pack else None, "failure": failure, "strategy": d["sid"] if d else None,
          "gist_url": gres.get("url"), "gist_ok": gres.get("ok")}
    sp = ROOT / "docs/v10/GW19_PUBLISH_STATUS.json"
    if not a.test:
        sp.write_text(json.dumps(st, indent=1) + "\n")
        paths.append(str(sp.relative_to(ROOT)))
    if pack and d and not failure and not a.test and a.stage in ("final", "check"):
        dst = ROOT / "docs/v10/gw19_final_20270101" / f"refresh_{pack.name}"
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("PACK.md", "MANIFEST.json", "gw19_strategies.csv", "gw19_corrected_simulation.csv", "gw19_squad_table.csv", "gw19_contingencies.csv", "challenge_report.txt"):
            if (pack / f).exists():
                (dst / f).write_bytes((pack / f).read_bytes())
                paths.append(str((dst / f).relative_to(ROOT)))
    g = git_publish(paths, f"GW19 latest decision [{status}] ({a.stage}) {now:%H:%M}Z")
    if not a.test:  # record the git result in the status file too (second commit)
        st["git"] = {k: g.get(k) for k in ("ok", "commit", "remote_tip", "files_verified_on_remote", "error")}
        sp.write_text(json.dumps(st, indent=1) + "\n")
        g2 = git_publish([str(sp.relative_to(ROOT))], f"GW19 publish status [{status}] {now:%H:%M}Z")
        g["status_file_ok"] = g2.get("ok")
        g["ok"] = bool(g["ok"] and g2.get("ok"))
    with (EV / "_publish_log.txt").open("a") as fh:
        fh.write(f"{now.isoformat(timespec='seconds')} status={status} stage={a.stage} git_ok={g.get('ok')} commit={g.get('commit')} gist_ok={gres.get('ok')} {g.get('error', '')} {gres.get('error', '')}\n")
    print(json.dumps({"status": status, "git": g, "gist": gres}, indent=1, default=str))
    return 0 if g.get("ok") and gres.get("ok") in (True, None) and not failure else 1


if __name__ == "__main__":
    sys.exit(main())
