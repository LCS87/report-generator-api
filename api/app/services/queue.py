import json

from shared.aws import get_queue_url, sqs_client


def enqueue_report(report_request_id: str) -> None:
    """Publica apenas o ID do pedido na fila; os dados ficam no Postgres."""
    sqs_client().send_message(
        QueueUrl=get_queue_url(),
        MessageBody=json.dumps({"report_request_id": report_request_id}),
    )
