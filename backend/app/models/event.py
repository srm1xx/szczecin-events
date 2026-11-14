import uuid
from datetime import datetime
from decimal import Decimal

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import EMBEDDING_DIM
from app.models.base import Base, Timestamps, UUIDPk
from app.models.source import Source
from app.models.taxonomy import Category, Venue

# f_unaccent is an IMMUTABLE wrapper over unaccent() created in the initial migration;
# generated columns cannot call the STABLE unaccent() directly.
SEARCH_TSV_EXPR = "to_tsvector('simple', f_unaccent(coalesce(title, '') || ' ' || coalesce(description, '')))"


class Event(UUIDPk, Timestamps, Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "extraction_method IN ('api', 'jsonld', 'parser', 'llm', 'manual')", name="extraction_method"
        ),
        CheckConstraint("price_min IS NULL OR price_min >= 0", name="price_min_non_negative"),
        Index("ix_events_search_tsv", "search_tsv", postgresql_using="gin"),
        Index(
            "ix_events_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    venue_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("venues.id", ondelete="SET NULL"), index=True
    )
    location_raw: Mapped[str | None] = mapped_column(String(500))
    category_slug: Mapped[str | None] = mapped_column(
        String(50), ForeignKey("categories.slug", ondelete="SET NULL"), index=True
    )
    price_min: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    price_max: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    is_free: Mapped[bool | None] = mapped_column(Boolean)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="PLN")
    image_url: Mapped[str | None] = mapped_column(String(1000))
    lang: Mapped[str | None] = mapped_column(String(5))
    extraction_method: Mapped[str] = mapped_column(String(20), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float)
    dedup_key: Mapped[str | None] = mapped_column(String(200), index=True)
    search_tsv: Mapped[str | None] = mapped_column(TSVECTOR, Computed(SEARCH_TSV_EXPR, persisted=True))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))

    venue: Mapped[Venue | None] = relationship()
    category: Mapped[Category | None] = relationship()
    occurrences: Mapped[list["EventOccurrence"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )


class EventOccurrence(UUIDPk, Base):
    __tablename__ = "event_occurrences"
    __table_args__ = (UniqueConstraint("source_id", "source_url", name="uq_event_occurrences_source_url"),)

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), nullable=False
    )
    raw_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("raw_documents.id", ondelete="SET NULL")
    )
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    event: Mapped[Event] = relationship(back_populates="occurrences")
    source: Mapped[Source] = relationship()
