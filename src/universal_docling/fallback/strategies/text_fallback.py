"""Fallback strategies for plain text, Markdown, HTML, and XML documents."""

from __future__ import annotations

import importlib.util

from universal_docling.config import ExtractionConfig
from universal_docling.exceptions import FallbackExtractionError
from universal_docling.formats.text.extractor import read_text_with_encoding_fallback
from universal_docling.models import (
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    TableData,
)


class StdlibTextFallbackStrategy:
    """Fallback plain-text/Markdown reader using Python's standard library."""

    @property
    def strategy_name(self) -> str:
        return "stdlib_text"

    def is_available(self) -> bool:
        return True

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        try:
            text_content = read_text_with_encoding_fallback(source)
            return ExtractionOutput(
                units=[
                    ContentUnit(
                        unit_key="section-1",
                        unit_type="section",
                        unit_index=1,
                        title=source.original_filename,
                        text=text_content,
                        engine_name=self.strategy_name,
                    )
                ],
                engine_name=self.strategy_name,
                expected_unit_count=1,
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"Standard text extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:stdlib_text",
            ) from exc


class BeautifulSoupHtmlFallbackStrategy:
    """Fallback HTML/XML extractor using BeautifulSoup."""

    @property
    def strategy_name(self) -> str:
        return "beautifulsoup"

    def is_available(self) -> bool:
        return importlib.util.find_spec("bs4") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "beautifulsoup4 is not installed. Install the 'html' extra.",
                filename=source.original_filename,
                stage="fallback:beautifulsoup",
            )
        try:
            from bs4 import BeautifulSoup

            raw_text = read_text_with_encoding_fallback(source)
            soup = BeautifulSoup(raw_text, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()

            tables: list[TableData] = []
            for table_tag in soup.find_all("table"):
                rows: list[list[str]] = []
                for tr in table_tag.find_all("tr"):
                    cells = [cell.get_text(" ", strip=True) for cell in tr.find_all(["th", "td"])]
                    if any(cells):
                        rows.append(cells)
                if rows:
                    tables.append(TableData(headers=rows[0], rows=rows[1:]))
                table_tag.decompose()

            lines: list[str] = []
            for element in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li"]):
                content = element.get_text(" ", strip=True)
                if not content:
                    continue
                if element.name.startswith("h") and element.name[1:].isdigit():
                    lines.append(f"{'#' * int(element.name[1:])} {content}")
                elif element.name == "li":
                    lines.append(f"- {content}")
                else:
                    lines.append(content)

            body_text = "\n\n".join(lines) if lines else soup.get_text("\n", strip=True)
            return ExtractionOutput(
                units=[
                    ContentUnit(
                        unit_key="section-1",
                        unit_type="section",
                        unit_index=1,
                        title=source.original_filename,
                        text=body_text,
                        tables=tables,
                        engine_name=self.strategy_name,
                    )
                ],
                engine_name=self.strategy_name,
                expected_unit_count=1,
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"BeautifulSoup HTML extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:beautifulsoup",
            ) from exc
