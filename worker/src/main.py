import json
import logging
import signal
import tempfile
from pathlib import Path
from uuid import UUID

from shared.aws import get_queue_url, sqs_client
from shared.config import get_settings
from shared.db import SessionLocal, engine
from shared.enums import ReportStatus
from shared.logging import configure_logging
from shared.models import ReportRequest
from shared.tracing import configure_tracing
from worker.src.progress_tracker import update_progress
from worker.src.report_generator import EXTENSIONS, generate_report, write_sales_csv
from worker.src.s3_handler import S3MultipartWriter, upload_file

configure_logging()
configure_tracing("report-generator-worker", engine=engine)
logger = logging.getLogger("worker")

MAX_RETRIES = 3
VISIBILITY_TIMEOUT = 300

_running = True


def _handle_signal(signum, frame) -> None:  # noqa: ARG001
    global _running
    logger.info("Sinal %s recebido; finalizando após a mensagem atual", signum)
    _running = False


def process_message(body: str) -> bool:
    """Processa uma mensagem. Retorna True se ela pode ser removida da fila."""
    payload = json.loads(body)
    task_id = payload["report_request_id"]

    with SessionLocal() as session:
        report_request = session.get(ReportRequest, UUID(task_id))
        if report_request is None:
            logger.warning("Pedido %s não existe mais; descartando mensagem", task_id)
            return True

        # Idempotência: SQS entrega ao menos uma vez.
        if report_request.status == ReportStatus.COMPLETED:
            logger.info("Pedido %s já concluído; ignorando duplicata", task_id)
            return True

        report_request.status = ReportStatus.PROCESSING
        session.commit()

        try:
            update_progress(task_id, status=ReportStatus.PROCESSING.value, progress=0)

            report_type = report_request.report_type.slug
            extension = EXTENSIONS.get(report_type, ".dat")
            s3_key = f"reports/{task_id}{extension}"
            rows = get_settings().report_rows

            def report_progress(progress: int) -> None:
                update_progress(
                    task_id, status=ReportStatus.PROCESSING.value, progress=progress
                )

            if extension == ".csv":
                # CSV em streaming direto para o S3: sem arquivo temporário em disco.
                with S3MultipartWriter(s3_key) as writer:
                    write_sales_csv(writer, report_progress, rows)
                    file_size = writer.bytes_written
            else:
                with tempfile.TemporaryDirectory() as tmp_dir:
                    destination = Path(tmp_dir) / f"{task_id}{extension}"
                    generate_report(report_type, destination, report_progress, rows)
                    upload_file(destination, s3_key)
                    file_size = destination.stat().st_size

            report_request.status = ReportStatus.COMPLETED
            report_request.s3_key = s3_key
            report_request.file_size = file_size
            report_request.error_message = None
            session.commit()

            update_progress(
                task_id,
                status=ReportStatus.COMPLETED.value,
                progress=100,
                file_url=f"/api/v1/reports/{task_id}/download",
            )
            logger.info("Pedido %s concluído (%s bytes)", task_id, file_size)
            return True

        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha ao processar pedido %s", task_id)
            report_request.retry_count += 1
            report_request.error_message = str(exc)[:1000]

            if report_request.retry_count >= MAX_RETRIES:
                report_request.status = ReportStatus.FAILED
                session.commit()
                update_progress(
                    task_id,
                    status=ReportStatus.FAILED.value,
                    progress=0,
                    error_message=report_request.error_message,
                )
                logger.error(
                    "Pedido %s falhou definitivamente após %s tentativas", task_id, MAX_RETRIES
                )
                return True

            report_request.status = ReportStatus.QUEUED
            session.commit()
            return False


def run() -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    client = sqs_client()
    queue_url = get_queue_url()
    logger.info("Worker iniciado, consumindo %s", queue_url)

    while _running:
        response = client.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
            VisibilityTimeout=VISIBILITY_TIMEOUT,
        )
        for message in response.get("Messages", []):
            try:
                should_delete = process_message(message["Body"])
            except Exception:  # noqa: BLE001
                logger.exception("Erro inesperado; a mensagem volta para a fila/DLQ")
                should_delete = False

            if should_delete:
                client.delete_message(
                    QueueUrl=queue_url,
                    ReceiptHandle=message["ReceiptHandle"],
                )
            else:
                # Devolve a mensagem imediatamente para retry.
                client.change_message_visibility(
                    QueueUrl=queue_url,
                    ReceiptHandle=message["ReceiptHandle"],
                    VisibilityTimeout=0,
                )

    logger.info("Worker encerrado")


if __name__ == "__main__":
    run()
