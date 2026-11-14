import re
from collections.abc import Iterator
from datetime import date, datetime, time
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent, month_starts
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text

SITE_URL = "https://opera.szczecin.pl"
VENUE_NAME = "Opera na Zamku"
VENUE_ADDRESS = "ul. Korsarzy 34"
MONTHS_AHEAD = 4
_MONTH_YEAR_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{4})")
_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")


class OperaAdapter:
    """Opera na Zamku – Drupal repertoire, one page per month at /repertuar/YYYYMM."""

    key = "opera"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        for month in month_starts(today, MONTHS_AHEAD):
            response = client.get(f"{SITE_URL}/repertuar/{month:%Y%m}")
            if not str(response.url).rstrip("/").endswith(f"{month:%Y%m}"):
                break
            yield FetchedPage(url=str(response.url), body=response.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        soup = BeautifulSoup(page.body, "lxml")
        events = []
        for item in soup.select("article.event--teaser[about]"):
            month_year = _MONTH_YEAR_RE.search(_text(item.select_one(".event__teaser-small__date")) or "")
            day = _text(item.select_one(".event__teaser-small__day"))
            title = _text(item.select_one(".performance--teaser-small h2"))
            if not (month_year and day and day.isdigit() and title):
                continue
            when = date(int(month_year[2]), int(month_year[1]), int(day))
            if when < today:
                continue
            hour = _TIME_RE.search(_text(item.select_one(".event__teaser-small__time")) or "")
            image = item.select_one(".performance__field-img img[src]")
            category = _text(item.select_one(".performance__category"))
            show = item.select_one("a[href]")
            node = str(item["about"]).rstrip("/").rsplit("/", 1)[-1]
            events.append(
                ScrapedEvent(
                    # one show page serves every date, so the performance's node id tells the dates apart
                    url=f"{urljoin(SITE_URL, str(show['href'])) if show else SITE_URL}#{node}",
                    title=title,
                    starts_at=datetime.combine(
                        when, time(int(hour[1]), int(hour[2])) if hour else time(0, 0), tzinfo=WARSAW
                    ),
                    venue_name=VENUE_NAME,
                    venue_address=VENUE_ADDRESS,
                    image_url=urljoin(SITE_URL, str(image["src"])) if image else None,
                    category_hint=category,
                    default_category="teatr",
                    extraction_method="parser",
                )
            )
        return events


def _text(tag: Tag | None) -> str | None:
    return clean_text(tag.get_text(" ")) if tag else None
