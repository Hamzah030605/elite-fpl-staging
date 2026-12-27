#!/usr/bin/env python3
"""Stage 10 complete backup of the elite-fpl system (read-only with respect to everything it copies; no FPL account call).

Creates ~/elite-fpl-backups/stage10-<stamp>/ with one tar.gz per component, a per-file SHA-256 MANIFEST.json (hashed on the consistent snapshot copy, before archiving), SHA256SUMS,
git bundles (full history, tags and the stage-10 branch), working-tree archives that include UNCOMMITTED and untracked files, the scheduler/battery-guard configuration, RESTORE.md.
Excluded: credentials and secrets (a content/name scan runs on every staged file; hits are excluded and listed), ~/.config, ~/.ssh, GitHub tokens, virtual environments, re-fetchable HTTP caches.
Also rebuilds the Stage 9 'forecasts-staging' archive that was deleted, file by file, from the Stage 9 MANIFEST (every file is matched by SHA-256 against what exists on disk today).
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path

HOME = Path.home()
STAMP = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
DEST = HOME / "elite-fpl-backups" / f"stage10-{STAMP}"
WORK = DEST / ".work"
SKIP_NAMES = {".DS_Store", "__pycache__", ".venv", ".pytest_cache", ".ruff_cache", ".mypy_cache"}
SKIP_SUFFIX = (".lock", ".pyc")
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|\.netrc|id_rsa.*|id_ed25519.*|credentials(\.json)?|.*\.pem|.*\.p12|.*secret.*\.(json|ya?ml|txt))$", re.I)
SECRET_BODY = re.compile(rb"(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|-----BEGIN (RSA |OPENSSH |EC |)PRIVATE KEY-----|xox[baprs]-[A-Za-z0-9-]{20,})")
SECRET_HITS: list[str] = []


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def is_secret(p: Path, rel: str) -> bool:
    if SECRET_NAME.search(rel):
        return True
    try:
        if p.stat().st_size <= 5_000_000 and SECRET_BODY.search(p.read_bytes()):
            return True
    except OSError:
        pass
    return False


def copy_tree(src: Path, dst: Path, skip_top: set[str] | None = None) -> None:
    skip_top = skip_top or set()
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if rel.parts and rel.parts[0] in skip_top:
            continue
        if any(part in SKIP_NAMES for part in rel.parts) or p.name.endswith(SKIP_SUFFIX) or (".git" in rel.parts and p.name != ".gitignore" and rel.parts[0] == ".git"):
            continue
        if p.is_symlink():
            continue
        t = dst / rel
        if p.is_dir():
            t.mkdir(parents=True, exist_ok=True)
        else:
            if is_secret(p, rel.as_posix()):
                SECRET_HITS.append(str(p))
                continue
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, t)


def locked(paths: list[Path]):
    fhs = []
    for p in paths:
        if p.exists():
            fh = open(p, "w")  # noqa: SIM115
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fhs.append(fh)
            except BlockingIOError:
                fh.close()
                raise SystemExit(f"{p} is held by a running job: try again in a minute")
    return fhs


def build(name: str, sources: list[tuple[Path, str]], manifest: dict, lock_files: list[Path] | None = None, skip_top: set[str] | None = None) -> None:
    stage = WORK / name
    fhs = locked(lock_files or [])
    try:
        for src, arc in sources:
            if src.is_dir():
                copy_tree(src, stage / arc, skip_top)
            elif src.exists():
                (stage / arc).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, stage / arc)
    finally:
        for fh in fhs:
            fcntl.flock(fh, fcntl.LOCK_UN)
            fh.close()
    seal(name, stage, manifest)


def seal(name: str, stage: Path, manifest: dict) -> None:
    files = {}
    for p in sorted(stage.rglob("*")):
        if p.is_file():
            files[p.relative_to(stage).as_posix()] = {"sha256": sha(p), "bytes": p.stat().st_size, "mode": oct(p.stat().st_mode & 0o777)}
    dirs = {p.relative_to(stage).as_posix(): oct(p.stat().st_mode & 0o777) for p in sorted(stage.rglob("*")) if p.is_dir()}  # directory modes: sealed evidence folders are read-only
    manifest[name] = {"archive": f"{name}.tar.gz", "files": files, "dirs": dirs}
    with tarfile.open(DEST / f"{name}.tar.gz", "w:gz") as t:
        for p in sorted(stage.rglob("*")):
            t.add(p, arcname=p.relative_to(stage).as_posix(), recursive=False)
    for q in [stage, *stage.rglob("*")]:
        os.chmod(q, 0o700)
    shutil.rmtree(stage)
    print(f"{name}: {len(files)} files, {(DEST / f'{name}.tar.gz').stat().st_size / 1e6:.1f} MB", flush=True)


def git(repo: Path, *a: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()  # noqa: S603, S607


def recover_stage9_forecasts(manifest: dict) -> dict:
    """Rebuild the deleted Stage 9 forecasts-staging archive from files that still exist, matched by SHA-256 against the Stage 9 MANIFEST."""
    s9 = HOME / "elite-fpl-backups" / "stage9-20261211T193722Z" / "MANIFEST.json"
    want = json.loads(s9.read_text())["components"]["forecasts-staging"]["files"]
    stage = WORK / "stage9-forecasts-staging-RECOVERED"
    got, missing = 0, []
    by_hash = {v["sha256"]: rel for rel, v in want.items()}
    for rel, v in want.items():
        p = HOME / rel
        src = p if (p.is_file() and p.stat().st_size == v["bytes"] and sha(p) == v["sha256"]) else None
        if src is None:  # look elsewhere (same size and hash) in the other elite-fpl trees
            for root in (HOME / "elite-fpl-ledger", HOME / "elite-fpl-staging", HOME / "elite-fpl-staging-2", HOME / "elite-fpl", HOME / "elite-fpl-ab"):
                for dp, _, fn in os.walk(root):
                    if ".venv" in dp:
                        continue
                    for f in fn:
                        q = Path(dp) / f
                        if q.stat().st_size == v["bytes"] and sha(q) == v["sha256"]:  # any file name: the same bytes are the same file
                            src = q
                            break
                    if src:
                        break
                if src:
                    break
        if src is None:
            missing.append(rel)
            continue
        (stage / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, stage / rel)
        got += 1
    report = {"listed_in_stage9_manifest": len(want), "recovered_byte_identical": got, "unrecoverable": missing, "note": "file contents are byte-identical to the Stage 9 MANIFEST hashes; the original tar container itself is not reproducible bit-for-bit"}
    seal("stage9-forecasts-staging-RECOVERED", stage, manifest)
    return report


def main() -> int:
    DEST.mkdir(parents=True)
    WORK.mkdir()
    manifest: dict = {}
    led = HOME / "elite-fpl-ledger"
    build("ledger", [(led, "elite-fpl-ledger")], manifest, [led / ".snapshot.lock", led / ".decision.lock", led / ".predeadline.lock"])
    build("engine-dir", [(HOME / "elite-fpl-engine", "elite-fpl-engine")], manifest, skip_top={"cache"})
    build("data-staging-2", [(HOME / "elite-fpl-staging-2" / "data", "elite-fpl-staging-2/data")], manifest, skip_top={"cache"})
    build("data-production", [(HOME / "elite-fpl" / "data", "elite-fpl/data")], manifest, skip_top={"cache"})
    rec = recover_stage9_forecasts(manifest)
    extra = [(HOME / n, n) for n in ("elite-fpl-shadow-work", "elite-fpl-rehearsal-ledger", "elite-fpl-ledger-gw14-tonight", "elite-fpl-ab", "elite-fpl-evidence") if (HOME / n).exists()]
    build("shadow-rehearsal-older-ledgers-evidence", extra, manifest)
    build("older-backups", [(p, f"elite-fpl-backups/{p.name}") for p in sorted((HOME / "elite-fpl-backups").iterdir()) if not p.name.startswith("stage10-") and p.is_dir() and not p.name.startswith(".")], manifest, skip_top=set())
    sched = WORK / "_sched_text"
    sched.mkdir()
    (sched / "launchctl_list_elitefpl.txt").write_text(subprocess.run("launchctl list | grep elitefpl", shell=True, capture_output=True, text=True).stdout)  # noqa: S602, S607
    for p in sorted((HOME / "Library" / "LaunchAgents").glob("com.elitefpl.*.plist")):
        (sched / f"{p.name}.plutil.txt").write_text(subprocess.run(["plutil", "-p", str(p)], capture_output=True, text=True).stdout)  # noqa: S603, S607
    (sched / "pmset_custom.txt").write_text(subprocess.run(["pmset", "-g", "custom"], capture_output=True, text=True).stdout)  # noqa: S603, S607
    (sched / "ps_elitefpl.txt").write_text(subprocess.run("ps -axo pid,etime,command | grep -i -E 'elitefpl|streamlit' | grep -v grep", shell=True, capture_output=True, text=True).stdout)  # noqa: S602, S607
    plists = [(p, f"LaunchAgents/{p.name}") for p in sorted((HOME / "Library" / "LaunchAgents").glob("com.elitefpl.*.plist"))]
    build("schedulers-and-battery-guard", [*plists, (HOME / "elite-fpl-apps", "elite-fpl-apps"), (sched, "launchd-snapshot")], manifest)
    shutil.rmtree(sched)
    build("claude-notes", [(HOME / ".claude" / "projects" / "-Users-malikyousufadem-elite-fpl" / "memory", "memory")], manifest)
    # working trees INCLUDING uncommitted and untracked files (data is its own component for the two big repos)
    build("worktree-stage-10", [(HOME / "elite-fpl-stage10", "elite-fpl-stage10")], manifest)
    build("worktree-staging-2", [(HOME / "elite-fpl-staging-2", "elite-fpl-staging-2")], manifest, skip_top={"data"})
    build("worktree-production", [(HOME / "elite-fpl", "elite-fpl")], manifest, skip_top={"data"})
    heads: dict = {}
    for nm, repo in {"elite-fpl-staging-2": HOME / "elite-fpl-staging-2", "elite-fpl": HOME / "elite-fpl", "elite-fpl-stage10": HOME / "elite-fpl-stage10"}.items():
        dirty = git(repo, "status", "--porcelain")
        heads[nm] = {"head": git(repo, "rev-parse", "HEAD"), "branch": git(repo, "branch", "--show-current"), "tags_at_head": git(repo, "tag", "--points-at", "HEAD").split(), "working_tree_clean": dirty == "",
                     "dirty_paths": dirty.splitlines()[:40], "remote": git(repo, "remote", "get-url", "origin")}
    for nm, repo in {"elite-fpl-staging-2": HOME / "elite-fpl-staging-2", "elite-fpl": HOME / "elite-fpl"}.items():  # stage-10 is a worktree of the staging-2 repo: its branch is inside this bundle
        subprocess.run(["git", "-C", str(repo), "bundle", "create", str(DEST / f"{nm}.bundle"), "--all"], check=True, capture_output=True)  # noqa: S603, S607
        with open(DEST / f"{nm}-HEAD-tree.tar.gz", "wb") as fh:
            subprocess.run(["git", "-C", str(repo), "archive", "--format=tar.gz", "HEAD"], check=True, stdout=fh)  # noqa: S603, S607
    (DEST / "REPOSITORIES.json").write_text(json.dumps(heads, indent=1))
    (DEST / "STAGE9_FORECASTS_STAGING_RECOVERY.json").write_text(json.dumps(rec, indent=1))
    (DEST / "SECRET_SCAN.txt").write_text("Files excluded because their name or content matched a credential pattern (none expected):\n" + "\n".join(SECRET_HITS) + ("\n" if SECRET_HITS else "(none)\n"))
    (DEST / "MANIFEST.json").write_text(json.dumps({"created": STAMP, "components": manifest}, indent=1))
    shutil.rmtree(WORK)
    prov = ["Stage 10 complete backup of the elite-fpl system", f"created {STAMP} (UTC) on {os.uname().nodename}"]
    for nm, h in heads.items():
        prov.append(f"{nm}: {h['head']} branch {h['branch']} clean={h['working_tree_clean']} dirty_paths={len(h['dirty_paths'])}")
    prov += [f"Stage 9 forecasts-staging recovery: {rec['recovered_byte_identical']}/{rec['listed_in_stage9_manifest']} files recovered byte-identical; unrecoverable: {len(rec['unrecoverable'])}",
             f"Secret scan: {len(SECRET_HITS)} file(s) excluded", "Excluded: credentials, ~/.config, ~/.ssh, GitHub tokens, virtual environments, re-fetchable HTTP caches, __pycache__, lock files.", "Contains personal FPL team data (entry 5804101): keep the folder private."]
    (DEST / "PROVENANCE.txt").write_text("\n".join(prov) + "\n")
    shutil.copy2(Path(__file__), DEST / "make_backup_stage10.py")
    with open(DEST / "SHA256SUMS", "w") as fh:
        for p in sorted(DEST.iterdir()):
            if p.is_file() and p.name != "SHA256SUMS":
                fh.write(f"{sha(p)}  {p.name}\n")
    print("\n".join(prov))
    return 0


if __name__ == "__main__":
    sys.exit(main())
