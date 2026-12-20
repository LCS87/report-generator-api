import pytest

from worker.src.s3_handler import S3MultipartWriter


class FakeS3Client:
    def __init__(self):
        self.parts: list[bytes] = []
        self.completed: dict | None = None
        self.aborted = False

    def create_multipart_upload(self, **kwargs):
        self.created = kwargs
        return {"UploadId": "upload-1"}

    def upload_part(self, **kwargs):
        self.parts.append(kwargs["Body"])
        return {"ETag": f"etag-{kwargs['PartNumber']}"}

    def complete_multipart_upload(self, **kwargs):
        self.completed = kwargs

    def abort_multipart_upload(self, **kwargs):
        self.aborted = True


def test_writes_parts_and_completes():
    client = FakeS3Client()
    with S3MultipartWriter("reports/x.csv", part_size=10, client=client) as writer:
        writer.write("abcde")
        assert client.parts == []  # ainda no buffer
        writer.write("fghij")  # atinge 10 bytes -> primeira parte
        assert client.parts == [b"abcdefghij"]
        writer.write("klm")
        written = writer.bytes_written

    assert written == 13
    assert client.parts == [b"abcdefghij", b"klm"]
    assert client.completed["MultipartUpload"]["Parts"] == [
        {"PartNumber": 1, "ETag": "etag-1"},
        {"PartNumber": 2, "ETag": "etag-2"},
    ]


def test_aborts_on_error():
    client = FakeS3Client()
    with pytest.raises(RuntimeError):
        with S3MultipartWriter("reports/x.csv", part_size=10, client=client) as writer:
            writer.write("abcde")
            raise RuntimeError("falhou no meio")

    assert client.aborted
    assert client.completed is None
