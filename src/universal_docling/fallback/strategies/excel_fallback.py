"""Traditional fallback strategies for Excel and CSV spreadsheets."""

from __future__ import annotations

import importlib.util
from typing import Any

from universal_docling.config import ExtractionConfig
from universal_docling.exceptions import FallbackExtractionError
from universal_docling.models import (
    ContentUnit,
    DocumentFormat,
    DocumentSource,
    ExtractionOutput,
    TableData,
)


def format_excel_cell(formula_val: Any, cached_val: Any) -> str:
    """Preserve formulas alongside their evaluated values when both are present."""
    if isinstance(formula_val, str) and formula_val.startswith("="):
        if cached_val is not None and str(cached_val).strip() != "":
            return f"{cached_val} [formula: {formula_val}]"
        return formula_val
    if cached_val is not None:
        return str(cached_val)
    if formula_val is not None:
        return str(formula_val)
    return ""


class OpenPyxlFallbackStrategy:
    """Fallback XLSX extractor preserving all sheets (including hidden), formulas, and merged cells."""

    @property
    def strategy_name(self) -> str:
        return "openpyxl"

    def is_available(self) -> bool:
        return importlib.util.find_spec("openpyxl") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "openpyxl is not installed. Install the 'office' extra.",
                filename=source.original_filename,
                stage="fallback:openpyxl",
            )
        if source.detected_format == DocumentFormat.CSV:
            raise FallbackExtractionError(
                "openpyxl does not handle CSV files directly; deferring to pandas.",
                filename=source.original_filename,
                stage="fallback:openpyxl",
            )
        try:
            import openpyxl

            formula_wb = openpyxl.load_workbook(source.local_path, data_only=False)
            value_wb = openpyxl.load_workbook(source.local_path, data_only=True)
            units: list[ContentUnit] = []
            try:
                for index, sheet_name in enumerate(formula_wb.sheetnames, start=1):
                    formula_sheet = formula_wb[sheet_name]
                    value_sheet = value_wb[sheet_name]
                    is_hidden = formula_sheet.sheet_state != "visible"

                    merged_lookup: dict[tuple[int, int], Any] = {}
                    for merged_range in formula_sheet.merged_cells.ranges:
                        top_left_val = value_sheet.cell(
                            merged_range.min_row, merged_range.min_col
                        ).value
                        for row_idx in range(merged_range.min_row, merged_range.max_row + 1):
                            for col_idx in range(merged_range.min_col, merged_range.max_col + 1):
                                if (row_idx, col_idx) != (
                                    merged_range.min_row,
                                    merged_range.min_col,
                                ):
                                    merged_lookup[(row_idx, col_idx)] = top_left_val

                    rows: list[list[str]] = []
                    max_row = formula_sheet.max_row or 0
                    max_col = formula_sheet.max_column or 0
                    for row_idx in range(1, max_row + 1):
                        row_cells: list[str] = []
                        for col_idx in range(1, max_col + 1):
                            f_val = formula_sheet.cell(row_idx, col_idx).value
                            v_val = value_sheet.cell(row_idx, col_idx).value
                            if f_val is None and v_val is None and (row_idx, col_idx) in merged_lookup:
                                v_val = merged_lookup[(row_idx, col_idx)]
                            row_cells.append(format_excel_cell(f_val, v_val))
                        if any(cell.strip() for cell in row_cells):
                            rows.append(row_cells)

                    tables = (
                        [TableData(headers=rows[0], rows=rows[1:])]
                        if rows
                        else []
                    )
                    units.append(
                        ContentUnit(
                            unit_key=f"sheet-{index}",
                            unit_type="sheet",
                            unit_index=index,
                            title=sheet_name,
                            tables=tables,
                            engine_name=self.strategy_name,
                            is_hidden=is_hidden,
                        )
                    )
            finally:
                formula_wb.close()
                value_wb.close()

            return ExtractionOutput(
                units=units,
                engine_name=self.strategy_name,
                expected_unit_count=len(units),
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"openpyxl extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:openpyxl",
            ) from exc


class PandasExcelFallbackStrategy:
    """Fallback spreadsheet/CSV extractor using pandas."""

    @property
    def strategy_name(self) -> str:
        return "pandas"

    def is_available(self) -> bool:
        return importlib.util.find_spec("pandas") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "pandas is not installed. Install the 'office' extra.",
                filename=source.original_filename,
                stage="fallback:pandas",
            )
        try:
            import pandas as pd

            units: list[ContentUnit] = []
            if source.detected_format == DocumentFormat.CSV:
                frame = pd.read_csv(source.local_path).fillna("")
                headers = [str(col) for col in frame.columns]
                rows = [[str(cell) for cell in row] for row in frame.values.tolist()]
                units.append(
                    ContentUnit(
                        unit_key="sheet-1",
                        unit_type="sheet",
                        unit_index=1,
                        title=source.original_filename,
                        tables=[TableData(headers=headers, rows=rows)] if headers else [],
                        engine_name=self.strategy_name,
                    )
                )
            else:
                sheets: dict[str, Any] = pd.read_excel(source.local_path, sheet_name=None)
                for index, (sheet_name, frame) in enumerate(sheets.items(), start=1):
                    cleaned = frame.fillna("")
                    headers = [str(col) for col in cleaned.columns]
                    rows = [[str(cell) for cell in row] for row in cleaned.values.tolist()]
                    units.append(
                        ContentUnit(
                            unit_key=f"sheet-{index}",
                            unit_type="sheet",
                            unit_index=index,
                            title=str(sheet_name),
                            tables=[TableData(headers=headers, rows=rows)] if headers else [],
                            engine_name=self.strategy_name,
                        )
                    )
            return ExtractionOutput(
                units=units,
                engine_name=self.strategy_name,
                expected_unit_count=len(units),
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"pandas extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:pandas",
            ) from exc
