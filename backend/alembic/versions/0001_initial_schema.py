"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-11-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.core.config import EMBEDDING_DIM
from app.models.event import SEARCH_TSV_EXPR

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _uuid_pk() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION f_unaccent(text) RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
        AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$
        """
    )

    op.create_table(
        "categories",
        sa.Column("slug", sa.String(50), primary_key=True),
        sa.Column("name_pl", sa.String(100), nullable=False),
        sa.Column("name_en", sa.String(100), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("prototype_embedding", Vector(EMBEDDING_DIM)),
        sa.PrimaryKeyConstraint("slug", name="pk_categories"),
    )

    op.create_table(
        "venues",
        _uuid_pk(),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("address", sa.String(300)),
        sa.Column("city", sa.String(100), nullable=False),
        sa.Column("lat", sa.Float),
        sa.Column("lng", sa.Float),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_venues"),
        sa.UniqueConstraint("name", name="uq_venues_name"),
    )

    op.create_table(
        "sources",
        _uuid_pk(),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("base_url", sa.String(500), nullable=False),
        sa.Column("parser_key", sa.String(100), nullable=False),
        sa.Column("crawl_delay_ms", sa.Integer, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True)),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_sources"),
        sa.UniqueConstraint("base_url", name="uq_sources_base_url"),
    )

    op.create_table(
        "scrape_runs",
        _uuid_pk(),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("pages_fetched", sa.Integer, nullable=False),
        sa.Column("new_events", sa.Integer, nullable=False),
        sa.Column("error", sa.Text),
        sa.PrimaryKeyConstraint("id", name="pk_scrape_runs"),
        sa.ForeignKeyConstraint(
            ["source_id"], ["sources.id"], name="fk_scrape_runs_source_id_sources", ondelete="CASCADE"
        ),
        sa.CheckConstraint("status IN ('running', 'success', 'failed')", name="ck_scrape_runs_status"),
    )
    op.create_index("ix_scrape_runs_source_id", "scrape_runs", ["source_id"])

    op.create_table(
        "raw_documents",
        _uuid_pk(),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("url", sa.String(1000), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("html", sa.Text),
        sa.Column("text", sa.Text),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("extract_status", sa.String(20), nullable=False),
        sa.Column("extract_error", sa.Text),
        sa.PrimaryKeyConstraint("id", name="pk_raw_documents"),
        sa.UniqueConstraint("url", name="uq_raw_documents_url"),
        sa.ForeignKeyConstraint(
            ["source_id"], ["sources.id"], name="fk_raw_documents_source_id_sources", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "extract_status IN ('pending', 'done', 'failed', 'skipped')",
            name="ck_raw_documents_extract_status",
        ),
    )
    op.create_index("ix_raw_documents_source_id", "raw_documents", ["source_id"])

    op.create_table(
        "events",
        _uuid_pk(),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True)),
        sa.Column("venue_id", postgresql.UUID(as_uuid=True)),
        sa.Column("location_raw", sa.String(500)),
        sa.Column("category_slug", sa.String(50)),
        sa.Column("price_min", sa.Numeric(10, 2)),
        sa.Column("price_max", sa.Numeric(10, 2)),
        sa.Column("is_free", sa.Boolean),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("image_url", sa.String(1000)),
        sa.Column("lang", sa.String(5)),
        sa.Column("extraction_method", sa.String(20), nullable=False),
        sa.Column("confidence", sa.Float),
        sa.Column("dedup_key", sa.String(200)),
        sa.Column("search_tsv", postgresql.TSVECTOR, sa.Computed(SEARCH_TSV_EXPR, persisted=True)),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_events"),
        sa.ForeignKeyConstraint(
            ["venue_id"], ["venues.id"], name="fk_events_venue_id_venues", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["category_slug"],
            ["categories.slug"],
            name="fk_events_category_slug_categories",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "extraction_method IN ('jsonld', 'parser', 'llm', 'manual')",
            name="ck_events_extraction_method",
        ),
        sa.CheckConstraint("price_min IS NULL OR price_min >= 0", name="ck_events_price_min_non_negative"),
    )
    op.create_index("ix_events_starts_at", "events", ["starts_at"])
    op.create_index("ix_events_venue_id", "events", ["venue_id"])
    op.create_index("ix_events_category_slug", "events", ["category_slug"])
    op.create_index("ix_events_dedup_key", "events", ["dedup_key"])
    op.create_index("ix_events_search_tsv", "events", ["search_tsv"], postgresql_using="gin")
    op.create_index(
        "ix_events_embedding_hnsw",
        "events",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )

    op.create_table(
        "event_occurrences",
        _uuid_pk(),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("raw_document_id", postgresql.UUID(as_uuid=True)),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_event_occurrences"),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.id"], name="fk_event_occurrences_event_id_events", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["source_id"], ["sources.id"], name="fk_event_occurrences_source_id_sources", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["raw_document_id"],
            ["raw_documents.id"],
            name="fk_event_occurrences_raw_document_id_raw_documents",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("source_id", "source_url", name="uq_event_occurrences_source_url"),
    )
    op.create_index("ix_event_occurrences_event_id", "event_occurrences", ["event_id"])

    op.create_table(
        "users",
        _uuid_pk(),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(100)),
        sa.Column("locale", sa.String(2), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("locale IN ('pl', 'en')", name="ck_users_locale"),
        sa.CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
    )

    op.create_table(
        "user_profiles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_slugs", postgresql.ARRAY(sa.Text), server_default="{}", nullable=False),
        sa.Column("price_max", sa.Numeric(10, 2)),
        sa.Column("free_only", sa.Boolean, nullable=False),
        sa.Column("taste_embedding", Vector(EMBEDDING_DIM)),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("user_id", name="pk_user_profiles"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_user_profiles_user_id_users", ondelete="CASCADE"
        ),
    )

    op.create_table(
        "interactions",
        _uuid_pk(),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("type", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_interactions"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_interactions_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.id"], name="fk_interactions_event_id_events", ondelete="CASCADE"
        ),
        sa.CheckConstraint("type IN ('view', 'click', 'save', 'hide')", name="ck_interactions_type"),
    )
    op.create_index("ix_interactions_event_id", "interactions", ["event_id"])
    op.create_index("ix_interactions_user_created", "interactions", ["user_id", "created_at"])


def downgrade() -> None:
    for table in (
        "interactions",
        "user_profiles",
        "users",
        "event_occurrences",
        "events",
        "raw_documents",
        "scrape_runs",
        "sources",
        "venues",
        "categories",
    ):
        op.drop_table(table)
    op.execute("DROP FUNCTION IF EXISTS f_unaccent(text)")
