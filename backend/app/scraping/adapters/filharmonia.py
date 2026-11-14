from collections.abc import Iterator
from datetime import date, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from app.scraping.base import FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text, fold

LIST_URL = "https://filharmonia.szczecin.pl/pl/wydarzenia"
VENUE_NAME = "Filharmonia im. Mieczysława Karłowicza"
VENUE_ADDRESS = "ul. Małopolska 48"


class FilharmoniaAdapter:
    """Filharmonia im. M. Karłowicza – calendar list with ISO datetimes in <time datetime>."""

    key = "filharmonia"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        yield FetchedPage(url=LIST_URL, body=client.get(LIST_URL).text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        soup = BeautifulSoup(page.body, "lxml")
        by_url: dict[str, ScrapedEvent] = {}

        for item in soup.select("div.event"):
            if "past_event" in item.get("class", []):
                continue
            time_tag = item.select_one("time[datetime]")
            link = item.select_one(".info a[href]")
            # External events link to a news article instead of an event page and have no <time>.
            if time_tag is None or link is None:
                continue

            starts_at = datetime.fromisoformat(str(time_tag["datetime"]))
            url = urljoin(page.url, str(link["href"]))
            offer = _text(item.select_one(".info .offer"))
            period = _text(item.select_one(".info .period"))

            # Exhibitions are listed once per day under the same URL: merge them into one event.
            # Tours and repeated concerts share a URL too, but each date is a separate visit.
            if "wystaw" not in fold(offer or ""):
                url = f"{url}#{starts_at:%Y-%m-%dT%H:%M}"
            elif existing := by_url.get(url):
                existing.ends_at = max(existing.ends_at or existing.starts_at, starts_at)
                existing.starts_at = min(existing.starts_at, starts_at)
                continue

            by_url[url] = ScrapedEvent(
                url=url,
                title=clean_text(link.get_text(" ")) or "",
                starts_at=starts_at,
                description=" · ".join(filter(None, [offer, period])) or None,
                venue_name=VENUE_NAME,
                venue_address=VENUE_ADDRESS,
                category_hint=offer,
                default_category="koncert",
                extraction_method="parser",
            )

        return [event for event in by_url.values() if event.title]


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None
