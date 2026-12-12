"""Fail-closed protection of the live ledger and the shadow work area against test processes.

On 2026-12-11 the unit-test suite was run in a shell that had ELITEFPL_LEDGER_DIR exported; the ledger tests then wrote synthetic archives into the live ledger and overwrote ``health.json``. Environment-level
isolation (the autouse fixture in tests/conftest.py) is not enough on its own, because it depends on how the process was started. This module makes the *code that resolves the location* refuse, so that no
test process can write to the live state however its environment was inherited.

A location is refused when the process is a test process (``PYTEST_CURRENT_TEST`` or ``ELITEFPL_UNDER_TEST`` set, or ``pytest`` imported: a production process never imports pytest) and the location
  * is, or lies inside, a live location (``~/elite-fpl-ledger``, ``~/elite-fpl-shadow-work``, or any directory carrying a ``.LIVE_LEDGER`` / ``.LIVE_STATE`` marker file at its root or in a parent), or
  * is not inside the system temporary directory or the repository's own ``data`` directory (an unknown location is refused: fail closed).
Outside test processes nothing changes: the scheduled jobs write to the live ledger as before.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

LIVE_MARKERS = (".LIVE_LEDGER", ".LIVE_STATE")
LIVE_NAMES = ("elite-fpl-ledger", "elite-fpl-shadow-work", "elite-fpl-engine")
_REPO_DATA = Path(__file__).resolve().parents[2] / "data"


class LiveStateProtected(RuntimeError):
    """A test process tried to resolve (and therefore write to) the live ledger or shadow work area."""


def under_test() -> bool:
    return "PYTEST_CURRENT_TEST" in os.environ or "ELITEFPL_UNDER_TEST" in os.environ or "pytest" in sys.modules


def is_live(path: Path) -> bool:
    """True for the canonical live locations and for anything marked as live (the marker is checked on the path and on each parent, existing or not)."""
    p = path.expanduser().resolve()
    home = Path.home().resolve()
    for name in LIVE_NAMES:
        live = home / name
        if p == live or live in p.parents:
            return True
    for q in [p, *p.parents]:
        if q.is_dir() and any((q / m).exists() for m in LIVE_MARKERS):
            return True
    return False


def _allowed_under_test(p: Path) -> bool:
    roots = {Path(tempfile.gettempdir()).resolve(), Path("/private/tmp"), Path("/tmp"), Path("/private/var/folders"), _REPO_DATA.resolve()}
    return any(p == r or r in p.parents for r in roots)


def check_state_dir(path: Path, what: str = "state directory") -> Path:
    """Return ``path`` unchanged, or raise LiveStateProtected if a test process is about to use a live or unknown location. Call it BEFORE creating anything."""
    if not under_test():
        return path
    p = path.expanduser().resolve()
    if is_live(p):
        raise LiveStateProtected(f"refusing to use the live {what} {p} from a test process (fail-closed isolation; see elitefpl/safety.py)")
    if not _allowed_under_test(p):
        raise LiveStateProtected(f"refusing to use {what} {p} from a test process: it is outside the temporary directory and the repository data directory (fail-closed isolation)")
    return path
