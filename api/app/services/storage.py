from shared.aws import s3_client
from shared.config import get_settings


def generate_presigned_url(s3_key: str) -> str:
    """Gera a URL de download sob demanda: URLs assinadas expiram e não vão para o banco."""
    settings = get_settings()
    # A URL é consumida pelo cliente final, então assina com o endpoint público
    # quando houver (ex.: LocalStack acessado do host).
    client = s3_client(
        endpoint_url=settings.s3_public_endpoint_url or settings.s3_endpoint_url
    )
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": s3_key},
        ExpiresIn=settings.presigned_url_ttl_seconds,
    )
