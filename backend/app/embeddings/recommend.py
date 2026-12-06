"""Vector similarity helpers for similar events and the personal feed."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.embeddings.taste import cold_start_vector
from app.models import Event, Interaction, User
from app.schemas.event import EventSummary


def similar_events(db: Session, event_id: uuid.UUID, limit: int = 8) -> list[Event]:
    event = db.get(Event, event_id)
    if event is None or event.embedding is None:
        return []
    now = datetime.now(UTC)
    distance = Event.embedding.cosine_distance(event.embedding)
    stmt = (
        select(Event)
        .where(
            Event.id != event.id,
            Event.embedding.is_not(None),
            func.coalesce(Event.ends_at, Event.starts_at) >= now,
        )
        .options(selectinload(Event.venue), selectinload(Event.category))
        .order_by(distance, Event.starts_at)
        .limit(limit)
    )
    return list(db.scalars(stmt))


def personal_feed(db: Session, user: User, limit: int = 40) -> list[Event]:
    """Rank upcoming events: 0.6 cosine + 0.2 category match + 0.2 date proximity."""
    profile = user.profile
    taste = cold_start_vector(db, profile) if profile else None
    now = datetime.now(UTC)
    preferred = set(profile.category_slugs) if profile else set()

    hidden = select(Interaction.event_id).where(
        Interaction.user_id == user.id, Interaction.type == "hide"
    )
    stmt = (
        select(Event)
        .where(
            func.coalesce(Event.ends_at, Event.starts_at) >= now,
            Event.id.not_in(hidden),
        )
        .options(selectinload(Event.venue), selectinload(Event.category))
    )
    if profile and profile.free_only:
        stmt = stmt.where(Event.is_free.is_(True))
    if profile and profile.price_max is not None:
        stmt = stmt.where(
            (Event.is_free.is_(True)) | (Event.price_min.is_(None)) | (Event.price_min <= profile.price_max)
        )

    if taste is None:
        return list(db.scalars(stmt.order_by(Event.starts_at, Event.id).limit(limit)))

    # Pull a wider candidate pool ordered by vector distance, then re-rank in Python.
    distance = Event.embedding.cosine_distance(taste)
    candidates = list(
        db.scalars(
            stmt.where(Event.embedding.is_not(None))
            .order_by(distance)
            .limit(max(limit * 4, 80))
        )
    )

    def score(event: Event) -> float:
        assert event.embedding is not None and taste is not None
        sim = _cosine(taste, list(event.embedding))
        cat = 1.0 if event.category_slug in preferred else 0.0
        days = max(0.0, (event.starts_at.astimezone(UTC) - now).total_seconds() / 86400.0)
        date = 1.0 - min(days, 30.0) / 30.0
        return 0.6 * sim + 0.2 * cat + 0.2 * date

    candidates.sort(key=lambda e: (-score(e), e.starts_at))
    return candidates[:limit]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return max(0.0, min(1.0, dot / (na * nb)))


def to_summaries(events: list[Event]) -> list[EventSummary]:
    return [EventSummary.model_validate(e) for e in events]
