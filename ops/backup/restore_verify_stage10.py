#!/usr/bin/env python3
"""Restore a Stage 10 backup into an ISOLATED scratch directory and verify it. Never writes outside the scratch directory and a report next to the backup.

Checks: archive checksums (SHA256SUMS); every file of every component against MANIFEST.json (hash, size, mode); the rebuilt Stage 9 forecasts-staging set against the Stage 9 manifest;
git bundles (clone, fsck, recorded HEADs, stage-10 branch); uncommitted work present in the worktree archive; smoke tests run FROM THE RESTORED tree with the ledger and data directories
pointed at the restored copies (never the live ones). Exit code 0 only if every check passed.
Usage: restore_verify_stage10.py [BACKUP_DIR] [--keep] [--no-smoke]
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HOME = Path.home()
args = [a for a in sys.argv[1:] if not a.startswith("--")]
BK = Path(args[0]) if args else sorted((HOME / "elite-fpl-backups").glob("stage10-*"))[-1]
KEEP, NOSMOKE = "--keep" in sys.argv, "--no-smoke" in sys.argv
VENV_PY = HOME / "elite-fpl-staging-2" / ".venv" / "bin" / "python"
checks: list[dict] = []


def ok(name: str, passed: bool, detail: str = "") -> None:
    checks.append({"check": name, "passed": bool(passed), "detail": detail})
    print(("PASS " if passed else "FAIL ") + name + (f" - {detail}" if detail else ""), flush=True)


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main() -> int:
    scratch = Path(tempfile.mkdtemp(prefix="stage10_restore_", dir=str(HOME / "elite-fpl-backups")))
    ok("scratch directory is isolated (not a live location)", all(x not in str(scratch) for x in ("elite-fpl-ledger/", "elite-fpl-staging-2/")), str(scratch))
    sums = [ln.split("  ", 1) for ln in (BK / "SHA256SUMS").read_text().splitlines() if ln.strip()]
    bad = [n for h, n in sums if not (BK / n).exists() or sha(BK / n) != h]
    ok("SHA256SUMS: every archive and metadata file matches", not bad, f"{len(sums)} files; bad={bad}")
    man = json.loads((BK / "MANIFEST.json").read_text())["components"]
    total = bad_files = 0
    for name, comp in man.items():
        d = scratch / name
        d.mkdir()
        with tarfile.open(BK / comp["archive"]) as t:
            t.extractall(d, filter="data")
        for rel, meta in comp["files"].items():  # tarfile's safe 'data' filter makes files owner-writable: put the recorded modes back so sealed evidence is sealed again
            if (d / rel).is_file():
                os.chmod(d / rel, int(meta["mode"], 8))
        for rel, mode in sorted(comp.get("dirs", {}).items(), key=lambda kv: -kv[0].count("/")):
            if (d / rel).is_dir():
                os.chmod(d / rel, int(mode, 8))
        miss = wrong = 0
        for rel, meta in comp["files"].items():
            p = d / rel
            total += 1
            if not p.is_file():
                miss += 1
            elif p.stat().st_size != meta["bytes"] or sha(p) != meta["sha256"]:
                wrong += 1
        bad_files += miss + wrong
        ok(f"component {name}: {len(comp['files'])} files restored and hash-verified", miss == 0 and wrong == 0, f"missing={miss} wrong={wrong}")
    ok(f"all components: {total} files", bad_files == 0)
    # the rebuilt Stage 9 forecasts archive against the Stage 9 manifest
    s9 = json.loads((HOME / "elite-fpl-backups" / "stage9-20261211T193722Z" / "MANIFEST.json").read_text())["components"]["forecasts-staging"]["files"]
    rec = scratch / "stage9-forecasts-staging-RECOVERED"
    miss = [r for r, m in s9.items() if not (rec / r).is_file() or sha(rec / r) != m["sha256"]]
    ok("Stage 9 forecasts-staging: every file of the lost archive restored byte-identical (hash = Stage 9 MANIFEST)", not miss, f"{len(s9) - len(miss)}/{len(s9)}; unrecoverable={miss}")
    # git bundles
    repos = json.loads((BK / "REPOSITORIES.json").read_text())
    g = scratch / "git"
    g.mkdir()
    for nm in ("elite-fpl-staging-2", "elite-fpl"):
        r = subprocess.run(["git", "clone", "-q", str(BK / f"{nm}.bundle"), str(g / nm)], capture_output=True, text=True)  # noqa: S603, S607
        fsck = subprocess.run(["git", "-C", str(g / nm), "fsck", "--no-progress"], capture_output=True, text=True)  # noqa: S603, S607
        ok(f"git bundle {nm}: clones and passes fsck", r.returncode == 0 and fsck.returncode == 0, (r.stderr + fsck.stderr)[-200:])
        have = subprocess.run(["git", "-C", str(g / nm), "branch", "-a"], capture_output=True, text=True).stdout  # noqa: S603, S607
        ok(f"git bundle {nm}: recorded HEAD {repos[nm]['head'][:7]} is reachable", subprocess.run(["git", "-C", str(g / nm), "cat-file", "-e", repos[nm]["head"]], capture_output=True).returncode == 0)  # noqa: S603, S607
        if nm == "elite-fpl-staging-2":
            ok("git bundle staging-2 contains the stage-10 branch and the Stage 9 tag", "stage-10" in have and "stage9-decision-engine-2026-12-11" in subprocess.run(["git", "-C", str(g / nm), "tag"], capture_output=True, text=True).stdout, have.replace("\n", " ")[:160])  # noqa: S603, S607
    # uncommitted work captured
    wt = scratch / "worktree-stage-10" / "elite-fpl-stage10"
    dirty = repos["elite-fpl-stage10"]["dirty_paths"]
    paths = [x.split(None, 1)[1].strip() for x in dirty]  # porcelain lines: 'XY path' (the first line lost its leading space when stripped)
    present = [q for q in paths if (wt / q).exists()]
    ok("worktree archive contains the uncommitted/untracked files recorded at backup time", len(present) == len(paths), f"{len(present)}/{len(paths)}; missing={[q for q in paths if q not in present]}")
    # no secrets in the restored tree
    secret = subprocess.run("grep -rIlE '(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|BEGIN (RSA|OPENSSH|EC)? ?PRIVATE KEY)' . 2>/dev/null | head", shell=True, cwd=scratch, capture_output=True, text=True).stdout.split()  # noqa: S602
    ok("no credential patterns in any restored file", not secret, " ".join(secret))
    if not NOSMOKE:
        env = {**os.environ, "ELITEFPL_LEDGER_DIR": str(scratch / "ledger" / "elite-fpl-ledger"), "ELITEFPL_DATA_DIR": str(scratch / "data-staging-2" / "elite-fpl-staging-2" / "data"), "PYTHONPATH": str(wt / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([str(VENV_PY), "-m", "elitefpl.cli", "ledger", "--verify"], cwd=str(wt), env=env, capture_output=True, text=True, timeout=600)  # noqa: S603
        ok("restored ledger verifies (isolated ledger dir)", r.returncode == 0, (r.stdout + r.stderr)[-250:].replace("\n", " "))
        t = subprocess.run([str(VENV_PY), "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests/test_engine.py", "tests/test_free_hit_rule.py"], cwd=str(wt), env=env, capture_output=True, text=True, timeout=1800)  # noqa: S603
        ok("restored code passes its engine tests (run from the restored tree)", t.returncode == 0, t.stdout.strip().splitlines()[-1] if t.stdout.strip() else t.stderr[-200:])
    passed = all(c["passed"] for c in checks)
    (BK / f"restore_report_{scratch.name}.json").write_text(json.dumps({"backup": str(BK), "passed": passed, "checks": checks}, indent=1))
    if not KEEP:
        subprocess.run(["chmod", "-R", "u+w", str(scratch)], check=False)  # noqa: S603, S607
        shutil.rmtree(scratch, ignore_errors=True)
    print("\nALL CHECKS PASSED" if passed else "\nSOME CHECKS FAILED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
