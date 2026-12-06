"""Fill in missing image, description and price fields from each event's own page."""

from __future__ import annotations

import logging
import re
from decimal import Decimal
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.scraping.base import ScrapedEvent
from app.scraping.http import PoliteClient, RobotsDisallowedError
from app.scraping.normalize import html_to_text, parse_price

log = logging.getLogger(__name__)

_SKIP_IMAGE_RE = re.compile(
    r"(piktogram|pictogram|/icon|/icons/|logo|sprite|favicon|placeholder|1x1|pixel)",
    re.I,
)
_TEAPP_UPLOAD_RE = re.compile(
    r"https?://api\.[^\s\"'<>]+teapp\.pl/uploads/[^\s\"'<>]+\.(?:jpg|jpeg|png|webp)",
    re.I,
)
_SHORT_DESCRIPTION = 80


def enrich_events(client: PoliteClient, events: list[ScrapedEvent]) -> None:
    """Fill image_url / description / prices from the detail page when the listing was thin."""
    cache: dict[str, dict] = {}
    for event in events:
        needs_image = not event.image_url
        needs_text = not event.description or len(event.description) < _SHORT_DESCRIPTION
        needs_price = event.price_min is None and event.is_free is not True
        if not (needs_image or needs_text or needs_price):
            continue
        page_url = event.url.split("#", 1)[0]
        if not page_url.startswith("http"):
            continue
        if page_url not in cache:
            cache[page_url] = _fetch_details(client, page_url)
        details = cache[page_url]
        if needs_image and details.get("image_url"):
            event.image_url = details["image_url"]
        if needs_text and details.get("description"):
            current = event.description or ""
            if len(details["description"]) > len(current):
                event.description = details["description"]
        if needs_price:
            if details.get("is_free"):
                event.is_free = True
                event.price_min = event.price_min or Decimal(0)
                event.price_max = event.price_max or Decimal(0)
            elif details.get("price_min") is not None:
                event.price_min = details["price_min"]
                event.price_max = details.get("price_max")
                event.is_free = details.get("is_free")


def enrich_images(client: PoliteClient, events: list[ScrapedEvent]) -> None:
    """Backwards-compatible alias used by older call sites."""
    enrich_events(client, events)


def _fetch_details(client: PoliteClient, url: str) -> dict:
    try:
        html = client.get(url).text
    except RobotsDisallowedError:
        log.info("Detail enrich skipped (robots): %s", url)
        return {}
    except Exception:
        log.warning("Detail enrich failed for %s", url, exc_info=True)
        return {}
    return {
        "image_url": pick_image(html, url),
        "description": pick_description(html),
        **_pick_price(html),
    }


def pick_image(html: str, page_url: str) -> str | None:
    """Best-effort poster URL from a detail page (og:image, poster img, teapp CDN)."""
    soup = BeautifulSoup(html, "lxml")

    for selector in (
        'meta[property="og:image"]',
        'meta[name="og:image"]',
        'meta[property="og:image:secure_url"]',
    ):
        tag = soup.select_one(selector)
        content = tag.get("content") if tag else None
        if abs_url := _usable(content, page_url):
            return abs_url

    for selector in (
        "img.plakat[src]",
        "img.poster[src]",
        ".performance__field-img img[src]",
        "article img.wp-post-image[src]",
        "img.attachment-full[src]",
    ):
        tag = soup.select_one(selector)
        src = tag.get("src") if tag else None
        if abs_url := _usable(src, page_url):
            return abs_url

    teapp = _best_teapp_upload(html)
    if teapp:
        return teapp

    for tag in soup.select("img[src]"):
        src = tag.get("src")
        if abs_url := _usable(src, page_url):
            if "/files/events/" in abs_url or "/uploads/" in abs_url:
                return abs_url
    return None


def pick_description(html: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    for selector in (
        "article .entry-content",
        "article .post-content",
        ".event-description",
        ".event__description",
        ".performance__description",
        ".tribe-events-single-event-description",
        ".content .description",
        "article",
        "main",
    ):
        node = soup.select_one(selector)
        if not node:
            continue
        text = html_to_text(str(node))
        if text and len(text) >= _SHORT_DESCRIPTION:
            return text

    for selector in ('meta[property="og:description"]', 'meta[name="description"]'):
        tag = soup.select_one(selector)
        content = (tag.get("content") if tag else None) or ""
        content = content.strip()
        if len(content) >= 40:
            return content
    return None


def _pick_price(html: str) -> dict:
    text = html_to_text(html) or ""
    # Prefer the chunk around ticket words so footer phone numbers do not win.
    window = text
    for match in re.finditer(r"(bilet|cena|wstęp|ticket|price).{0,160}", text, flags=re.I):
        window = match.group(0)
        break
    price_min, price_max, is_free = parse_price(window)
    if price_min is None and is_free is None:
        price_min, price_max, is_free = parse_price(text)
    return {"price_min": price_min, "price_max": price_max, "is_free": is_free}


def _best_teapp_upload(html: str) -> str | None:
    candidates = []
    for match in _TEAPP_UPLOAD_RE.finditer(html.replace("\\/", "/")):
        url = match.group(0).split("&#", 1)[0].rstrip("\\")
        if _SKIP_IMAGE_RE.search(url) or "/styles/" in url:
            continue
        candidates.append(url)
    if not candidates:
        return None
    candidates.sort(key=lambda u: (("jpg" not in u.lower()), len(u)))
    return candidates[0]


def _usable(value: str | None, page_url: str) -> str | None:
    if not value:
        return None
    url = urljoin(page_url, value.strip())
    if not url.startswith("http"):
        return None
    path = urlparse(url).path.lower()
    if _SKIP_IMAGE_RE.search(url) or path.endswith(".svg"):
        return None
    return url
