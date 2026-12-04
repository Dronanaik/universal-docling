# Cloud & Local Storage Adapters

The extraction pipeline operates on a normalized `DocumentSource` and never needs to know whether a file came from a local disk, cloud bucket, or HTTP endpoint.

---

## 1. Built-In Storage Adapters

| Provider | URI Schemes | Optional Extra | Authentication Mechanism |
| :--- | :--- | :--- | :--- |
| **Local Filesystem** | `./path`, `/abs/path`, `file://` | Core (default) | OS file permissions |
| **Google Cloud Storage** | `gs://bucket/object` | `gcs` | Application Default Credentials / Workload Identity |
| **Azure Blob Storage** | `azure://container/blob`, `az://container/blob` | `azure` | `DefaultAzureCredential` (`AZURE_STORAGE_ACCOUNT_URL`) or `AZURE_STORAGE_CONNECTION_STRING` |
| **AWS S3** | `s3://bucket/key` | `s3` | Standard AWS credential chain (IAM role, `AWS_PROFILE`, env vars) |
| **HTTP / HTTPS** | `http://`, `https://` | Core (opt-in) | Disabled by default; enable via `StorageConfig(allow_http_sources=True)` |

---

## 2. Usage Examples

=== "Local"

    ```python
    from universal_docling import DocumentClient

    client = DocumentClient()
    result = client.extract(source="./documents/report.pdf", output_directory="./output")
    ```

=== "Google Cloud Storage"

    ```python
    # Requires: uv sync --extra gcs
    # Auth: Workload Identity or GOOGLE_APPLICATION_CREDENTIALS
    result = client.extract(
        source="gs://my-bucket/documents/report.pdf",
        output_directory="./output",
    )
    ```

=== "Azure Blob Storage"

    ```python
    # Requires: uv sync --extra azure
    # Auth: AZURE_STORAGE_ACCOUNT_URL (Managed Identity / DefaultAzureCredential)
    #       or AZURE_STORAGE_CONNECTION_STRING
    result = client.extract(
        source="azure://my-container/documents/report.docx",
        output_directory="./output",
    )
    ```

=== "AWS S3"

    ```python
    # Requires: uv sync --extra s3
    # Auth: IAM Role / AWS_PROFILE / AWS_ACCESS_KEY_ID + AWS_SECRET_ACCESS_KEY
    result = client.extract(
        source="s3://my-bucket/documents/financials.xlsx",
        output_directory="./output",
    )
    ```

=== "HTTP / HTTPS (Opt-In)"

    ```python
    from universal_docling import DocumentClient, ExtractionConfig, StorageConfig

    config = ExtractionConfig(
        output_directory="./output",
        storage_config=StorageConfig(
            allow_http_sources=True,
            allowed_http_hosts=["docs.example.com"],
            http_timeout_seconds=60.0,
        ),
    )
    client = DocumentClient(config=config)
    result = client.extract("https://docs.example.com/files/handbook.pdf")
    ```

---

## 3. Writing & Registering a Custom `StorageProvider`

Implement the `StorageProvider` protocol from `universal_docling.storage.base`:

```python
from pathlib import Path
from universal_docling.models import StorageMetadata

class CustomStorageProvider:
    @property
    def provider_name(self) -> str:
        return "custom_store"

    def supports_source(self, source: str) -> bool:
        return source.startswith("custom://")

    def exists(self, source: str) -> bool:
        ...

    def resolve_filename(self, source: str) -> str:
        return Path(source.removeprefix("custom://")).name

    def get_metadata(self, source: str) -> StorageMetadata:
        ...

    def read_bytes(self, source: str) -> bytes:
        ...

    def download_to_path(self, source: str, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(self.read_bytes(source))
        return destination
```

Register it on `DocumentClient`:

```python
client.register_storage_provider("custom_store", CustomStorageProvider())
result = client.extract("custom://archive/contract.pdf")
```

---

## 4. Temporary File Lifecycle

Remote files downloaded by GCS, Azure Blob, S3, or HTTP adapters are stored in an isolated temporary directory (`tempfile.mkdtemp(prefix="universal_docling_")`) for extraction and **automatically deleted in a `finally` block** when extraction completes or fails.
