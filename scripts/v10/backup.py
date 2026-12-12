#!/usr/bin/env python3
"""Stage 10 backup and restore verification (read-only towards everything it copies; no FPL account is touched).

    python3 scripts/v10/backup.py make                      -> ~/elite-fpl-backups/stage10-<stamp>/
    python3 <backup>/backup.py verify [--scratch DIR]       restore into an isolated directory and check it, including the test suite and the dashboard run from the restored copy

Excluded: credentials and secrets, ~/.config and tokens, conversation transcripts, virtual environments, re-fetchable HTTP caches, the engine's solve cache, lock files. Earlier backups stay
where they are and are not nested inside this one.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent
SKIP_NAMES = {".DS_Store", "__pycache__", ".venv", "cache"}
SKIP_SUFFIX = (".lock", ".pyc", ".tmp")
REPOS = {"elite-fpl-staging-2": HOME / "elite-fpl-staging-2", "elite-fpl": HOME / "elite-fpl"}
AGENTS = ("decision.tick", "keepawake.dynamic", "ledger.predeadline", "ledger.snapshot", "ledger.deadline-watch", "external.capture")


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def run(*cmd: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, **kw)  # noqa: S603


# ------------------------------------------------------------------------------------------------ make
def copy_tree(src: Path, dst: Path) -> None:
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if any(part in SKIP_NAMES for part in rel.parts) or p.name.endswith(SKIP_SUFFIX) or p.is_symlink():
            continue
        t = dst / rel
        if p.is_dir():
            t.mkdir(parents=True, exist_ok=True)
        else:
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, t)


def writable_rmtree(path: Path) -> None:
    for q in [path, *path.rglob("*")]:
        if not q.is_symlink():
            os.chmod(q, 0o700)
    shutil.rmtree(path)


def build(dest: Path, name: str, sources: list[tuple[Path, str]], manifest: dict, lock_files: tuple = ()) -> None:
    stage = dest / ".work" / name
    held = []
    try:
        for p in lock_files:
            if p.exists():
                fh = open(p, "r+")  # noqa: SIM115 - held while the snapshot is copied
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise SystemExit(f"{p} is held by a running job: try again in a minute") from None
                held.append(fh)
        for src, arc in sources:
            if src.is_dir():
                copy_tree(src, stage / arc)
            elif src.exists():
                (stage / arc).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, stage / arc)
    finally:
        for fh in held:
            fcntl.flock(fh, fcntl.LOCK_UN)
            fh.close()
    files = {p.relative_to(stage).as_posix(): {"sha256": sha(p), "bytes": p.stat().st_size, "mode": oct(p.stat().st_mode & 0o777)} for p in sorted(stage.rglob("*")) if p.is_file()}
    manifest[name] = {"archive": f"{name}.tar.gz", "files": files}
    with tarfile.open(dest / f"{name}.tar.gz", "w:gz") as t:
        for p in sorted(stage.rglob("*")):
            t.add(p, arcname=p.relative_to(stage).as_posix(), recursive=False)
    writable_rmtree(stage)
    print(f"{name}: {len(files)} files, {(dest / f'{name}.tar.gz').stat().st_size / 1e6:.1f} MB", flush=True)


def make() -> int:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    dest = HOME / "elite-fpl-backups" / f"stage10-{stamp}"
    (dest / ".work").mkdir(parents=True)
    manifest: dict = {}
    led = HOME / "elite-fpl-ledger"
    build(dest, "ledger", [(led, "elite-fpl-ledger")], manifest, (led / ".snapshot.lock", led / ".decision.lock", led / ".predeadline.lock"))
    shadow = HOME / "elite-fpl-shadow-work"
    build(dest, "shadow-work-GW15", [*[(d, f"elite-fpl-shadow-work/{d.name}") for d in sorted(shadow.glob("GW15_*"))], (shadow / ".LIVE_STATE", "elite-fpl-shadow-work/.LIVE_STATE")], manifest)
    for name, repo in (("forecasts-staging", "elite-fpl-staging-2"), ("forecasts-production", "elite-fpl")):
        build(dest, name, [(HOME / repo / "data" / "processed", f"{repo}/data/processed"), (HOME / repo / "data" / "raw", f"{repo}/data/raw")], manifest)
    text = dest / ".work" / "_sched"
    text.mkdir(parents=True)
    (text / "launchctl_list_elitefpl.txt").write_text("\n".join(x for x in run("launchctl", "list").stdout.splitlines() if "elitefpl" in x) + "\n")
    (text / "pmset_custom.txt").write_text(run("pmset", "-g", "custom").stdout)
    plists = [(p, f"LaunchAgents/{p.name}") for p in sorted((HOME / "Library" / "LaunchAgents").glob("com.elitefpl.*.plist"))]
    build(dest, "schedulers-and-apps", [*plists, (HOME / "elite-fpl-apps", "elite-fpl-apps"), (text, "launchd-snapshot")], manifest)
    shutil.rmtree(text)
    build(dest, "claude-notes", [(HOME / ".claude" / "projects" / "-Users-malikyousufadem-elite-fpl" / "memory", "memory")], manifest)
    heads = {}
    for name, repo in REPOS.items():
        git = lambda *a, r=repo: run("git", "-C", str(r), *a, check=True).stdout.strip()  # noqa: E731
        heads[name] = {"head": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"), "tags_at_head": git("tag", "--points-at", "HEAD").split(), "working_tree_clean": git("status", "--porcelain") == ""}
        run("git", "-C", str(repo), "bundle", "create", str(dest / f"{name}.bundle"), "--all", check=True)
    (dest / "REPOSITORIES.json").write_text(json.dumps(heads, indent=1))
    (dest / "MANIFEST.json").write_text(json.dumps({"created": stamp, "components": manifest}, indent=1))
    shutil.rmtree(dest / ".work")
    shutil.copy2(Path(__file__), dest / "backup.py")
    (dest / "RESTORE.md").write_text("# Restore\n\n1. `python3 backup.py verify` checks this backup in a scratch directory.\n2. Clone the two `.bundle` files to `~/elite-fpl-staging-2` and `~/elite-fpl`; create each `.venv` and `pip install -e .`.\n"
                                     "3. Extract `ledger.tar.gz` into your home folder (and the `forecasts-*` archives there too).\n4. Copy `LaunchAgents/*.plist` to `~/Library/LaunchAgents/` and `launchctl bootstrap gui/$(id -u) <plist>`.\n\n"
                                     "Contains your FPL team data (squads, transfers) from public endpoints: keep this folder private.\n")
    (dest / "SHA256SUMS").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(dest.iterdir()) if p.is_file() and p.name != "SHA256SUMS"))
    print(f"\nbackup written to {dest}")
    return 0


# ------------------------------------------------------------------------------------------------ verify
def verify(scratch: Path, python: str) -> int:
    results: list[dict] = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        results.append({"check": name, "ok": bool(ok), "detail": detail})
        print(("OK   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)

    scratch.mkdir(parents=True, exist_ok=True)
    s = str(scratch.resolve())
    assert not any(s == str(HOME / x) or s.startswith(str(HOME / x) + "/") for x in ("elite-fpl-ledger", "elite-fpl-shadow-work", "elite-fpl", "elite-fpl-staging-2")), "the scratch directory must not be a live location"
    man = json.loads((HERE / "MANIFEST.json").read_text())
    sums = dict(reversed(ln.split("  ", 1)) for ln in (HERE / "SHA256SUMS").read_text().splitlines() if ln.strip())
    bad = [n for n, h in sums.items() if not (HERE / n).exists() or sha(HERE / n) != h]
    chk("checksums of every archive, bundle and metadata file", not bad and len(sums) >= 10, f"{len(sums)} files; bad: {bad}")
    for comp, d in man["components"].items():
        dest = scratch / comp
        with tarfile.open(HERE / d["archive"]) as t:
            base = dest.resolve()
            for m in t.getmembers():
                target = (dest / m.name).resolve()
                if not (target == base or base in target.parents) or m.issym() or m.islnk():
                    raise SystemExit(f"unsafe member in archive: {m.name}")
            t.extractall(dest, filter="fully_trusted")  # noqa: S202 - members validated above
        bad = [r for r, meta in d["files"].items() if not (dest / r).exists() or sha(dest / r) != meta["sha256"] or oct((dest / r).stat().st_mode & 0o777) != meta["mode"]]
        chk(f"component {comp}: {len(d['files'])} files identical (content and permissions)", not bad, f"bad: {bad[:3]}" if bad else "")
    led = scratch / "ledger" / "elite-fpl-ledger"
    n, bad = 0, []
    for pattern in ("runs/*/manifest.json", "deadline/GW*/*/manifest.json", "shadow/GW*/*/manifest.json", "candidates/GW*/*/manifest.json"):
        for mf in led.glob(pattern):
            for name, h in (json.loads(mf.read_text()).get("files") or {}).items():
                n += 1
                if not (mf.parent / name).exists() or sha(mf.parent / name) != h:
                    bad.append(str((mf.parent / name).relative_to(led)))
    chk("ledger: every file of every sealed manifest re-hashes", not bad and n > 100, f"{n} files; bad: {bad[:3]}")
    squads = sorted((led / "squad").glob("2*.json"))
    chk("ledger: squad pointer matches the newest squad archive", bool(squads) and hashlib.sha256(squads[-1].read_bytes()).hexdigest() == (led / "squad" / "latest.hash").read_text().strip(), f"{len(squads)} files")
    pre = sorted((led / "prospective").glob("GW*/*.sha256"))
    chk("pre-registration and decision records match their checksums", bool(pre) and all(sha(p.with_suffix(".json")) == p.read_text().split()[0] for p in pre), f"{len(pre)} records")
    chk("live-ledger marker restored", (led / ".LIVE_LEDGER").exists())
    pubs = [json.loads(x) for p in (led / "engine" / "prospective").glob("GW*/publications.jsonl") for x in p.read_text().splitlines() if x.strip()]
    moved = lambda run_dir: led / Path(run_dir).relative_to(HOME / "elite-fpl-ledger")  # noqa: E731
    bad = [p["run_id"] for p in pubs if not (moved(p["run_dir"]) / "recommendation.json").exists() or sha(moved(p["run_dir"]) / "recommendation.json") != p["sha256"]]
    chk("engine: every recorded publication matches its archived recommendation", not bad, f"{len(pubs)} publications; bad: {bad[:3]}")
    mdir = scratch / "forecasts-staging" / "elite-fpl-staging-2" / "data" / "processed" / "models"
    frozen = sorted(mdir.glob("*.frozen.json"))
    chk("frozen model bundles match their recorded SHA-256", len(frozen) >= 2 and all(sha(p.with_name(p.name.replace(".frozen.json", ""))) == json.loads(p.read_text())["sha256"] for p in frozen), f"{[p.name for p in frozen]}")
    heads = json.loads((HERE / "REPOSITORIES.json").read_text())
    for name, info in heads.items():
        clone = scratch / f"clone-{name}"
        r1 = run("git", "clone", "-q", "-b", info["branch"], str(HERE / f"{name}.bundle"), str(clone))
        r2 = run("git", "-C", str(clone), "fsck", "--no-progress")
        head = run("git", "-C", str(clone), "rev-parse", "HEAD").stdout.strip()
        chk(f"repository {name}: clones from the bundle, fsck clean, head as recorded", r1.returncode == 0 and r2.returncode == 0 and head == info["head"], head[:10])
    pl = sorted((scratch / "schedulers-and-apps" / "LaunchAgents").glob("com.elitefpl.*.plist"))
    chk("launchd agents restored and valid", all(run("plutil", "-lint", str(p)).returncode == 0 for p in pl) and all(f"com.elitefpl.{x}.plist" in {p.name for p in pl} for x in AGENTS), f"{len(pl)} plists")
    chk("battery guard restored", (scratch / "schedulers-and-apps" / "elite-fpl-apps" / "battery_guard.py").exists())
    # the restored system must actually work: its own tests, and its dashboard on its own ledger
    clone = scratch / "clone-elite-fpl-staging-2"
    env = {k: v for k, v in os.environ.items() if not k.startswith("ELITEFPL_")} | {"PYTHONPATH": str(clone / "src"), "PYTHONWARNINGS": "ignore"}
    r = run(python, "-m", "pytest", "-q", "-p", "no:cacheprovider", cwd=str(clone), env=env)
    chk("restored repository: test suite passes", r.returncode == 0, (r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1][:120])
    if (led / "engine" / "LATEST").exists():
        run_dir = moved((led / "engine" / "LATEST").read_text().strip())
        (led / "engine" / "LATEST").write_text(str(run_dir))  # the pointer is absolute: re-point it inside the scratch copy
        panel = scratch / "panel.py"
        panel.write_text("from elitefpl.app import oneclick_panel\noneclick_panel.render()\n")
        code = "import sys\nfrom streamlit.testing.v1 import AppTest\nat=AppTest.from_file(sys.argv[1], default_timeout=60).run()\nprint('APP', len(at.exception), len(at.tabs))\n"
        r = run(python, "-c", code, str(panel), env={**env, "ELITEFPL_LEDGER_DIR": str(led), "ELITEFPL_ENGINE_HOME": str(scratch / "engine-home")})
        chk("restored dashboard shows the restored recommendation", "APP 0 3" in r.stdout, r.stdout.strip()[-60:] or r.stderr[-200:])
    ok = all(c["ok"] for c in results)
    (scratch / "restore_report.json").write_text(json.dumps({"backup": str(HERE), "ok": ok, "checks": results}, indent=1))
    print(f"\n{sum(c['ok'] for c in results)}/{len(results)} checks passed; report {scratch / 'restore_report.json'}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("make", "verify"))
    ap.add_argument("--scratch", type=Path)
    ap.add_argument("--venv-python", default=str(HOME / "elite-fpl-staging-2" / ".venv" / "bin" / "python"))
    a = ap.parse_args()
    if a.command == "make":
        return make()
    return verify(a.scratch or Path(tempfile.mkdtemp(prefix="elitefpl_restore_")), a.venv_python)


if __name__ == "__main__":
    sys.exit(main())
