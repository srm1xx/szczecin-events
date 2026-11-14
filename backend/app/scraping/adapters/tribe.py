import html
import json
import logging
from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.http import PoliteClient
from app.scraping.normalize import clean_text, fold, html_to_text, parse_price

log = logging.getLogger(__name__)

PAGE_SIZE = 50


class TribeEventsAdapter:
    """Any WordPress site running The Events Calendar, read through its public REST API."""

    def __init__(
        self,
        key: str,
        site_url: str,
        *,
        skip_categories: tuple[str, ...] = (),
        default_category: str | None = None,
    ) -> None:
        self.key = key
        self.api_url = f"{site_url}/wp-json/tribe/events/v1/events"
        self.skip_categories = {fold(name) for name in skip_categories}
        self.default_category = default_category

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]:
        page = 1
        while True:
            response = client.get(
                self.api_url, params={"start_date": today.isoformat(), "per_page": PAGE_SIZE, "page": page}
            )
            yield FetchedPage(url=str(response.url), body=response.text)
            if page >= int(response.json().get("total_pages") or 1):
                return
            page += 1

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]:
        events = []
        for item in json.loads(page.body).get("events", []):
            categories = [c["name"] for c in item.get("categories", []) if c.get("name")]
            if self.skip_categories & {fold(name) for name in categories}:
                continue
            try:
                events.append(self.to_event(item, categories))
            except (KeyError, ValueError) as exc:
                log.warning("%s: skipping event %s: %s", self.key, item.get("id"), exc)
        return events

    def clean_title(self, title: str) -> tuple[str, bool]:
        """The display title and whether the title itself announces a cancellation."""
        return title.strip(), False

    def to_event(self, item: dict, categories: list[str]) -> ScrapedEvent:
        venue = item.get("venue") if isinstance(item.get("venue"), dict) else {}
        image = item.get("image") if isinstance(item.get("image"), dict) else {}
        price_min, price_max, is_free = parse_price(item.get("cost"))
        values = _decimals(item.get("cost_details", {}).get("values", []))
        if values:
            price_min, price_max = min(values), max(values)
            is_free = price_max == 0
        title, cancelled = self.clean_title(html.unescape(item["title"]))

        if item.get("all_day"):
            starts_at = datetime.fromisoformat(item["start_date"][:10]).replace(tzinfo=WARSAW)
            ends_at = None
        else:
            starts_at = _utc(item["utc_start_date"])
            ends_at = _utc(item["utc_end_date"]) if item.get("utc_end_date") else None

        return ScrapedEvent(
            url=item["url"],
            title=title,
            cancelled=cancelled,
            starts_at=starts_at,
            ends_at=ends_at,
            description=html_to_text(item.get("description")),
            venue_name=clean_text(html.unescape(venue.get("venue", ""))),
            venue_address=clean_text(venue.get("address")),
            price_min=price_min,
            price_max=price_max,
            is_free=is_free,
            image_url=image.get("url"),
            category_hint=", ".join(categories) or None,
            default_category=self.default_category,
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
