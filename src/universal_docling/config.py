"""Configuration models and environment variable resolution for universal-docling."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, SecretStr, field_validator

from universal_docling.exceptions import ProviderConfigurationError
from universal_docling.models import CollisionPolicy

ENV_VAR_PATTERN = re.compile(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)\}$")


def resolve_env_value(raw_value: str | None, field_name: str = "value") -> str | None:
    """Resolve a `${ENV_VAR}` placeholder from the environment without logging secrets."""
    if raw_value is None:
        return None
    match = ENV_VAR_PATTERN.match(raw_value.strip())
    if not match:
        return raw_value
    env_var_name = match.group(1)
    resolved = os.environ.get(env_var_name)
    if resolved is None or not resolved.strip():
        raise ProviderConfigurationError(
            f"Environment variable '{env_var_name}' required for '{field_name}' is not set.",
            stage="configuration",
        )
    return resolved


def default_fallback_priorities() -> dict[str, list[str]]:
    """Return default format-aware fallback engine priority lists."""
    return {
        "pdf": ["pymupdf", "pdfplumber", "pypdf", "ocr"],
        "image": ["tesseract", "rapidocr", "easyocr", "vision"],
        "word": ["python_docx", "libreoffice"],
        "excel": ["openpyxl", "pandas"],
        "powerpoint": ["python_pptx", "ocr"],
        "text": ["stdlib_text", "beautifulsoup"],
        "other": ["stdlib_text"],
    }


class RetryConfig(BaseModel):
    """Retry and exponential backoff settings for external calls."""

    max_attempts: int = Field(default=3, ge=1, le=10)
    initial_delay_seconds: float = Field(default=1.0, gt=0.0)
    backoff_multiplier: float = Field(default=2.0, ge=1.0)
    max_delay_seconds: float = Field(default=30.0, gt=0.0)


class VisionProviderConfig(BaseModel):
    """Configuration for an AI vision provider adapter."""

    provider: str = "openai_compatible"
    base_url: str | None = None
    api_key: SecretStr | None = None
    model: str = ""
    auth_method: str = "bearer"
    api_key_header: str = "Authorization"
    headers: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: float = Field(default=120.0, gt=0.0)
    retry: RetryConfig = Field(default_factory=RetryConfig)
    extra_params: dict[str, Any] = Field(default_factory=dict)

    @field_validator("auth_method")
    @classmethod
    def validate_auth_method(cls, value: str) -> str:
        allowed = {"bearer", "api_key_header", "query_param", "basic", "none"}
        normalized = value.lower().strip()
        if normalized not in allowed:
            raise ValueError(f"Unsupported auth_method '{value}'. Expected one of {sorted(allowed)}.")
        return normalized

    def resolve_api_key(self) -> str | None:
        """Resolve the API key, expanding `${ENV_VAR}` placeholders if present."""
        if self.api_key is None:
            return None
        return resolve_env_value(self.api_key.get_secret_value(), field_name="vision.api_key")


class OcrConfig(BaseModel):
    """Configuration for OCR engines."""

    enabled: bool = True
    primary_engine: str = "tesseract"
    fallback_order: list[str] = Field(
        default_factory=lambda: ["tesseract", "rapidocr", "easyocr"]
    )
    languages: list[str] = Field(default_factory=lambda: ["en"])
    min_confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class FallbackConfig(BaseModel):
    """Configuration for the centralized format-aware fallback manager."""

    enabled: bool = True
    priorities: dict[str, list[str]] = Field(default_factory=default_fallback_priorities)
    min_chars_per_page: int = Field(default=25, ge=0)
    enable_reconciliation: bool = True


class StorageConfig(BaseModel):
    """Configuration for storage adapters."""

    allow_http_sources: bool = False
    allowed_http_hosts: list[str] = Field(default_factory=list)
    http_timeout_seconds: float = Field(default=60.0, gt=0.0)
    retry: RetryConfig = Field(default_factory=RetryConfig)


class ExtractionConfig(BaseModel):
    """Top-level configuration for DocumentClient and ExtractionPipeline."""

    output_directory: Path = Field(default_factory=lambda: Path("./output"))
    collision_policy: CollisionPolicy = CollisionPolicy.FAIL
    enable_ocr: bool = True
    enable_vision: bool = False
    enable_fallback: bool = True
    extraction_timeout_seconds: float = Field(default=300.0, gt=0.0)
    vision_config: VisionProviderConfig | None = None
    ocr_config: OcrConfig = Field(default_factory=OcrConfig)
    fallback_config: FallbackConfig = Field(default_factory=FallbackConfig)
    storage_config: StorageConfig = Field(default_factory=StorageConfig)
    max_workers: int = Field(default=4, ge=1, le=32)
    log_level: str = "INFO"

    @field_validator("output_directory", mode="before")
    @classmethod
    def coerce_output_directory(cls, value: str | Path) -> Path:
        return Path(value)

    @field_validator("vision_config", mode="before")
    @classmethod
    def coerce_vision_config(
        cls, value: VisionProviderConfig | dict[str, Any] | None
    ) -> VisionProviderConfig | None:
        if value is None or isinstance(value, VisionProviderConfig):
            return value
        normalized = dict(value)
        if "timeout" in normalized and "timeout_seconds" not in normalized:
            normalized["timeout_seconds"] = normalized.pop("timeout")
        return VisionProviderConfig.model_validate(normalized)
