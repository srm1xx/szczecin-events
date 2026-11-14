import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import ScrapeRun, Source
from app.schemas.source import ScrapeRunOut, SourceOut
from app.scraping.pipeline import run_source

router = APIRouter(tags=["sources"])


@router.get("/sources", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)) -> list[Source]:
    return list(db.scalars(select(Source).order_by(Source.name)))


@router.post("/sources/{source_id}/run", status_code=status.HTTP_202_ACCEPTED)
def trigger_run(source_id: uuid.UUID, background: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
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
