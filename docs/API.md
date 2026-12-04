# Python SDK & API Reference

All public symbols are exported directly from the top-level `universal_docling` package.

---

## 1. `DocumentClient`

```python
from universal_docling import DocumentClient, ExtractionConfig
```

### Constructor

```python
DocumentClient(
    config: ExtractionConfig | None = None,
    docling_engine: DoclingEngine | None = None,
    validator: Any | None = None,
    fallback_manager: Any | None = None,
)
```

### Extraction Methods

| Method | Signature | Returns |
| :--- | :--- | :--- |
| `extract` | `extract(source: str \| Path, output_directory: str \| Path \| None = None, storage_provider: str \| None = None)` | `ExtractionResult` |
| `extract_many` | `extract_many(sources: Iterable[str \| Path], output_directory=None, storage_provider=None)` | `list[ExtractionResult]` |
| `extract_batch` | `extract_batch(sources: Iterable[str \| Path], output_directory=None, storage_provider=None, continue_on_error: bool = True, max_workers: int \| None = None)` | `BatchExtractionResult` |
| `extract_directory` | `extract_directory(directory: str \| Path, output_directory=None, recursive: bool = False, glob_pattern: str = "*", continue_on_error: bool = True)` | `BatchExtractionResult` |

### Dynamic Registration Methods

- `register_storage_provider(name: str, provider: StorageProvider) -> None`
- `register_vision_provider(name: str, provider: VisionProvider) -> None`
- `register_ocr_provider(name: str, provider: OcrProvider) -> None`
- `register_format_extractor(format_group: FormatGroup, extractor: FormatExtractorStrategy) -> None`
- `register_fallback_strategy(name: str, strategy: FallbackStrategy) -> None`

---

## 2. Configuration Models

### `ExtractionConfig`

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `output_directory` | `Path` | `Path("./output")` | Target directory for `.md` files |
| `collision_policy` | `CollisionPolicy` | `CollisionPolicy.FAIL` | `fail`, `rename`, or `overwrite` |
| `enable_ocr` | `bool` | `True` | Enable OCR fallback engines |
| `enable_vision` | `bool` | `False` | Enable AI vision provider enrichment/fallback |
| `enable_fallback` | `bool` | `True` | Enable `FallbackManager` |
| `extraction_timeout_seconds` | `float` | `300.0` | Timeout for primary Docling extraction |
| `vision_config` | `VisionProviderConfig \| dict \| None` | `None` | Vision provider settings |
| `ocr_config` | `OcrConfig` | `OcrConfig()` | OCR engine priority & language list |
| `fallback_config` | `FallbackConfig` | `FallbackConfig()` | Format priorities & `min_chars_per_page` |
| `storage_config` | `StorageConfig` | `StorageConfig()` | HTTP opt-in, host allowlist, HTTP timeout |
| `max_workers` | `int` | `4` | Concurrency limit for `extract_batch` |
| `log_level` | `str` | `"INFO"` | Package log level |

### `VisionProviderConfig`

Supports `provider`, `base_url`, `api_key` (`SecretStr`, expands `${ENV_VAR}`), `model`, `auth_method` (`bearer`, `api_key_header`, `query_param`, `basic`, `none`), `api_key_header`, `headers`, `timeout_seconds` (alias `timeout`), `retry` (`RetryConfig`), and `extra_params`.

---

## 3. Result & Domain Models

### `ExtractionResult`

- `status: ExtractionStatus` (`SUCCESS`, `PARTIAL_SUCCESS`, `FAILED`)
- `output_path: Path | None`
- `markdown_content: str`
- `extraction_report: ExtractionReport`
- `errors: list[str]`

### `ExtractionReport`

- `original_filename: str`
- `file_format: str`
- `format_group: str | None`
- `source_provider: str`
- `primary_engine: str`
- `fallback_engines_used: list[str]`
- `section_engine_map: dict[str, str]`
- `expected_units: int | None`
- `processed_units: int`
- `status: str`
- `warnings: list[str]`
- `errors: list[str]`
- `processing_duration_seconds: float`
- `quality_indicators: dict[str, Any]`

### `BatchExtractionResult` & `BatchMetrics`

- `results: list[ExtractionResult]`
- `metrics: BatchMetrics` (`total_documents`, `succeeded`, `partial_success`, `failed`, `total_duration_seconds`, `average_duration_seconds`)

---

## 4. Exception Hierarchy

All exceptions inherit from `DocumentExtractionError` (which attaches `filename` and `stage` context and preserves `__cause__`):

```text
DocumentExtractionError
├── UnsupportedFormatError
├── StorageProviderError
│   └── StorageAuthenticationError
├── ProviderConfigurationError
├── VisionProviderError
├── OcrExtractionError
├── FallbackExtractionError
├── MarkdownGenerationError
├── DocumentValidationError
└── ExtractionTimeoutError
```
