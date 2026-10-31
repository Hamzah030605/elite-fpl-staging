"""Thin client for the public FPL API with on-disk caching and retries.

Only public endpoints are used. Authenticated endpoints (``/my-team/``) are
deliberately not called: credentials must never be handled by this tool.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from elitefpl import config

log = logging.getLogger(__name__)


class FPLAPIError(RuntimeError):
    """Raised when an FPL endpoint cannot be fetched after retries."""


@dataclass
class FetchResult:
    url: str
    data: Any
    from_cache: bool
    fetched_at: float


class FPLClient:
    def __init__(self, cache_dir: Path | None = None, offline: bool = False):
        self.cache_dir = Path(cache_dir or config.CACHE_DIR)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": config.USER_AGENT})

    # ------------------------------------------------------------------ cache
    def _cache_path(self, url: str) -> Path:
        key = url.replace(config.FPL_BASE_URL, "").strip("/").replace("/", "_") or "root"
        if len(key) > 120:
            key = hashlib.sha1(url.encode()).hexdigest()
        return self.cache_dir / f"{key}.json"

    def _read_cache(self, url: str) -> tuple[Any, float] | None:
        path = self._cache_path(url)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text())
            return payload["data"], payload["fetched_at"]
        except (json.JSONDecodeError, KeyError):
            return None

    def _write_cache(self, url: str, data: Any) -> float:
        now = time.time()
        path = self._cache_path(url)
        # Unique temp name per writer: several processes/threads may refresh the same URL at once.
        tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps({"url": url, "fetched_at": now, "data": data}))
        os.replace(tmp, path)  # atomic on POSIX; last writer wins with identical content
        return now

    # ------------------------------------------------------------------ fetch
    def get(self, path: str, ttl: float = 0, force: bool = False) -> FetchResult:
        url = path if path.startswith("http") else f"{config.FPL_BASE_URL}/{path.strip('/')}/"
        cached = self._read_cache(url)
        if cached is not None and not force:
            data, fetched_at = cached
            if self.offline or (time.time() - fetched_at) < ttl:
                return FetchResult(url, data, True, fetched_at)
        if self.offline:
            raise FPLAPIError(f"offline mode and no cache for {url}")

        last_err: Exception | None = None
        for attempt in range(4):
            try:
                resp = self.session.get(url, timeout=config.HTTP_TIMEOUT)
                if resp.status_code == 404:
                    raise FPLAPIError(f"404 Not Found: {url}")
                if resp.status_code in (429, 503):
                    raise requests.HTTPError(f"{resp.status_code} for {url}")
                resp.raise_for_status()
                data = resp.json()
                fetched_at = self._write_cache(url, data)
                return FetchResult(url, data, False, fetched_at)
            except FPLAPIError:
                raise
            except (requests.RequestException, ValueError) as err:
                last_err = err
                wait = 1.5 * (2**attempt)
                log.warning("fetch failed (%s), retrying in %.1fs: %s", attempt + 1, wait, err)
                time.sleep(wait)
        # Fall back to stale cache rather than failing hard; caller can see from_cache.
        if cached is not None:
            log.warning("using stale cache for %s after errors: %s", url, last_err)
            data, fetched_at = cached
            return FetchResult(url, data, True, fetched_at)
        raise FPLAPIError(f"failed to fetch {url}: {last_err}")

    # ------------------------------------------------------------------ endpoints
    def bootstrap(self, force: bool = False) -> dict:
        return self.get("bootstrap-static", ttl=config.TTL_BOOTSTRAP, force=force).data

    def fixtures(self, force: bool = False) -> list[dict]:
        return self.get("fixtures", ttl=config.TTL_FIXTURES, force=force).data

    def element_summary(self, element_id: int, force: bool = False) -> dict:
        return self.get(f"element-summary/{element_id}", ttl=config.TTL_ELEMENT_SUMMARY, force=force).data

    def entry(self, entry_id: int, force: bool = False) -> dict:
        return self.get(f"entry/{entry_id}", ttl=config.TTL_ENTRY, force=force).data

    def entry_history(self, entry_id: int, force: bool = False) -> dict:
        return self.get(f"entry/{entry_id}/history", ttl=config.TTL_ENTRY, force=force).data

    def entry_transfers(self, entry_id: int, force: bool = False) -> list[dict]:
        return self.get(f"entry/{entry_id}/transfers", ttl=config.TTL_ENTRY, force=force).data

    def entry_picks(self, entry_id: int, event: int, force: bool = False) -> dict:
        # Picks for a finished/locked gameweek never change.
        return self.get(f"entry/{entry_id}/event/{event}/picks", ttl=10 * 365 * 86400, force=force).data

    def event_live(self, event: int, force: bool = False) -> dict:
        return self.get(f"event/{event}/live", ttl=config.TTL_ELEMENT_SUMMARY, force=force).data

    def element_summaries(self, element_ids: list[int], force: bool = False) -> dict[int, dict]:
        out: dict[int, dict] = {}
        errors: dict[int, str] = {}
        with ThreadPoolExecutor(max_workers=config.HTTP_MAX_WORKERS) as pool:
            futures = {pool.submit(self.element_summary, eid, force): eid for eid in element_ids}
            for fut in as_completed(futures):
                eid = futures[fut]
                try:
                    out[eid] = fut.result()
                except FPLAPIError as err:
                    errors[eid] = str(err)
        if errors:
            log.warning("element-summary failures for %d players: %s", len(errors), list(errors)[:10])
        return out
