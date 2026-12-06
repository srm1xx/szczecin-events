"""RAG-style assistant: natural-language question → filtered candidates → short answer."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.core.config import get_settings
from app.embeddings.encoder import embed_queries
from app.llm.client import chat, llm_enabled
from app.models import Event
from app.schemas.event import EventSummary

router = APIRouter(prefix="/assistant", tags=["assistant"])


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=400)


class AskOut(BaseModel):
    enabled: bool
    answer: str | None = None
    events: list[EventSummary] = []


@router.get("/status")
def status() -> dict:
    return {"enabled": llm_enabled(), "model": get_settings().llm_model if llm_enabled() else None}


@router.post("/ask", response_model=AskOut)
def ask(body: AskIn, db: Session = Depends(get_db)) -> AskOut:
    if not llm_enabled():
        raise HTTPException(status_code=503, detail="LLM is not configured")

    question = body.question.strip()
    events = _candidates(db, question, limit=12)
    if not events:
        return AskOut(
            enabled=True,
            answer="Nie znalazłem pasujących wydarzeń w Szczecinie na najbliższe tygodnie.",
            events=[],
        )

    lines = []
    for index, event in enumerate(events, start=1):
        when = event.starts_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M")
        place = event.venue.name if event.venue else (event.location_raw or "?")
        cat = event.category_slug or "?"
        blurb = (event.description or "").replace("\n", " ")[:220]
        lines.append(f"{index}. {event.title} | {when} | {place} | {cat} | {blurb}")

    system = (
        "Jesteś asystentem lokalnego agregatora wydarzeń w Szczecinie. "
        "Odpowiadasz po polsku, krótko i konkretnie. "
        "Wybierasz tylko z podanej listy kandydatów, podajesz numery pozycji i jedno zdanie uzasadnienia. "
        "Nie wymyślaj wydarzeń spoza listy."
    )
    user = f"Pytanie użytkownika: {question}\n\nKandydaci:\n" + "\n".join(lines)
    answer = chat(system, user) or "Nie udało się wygenerować odpowiedzi. Spójrz na listę wydarzeń poniżej."
    # Keep only events the model likely referred to; fall back to the top candidates.
    chosen = _pick_mentioned(answer, events) or events[:5]
    return AskOut(enabled=True, answer=answer, events=[EventSummary.model_validate(e) for e in chosen])


def _candidates(db: Session, question: str, limit: int) -> list[Event]:
    now = datetime.now(UTC)
    until = now + timedelta(days=45)
    stmt = (
        select(Event)
        .where(
            func.coalesce(Event.ends_at, Event.starts_at) >= now,
            Event.starts_at <= until,
            Event.embedding.is_not(None),
        )
        .options(selectinload(Event.venue), selectinload(Event.category))
    )
    words = re.findall(r"\w+", question.lower())
    free = any(w in {"darmowe", "darmowy", "bezplatne", "bezpłatne", "free"} for w in words)
    if free:
        stmt = stmt.where(Event.is_free.is_(True))

    try:
        vector = embed_queries([question])[0]
        distance = Event.embedding.cosine_distance(vector)
        return list(db.scalars(stmt.order_by(distance, Event.starts_at).limit(limit)))
    except Exception:
        return list(db.scalars(stmt.order_by(Event.starts_at).limit(limit)))


def _pick_mentioned(answer: str, events: list[Event]) -> list[Event]:
    indexes = [int(n) for n in re.findall(r"\b(\d{1,2})\b", answer)]
    picked = []
    seen = set()
    for index in indexes:
        if 1 <= index <= len(events) and index not in seen:
            seen.add(index)
            picked.append(events[index - 1])
    return picked[:6]
