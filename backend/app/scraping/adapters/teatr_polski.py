import re
from collections.abc import Iterator
from datetime import date, datetime, time
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent, month_starts
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text

REPERTOIRE_URL = "https://teatrpolski.eu/repertuar"
VENUE_NAME = "Teatr Polski"
VENUE_ADDRESS = "ul. Swarożyca 5"
MONTHS_AHEAD = 3
_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")


class TeatrPolskiAdapter:
    """Teatr Polski w Szczecinie – repertoire table per month (?m=MM, the year is implied)."""

    key = "teatr_polski"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        response = client.get(REPERTOIRE_URL, params={"l": 0})
        yield FetchedPage(url=str(response.url), body=response.text)
        for month in month_starts(today, MONTHS_AHEAD)[1:]:
            response = client.get(REPERTOIRE_URL, params={"l": 0, "m": f"{month:%m}"})
            # a month that is not published yet redirects to the current one
            if _requested_month(str(response.url)) != month.month:
                break
            yield FetchedPage(url=str(response.url), body=response.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        month = _requested_month(page.url) or today.month
        year = today.year + (1 if month < today.month else 0)
        soup = BeautifulSoup(page.body, "lxml")
        events = []
        day: int | None = None

        for row in soup.select("#showlisttable tr.trline"):
            day_cell = row.select_one("td.datecol h2")
            if day_cell is not None:
                day = int(day_cell.get_text(strip=True))
            link = row.select_one("a.moreinfo[href]")
            hour = _TIME_RE.search(_text(row.select_one("td.timecol")) or "")
            if day is None or link is None:
                continue
            when = date(year, month, day)
            if when < today:
                continue
            starts_at = datetime.combine(
                when, time(int(hour[1]), int(hour[2])) if hour else time(0, 0), tzinfo=WARSAW
            )
            stage = _text(row.select_one("td.sceancol"))
            notes = [_text(p) for p in row.select("td.infocol p")]
            events.append(
                ScrapedEvent(
                    # one show page serves every date, so the performance time tells the dates apart
                    url=f"{urljoin(page.url, str(link['href']))}#{starts_at:%Y-%m-%dT%H:%M}",
                    title=_text(link) or "",
                    starts_at=starts_at,
                    description=" · ".join(filter(None, [f"Scena {stage}" if stage else None, *notes]))
                    or None,
                    venue_name=VENUE_NAME,
                    venue_address=VENUE_ADDRESS,
                    default_category="teatr",
                    extraction_method="parser",
                )
            )
        return [event for event in events if event.title]


def _requested_month(url: str) -> int | None:
    month = parse_qs(urlparse(url).query).get("m")
    return int(month[0]) if month and month[0].isdigit() else None


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None
