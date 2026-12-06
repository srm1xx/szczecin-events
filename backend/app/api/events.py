import re
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.embeddings.recommend import similar_events, to_summaries
from app.models import Event, EventOccurrence, Venue
from app.schemas.event import (
    DescriptionBlock,
    EventDetail,
    EventPage,
    EventSourceOut,
    EventSummary,
    VenueOut,
)
from app.scraping.base import WARSAW
from app.text.structure import structure_description

router = APIRouter(prefix="/events", tags=["events"])


@dataclass(slots=True)
class EventFilters:
    category: list[str]
    venue_id: uuid.UUID | None
    free: bool | None
    price_max: float | None
    q: str | None
    with_image: bool


def event_filters(
    category: list[str] = Query(default_factory=list, description="Category slugs, repeatable"),
    venue_id: uuid.UUID | None = None,
    free: bool | None = Query(None, description="Only free events"),
    price_max: float | None = Query(None, ge=0),
    q: str | None = Query(None, min_length=2, max_length=200, description="Full-text search"),
    with_image: bool = Query(False, description="Only events whose source gives a picture"),
) -> EventFilters:
    return EventFilters(
        category=category, venue_id=venue_id, free=free, price_max=price_max, q=q, with_image=with_image
    )


class DayCount(BaseModel):
    date: date
    count: int


class VenuePin(BaseModel):
    venue: VenueOut
    count: int


@router.get("", response_model=EventPage)
def list_events(
    db: Session = Depends(get_db),
    filters: EventFilters = Depends(event_filters),
    date_from: datetime | None = Query(None, alias="from", description="Default: now"),
    date_to: datetime | None = Query(None, alias="to"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> EventPage:
    stmt = _apply_filters(select(Event), filters, date_from or datetime.now(UTC), date_to)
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


@router.get("/days", response_model=list[DayCount])
def day_counts(
    db: Session = Depends(get_db),
    filters: EventFilters = Depends(event_filters),
    days: int = Query(14, ge=1, le=60),
) -> list[DayCount]:
    """Events per local day from today on, counted with the same overlap rule as the list's day filter."""
    today = datetime.now(WARSAW).date()
    window_start = datetime.combine(today, time.min, WARSAW)
    window_end = window_start + timedelta(days=days) - timedelta(microseconds=1)
    rows = db.execute(
        _apply_filters(select(Event.starts_at, Event.ends_at), filters, window_start, window_end)
    )

    counts = [0] * days
    for starts_at, ends_at in rows:
        first = (starts_at.astimezone(WARSAW).date() - today).days
        last = ((ends_at or starts_at).astimezone(WARSAW).date() - today).days
        for offset in range(max(first, 0), min(last, days - 1) + 1):
            counts[offset] += 1
    return [DayCount(date=today + timedelta(days=i), count=count) for i, count in enumerate(counts)]


@router.get("/venues", response_model=list[VenuePin])
def venue_pins(
    db: Session = Depends(get_db),
    filters: EventFilters = Depends(event_filters),
    date_from: datetime | None = Query(None, alias="from", description="Default: now"),
    date_to: datetime | None = Query(None, alias="to"),
) -> list[VenuePin]:
    """Venues with coordinates and how many of the filtered events each one holds, for the map."""
    matching = _apply_filters(
        select(Event.venue_id), filters, date_from or datetime.now(UTC), date_to
    ).subquery()
    rows = db.execute(
        select(Venue, func.count())
        .join(matching, matching.c.venue_id == Venue.id)
        .where(Venue.lat.is_not(None), Venue.lng.is_not(None))
        .group_by(Venue.id)
        .order_by(func.count().desc(), Venue.name)
    ).all()
    return [VenuePin(venue=VenueOut.model_validate(venue), count=count) for venue, count in rows]


@router.get("/{event_id}", response_model=EventDetail)
def get_event(event_id: uuid.UUID, db: Session = Depends(get_db)) -> EventDetail:
    event = _load_event(db, event_id)
    summary = EventSummary.model_validate(event).model_dump()
    structured = structure_description(event.description, event.title)
    return EventDetail(
        **summary,
        description=event.description,
        description_blocks=[
            DescriptionBlock(type=b.type, text=b.text, items=b.items) for b in structured.blocks
        ],
        description_note=structured.note,
        lang=event.lang,
        extraction_method=event.extraction_method,
        sources=[EventSourceOut(source_name=o.source.name, url=o.source_url) for o in event.occurrences],
    )


@router.get("/{event_id}/similar", response_model=list[EventSummary])
def get_similar(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
    limit: int = Query(8, ge=1, le=20),
) -> list[EventSummary]:
    if db.get(Event, event_id) is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return to_summaries(similar_events(db, event_id, limit=limit))


@router.get("/{event_id}/calendar.ics")
def event_calendar(event_id: uuid.UUID, db: Session = Depends(get_db)) -> Response:
    event = _load_event(db, event_id)
    location = ", ".join(filter(None, [event.venue.name, event.venue.address])) if event.venue else None
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Szczecin Events//PL",
        "BEGIN:VEVENT",
        f"UID:{event.id}@szczecin-events",
        f"DTSTAMP:{_ics_time(datetime.now(UTC))}",
        f"DTSTART:{_ics_time(event.starts_at)}",
    ]
    if event.ends_at:
        lines.append(f"DTEND:{_ics_time(event.ends_at)}")
    lines.append(f"SUMMARY:{_ics_text(event.title)}")
    if location:
        lines.append(f"LOCATION:{_ics_text(location)}")
    if event.occurrences:
        lines.append(f"URL:{event.occurrences[0].source_url}")
    if event.description:
        lines.append(f"DESCRIPTION:{_ics_text(event.description)}")
    lines += ["END:VEVENT", "END:VCALENDAR"]

    body = "\r\n".join(_ics_fold(line) for line in lines) + "\r\n"
    return Response(
        content=body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="event-{event.id}.ics"'},
    )


def _load_event(db: Session, event_id: uuid.UUID) -> Event:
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
    return event


def _apply_filters(
    stmt: Select, filters: EventFilters, date_from: datetime, date_to: datetime | None
) -> Select:
    stmt = stmt.where(func.coalesce(Event.ends_at, Event.starts_at) >= date_from)
    if date_to:
        stmt = stmt.where(Event.starts_at <= date_to)
    if filters.category:
        stmt = stmt.where(Event.category_slug.in_(filters.category))
    if filters.venue_id:
        stmt = stmt.where(Event.venue_id == filters.venue_id)
    if filters.free:
        stmt = stmt.where(Event.is_free.is_(True))
    if filters.price_max is not None:
        stmt = stmt.where(or_(Event.is_free.is_(True), Event.price_min <= filters.price_max))
    if filters.with_image:
        stmt = stmt.where(Event.image_url.is_not(None))
    if filters.q:
        stmt = _apply_search(stmt, filters.q)
    return stmt


def _apply_search(stmt: Select, q: str) -> Select:
    """Full-text OR semantic match. A query like 'muzyka dla dzieci' finds family concerts even
    when those words do not appear verbatim, as long as events have embeddings."""
    words = re.findall(r"\w+", q)
    clauses = []
    if words:
        query = func.to_tsquery("simple", func.f_unaccent(" & ".join(f"{w}:*" for w in words)))
        clauses.append(Event.search_tsv.op("@@")(query))
    try:
        from app.embeddings.encoder import embed_queries

        vector = embed_queries([q])[0]
        # Cosine distance below 0.45 ≈ similarity above 0.55 for MiniLM on short Polish queries.
        clauses.append(Event.embedding.cosine_distance(vector) < 0.45)
    except Exception:
        pass
    if not clauses:
        return stmt
    return stmt.where(or_(*clauses))


def _ics_time(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _ics_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics_fold(line: str) -> str:
    """RFC 5545 §3.1: lines longer than 75 octets continue on the next line after a space."""
    parts, current = [], ""
    for char in line:
        if len((current + char).encode()) > 75:
            parts.append(current)
            current = " "
        current += char
    parts.append(current)
    return "\r\n".join(parts)
