"""Autenticação: usuários e dono do relatório.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20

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
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.add_column("report_requests", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_report_requests_user_id", "report_requests", "users", ["user_id"], ["id"]
    )
    op.create_index("ix_report_requests_user_id", "report_requests", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_report_requests_user_id", table_name="report_requests")
    op.drop_constraint("fk_report_requests_user_id", "report_requests", type_="foreignkey")
    op.drop_column("report_requests", "user_id")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
