import asyncio
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from api.app.core.deps import DbSession
from api.app.core.security import CurrentUser
from api.app.schemas.report import (
    ReportDownloadResponse,
    ReportGenerateRequest,
    ReportGenerateResponse,
    ReportListItem,
    ReportListResponse,
    ReportStatusResponse,
)
from api.app.services.progress import read_progress
from api.app.services.queue import enqueue_report
from api.app.services.storage import generate_presigned_url
from shared.config import get_settings
from shared.enums import ReportStatus
from shared.models import ReportRequest, ReportType

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


def _get_own_report(session: DbSession, task_id: UUID, user_id: UUID) -> ReportRequest:
    """Busca por id E dono: um usuário nunca acessa o relatório de outro."""
    report_request = session.scalar(
        select(ReportRequest).where(
            ReportRequest.id == task_id,
            ReportRequest.user_id == user_id,
        )
    )
    if report_request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Relatório não encontrado"
        )
    return report_request


@router.post(
    "/generate",
    response_model=ReportGenerateResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_report(
    payload: ReportGenerateRequest,
    session: DbSession,
    current_user: CurrentUser,
) -> ReportGenerateResponse:
    report_type = session.scalar(select(ReportType).where(ReportType.slug == payload.report_type))
    if report_type is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tipo de relatório '{payload.report_type}' não encontrado",
        )

    report_request = ReportRequest(
        user_id=current_user.id,
        report_type_id=report_type.id,
        status=ReportStatus.QUEUED,
    )
    session.add(report_request)
    session.commit()
    session.refresh(report_request)

    try:
        # boto3 é síncrono: não bloqueie o event loop.
        await asyncio.to_thread(enqueue_report, str(report_request.id))
    except Exception as exc:
        report_request.status = ReportStatus.FAILED
        report_request.error_message = f"Falha ao enfileirar: {exc}"[:1000]
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Não foi possível enfileirar o relatório",
        ) from exc

    return ReportGenerateResponse(task_id=report_request.id, status=report_request.status)


@router.get("", response_model=ReportListResponse)
async def list_reports(
    session: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ReportListResponse:
    """Histórico do usuário, mais recente primeiro, com paginação."""
    owned = ReportRequest.user_id == current_user.id
    total = session.scalar(select(func.count()).select_from(ReportRequest).where(owned)) or 0
    rows = session.scalars(
        select(ReportRequest)
        .where(owned)
        .order_by(ReportRequest.created_at.desc(), ReportRequest.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return ReportListResponse(
        items=[
            ReportListItem(
                task_id=row.id,
                report_type=row.report_type.slug,
                status=row.status,
                created_at=row.created_at,
                file_url=f"/api/v1/reports/{row.id}/download" if row.s3_key else None,
            )
            for row in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{task_id}/status", response_model=ReportStatusResponse)
async def get_report_status(
    task_id: UUID,
    session: DbSession,
    current_user: CurrentUser,
) -> ReportStatusResponse:
    report_request = _get_own_report(session, task_id, current_user.id)

    progress = await read_progress(str(task_id))
    file_url = f"/api/v1/reports/{task_id}/download" if report_request.s3_key else None

    return ReportStatusResponse(
        task_id=report_request.id,
        status=report_request.status,
        progress=progress.get("progress", 0),
        file_url=file_url,
        error_message=report_request.error_message,
    )


@router.get("/{task_id}/download", response_model=ReportDownloadResponse)
async def download_report(
    task_id: UUID,
    session: DbSession,
    current_user: CurrentUser,
) -> ReportDownloadResponse:
    report_request = _get_own_report(session, task_id, current_user.id)
    if report_request.status != ReportStatus.COMPLETED or not report_request.s3_key:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Relatório ainda não está disponível para download",
        )

    url = await asyncio.to_thread(generate_presigned_url, report_request.s3_key)
    return ReportDownloadResponse(
        download_url=url,
        expires_in=get_settings().presigned_url_ttl_seconds,
    )
