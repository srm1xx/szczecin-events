import uuid
from datetime import datetime

from app.schemas.event import ORMModel


class ScrapeRunOut(ORMModel):
    id: uuid.UUID
    source_id: uuid.UUID
    status: str
    started_at: datetime
    finished_at: datetime | None
    pages_fetched: int
    new_events: int
    error: str | None


class SourceOut(ORMModel):
    id: uuid.UUID
    name: str
    base_url: str
    parser_key: str
    crawl_delay_ms: int
    active: bool
    last_run_at: datetime | None
    upcoming_events: int
    last_run: ScrapeRunOut | None
