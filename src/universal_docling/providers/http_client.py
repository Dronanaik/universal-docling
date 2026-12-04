"""Shared httpx client with timeouts and exponential backoff retries."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from universal_docling.config import RetryConfig
from universal_docling.exceptions import ExtractionTimeoutError, VisionProviderError
from universal_docling.observability.logging import get_logger, log_stage_event

RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})


class RetryingHttpClient:
    """Thin httpx wrapper providing timeout enforcement and exponential backoff retries."""

    def __init__(
        self,
        timeout_seconds: float = 120.0,
        retry_config: RetryConfig | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.retry_config = retry_config or RetryConfig()
        self.transport = transport
        self.logger = get_logger("providers.http_client")

    def compute_backoff_delay(self, attempt_index: int) -> float:
        """Compute bounded exponential backoff delay in seconds for a 1-based attempt."""
        raw_delay = self.retry_config.initial_delay_seconds * (
            self.retry_config.backoff_multiplier ** max(attempt_index - 1, 0)
        )
        return min(raw_delay, self.retry_config.max_delay_seconds)

    def send_json_post(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
        filename: str | None = None,
        stage: str = "vision",
    ) -> dict[str, Any]:
        """POST a JSON payload with retries and return the decoded JSON response."""
        last_error: Exception | None = None
        max_attempts = self.retry_config.max_attempts

        with httpx.Client(timeout=self.timeout_seconds, transport=self.transport) as client:
            for attempt in range(1, max_attempts + 1):
                try:
                    response = client.post(
                        url,
                        json=payload,
                        headers=headers or {},
                        params=params or {},
                    )
                    if response.status_code in RETRYABLE_STATUS_CODES and attempt < max_attempts:
                        delay = self.compute_backoff_delay(attempt)
                        log_stage_event(
                            self.logger,
                            logging.WARNING,
                            f"Transient HTTP {response.status_code}; retrying in {delay:.2f}s "
                            f"(attempt {attempt}/{max_attempts})",
                            filename=filename,
                            stage=stage,
                        )
                        time.sleep(delay)
                        continue
                    response.raise_for_status()
                    decoded = response.json()
                    if not isinstance(decoded, dict):
                        raise VisionProviderError(
                            f"Expected JSON object response from '{url}', got {type(decoded).__name__}.",
                            filename=filename,
                            stage=stage,
                        )
                    return decoded
                except httpx.TimeoutException as exc:
                    last_error = exc
                    if attempt < max_attempts:
                        time.sleep(self.compute_backoff_delay(attempt))
                        continue
                    raise ExtractionTimeoutError(
                        f"HTTP request to '{url}' timed out after {self.timeout_seconds}s.",
                        filename=filename,
                        stage=stage,
                    ) from exc
                except httpx.HTTPStatusError as exc:
                    raise VisionProviderError(
                        f"HTTP {exc.response.status_code} error from provider endpoint '{url}'.",
                        filename=filename,
                        stage=stage,
                    ) from exc
                except httpx.RequestError as exc:
                    last_error = exc
                    if attempt < max_attempts:
                        time.sleep(self.compute_backoff_delay(attempt))
                        continue
                    raise VisionProviderError(
                        f"Network error calling provider endpoint '{url}': {exc}",
                        filename=filename,
                        stage=stage,
                    ) from exc

        raise VisionProviderError(
            f"Provider request to '{url}' failed after {max_attempts} attempts.",
            filename=filename,
            stage=stage,
        ) from last_error
