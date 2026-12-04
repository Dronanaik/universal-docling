# System Architecture

`universal-docling` is built on a **Hexagonal (Ports & Adapters)** architecture combined with the **Strategy** and **Registry** patterns. The core extraction pipeline never imports cloud storage SDKs, AI vendor SDKs, or optional fallback libraries directly.

---

## 1. High-Level Architecture Diagram

```mermaid
flowchart TD
    User["Caller / Application"] --> Client["DocumentClient (Public API)"]
    Client --> Pipeline["ExtractionPipeline (Core Orchestrator)"]

    Pipeline --> StorageReg["StorageProvider Adapters"]
    StorageReg --> Local["LocalStorageProvider"]
    StorageReg --> GCS["GcsStorageProvider (gs://)"]
    StorageReg --> Azure["AzureBlobStorageProvider (azure://)"]
    StorageReg --> S3["S3StorageProvider (s3://)"]
    StorageReg --> HTTP["HttpStorageProvider (opt-in)"]

    Pipeline --> Router["FormatRouter + Magic-Byte Detection"]
    Router --> Strategies["FormatExtractorStrategies (7 Groups)"]
    Strategies --> Docling["DoclingEngine (Primary)"]

    Pipeline --> Validator["ExtractionValidator + QualityChecker"]
    Validator -->|Missing / Empty / Low-Quality| Fallback["FallbackManager (Unit Reconciliation)"]
    Fallback --> Traditional["Traditional Extractors (PyMuPDF, python-docx, openpyxl, python-pptx, BS4)"]
    Fallback --> OCR["OcrProvider Adapters (Tesseract, RapidOCR, EasyOCR)"]
    Fallback --> Vision["VisionProvider Adapters (Gemini, OpenAI, Azure, vLLM, Ollama, Custom)"]

    Pipeline --> Writer["MarkdownWriter (.md Only + Collision Policy)"]
    Writer --> Result["ExtractionResult + ExtractionReport"]
```

---

## 2. End-to-End Extraction Sequence

```mermaid
sequenceDiagram
    participant App as Caller
    participant Client as DocumentClient
    participant Pipe as ExtractionPipeline
    participant Store as StorageProvider
    participant Doc as DoclingEngine
    participant Val as ExtractionValidator
    participant FB as FallbackManager
    participant MD as MarkdownWriter

    App->>Client: extract(source, output_directory)
    Client->>Pipe: extract_document(source)
    Pipe->>Store: resolve_filename / get_metadata / download_to_path
    Store-->>Pipe: DocumentSource (normalized local path)
    Pipe->>Pipe: detect_document_format (extension + MIME + magic bytes)
    Pipe->>Doc: convert_document(source, config)
    alt Docling succeeds
        Doc-->>Pipe: ExtractionOutput (ContentUnits)
        Pipe->>Val: validate(source, output, config)
        Val-->>Pipe: ValidationResult
    else Docling raises error or times out
        Doc-->>Pipe: DocumentExtractionError / ExtractionTimeoutError
    end
    opt Primary failed OR Validation flagged missing/low-quality units
        Pipe->>FB: execute_fallback(source, primary_output, validation_result)
        FB->>FB: Run prioritized strategies & reconcile by unit_key
        FB-->>Pipe: FallbackOutcome (merged output + provenance)
    end
    Pipe->>MD: write_markdown_file(source, final_output, collision_policy)
    MD-->>Pipe: (output_path, markdown_content)
    Pipe-->>App: ExtractionResult(status, output_path, extraction_report)
```

---

## 3. Package Layout

```text
universal-docling/
├── pyproject.toml                  # uv package config + optional extras
├── mkdocs.yml                      # Material for MkDocs site configuration
├── RELEASE_NOTES.md                # Semantic release notes (synced to docs & GitHub Releases)
├── .github/workflows/
│   ├── ci.yml                      # Python 3.11/3.12 Ruff, Mypy, Pytest, uv build
│   ├── codeql.yml                  # CodeQL Python security & quality scanning
│   └── mkdocs-deploy.yml           # Tag-to-Release sync & MkDocs gh-pages deploy
├── src/universal_docling/
│   ├── client.py                   # Public DocumentClient facade
│   ├── config.py                   # Pydantic configuration + ${ENV_VAR} resolution
│   ├── models.py                   # Normalized domain models
│   ├── exceptions.py               # Typed exception hierarchy
│   ├── core/                       # Pipeline, Registry, Router, DoclingEngine, Validator, Writer
│   ├── formats/                    # 7 FormatGroup primary extractors
│   ├── fallback/                   # FallbackManager + format-aware strategies
│   ├── providers/                  # VisionProvider & OcrProvider adapters + RetryingHttpClient
│   ├── storage/                    # Local, GCS, Azure Blob, S3, HTTP storage adapters
│   ├── observability/              # Secret-redacting logging, ExtractionReport, BatchMetrics
│   └── utils/                      # Format detection, MIME mapping, SHA-256 hashing
├── tests/                          # Unit, provider, storage, and integration test suites
└── examples/                       # Runnable local, GCS, Azure, and custom endpoint scripts
```

---

## 4. Architectural Principles & Coding Standards

- **Dependency Inversion**: `core/` imports only `Protocol`/ABC contracts and domain models.
- **Lazy Optional Imports**: Cloud SDKs and fallback libraries are imported lazily inside their adapter modules with clear installation guidance if missing.
- **No-Leading-Underscore Naming Convention**: Every user-defined function, method, and class across `src/universal_docling/` uses descriptive names without leading underscores (verified automatically via an AST test in `tests/unit/test_phase1_foundation.py`).
- **Secret Redaction**: `SecretRedactingFilter` automatically scrubs Bearer tokens, API keys, and credential patterns from all package logs.
- **Strict Cleanup**: Remote files downloaded to temporary directories are always removed inside `finally` blocks.
