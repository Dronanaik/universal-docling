# Release Notes — `v0.1.0`

**Release Title:** Initial Release — Provider-Agnostic Document Extraction SDK

## Highlights

- **IBM Docling Primary Engine**: Encapsulated `DoclingEngine` with configurable extraction timeouts and normalized `ContentUnit` output across 7 format groups (PDF, Images, Word, Excel, PowerPoint, Text/Markup, and Other).
- **Multi-Cloud & Local Storage Adapters**: Unified `StorageProvider` contract supporting Local (`file://`), Google Cloud Storage (`gs://`), Azure Blob (`azure://`, `az://`), AWS S3 (`s3://`), and opt-in HTTP/HTTPS with host allowlists and automatic temporary file cleanup.
- **Pluggable AI Vision & OCR Providers**: Vendor-agnostic `httpx` adapters for Google Gemini, OpenAI, Azure OpenAI, vLLM, Ollama, and custom non-OpenAI REST endpoints (with injectable request/response mappers, exponential backoff retries, and `${ENV_VAR}` secret resolution), plus Tesseract, RapidOCR, and EasyOCR adapters.
- **Intelligent Fallback & Unit-Level Reconciliation**: Centralized `FallbackManager`, `ExtractionValidator`, and `QualityChecker` that detect missing pages/sheets/slides, empty units, and low-text scanned pages, reconciling fallback outputs by `unit_key` without duplicating good content.
- **Self-Contained Markdown Output**: `MarkdownWriter` generates exactly one `.md` file per document with configurable `CollisionPolicy` (`fail`, `rename`, `overwrite`) and structured `ExtractionReport` telemetry.
- **Batch & Directory Processing**: Concurrent `extract_batch()` and `extract_directory()` with per-file error isolation and `BatchMetrics`.
- **Full Documentation & CI/CD**: Material for MkDocs documentation site, CI matrix workflow (Python 3.11/3.12), CodeQL security analysis, and automated GitHub Release + Pages deployment.
