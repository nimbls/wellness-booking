"""Вид звонка: индивидуальный или групповой (ADR-0067).

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-26 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "call_links",
        sa.Column("kind", sa.Text(), server_default="individual", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_call_links_kind"), "call_links", "kind IN ('individual', 'group')"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_call_links_kind"), "call_links", type_="check")
    op.drop_column("call_links", "kind")
