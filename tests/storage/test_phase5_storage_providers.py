"""Tests for Phase 5 cloud & HTTP storage adapters (GCS, Azure Blob, S3, HTTP, custom)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import httpx
import pytest

from universal_docling import (
    DocumentClient,
    ExtractionConfig,
    ExtractionStatus,
    StorageAuthenticationError,
    StorageConfig,
    StorageProviderError,
)
from universal_docling.storage import (
    AzureBlobStorageProvider,
    GcsStorageProvider,
    HttpStorageProvider,
    S3StorageProvider,
)


class FakeGcsBlob:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.size = len(data)
        self.content_type = "text/plain"
        self.etag = "gcs-etag-1"
        self.updated = None

    def exists(self) -> bool:
        return True

    def reload(self) -> None:
        return None

    def download_as_bytes(self) -> bytes:
        return self.data

    def download_to_filename(self, destination: str) -> None:
        Path(destination).write_bytes(self.data)


class FakeGcsClient:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def bucket(self, name: str) -> Any:
        data = self.data

        class FakeBucket:
            def blob(self, blob_name: str) -> FakeGcsBlob:
                return FakeGcsBlob(data)

        return FakeBucket()


class FakeAzureServiceClient:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def get_blob_client(self, container: str, blob: str) -> Any:
        data = self.data

        class FakeProps:
            size = len(data)
            etag = "az-etag-1"
            last_modified = None

            class ContentSettings:
                content_type = "text/plain"

            content_settings = ContentSettings()

        class FakeDownloader:
            def readall(self) -> bytes:
                return data

        class FakeBlobClient:
            def exists(self) -> bool:
                return True

            def get_blob_properties(self) -> FakeProps:
                return FakeProps()

            def download_blob(self) -> FakeDownloader:
                return FakeDownloader()

        return FakeBlobClient()


class FakeS3Client:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def head_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        return {
            "ContentLength": len(self.data),
            "ContentType": "text/plain",
            "ETag": "s3-etag-1",
        }

    def get_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        return {"Body": io.BytesIO(self.data)}

    def download_file(self, bucket: str, key: str, destination: str) -> None:
        Path(destination).write_bytes(self.data)


def test_gcs_storage_adapter_end_to_end_extraction(tmp_path: Path) -> None:
    gcs_provider = GcsStorageProvider(
        client_factory=lambda: FakeGcsClient(b"Quarterly GCS summary report.")
    )
    client = DocumentClient(config=ExtractionConfig(output_directory=tmp_path / "out"))
    client.register_storage_provider("gcs", gcs_provider)

    result = client.extract("gs://analytics-bucket/reports/q4_summary.txt")
    assert result.status == ExtractionStatus.SUCCESS
    assert result.output_path == tmp_path / "out" / "q4_summary.md"
    assert "Quarterly GCS summary report." in result.markdown_content
    assert result.extraction_report.source_provider == "gcs"


def test_azure_blob_storage_adapter_end_to_end_extraction(tmp_path: Path) -> None:
    azure_provider = AzureBlobStorageProvider(
        service_client_factory=lambda: FakeAzureServiceClient(b"Azure blob contract memo.")
    )
    client = DocumentClient(config=ExtractionConfig(output_directory=tmp_path / "out"))
    client.register_storage_provider("azure_blob", azure_provider)

    result = client.extract("azure://legal-container/docs/memo.txt")
    assert result.status == ExtractionStatus.SUCCESS
    assert result.output_path == tmp_path / "out" / "memo.md"
    assert "Azure blob contract memo." in result.markdown_content
    assert result.extraction_report.source_provider == "azure_blob"


def test_s3_storage_adapter_end_to_end_extraction(tmp_path: Path) -> None:
    s3_provider = S3StorageProvider(
        client_factory=lambda: FakeS3Client(b"AWS S3 operational runbook.")
    )
    client = DocumentClient(config=ExtractionConfig(output_directory=tmp_path / "out"))
    client.register_storage_provider("s3", s3_provider)

    result = client.extract("s3://ops-bucket/runbooks/incident.txt")
    assert result.status == ExtractionStatus.SUCCESS
    assert result.output_path == tmp_path / "out" / "incident.md"
    assert "AWS S3 operational runbook." in result.markdown_content
    assert result.extraction_report.source_provider == "s3"


def test_http_storage_adapter_opt_in_allowlist_and_auth_errors(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("secret.txt"):
            return httpx.Response(403)
        return httpx.Response(
            200,
            content=b"Public handbook content.",
            headers={"content-type": "text/plain", "content-length": "24"},
        )

    storage_cfg = StorageConfig(
        allow_http_sources=True,
        allowed_http_hosts=["docs.example.com"],
    )
    http_provider = HttpStorageProvider(
        config=storage_cfg, transport=httpx.MockTransport(handler)
    )
    client = DocumentClient(
        config=ExtractionConfig(output_directory=tmp_path / "out", storage_config=storage_cfg)
    )
    client.register_storage_provider("http", http_provider)

    result = client.extract("https://docs.example.com/files/handbook.txt")
    assert result.status == ExtractionStatus.SUCCESS
    assert "Public handbook content." in result.markdown_content

    with pytest.raises(StorageProviderError):
        http_provider.read_bytes("https://untrusted.example.org/file.txt")

    with pytest.raises(StorageAuthenticationError):
        http_provider.read_bytes("https://docs.example.com/files/secret.txt")
