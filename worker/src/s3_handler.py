from pathlib import Path

from shared.aws import s3_client
from shared.config import get_settings

# O S3 exige no mínimo 5 MiB por parte (exceto a última).
DEFAULT_PART_SIZE = 8 * 1024 * 1024


class S3MultipartWriter:
    """Objeto "arquivo" de texto que envia o conteúdo em partes para o S3.

    Permite gerar relatórios grandes sem guardar o arquivo inteiro em disco/memória:
    aceita `write(str)` como um file object (csv.writer funciona direto).
    """

    def __init__(self, s3_key: str, *, part_size: int = DEFAULT_PART_SIZE, client=None):
        self._client = client or s3_client()
        self._bucket = get_settings().s3_bucket
        self._key = s3_key
        self._part_size = part_size
        self._buffer = bytearray()
        self._parts: list[dict] = []
        self.bytes_written = 0
        self._upload_id = self._client.create_multipart_upload(
            Bucket=self._bucket, Key=self._key
        )["UploadId"]

    def write(self, text: str) -> int:
        data = text.encode("utf-8")
        self._buffer.extend(data)
        self.bytes_written += len(data)
        while len(self._buffer) >= self._part_size:
            self._flush(bytes(self._buffer[: self._part_size]))
            del self._buffer[: self._part_size]
        return len(text)

    def _flush(self, data: bytes) -> None:
        part_number = len(self._parts) + 1
        response = self._client.upload_part(
            Bucket=self._bucket,
            Key=self._key,
            UploadId=self._upload_id,
            PartNumber=part_number,
            Body=data,
        )
        self._parts.append({"PartNumber": part_number, "ETag": response["ETag"]})

    def complete(self) -> None:
        if self._buffer:
            self._flush(bytes(self._buffer))
            self._buffer.clear()
        if not self._parts:
            raise RuntimeError("Nenhum dado foi escrito no upload multipart")
        self._client.complete_multipart_upload(
            Bucket=self._bucket,
            Key=self._key,
            UploadId=self._upload_id,
            MultipartUpload={"Parts": self._parts},
        )

    def abort(self) -> None:
        self._client.abort_multipart_upload(
            Bucket=self._bucket, Key=self._key, UploadId=self._upload_id
        )

    def __enter__(self) -> "S3MultipartWriter":
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        if exc_type is None:
            self.complete()
        else:
            self.abort()
        return False


def upload_file(local_path: Path, s3_key: str) -> None:
    settings = get_settings()
    s3_client().upload_file(str(local_path), settings.s3_bucket, s3_key)
