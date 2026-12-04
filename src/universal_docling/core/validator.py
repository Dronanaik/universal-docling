"""Format-aware structural and content-quality validator."""

from __future__ import annotations

from universal_docling.config import ExtractionConfig
from universal_docling.core.quality_checker import QualityChecker
from universal_docling.models import (
    DocumentSource,
    ExtractionOutput,
    FormatGroup,
    ValidationResult,
)


class ExtractionValidator:
    """Validates extraction completeness and signals when fallbacks are needed."""

    def __init__(self, quality_checker: QualityChecker | None = None) -> None:
        self.quality_checker = quality_checker or QualityChecker()

    def validate(
        self,
        source: DocumentSource,
        output: ExtractionOutput,
        config: ExtractionConfig,
    ) -> ValidationResult:
        """Validate extracted units against source structure and quality thresholds."""
        inspected_count = self.quality_checker.inspect_expected_unit_count(source)
        expected_count = inspected_count or output.expected_unit_count
        if expected_count is not None and output.expected_unit_count is None:
            output.expected_unit_count = expected_count

        warnings: list[str] = list(output.warnings)
        missing_keys: list[str] = []
        low_quality_keys: list[str] = []
        scanned_keys: list[str] = []

        if not output.units:
            warnings.append("Primary extraction produced zero content units.")
            indicators = self.quality_checker.compute_quality_indicators(output, expected_count)
            return ValidationResult(
                is_valid=False,
                needs_fallback=True,
                warnings=warnings,
                quality_indicators=indicators,
            )

        min_chars = config.fallback_config.min_chars_per_page
        for unit in output.units:
            text_length = len(unit.text.strip())
            if not unit.has_meaningful_content():
                missing_keys.append(unit.unit_key)
                if source.format_group == FormatGroup.PDF:
                    scanned_keys.append(unit.unit_key)
                warnings.append(f"Unit '{unit.unit_key}' has no extracted content.")
            elif (
                source.format_group == FormatGroup.PDF
                and text_length < min_chars
                and not unit.tables
                and not unit.visual_descriptions
            ):
                low_quality_keys.append(unit.unit_key)
                scanned_keys.append(unit.unit_key)
                warnings.append(
                    f"Unit '{unit.unit_key}' has suspiciously low text ({text_length} chars); "
                    "possible scanned page."
                )

        if expected_count is not None and len(output.units) < expected_count:
            unit_prefix = self.resolve_unit_prefix(source.format_group)
            existing_indices = {unit.unit_index for unit in output.units}
            for index in range(1, expected_count + 1):
                if index not in existing_indices:
                    missing_keys.append(f"{unit_prefix}-{index}")
            warnings.append(
                f"Expected {expected_count} units for '{source.original_filename}', "
                f"but only {len(output.units)} were extracted."
            )

        needs_fallback = bool(missing_keys or low_quality_keys)
        indicators = self.quality_checker.compute_quality_indicators(output, expected_count)
        return ValidationResult(
            is_valid=not needs_fallback,
            needs_fallback=needs_fallback,
            missing_unit_keys=missing_keys,
            low_quality_unit_keys=low_quality_keys,
            scanned_unit_keys=scanned_keys,
            warnings=warnings,
            quality_indicators=indicators,
        )

    def resolve_unit_prefix(self, format_group: FormatGroup | None) -> str:
        """Return the canonical unit key prefix for a FormatGroup."""
        mapping = {
            FormatGroup.PDF: "page",
            FormatGroup.POWERPOINT: "slide",
            FormatGroup.EXCEL: "sheet",
            FormatGroup.IMAGE: "image",
        }
        if format_group is None:
            return "section"
        return mapping.get(format_group, "section")
