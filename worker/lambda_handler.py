import logging

from worker.src.main import process_message

logger = logging.getLogger("worker.lambda")


def handler(event: dict, context) -> dict:  # noqa: ARG001 - assinatura exigida pela Lambda
    """Trigger SQS com ReportBatchItemFailures: só reenfileira o que falhou."""
    failures: list[dict[str, str]] = []
    for record in event.get("Records", []):
        message_id = record.get("messageId", "")
        try:
            if not process_message(record["body"]):
                failures.append({"itemIdentifier": message_id})
        except Exception:  # noqa: BLE001 - uma mensagem ruim não pode derrubar o lote
            logger.exception("Falha inesperada na mensagem %s", message_id)
            failures.append({"itemIdentifier": message_id})
    return {"batchItemFailures": failures}
