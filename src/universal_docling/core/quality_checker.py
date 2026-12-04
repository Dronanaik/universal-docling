"""Quality metrics and structural inspection helpers for extracted documents."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from universal_docling.models import (
    DocumentFormat,
    DocumentSource,
    ExtractionOutput,
    FormatGroup,
)
from universal_docling.observability.logging import get_logger

QUALITY_LOGGER = get_logger("core.quality_checker")


class QualityChecker:
    """Computes extraction quality indicators and inspects source structural counts."""

    def inspect_expected_unit_count(self, source: DocumentSource) -> int | None:
        """Inspect the source file to estimate expected pages, sheets, or slides."""
        if source.format_group == FormatGroup.PDF:
            return self.count_pdf_pages(source.local_path)
        if source.detected_format == DocumentFormat.XLSX:
            return self.count_xlsx_sheets(source.local_path)
        if source.detected_format == DocumentFormat.PPTX:
            return self.count_pptx_slides(source.local_path)
        if source.format_group == FormatGroup.IMAGE:
            return 1
        return None

    def count_pdf_pages(self, file_path: Path) -> int | None:
        """Count pages in a PDF using available lightweight PDF libraries."""
        if importlib.util.find_spec("fitz") is not None:
            try:
                import fitz

                with fitz.open(file_path) as pdf_doc:
                    return len(pdf_doc)
            except (OSError, RuntimeError, ValueError) as exc:
                QUALITY_LOGGER.debug("PyMuPDF page count failed for %s: %s", file_path.name, exc)
        if importlib.util.find_spec("pypdf") is not None:
            try:
                from pypdf import PdfReader

                return len(PdfReader(str(file_path)).pages)
            except (OSError, RuntimeError, ValueError) as exc:
                QUALITY_LOGGER.debug("pypdf page count failed for %s: %s", file_path.name, exc)
        if importlib.util.find_spec("pypdfium2") is not None:
            try:
                import pypdfium2

                pdf = pypdfium2.PdfDocument(str(file_path))
                count = len(pdf)
                pdf.close()
                return count
            except (OSError, RuntimeError, ValueError) as exc:
                QUALITY_LOGGER.debug("pypdfium2 page count failed for %s: %s", file_path.name, exc)
        return None

    def count_xlsx_sheets(self, file_path: Path) -> int | None:
        """Count all worksheets (including hidden sheets) in an XLSX workbook."""
        if importlib.util.find_spec("openpyxl") is None:
            return None
        try:
            import openpyxl

            workbook = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            count = len(workbook.sheetnames)
            workbook.close()
            return count
        except (OSError, RuntimeError, ValueError, KeyError) as exc:
            QUALITY_LOGGER.debug("openpyxl sheet count failed for %s: %s", file_path.name, exc)
            return None

    def count_pptx_slides(self, file_path: Path) -> int | None:
        """Count slides in a PPTX presentation."""
        if importlib.util.find_spec("pptx") is None:
            return None
        try:
            from pptx import Presentation

            presentation = Presentation(str(file_path))
            return len(presentation.slides)
        except (OSError, RuntimeError, ValueError, KeyError) as exc:
            QUALITY_LOGGER.debug("python-pptx slide count failed for %s: %s", file_path.name, exc)
            return None

    def compute_quality_indicators(
        self,
        output: ExtractionOutput,
        expected_units: int | None,
    ) -> dict[str, Any]:
        """Calculate summary quality metrics for the extraction report."""
        total_units = len(output.units)
        populated_units = sum(1 for unit in output.units if unit.has_meaningful_content())
        total_chars = sum(len(unit.text.strip()) for unit in output.units)
        total_tables = sum(len(unit.tables) for unit in output.units)
        total_visuals = sum(len(unit.visual_descriptions) for unit in output.units)

        denominator = expected_units if expected_units and expected_units > 0 else max(total_units, 1)
        coverage_ratio = round(min(populated_units / denominator, 1.0), 4)

        return {
            "expected_units": expected_units,
            "processed_units": total_units,
            "populated_units": populated_units,
            "empty_units": total_units - populated_units,
            "total_characters": total_chars,
            "average_characters_per_unit": round(total_chars / max(total_units, 1), 2),
            "total_tables": total_tables,
            "total_visual_descriptions": total_visuals,
            "unit_coverage_ratio": coverage_ratio,
        }
