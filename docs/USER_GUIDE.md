# User Guide & Walkthrough

This guide walks through every common workflow in `universal-docling`, from single-file local extraction to concurrent batch processing and custom adapter registration.

---

## 1. Single-File Extraction

```python
from universal_docling import DocumentClient, ExtractionConfig

config = ExtractionConfig(
    output_directory="./output",
    enable_ocr=True,
    enable_vision=False,
    enable_fallback=True,
)

client = DocumentClient(config=config)
result = client.extract(source="./documents/invoice.pdf")

print(result.status)             # ExtractionStatus.SUCCESS or PARTIAL_SUCCESS
print(result.output_path)        # PosixPath('output/invoice.md')
print(result.markdown_content)   # Full rendered Markdown string
print(result.extraction_report)  # Structured ExtractionReport
```

### Filename & Output Guarantees

- Every successfully processed document writes **exactly one `.md` file**.
- Original filenames are preserved:
  - `invoice.pdf` → `invoice.md`
  - `financial_report.xlsx` → `financial_report.md`
  - `scanned_document.png` → `scanned_document.md`
- No JSON, TXT, HTML, or image sidecar files are created on disk.

---

## 2. Duplicate Filename Collision Policies

`universal-docling` never silently overwrites an existing `.md` file by default. Configure `collision_policy` on `ExtractionConfig`:

| Policy | Behavior when `<stem>.md` already exists |
| :--- | :--- |
| `CollisionPolicy.FAIL` *(default)* | Raises `MarkdownGenerationError` |
| `CollisionPolicy.RENAME` | Writes `<stem>_1.md`, `<stem>_2.md`, ... |
| `CollisionPolicy.OVERWRITE` | Explicitly replaces `<stem>.md` |

```python
from universal_docling import CollisionPolicy, DocumentClient, ExtractionConfig

client = DocumentClient(
    config=ExtractionConfig(
        output_directory="./output",
        collision_policy=CollisionPolicy.RENAME,
    )
)
```

---

## 3. Multi-File, Batch & Directory Extraction

### Sequential Multi-File Extraction

```python
results = client.extract_many([
    "./documents/contract.docx",
    "./documents/budget.xlsx",
    "./documents/slides.pptx",
])
```

### Concurrent Batch Processing

`extract_batch()` uses a bounded thread pool (`max_workers`) and isolates per-file failures when `continue_on_error=True`, returning aggregated `BatchMetrics`:

```python
batch = client.extract_batch(
    sources=[
        "./documents/report.pdf",
        "gs://my-bucket/docs/summary.docx",
        "./documents/corrupted.xlsx",
    ],
    continue_on_error=True,
    max_workers=4,
)

print("Total:", batch.metrics.total_documents)
print("Succeeded:", batch.metrics.succeeded)
print("Partial:", batch.metrics.partial_success)
print("Failed:", batch.metrics.failed)
print("Duration (s):", batch.metrics.total_duration_seconds)

for item in batch.results:
    print(item.extraction_report.original_filename, "->", item.status.value)
```

### Directory Extraction

```python
dir_batch = client.extract_directory(
    directory="./documents",
    output_directory="./output",
    recursive=True,
    glob_pattern="*",
    continue_on_error=True,
)
```

---

## 4. Inspecting the Extraction Quality Report

Every `ExtractionResult` carries a structured `ExtractionReport` (also emitted in structured logs):

```python
report = result.extraction_report
print("File:", report.original_filename)
print("Format:", report.file_format, f"({report.format_group})")
print("Storage:", report.source_provider)
print("Primary engine:", report.primary_engine)
print("Fallbacks used:", report.fallback_engines_used)
print("Engine per section:", report.section_engine_map)
print("Units:", f"{report.processed_units}/{report.expected_units}")
print("Warnings:", report.warnings)
print("Quality indicators:", report.quality_indicators)
```

!!! note "Honest Quality Reporting"
    `universal-docling` never claims 100% extraction accuracy. Missing units, low text density, fallback invocations, and partial recoveries are always surfaced via `ExtractionStatus.PARTIAL_SUCCESS` and `report.warnings`.

---

## 5. Registering Custom Adapters at Runtime

You can extend `universal-docling` without modifying the core package:

```python
# Register a custom storage provider
client.register_storage_provider("sharepoint", MySharePointStorageProvider())

# Register a custom AI vision provider
client.register_vision_provider("internal_vl", MyCustomVisionProvider())

# Register a custom OCR engine
client.register_ocr_provider("paddle_ocr", MyPaddleOcrProvider())

# Override a primary format extractor
client.register_format_extractor(FormatGroup.PDF, MyCustomPdfExtractor())

# Register a custom fallback strategy
client.register_fallback_strategy("my_pdf_fallback", MyCustomPdfFallback())
```

See [AI Vision & OCR Providers](AI_PROVIDERS.md) and [Cloud & Local Storage](STORAGE_PROVIDERS.md) for full adapter implementations.
