"""Unit tests for Phase 2 core extraction: format detection, Docling engine, Markdown writer, client."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest

from universal_docling import (
    CollisionPolicy,
    ContentUnit,
    DocumentClient,
    DocumentFormat,
    DocumentValidationError,
    ExtractionConfig,
    ExtractionOutput,
    ExtractionStatus,
    ExtractionTimeoutError,
    FormatGroup,
    MarkdownGenerationError,
    TableData,
    UnsupportedFormatError,
    VisualDescription,
)
from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.core.markdown_writer import MarkdownWriter
from universal_docling.models import DocumentSource
from universal_docling.utils.file_detection import detect_document_format


class FakeDoclingDocument:
    """Test double mimicking Docling's Document interface."""

    def __init__(self, page_texts: dict[int, str] | None = None, full_text: str = "") -> None:
        self.pages = {page_no: object() for page_no in (page_texts or {})}
        self.page_texts = page_texts or {}
        self.full_text = full_text

    def export_to_markdown(self, page_no: int | None = None) -> str:
        if page_no is not None:
            return self.page_texts.get(page_no, "")
        return self.full_text


class FakeConversionResult:
    """Test double mimicking Docling's ConversionResult."""

    def __init__(self, document: Any) -> None:
        self.document = document


class FakeConverter:
    """Test double mimicking Docling's DocumentConverter."""

    def __init__(
        self,
        document: Any | None = None,
        error: Exception | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self.document = document
        self.error = error
        self.delay_seconds = delay_seconds

    def convert(self, source_path: str) -> Any:
        if self.delay_seconds > 0:
            time.sleep(self.delay_seconds)
        if self.error is not None:
            raise self.error
        return FakeConversionResult(self.document)


def test_format_detection_by_extension_and_magic_bytes(tmp_path: Path) -> None:
    pdf_file = tmp_path / "unknown_blob"
    pdf_file.write_bytes(b"%PDF-1.7\ncontent")
    detected, group = detect_document_format(pdf_file)
    assert detected == DocumentFormat.PDF
    assert group == FormatGroup.PDF

    png_file = tmp_path / "photo.png"
    png_file.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    detected_png, group_png = detect_document_format(png_file)
    assert detected_png == DocumentFormat.PNG
    assert group_png == FormatGroup.IMAGE

    weird_file = tmp_path / "archive.xyz123"
    weird_file.write_bytes(b"random binary")
    detected_unknown, group_unknown = detect_document_format(weird_file)
    assert detected_unknown == DocumentFormat.UNKNOWN
    assert group_unknown is None


def test_docling_engine_multipage_pdf_and_timeout(tmp_path: Path) -> None:
    pdf_path = tmp_path / "invoice.pdf"
    pdf_path.write_bytes(b"%PDF-1.7\n")
    source = DocumentSource(
        source_uri=str(pdf_path),
        local_path=pdf_path,
        original_filename="invoice.pdf",
        storage_provider="local",
        size_bytes=9,
        detected_format=DocumentFormat.PDF,
        format_group=FormatGroup.PDF,
    )

    doc = FakeDoclingDocument(page_texts={1: "Invoice Header", 2: "Line Items"})
    engine = DoclingEngine(converter_factory=lambda: FakeConverter(document=doc))
    output = engine.convert_document(source, ExtractionConfig())
    assert len(output.units) == 2
    assert output.units[0].unit_key == "page-1"
    assert output.units[1].text == "Line Items"

    slow_engine = DoclingEngine(converter_factory=lambda: FakeConverter(document=doc, delay_seconds=0.5))
    with pytest.raises(ExtractionTimeoutError):
        slow_engine.convert_document(source, ExtractionConfig(extraction_timeout_seconds=0.05))


def test_markdown_writer_structures_and_collision_policies(tmp_path: Path) -> None:
    writer = MarkdownWriter()
    source = DocumentSource(
        source_uri=str(tmp_path / "financial_report.xlsx"),
        local_path=tmp_path / "financial_report.xlsx",
        original_filename="financial_report.xlsx",
        storage_provider="local",
        size_bytes=100,
        detected_format=DocumentFormat.XLSX,
        format_group=FormatGroup.EXCEL,
    )
    output = ExtractionOutput(
        engine_name="docling",
        units=[
            ContentUnit(
                unit_key="sheet-1",
                unit_type="sheet",
                unit_index=1,
                title="Summary",
                tables=[TableData(headers=["Metric", "Value"], rows=[["Revenue", "$100"]])],
                visual_descriptions=[
                    VisualDescription(
                        label="Chart 1",
                        description="Revenue growth upward trend.",
                        provider_name="test_vision",
                    )
                ],
            ),
            ContentUnit(
                unit_key="sheet-2",
                unit_type="sheet",
                unit_index=2,
                title="Assumptions",
                is_hidden=True,
                text="Growth rate = 12%",
            ),
        ],
    )

    out_dir = tmp_path / "out"
    first_path, md = writer.write_markdown_file(source, output, out_dir, CollisionPolicy.FAIL)
    assert first_path.name == "financial_report.md"
    assert "## Sheet: Summary" in md
    assert "| Metric | Value |" in md
    assert "## Sheet: Assumptions (Hidden)" in md
    assert "### Visual Content (Chart 1)" in md

    with pytest.raises(MarkdownGenerationError):
        writer.write_markdown_file(source, output, out_dir, CollisionPolicy.FAIL)

    renamed_path, _ = writer.write_markdown_file(source, output, out_dir, CollisionPolicy.RENAME)
    assert renamed_path.name == "financial_report_1.md"

    overwritten_path, _ = writer.write_markdown_file(source, output, out_dir, CollisionPolicy.OVERWRITE)
    assert overwritten_path == first_path


def test_document_client_extract_txt_eml_and_mocked_pdf(tmp_path: Path) -> None:
    out_dir = tmp_path / "md_out"
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("Meeting notes for Q4.", encoding="utf-8")

    eml_file = tmp_path / "update.eml"
    eml_file.write_text(
        "Subject: Weekly Update\nFrom: alice@example.com\nTo: bob@example.com\n\nAll systems green.",
        encoding="utf-8",
    )

    pdf_file = tmp_path / "report.pdf"
    pdf_file.write_bytes(b"%PDF-1.7\nplaceholder")

    doc = FakeDoclingDocument(
        page_texts={1: "Executive Summary: Quarterly revenue increased 18% year over year."}
    )
    engine = DoclingEngine(converter_factory=lambda: FakeConverter(document=doc))
    client = DocumentClient(
        config=ExtractionConfig(output_directory=out_dir),
        docling_engine=engine,
    )

    txt_result = client.extract(txt_file)
    assert txt_result.status == ExtractionStatus.SUCCESS
    assert txt_result.output_path == out_dir / "notes.md"
    assert "Meeting notes for Q4." in txt_result.markdown_content

    eml_result = client.extract(eml_file)
    assert eml_result.status == ExtractionStatus.SUCCESS
    assert "Weekly Update" in eml_result.markdown_content
    assert "All systems green." in eml_result.markdown_content

    pdf_result = client.extract(pdf_file)
    assert pdf_result.status == ExtractionStatus.SUCCESS
    assert pdf_result.output_path == out_dir / "report.md"
    assert "## Page 1" in pdf_result.markdown_content
    assert pdf_result.extraction_report.processed_units == 1


def test_document_client_rejects_empty_and_unsupported_files(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("", encoding="utf-8")

    unsupported_file = tmp_path / "binary.unknownext"
    unsupported_file.write_bytes(b"\x00\x01\x02\x03")

    client = DocumentClient(config=ExtractionConfig(output_directory=tmp_path / "out"))

    with pytest.raises(DocumentValidationError):
        client.extract(empty_file)

    with pytest.raises(UnsupportedFormatError):
        client.extract(unsupported_file)
