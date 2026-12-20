from pathlib import Path

from shared.aws import s3_client
from shared.config import get_settings


def upload_file(local_path: Path, s3_key: str) -> None:
    settings = get_settings()
    s3_client().upload_file(str(local_path), settings.s3_bucket, s3_key)
