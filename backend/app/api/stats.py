"""Data-quality metrics for the thesis results chapter and the Sources page."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Event, EventOccurrence, ScrapeRun, Source, Venue

router = APIRouter(prefix="/stats", tags=["stats"])


class SourceQuality(BaseModel):
    source_id: str
    source_name: str
    parser_key: str
    events: int
    with_description: int
    with_image: int
    with_price: int
    with_coords: int
    last_run_at: datetime | None
    last_run_status: str | None


class StatsOut(BaseModel):
    generated_at: datetime
    events_total: int
    events_upcoming: int
    with_description: int
    with_image: int
    with_price: int
    with_coords: int
    with_embedding: int
    sources: list[SourceQuality]


@router.get("", response_model=StatsOut)
def data_quality(db: Session = Depends(get_db)) -> StatsOut:
    now = datetime.now(UTC)
    totals = db.execute(
        select(
            func.count(Event.id),
            func.count().filter(func.coalesce(Event.ends_at, Event.starts_at) >= now),
            func.count().filter(Event.description.is_not(None)),
            func.count().filter(Event.image_url.is_not(None)),
            func.count().filter((Event.is_free.is_(True)) | (Event.price_min.is_not(None))),
            func.count().filter(Event.venue_id.is_not(None)),
            func.count().filter(Event.embedding.is_not(None)),
        )
    ).one()

    with_coords = db.scalar(
        select(func.count(Event.id))
        .join(Venue, Venue.id == Event.venue_id)
        .where(Venue.lat.is_not(None), Venue.lng.is_not(None))
    ) or 0

    # Per-source distinct events currently linked through occurrences.
    per_source = db.execute(
        select(
            Source.id,
            Source.name,
            Source.parser_key,
            Source.last_run_at,
            func.count(func.distinct(Event.id)),
            func.count(func.distinct(Event.id)).filter(Event.description.is_not(None)),
            func.count(func.distinct(Event.id)).filter(Event.image_url.is_not(None)),
            func.count(func.distinct(Event.id)).filter(
                (Event.is_free.is_(True)) | (Event.price_min.is_not(None))
            ),
            func.count(func.distinct(Event.id)).filter(Venue.lat.is_not(None)),
        )
        .select_from(Source)
        .outerjoin(EventOccurrence, EventOccurrence.source_id == Source.id)
        .outerjoin(Event, Event.id == EventOccurrence.event_id)
        .outerjoin(Venue, Venue.id == Event.venue_id)
        .group_by(Source.id)
        .order_by(Source.name)
    ).all()

    latest = (
        select(ScrapeRun.source_id, func.max(ScrapeRun.started_at).label("started_at"))
        .group_by(ScrapeRun.source_id)
        .subquery()
    )
    last_runs = {
        row.source_id: row.status
        for row in db.execute(
            select(ScrapeRun.source_id, ScrapeRun.status).join(
                latest,
                (ScrapeRun.source_id == latest.c.source_id)
                & (ScrapeRun.started_at == latest.c.started_at),
            )
        ).all()
    }

    sources = [
        SourceQuality(
            source_id=str(source_id),
            source_name=name,
            parser_key=parser_key,
            events=events,
            with_description=with_description,
            with_image=with_image,
            with_price=with_price,
            with_coords=with_source_coords,
            last_run_at=last_run_at,
            last_run_status=last_runs.get(source_id),
        )
        for (
            source_id,
            name,
            parser_key,
            last_run_at,
            events,
            with_description,
            with_image,
            with_price,
            with_source_coords,
        ) in per_source
    ]

    return StatsOut(
        generated_at=now,
        events_total=totals[0] or 0,
        events_upcoming=totals[1] or 0,
        with_description=totals[2] or 0,
        with_image=totals[3] or 0,
        with_price=totals[4] or 0,
        with_coords=with_coords,
        with_embedding=totals[6] or 0,
        sources=sources,
    )
