from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol
from zoneinfo import ZoneInfo

from app.scraping.http import PoliteClient

WARSAW = ZoneInfo("Europe/Warsaw")


@dataclass(slots=True)
class FetchedPage:
    url: str
    body: str


@dataclass(slots=True)
class ScrapedEvent:
    url: str
    title: str
    starts_at: datetime
    extraction_method: str
    ends_at: datetime | None = None
    description: str | None = None
    venue_name: str | None = None
    venue_address: str | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    is_free: bool | None = None
    image_url: str | None = None
    category_hint: str | None = None
    default_category: str | None = None
    lang: str = "pl"
    cancelled: bool = False

    def __post_init__(self) -> None:
        if self.starts_at.tzinfo is None:
            raise ValueError(f"starts_at must be timezone-aware: {self.url}")


class SourceAdapter(Protocol):
    key: str

    def fetch_pages(self, client: PoliteClient, today: date) -> Iterator[FetchedPage]: ...

    def parse(self, page: FetchedPage, today: date) -> list[ScrapedEvent]: ...
