"""Schema inicial: catálogo de tipos e pedidos de relatório.

Revision ID: 0001
Revises:
Create Date: 2026-12-20

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "report_types",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.UniqueConstraint("slug", name="uq_report_types_slug"),
    )

    status_enum = sa.Enum(
        "pending",
        "queued",
        "processing",
        "completed",
        "failed",
        "canceled",
        name="report_status",
    )
    op.create_table(
        "report_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("report_type_id", sa.Integer(), sa.ForeignKey("report_types.id"), nullable=False),
        sa.Column("status", status_enum, nullable=False, server_default="pending"),
        sa.Column("s3_key", sa.String(length=255), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_report_requests_status", "report_requests", ["status"])


def downgrade() -> None:
    op.drop_index("ix_report_requests_status", table_name="report_requests")
    op.drop_table("report_requests")
    sa.Enum(name="report_status").drop(op.get_bind(), checkfirst=True)
    op.drop_table("report_types")
