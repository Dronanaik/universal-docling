"""Public DocumentClient API for universal-docling."""

from __future__ import annotations

import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from universal_docling.config import ExtractionConfig
from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.core.markdown_writer import MarkdownWriter
from universal_docling.core.pipeline import ExtractionPipeline
from universal_docling.core.registry import ProviderRegistry
from universal_docling.core.validator import ExtractionValidator
from universal_docling.exceptions import DocumentExtractionError
from universal_docling.fallback.manager import FallbackManager
from universal_docling.fallback.strategies import (
    BeautifulSoupHtmlFallbackStrategy,
    ImageOcrFallbackStrategy,
    ImageVisionFallbackStrategy,
    LibreOfficeFallbackStrategy,
    OpenPyxlFallbackStrategy,
    PandasExcelFallbackStrategy,
    PdfOcrFallbackStrategy,
    PdfPlumberFallbackStrategy,
    PyMuPdfFallbackStrategy,
    PyPdfFallbackStrategy,
    PythonDocxFallbackStrategy,
    PythonPptxFallbackStrategy,
    StdlibTextFallbackStrategy,
)
from universal_docling.formats.base import FormatExtractorStrategy
from universal_docling.formats.excel import ExcelFormatExtractor
from universal_docling.formats.images import ImageFormatExtractor
from universal_docling.formats.other import OtherFormatExtractor
from universal_docling.formats.pdf import PdfFormatExtractor
from universal_docling.formats.powerpoint import PowerPointFormatExtractor
from universal_docling.formats.text import TextFormatExtractor
from universal_docling.formats.word import WordFormatExtractor
from universal_docling.models import (
    BatchExtractionResult,
    ExtractionResult,
    ExtractionStatus,
    FormatGroup,
)
from universal_docling.observability.extraction_report import ExtractionReport
from universal_docling.observability.logging import configure_logging
from universal_docling.observability.metrics import BatchMetrics
from universal_docling.providers.base import OcrProvider, VisionProvider
from universal_docling.providers.ocr import (
    EasyOcrProvider,
    RapidOcrProvider,
    TesseractOcrProvider,
)
from universal_docling.providers.vision import create_vision_provider
from universal_docling.storage.azure_blob import AzureBlobStorageProvider
from universal_docling.storage.base import StorageProvider
from universal_docling.storage.gcs import GcsStorageProvider
from universal_docling.storage.http import HttpStorageProvider
from universal_docling.storage.local import LocalStorageProvider
from universal_docling.storage.s3 import S3StorageProvider


class DocumentClient:
    """High-level public client for provider-agnostic document extraction."""

    def __init__(
        self,
        config: ExtractionConfig | None = None,
        docling_engine: DoclingEngine | None = None,
        validator: Any | None = None,
        fallback_manager: Any | None = None,
    ) -> None:
        self.config = config or ExtractionConfig()
        configure_logging(level=self.config.log_level)
        self.registry = ProviderRegistry()
        self.docling_engine = docling_engine or DoclingEngine()
        self.register_default_components()
        self.pipeline = ExtractionPipeline(
            registry=self.registry,
            config=self.config,
            markdown_writer=MarkdownWriter(),
            validator=validator or ExtractionValidator(),
            fallback_manager=fallback_manager or FallbackManager(registry=self.registry),
        )

    def register_default_components(self) -> None:
        """Register default storage, OCR, format extractors, and fallback strategies."""
        self.registry.register_storage_provider("local", LocalStorageProvider())
        self.registry.register_storage_provider("gcs", GcsStorageProvider())
        self.registry.register_storage_provider("azure_blob", AzureBlobStorageProvider())
        self.registry.register_storage_provider("s3", S3StorageProvider())
        if self.config.storage_config.allow_http_sources:
            self.registry.register_storage_provider(
                "http", HttpStorageProvider(config=self.config.storage_config)
            )

        self.registry.register_ocr_provider("tesseract", TesseractOcrProvider())
        self.registry.register_ocr_provider("rapidocr", RapidOcrProvider())
        self.registry.register_ocr_provider("easyocr", EasyOcrProvider())

        if self.config.vision_config is not None:
            vision_provider = create_vision_provider(self.config.vision_config)
            self.registry.register_vision_provider(
                self.config.vision_config.provider, vision_provider
            )

        self.registry.register_format_extractor(
            FormatGroup.IMAGE, ImageFormatExtractor(self.docling_engine)
        )
        self.registry.register_format_extractor(
            FormatGroup.PDF, PdfFormatExtractor(self.docling_engine)
        )
        self.registry.register_format_extractor(
            FormatGroup.WORD, WordFormatExtractor(self.docling_engine)
        )
        self.registry.register_format_extractor(
            FormatGroup.EXCEL, ExcelFormatExtractor(self.docling_engine)
        )
        self.registry.register_format_extractor(
            FormatGroup.POWERPOINT, PowerPointFormatExtractor(self.docling_engine)
        )
        self.registry.register_format_extractor(
            FormatGroup.TEXT, TextFormatExtractor(self.docling_engine)
        )
        self.registry.register_format_extractor(
            FormatGroup.OTHER, OtherFormatExtractor(self.docling_engine)
        )

        self.registry.register_fallback_strategy("pymupdf", PyMuPdfFallbackStrategy())
        self.registry.register_fallback_strategy("pdfplumber", PdfPlumberFallbackStrategy())
        self.registry.register_fallback_strategy("pypdf", PyPdfFallbackStrategy())
        self.registry.register_fallback_strategy("ocr", PdfOcrFallbackStrategy(self.registry))
        self.registry.register_fallback_strategy(
            "tesseract", ImageOcrFallbackStrategy("tesseract", self.registry)
        )
        self.registry.register_fallback_strategy(
            "rapidocr", ImageOcrFallbackStrategy("rapidocr", self.registry)
        )
        self.registry.register_fallback_strategy(
            "easyocr", ImageOcrFallbackStrategy("easyocr", self.registry)
        )
        self.registry.register_fallback_strategy(
            "vision", ImageVisionFallbackStrategy(self.registry)
        )
        self.registry.register_fallback_strategy("python_docx", PythonDocxFallbackStrategy())
        self.registry.register_fallback_strategy("libreoffice", LibreOfficeFallbackStrategy())
        self.registry.register_fallback_strategy("openpyxl", OpenPyxlFallbackStrategy())
        self.registry.register_fallback_strategy("pandas", PandasExcelFallbackStrategy())
        self.registry.register_fallback_strategy(
            "python_pptx", PythonPptxFallbackStrategy(self.registry)
        )
        self.registry.register_fallback_strategy("stdlib_text", StdlibTextFallbackStrategy())
        self.registry.register_fallback_strategy(
            "beautifulsoup", BeautifulSoupHtmlFallbackStrategy()
        )

    def register_storage_provider(self, name: str, provider: StorageProvider) -> None:
        """Register a custom or cloud storage adapter."""
        self.registry.register_storage_provider(name=name, provider=provider)

    def register_vision_provider(self, name: str, provider: VisionProvider) -> None:
        """Register a custom AI vision provider adapter."""
        self.registry.register_vision_provider(name=name, provider=provider)

    def register_ocr_provider(self, name: str, provider: OcrProvider) -> None:
        """Register a custom OCR provider adapter."""
        self.registry.register_ocr_provider(name=name, provider=provider)

    def register_format_extractor(
        self, format_group: FormatGroup, extractor: FormatExtractorStrategy
    ) -> None:
        """Register or override a primary extractor for a FormatGroup."""
        self.registry.register_format_extractor(format_group=format_group, extractor=extractor)

    def register_fallback_strategy(self, name: str, strategy: Any) -> None:
        """Register a custom fallback extraction strategy."""
        self.registry.register_fallback_strategy(name=name, strategy=strategy)

    def extract(
        self,
        source: str | Path,
        output_directory: str | Path | None = None,
        storage_provider: str | None = None,
    ) -> ExtractionResult:
        """Extract a single document into a self-contained Markdown file."""
        return self.pipeline.extract_document(
            source=str(source),
            output_directory=output_directory,
            storage_provider_name=storage_provider,
        )

    def extract_many(
        self,
        sources: Iterable[str | Path],
        output_directory: str | Path | None = None,
        storage_provider: str | None = None,
    ) -> list[ExtractionResult]:
        """Extract multiple documents sequentially."""
        return [
            self.extract(
                source=item,
                output_directory=output_directory,
                storage_provider=storage_provider,
            )
            for item in sources
        ]

    def extract_batch(
        self,
        sources: Iterable[str | Path],
        output_directory: str | Path | None = None,
        storage_provider: str | None = None,
        continue_on_error: bool = True,
        max_workers: int | None = None,
    ) -> BatchExtractionResult:
        """Extract a batch of documents concurrently and return aggregated metrics."""
        source_list = [str(item) for item in sources]
        if not source_list:
            return BatchExtractionResult()

        start_time = time.perf_counter()
        worker_count = min(max_workers or self.config.max_workers, len(source_list))

        def process_single_source(item_source: str) -> ExtractionResult:
            try:
                return self.extract(
                    source=item_source,
                    output_directory=output_directory,
                    storage_provider=storage_provider,
                )
            except (DocumentExtractionError, OSError, ValueError) as exc:
                if not continue_on_error:
                    raise
                filename = Path(item_source).name or item_source
                return ExtractionResult(
                    status=ExtractionStatus.FAILED,
                    output_path=None,
                    markdown_content="",
                    extraction_report=ExtractionReport(
                        original_filename=filename,
                        file_format="unknown",
                        source_provider=storage_provider or "unknown",
                        status=ExtractionStatus.FAILED.value,
                        errors=[str(exc)],
                    ),
                    errors=[str(exc)],
                )

        if worker_count <= 1:
            results = [process_single_source(item) for item in source_list]
        else:
            with ThreadPoolExecutor(max_workers=worker_count) as executor:
                results = list(executor.map(process_single_source, source_list))

        total_duration = round(time.perf_counter() - start_time, 4)
        succeeded = sum(1 for r in results if r.status == ExtractionStatus.SUCCESS)
        partial = sum(1 for r in results if r.status == ExtractionStatus.PARTIAL_SUCCESS)
        failed = sum(1 for r in results if r.status == ExtractionStatus.FAILED)

        metrics = BatchMetrics(
            total_documents=len(results),
            succeeded=succeeded,
            partial_success=partial,
            failed=failed,
            total_duration_seconds=total_duration,
            average_duration_seconds=round(total_duration / len(results), 4),
        )
        return BatchExtractionResult(results=results, metrics=metrics)

    def extract_directory(
        self,
        directory: str | Path,
        output_directory: str | Path | None = None,
        recursive: bool = False,
        glob_pattern: str = "*",
        continue_on_error: bool = True,
    ) -> BatchExtractionResult:
        """Discover and extract all files in a local directory."""
        root_dir = Path(directory).expanduser().resolve()
        if not root_dir.is_dir():
            raise FileNotFoundError(f"Input directory does not exist: '{root_dir}'.")
        iterator = root_dir.rglob(glob_pattern) if recursive else root_dir.glob(glob_pattern)
        files = sorted(path for path in iterator if path.is_file())
        return self.extract_batch(
            sources=files,
            output_directory=output_directory,
            continue_on_error=continue_on_error,
        )
