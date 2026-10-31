"""Minimal stand-ins for the upstream repo-local helpers used by solver.py."""

import random
import string

from elitefpl.data.fpl_client import FPLClient


def get_random_id(n):
    return "".join(random.choice(string.ascii_letters + string.digits) for _ in range(n))


def cached_request(url):
    return FPLClient().get(url, ttl=1800).data


def read_data(options, source=None):  # pragma: no cover - elite-fpl passes projections directly
    raise NotImplementedError("elite-fpl builds solver input in elitefpl.optimise.solver_adapter")
