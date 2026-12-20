"""Teste de integração real: API -> SQS -> worker -> S3 -> Postgres/Redis.

Requer Postgres, Redis e LocalStack acessíveis (ver job `integration` do CI ou
suba o docker-compose e rode com as variáveis de ambiente apontando para ele):

    pytest -m integration
"""

import json
import uuid

import boto3
import httpx
import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from sqlalchemy import select

from api.app.main import app
from shared.config import get_settings
from shared.db import Base, SessionLocal, engine
from shared.models import ReportType
from worker.src.main import process_message

pytestmark = pytest.mark.integration


def _aws_client(service: str, endpoint_url: str | None):
    settings = get_settings()
    return boto3.client(
        service,
        region_name=settings.aws_region,
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


@pytest.fixture(scope="module", autouse=True)
def infrastructure():
    settings = get_settings()
    Base.metadata.create_all(engine)

    with SessionLocal() as session:
        if session.scalar(select(ReportType).where(ReportType.slug == "sales_csv")) is None:
            session.add(ReportType(slug="sales_csv", name="Vendas (CSV)"))
            session.commit()

    s3 = _aws_client("s3", settings.s3_endpoint_url)
    try:
        s3.create_bucket(Bucket=settings.s3_bucket)
    except ClientError as exc:
        if exc.response["Error"]["Code"] not in {"BucketAlreadyOwnedByYou", "BucketAlreadyExists"}:
            raise

    _aws_client("sqs", settings.sqs_endpoint_url).create_queue(
        QueueName=settings.sqs_queue_name
    )


def _register_and_login(client: TestClient) -> dict:
    email = f"integration-{uuid.uuid4()}@example.com"
    password = "senha12345"
    assert (
        client.post(
            "/api/v1/auth/register", json={"email": email, "password": password}
        ).status_code
        == 201
    )
    token = client.post(
        "/api/v1/auth/token", data={"username": email, "password": password}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _receive_message_for(task_id: str) -> dict:
    settings = get_settings()
    sqs = _aws_client("sqs", settings.sqs_endpoint_url)
    queue_url = sqs.get_queue_url(QueueName=settings.sqs_queue_name)["QueueUrl"]

    for _ in range(10):
        response = sqs.receive_message(
            QueueUrl=queue_url, MaxNumberOfMessages=1, WaitTimeSeconds=2
        )
        for message in response.get("Messages", []):
            if json.loads(message["Body"]).get("report_request_id") == task_id:
                return {**message, "queue_url": queue_url}
            # mensagem de outro teste: devolve à fila
            sqs.change_message_visibility(
                QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"], VisibilityTimeout=0
            )
    raise AssertionError(f"Mensagem do pedido {task_id} não chegou na fila")


def test_full_report_flow_from_api_to_download():
    with TestClient(app) as client:
        headers = _register_and_login(client)

        created = client.post(
            "/api/v1/reports/generate",
            json={"report_type": "sales_csv"},
            headers=headers,
        )
        assert created.status_code == 202, created.text
        task_id = created.json()["task_id"]

        message = _receive_message_for(task_id)
        assert process_message(message["Body"]) is True
        _aws_client("sqs", get_settings().sqs_endpoint_url).delete_message(
            QueueUrl=message["queue_url"], ReceiptHandle=message["ReceiptHandle"]
        )

        status_response = client.get(f"/api/v1/reports/{task_id}/status", headers=headers)
        assert status_response.status_code == 200
        status_body = status_response.json()
        assert status_body["status"] == "completed"
        assert status_body["progress"] == 100

        download = client.get(f"/api/v1/reports/{task_id}/download", headers=headers)
        assert download.status_code == 200
        url = download.json()["download_url"]

    # A URL assinada é acessada como o cliente final (fora do container da API).
    response = httpx.get(url, timeout=15)
    assert response.status_code == 200
    assert len(response.content) > 0
