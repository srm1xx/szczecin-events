import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.db import get_db
from app.models import Event, EventOccurrence, ScrapeRun, Source, User
from app.schemas.source import ScrapeRunOut, SourceOut
from app.scraping.pipeline import run_source

router = APIRouter(tags=["sources"])


@router.get("/sources", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)) -> list[SourceOut]:
    sources = db.scalars(select(Source).order_by(Source.name)).all()
    upcoming = dict(
        db.execute(
            select(EventOccurrence.source_id, func.count(func.distinct(EventOccurrence.event_id)))
            .join(Event, Event.id == EventOccurrence.event_id)
            .where(func.coalesce(Event.ends_at, Event.starts_at) >= datetime.now(UTC))
            .group_by(EventOccurrence.source_id)
        ).all()
    )
    latest_runs = {
        run.source_id: run
        for run in db.scalars(
            select(ScrapeRun)
            .distinct(ScrapeRun.source_id)
            .order_by(ScrapeRun.source_id, ScrapeRun.started_at.desc())
        )
    }
    return [
        SourceOut(
            id=source.id,
            name=source.name,
            base_url=source.base_url,
            parser_key=source.parser_key,
            crawl_delay_ms=source.crawl_delay_ms,
            active=source.active,
            last_run_at=source.last_run_at,
            upcoming_events=upcoming.get(source.id, 0),
            last_run=ScrapeRunOut.model_validate(run) if (run := latest_runs.get(source.id)) else None,
        )
        for source in sources
    ]


@router.post("/sources/{source_id}/run", status_code=status.HTTP_202_ACCEPTED)
def trigger_run(
    source_id: uuid.UUID,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    if db.get(Source, source_id) is None:
        raise HTTPException(status_code=404, detail="Source not found")
    background.add_task(run_source, source_id)
    return {"status": "scheduled"}


@router.get("/scrape-runs", response_model=list[ScrapeRunOut])
def list_runs(
    db: Session = Depends(get_db),
    source_id: uuid.UUID | None = None,
    limit: int = Query(20, ge=1, le=200),
) -> list[ScrapeRun]:
    stmt = select(ScrapeRun).order_by(ScrapeRun.started_at.desc()).limit(limit)
    if source_id:
        stmt = stmt.where(ScrapeRun.source_id == source_id)
    return list(db.scalars(stmt))
