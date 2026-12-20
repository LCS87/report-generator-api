from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuração única para API, worker e scripts (12-factor, via variáveis de ambiente)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "report-generator-api"
    environment: str = "local"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/reports"
    redis_url: str = "redis://localhost:6379/0"

    aws_region: str = "us-east-1"
    aws_access_key_id: str = "test"
    aws_secret_access_key: str = "test"

    sqs_endpoint_url: str | None = None
    sqs_queue_name: str = "report-generation-queue"

    s3_endpoint_url: str | None = None
    # Endpoint usado apenas para assinar URLs de download quando é diferente do
    # endpoint interno (ex.: LocalStack: interno http://localstack:4566, público
    # http://localhost:4566). Em produção fica vazio.
    s3_public_endpoint_url: str | None = None
    s3_bucket: str = "report-outputs"

    presigned_url_ttl_seconds: int = 900
    task_ttl_seconds: int = 3600
    report_rows: int = 10_000

    jwt_secret_key: str = "dev-secret-change-me-0123456789abcdef"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
