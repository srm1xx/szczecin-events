import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.models import Event, EventOccurrence
from app.schemas.event import EventDetail, EventPage, EventSourceOut, EventSummary

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=EventPage)
def list_events(
    db: Session = Depends(get_db),
    date_from: datetime | None = Query(None, alias="from", description="Default: now"),
    date_to: datetime | None = Query(None, alias="to"),
    category: list[str] = Query(default_factory=list, description="Category slugs, repeatable"),
    venue_id: uuid.UUID | None = None,
    free: bool | None = Query(None, description="Only free events"),
    price_max: float | None = Query(None, ge=0),
    q: str | None = Query(None, min_length=2, max_length=200, description="Full-text search"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> EventPage:
    stmt = select(Event).where(
        func.coalesce(Event.ends_at, Event.starts_at) >= (date_from or datetime.now(UTC))
    )
    if date_to:
        stmt = stmt.where(Event.starts_at <= date_to)
    if category:
        stmt = stmt.where(Event.category_slug.in_(category))
    if venue_id:
        stmt = stmt.where(Event.venue_id == venue_id)
    if free:
        stmt = stmt.where(Event.is_free.is_(True))
    if price_max is not None:
        stmt = stmt.where(or_(Event.is_free.is_(True), Event.price_min <= price_max))
    if q:
        stmt = _apply_search(stmt, q)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    events = db.scalars(
        stmt.options(selectinload(Event.venue), selectinload(Event.category))
        .order_by(Event.starts_at, Event.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return EventPage(
        items=[EventSummary.model_validate(e) for e in events], total=total, page=page, page_size=page_size
    )


@router.get("/{event_id}", response_model=EventDetail)
def get_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> EventDetail:
    event = db.scalar(
        select(Event)
        .where(Event.id == event_id)
        .options(
            selectinload(Event.venue),
            selectinload(Event.category),
            selectinload(Event.occurrences).selectinload(EventOccurrence.source),
        )
    )
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    summary = EventSummary.model_validate(event).model_dump()
    return EventDetail(
        **summary,
        description=event.description,
        lang=event.lang,
        extraction_method=event.extraction_method,
        sources=[EventSourceOut(source_name=o.source.name, url=o.source_url) for o in event.occurrences],
    )


def _apply_search(stmt: Select, q: str) -> Select:
    """Prefix match on every word, so 'koncert' also finds 'koncerty' and 'koncertu'."""
    words = re.findall(r"\w+", q)
    if not words:
        return stmt
    query = func.to_tsquery("simple", func.f_unaccent(" & ".join(f"{w}:*" for w in words)))
    return stmt.where(Event.search_tsv.op("@@")(query))
