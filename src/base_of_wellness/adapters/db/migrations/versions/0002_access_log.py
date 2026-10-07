"""Журнал доступа операторов (ADR-0051).

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-08 02:56:43.758626
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "access_log_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("operator_id", sa.Uuid(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("query", sa.Text(), nullable=True),
        sa.Column("status_code", sa.SmallInteger(), nullable=False),
        sa.Column("ip", sa.Text(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["operator_id"],
            ["operators.id"],
            name=op.f("fk_access_log_entries_operator_id_operators"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_access_log_entries")),
    )
    op.create_index("ix_access_log_entries_at", "access_log_entries", ["at"], unique=False)
    op.create_index(
        "ix_access_log_entries_operator_id_at",
        "access_log_entries",
        ["operator_id", "at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_access_log_entries_operator_id_at", table_name="access_log_entries")
    op.drop_index("ix_access_log_entries_at", table_name="access_log_entries")
    op.drop_table("access_log_entries")
