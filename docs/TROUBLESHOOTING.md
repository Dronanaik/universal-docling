# Troubleshooting & FAQ

---

## 1. Missing Optional Dependency Errors

**Symptom**: `StorageProviderError` or `FallbackExtractionError` stating a library such as `google-cloud-storage`, `boto3`, `pymupdf`, or `pytesseract` is not installed.

**Fix**: Install the corresponding optional extra via `uv`:

```bash
uv sync --extra pdf      # PyMuPDF, pdfplumber, pypdf
uv sync --extra office   # python-docx, openpyxl, pandas, python-pptx
uv sync --extra ocr      # Pillow, pytesseract, EasyOCR, RapidOCR
uv sync --extra gcs      # Google Cloud Storage
uv sync --extra azure    # Azure Blob Storage
uv sync --extra s3       # AWS S3
uv sync --extra all      # Everything
```

---

## 2. Tesseract OCR Binary Not Found

**Symptom**: `TesseractOcrProvider.is_available()` returns `False` or raises `OcrExtractionError`.

**Fix**: Install the system Tesseract binary in addition to the Python extra:

=== "Ubuntu / Debian"

    ```bash
    sudo apt-get update && sudo apt-get install -y tesseract-ocr
    ```

=== "macOS (Homebrew)"

    ```bash
    brew install tesseract
    ```

---

## 3. Legacy Office Formats (`.doc`, `.odt`, `.rtf`)

**Symptom**: `LibreOfficeFallbackStrategy` is skipped because `soffice` is not found on `PATH`.

**Fix**: Install LibreOffice headless on your host or container:

```bash
sudo apt-get install -y libreoffice-core libreoffice-writer
```

---

## 4. Duplicate Output File Error (`MarkdownGenerationError`)

**Symptom**: `Output file already exists at '.../report.md'`.

**Cause**: By default, `CollisionPolicy.FAIL` protects existing extractions from accidental overwrite.

**Fix**: Choose `CollisionPolicy.RENAME` (produces `report_1.md`, `report_2.md`, ...) or `CollisionPolicy.OVERWRITE`:

```python
from universal_docling import CollisionPolicy, ExtractionConfig

config = ExtractionConfig(collision_policy=CollisionPolicy.RENAME)
```

---

## 5. Environment Variable Placeholder Not Set

**Symptom**: `ProviderConfigurationError: Environment variable 'GEMINI_API_KEY' required for 'vision.api_key' is not set.`

**Fix**: Export the referenced environment variable in your shell or secret manager before running extraction:

```bash
export GEMINI_API_KEY="your-key-here"
```

---

## 6. Cloud Storage Authentication Errors (`StorageAuthenticationError`)

- **GCS (`gs://`)**: Run `gcloud auth application-default login` locally, or configure Workload Identity / `GOOGLE_APPLICATION_CREDENTIALS` in production.
- **Azure Blob (`azure://`)**: Set `AZURE_STORAGE_ACCOUNT_URL` (for Managed Identity / `DefaultAzureCredential`) or `AZURE_STORAGE_CONNECTION_STRING`.
- **AWS S3 (`s3://`)**: Configure an IAM Role, `AWS_PROFILE`, or `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`.

---

## 7. Running Tests Offline Without Credentials

All unit, provider, storage, and integration tests use mocks (`httpx.MockTransport` and in-memory cloud fakes) and require zero cloud credentials or API keys:

```bash
uv run pytest -v
uv run ruff check src tests examples
uv run mypy src
```
