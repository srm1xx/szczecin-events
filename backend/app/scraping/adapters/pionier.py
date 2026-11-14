import re
from collections.abc import Iterator
from datetime import date, datetime, time

from bs4 import BeautifulSoup, Tag

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text

REPERTOIRE_URL = "https://pionier1907.pl/repertuar/"
VENUE_NAME = "Kino Pionier 1907"
VENUE_ADDRESS = "al. Wojska Polskiego 2"
_DAY_ID_RE = re.compile(r"^dzien_(\d{4}-\d{2}-\d{2})$")
_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")


class PionierAdapter:
    """Kino Pionier 1907 – the repertoire page lists every screening for the next weeks, day by day."""

    key = "pionier"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        response = client.get(REPERTOIRE_URL)
        yield FetchedPage(url=str(response.url), body=response.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        soup = BeautifulSoup(page.body, "lxml")
        events = []
        day: date | None = None

        for node in soup.select(".repertuar-list > h2.naglowek, .repertuar-list > div.event_box"):
            if node.name == "h2":
                match = _DAY_ID_RE.match(str(node.get("id", "")))
                day = date.fromisoformat(match[1]) if match else None
                continue
            link = node.select_one("h3 a[href]")
            hour = _TIME_RE.search(_text(node.select_one("h2")) or "")
            if day is None or day < today or link is None or hour is None:
                continue
            starts_at = datetime.combine(day, time(int(hour[1]), int(hour[2])), tzinfo=WARSAW)
            room = _text(node.select_one(".sala"))
            events.append(
                ScrapedEvent(
                    # one film page serves every screening, so the screening time tells them apart
                    url=f"{link['href']}#{starts_at:%Y-%m-%dT%H:%M}",
                    title=_text(link) or "",
                    starts_at=starts_at,
                    description=room,
                    venue_name=VENUE_NAME,
                    venue_address=VENUE_ADDRESS,
                    default_category="film",
                    extraction_method="parser",
                )
            )
        return [event for event in events if event.title]


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None
