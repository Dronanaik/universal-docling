"""Structured extraction quality report model."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ExtractionReport(BaseModel):
    """Structured internal report describing an extraction run and its quality."""

    original_filename: str
    file_format: str
    format_group: str | None = None
    source_provider: str
    primary_engine: str = "docling"
    fallback_engines_used: list[str] = Field(default_factory=list)
    section_engine_map: dict[str, str] = Field(default_factory=dict)
    expected_units: int | None = None
    processed_units: int = 0
    status: str = "failed"
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    processing_duration_seconds: float = 0.0
    quality_indicators: dict[str, Any] = Field(default_factory=dict)
