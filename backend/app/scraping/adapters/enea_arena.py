import re
from collections.abc import Iterator
from datetime import date, datetime, time

from bs4 import BeautifulSoup, Tag

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent, combine_pages, month_starts, split_pages
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text

SITE_URL = "https://eneaarena.pl"
VENUE_NAME = "Enea Arena"
VENUE_ADDRESS = "ul. Władysława Szafera 3/5"
MONTHS_AHEAD = 3
_RANGE_RE = re.compile(
    r"(?:(?P<d1>\d{1,2})(?:\.(?P<m1>\d{1,2}))?(?:\.(?P<y1>\d{4}))?\s*-\s*)?"
    r"(?P<d2>\d{1,2})\.(?P<m2>\d{1,2})\.(?P<y2>\d{4})"
)


class EneaArenaAdapter:
    """Enea Arena – month listings at /wydarzenia/YYYY-MM/; cards give the day but not the hour."""

    key = "enea_arena"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        bodies = [
            client.get(f"{SITE_URL}/wydarzenia/{month:%Y-%m}/").text
            for month in month_starts(today, MONTHS_AHEAD)
        ]
        yield combine_pages(f"{SITE_URL}/wydarzenia/", bodies)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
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
            # a multi-day event (the ice rink) is listed again in every month it runs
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
