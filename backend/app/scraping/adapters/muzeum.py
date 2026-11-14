import re
from collections.abc import Iterator
from datetime import date, datetime, time
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text

LIST_URL = "https://muzeum.szczecin.pl/wystawy/czasowe.html"
_DATE_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_TIME_RE = re.compile(r"(\d{1,2})[:.](\d{2})")
_BG_IMAGE_RE = re.compile(r"url\(['\"]?([^'\")]+)")


class MuzeumAdapter:
    """Muzeum Narodowe w Szczecinie – temporary exhibitions across its branches (Joomla article list)."""

    key = "muzeum"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        response = client.get(LIST_URL)
        yield FetchedPage(url=str(response.url), body=response.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        soup = BeautifulSoup(page.body, "lxml")
        events = []
        for item in soup.select(".item-content"):
            link = item.select_one("a.title-link[href]")
            starts_at = _when(item.select_one(".date-start"))
            if link is None or starts_at is None:
                continue
            ends_at = _when(item.select_one(".date-end"))
            # an exhibition without an end date is only announced by its opening
            if (ends_at or starts_at).date() < today:
                continue
            image = item.select_one(".item-image-list[style]")
            image_match = _BG_IMAGE_RE.search(str(image["style"])) if image else None
            events.append(
                ScrapedEvent(
                    url=urljoin(page.url, str(link["href"])),
                    title=_text(link) or "",
                    starts_at=starts_at,
                    ends_at=ends_at,
                    description=_text(item.select_one(".item-intro-text")),
                    venue_name=_text(item.select_one('[itemprop="location"] [itemprop="name"]')),
                    venue_address=_text(item.select_one('[itemprop="location"] [itemprop="address"]')),
                    image_url=urljoin(page.url, image_match[1]) if image_match else None,
                    default_category="wystawa",
                    extraction_method="parser",
                )
            )
        return [event for event in events if event.title]


def _when(block: Tag | None) -> datetime | None:
    """'27/10/2026' plus an optional '17:00' in the spans of a date-start / date-end block."""
    if block is None:
        return None
    day = next((m for s in block.select(".data-dokladna") if (m := _DATE_RE.search(s.get_text()))), None)
    if day is None:
        return None
    hour = next((m for s in block.select(".godzina") if (m := _TIME_RE.search(s.get_text()))), None)
    return datetime.combine(
        date(int(day[3]), int(day[2]), int(day[1])),
        time(int(hour[1]), int(hour[2])) if hour else time(0, 0),
        tzinfo=WARSAW,
    )


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None
