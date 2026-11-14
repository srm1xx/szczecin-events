import re
from collections.abc import Iterator
from datetime import date, datetime, time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text, parse_price

CALENDAR_URL = "https://teatrkana.pl/pl/kalendarium"
VENUE_NAME = "Teatr Kana"
_HOUR_RE = re.compile(r"(\d{1,2}):(\d{2})")
_BG_IMAGE_RE = re.compile(r"url\(['\"]?([^'\")]+)")


class TeatrKanaAdapter:
    """Teatr Kana – month view of the calendar (Livewire/Tailwind cards)."""

    key = "teatr_kana"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        this_month = today.replace(day=1)
        next_month = date(this_month.year + this_month.month // 12, this_month.month % 12 + 1, 1)
        for month in (this_month, next_month):
            response = client.get(CALENDAR_URL, params={"view": "month", "date": f"{month:%Y-%m}"})
            yield FetchedPage(url=str(response.url), body=response.text)

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        soup = BeautifulSoup(page.body, "lxml")
        by_url: dict[str, ScrapedEvent] = {}

        for card in soup.select('a[href*="/kalendarium/"]'):
            time_tag = card.select_one("time[datetime]")
            title_tag = card.select_one("h4")
            if time_tag is None or title_tag is None:
                continue
            day = date.fromisoformat(str(time_tag["datetime"])[:10])
            if day < today:
                continue

            meta = [clean_text(s.get_text(" ")) or "" for s in time_tag.find_next_siblings("span")]
            hour_match = next((m for s in meta if (m := _HOUR_RE.fullmatch(s))), None)
            starts_at = datetime.combine(
                day,
                time(int(hour_match[1]), int(hour_match[2])) if hour_match else time(0, 0),
                tzinfo=WARSAW,
            )
            info = next((s for s in meta if s and not _HOUR_RE.fullmatch(s)), None)
            venue_name, price_text = _split_info(info)
            price_min, price_max, is_free = parse_price(price_text)

            image_div = card.select_one("div[role=img]")
            image_match = _BG_IMAGE_RE.search(str(image_div.get("style", ""))) if image_div else None
            description = card.select_one("p")
            url = urljoin(page.url, str(card["href"]))

            by_url[url] = ScrapedEvent(
                url=url,
                title=clean_text(title_tag.get_text(" ")) or "",
                starts_at=starts_at,
                description=clean_text(description.get_text(" ")) if description else None,
                venue_name=venue_name or VENUE_NAME,
                price_min=price_min,
                price_max=price_max,
                is_free=is_free,
                image_url=image_match[1] if image_match else None,
                default_category="teatr",
                extraction_method="parser",
            )

        return [event for event in by_url.values() if event.title]


def _split_info(info: str | None) -> tuple[str | None, str | None]:
    """'Teatr Kana - wstęp wolny' -> ('Teatr Kana', 'wstęp wolny')."""
    if not info:
        return None, None
    venue, separator, rest = info.partition(" - ")
    if separator:
        return clean_text(venue), clean_text(rest)
    if parse_price(info) != (None, None, None):
        return None, info
    return info, None
