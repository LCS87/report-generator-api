from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from shared.enums import ReportStatus


class ReportGenerateRequest(BaseModel):
    report_type: str = Field(default="sales_csv", examples=["sales_csv"])


class ReportGenerateResponse(BaseModel):
    task_id: UUID
    status: ReportStatus


class ReportListItem(BaseModel):
    task_id: UUID
    report_type: str
    status: ReportStatus
    progress: int = 0
    created_at: datetime
    file_url: str | None = None


class ReportListResponse(BaseModel):
    items: list[ReportListItem]
    total: int
    limit: int
    offset: int


class ReportStatusResponse(BaseModel):
    task_id: UUID
    status: ReportStatus
    progress: int = 0
    file_url: str | None = None
    error_message: str | None = None


class ReportDownloadResponse(BaseModel):
    download_url: str
    expires_in: int
