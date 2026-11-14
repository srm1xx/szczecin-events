import html
import json
import logging
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from app.scraping.base import FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text, html_to_text, parse_price

log = logging.getLogger(__name__)

API_URL = "https://13muz.eu/wp-json/tribe/events/v1/events"
PAGE_SIZE = 50
# Titles are prefixed with the dates, e.g. "14 i 28.11. / „Głupi Jaś” – spektakl familijny",
# and cancellations are announced in that prefix: "14.11. – odwołane / Śladami bogiń".
_PREFIX_RE = re.compile(r"^(?P<prefix>[\d\s.,i–-]+(?:odwołane|odwołany|odwołana)?[\s–-]*)/\s*", re.I)


class Muz13Adapter:
    """Dom Kultury „13 Muz” – public REST API of The Events Calendar (WordPress)."""

    key = "muz13"

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        page = 1
        while True:
            response = client.get(
                API_URL, params={"start_date": today.isoformat(), "per_page": PAGE_SIZE, "page": page}
            )
            yield FetchedPage(url=str(response.url), body=response.text)
            if page >= int(response.json().get("total_pages") or 1):
                return
            page += 1

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        events = []
        for item in json.loads(page.body).get("events", []):
            try:
                events.append(self._to_event(item))
            except (KeyError, ValueError) as exc:
                log.warning("13muz: skipping event %s: %s", item.get("id"), exc)
        return events

    def _to_event(self, item: dict) -> ScrapedEvent:
        venue = item.get("venue") if isinstance(item.get("venue"), dict) else {}
        image = item.get("image") if isinstance(item.get("image"), dict) else {}
        price_min, price_max, is_free = parse_price(item.get("cost"))
        values = _decimals(item.get("cost_details", {}).get("values", []))
        if values:
            price_min, price_max = min(values), max(values)
            is_free = price_max == 0
        categories = [c["name"] for c in item.get("categories", []) if c.get("name")]
        raw_title = html.unescape(item["title"])
        prefix = _PREFIX_RE.match(raw_title)

        return ScrapedEvent(
            url=item["url"],
            title=raw_title[prefix.end() :].strip() if prefix else raw_title.strip(),
            cancelled=bool(prefix and "odwoł" in prefix["prefix"].lower()),
            starts_at=_utc(item["utc_start_date"]),
            ends_at=_utc(item["utc_end_date"]) if item.get("utc_end_date") else None,
            description=html_to_text(item.get("description")),
            venue_name=clean_text(html.unescape(venue.get("venue", ""))),
            venue_address=clean_text(venue.get("address")),
            price_min=price_min,
            price_max=price_max,
            is_free=is_free,
            image_url=image.get("url"),
            category_hint=", ".join(categories) or None,
            extraction_method="api",
        )


def _utc(value: str) -> datetime:
    return datetime.fromisoformat(value).replace(tzinfo=UTC)


def _decimals(values: list) -> list[Decimal]:
    result = []
    for value in values:
        try:
            result.append(Decimal(str(value).replace(",", ".")))
        except InvalidOperation:
            continue
    return result
