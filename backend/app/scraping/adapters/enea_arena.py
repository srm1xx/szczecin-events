import html
import json
import re
from collections.abc import Iterator
from datetime import date, datetime, time
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag

from app.scraping.base import (
    WARSAW,
    FetchedPage,
    ScrapedEvent,
    combine_pages,
    month_starts,
    split_pages,
)
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text, html_to_text

SITE_URL = "https://eneaarena.pl"
API_URL = f"{SITE_URL}/wp-json/wp/v2/wydarzenie"
VENUE_NAME = "Enea Arena"
VENUE_ADDRESS = "ul. Władysława Szafera 3/5"
MONTHS_AHEAD = 3
_RANGE_RE = re.compile(
    r"(?:(?P<d1>\d{1,2})(?:\.(?P<m1>\d{1,2}))?(?:\.(?P<y1>\d{4}))?\s*-\s*)?"
    r"(?P<d2>\d{1,2})\.(?P<m2>\d{1,2})\.(?P<y2>\d{4})"
)


class EneaArenaAdapter:
    """Enea Arena – month HTML for dates; WordPress REST fills photos and longer descriptions."""

    key = "enea_arena"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        listing = [
            client.get(f"{SITE_URL}/wydarzenia/{month:%Y-%m}/").text
            for month in month_starts(today, MONTHS_AHEAD)
        ]
        wp: list[str] = []
        page = 1
        while True:
            response = client.get(API_URL, params={"per_page": 50, "page": page, "_embed": "1"})
            wp.append(response.text)
            if page >= int(response.headers.get("X-WP-TotalPages") or 1):
                break
            page += 1
        yield FetchedPage(
            url=f"{SITE_URL}/wydarzenia/",
            body=json.dumps({"listing": listing, "wp": wp}, ensure_ascii=False),
        )

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        try:
            payload = json.loads(page.body)
            listing_bodies: list[str] = payload["listing"]
            wp_bodies: list[str] = payload["wp"]
        except (json.JSONDecodeError, KeyError, TypeError):
            # Tests still pass a plain HTML (or combine_pages) document.
            return _parse_listing(page, today)

        events = _parse_listing(combine_pages(page.url, listing_bodies), today)
        extras = _wp_by_slug(wp_bodies)
        for event in events:
            item = extras.get(_slug(event.url))
            if item is None:
                continue
            title = clean_text(html.unescape(item.get("title", {}).get("rendered", "")))
            if title:
                event.title = title
            if not event.image_url:
                media = (item.get("_embedded") or {}).get("wp:featuredmedia") or []
                if media and media[0].get("source_url"):
                    event.image_url = media[0]["source_url"]
            long_text = html_to_text(item.get("content", {}).get("rendered"))
            if long_text and (not event.description or len(long_text) > len(event.description or "")):
                event.description = long_text
            event.extraction_method = "api"
        return events


def _parse_listing(page: FetchedPage, today: date) -> list[ScrapedEvent]:
    by_url: dict[str, ScrapedEvent] = {}
    cards = [
        card
        for body in split_pages(page)
        for card in BeautifulSoup(body, "lxml").select("article.wydarzenie")
    ]
    for card in cards:
        days = _days(_text(card.select_one(".event-item__date")) or "")
        link = card.select_one(".event-item__content a[href]")
        title = _text(card.select_one(".event-item__content h3"))
        if days is None or link is None or not title:
            continue
        first, last = days
        url = str(link["href"])
        if (last or first) < today or url in by_url:
            continue
        image = card.select_one(".event-item__photo img[src]")
        by_url[url] = ScrapedEvent(
            url=url,
            title=title,
            starts_at=datetime.combine(first, time(0, 0), tzinfo=WARSAW),
            ends_at=datetime.combine(last, time(0, 0), tzinfo=WARSAW) if last else None,
            description=_text(card.select_one(".event-item__content > p")),
            venue_name=VENUE_NAME,
            venue_address=VENUE_ADDRESS,
            image_url=_image(image) if image else None,
            category_hint=_text(card.select_one(".event-item__content__category")),
            extraction_method="parser",
        )
    return list(by_url.values())


def _wp_by_slug(bodies: list[str]) -> dict[str, dict]:
    by_slug: dict[str, dict] = {}
    for body in bodies:
        for item in json.loads(body):
            if item.get("slug"):
                by_slug[item["slug"]] = item
    return by_slug


def _slug(url: str) -> str:
    return urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]


def _days(text: str) -> tuple[date, date | None] | None:
    """'06.11.2026', '28-29.11.2026' or '20.11.2026-28.02.2027' -> (first day, last day or None)."""
    found = _RANGE_RE.search(text)
    if found is None:
        return None
    end = date(int(found["y2"]), int(found["m2"]), int(found["d2"]))
    if found["d1"] is None:
        return end, None
    start = date(int(found["y1"] or found["y2"]), int(found["m1"] or found["m2"]), int(found["d1"]))
    return start, end


def _image(img: Tag) -> str:
    """The widest srcset candidate up to about 1100px; the plain src is a 292px thumbnail."""
    candidates = []
    for entry in str(img.get("srcset", "")).split(","):
        url, _, width = entry.strip().partition(" ")
        if width.endswith("w") and width[:-1].isdigit() and int(width[:-1]) <= 1100:
            candidates.append((int(width[:-1]), url))
    return max(candidates)[1] if candidates else str(img["src"])


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None
