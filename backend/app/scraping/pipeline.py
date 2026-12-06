import hashlib
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models import Event, EventOccurrence, RawDocument, ScrapeRun, Source, Venue
from app.scraping.adapters import ADAPTERS
from app.scraping.base import WARSAW, FetchedPage, ScrapedEvent
from app.scraping.enrich import enrich_events
from app.scraping.http import PoliteClient
from app.scraping.normalize import dedup_key, guess_category, split_cancelled

log = logging.getLogger(__name__)


def run_all() -> list[uuid.UUID]:
    with SessionLocal() as session:
        source_ids = session.scalars(select(Source.id).where(Source.active.is_(True))).all()
    return [run_source(source_id) for source_id in source_ids]


def run_source(source_id: uuid.UUID) -> uuid.UUID:
    settings = get_settings()
    with SessionLocal() as session:
        source = session.get_one(Source, source_id)
        adapter = ADAPTERS[source.parser_key]
        run = ScrapeRun(source_id=source.id, status="running", pages_fetched=0, new_events=0)
        session.add(run)
        session.commit()
        log.info("Scraping %s (%s)", source.name, source.parser_key)

        today = datetime.now(WARSAW).date()
        try:
            with PoliteClient(settings.scraper_user_agent, source.crawl_delay_ms / 1000) as client:
                for page in adapter.fetch_pages(client, today):
                    raw = _store_raw(session, source, page)
                    scraped = adapter.parse(page, today)
                    enrich_events(client, scraped)
                    for event in scraped:
                        if _upsert_event(session, source, raw, event):
                            run.new_events += 1
                    raw.extract_status = "done"
                    run.pages_fetched += 1
                    session.commit()
            run.status = "success"
        except Exception as exc:
            session.rollback()
            log.exception("Scraping %s failed", source.name)
            run.status = "failed"
            run.error = f"{type(exc).__name__}: {exc}"[:2000]

        run.finished_at = datetime.now(UTC)
        source.last_run_at = run.finished_at
        session.commit()
        log.info(
            "%s: %s, pages=%d, new events=%d", source.name, run.status, run.pages_fetched, run.new_events
        )
        return run.id


def _store_raw(session: Session, source: Source, page: FetchedPage) -> RawDocument:
    content_hash = hashlib.sha256(page.body.encode()).hexdigest()
    raw = session.scalar(select(RawDocument).where(RawDocument.url == page.url))
    if raw is None:
        raw = RawDocument(source_id=source.id, url=page.url, content_hash=content_hash)
        session.add(raw)
    raw.html = page.body
    raw.content_hash = content_hash
    raw.fetched_at = datetime.now(UTC)
    raw.extract_status = "pending"
    raw.extract_error = None
    session.flush()
    return raw


def _upsert_event(session: Session, source: Source, raw: RawDocument, scraped: ScrapedEvent) -> bool:
    """Create or update the event behind `scraped`. Returns True when a new event was created."""
    occurrence = session.scalar(
        select(EventOccurrence).where(
            EventOccurrence.source_id == source.id, EventOccurrence.source_url == scraped.url
        )
    )
    scraped.title, cancelled_in_title = split_cancelled(scraped.title)
    if scraped.cancelled or cancelled_in_title:
        if occurrence is not None:
            _remove_occurrence(session, occurrence)
        return False

    venue = _get_or_create_venue(session, scraped.venue_name, scraped.venue_address)
    key = dedup_key(scraped.title, scraped.starts_at)
    fields = {
        "title": scraped.title[:500],
        "description": scraped.description,
        "starts_at": scraped.starts_at,
        "ends_at": scraped.ends_at,
        "venue_id": venue.id if venue else None,
        "location_raw": scraped.venue_name,
        # Adapters that already know the site taxonomy (city calendar, cinema, …) win over
        # keyword guessing, which otherwise mislabels e.g. a New Year's run as "dzieci".
        "category_slug": scraped.default_category
        or guess_category(scraped.title, scraped.description, scraped.category_hint)
        or "inne",
        "price_min": scraped.price_min,
        "price_max": scraped.price_max,
        "is_free": scraped.is_free,
        "image_url": scraped.image_url,
        "lang": scraped.lang,
        "extraction_method": scraped.extraction_method,
        "dedup_key": key,
    }

    if occurrence is not None:
        event = occurrence.event
        for name, value in fields.items():
            if name == "image_url" and not value:
                continue
            if name == "description" and not _better_text(value, event.description):
                continue
            if name in {"price_min", "price_max", "is_free"} and value is None:
                continue
            setattr(event, name, value)
        occurrence.raw_document_id = raw.id
        return False

    event = session.scalar(select(Event).where(Event.dedup_key == key))
    created = event is None
    if event is None:
        event = Event(**fields)
        session.add(event)
        session.flush()
    else:
        if scraped.image_url and not event.image_url:
            event.image_url = scraped.image_url
        if _better_text(scraped.description, event.description):
            event.description = scraped.description
        if scraped.price_min is not None and event.price_min is None:
            event.price_min = scraped.price_min
            event.price_max = scraped.price_max
            event.is_free = scraped.is_free
    session.add(
        EventOccurrence(
            event_id=event.id, source_id=source.id, raw_document_id=raw.id, source_url=scraped.url
        )
    )
    session.flush()
    return created


def _remove_occurrence(session: Session, occurrence: EventOccurrence) -> None:
    """Drop a cancelled listing; the event itself goes too unless another source still lists it."""
    event = occurrence.event
    session.delete(occurrence)
    session.flush()
    if not session.scalar(select(EventOccurrence.id).where(EventOccurrence.event_id == event.id).limit(1)):
        session.delete(event)
    session.flush()


def _better_text(new: str | None, old: str | None) -> bool:
    if not new:
        return False
    if not old:
        return True
    return len(new) > len(old) + 40


def _get_or_create_venue(session: Session, name: str | None, address: str | None) -> Venue | None:
    if not name:
        return None
    venue = session.scalar(select(Venue).where(func.lower(Venue.name) == name.lower()))
    if venue is None:
        venue = Venue(name=name[:200], address=address, city=get_settings().city)
        session.add(venue)
        session.flush()
    elif address and not venue.address:
        venue.address = address
    return venue
