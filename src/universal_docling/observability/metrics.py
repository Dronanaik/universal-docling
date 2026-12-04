"""Metrics models for single and batch extraction observability."""

from __future__ import annotations

from pydantic import BaseModel


class BatchMetrics(BaseModel):
    """Aggregated telemetry for a batch or directory extraction run."""

    total_documents: int = 0
    succeeded: int = 0
    partial_success: int = 0
    failed: int = 0
    total_duration_seconds: float = 0.0
    average_duration_seconds: float = 0.0
