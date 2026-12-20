from enum import StrEnum


class ReportStatus(StrEnum):
    """Máquina de estados de um pedido de relatório."""

    PENDING = "pending"
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"
