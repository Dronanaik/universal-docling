"""Traditional fallback strategies for Word documents (DOCX, DOC, ODT, RTF)."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import tempfile
from pathlib import Path

from universal_docling.config import ExtractionConfig
from universal_docling.exceptions import FallbackExtractionError
from universal_docling.models import (
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    TableData,
)


def extract_docx_path(docx_path: Path, filename: str, engine_name: str) -> ExtractionOutput:
    """Extract headings, paragraphs, and tables from a DOCX file using python-docx."""
    from docx import Document

    document = Document(str(docx_path))
    lines: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = (paragraph.style.name or "").lower() if paragraph.style else ""
        if style_name.startswith("heading "):
            level_token = style_name.replace("heading ", "").strip()
            level = int(level_token) if level_token.isdigit() else 2
            level = min(max(level, 1), 6)
            lines.append(f"{'#' * level} {text}")
        elif "list" in style_name:
            lines.append(f"- {text}")
        else:
            lines.append(text)

    tables: list[TableData] = []
    for table in document.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        non_empty = [row for row in rows if any(cell for cell in row)]
        if non_empty:
            tables.append(TableData(headers=non_empty[0], rows=non_empty[1:]))

    return ExtractionOutput(
        units=[
            ContentUnit(
                unit_key="section-1",
                unit_type="section",
                unit_index=1,
                title=filename,
                text="\n\n".join(lines),
                tables=tables,
                engine_name=engine_name,
            )
        ],
        engine_name=engine_name,
        expected_unit_count=1,
    )


class PythonDocxFallbackStrategy:
    """Fallback extractor for DOCX files using python-docx."""

    @property
    def strategy_name(self) -> str:
        return "python_docx"

    def is_available(self) -> bool:
        return importlib.util.find_spec("docx") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "python-docx is not installed. Install the 'office' extra.",
                filename=source.original_filename,
                stage="fallback:python_docx",
            )
        try:
            return extract_docx_path(
                docx_path=source.local_path,
                filename=source.original_filename,
                engine_name=self.strategy_name,
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"python-docx extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:python_docx",
            ) from exc


class LibreOfficeFallbackStrategy:
    """Fallback extractor that converts legacy Word formats to DOCX via LibreOffice."""

    @property
    def strategy_name(self) -> str:
        return "libreoffice"

    def is_available(self) -> bool:
        return (
            shutil.which("soffice") is not None
            and importlib.util.find_spec("docx") is not None
        )

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        soffice_bin = shutil.which("soffice")
        if soffice_bin is None:
            raise FallbackExtractionError(
                "LibreOffice ('soffice') is not installed for legacy Office conversion.",
                filename=source.original_filename,
                stage="fallback:libreoffice",
            )
        try:
            with tempfile.TemporaryDirectory(prefix="universal_docling_lo_") as temp_dir:
                subprocess.run(
                    [
                        soffice_bin,
                        "--headless",
                        "--convert-to",
                        "docx",
                        "--outdir",
                        temp_dir,
                        str(source.local_path),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=min(config.extraction_timeout_seconds, 120.0),
                )
                converted_files = list(Path(temp_dir).glob("*.docx"))
                if not converted_files:
                    raise FallbackExtractionError(
                        "LibreOffice conversion completed without producing a .docx output.",
                        filename=source.original_filename,
                        stage="fallback:libreoffice",
                    )
                return extract_docx_path(
                    docx_path=converted_files[0],
                    filename=source.original_filename,
                    engine_name=self.strategy_name,
                )
        except FallbackExtractionError:
            raise
        except Exception as exc:
            raise FallbackExtractionError(
                f"LibreOffice conversion failed: {exc}",
                filename=source.original_filename,
                stage="fallback:libreoffice",
            ) from exc
