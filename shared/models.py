import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.db import Base
from shared.enums import ReportStatus

report_status_enum = Enum(
    ReportStatus,
    name="report_status",
    values_callable=lambda enum: [item.value for item in enum],
)


class ReportType(Base):
    """Catálogo de relatórios disponíveis."""

    __tablename__ = "report_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text, default=None)


class ReportRequest(Base):
    """Pedido de geração de relatório e seu estado atual."""

    __tablename__ = "report_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    report_type_id: Mapped[int] = mapped_column(ForeignKey("report_types.id"))
    status: Mapped[ReportStatus] = mapped_column(
        report_status_enum,
        default=ReportStatus.PENDING,
        server_default=ReportStatus.PENDING.value,
        index=True,
    )
    s3_key: Mapped[str | None] = mapped_column(String(255), default=None)
    file_size: Mapped[int | None] = mapped_column(default=None)
    error_message: Mapped[str | None] = mapped_column(Text, default=None)
    retry_count: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    report_type: Mapped[ReportType] = relationship(lazy="joined")
