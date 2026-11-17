"""Роль оператора (ADR-0064) и ссылки на видеозвонки (ADR-0065).

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-17 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "operators",
        sa.Column("role", sa.Text(), server_default="operator", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_operators_role"), "operators", "role IN ('operator', 'owner')"
    )
    op.create_table(
        "call_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_by_operator_id", sa.Uuid(), nullable=False),
        sa.Column("room", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "expires_at > created_at", name=op.f("ck_call_links_expires_after_created")
        ),
        sa.ForeignKeyConstraint(
            ["created_by_operator_id"],
            ["operators.id"],
            name=op.f("fk_call_links_created_by_operator_id_operators"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_call_links")),
        sa.UniqueConstraint("code_hash", name=op.f("uq_call_links_code_hash")),
        sa.UniqueConstraint("room", name=op.f("uq_call_links_room")),
    )
    op.create_index(
        "ix_call_links_created_by_operator_id",
        "call_links",
        ["created_by_operator_id"],
        unique=False,
    )
    op.create_index(
        "ix_call_links_started_at_open",
        "call_links",
        ["started_at"],
        unique=False,
        postgresql_where=sa.text("ended_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_call_links_started_at_open",
        table_name="call_links",
        postgresql_where=sa.text("ended_at IS NULL"),
    )
    op.drop_index("ix_call_links_created_by_operator_id", table_name="call_links")
    op.drop_table("call_links")
    op.drop_constraint(op.f("ck_operators_role"), "operators", type_="check")
    op.drop_column("operators", "role")
