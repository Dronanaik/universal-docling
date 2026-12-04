"""Unit tests for Phase 3: fallback manager, traditional extractors, OCR, validation, reconciliation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import openpyxl
import pytest
from docx import Document as DocxDocument
from pptx import Presentation

from universal_docling import (
    ContentUnit,
    DocumentClient,
    DocumentExtractionError,
    ExtractionConfig,
    ExtractionOutput,
    ExtractionStatus,
    FallbackConfig,
    OcrRequest,
    OcrResponse,
)
from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.models import DocumentSource


class FailingConverter:
    """Docling test double that always raises an error to force fallback."""

    def convert(self, source_path: str) -> Any:
        raise RuntimeError("Simulated Docling failure")


class PartialPdfConverter:
    """Docling test double returning page 1 with good text and page 2 empty."""

    def convert(self, source_path: str) -> Any:
        class PartialDoc:
            def __init__(self) -> None:
                self.pages = {1: object(), 2: object()}

            def export_to_markdown(self, page_no: int | None = None) -> str:
                if page_no == 1:
                    return "Page 1 complete financial summary with plenty of valid text."
                return ""

        class Result:
            document = PartialDoc()

        return Result()


class FakePdfFallbackStrategy:
    """Custom PDF fallback returning both pages to test unit-level reconciliation."""

    @property
    def strategy_name(self) -> str:
        return "custom_pdf_fallback"

    def is_available(self) -> bool:
        return True

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        return ExtractionOutput(
            engine_name="custom_pdf_fallback",
            expected_unit_count=2,
            units=[
                ContentUnit(
                    unit_key="page-1",
                    unit_type="page",
                    unit_index=1,
                    title="Page 1",
                    text="Fallback page 1 text that should NOT overwrite good Docling page 1.",
                    engine_name="custom_pdf_fallback",
                ),
                ContentUnit(
                    unit_key="page-2",
                    unit_type="page",
                    unit_index=2,
                    title="Page 2",
                    text="Recovered page 2 scanned text with sufficient detail for validation.",
                    engine_name="custom_pdf_fallback",
                ),
            ],
        )


class MockOcrProvider:
    """In-memory OCR provider test double."""

    @property
    def provider_name(self) -> str:
        return "mock_ocr"

    def is_available(self) -> bool:
        return True

    def extract_text(self, request: OcrRequest) -> OcrResponse:
        return OcrResponse(
            provider_name="mock_ocr",
            text="Scanned invoice total: $450.00",
            confidence=0.96,
        )


def test_docx_fallback_preserves_headings_and_tables(tmp_path: Path) -> None:
    docx_path = tmp_path / "contract.docx"
    doc = DocxDocument()
    doc.add_heading("Master Services Agreement", level=1)
    doc.add_paragraph("This agreement governs the delivery of services.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Role"
    table.cell(0, 1).text = "Rate"
    table.cell(1, 0).text = "Engineer"
    table.cell(1, 1).text = "$150/hr"
    doc.save(str(docx_path))

    client = DocumentClient(
        config=ExtractionConfig(output_directory=tmp_path / "out"),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    result = client.extract(docx_path)
    assert result.status == ExtractionStatus.PARTIAL_SUCCESS
    assert result.output_path == tmp_path / "out" / "contract.md"
    assert "# Master Services Agreement" in result.markdown_content
    assert "| Role | Rate |" in result.markdown_content
    assert "python_docx" in result.extraction_report.fallback_engines_used


def test_excel_fallback_preserves_hidden_sheets_formulas_and_merged_cells(tmp_path: Path) -> None:
    xlsx_path = tmp_path / "budget.xlsx"
    workbook = openpyxl.Workbook()
    sheet1 = workbook.active
    assert sheet1 is not None
    sheet1.title = "Budget"
    sheet1["A1"] = "Item"
    sheet1["B1"] = "Amount"
    sheet1["A2"] = "Compute"
    sheet1["B2"] = "=100+250"
    sheet1.merge_cells("A3:B3")
    sheet1["A3"] = "Approved"

    hidden_sheet = workbook.create_sheet(title="InternalNotes")
    hidden_sheet.sheet_state = "hidden"
    hidden_sheet["A1"] = "Note"
    hidden_sheet["A2"] = "Confidential reserve"
    workbook.save(xlsx_path)

    client = DocumentClient(
        config=ExtractionConfig(output_directory=tmp_path / "out"),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    result = client.extract(xlsx_path)
    assert result.output_path == tmp_path / "out" / "budget.md"
    assert "## Sheet: Budget" in result.markdown_content
    assert "=100+250" in result.markdown_content
    assert "## Sheet: InternalNotes (Hidden)" in result.markdown_content
    assert "Confidential reserve" in result.markdown_content
    assert "openpyxl" in result.extraction_report.fallback_engines_used


def test_pptx_fallback_preserves_slides_tables_and_speaker_notes(tmp_path: Path) -> None:
    pptx_path = tmp_path / "roadmap.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "Q1 Architecture"
    slide.placeholders[1].text = "Provider-agnostic design"
    slide.notes_slide.notes_text_frame.text = "Emphasize zero cloud lock-in."
    presentation.save(str(pptx_path))

    client = DocumentClient(
        config=ExtractionConfig(output_directory=tmp_path / "out"),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    result = client.extract(pptx_path)
    assert result.output_path == tmp_path / "out" / "roadmap.md"
    assert "## Slide 1: Q1 Architecture" in result.markdown_content
    assert "Provider-agnostic design" in result.markdown_content
    assert "Emphasize zero cloud lock-in." in result.markdown_content
    assert "python_pptx" in result.extraction_report.fallback_engines_used


def test_html_and_csv_fallbacks(tmp_path: Path) -> None:
    html_path = tmp_path / "page.html"
    html_path.write_text(
        "<html><body><h1>Release Notes</h1><p>Added fallback support.</p>"
        "<table><tr><th>Feature</th><th>Status</th></tr><tr><td>OCR</td><td>Ready</td></tr></table>"
        "</body></html>",
        encoding="utf-8",
    )
    csv_path = tmp_path / "metrics.csv"
    csv_path.write_text("metric,value\nlatency_ms,42\n", encoding="utf-8")

    client = DocumentClient(
        config=ExtractionConfig(
            output_directory=tmp_path / "out",
            fallback_config=FallbackConfig(
                priorities={
                    "text": ["beautifulsoup", "stdlib_text"],
                    "excel": ["openpyxl", "pandas"],
                }
            ),
        ),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    html_res = client.extract(html_path)
    assert "# Release Notes" in html_res.markdown_content
    assert "| Feature | Status |" in html_res.markdown_content

    csv_res = client.extract(csv_path)
    assert "| metric | value |" in csv_res.markdown_content
    assert "pandas" in csv_res.extraction_report.fallback_engines_used


def test_pdf_partial_reconciliation_avoids_duplication(tmp_path: Path) -> None:
    pdf_path = tmp_path / "mixed.pdf"
    pdf_path.write_bytes(b"%PDF-1.7\nplaceholder")

    client = DocumentClient(
        config=ExtractionConfig(
            output_directory=tmp_path / "out",
            fallback_config=FallbackConfig(priorities={"pdf": ["custom_pdf_fallback"]}),
        ),
        docling_engine=DoclingEngine(converter_factory=PartialPdfConverter),
    )
    client.register_fallback_strategy("custom_pdf_fallback", FakePdfFallbackStrategy())

    result = client.extract(pdf_path)
    assert "Page 1 complete financial summary" in result.markdown_content
    assert "should NOT overwrite" not in result.markdown_content
    assert "Recovered page 2 scanned text" in result.markdown_content
    assert result.extraction_report.section_engine_map == {
        "page-1": "docling",
        "page-2": "custom_pdf_fallback",
    }


def test_image_ocr_fallback_with_custom_provider(tmp_path: Path) -> None:
    png_path = tmp_path / "receipt.png"
    png_path.write_bytes(b"\x89PNG\r\n\x1a\nfakebytes")

    client = DocumentClient(
        config=ExtractionConfig(
            output_directory=tmp_path / "out",
            fallback_config=FallbackConfig(priorities={"image": ["mock_ocr"]}),
        ),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    client.register_ocr_provider("mock_ocr", MockOcrProvider())
    from universal_docling.fallback.strategies import ImageOcrFallbackStrategy

    client.register_fallback_strategy(
        "mock_ocr", ImageOcrFallbackStrategy("mock_ocr", client.registry)
    )

    result = client.extract(png_path)
    assert "Scanned invoice total: $450.00" in result.markdown_content
    assert "ocr:mock_ocr" in result.extraction_report.fallback_engines_used


def test_disabled_fallback_propagates_primary_failure(tmp_path: Path) -> None:
    docx_path = tmp_path / "fail.docx"
    doc = DocxDocument()
    doc.add_paragraph("Hello")
    doc.save(str(docx_path))

    client = DocumentClient(
        config=ExtractionConfig(output_directory=tmp_path / "out", enable_fallback=False),
        docling_engine=DoclingEngine(converter_factory=FailingConverter),
    )
    with pytest.raises(DocumentExtractionError):
        client.extract(docx_path)
