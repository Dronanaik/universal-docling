"""Centralized format-aware fallback manager with unit-level reconciliation."""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from universal_docling.config import ExtractionConfig
from universal_docling.core.registry import ProviderRegistry
from universal_docling.exceptions import DocumentExtractionError
from universal_docling.models import (
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    ValidationResult,
)
from universal_docling.observability.logging import get_logger, log_stage_event


@runtime_checkable
class FallbackStrategy(Protocol):
    """Contract implemented by all fallback extraction strategies."""

    @property
    def strategy_name(self) -> str:
        """Return the unique identifier for this fallback strategy."""
        ...

    def is_available(self) -> bool:
        """Return True if optional libraries/tools required by this strategy are present."""
        ...

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        """Execute fallback extraction and return normalized ContentUnits."""
        ...


class FallbackOutcome(BaseModel):
    """Combined output and telemetry returned by FallbackManager."""

    output: ExtractionOutput | None = None
    engines_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class FallbackManager:
    """Executes format-aware fallback chains and reconciles results without duplication."""

    def __init__(self, registry: ProviderRegistry) -> None:
        self.registry = registry
        self.logger = get_logger("fallback.manager")

    def execute_fallback(
        self,
        source: DocumentSource,
        primary_output: ExtractionOutput | None,
        validation_result: ValidationResult | None,
        config: ExtractionConfig,
    ) -> FallbackOutcome:
        """Run prioritized fallback strategies and reconcile missing or low-quality units."""
        format_key = source.format_group.value if source.format_group else "other"
        priority_list = config.fallback_config.priorities.get(format_key, [])

        current_output = primary_output
        engines_used: list[str] = []
        warnings: list[str] = []
        errors: list[str] = []

        target_unit_keys: set[str] = set()
        if validation_result is not None:
            target_unit_keys.update(validation_result.missing_unit_keys)
            target_unit_keys.update(validation_result.low_quality_unit_keys)
            target_unit_keys.update(validation_result.scanned_unit_keys)

        for strategy_name in priority_list:
            strategy = self.registry.get_fallback_strategy(strategy_name)
            if strategy is None:
                warnings.append(f"Configured fallback strategy '{strategy_name}' is not registered.")
                continue
            if not strategy.is_available():
                warnings.append(
                    f"Fallback strategy '{strategy_name}' is unavailable in this environment; skipping."
                )
                continue

            log_stage_event(
                self.logger,
                logging.INFO,
                f"Invoking fallback strategy '{strategy_name}'",
                filename=source.original_filename,
                stage=f"fallback:{strategy_name}",
            )
            try:
                fallback_output = strategy.extract(source=source, config=config)
            except (DocumentExtractionError, OSError, RuntimeError, ValueError) as exc:
                errors.append(f"Fallback '{strategy_name}' failed: {exc}")
                log_stage_event(
                    self.logger,
                    logging.WARNING,
                    f"Fallback strategy '{strategy_name}' failed: {exc}",
                    filename=source.original_filename,
                    stage=f"fallback:{strategy_name}",
                )
                continue

            engines_used.append(fallback_output.engine_name)
            warnings.extend(fallback_output.warnings)

            if current_output is None:
                current_output = fallback_output
            elif config.fallback_config.enable_reconciliation:
                current_output = self.reconcile_outputs(
                    base_output=current_output,
                    fallback_output=fallback_output,
                    target_unit_keys=target_unit_keys,
                    min_chars=config.fallback_config.min_chars_per_page,
                )
            else:
                current_output = fallback_output

            if self.is_reconciliation_complete(
                current_output=current_output,
                target_unit_keys=target_unit_keys,
                min_chars=config.fallback_config.min_chars_per_page,
            ):
                break

        return FallbackOutcome(
            output=current_output,
            engines_used=engines_used,
            warnings=warnings,
            errors=errors,
        )

    def reconcile_outputs(
        self,
        base_output: ExtractionOutput,
        fallback_output: ExtractionOutput,
        target_unit_keys: set[str],
        min_chars: int,
    ) -> ExtractionOutput:
        """Merge base and fallback outputs by unit_key without duplicating existing good content."""
        reconciled_map: dict[str, ContentUnit] = {
            unit.unit_key: unit.model_copy(deep=True) for unit in base_output.units
        }

        for candidate in fallback_output.units:
            existing = reconciled_map.get(candidate.unit_key)
            if existing is None:
                reconciled_map[candidate.unit_key] = candidate.model_copy(deep=True)
                continue

            should_replace = (
                not existing.has_meaningful_content()
                or candidate.unit_key in target_unit_keys
                or (
                    len(existing.text.strip()) < min_chars
                    and len(candidate.text.strip()) > len(existing.text.strip())
                )
            )
            if should_replace and candidate.has_meaningful_content():
                if existing.visual_descriptions and not candidate.visual_descriptions:
                    merged = candidate.model_copy(
                        update={"visual_descriptions": list(existing.visual_descriptions)}
                    )
                    reconciled_map[candidate.unit_key] = merged
                else:
                    reconciled_map[candidate.unit_key] = candidate.model_copy(deep=True)
            elif candidate.visual_descriptions and not existing.visual_descriptions:
                reconciled_map[candidate.unit_key] = existing.model_copy(
                    update={"visual_descriptions": list(candidate.visual_descriptions)}
                )

        sorted_units = sorted(reconciled_map.values(), key=lambda unit: unit.unit_index)
        expected_count = base_output.expected_unit_count or fallback_output.expected_unit_count
        return ExtractionOutput(
            units=sorted_units,
            engine_name=base_output.engine_name,
            expected_unit_count=expected_count,
            warnings=list(base_output.warnings),
            metadata={**base_output.metadata, **fallback_output.metadata},
        )

    def is_reconciliation_complete(
        self,
        current_output: ExtractionOutput | None,
        target_unit_keys: set[str],
        min_chars: int,
    ) -> bool:
        """Return True if all targeted units now contain meaningful content."""
        if current_output is None or not current_output.units:
            return False
        unit_map = {unit.unit_key: unit for unit in current_output.units}
        if target_unit_keys:
            for key in target_unit_keys:
                unit = unit_map.get(key)
                if unit is None or not unit.has_meaningful_content():
                    return False
                if not unit.tables and not unit.visual_descriptions and len(unit.text.strip()) < min_chars:
                    return False
            return True
        return all(unit.has_meaningful_content() for unit in current_output.units)
