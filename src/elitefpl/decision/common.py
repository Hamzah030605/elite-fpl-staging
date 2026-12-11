"""Shared plumbing: frozen information sets, fingerprints, power checks, the immutable stage cache (read-only with respect to FPL)."""

from __future__ import annotations

import hashlib
import json
import re
import stat
import subprocess
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path

from elitefpl import config
from elitefpl.decision import PIPELINE_VERSION
from elitefpl.forward.ledger import ledger_dir

POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


# ---------------------------------------------------------------------------------------------- hashing / json
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, default=str, separators=(",", ":"))


def sig_of(*parts) -> str:
    return sha256_bytes(canon(parts).encode())[:16]


def jdump(obj, path: Path) -> None:
    path.write_text(json.dumps(obj, indent=1, default=_js))


def _js(o):
    try:
        import numpy as np

        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:  # pragma: no cover
        pass
    return str(o)


# ---------------------------------------------------------------------------------------------- power
def power_state() -> tuple[int | None, bool]:
    """(battery percent, on mains power) from pmset; (None, True) if pmset is unavailable (e.g. a desktop or CI machine)."""
    try:
        out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=10).stdout  # noqa: S603, S607
    except (OSError, subprocess.SubprocessError):
        return None, True
    m = re.search(r"(\d+)%", out)
    return (int(m.group(1)) if m else None), ("AC Power" in out.splitlines()[0] if out else True)


def wait_for_ac(not_after: datetime | None = None, poll: float = 20.0, log=None) -> bool:
    """Block until mains power is present. False if ``not_after`` passes first (the caller then skips the heavy step)."""
    said = False
    while True:
        if power_state()[1]:
            return True
        if not_after is not None and datetime.now(UTC) >= not_after:
            return False
        if log and not said:
            log("waiting for mains power")
            said = True
        time.sleep(poll)


# ---------------------------------------------------------------------------------------------- frozen information
def shadow_records(event: int) -> list[Path]:
    root = ledger_dir() / "shadow" / f"GW{event}"
    return sorted(p.parent for p in root.glob("2*/record.json")) if root.exists() else []


def pick_shadow_record(event: int, stamp: str | None = None) -> Path:
    """The shadow record whose frozen information every stage uses: the one named, else the latest with identical, valid sides."""
    recs = shadow_records(event)
    if stamp:
        for r in recs:
            if r.name == stamp:
                return r
        raise FileNotFoundError(f"no shadow record {stamp} for GW{event}")
    for r in reversed(recs):
        rec = json.loads((r / "record.json").read_text())
        if rec.get("identical_information") and all(s.get("valid", s.get("returncode") == 0) for s in rec.get("sides", {}).values()):
            return r
    raise FileNotFoundError(f"no valid shadow record for GW{event}: run `elitefpl shadow run` first")


def shadow_work() -> Path:
    from elitefpl.forward.shadow import shadow_work as sw

    return sw()


def frozen_cache_dir(event: int, stamp: str) -> Path:
    return shadow_work() / f"GW{event}_{stamp}" / "frozen_cache"


def frozen_hash(rec_dir: Path) -> str:
    """Hash of the frozen information manifest (per-file hashes) recorded by the shadow run."""
    fi = json.loads((rec_dir / "frozen_information.json").read_text())
    return sig_of(fi.get("captured_at"), fi.get("files"))


def ensure_workdir(event: int, stamp: str) -> Path:
    """Private data directory seeded from the frozen cache (this repository's own models and odds archive); ELITEFPL_DATA_DIR points here for every stage."""
    from elitefpl.forward.shadow import seed_work_dir

    fz = frozen_cache_dir(event, stamp)
    if not fz.exists():
        raise FileNotFoundError(f"frozen cache {fz} is gone (the shadow work area is pruned after 3 days); restore it from the evidence archive")
    wd = shadow_work() / f"GW{event}_{stamp}" / "decision_study" / "data"
    if not (wd / "cache").exists():
        seed_work_dir(wd, fz, config.PROJECT_ROOT / "data")
    return wd


def archive_frozen_cache(event: int, stamp: str, dest: Path) -> dict:
    """Keep the frozen inputs with the evidence (the work area is pruned): a tar.gz plus its hash; per-file hashes are in the shadow record."""
    fz = frozen_cache_dir(event, stamp)
    out = dest / "frozen_cache.tar.gz"
    if not out.exists():
        with tarfile.open(out, "w:gz") as t:
            t.add(fz, arcname="frozen_cache")
    return {"file": out.name, "sha256": sha256_file(out), "bytes": out.stat().st_size}


# ---------------------------------------------------------------------------------------------- fingerprints of code and models
def _git(repo: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30).stdout.strip()  # noqa: S603, S607
    except (OSError, subprocess.SubprocessError):
        return ""


def core_sha() -> str:
    """Hash of the forecasting, optimisation and data code every stage rests on (not of reports, docs or the decision package itself)."""
    base = Path(config.PROJECT_ROOT) / "src" / "elitefpl"
    files = sorted(p for d in ("models", "optimise", "data", "experiments") for p in (base / d).rglob("*.py")) + [base / "pipeline.py"]
    h = hashlib.sha256()
    for f in files:
        h.update(f.relative_to(base).as_posix().encode())
        h.update(sha256_file(f).encode())
    return h.hexdigest()[:16]


def code_fingerprint() -> dict:
    staging = config.PROJECT_ROOT
    prod = Path.home() / "elite-fpl"
    diff = _git(staging, "diff", "HEAD", "--", "src")
    models = {}
    for h in sorted((Path(config.PROJECT_ROOT) / "data" / "processed" / "models").glob("*.frozen.json")):  # the repository's frozen bundles (the work directory holds copies)
        models[h.name.replace(".pkl.frozen.json", "").replace(".frozen.json", "")] = json.loads(h.read_text())
    return {"pipeline": PIPELINE_VERSION, "staging_head": _git(staging, "rev-parse", "HEAD"), "staging_src_diff_sha": sha256_bytes(diff.encode())[:16] if diff else "clean", "core_sha": core_sha(),
            "production_head": _git(prod, "rev-parse", "HEAD") if prod.exists() else None, "frozen_models": models}


# ---------------------------------------------------------------------------------------------- decision evidence and the stage cache
def decision_root(event: int) -> Path:
    d = ledger_dir() / "decision" / f"GW{event}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def make_immutable(path: Path) -> None:
    for p in [path, *path.rglob("*")]:
        mode = p.stat().st_mode
        p.chmod(mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


class StageStore:
    """Content-addressed results of expensive stages: ``decision/GW<k>/stages/<stage>-<signature>/``. A stage is recomputed only when its signature (frozen information,
    configuration, code, upstream signatures) changes; a finished result is read-only."""

    def __init__(self, event: int):
        self.root = decision_root(event) / "stages"
        self.root.mkdir(exist_ok=True)

    def path(self, stage: str, sig: str) -> Path:
        return self.root / f"{stage}-{sig}"

    def has(self, stage: str, sig: str) -> bool:
        return (self.path(stage, sig) / "DONE").exists()

    def open(self, stage: str, sig: str) -> Path:
        p = self.path(stage, sig)
        if p.exists() and not (p / "DONE").exists():  # an interrupted attempt: discard it
            for q in sorted(p.rglob("*"), reverse=True):
                q.chmod(0o700)
                q.unlink() if q.is_file() else q.rmdir()
            p.rmdir()
        p.mkdir(exist_ok=True)
        return p

    def seal(self, stage: str, sig: str, meta: dict) -> Path:
        p = self.path(stage, sig)
        jdump({**meta, "stage": stage, "signature": sig, "sealed_at": datetime.now(UTC).isoformat()}, p / "DONE")
        make_immutable(p)
        return p

    def result(self, stage: str, sig: str) -> dict:
        return json.loads((self.path(stage, sig) / "result.json").read_text())


def stamp_now() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
