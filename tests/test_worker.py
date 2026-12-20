import json
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import shared.models  # noqa: F401  (registra as tabelas)
import worker.src.main as worker_main
from shared.db import Base
from shared.enums import ReportStatus
from shared.models import ReportRequest, ReportType


def _message(task_id: UUID) -> str:
    return json.dumps({"report_request_id": str(task_id)})


def _create_request(factory, slug: str = "sales_csv") -> UUID:
    with factory() as session:
        report_type = ReportType(slug=slug, name="Teste")
        session.add(report_type)
        session.flush()
        request = ReportRequest(report_type_id=report_type.id, status=ReportStatus.QUEUED)
        session.add(request)
        session.commit()
        return request.id


@pytest.fixture()
def worker_env(monkeypatch):
    """Banco em memória + S3/Redis/Progresso falsos, sem depender de infraestrutura."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    monkeypatch.setattr(worker_main, "SessionLocal", factory)

    events: list[dict] = []
    monkeypatch.setattr(
        worker_main, "update_progress", lambda task_id, **kwargs: events.append(kwargs)
    )

    uploads: list[dict] = []

    def fake_upload(local_path, s3_key):
        uploads.append({"s3_key": s3_key, "size": local_path.stat().st_size})

    monkeypatch.setattr(worker_main, "upload_file", fake_upload)

    yield factory, events, uploads
    engine.dispose()


def test_process_message_completes(worker_env):
    factory, events, uploads = worker_env
    task_id = _create_request(factory)

    assert worker_main.process_message(_message(task_id)) is True

    with factory() as session:
        request = session.get(ReportRequest, task_id)
        assert request.status == ReportStatus.COMPLETED
        assert request.s3_key == f"reports/{task_id}.csv"
        assert request.file_size and request.file_size > 0
        assert request.error_message is None

    assert uploads[0]["s3_key"] == f"reports/{task_id}.csv"
    assert events[-1] == {
        "status": "completed",
        "progress": 100,
        "file_url": f"/api/v1/reports/{task_id}/download",
    }
    # progresso intermediário reportado durante a geração
    assert any(event["progress"] not in (0, 100) for event in events)


def test_duplicate_message_is_ignored(worker_env):
    factory, events, _ = worker_env
    task_id = _create_request(factory)

    assert worker_main.process_message(_message(task_id)) is True
    events.clear()

    # SQS entrega ao menos uma vez: a segunda entrega não deve reprocessar.
    assert worker_main.process_message(_message(task_id)) is True
    assert events == []


def test_failures_retry_then_mark_failed(worker_env, monkeypatch):
    factory, _, _ = worker_env

    def boom(local_path, s3_key):
        raise RuntimeError("S3 indisponível")

    monkeypatch.setattr(worker_main, "upload_file", boom)
    task_id = _create_request(factory)

    for attempt in (1, 2):
        assert worker_main.process_message(_message(task_id)) is False
        with factory() as session:
            request = session.get(ReportRequest, task_id)
            assert request.status == ReportStatus.QUEUED
            assert request.retry_count == attempt
            assert "S3 indisponível" in request.error_message

    # Terceira falha: desiste e permite remover a mensagem (DLQ cobre o resto).
    assert worker_main.process_message(_message(task_id)) is True
    with factory() as session:
        request = session.get(ReportRequest, task_id)
        assert request.status == ReportStatus.FAILED
        assert request.retry_count == worker_main.MAX_RETRIES


def test_unknown_request_is_discarded(worker_env):
    _, events, _ = worker_env
    assert worker_main.process_message(_message(uuid4())) is True
    assert events == []
