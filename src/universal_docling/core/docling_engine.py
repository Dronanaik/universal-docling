"""Encapsulated IBM Docling primary extraction engine wrapper."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from typing import Any

from universal_docling.config import ExtractionConfig
from universal_docling.exceptions import DocumentExtractionError, ExtractionTimeoutError
from universal_docling.models import (
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    FormatGroup,
)


def create_default_docling_converter() -> Any:
    """Instantiate IBM Docling's DocumentConverter lazily."""
    from docling.document_converter import DocumentConverter

    return DocumentConverter()


class DoclingEngine:
    """Primary extraction engine backed by IBM Docling."""

    def __init__(self, converter_factory: Callable[[], Any] | None = None) -> None:
        self.converter_factory = converter_factory or create_default_docling_converter
        self.cached_converter: Any | None = None

    def get_converter(self) -> Any:
        """Return a cached DocumentConverter instance, initializing it lazily."""
        if self.cached_converter is None:
            self.cached_converter = self.converter_factory()
        return self.cached_converter

    def convert_document(
        self, source: DocumentSource, config: ExtractionConfig
    ) -> ExtractionOutput:
        """Run IBM Docling conversion with timeout handling and normalize to ContentUnits."""
        timeout_seconds = config.extraction_timeout_seconds

        def execute_conversion() -> Any:
            converter = self.get_converter()
            return converter.convert(str(source.local_path))

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(execute_conversion)
            try:
                conversion_result = future.result(timeout=timeout_seconds)
            except FuturesTimeoutError as exc:
                raise ExtractionTimeoutError(
                    f"Docling conversion exceeded timeout of {timeout_seconds}s.",
                    filename=source.original_filename,
                    stage="docling",
                ) from exc
            except Exception as exc:
                raise DocumentExtractionError(
                    f"Docling conversion failed: {exc}",
                    filename=source.original_filename,
                    stage="docling",
                ) from exc

        return self.normalize_conversion_result(conversion_result, source)

    def normalize_conversion_result(
        self, conversion_result: Any, source: DocumentSource
    ) -> ExtractionOutput:
        """Translate a Docling ConversionResult into normalized ContentUnit objects."""
        document = getattr(conversion_result, "document", None)
        if document is None:
            raise DocumentExtractionError(
                "Docling returned no document object.",
                filename=source.original_filename,
                stage="docling",
            )

        unit_type = self.resolve_unit_type(source.format_group)
        units: list[ContentUnit] = []
        pages = getattr(document, "pages", None)
        expected_count: int | None = None

        if isinstance(pages, dict) and pages and source.format_group in (
            FormatGroup.PDF,
            FormatGroup.POWERPOINT,
        ):
            sorted_page_numbers = sorted(pages.keys())
            expected_count = len(sorted_page_numbers)
            for page_no in sorted_page_numbers:
                page_markdown = self.export_page_markdown(document, page_no)
                units.append(
                    ContentUnit(
                        unit_key=f"{unit_type}-{page_no}",
                        unit_type=unit_type,
                        unit_index=int(page_no),
                        title=f"{unit_type.capitalize()} {page_no}",
                        text=page_markdown,
                        engine_name="docling",
                    )
                )
        else:
            full_markdown = self.export_full_markdown(document)
            units.append(
                ContentUnit(
                    unit_key=f"{unit_type}-1",
                    unit_type=unit_type,
                    unit_index=1,
                    title=source.original_filename,
                    text=full_markdown,
                    engine_name="docling",
                )
            )

        return ExtractionOutput(
            units=units,
            engine_name="docling",
            expected_unit_count=expected_count,
        )

    def export_page_markdown(self, document: Any, page_no: int) -> str:
        """Export Markdown for a single page if supported, else return empty string."""
        export_fn = getattr(document, "export_to_markdown", None)
        if not callable(export_fn):
            return ""
        try:
            rendered = export_fn(page_no=page_no)
            return str(rendered) if rendered else ""
        except TypeError:
            rendered = export_fn()
            return str(rendered) if rendered else ""

    def export_full_markdown(self, document: Any) -> str:
        """Export full Markdown text from a Docling document."""
        export_fn = getattr(document, "export_to_markdown", None)
        if not callable(export_fn):
            return ""
        rendered = export_fn()
        return str(rendered) if rendered else ""

    def resolve_unit_type(self, format_group: FormatGroup | None) -> str:
        """Map FormatGroup to the canonical ContentUnit type name."""
        mapping = {
            FormatGroup.PDF: "page",
            FormatGroup.POWERPOINT: "slide",
            FormatGroup.EXCEL: "sheet",
            FormatGroup.IMAGE: "image",
            FormatGroup.WORD: "section",
            FormatGroup.TEXT: "section",
            FormatGroup.OTHER: "section",
        }
        if format_group is None:
            return "section"
        return mapping.get(format_group, "section")
