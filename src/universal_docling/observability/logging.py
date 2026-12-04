"""Structured logging with secret redaction for universal-docling."""

from __future__ import annotations

import logging
import re
from typing import Any

SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(
        r"((?:api[_-]?key|token|secret|password|authorization)\s*[=:]\s*['\"]?)([^\s'\",;]+)",
        re.IGNORECASE,
    ),
    re.compile(r"(sk-[A-Za-z0-9]{12,})"),
    re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"),
)


def redact_sensitive_text(text: str) -> str:
    """Replace potential API keys, tokens, and credentials with a redacted marker."""
    sanitized = text
    for pattern in SECRET_PATTERNS:
        if pattern.groups >= 2:
            sanitized = pattern.sub(r"\1[REDACTED]", sanitized)
        else:
            sanitized = pattern.sub("[REDACTED]", sanitized)
    return sanitized


class SecretRedactingFilter(logging.Filter):
    """Logging filter that strips secrets from formatted log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    key: redact_sensitive_text(value) if isinstance(value, str) else value
                    for key, value in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    redact_sensitive_text(item) if isinstance(item, str) else item
                    for item in record.args
                )
        return True


def configure_logging(level: int | str = logging.INFO) -> logging.Logger:
    """Configure and return the root package logger with secret redaction."""
    logger = logging.getLogger("universal_docling")
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactingFilter())
        logger.addHandler(handler)
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the universal_docling namespace."""
    logger_name = name if name.startswith("universal_docling") else f"universal_docling.{name}"
    logger = logging.getLogger(logger_name)
    if not any(isinstance(item, SecretRedactingFilter) for item in logger.filters):
        logger.addFilter(SecretRedactingFilter())
    return logger


def log_stage_event(
    logger: logging.Logger,
    level: int,
    message: str,
    filename: str | None = None,
    stage: str | None = None,
    **extra: Any,
) -> None:
    """Emit a structured log message containing filename and processing stage."""
    parts: list[str] = []
    if filename:
        parts.append(f"file={filename}")
    if stage:
        parts.append(f"stage={stage}")
    for key, value in extra.items():
        if value is not None:
            parts.append(f"{key}={value}")
    prefix = f"[{' | '.join(parts)}] " if parts else ""
    logger.log(level, "%s%s", prefix, redact_sensitive_text(message))
