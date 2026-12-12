"""Headline watch for the players in the recommendation, from free public RSS feeds. Information for the owner only: it never changes a forecast, a solve or a selection.

The only structured availability data used by the model is FPL's own status and news field. These feeds carry no press-conference transcripts and little fitness news; an empty list is normal
and is NOT evidence that a player is fit.
"""
from __future__ import annotations

import html
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime

import requests

GENERAL = [("BBC Sport", "https://feeds.bbci.co.uk/sport/football/premier-league/rss.xml"), ("Sky Sports", "https://www.skysports.com/rss/12040")]
CLUB = "https://feeds.bbci.co.uk/sport/football/teams/{slug}/rss.xml"
SLUGS = {"ARS": "arsenal", "AVL": "aston-villa", "BOU": "afc-bournemouth", "BRE": "brentford", "BHA": "brighton-and-hove-albion", "BUR": "burnley", "CHE": "chelsea", "COV": "coventry-city", "CRY": "crystal-palace",
         "EVE": "everton", "FUL": "fulham", "HUL": "hull-city", "IPS": "ipswich-town", "LEE": "leeds-united", "LIV": "liverpool", "MCI": "manchester-city", "MUN": "manchester-united", "NEW": "newcastle-united",
         "NFO": "nottingham-forest", "SUN": "sunderland", "TOT": "tottenham-hotspur"}
FITNESS = re.compile(r"injur|fitness|\bfit\b|doubt|ruled out|team news|suspen|\bban\b|miss(es|ing)?\b|knock|hamstring|illness|\bill\b|\brest(ed)?\b|surgery|setback|press conference|\bsidelined\b|\breturn", re.I)
MAX_AGE = timedelta(days=4)
UA = {"User-Agent": "elite-fpl-readonly"}


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def surname(web_name: str) -> str:
    return _plain(re.sub(r"^(\w\.)+", "", web_name).strip())


def parse(xml: bytes, source: str) -> list[dict]:
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:  # not expected in a news feed, and the parser would expand them
        return []
    out = []
    for it in ET.fromstring(xml).findall(".//item"):
        try:
            when = parsedate_to_datetime(it.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        link = (it.findtext("link") or "").strip()
        out.append({"source": source, "title": html.unescape((it.findtext("title") or "").strip())[:200], "summary": re.sub(r"<[^>]+>", "", html.unescape(it.findtext("description") or ""))[:300],
                    "published": (when if when.tzinfo else when.replace(tzinfo=UTC)).isoformat(), "link": link if link.startswith("https://") else ""})
    return out


def match(items: list[dict], players: list[dict], club_names: dict[str, str], unique: set[str], now: datetime) -> list[dict]:
    """A headline counts when it names a player (and, for a shared surname or a general feed, also the club) and is about fitness or selection."""
    hits, seen = [], set()
    for it in items:
        if now - datetime.fromisoformat(it["published"]) > MAX_AGE:
            continue
        text = _plain(f"{it['title']} {it['summary']}")
        if not FITNESS.search(text):
            continue
        for p in players:
            s = surname(p["name"])
            if len(s) < 3 or not re.search(rf"\b{re.escape(s)}\b", text):
                continue
            club_hit = it.get("club") == p["club"] or _plain(club_names.get(p["club"], p["club"])) in text
            if not (club_hit or (s in unique and len(s) >= 5)):
                continue
            key = (it["title"], p["name"])
            if key not in seen:
                seen.add(key)
                hits.append({"player": p["name"], "title": it["title"], "source": it["source"], "published": it["published"], "link": it["link"]})
    return sorted(hits, key=lambda h: h["published"], reverse=True)[:20]


def watch(players: list[dict], boot: dict, now: datetime | None = None, get=None, timeout: float = 6.0, budget_s: float = 20.0) -> dict:
    """``players``: [{name, club (short)}]. Never raises; reports which feeds could not be read."""
    import time

    now = now or datetime.now(UTC)
    get = get or (lambda url: requests.get(url, timeout=timeout, headers=UA))
    teams = {t["short_name"]: t["name"] for t in boot["teams"]}
    counts: dict[str, int] = {}
    for e in boot["elements"]:
        counts[surname(e["web_name"])] = counts.get(surname(e["web_name"]), 0) + 1
    unique = {s for s, n in counts.items() if n == 1}
    feeds = [(src, url, None) for src, url in GENERAL] + [("BBC Sport", CLUB.format(slug=SLUGS[c]), c) for c in sorted({p["club"] for p in players}) if c in SLUGS]
    items: list[dict] = []
    failed: list[str] = []
    t0 = time.monotonic()
    for src, url, club in feeds:
        if time.monotonic() - t0 > budget_s:
            failed.append(f"{src} {club or ''}: skipped (time)")
            continue
        try:
            r = get(url)
            r.raise_for_status()
            items += [{**i, "club": club} for i in parse(r.content, src)]
        except Exception as err:  # noqa: BLE001 - optional information
            failed.append(f"{src} {club or 'general'}: {type(err).__name__}")
    return {"headlines": match(items, players, teams, unique, now), "feeds_read": len(feeds) - len(failed), "feeds_failed": failed, "checked_at": now.isoformat()}
