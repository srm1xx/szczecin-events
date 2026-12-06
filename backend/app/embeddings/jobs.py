"""Batch jobs: fill event embeddings and category prototypes."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.embeddings.encoder import embed_passages, event_text
from app.models import Category, Event

log = logging.getLogger(__name__)

BATCH = 32


def embed_missing_events(limit: int | None = None) -> int:
    """Encode events that still have a null embedding. Returns how many were written."""
    written = 0
    with SessionLocal.begin() as session:
        stmt = select(Event).where(Event.embedding.is_(None)).order_by(Event.starts_at.desc())
        if limit:
            stmt = stmt.limit(limit)
        events = list(session.scalars(stmt))
        for start in range(0, len(events), BATCH):
            chunk = events[start : start + BATCH]
            texts = [
                event_text(e.title, e.description, e.category_slug)
                for e in chunk
            ]
            vectors = embed_passages(texts)
            for event, vector in zip(chunk, vectors, strict=True):
                event.embedding = vector
                written += 1
        log.info("Embedded %d events", written)
    return written


def embed_category_prototypes() -> int:
    """Encode each category description as its prototype vector."""
    with SessionLocal.begin() as session:
        categories = list(session.scalars(select(Category)))
        if not categories:
            return 0
        vectors = embed_passages(
            [f"{c.name_pl} / {c.name_en}. {c.description}" for c in categories]
        )
        for category, vector in zip(categories, vectors, strict=True):
            category.prototype_embedding = vector
        log.info("Embedded %d category prototypes", len(categories))
        return len(categories)


def run_embedding_pass(event_limit: int | None = None) -> dict[str, int]:
    cats = embed_category_prototypes()
    events = embed_missing_events(limit=event_limit)
    return {"categories": cats, "events": events}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run_embedding_pass())
