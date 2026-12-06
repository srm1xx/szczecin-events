from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.db import get_db
from app.embeddings.recommend import personal_feed, to_summaries
from app.embeddings.taste import refresh_taste_embedding
from app.models import Event, Interaction, User, UserProfile
from app.schemas.event import EventPage, EventSummary
from app.schemas.user import InteractionIn, ProfileUpdate, SavedOut, UserOut

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)) -> User:
    return user


@router.put("/profile", response_model=UserOut)
def update_profile(
    body: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if body.display_name is not None:
        user.display_name = body.display_name.strip() or None
    if body.locale is not None:
        user.locale = body.locale
    if user.profile is None:
        user.profile = UserProfile(category_slugs=[], free_only=False)
        db.add(user.profile)
    profile = user.profile
    if body.category_slugs is not None:
        profile.category_slugs = body.category_slugs
    if "price_max" in body.model_fields_set:
        profile.price_max = body.price_max
    if body.free_only is not None:
        profile.free_only = body.free_only
    profile.updated_at = datetime.now(UTC)
    refresh_taste_embedding(db, user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/feed", response_model=list[EventSummary])
def feed(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(40, ge=1, le=100),
) -> list[EventSummary]:
    return to_summaries(personal_feed(db, user, limit=limit))


@router.get("/saved", response_model=EventPage)
def list_saved(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> EventPage:
    total = (
        db.scalar(
            select(func.count())
            .select_from(Interaction)
            .where(Interaction.user_id == user.id, Interaction.type == "save")
        )
        or 0
    )
    events = db.scalars(
        select(Event)
        .join(Interaction, Interaction.event_id == Event.id)
        .where(Interaction.user_id == user.id, Interaction.type == "save")
        .options(selectinload(Event.venue), selectinload(Event.category))
        .order_by(Interaction.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return EventPage(
        items=[EventSummary.model_validate(e) for e in events],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/saved/ids", response_model=SavedOut)
def saved_ids(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> SavedOut:
    ids = db.scalars(
        select(Interaction.event_id).where(Interaction.user_id == user.id, Interaction.type == "save")
    ).all()
    return SavedOut(event_ids=list(ids))


@router.post("/events/{event_id}/interactions", status_code=status.HTTP_204_NO_CONTENT)
def record_interaction(
    event_id: uuid.UUID,
    body: InteractionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    if db.get(Event, event_id) is None:
        raise HTTPException(status_code=404, detail="Event not found")

    if body.type == "save":
        existing = db.scalar(
            select(Interaction.id).where(
                Interaction.user_id == user.id,
                Interaction.event_id == event_id,
                Interaction.type == "save",
            )
        )
        if existing is None:
            db.add(Interaction(user_id=user.id, event_id=event_id, type="save"))
            refresh_taste_embedding(db, user)
    elif body.type == "hide":
        db.execute(
            delete(Interaction).where(
                Interaction.user_id == user.id,
                Interaction.event_id == event_id,
                Interaction.type == "save",
            )
        )
        db.add(Interaction(user_id=user.id, event_id=event_id, type="hide"))
        refresh_taste_embedding(db, user)
    else:
        db.add(Interaction(user_id=user.id, event_id=event_id, type=body.type))
    db.commit()


@router.delete("/events/{event_id}/save", status_code=status.HTTP_204_NO_CONTENT)
def unsave(
    event_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    db.execute(
        delete(Interaction).where(
            Interaction.user_id == user.id,
            Interaction.event_id == event_id,
            Interaction.type == "save",
        )
    )
    refresh_taste_embedding(db, user)
    db.commit()
