"""allow 'api' extraction method

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-14
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_events_extraction_method", "events", type_="check")
    op.create_check_constraint(
        "ck_events_extraction_method",
        "events",
        "extraction_method IN ('api', 'jsonld', 'parser', 'llm', 'manual')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_events_extraction_method", "events", type_="check")
    op.create_check_constraint(
        "ck_events_extraction_method",
        "events",
        "extraction_method IN ('jsonld', 'parser', 'llm', 'manual')",
    )
