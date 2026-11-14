import re
from collections.abc import Iterator
from datetime import date, datetime, time

from bs4 import BeautifulSoup, Tag

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent, combine_pages, month_starts, split_pages
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text, month_number

CALENDAR_URL = "https://zamek.szczecin.pl/kalendarium-wydarzen/"
VENUE_NAME = "Zamek Książąt Pomorskich"
VENUE_ADDRESS = "ul. Korsarzy 34"
MONTHS_AHEAD = 2
_DAY_CLASS_RE = re.compile(r"^date-\d+(\d{4})$")
_DAY_TITLE_RE = re.compile(r"(\d{1,2})\s+(\w+)")
_TIME_RE = re.compile(r"^(\d{1,2})[:.](\d{2})$")


class ZamekAdapter:
    """Zamek Książąt Pomorskich – month calendar listing every entry under each day it runs."""

    key = "zamek"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        bodies = [
            client.get(CALENDAR_URL, params={"id": month.isoformat()}).text
            for month in month_starts(today, MONTHS_AHEAD)
        ]
        yield combine_pages(CALENDAR_URL, bodies)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        by_url: dict[str, ScrapedEvent] = {}
        day_blocks = [
            block
            for body in split_pages(page)
            for block in BeautifulSoup(body, "lxml").find_all("div", class_=_DAY_CLASS_RE)
        ]
        for day_block in day_blocks:
            day = _day(day_block)
            if day is None or day < today:
                continue
            for entry in day_block.select("a.events[href]"):
                title = _text(entry.select_one(".desc h5"))
                if not title or title.lower().startswith("odwołan"):
                    continue
                labels = [_text(p) or "" for p in entry.select(".event-time p")]
                hour = next((m for label in labels if (m := _TIME_RE.match(label))), None)
                kind = next((label for label in labels if label and not _TIME_RE.match(label)), None)
                href = str(entry["href"])

                if hour:
                    starts_at = datetime.combine(day, time(int(hour[1]), int(hour[2])), tzinfo=WARSAW)
                    url = f"{href}#{starts_at:%Y-%m-%dT%H:%M}"
                else:
                    # untimed entries (exhibitions, film runs) repeat every day: keep one with the full span
                    starts_at = datetime.combine(day, time(0, 0), tzinfo=WARSAW)
                    url = href
                    if existing := by_url.get(url):
                        existing.ends_at = max(existing.ends_at or existing.starts_at, starts_at)
                        continue

                by_url[url] = ScrapedEvent(
                    url=url,
                    title=title,
                    starts_at=starts_at,
                    description=_text(entry.select_one(".desc p")),
                    venue_name=VENUE_NAME,
                    venue_address=VENUE_ADDRESS,
                    category_hint=kind,
                    extraction_method="parser",
                )
        return list(by_url.values())


def _day(block: Tag) -> date | None:
    """'8 listopada, niedziela' in a block classed date-8112026 (day, month and year run together)."""
    year = next((m[1] for c in block.get("class", []) if (m := _DAY_CLASS_RE.match(c))), None)
    heading = _DAY_TITLE_RE.search(_text(block.select_one(".title-date")) or "")
    month = month_number(heading[2]) if heading else None
    if year is None or heading is None or month is None:
        return None
    return date(int(year), month, int(heading[1]))


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None
