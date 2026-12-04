# Quickstart & Installation

`universal-docling` is managed with [`uv`](https://docs.astral.sh/uv/) and requires **Python 3.11+**.

---

## 1. Prerequisites

| Requirement | Version / Notes |
| :--- | :--- |
| **Python** | `>= 3.11` (tested on Python 3.11 and 3.12) |
| **uv** | Latest (`curl -LsSf https://astral.sh/uv/install.sh \| sh`) |
| **Tesseract OCR** *(optional)* | Required only if using `TesseractOcrProvider` (`apt install tesseract-ocr` / `brew install tesseract`) |
| **LibreOffice (`soffice`)** *(optional)* | Required only for legacy Office fallback (`.doc`, `.odt`, `.rtf`) |

---

## 2. Installing in Development Mode

Clone the repository and synchronize core + dev dependencies with `uv`:

```bash
git clone https://github.com/Dronanaik/universal-docling.git
cd universal-docling
uv sync
```

Verify your setup by running the offline test suite (no cloud credentials or API keys required):

```bash
uv run pytest -v
```

---

## 3. Optional Extras

Optional dependencies are grouped into focused extras so default installations stay lean:

| Extra | Packages Included | Enables |
| :--- | :--- | :--- |
| `pdf` | `pymupdf`, `pdfplumber`, `pypdf` | Traditional PDF text & table fallbacks |
| `office` | `python-docx`, `openpyxl`, `pandas`, `python-pptx` | Word, Excel (hidden sheets/formulas/merged cells), CSV, PowerPoint fallbacks |
| `html` | `beautifulsoup4`, `lxml` | Structured HTML/XML fallback extraction |
| `ocr` | `pillow`, `pytesseract`, `easyocr`, `rapidocr-onnxruntime` | Local OCR fallback engines |
| `gcs` | `google-cloud-storage` | Google Cloud Storage (`gs://`) adapter |
| `azure` | `azure-storage-blob`, `azure-identity` | Azure Blob Storage (`azure://`, `az://`) adapter |
| `s3` | `boto3` | AWS S3 (`s3://`) adapter |
| `all` | All of the above | Full multi-cloud, OCR, and traditional fallback support |

Install one or more extras:

```bash
# Traditional PDF + Office fallbacks
uv sync --extra pdf --extra office

# Cloud storage adapters
uv sync --extra gcs --extra azure --extra s3

# Everything
uv sync --extra all
```

---

## 4. Installing in Another Python Project

=== "From PyPI / Package Index"

    ```bash
    uv add universal-docling
    # With extras:
    uv add "universal-docling[pdf,gcs]"
    ```

=== "From a Local Checkout"

    ```bash
    uv add --editable /path/to/universal-docling
    ```

=== "From a Built Wheel"

    ```bash
    uv build
    uv pip install dist/universal_docling-0.1.0-py3-none-any.whl
    ```

---

## 5. Environment Configuration

Copy `.env.example` to `.env` if you plan to use AI vision endpoints or cloud storage locally:

```bash
cp .env.example .env
```

```dotenv
# AI Vision Providers (referenced via "${ENV_VAR}" in VisionProviderConfig)
GEMINI_API_KEY=
OPENAI_API_KEY=
AZURE_OPENAI_API_KEY=
VISION_API_KEY=

# Cloud Storage (prefer Workload Identity / Managed Identity / IAM Roles in production)
GOOGLE_APPLICATION_CREDENTIALS=
AZURE_STORAGE_ACCOUNT_URL=
AZURE_STORAGE_CONNECTION_STRING=
AWS_PROFILE=
AWS_DEFAULT_REGION=
```

!!! warning "Never Hardcode Credentials"
    `universal-docling` never stores or logs API keys. Always use `${ENV_VAR}` placeholders in configuration and provider-native identities in cloud environments.

---

## 6. First Extraction in 10 Lines

```python
from universal_docling import CollisionPolicy, DocumentClient, ExtractionConfig

config = ExtractionConfig(
    output_directory="./output",
    collision_policy=CollisionPolicy.RENAME,
    enable_ocr=True,
    enable_fallback=True,
)

client = DocumentClient(config=config)
result = client.extract("./documents/report.pdf")

print("Status:", result.status.value)
print("Markdown written to:", result.output_path)
print("Report:", result.extraction_report.model_dump_json(indent=2))
```
