"""Fábricas de clientes AWS usadas pela API e pelo worker."""

import boto3
from botocore.config import Config

from shared.config import get_settings


def _client_kwargs() -> dict:
    settings = get_settings()
    return {
        "region_name": settings.aws_region,
        "aws_access_key_id": settings.aws_access_key_id,
        "aws_secret_access_key": settings.aws_secret_access_key,
        "config": Config(
            retries={"max_attempts": 3, "mode": "standard"},
            # O botocore novo envia checksum CRC32 por padrão, o que quebra em
            # serviços S3-compatíveis (LocalStack/MinIO). Só envia quando exigido.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    }


def sqs_client():
    settings = get_settings()
    return boto3.client("sqs", endpoint_url=settings.sqs_endpoint_url, **_client_kwargs())


def s3_client(*, endpoint_url: str | None = None):
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url or settings.s3_endpoint_url,
        **_client_kwargs(),
    )


def get_queue_url() -> str:
    settings = get_settings()
    return sqs_client().get_queue_url(QueueName=settings.sqs_queue_name)["QueueUrl"]
