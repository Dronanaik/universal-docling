"""End-to-end document extraction pipeline."""

from __future__ import annotations

import logging
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from universal_docling.config import ExtractionConfig
from universal_docling.core.markdown_writer import MarkdownWriter
from universal_docling.core.registry import ProviderRegistry
from universal_docling.core.router import FormatRouter
from universal_docling.exceptions import (
    DocumentExtractionError,
    DocumentValidationError,
)
from universal_docling.models import (
    DocumentSource,
    ExtractionOutput,
    ExtractionResult,
    ExtractionStatus,
)
from universal_docling.observability.extraction_report import ExtractionReport
from universal_docling.observability.logging import get_logger, log_stage_event
from universal_docling.storage.local import LocalStorageProvider
from universal_docling.utils.hashing import compute_file_sha256


class ExtractionPipeline:
    """Orchestrates storage resolution, extraction, validation, fallback, and Markdown output."""

    def __init__(
        self,
        registry: ProviderRegistry,
        config: ExtractionConfig,
        markdown_writer: MarkdownWriter | None = None,
        validator: Any | None = None,
        fallback_manager: Any | None = None,
    ) -> None:
        self.registry = registry
        self.config = config
        self.router = FormatRouter(registry=registry)
        self.markdown_writer = markdown_writer or MarkdownWriter()
        self.validator = validator
        self.fallback_manager = fallback_manager
        self.logger = get_logger("core.pipeline")

    def resolve_document_source(
        self,
        source_uri: str,
        storage_provider_name: str | None = None,
    ) -> tuple[DocumentSource, Path | None]:
        """Resolve a storage URI into a normalized DocumentSource and optional temp directory."""
        provider = self.registry.resolve_storage_provider(
            source=source_uri, preferred_name=storage_provider_name
        )
        filename = provider.resolve_filename(source_uri)
        metadata = provider.get_metadata(source_uri)
        temp_dir: Path | None = None

        if isinstance(provider, LocalStorageProvider):
            local_path = provider.resolve_local_path(source_uri)
            is_temporary = False
        else:
            temp_dir = Path(tempfile.mkdtemp(prefix="universal_docling_"))
            local_path = provider.download_to_path(source_uri, temp_dir / filename)
            is_temporary = True

        size_bytes = metadata.size_bytes if metadata.size_bytes is not None else local_path.stat().st_size
        sha256_hash = compute_file_sha256(local_path) if size_bytes > 0 else None

        document_source = DocumentSource(
            source_uri=source_uri,
            local_path=local_path,
            original_filename=filename,
            storage_provider=provider.provider_name,
            size_bytes=size_bytes,
            sha256_hash=sha256_hash,
            content_type=metadata.content_type,
            is_temporary=is_temporary,
        )
        return document_source, temp_dir

    def extract_document(
        self,
        source: str,
        output_directory: str | Path | None = None,
        storage_provider_name: str | None = None,
    ) -> ExtractionResult:
        """Execute the full extraction pipeline for a single document source."""
        start_time = time.perf_counter()
        target_output_dir = Path(output_directory) if output_directory is not None else self.config.output_directory
        temp_dir: Path | None = None
        document_source: DocumentSource | None = None
        warnings: list[str] = []
        errors: list[str] = []
        fallback_engines_used: list[str] = []
        quality_indicators: dict[str, Any] = {}

        try:
            document_source, temp_dir = self.resolve_document_source(
                source_uri=source, storage_provider_name=storage_provider_name
            )
            log_stage_event(
                self.logger,
                logging.INFO,
                "Resolved document source",
                filename=document_source.original_filename,
                stage="storage",
                provider=document_source.storage_provider,
            )

            if document_source.size_bytes == 0:
                raise DocumentValidationError(
                    f"Input file '{document_source.original_filename}' is empty (0 bytes).",
                    filename=document_source.original_filename,
                    stage="validation",
                )

            document_source = self.router.resolve_source_format(document_source)
            extractor = self.router.select_extractor(document_source)

            primary_output: ExtractionOutput | None = None
            primary_error: Exception | None = None
            try:
                primary_output = extractor.extract(source=document_source, config=self.config)
            except DocumentExtractionError as exc:
                primary_error = exc
                errors.append(str(exc))
                log_stage_event(
                    self.logger,
                    logging.WARNING,
                    f"Primary extraction failed: {exc}",
                    filename=document_source.original_filename,
                    stage="primary_extraction",
                )

            final_output = primary_output
            validation_result = None

            if self.validator is not None and primary_output is not None:
                validation_result = self.validator.validate(document_source, primary_output, self.config)
                warnings.extend(validation_result.warnings)
                quality_indicators.update(validation_result.quality_indicators)

            should_invoke_fallback = (
                self.config.enable_fallback
                and self.config.fallback_config.enabled
                and self.fallback_manager is not None
                and (
                    primary_output is None
                    or (validation_result is not None and validation_result.needs_fallback)
                    or not any(unit.has_meaningful_content() for unit in primary_output.units)
                )
            )

            if should_invoke_fallback and self.fallback_manager is not None:
                fallback_outcome = self.fallback_manager.execute_fallback(
                    source=document_source,
                    primary_output=primary_output,
                    validation_result=validation_result,
                    config=self.config,
                )
                final_output = fallback_outcome.output
                fallback_engines_used.extend(fallback_outcome.engines_used)
                warnings.extend(fallback_outcome.warnings)
                errors.extend(fallback_outcome.errors)

            if final_output is None or not any(
                unit.has_meaningful_content() for unit in final_output.units
            ):
                if primary_error is not None and not fallback_engines_used:
                    raise primary_error
                raise DocumentValidationError(
                    f"No meaningful content could be extracted from '{document_source.original_filename}'.",
                    filename=document_source.original_filename,
                    stage="validation",
                )

            if self.validator is not None and fallback_engines_used:
                final_validation = self.validator.validate(document_source, final_output, self.config)
                quality_indicators.update(final_validation.quality_indicators)
                for warning in final_validation.warnings:
                    if warning not in warnings:
                        warnings.append(warning)

            output_path, markdown_content = self.markdown_writer.write_markdown_file(
                source=document_source,
                extraction_output=final_output,
                output_directory=target_output_dir,
                collision_policy=self.config.collision_policy,
            )

            status = self.determine_status(
                final_output=final_output,
                warnings=warnings,
                errors=errors,
            )
            duration = round(time.perf_counter() - start_time, 4)
            section_engine_map = {unit.unit_key: unit.engine_name for unit in final_output.units}

            report = ExtractionReport(
                original_filename=document_source.original_filename,
                file_format=document_source.detected_format.value,
                format_group=document_source.format_group.value if document_source.format_group else None,
                source_provider=document_source.storage_provider,
                primary_engine=final_output.engine_name if not fallback_engines_used else "docling",
                fallback_engines_used=fallback_engines_used,
                section_engine_map=section_engine_map,
                expected_units=final_output.expected_unit_count,
                processed_units=len(final_output.units),
                status=status.value,
                warnings=warnings,
                errors=errors,
                processing_duration_seconds=duration,
                quality_indicators=quality_indicators,
            )
            log_stage_event(
                self.logger,
                logging.INFO,
                f"Extraction completed with status={status.value}",
                filename=document_source.original_filename,
                stage="complete",
                duration_s=duration,
            )
            return ExtractionResult(
                status=status,
                output_path=output_path,
                markdown_content=markdown_content,
                extraction_report=report,
                errors=errors,
            )
        finally:
            if temp_dir is not None and temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)

    def determine_status(
        self,
        final_output: ExtractionOutput,
        warnings: list[str],
        errors: list[str],
    ) -> ExtractionStatus:
        """Classify extraction outcome as SUCCESS or PARTIAL_SUCCESS."""
        expected = final_output.expected_unit_count
        processed = len([u for u in final_output.units if u.has_meaningful_content()])
        if expected is not None and processed < expected:
            return ExtractionStatus.PARTIAL_SUCCESS
        if errors or warnings:
            return ExtractionStatus.PARTIAL_SUCCESS
        return ExtractionStatus.SUCCESS
