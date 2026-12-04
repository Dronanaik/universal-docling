<div align="center">

<img src="docs/assets/logo.png" alt="Universal Docling Logo" width="120" />

# ✦ Universal Docling ✦

### *Any Format, Any Cloud, Any Vision Model — One Clean Markdown Output.*

<br/>

[![Explore Documentation](https://img.shields.io/badge/Explore_Documentation_↗-4285F4?style=for-the-badge&logo=readthedocs&logoColor=white)](https://dronanaik.github.io/universal-docling/)

</div>

---

## Overview

`universal-docling` is a provider-agnostic, cloud-agnostic Python Document Extraction SDK powered by **IBM Docling**, supported by traditional extraction libraries, pluggable OCR engines, and configurable AI vision endpoints. Every successfully extracted document produces a single self-contained `.md` file alongside a structured `ExtractionReport`.

## Quickstart

```bash
uv sync
```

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

print(result.status.value)
print(result.output_path)
print(result.extraction_report.model_dump())
```

## Documentation Portal

- [Quickstart & Installation](docs/INSTALLATION.md) — `uv` setup, optional extras (`pdf`, `office`, `html`, `ocr`, `gcs`, `azure`, `s3`, `all`), and environment variables
- [User Guide & Walkthrough](docs/USER_GUIDE.md) — single-file, concurrent batch, directory extraction, collision policies, and custom registrations
- [System Architecture](docs/ARCHITECTURE.md) — Hexagonal Ports & Adapters design, Mermaid diagrams, and package structure
- [Extraction, Validation & Fallbacks](docs/EXTRACTION_AND_FALLBACK.md) — 7 format groups, structural validation, and unit-level reconciliation
- [AI Vision & OCR Providers](docs/AI_PROVIDERS.md) — Gemini, OpenAI, Azure OpenAI, vLLM, Ollama, custom REST endpoints, and OCR engines
- [Cloud & Local Storage Adapters](docs/STORAGE_PROVIDERS.md) — Local, GCS (`gs://`), Azure Blob (`azure://`), AWS S3 (`s3://`), and opt-in HTTP/HTTPS
- [Python SDK & API Reference](docs/API.md) — `DocumentClient`, configuration models, domain models, and exception hierarchy
- [Troubleshooting](docs/TROUBLESHOOTING.md) — common fixes and offline test instructions
- [Release Notes](RELEASE_NOTES.md) — version history
