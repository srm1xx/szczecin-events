"""City calendar at wydarzenia.szczecin.eu (SSR pages on wiadomosci.szczecin.eu).

The JSON API under api-wiadomosci.szczecin.eu disallows crawlers in robots.txt, so we
read category listing pages and each event page through the public HTML instead.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from datetime import date, datetime
from urllib.parse import urljoin

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import html_to_text, parse_price

log = logging.getLogger(__name__)

SITE = "https://wiadomosci.szczecin.eu"
BASE = f"{SITE}/wydarzenia"
CATEGORIES = (
    "koncerty",
    "spektakle",
    "wystawy",
    "sport",
    "inne",
    "wydarzenia-plenerowe",
    "dla-dzieci",
    "spotkania",
    "targi",
    "film",
)

CATEGORY_MAP = {
    "koncerty": "koncert",
    "spektakle": "teatr",
    "wystawy": "wystawa",
    "sport": "sport",
    "wydarzenia-plenerowe": "festiwal",
    "dla-dzieci": "dzieci",
    "spotkania": "spotkanie",
    "targi": "festiwal",
    "film": "film",
    "inne": "inne",
}

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)


class WiadomosciAdapter:
    key = "wiadomosci"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        seen: set[str] = set()
        for slug in CATEGORIES:
            listing = client.get(f"{BASE}/kategoria/{slug}")
            yield FetchedPage(url=str(listing.url), body=listing.text)
            for item in _listing_events(listing.text):
                path = item.get("url") or ""
                if not path or path in seen:
                    continue
                seen.add(path)
                detail_url = urljoin(f"{BASE}/", path.lstrip("/"))
                if "/wydarzenie/" not in detail_url:
                    detail_url = urljoin(f"{BASE}/", path.lstrip("/"))
                # Listing paths look like /wydarzenie/sport/slug; site serves them under /wydarzenia/.
                if detail_url.startswith(f"{SITE}/wydarzenie/"):
                    detail_url = detail_url.replace(f"{SITE}/wydarzenie/", f"{BASE}/wydarzenie/", 1)
                try:
                    detail = client.get(detail_url)
                except Exception:
                    log.warning("wiadomosci: detail fetch failed for %s", detail_url, exc_info=True)
                    continue
                yield FetchedPage(url=str(detail.url), body=detail.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        data = _next_data(page.body)
        if not data:
            return []
        props = data.get("props", {}).get("pageProps", {})
        if event := props.get("event"):
            scraped = _from_detail(event, page.url)
            return [scraped] if scraped and scraped.starts_at.date() >= today else []

        # Listing pages are only used to discover URLs; details carry the full payload.
        return []


def _next_data(html: str) -> dict | None:
    match = _NEXT_DATA_RE.search(html)
    if not match:
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return None


def _listing_events(html: str) -> list[dict]:
    data = _next_data(html)
    if not data:
        return []
    props = data.get("props", {}).get("pageProps", {})
    events = props.get("events") or props.get("initialEvents") or []
    return [e for e in events if isinstance(e, dict)]


def _from_detail(item: dict, page_url: str) -> ScrapedEvent | None:
    title = (item.get("title") or "").strip()
    start_raw = item.get("event_start")
    if not title or not start_raw:
        return None
    try:
        starts_at = _parse_local(start_raw)
        ends_at = _parse_local(item["event_end"]) if item.get("event_end") else None
    except ValueError:
        log.warning("wiadomosci: bad dates on %s", page_url)
        return None

    category = item.get("category") or {}
    cat_slug = category.get("slug") if isinstance(category, dict) else None
    body = html_to_text(item.get("body")) or (item.get("teaser") or None)
    price_min, price_max, is_free = parse_price(body)
    address = item.get("address") if isinstance(item.get("address"), dict) else {}
    # address may be {"data": {"lat": ..., "lng": ...}} without a street string.
    _ = address

    path = item.get("url") or ""
    url = page_url
    if path:
        candidate = urljoin(f"{BASE}/", path.lstrip("/"))
        if candidate.startswith(f"{SITE}/wydarzenie/"):
            candidate = candidate.replace(f"{SITE}/wydarzenie/", f"{BASE}/wydarzenie/", 1)
        url = candidate

    return ScrapedEvent(
        url=url,
        title=title,
        starts_at=starts_at,
        ends_at=ends_at,
        description=body,
        venue_name=(item.get("place") or None),
        image_url=item.get("cover") or None,
        category_hint=category.get("name") if isinstance(category, dict) else None,
        default_category=CATEGORY_MAP.get(cat_slug or "", "inne"),
        price_min=price_min,
        price_max=price_max,
        is_free=is_free,
        extraction_method="parser",
    )


def _parse_local(value: str) -> datetime:
    # "2026-11-20 12:00:00" – naive local Warsaw time from the city calendar.
    return datetime.fromisoformat(value.replace(" ", "T", 1)).replace(tzinfo=WARSAW)
