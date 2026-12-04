# Project: Universal Docling – Provider-Agnostic Document Extraction SDK

## 1. Project Objective

Build a production-ready, modular, extensible Python package named `universal-docling`.

The package should use **IBM Docling as its primary document processing and extraction engine**, supported by traditional extraction libraries, OCR engines, and configurable AI-powered vision models.

The objective is to create a universal document extraction SDK that can:

1. Process different file formats.
2. Read files from different storage providers.
3. Integrate with any compatible AI/OCR endpoint.
4. Extract structured content while preserving as much original information as technically possible.
5. Automatically use alternative extraction mechanisms whenever Docling or another configured engine fails.
6. Produce Markdown files as the only extraction output format.

This must be a loosely coupled architecture. The core package must never depend directly on a particular cloud provider, AI vendor, or extraction library beyond its defined adapter interfaces.

---

## 2. Technology Stack

Use the following technologies:

- Python 3.11+
- uv for dependency and package management
- Docling as the primary extraction framework
- Pydantic for configuration and data validation
- Protocols or abstract base classes for adapter contracts
- httpx for custom HTTP endpoint integrations
- Standard Python logging
- pytest for automated testing
- Type hints throughout the codebase

Use well-maintained libraries for traditional extraction and OCR.

Potential libraries:

| File type     | Libraries                                     |
| ------------- | --------------------------------------------- |
| PDF           | Docling, PyMuPDF, pdfplumber, pypdf           |
| Images        | Docling, Pillow, Tesseract, EasyOCR, RapidOCR |
| Word          | Docling, python-docx                          |
| Excel         | Docling, openpyxl, pandas                     |
| PowerPoint    | Docling, python-pptx                          |
| HTML          | Docling, BeautifulSoup                        |
| CSV           | Docling, pandas                               |
| Text          | Python standard library                       |
| Legacy Office | Docling and LibreOffice where required        |

Do not install every optional dependency by default. Organize dependencies into optional extras wherever appropriate.

---

## 3. Supported File Formats

Support all file formats officially supported by the installed Docling version.

Organize the supported formats into logical groups:

### Images

- PNG
- JPG
- JPEG
- TIFF
- BMP
- WEBP
- Other supported image formats

### PDF

- PDF
- Scanned PDF
- Digitally generated PDF
- Mixed PDF (text and scanned pages)

### Word Documents

- DOCX
- DOC
- ODT
- RTF

### Excel

- XLSX
- XLS
- CSV
- ODS

### Presentations

- PPTX
- PPT
- ODP

### Other Documents

- HTML
- XML
- Markdown
- TXT
- EPUB
- Email formats
- Audio and video formats where supported by Docling and their optional dependencies.

The architecture must allow adding new file formats without modifying the central pipeline.

Do not assume that every format has the same extraction mechanism.

---

## 4. Storage Provider Architecture

The uploaded file can originate from anywhere.

Create a storage adapter architecture.

Initially support:

1. Local filesystem
2. Google Cloud Storage
3. Azure Blob Storage
4. AWS S3
5. Generic HTTP/HTTPS sources where explicitly configured

Define a common storage interface.

Every storage adapter should implement meaningful operations such as:

- Read file
- Download file
- Retrieve file metadata
- Check file existence
- Resolve file name
- Handle storage-specific errors

The extraction pipeline should receive a normalized file object or file stream, not care where the original file is stored.

Example usage:

```python
from universal_docling import DocumentClient

client = DocumentClient()

result = client.extract(
    source="gs://my-bucket/documents/report.pdf",
    output_directory="./output"
)
```

Local example:

```python
result = client.extract(
    source="./documents/report.pdf",
    output_directory="./output"
)
```

Azure example:

```python
result = client.extract(
    source="azure://my-container/documents/report.docx",
    output_directory="./output"
)
```

The storage provider should be selected through configuration or an explicitly registered adapter.

Never hardcode credentials.

Use environment variables, workload identity, managed identities, or provider-native authentication mechanisms.

---

## 5. AI Provider Architecture

This is one of the most important requirements.

The package must support configurable AI providers for image understanding, visual content extraction, and other enrichment tasks.

Potential providers:

- Google Gemini
- OpenAI
- Azure OpenAI
- Self-hosted models
- vLLM endpoints
- Ollama
- Custom deployed REST endpoints
- Any compatible OpenAI-style API endpoint

Do not couple the core package to the Gemini or OpenAI SDK.

Create a common provider interface.

Each provider adapter should support the operations required by the extraction pipeline, such as:

- Image understanding
- Image description
- Diagram interpretation
- Chart interpretation
- Visual content extraction

The interface must be extensible for other model capabilities.

### Custom endpoint configuration

Users must be able to configure:

- Base URL
- API key
- Model name
- Authentication method
- Request headers
- Timeout
- Retry configuration
- Provider-specific parameters
- Request payload mapping where required

Example:

```python
vision_config = {
    "provider": "custom_endpoint",
    "base_url": "https://my-model.example.com/v1",
    "api_key": "${VISION_API_KEY}",
    "model": "my-vision-model",
    "timeout": 120,
}
```

Do not assume every custom endpoint follows the OpenAI API contract.

Allow custom provider adapters for endpoints with different request and response schemas.

### Provider registration

Users should be able to register their own providers without changing the core package.

Example:

```python
client.register_vision_provider(
    name="my_custom_vision",
    provider=MyCustomVisionProvider()
)
```

Provider-specific configurations must remain outside the core extraction pipeline.

---

## 6. Extraction Engine Architecture

Implement a pluggable extraction engine architecture.

Docling should be the primary engine.

However, do not make the entire package dependent on Docling's successful execution.

Each file type should have its own extraction strategy and fallback mechanism.

### PDF extraction

Primary:

- Docling PDF pipeline.
- Layout detection.
- Text extraction.
- Table extraction.
- OCR for scanned pages.
- Image and diagram handling.

Fallback:

- PyMuPDF
- pdfplumber
- pypdf
- OCR-based page extraction

### Image extraction

Primary:

- Docling image processing.
- Configurable OCR.
- Configurable vision provider for image interpretation.

Fallback:

- Tesseract
- EasyOCR
- RapidOCR
- Custom OCR provider

### Word extraction

Primary:

- Docling

Fallback:

- python-docx
- LibreOffice conversion for legacy formats where appropriate.

### Excel extraction

Primary:

- Docling

Fallback:

- openpyxl
- pandas

Preserve:

- Sheet names
- Cell values
- Formulas
- Table boundaries
- Row and column relationships
- Merged cells
- Relevant formatting information

Do not silently discard hidden sheets or other meaningful workbook content.

### PowerPoint extraction

Primary:

- Docling

Fallback:

- python-pptx
- OCR for image-based slide content

Preserve:

- Slide order
- Titles
- Text
- Tables
- Images
- Speaker notes where available
- Relevant visual relationships

---

## 7. Intelligent Fallback Mechanism

Implement a centralized fallback manager.

The fallback mechanism must be format-aware.

Expected execution:

1. Identify the file format.
2. Select the appropriate extraction strategy.
3. Execute Docling.
4. Validate the extraction result.
5. Detect failures, missing content indicators, or incomplete extraction.
6. Invoke the relevant traditional extractor.
7. Invoke OCR or vision-based extraction where appropriate.
8. Reconcile results without blindly duplicating extracted content.
9. Validate the final result.
10. Generate Markdown.

Important:

- Do not switch to a fallback only when an exception occurs.
- Also consider incomplete extraction, empty output, missing pages, and suspiciously low extraction quality.
- Do not blindly concatenate results from different engines.
- Preserve page numbers, sheet names, slide numbers, and source references wherever possible.
- Record which engine extracted each content section.
- Avoid duplicate text during reconciliation.
- Never silently mark a failed extraction as successful.

Use configurable fallback priorities.

Allow users to enable, disable, or reorder fallback engines.

---

## 8. Content Preservation and Extraction Quality

The primary objective is to minimize content loss.

Implement a multi-stage extraction and validation system.

### PDF validation

- Compare source page count with processed page count.
- Detect pages containing no extracted text.
- Detect pages with suspiciously low text extraction.
- Identify scanned pages.
- Apply OCR where necessary.
- Preserve tables and reading order.

### Image validation

- Check whether the image was successfully processed.
- Check OCR output.
- Allow vision-based interpretation of diagrams and charts.
- Preserve detected text and relevant visual descriptions.

### Excel validation

- Compare source and processed sheet counts.
- Validate extracted row and column information.
- Preserve formulas and values.
- Detect empty or skipped sheets.

### Word validation

- Compare extracted paragraphs and table content.
- Preserve headings, lists, hyperlinks, and tables wherever possible.

### PowerPoint validation

- Compare source and processed slide counts.
- Detect slides with missing text or visual content.
- Preserve slide ordering.

### Extraction quality report

Create a structured internal extraction report containing:

- Original filename
- File format
- Source provider
- Extraction engine
- Fallback engines used
- Number of pages/slides/sheets processed
- Extraction status
- Validation warnings
- Errors
- Processing duration
- Quality indicators

The report should be accessible through the result object and logs.

Do not generate JSON, TXT, HTML, or other sidecar extraction files. The only persisted extraction artifact must be Markdown.

Important: Do not claim 100% extraction accuracy. Make extraction limitations and validation warnings visible.

---

## 9. Markdown Output Requirements

Every successfully processed file must produce exactly one primary `.md` output file.

The Markdown filename must preserve the original filename.

Examples:

```text
Input:
  invoice.pdf

Output:
  invoice.md
```

```text
Input:
  financial_report.xlsx

Output:
  financial_report.md
```

```text
Input:
  scanned_document.png

Output:
  scanned_document.md
```

For the initial version, keep the Markdown output self-contained.

Use appropriate Markdown structures:

- Headings
- Paragraphs
- Tables
- Lists
- Code blocks
- Mathematical expressions
- Image descriptions
- Page/slide/sheet references

For images, represent visual content through extracted text and descriptions rather than creating separate image files.

For Excel, use Markdown tables where practical. For very large sheets, use structured sections and tables without silently truncating rows.

For PDFs, preserve page boundaries using clear Markdown page markers.

For PowerPoint, preserve slide boundaries using clear Markdown slide headings.

For Word documents, preserve the document hierarchy.

For email, audio, video, and other formats, preserve their logical structure.

If the original filename already exists in the output directory, implement a configurable collision-handling policy. Never silently overwrite an existing extraction.

---

## 10. Error and Exception Handling

Create a meaningful exception hierarchy.

Examples:

- DocumentExtractionError
- UnsupportedFormatError
- StorageProviderError
- StorageAuthenticationError
- ProviderConfigurationError
- VisionProviderError
- OcrExtractionError
- FallbackExtractionError
- MarkdownGenerationError
- DocumentValidationError
- ExtractionTimeoutError

Requirements:

1. Catch exceptions at the appropriate architectural boundaries.
2. Preserve the original exception as the cause.
3. Provide actionable error messages.
4. Use structured logging.
5. Include the filename and processing stage in error logs.
6. Implement timeouts for remote calls and extraction tasks.
7. Implement configurable retries with exponential backoff where appropriate.
8. Do not expose API keys, credentials, or sensitive document content in logs.
9. Distinguish complete success, partial success, and failure.
10. Preserve useful partial extraction results when possible.

Do not use broad exception handling that hides actual problems.

---

## 11. Recommended Public API

The package should have a simple public interface.

Example:

```python
from universal_docling import DocumentClient, ExtractionConfig

config = ExtractionConfig(
    output_directory="./output",
    enable_ocr=True,
    enable_vision=True,
    enable_fallback=True,
)

client = DocumentClient(config=config)

result = client.extract(
    source="./documents/report.pdf"
)

print(result.status)
print(result.output_path)
print(result.extraction_report)
```

Also support:

- Multiple file extraction.
- Directory extraction.
- Batch processing.
- Explicit storage configuration.
- Explicit vision provider configuration.
- Custom extractor registration.
- Custom fallback registration.
- Custom OCR provider registration.

Keep the public API simple even if the internal architecture is sophisticated.

---

## 12. Naming Conventions and Coding Standards

Strict requirements:

1. Never start any user-defined function, method, or class name with an underscore.
2. Avoid names such as `_extract_text`, `_process_file`, `_handle_error`.
3. Use meaningful names such as:
   - `extract_document`
   - `process_pdf_document`
   - `validate_extraction_result`
   - `register_storage_provider`
   - `generate_markdown_output`
4. Use type hints.
5. Use descriptive variable names.
6. Follow PEP 8.
7. Add concise and meaningful docstrings to every public class and function.
8. Add comments only when they explain non-obvious logic.
9. Avoid unnecessarily long comments.
10. Avoid oversized classes and functions.
11. Follow SOLID principles where appropriate.
12. Avoid unnecessary abstractions and overengineering.

The no-leading-underscore naming rule applies to all user-defined code, including internal helpers. Third-party library APIs are exempt.

---

## 13. Recommended Architecture Principles

Follow these principles:

- Adapter Pattern for external providers.
- Strategy Pattern for extraction engines.
- Registry Pattern for dynamic provider registration.
- Dependency Injection for configuration and dependencies.
- Separation of Concerns.
- Single Responsibility Principle.
- Open/Closed Principle.

The core pipeline must not directly import individual cloud SDKs or vendor-specific AI SDKs.

Optional provider implementations should be loaded independently.

Adding a new cloud storage provider or AI endpoint should not require changing the core pipeline.

---

## 14. Suggested Folder Structure

Use a feature-based folder structure.

```text
universal-docling/
├── pyproject.toml
├── uv.lock
├── README.md
├── .env.example
│── .github/
│   └── workflows/  
|   └── docs/
|   └── templates/
├── src/
│   └── universal_docling/
│       ├── __init__.py
│       ├── client.py
│       ├── config.py
│       ├── models.py
│       ├── exceptions.py
│       │
│       ├── core/
│       │   ├── pipeline.py
│       │   ├── registry.py
│       │   ├── router.py
│       │   ├── validator.py
│       │   ├── quality_checker.py
│       │   └── markdown_writer.py
│       │
│       ├── formats/
│       │   ├── images/
│       │   ├── pdf/
│       │   ├── word/
│       │   ├── excel/
│       │   ├── powerpoint/
│       │   ├── text/
│       │   └── other/
│       │
│       ├── providers/
│       │   ├── base.py
│       │   ├── vision/
│       │   └── ocr/
│       │
│       ├── storage/
│       │   ├── base.py
│       │   ├── local.py
│       │   ├── gcs.py
│       │   ├── azure_blob.py
│       │   └── s3.py
│       │
│       ├── fallback/
│       │   ├── manager.py
│       │   └── strategies/
│       │
│       ├── observability/
│       │   ├── logging.py
│       │   ├── metrics.py
│       │   └── extraction_report.py
│       │
│       └── utils/
│           ├── file_detection.py
│           ├── hashing.py
│           └── mime_types.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── providers/
│   ├── storage/
│   └── sample_documents/
│
└── examples/
    ├── local_extraction.py
    ├── gcs_extraction.py
    ├── azure_extraction.py
    └── custom_endpoint.py
```

You may refine this structure if necessary, but maintain the architectural separation.

---

## 15. Testing Requirements

Implement tests for:

- Every supported format group.
- Docling extraction success.
- Docling extraction failure.
- Traditional fallback execution.
- OCR execution.
- Vision provider integration.
- Custom endpoint integration.
- Local filesystem extraction.
- Cloud storage adapters.
- Invalid configuration.
- Unsupported file formats.
- Corrupted files.
- Empty files.
- Large files.
- Duplicate filenames.
- Markdown output validation.
- Extraction quality validation.

Use mocks for external AI endpoints and cloud services in unit tests.

Integration tests should be independently configurable.

Do not require real cloud credentials or API keys to run the basic test suite.

---

## 16. Package Management and Installation

Use `uv` exclusively for project and dependency management.

Initialize the project with:

```bash
uv init --package universal-docling
```

Use:

```bash
uv add docling pydantic httpx
uv add --dev pytest pytest-cov ruff mypy
```

Organize cloud SDKs and optional OCR dependencies into extras.

The package must be installable using:

```bash
uv sync
```

It should also support installation as a reusable Python package in another project.

Prepare a clear README containing:

- Installation
- Supported formats
- Architecture overview
- Local extraction
- Cloud storage configuration
- Gemini configuration
- OpenAI configuration
- Custom endpoint configuration
- OCR configuration
- Fallback behavior
- API usage
- Troubleshooting

---

## 17. Implementation Strategy

Do not implement everything in one giant code-generation step.

Work incrementally.

### Phase 1: Foundation

- Initialize the uv project.
- Create the package structure.
- Define core models.
- Define configuration.
- Define exception hierarchy.
- Define adapter interfaces.
- Implement local file handling.

### Phase 2: Core Extraction

- Integrate Docling.
- Implement format detection.
- Implement image, PDF, Word, Excel, and PowerPoint extractors.
- Implement Markdown generation.

### Phase 3: Fallback Architecture

- Implement fallback manager.
- Integrate traditional extractors.
- Implement OCR fallbacks.
- Implement extraction validation.
- Implement content reconciliation.

### Phase 4: AI Provider Integration

- Define vision provider interface.
- Integrate Gemini.
- Integrate OpenAI.
- Implement generic OpenAI-compatible endpoint support.
- Implement custom endpoint adapter support.
- Add provider registration.

### Phase 5: Storage Integration

- Implement local filesystem.
- Implement GCS.
- Implement Azure Blob.
- Implement S3.
- Add custom storage adapter registration.

### Phase 6: Quality and Reliability

- Implement extraction quality reporting.
- Add error handling.
- Add logging and retry mechanisms.
- Add batch processing.
- Add tests.

### Phase 7: Packaging

- Finalize pyproject.toml.
- Validate installation.
- Write README.
- Prepare examples.
- Verify the package can be imported and used from another Python project.

---

## 18. Rules 

These are mandatory:

1. First analyze the requirements and propose the final architecture.
2. Explain the responsibilities of the main modules.
3. Identify architectural risks and dependencies.
4. Do not start generating the entire project immediately.
5. Implement one phase at a time.
6. Before moving to another phase, ensure the current phase works.
7. Never create placeholder implementations that pretend to work.
8. Never silently skip extraction failures.
9. Do not hardcode provider credentials.
10. Avoid unnecessary dependencies.
11. Never couple the core pipeline to a specific AI provider or storage vendor.
12. Maintain the no-leading-underscore naming convention.
13. Use `uv` for all dependency operations.
14. Keep comments concise and meaningful.
15. Do not create unnecessary documentation or output artifacts.
16. Do not generate extraction outputs in formats other than `.md`.
17. Keep the implementation maintainable and production-oriented.

## 19. Initial Deliverable

For your first response, DO NOT implement the codebase.

Instead, provide:

1. Proposed architecture.
2. Final folder structure.
3. Component responsibilities.
4. Provider adapter design.
5. Storage adapter design.
6. Extraction and fallback execution flow.
7. Content preservation and validation approach.
8. Dependency recommendations.
9. Potential technical limitations.
10. Phase-wise implementation plan.

Wait for my approval before implementing Phase 1.

The ultimate goal is to build a reusable, provider-agnostic, cloud-agnostic, extensible document extraction Python SDK with reliable Markdown output and robust fallback mechanisms.
