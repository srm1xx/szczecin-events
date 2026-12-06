"""Build a user's taste embedding from interests + saved events."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.embeddings.encoder import embed_passages, event_text
from app.models import Category, Event, Interaction, User, UserProfile


def refresh_taste_embedding(db: Session, user: User) -> None:
    profile = user.profile
    if profile is None:
        return

    parts: list[str] = []
    if profile.category_slugs:
        cats = db.scalars(select(Category).where(Category.slug.in_(profile.category_slugs))).all()
        parts.extend(f"{c.name_pl}. {c.description}" for c in cats)

    saved_ids = db.scalars(
        select(Interaction.event_id)
        .where(Interaction.user_id == user.id, Interaction.type == "save")
        .order_by(Interaction.created_at.desc())
        .limit(20)
    ).all()
    if saved_ids:
        events = db.scalars(select(Event).where(Event.id.in_(saved_ids))).all()
        parts.extend(event_text(e.title, e.description, e.category_slug) for e in events)

    if not parts:
        profile.taste_embedding = None
        return

    # Blend: average of passage vectors, stored as the user's taste query space.
    vectors = embed_passages(parts)
    dim = len(vectors[0])
    avg = [sum(v[i] for v in vectors) / len(vectors) for i in range(dim)]
    # Re-normalize for cosine search
    norm = sum(x * x for x in avg) ** 0.5 or 1.0
    profile.taste_embedding = [x / norm for x in avg]


def cold_start_vector(db: Session, profile: UserProfile) -> list[float] | None:
    """When there is no taste_embedding yet, build one from selected categories only."""
    if profile.taste_embedding is not None:
        return list(profile.taste_embedding)
    if not profile.category_slugs:
        return None
    cats = db.scalars(select(Category).where(Category.slug.in_(profile.category_slugs))).all()
    if not cats:
        return None
    # Prefer stored prototypes when available.
    if all(c.prototype_embedding is not None for c in cats):
        vectors = [list(c.prototype_embedding) for c in cats]  # type: ignore[arg-type]
    else:
        vectors = embed_passages([f"{c.name_pl}. {c.description}" for c in cats])
    dim = len(vectors[0])
    avg = [sum(v[i] for v in vectors) / len(vectors) for i in range(dim)]
    norm = sum(x * x for x in avg) ** 0.5 or 1.0
    return [x / norm for x in avg]
