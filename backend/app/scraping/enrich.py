"""Fill in missing event images by peeking at each event's own page once per URL."""

from __future__ import annotations

import logging
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.scraping.base import ScrapedEvent
from app.scraping.http import PoliteClient, RobotsDisallowedError

log = logging.getLogger(__name__)

_SKIP_IMAGE_RE = re.compile(
    r"(piktogram|pictogram|/icon|/icons/|logo|sprite|favicon|placeholder|1x1|pixel)",
    re.I,
)
_TEAPP_UPLOAD_RE = re.compile(
    r"https?://api\.[^\s\"'<>]+teapp\.pl/uploads/[^\s\"'<>]+\.(?:jpg|jpeg|png|webp)",
    re.I,
)


def enrich_images(client: PoliteClient, events: list[ScrapedEvent]) -> None:
    """Set `image_url` from the event page when the listing did not include one."""
    cache: dict[str, str | None] = {}
    for event in events:
        if event.image_url:
            continue
        page_url = event.url.split("#", 1)[0]
        if not page_url.startswith("http"):
            continue
        if page_url not in cache:
            cache[page_url] = _fetch_image(client, page_url)
        event.image_url = cache[page_url]


def _fetch_image(client: PoliteClient, url: str) -> str | None:
    try:
        html = client.get(url).text
    except RobotsDisallowedError:
        log.info("Image enrich skipped (robots): %s", url)
        return None
    except Exception:
        log.warning("Image enrich failed for %s", url, exc_info=True)
        return None
    return pick_image(html, url)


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

    # Filharmonia and similar: first large content image under the event body.
    for tag in soup.select("img[src]"):
        src = tag.get("src")
        if abs_url := _usable(src, page_url):
            if "/files/events/" in abs_url or "/uploads/" in abs_url:
                return abs_url
    return None


def _best_teapp_upload(html: str) -> str | None:
    candidates = []
    for match in _TEAPP_UPLOAD_RE.finditer(html.replace("\\/", "/")):
        url = match.group(0).split("&#", 1)[0].rstrip("\\")
        if _SKIP_IMAGE_RE.search(url) or "/styles/" in url:
            continue
        candidates.append(url)
    if not candidates:
        return None
    # Prefer full-size JPEGs over tiny webp thumbs.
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
