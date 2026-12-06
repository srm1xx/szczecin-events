import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CategoryOut(ORMModel):
    slug: str
    name_pl: str
    name_en: str


class VenueOut(ORMModel):
    id: uuid.UUID
    name: str
    address: str | None
    city: str
    lat: float | None
    lng: float | None


class EventSummary(ORMModel):
    id: uuid.UUID
    title: str
    starts_at: datetime
    ends_at: datetime | None
    venue: VenueOut | None
    location_raw: str | None
    category: CategoryOut | None
    price_min: float | None
    price_max: float | None
    is_free: bool | None
    currency: str
    image_url: str | None


class EventSourceOut(BaseModel):
    source_name: str
    url: str


class DescriptionBlock(BaseModel):
    type: Literal["paragraph", "heading", "list", "note"]
    text: str | None = None
    items: list[str] = []


class EventDetail(EventSummary):
    description: str | None
    description_blocks: list[DescriptionBlock] = []
    description_note: str | None = None
    lang: str | None
    extraction_method: str
    sources: list[EventSourceOut]


class EventPage(BaseModel):
    items: list[EventSummary]
    total: int
    page: int
    page_size: int
